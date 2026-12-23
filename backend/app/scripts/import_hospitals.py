"""Import the hospital directory workbook.

Usage (from backend/):
    python -m app.scripts.import_hospitals [--file PATH] [--report-dir DIR]

Safe to re-run: hospitals are upserted on a deterministic key, never duplicated.
The workbook is opened read-only and is never modified.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.core.config import PROJECT_ROOT, get_settings
from app.core.logging import configure_logging
from app.db.session import session_factory
from app.services.importer import ImportFailure, run_import, write_report_files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", type=Path, default=None, help="Path to the .xlsx workbook (default: auto-locate)")
    parser.add_argument("--report-dir", type=Path, default=PROJECT_ROOT / "data",
                        help="Where to write import_report.json/.md (default: <project>/data)")
    args = parser.parse_args(argv)
    configure_logging(get_settings().log_level)

    with session_factory()() as db:
        try:
            run = run_import(db, path=args.file, triggered_by="cli")
        except ImportFailure as exc:
            print(f"IMPORT FAILED: {exc}", file=sys.stderr)
            return 1
        json_path, md_path = write_report_files(run, args.report_dir)
        summary = json.loads(run.summary_json or "{}")

    keys = ("sheet_name", "total_source_rows", "blank_rows_skipped", "hospitals_in_file", "hospitals_created",
            "hospitals_updated", "hospitals_unchanged", "category_counts", "categories_normalized",
            "unknown_categories", "missing_specialty", "missing_address", "valid_source_urls",
            "without_source_url", "canonical_specialties_linked", "warning_count", "info_count")
    print("\nImport summary")
    print("--------------")
    for key in keys:
        print(f"{key:32} {summary.get(key)}")
    print(f"\nReports written: {json_path}\n                 {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
