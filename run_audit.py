"""Run the analysis cells in the canonical notebook from a terminal."""

import argparse
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

NOTEBOOK = Path(__file__).with_name("contestability_audit.ipynb")


def load_program(path):
    notebook = json.loads(path.read_text(encoding="utf-8"))
    settings, sections = {}, {}
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        source = "".join(cell["source"])
        if source.startswith("%%audit_section "):
            header, body = source.split("\n", 1)
            name = header.split()[1]
            if name in sections:
                raise ValueError(f"Duplicate notebook section {name!r}")
            sections[name] = body
        elif "PINS = {" in source:
            for node in ast.parse(source).body:
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                    name = node.targets[0].id
                    if name in ("PINS", "SECTION_ORDER"):
                        settings[name] = ast.literal_eval(node.value)
    order = settings["SECTION_ORDER"]
    if tuple(sections) != order:
        raise ValueError(f"Unexpected notebook sections: {tuple(sections)}. Expected {order}.")
    return settings["PINS"], "\n\n".join(sections[name] for name in order)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("full", "smoke"), default="full",
                        help="smoke uses fewer test cases, parameter combinations and bootstrap draws")
    parser.add_argument("--output-dir", type=Path, default=Path("runs"))
    parser.add_argument("--broward-csv", type=Path, help="local copy of the pinned Broward snapshot")
    parser.add_argument("--georgia-csv", type=Path, help="local copy of the pinned Georgia snapshot")
    args = parser.parse_args()
    pins, source = load_program(NOTEBOOK)
    data = {}
    for name, path in (("Broward", args.broward_csv), ("Georgia", args.georgia_csv)):
        if path is not None and not path.is_file():
            parser.error(f"missing {name} CSV: {path}")
        data[name] = str(path.resolve()) if path is not None else ""
    config = f"RUN_MODE = {args.mode!r}\nDATA_FILES = {data!r}\nPINS = {pins!r}\n"
    env = dict(os.environ, CONTESTABILITY_ROOT=str(args.output_dir.resolve()), MPLBACKEND="Agg")
    with TemporaryDirectory(prefix="contestability_audit_") as scratch:
        worker = Path(scratch, "audit_worker.py")
        worker.write_text(config + source, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", "-X", "faulthandler", "-u", str(worker)],
                              env=env, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
