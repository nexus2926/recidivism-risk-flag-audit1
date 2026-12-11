# Recidivism risk flag audit

Reproducibility materials for a study of which criminal-history field to check first when a recidivism risk flag may reflect a record discrepancy. The audit applies simulated one- and two-field discrepancies to held-out records from Broward County and a Georgia parole cohort. It compares which verification strategy recovers the original model flag under a fixed checking budget.

The primary outcome is the fraction of induced flags reversed after one field check at a target validation flag rate of 25%, using single-field, one-count discrepancies. The main comparison is threshold sensitivity versus Shapley additive explanations (SHAP). The released source value serves as the reference for each simulated edit. Real record-error frequency and appeal outcomes are outside the scope of the audit.

## Contents

| Path | Purpose |
|---|---|
| `contestability_audit.ipynb` | Canonical analysis and standalone Kaggle entry point |
| `run_audit.py` | Terminal launcher for the same notebook analysis cells |
| `requirements-lock.txt` | Python package versions from the full reference run |
| `verify_package.py` | Checks the supplied results and compares a fresh full-run archive |
| `results/tables/` | Eleven aggregate CSV tables |
| `results/figures/` | Four vector PDF figures |
| `results/run_manifest.json` | Source snapshots, checksums, settings and versions |
| `results/README.txt` | Result definitions and interpretation |

## Verify the supplied results

From the repository root, run:

```sh
python verify_package.py
```

This command uses only the Python standard library and requires no data download or model training. It checks file hashes, recovery arithmetic, the full-verification bound and the paired primary contrasts. The reference CSVs are byte-for-byte copies of the full-run exports. PDF metadata was cleaned and all four figures were checked against the original rendered pages.

## Reproduce on Kaggle

1. Import `contestability_audit.ipynb` into a new Python notebook.
2. Set **Accelerator** to **None** and enable **Internet** for package and dataset downloads.
3. Leave `RUN_MODE = "full"` in the first code cell and choose **Save Version → Save & Run All**. The last cell installs the pinned packages in a temporary environment and runs the study.
4. Download `contestability_results.zip` from the run outputs. The notebook writes it to `/kaggle/working/`.
5. After downloading the archive to the repository directory, run:

```sh
python verify_package.py --compare contestability_results.zip
```

The underlying reference analysis ran in about 72 seconds after startup on four CPU threads. Installation, downloads and host speed affect the total time. The optional `"smoke"` mode reduces the held-out sample, search grid and bootstrap count. Use the full mode to compare results with the study tables.

## Reproduce from a terminal

Use Python 3.13 on Linux with CPU support to match the reference platform. On Windows, the Kaggle route uses the reference platform without a local Linux setup.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python -m pip check
.venv/bin/python run_audit.py --mode full
.venv/bin/python verify_package.py --compare runs/contestability_results.zip
```

The launcher downloads the exact, commit-pinned input bytes by default. If you already have both snapshots, pass `--broward-csv data/broward.csv --georgia-csv data/georgia.csv`. Each local file must match its source SHA-256 digest in the manifest. Use `--output-dir` to change the output directory. The comparison checks all CSV rows with relative tolerance `1e-7` and absolute tolerance `1e-8`, and verifies the new archive against its own manifest. PDF hashes and timings can differ between runs.

## Data sources

| Cohort | Source and snapshot |
|---|---|
| Broward County | [ProPublica COMPAS analysis](https://www.propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm) and its [pinned two-year CSV](https://raw.githubusercontent.com/propublica/compas-analysis/bafff5da3f2e45eca6c2d5055faad269defd135a/compas-scores-two-years.csv) |
| Georgia | [NIJ Recidivism Forecasting Challenge](https://nij.ojp.gov/funding/recidivism-forecasting-challenge) and the [pinned mirror of the full release](https://raw.githubusercontent.com/apwheele/TabularRecid/4a7efefe0f344073c8c7bc7798b6551bd980ba65/data/NIJ_s_Recidivism_Challenge_Full_Dataset.csv) |

The package contains aggregate outputs. The participant-level input files and individual predictions stay with their respective sources or in the local analysis environment. Source terms apply to any reuse of the input datasets. The COMPAS decile is a historical benchmark. The correction audit uses fitted models that can be rescored after a simulated change.
