"""Build a portable presentation ZIP without local credentials or review state.
The local database (data/monitor.db) and last-run summary are included, so a fresh copy shows the saved results."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

PROJECT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = PROJECT.parent / "output" / "riocan_monitor_presentation.zip"
EXCLUDED_DIRS = {".venv", "__pycache__", ".git", ".pytest_cache", "digests"}
EXCLUDED_FILES = {".env", ".DS_Store", "guidance_reviews.json", "guidance_checks.json",
                  "last_gap_check.json", "annual_refresh_progress.json", "evaluate_log.txt",
                  "monitor_backup.db", "run_fast_test.bat"}


def included(path):
    relative = path.relative_to(PROJECT)
    return not any(part in EXCLUDED_DIRS for part in relative.parts) and path.name not in EXCLUDED_FILES


def package(output):
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(PROJECT.rglob("*")):
            if path.is_file() and included(path):
                archive.write(path, Path(PROJECT.name) / path.relative_to(PROJECT))
    temporary.replace(output)
    with ZipFile(output) as archive:
        names = archive.namelist()
        if (not names or any(name.endswith("/.env") for name in names) or
                not any(name.endswith("/data/report_index.json") for name in names) or
                not any(name.endswith("/sample_data/saved_live_gap_check.json") for name in names)):
            raise RuntimeError("Presentation ZIP is missing its index or saved screening result, or contains a .env file")
    return len(names)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    count = package(args.output.resolve())
    print(f"Created {args.output.resolve()} with {count} files")
