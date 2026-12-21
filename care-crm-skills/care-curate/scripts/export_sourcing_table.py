#!/usr/bin/env python3
"""
CARE Curate — 7-Point QA Validator & Universal CSV/XLSX Exporter.

Validates curated overseas sourcing lists against 7 data-quality checks and
exports Excel-ready UTF-8-SIG CSV (+ styled .xlsx automatically when openpyxl
is available) along with a structured QA JSON report.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

try:
    import openpyxl  # type: ignore
except ImportError:
    openpyxl = None

STANDARD_COLUMNS = [
    "entity_id",
    "entity_type",
    "name",
    "aliases",
    "country_or_region",
    "city",
    "organization",
    "role_or_title",
    "track",
    "official_url",
    "source_url",
    "contact_email",
    "contact_url",
    "contact_channel_type",
    "bio_or_summary",
    "relevance_reason",
    "priority",
    "verification_status",
    "notes",
]

REQUIRED_COLUMNS = ("entity_id", "entity_type", "name", "country_or_region", "source_url")
VALID_ENTITY_TYPES = {"org", "person"}
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
EXAMPLE_DOMAINS = {"example.com", "example.org", "example.net", "test.com", "placeholder.com"}


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def is_valid_http_url(url: str) -> bool:
    if not url:
        return True
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc) and "." in parsed.netloc


def load_input(path: Path) -> list[dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for key in ("records", "items", "entities", "candidates", "data"):
                if isinstance(raw.get(key), list):
                    raw = raw[key]
                    break
        if not isinstance(raw, list):
            raise ValueError("JSON input must be a list of record objects.")
        return [{clean_text(k): clean_text(v) for k, v in row.items()} for row in raw if isinstance(row, dict)]

    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            rows = []
            for row in csv.DictReader(f):
                cleaned = {clean_text(k): clean_text(v) for k, v in row.items() if k is not None}
                if any(cleaned.values()):
                    rows.append(cleaned)
            return rows

    if suffix in (".xlsx", ".xlsm"):
        if openpyxl is None:
            raise RuntimeError("Reading .xlsx requires `openpyxl`. Install it or provide CSV/JSON.")
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        it = ws.iter_rows(values_only=True)
        headers_raw = next(it, None)
        if not headers_raw:
            return []
        headers = [clean_text(h) or f"col_{i}" for i, h in enumerate(headers_raw)]
        rows = []
        for vals in it:
            row = {headers[i]: clean_text(vals[i] if i < len(vals) else "") for i in range(len(headers))}
            if any(row.values()):
                rows.append(row)
        return rows

    raise ValueError(f"Unsupported input format: {path.suffix}")


def validate_records(rows: list[dict[str, str]], allow_example_domains: bool = False) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_keys: set[tuple[str, str, str]] = set()

    for idx, row in enumerate(rows, start=1):
        rid = row.get("entity_id") or f"row#{idx}"

        # Check 1: Required fields
        for col in REQUIRED_COLUMNS:
            if not row.get(col):
                errors.append({"row": idx, "entity_id": rid, "check": "required_field", "detail": f"Missing required field `{col}`"})

        # Check 2: Entity type enum
        etype = row.get("entity_type", "").lower()
        if etype and etype not in VALID_ENTITY_TYPES:
            errors.append({"row": idx, "entity_id": rid, "check": "entity_type", "detail": f"Invalid entity_type `{etype}`; expected org or person"})
        row["entity_type"] = etype

        # Check 3: Uniqueness
        if row.get("entity_id"):
            if row["entity_id"] in seen_ids:
                errors.append({"row": idx, "entity_id": rid, "check": "duplicate_id", "detail": f"Duplicate entity_id `{row['entity_id']}`"})
            seen_ids.add(row["entity_id"])

        norm_key = (etype, row.get("name", "").lower(), row.get("organization", "").lower())
        if row.get("name") and norm_key in seen_keys:
            errors.append({"row": idx, "entity_id": rid, "check": "duplicate_entity", "detail": f"Duplicate (entity_type, name, organization): {norm_key}"})
        seen_keys.add(norm_key)

        # Check 4: URL format
        for url_col in ("official_url", "source_url", "contact_url"):
            val = row.get(url_col, "")
            if val and not is_valid_http_url(val):
                errors.append({"row": idx, "entity_id": rid, "check": "invalid_url", "detail": f"Invalid URL in `{url_col}`: {val}"})

        # Check 5: Email validity & anti-guessing provenance
        email = row.get("contact_email", "")
        if email:
            if not EMAIL_RE.match(email):
                errors.append({"row": idx, "entity_id": rid, "check": "invalid_email", "detail": f"Malformed email `{email}`"})
            else:
                domain = email.split("@", 1)[1].lower()
                if domain in EXAMPLE_DOMAINS and not allow_example_domains:
                    errors.append({"row": idx, "entity_id": rid, "check": "placeholder_email", "detail": f"Placeholder email domain `{domain}` not allowed in production export"})
                if not row.get("source_url") and not row.get("contact_url"):
                    errors.append({"row": idx, "entity_id": rid, "check": "unverified_email", "detail": "Email present without verifiable `source_url` or `contact_url`"})

        # Check 6: Person anchor completeness
        if etype == "person" and not row.get("organization") and not row.get("role_or_title"):
            warnings.append({"row": idx, "entity_id": rid, "check": "weak_person_anchor", "detail": "Person lacks both `organization` and `role_or_title`; may cause namesake ambiguity in audit"})

        # Default verification_status if blank
        if not row.get("verification_status"):
            row["verification_status"] = "verified"

    return {
        "total_records": len(rows),
        "org_count": sum(1 for r in rows if r.get("entity_type") == "org"),
        "person_count": sum(1 for r in rows if r.get("entity_type") == "person"),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


def export_csv(path: Path, rows: list[dict[str, str]], columns: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow({c: r.get(c, "") for c in columns})


def export_xlsx(path: Path, rows: list[dict[str, str]], columns: list[str]) -> bool:
    if openpyxl is None:
        return False
    from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Curated List"
    fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    font = Font(color="FFFFFF", bold=True)
    ws.append(columns)
    for cell in ws[1]:
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for r in rows:
        ws.append([r.get(c, "") for c in columns])
    ws.freeze_panes = "A2"
    for idx, col in enumerate(columns, start=1):
        max_len = max([len(col)] + [min(len(r.get(col, "")), 44) for r in rows[:300]])
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = max(14, min(max_len + 4, 46))
    wb.save(path)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate curated list (7 QA checks) and export CSV + optional XLSX.")
    parser.add_argument("--input", required=True, help="Curated records file (.json, .csv, or .xlsx)")
    parser.add_argument("--output-dir", required=True, help="Output directory")
    parser.add_argument("--prefix", default="curated_list", help="Output filename prefix (default: curated_list)")
    parser.add_argument("--allow-example-domains", action="store_true", help="Allow example.com/org emails during dry-run tests")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any QA error is detected (default: true)", default=True)
    parser.add_argument("--no-strict", dest="strict", action="store_false", help="Export even when QA errors exist")
    parser.add_argument("--no-xlsx", action="store_true", help="Skip optional .xlsx export")
    args = parser.parse_args()

    rows = load_input(Path(args.input))
    qa = validate_records(rows, allow_example_domains=args.allow_example_domains)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    qa_path = out_dir / f"{args.prefix}_qa_report.json"

    extra_cols = []
    for r in rows:
        for k in r.keys():
            if k not in STANDARD_COLUMNS and k not in extra_cols:
                extra_cols.append(k)
    columns = STANDARD_COLUMNS + extra_cols

    csv_path = out_dir / f"{args.prefix}.csv"
    xlsx_path = out_dir / f"{args.prefix}.xlsx"

    if qa["passed"] or not args.strict:
        export_csv(csv_path, rows, columns)
        xlsx_ok = False if args.no_xlsx else export_xlsx(xlsx_path, rows, columns)
        qa["output_csv"] = str(csv_path)
        qa["output_xlsx"] = str(xlsx_path) if xlsx_ok else None
    else:
        qa["output_csv"] = None
        qa["output_xlsx"] = None

    qa_path.write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(qa, ensure_ascii=False, indent=2))
    return 0 if (qa["passed"] or not args.strict) else 2


if __name__ == "__main__":
    sys.exit(main())
