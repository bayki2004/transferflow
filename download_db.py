"""
download_db.py – fetch the latest transfers.duckdb from GitHub Releases.

Used by Streamlit Cloud (or any hosted environment) where the DB file is not
committed to the repository. Called automatically at app startup.

To update the GitHub Releases URL, set the TRANSFERFLOW_DB_URL environment
variable, or update RELEASE_URL below with your repository path.

Usage:
    uv run python download_db.py          # download if not present
    uv run python download_db.py --force  # re-download even if file exists
"""

import argparse
import os
import pathlib
import sys

import requests

DB_PATH = pathlib.Path("transfers.duckdb")

# Update this URL after pushing the first release to your repository.
# Format: https://github.com/{owner}/{repo}/releases/latest/download/transfers.duckdb
RELEASE_URL = os.environ.get(
    "TRANSFERFLOW_DB_URL",
    "https://github.com/YOUR_USERNAME/transferflow/releases/latest/download/transfers.duckdb",
)


def ensure_db(force: bool = False) -> None:
    """Download transfers.duckdb from GitHub Releases if not present (or if forced)."""
    if DB_PATH.exists() and not force:
        print(f"transfers.duckdb already present ({DB_PATH.stat().st_size / 1e6:.1f} MB), skipping download.")
        return

    if "YOUR_USERNAME" in RELEASE_URL:
        print(
            "WARNING: RELEASE_URL is not configured.\n"
            "Set the TRANSFERFLOW_DB_URL environment variable or update download_db.py.",
            file=sys.stderr,
        )
        return

    print(f"Downloading transfers.duckdb from {RELEASE_URL} ...")
    try:
        with requests.get(RELEASE_URL, stream=True, timeout=120) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0))
            downloaded = 0
            with DB_PATH.open("wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        pct = 100 * downloaded / total
                        print(f"\r  {pct:.0f}%  ({downloaded / 1e6:.1f} / {total / 1e6:.1f} MB)", end="", flush=True)
        print(f"\nDone. Saved {DB_PATH.stat().st_size / 1e6:.1f} MB to {DB_PATH}")
    except requests.RequestException as exc:
        print(f"\nFailed to download database: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download transfers.duckdb from GitHub Releases.")
    parser.add_argument("--force", action="store_true", help="Re-download even if file already exists.")
    args = parser.parse_args()
    ensure_db(force=args.force)
