"""
download_data.py — HumanFirst AI / ML Pipeline
================================================
Downloads the PAMAP2 Physical Activity Monitoring dataset from the UCI ML
Repository, verifies download integrity, extracts the archive, and documents
the extracted file structure.

Usage
-----
  python src/download_data.py
  python src/download_data.py --output-dir data/raw
  python src/download_data.py --output-dir data/raw --force

Dependencies
------------
  requests, (stdlib) zipfile, hashlib, argparse, logging, pathlib
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import time
import zipfile
from pathlib import Path

try:
    import requests
    _USE_REQUESTS = True
except ImportError:
    import urllib.request as _urllib_request
    _USE_REQUESTS = False

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DATASET_URL = (
    "https://archive.ics.uci.edu/static/public/231/"
    "pamap2+physical+activity+monitoring.zip"
)
FALLBACK_URL = "https://archive.ics.uci.edu/dataset/231"
ARCHIVE_NAME = "pamap2_physical_activity_monitoring.zip"
# Minimum expected archive size in bytes (~120 MB)
MIN_ARCHIVE_BYTES = 100 * 1024 * 1024

MANUAL_INSTRUCTIONS = """
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 Manual Download Instructions
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. Open your browser and navigate to:
   https://archive.ics.uci.edu/dataset/231/pamap2+physical+activity+monitoring
2. Click the "Download" button.
3. Save the file as:
   {archive_path}
4. Re-run this script (it will skip the download if the file already exists).
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fmt_bytes(n: int) -> str:
    """Human-readable byte size."""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def _download_with_requests(url: str, dest: Path) -> bool:
    """Download *url* to *dest* with a progress bar. Returns success."""
    try:
        resp = requests.get(url, stream=True, timeout=120)
        resp.raise_for_status()
    except requests.RequestException as exc:
        log.error("requests error: %s", exc)
        return False

    total = int(resp.headers.get("content-length", 0))
    downloaded = 0
    t0 = time.time()
    with dest.open("wb") as fh:
        for chunk in resp.iter_content(chunk_size=1 << 16):
            fh.write(chunk)
            downloaded += len(chunk)
            elapsed = time.time() - t0
            if total and elapsed > 0:
                pct = downloaded / total * 100
                rate = downloaded / elapsed
                print(
                    f"\r  {pct:5.1f}%  {_fmt_bytes(downloaded)} / {_fmt_bytes(total)}"
                    f"  ({_fmt_bytes(rate)}/s)   ",
                    end="",
                    flush=True,
                )
    print()
    return True


def _download_with_urllib(url: str, dest: Path) -> bool:
    """Fallback downloader using urllib."""
    try:
        _urllib_request.urlretrieve(url, dest)
        return True
    except Exception as exc:
        log.error("urllib error: %s", exc)
        return False


def download_archive(url: str, dest: Path) -> bool:
    log.info("Downloading %s", url)
    log.info("  → %s", dest)
    if _USE_REQUESTS:
        return _download_with_requests(url, dest)
    return _download_with_urllib(url, dest)


def verify_archive(path: Path) -> bool:
    """Verify file size and ZIP integrity."""
    size = path.stat().st_size
    log.info("Archive size: %s", _fmt_bytes(size))

    if size < MIN_ARCHIVE_BYTES:
        log.error(
            "Archive is suspiciously small (%s). Expected > %s.",
            _fmt_bytes(size),
            _fmt_bytes(MIN_ARCHIVE_BYTES),
        )
        return False

    log.info("Validating ZIP structure …")
    try:
        with zipfile.ZipFile(path) as zf:
            bad = zf.testzip()
            if bad:
                log.error("Corrupt file inside ZIP: %s", bad)
                return False
            log.info("ZIP contains %d entries — all OK.", len(zf.namelist()))
    except zipfile.BadZipFile as exc:
        log.error("Not a valid ZIP file: %s", exc)
        return False

    sha = _sha256(path)
    log.info("SHA-256: %s", sha)
    return True


def extract_archive(path: Path, out_dir: Path) -> Path:
    """Extract zip to *out_dir*. Returns the extracted root directory."""
    log.info("Extracting to %s …", out_dir)
    with zipfile.ZipFile(path) as zf:
        zf.extractall(out_dir)
        names = zf.namelist()

    # Identify top-level directory inside zip
    roots = {n.split("/")[0] for n in names}
    log.info("Top-level entries in archive: %s", roots)
    return out_dir


def document_structure(out_dir: Path) -> None:
    """Walk the extracted directory tree and print sizes."""
    log.info("\n── Extracted file structure ──────────────────────────────")
    total = 0
    for p in sorted(out_dir.rglob("*")):
        if p.is_file():
            sz = p.stat().st_size
            total += sz
            rel = p.relative_to(out_dir)
            print(f"  {_fmt_bytes(sz):>10}  {rel}")
    log.info("Total extracted: %s", _fmt_bytes(total))
    log.info("──────────────────────────────────────────────────────────")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Download and extract the PAMAP2 dataset from UCI ML Repository."
    )
    p.add_argument(
        "--output-dir",
        default="data/raw",
        help="Directory to save the dataset (default: data/raw)",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="Re-download even if archive already exists.",
    )
    p.add_argument(
        "--url",
        default=DATASET_URL,
        help="Override dataset download URL.",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    archive_path = out_dir / ARCHIVE_NAME

    # ── 1. Download ──────────────────────────────────────────────────────
    if archive_path.exists() and not args.force:
        log.info("Archive already exists: %s (use --force to re-download)", archive_path)
    else:
        if archive_path.exists():
            log.info("--force: removing existing archive.")
            archive_path.unlink()

        success = download_archive(args.url, archive_path)
        if not success:
            log.error("Download failed from primary URL. Trying without 'requests' …")
            if _USE_REQUESTS:
                success = _download_with_urllib(args.url, archive_path)

        if not success:
            log.error("All download attempts failed.")
            print(MANUAL_INSTRUCTIONS.format(archive_path=archive_path.resolve()))
            return 1

        log.info("Download complete: %s", archive_path)

    # ── 2. Verify ────────────────────────────────────────────────────────
    if not verify_archive(archive_path):
        log.error(
            "Verification failed. Delete %s and re-run, or download manually.",
            archive_path,
        )
        print(MANUAL_INSTRUCTIONS.format(archive_path=archive_path.resolve()))
        return 1

    # ── 3. Extract ───────────────────────────────────────────────────────
    extract_archive(archive_path, out_dir)

    # ── 4. Document ──────────────────────────────────────────────────────
    document_structure(out_dir)

    log.info("✓ PAMAP2 dataset ready at: %s", out_dir.resolve())
    log.info("NOTE: Raw data is excluded from git via .gitignore.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
