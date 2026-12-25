"""Download the Kaggle Book Recommendation Dataset cleanly into data/raw/."""
from __future__ import annotations

import os
import sys
import zipfile
from pathlib import Path

import requests

DATASET_SLUG = "arashnic/book-recommendation-dataset"
KAGGLE_DOWNLOAD_URL = f"https://www.kaggle.com/api/v1/datasets/download/{DATASET_SLUG}"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
ZIP_PATH = RAW_DIR / "book-recommendation-dataset.zip"


def has_kaggle_credentials() -> bool:
    """Return True if standard Kaggle API credentials exist in env or ~/.kaggle."""
    if os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY"):
        return True
    if os.environ.get("KAGGLE_API_TOKEN"):
        return True
    home = Path.home()
    return (home / ".kaggle" / "kaggle.json").exists() or (
        home / ".config" / "kaggle" / "kaggle.json"
    ).exists()


def download_via_kaggle_api(raw_dir: Path) -> bool:
    """Try downloading with the official kaggle Python package when credentials exist."""
    if not has_kaggle_credentials():
        return False
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi

        api = KaggleApi()
        api.authenticate()
        print(f"Downloading {DATASET_SLUG} via authenticated Kaggle API...")
        api.dataset_download_files(DATASET_SLUG, path=str(raw_dir), unzip=True)
        return True
    except Exception as exc:
        print(f"Authenticated Kaggle API download skipped/failed ({exc}); falling back to public Kaggle download endpoint.")
        return False


def download_via_public_endpoint(zip_path: Path, raw_dir: Path) -> None:
    """Stream the public dataset archive from Kaggle's official v1 API endpoint."""
    print(f"Downloading {DATASET_SLUG} from {KAGGLE_DOWNLOAD_URL} ...")
    with requests.get(KAGGLE_DOWNLOAD_URL, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("Content-Length", 0))
        downloaded = 0
        with open(zip_path, "wb") as fh:
            for chunk in resp.iter_content(chunk_size=1024 * 256):
                if chunk:
                    fh.write(chunk)
                    downloaded += len(chunk)
        print(f"Downloaded archive: {zip_path.name} ({downloaded:,} bytes / expected {total:,})")

    print(f"Extracting CSV files into {raw_dir} ...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(raw_dir)
    zip_path.unlink(missing_ok=True)


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    expected_csvs = {"Books.csv", "Ratings.csv", "Users.csv"}
    existing = {p.name for p in RAW_DIR.glob("*.csv")}
    if expected_csvs.issubset(existing):
        print(f"All expected CSV files already present in {RAW_DIR}: {sorted(existing)}")
        return 0

    if not download_via_kaggle_api(RAW_DIR):
        download_via_public_endpoint(ZIP_PATH, RAW_DIR)

    found = sorted(p.name for p in RAW_DIR.glob("*.csv"))
    print("Extracted CSV files:")
    for name in found:
        size = (RAW_DIR / name).stat().st_size
        print(f"  - {name}: {size:,} bytes")

    if not expected_csvs.issubset(set(found)):
        print(f"Warning: expected {sorted(expected_csvs)}, found {found}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
