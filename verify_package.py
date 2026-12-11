"""Check the reference results and optionally compare a fresh full-run archive."""

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile

RESULTS = Path(__file__).with_name("results")
ID = ("cohort", "model", "group", "scenario_family", "flag_rate_target")
PRIMARY = {
    "contrast": "Threshold sensitivity minus SHAP",
    "scenario_family": "primary",
    "validation_flag_rate": 0.25,
    "verification_budget": 1,
}


def require(condition, description):
    if not condition:
        raise ValueError(description)


def read_csv(payload):
    text = io.StringIO(payload.decode("utf-8"), newline="")
    reader = csv.DictReader(text)
    return reader.fieldnames, list(reader)


def validate_reference():
    manifest = json.loads((RESULTS / "run_manifest.json").read_text(encoding="utf-8"))
    require(manifest["mode"] == "full" and manifest["bootstrap_draws"] == 2000, "Expected a full reference run")
    require(manifest["main_endpoint"] == PRIMARY, "Unexpected primary endpoint specification")
    hashes = manifest["outputs_sha256"]
    csv_names = sorted(name for name in hashes if name.startswith("tables/") and name.endswith(".csv"))
    pdf_names = sorted(name for name in hashes if name.startswith("figures/") and name.endswith(".pdf"))
    require(len(hashes) == 15 and len(csv_names) == 11 and len(pdf_names) == 4, "Unexpected output inventory")
    require({path.relative_to(RESULTS).as_posix() for path in RESULTS.rglob("*") if path.is_file()}
            == hashes.keys() | {"README.txt", "run_manifest.json"}, "Reference result inventory differs from manifest")
    for name, digest in hashes.items():
        require(hashlib.sha256((RESULTS / name).read_bytes()).hexdigest() == digest,
                f"Reference checksum mismatch: {name}")

    _, recovery = read_csv((RESULTS / "tables/review_recovery.csv").read_bytes())
    rates = {}
    for row in recovery:
        n = int(row["induced_flags"])
        rate = float(row["recovery_rate"]) if row["recovery_rate"] else None
        if n:
            require(rate is not None and 0 <= rate <= 1, "Invalid recovery fraction")
            require(math.isclose(rate, float(row["recovered_flags_equivalent"]) / n, abs_tol=1e-8),
                    "Recovery fraction disagrees with recovered scenario count")
            if row["budget"] == "4":
                require(rate == 1.0, "An induced flag persisted after full verification")
        else:
            require(rate is None, "Recovery is undefined without induced flags")
        if row["budget"] == "1":
            key = (*(row[column] for column in ID), row["strategy"])
            require(key not in rates, f"Duplicate recovery row: {key}")
            rates[key] = rate

    _, contrasts = read_csv((RESULTS / "tables/paired_one_check_contrasts.csv").read_bytes())
    primary_overall = {}
    for row in contrasts:
        key = tuple(row[column] for column in ID)
        a, b = rates[(*key, "Threshold sensitivity")], rates[(*key, row["comparator"])]
        if a is None or b is None:
            require(not row["difference"], f"Expected an undefined contrast: {key}")
            continue
        gain = float(row["difference"])
        require(math.isclose(gain, a - b, abs_tol=2e-8), f"Paired contrast disagrees with recovery: {key}")
        if row["group"] == "overall" and row["comparator"] == "SHAP":
            primary_overall[(row["cohort"], row["model"])] = gain
    require(len(primary_overall) == 6, "Expected six primary model/cohort contrasts")
    for (cohort, model), gain in sorted(primary_overall.items()):
        print(f"  {cohort:7} {model:12} {gain * 100:+5.1f} pp (threshold sensitivity minus SHAP)")
    print("Reference archive verified: four PDFs, eleven CSVs and paired recovery contrasts.")
    return csv_names


def values_match(left, right):
    if left == right:
        return True
    try:
        return math.isclose(float(left), float(right), rel_tol=1e-7, abs_tol=1e-8)
    except (ValueError, TypeError):
        return False


def compare_archive(path, csv_names):
    with ZipFile(path) as candidate:
        require(candidate.testzip() is None, "Candidate archive checksum failed")
        manifest = json.loads(candidate.read("run_manifest.json"))
        reference = json.loads((RESULTS / "run_manifest.json").read_text(encoding="utf-8"))
        require(manifest["mode"] == "full", "Compare a full run, not a smoke run")
        require(all(manifest[key] == reference[key] for key in ("main_endpoint", "seed", "flag_rates", "bootstrap_draws")),
                "Candidate experiment settings differ from the reference")
        require({key: val["sha256"] for key, val in manifest["sources"].items()}
                == {key: val["sha256"] for key, val in reference["sources"].items()},
                "Candidate source hashes differ from the reference")
        require(len(candidate.namelist()) == len(set(candidate.namelist())), "Duplicate archive paths")
        require(set(candidate.namelist()) == manifest["outputs_sha256"].keys() | {"README.txt", "run_manifest.json"},
                "Candidate archive inventory differs from its manifest")
        require(manifest["outputs_sha256"].keys() == reference["outputs_sha256"].keys(),
                "Candidate output inventory differs from the reference")
        for name, digest in manifest["outputs_sha256"].items():
            require(hashlib.sha256(candidate.read(name)).hexdigest() == digest, f"Candidate checksum mismatch: {name}")
        for name in csv_names:
            header, baseline = read_csv((RESULTS / name).read_bytes())
            new_header, actual = read_csv(candidate.read(name))
            require(header == new_header and len(baseline) == len(actual), f"Table structure differs: {name}")
            for line, (left, right) in enumerate(zip(baseline, actual, strict=True), 2):
                for field in header:
                    require(values_match(left[field], right[field]), f"{name}, row {line}, column {field} differs")
    print("Candidate matches all eleven reference CSVs within the stated numeric tolerances.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path, metavar="FULL_RUN_ZIP", help="also compare a full-run archive")
    args = parser.parse_args()
    try:
        names = validate_reference()
        if args.compare is not None:
            compare_archive(args.compare, names)
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"Verification failed: {exc}\n")


if __name__ == "__main__":
    main()
