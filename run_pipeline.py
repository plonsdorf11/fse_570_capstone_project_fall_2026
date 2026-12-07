"""Execute selected pipeline stages in order; keep source notebooks unchanged."""
import argparse
from pathlib import Path
import sys
import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parent
STAGES = {"01": "01_data_pipeline.ipynb", "02": "02_modeling.ipynb", "03": "03_evaluation.ipynb"}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stages", nargs="*", help="Stages: 01 02 03 (default: all)")
    parser.add_argument("--kernel", default="python3", help="Installed Jupyter kernel name")
    args = parser.parse_args()
    if set(args.stages) - STAGES.keys():
        parser.error("Stages must be 01, 02 or 03")
    output = ROOT / "reports" / "executed_notebooks"
    output.mkdir(parents=True, exist_ok=True)
    for stage, name in STAGES.items():
        if args.stages and stage not in args.stages:
            continue
        path = ROOT / "notebooks" / name
        print(f"Running {name} ...", flush=True)
        notebook = nbformat.read(path, as_version=4)
        try:
            NotebookClient(notebook, timeout=3600, kernel_name=args.kernel,
                           resources={"metadata": {"path": str(path.parent)}}).execute()
        finally:
            nbformat.write(notebook, output / name)
        print(f"Completed {name}", flush=True)
    print("\nStart dashboard: python -m streamlit run app/app.py")

if __name__ == "__main__":
    main()
