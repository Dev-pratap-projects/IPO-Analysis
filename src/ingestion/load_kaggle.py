"""Read and inspect the IPO history file (.xlsx or .csv) in data/raw/kaggle/.

Run from the project root:
    python -m src.ingestion.load_kaggle
It does NOT change the file. It prints shape, columns, dtypes, missing values and first rows.
Other scripts import read_kaggle() from here.
"""
from pathlib import Path

import pandas as pd

from src.ingestion.fetch_ipo import load_config
from src.utils.logger import get_logger

log = get_logger("load_kaggle")


def find_file(folder, filename=None):
    folder = Path(folder)
    if filename:
        path = folder / filename
        if not path.exists():
            raise FileNotFoundError(f"{path} not found. Check kaggle.filename in config/config.yaml.")
        return path
    files = sorted(list(folder.glob("*.csv")) + list(folder.glob("*.xlsx")))
    if not files:
        raise FileNotFoundError(f"No .csv or .xlsx file found in {folder}.")
    if len(files) > 1:
        log.warning("Several files found, using the first: %s (set kaggle.filename to choose)", files[0].name)
    return files[0]


def read_kaggle(folder, filename=None):
    """Return (path, DataFrame). Fully empty 'Unnamed: n' columns are dropped."""
    path = find_file(folder, filename)
    if path.suffix.lower() == ".xlsx":
        df = pd.read_excel(path)
    else:
        try:
            df = pd.read_csv(path)
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="latin-1")
    empty_unnamed = [c for c in df.columns if str(c).startswith("Unnamed") and df[c].isna().all()]
    return path, df.drop(columns=empty_unnamed)


def main():
    cfg = load_config()
    k = cfg["kaggle"]
    path, df = read_kaggle(k["folder"], k.get("filename"))
    print("\n=== IPO FILE SUMMARY ===")
    print("file   :", path.name)
    print("shape  :", df.shape)
    print("columns:", list(df.columns))
    print("\ndtypes:\n", df.dtypes)
    print("\nmissing % per column:\n", (df.isna().mean() * 100).round(1))
    with pd.option_context("display.max_columns", None, "display.width", 200):
        print("\nfirst 5 rows:\n", df.head())


if __name__ == "__main__":
    main()
