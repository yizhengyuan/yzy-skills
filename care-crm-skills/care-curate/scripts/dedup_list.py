#!/usr/bin/env python3
"""
CARE Curate — Multi-Layer Deduplication Script (stdlib-first + optional openpyxl).

Compares incoming candidate records (CSV / JSON / XLSX) both internally and
optionally against an existing master list, classifying each row into:
  - exact_duplicate: Exact normalized entity name (+ type) match
  - domain_or_email_match: Matching official domain (for orgs) or contact email
  - possible_fuzzy_duplicate: High similarity name match for human review
  - new: No match found

Zero third-party dependencies required for CSV/JSON. Automatically supports
.xlsx input/output when `openpyxl` is installed.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

try:
    import openpyxl  # type: ignore
except ImportError:
    openpyxl = None

LEGAL_SUFFIXES = {
    "ltd", "limited", "inc", "incorporated", "llc", "llp", "plc", "corp",
    "corporation", "co", "company", "gmbh", "ag", "sa", "sarl", "bv", "nv",
    "pty", "foundation", "trust", "charity", "cic", "cio", "association",
    "institute", "the",
}

GENERIC_DOMAINS = {
    "linkedin.com", "twitter.com", "x.com", "facebook.com", "instagram.com",
    "youtube.com", "substack.com", "medium.com", "github.com", "gmail.com",
    "outlook.com", "hotmail.com", "yahoo.com", "protonmail.com", "icloud.com",
    "orcid.org", "scholar.google.com", "wikipedia.org",
}


def normalize_name(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"[^\w\s]", " ", text.lower(), flags=re.UNICODE)
    tokens = [tok for tok in cleaned.split() if tok and tok not in LEGAL_SUFFIXES]
    return " ".join(tokens) if tokens else " ".join(cleaned.split())


def extract_domain(url_or_email: str) -> str:
    val = (url_or_email or "").strip().lower()
    if not val:
        return ""
    if "@" in val and "://" not in val:
        domain = val.split("@", 1)[1].strip()
    else:
        if "://" not in val:
            val = "https://" + val
        parsed = urlparse(val)
        domain = (parsed.netloc or "").lower().split(":")[0]
    if domain.startswith("www."):
        domain = domain[4:]
    if domain in GENERIC_DOMAINS:
        return ""
    return domain


def normalize_email(email: str) -> str:
    val = (email or "").strip().lower()
    return val if "@" in val else ""


def normalize_url_key(url: str) -> str:
    val = (url or "").strip().lower()
    if not val:
        return ""
    if "://" not in val:
        val = "https://" + val
    p = urlparse(val)
    host = (p.netloc or "").split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    path = (p.path or "").rstrip("/")
    return f"{host}{path}" if host else ""


def compute_entity_uid(entity_type: str, name: str, org: str, url_or_email: str) -> str:
    etype = "person" if entity_type == "person" else "org"
    n_name = normalize_name(name)
    n_org = normalize_name(org)
    dom = extract_domain(url_or_email)
    anchor = (n_org or dom) if etype == "person" else dom
    seed = f"{etype}|{n_name}|{anchor}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]
    prefix = "per" if etype == "person" else "org"
    return f"care-{prefix}-{digest}"


def resolve_dnc_path(cli_path: str | None, disable: bool) -> Path | None:
    if disable:
        return None
    if cli_path:
        return Path(cli_path).expanduser()
    env_p = os.environ.get("CARE_DNC_FILE", "").strip()
    if env_p:
        return Path(env_p).expanduser()
    return Path.home() / ".care" / "do_not_contact.json"


def load_global_dnc(path: Path | None) -> list[dict[str, Any]]:
    if not path or not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    entries = raw.get("entries") if isinstance(raw, dict) else raw
    return [e for e in entries if isinstance(e, dict)] if isinstance(entries, list) else []


def match_global_dnc(cur: dict[str, Any], dnc_entries: list[dict[str, Any]]) -> str:
    for e in dnc_entries:
        e_uid = str(e.get("entity_uid") or "").strip().lower()
        if e_uid and cur["entity_uid"].lower() == e_uid:
            return f"global_dnc:uid:{e_uid}"
        e_emails = {normalize_email(x) for x in (e.get("emails") or []) if normalize_email(x)}
        if cur["email"] and cur["email"] in e_emails:
            return f"global_dnc:email:{cur['email']}"
        e_urls = {normalize_url_key(x) for x in (e.get("urls") or []) if normalize_url_key(x)}
        for u in cur["url_keys"]:
            if u and u in e_urls:
                return f"global_dnc:url:{u}"
        e_name = normalize_name(str(e.get("norm_name") or e.get("name") or ""))
        e_org = normalize_name(str(e.get("norm_org") or e.get("organization") or ""))
        if e_name and cur["norm_name"] == e_name:
            if not e_org or not cur["norm_org"] or cur["norm_org"] == e_org:
                return f"global_dnc:name:{e.get('name') or e_name}"
    return ""


def load_records(path: Path) -> list[dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            for key in ("records", "items", "entities", "candidates", "data"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
        if not isinstance(data, list):
            raise ValueError(f"JSON file {path} must contain a list of objects.")
        return [{str(k): "" if v is None else str(v).strip() for k, v in row.items()} for row in data if isinstance(row, dict)]

    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            rows = []
            for row in reader:
                cleaned = {str(k).strip(): ("" if v is None else str(v).strip()) for k, v in row.items() if k is not None}
                if any(cleaned.values()):
                    rows.append(cleaned)
            return rows

    if suffix in (".xlsx", ".xlsm"):
        if openpyxl is None:
            raise RuntimeError(
                f"Cannot read {path.name} because `openpyxl` is not installed. "
                "Install it (`pip install openpyxl`) or convert the file to UTF-8 CSV."
            )
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        it = ws.iter_rows(values_only=True)
        headers_raw = next(it, None)
        if not headers_raw:
            return []
        headers = [str(h).strip() if h is not None else f"col_{i}" for i, h in enumerate(headers_raw)]
        rows = []
        for values in it:
            row = {headers[i]: ("" if i >= len(values) or values[i] is None else str(values[i]).strip()) for i in range(len(headers))}
            if any(row.values()):
                rows.append(row)
        return rows

    raise ValueError(f"Unsupported file format: {path.suffix}. Use .csv, .json, or .xlsx.")


def get_field(row: dict[str, str], candidates: tuple[str, ...]) -> str:
    lower_map = {k.lower(): v for k, v in row.items()}
    for key in candidates:
        if key in row and row[key]:
            return row[key]
        if key.lower() in lower_map and lower_map[key.lower()]:
            return lower_map[key.lower()]
    return ""


def index_record(row: dict[str, str], label: str) -> dict[str, Any]:
    name = get_field(row, ("name", "entity_name", "full_name", "organization_name", "名称", "姓名"))
    etype = get_field(row, ("entity_type", "type", "类型")).lower() or "unknown"
    org = get_field(row, ("organization", "org", "affiliation", "机构", "所属机构"))
    email = normalize_email(get_field(row, ("contact_email", "email", "邮箱")))
    url = get_field(row, ("official_url", "website", "url", "source_url", "官网"))
    curl = get_field(row, ("contact_url",))
    surl = get_field(row, ("source_url",))
    domain = extract_domain(url) or (extract_domain(email) if etype == "org" else "")
    url_keys = [u for u in (normalize_url_key(url), normalize_url_key(curl), normalize_url_key(surl)) if u]
    uid = get_field(row, ("entity_uid",)) or compute_entity_uid(etype if etype in ("org", "person") else ("person" if org else "org"), name, org, url or email)
    return {
        "label": label,
        "entity_uid": uid,
        "name": name,
        "norm_name": normalize_name(name),
        "entity_type": etype,
        "norm_org": normalize_name(org),
        "email": email,
        "domain": domain,
        "url_keys": url_keys,
    }


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def write_xlsx(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> bool:
    if openpyxl is None:
        return False
    from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Dedup Results"
    header_fill = PatternFill(start_color="1F3A5F", end_color="1F3A5F", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    ws.append(fieldnames)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for r in rows:
        ws.append([r.get(col, "") for col in fieldnames])
    ws.freeze_panes = "A2"
    for col_idx, col_name in enumerate(fieldnames, start=1):
        max_len = max([len(str(col_name))] + [min(len(str(r.get(col_name, ""))), 48) for r in rows[:200]])
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = max(14, min(max_len + 4, 48))
    wb.save(path)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Deduplicate candidate records against an existing master list and internally.")
    parser.add_argument("--input", required=True, help="Incoming candidates file (.csv, .json, or .xlsx)")
    parser.add_argument("--existing", help="Optional existing master list (.csv, .json, or .xlsx)")
    parser.add_argument("--output", required=True, help="Output deduplicated CSV path")
    parser.add_argument("--report", help="Optional JSON summary report path")
    parser.add_argument("--fuzzy-threshold", type=float, default=0.86, help="Fuzzy match ratio threshold (default: 0.86)")
    parser.add_argument("--dnc-file", help="Global Do-Not-Contact JSON path (default: $CARE_DNC_FILE or ~/.care/do_not_contact.json)")
    parser.add_argument("--no-global-dnc", action="store_true", help="Disable global Do-Not-Contact filtering (not recommended)")
    parser.add_argument("--keep-duplicates", action="store_true", help="Keep flagged duplicates in output CSV (default: keep only new + possible_fuzzy_duplicate)")
    parser.add_argument("--no-xlsx", action="store_true", help="Skip optional .xlsx output even if openpyxl is installed")
    args = parser.parse_args()

    dnc_path = resolve_dnc_path(args.dnc_file, args.no_global_dnc)
    dnc_entries = load_global_dnc(dnc_path)

    incoming_rows = load_records(Path(args.input))
    existing_index: list[dict[str, Any]] = []
    if args.existing:
        for i, row in enumerate(load_records(Path(args.existing)), start=1):
            label = get_field(row, ("entity_id", "id", "name")) or f"existing#{i}"
            existing_index.append(index_record(row, f"existing:{label}"))

    seen_index: list[dict[str, Any]] = list(existing_index)
    annotated_rows: list[dict[str, Any]] = []
    counts = {"new": 0, "exact_duplicate": 0, "domain_or_email_match": 0, "possible_fuzzy_duplicate": 0, "global_do_not_contact": 0}
    fuzzy_review_items: list[dict[str, Any]] = []
    blocked_entities: list[dict[str, Any]] = []

    for idx, row in enumerate(incoming_rows, start=1):
        rec_label = get_field(row, ("entity_id", "id", "name")) or f"incoming#{idx}"
        cur = index_record(row, f"incoming:{rec_label}")
        status = "new"
        matched_against = ""
        match_score = 0.0

        dnc_hit = match_global_dnc(cur, dnc_entries)
        if dnc_hit:
            status = "global_do_not_contact"
            matched_against = dnc_hit
            match_score = 1.0
            blocked_entities.append({
                "incoming": rec_label,
                "entity_uid": cur["entity_uid"],
                "name": cur["name"],
                "reason": "global_do_not_contact",
                "matched_against": dnc_hit,
            })

        for ref in ([] if dnc_hit else seen_index):
            # 1. Exact normalized name match (same entity_type or unknown)
            same_type = cur["entity_type"] == ref["entity_type"] or "unknown" in (cur["entity_type"], ref["entity_type"])
            if cur["norm_name"] and cur["norm_name"] == ref["norm_name"] and same_type:
                if cur["entity_type"] == "person" and cur["norm_org"] and ref["norm_org"] and cur["norm_org"] != ref["norm_org"]:
                    status = "possible_fuzzy_duplicate"
                    matched_against = f"{ref['label']} (same name, different org)"
                    match_score = 0.90
                else:
                    status = "exact_duplicate"
                    matched_against = ref["label"]
                    match_score = 1.0
                    break

            # 2. Exact email match, or org domain match
            if cur["email"] and cur["email"] == ref["email"]:
                status = "domain_or_email_match"
                matched_against = f"{ref['label']} (email:{cur['email']})"
                match_score = 1.0
                break
            if cur["entity_type"] == "org" and ref["entity_type"] == "org" and cur["domain"] and cur["domain"] == ref["domain"]:
                status = "domain_or_email_match"
                matched_against = f"{ref['label']} (domain:{cur['domain']})"
                match_score = 1.0
                break

            # 3. Fuzzy normalized name similarity
            if cur["norm_name"] and ref["norm_name"] and same_type:
                ratio = difflib.SequenceMatcher(None, cur["norm_name"], ref["norm_name"]).ratio()
                if ratio >= args.fuzzy_threshold and ratio > match_score and status == "new":
                    status = "possible_fuzzy_duplicate"
                    matched_against = ref["label"]
                    match_score = round(ratio, 3)

        counts[status] += 1
        out_row = dict(row)
        out_row["entity_uid"] = cur["entity_uid"]
        out_row["dedup_status"] = status
        out_row["dedup_match_ref"] = matched_against
        out_row["dedup_score"] = f"{match_score:.3f}" if match_score else ""
        annotated_rows.append(out_row)

        if status == "possible_fuzzy_duplicate":
            fuzzy_review_items.append({
                "incoming": rec_label,
                "name": cur["name"],
                "matched_against": matched_against,
                "score": match_score,
            })

        if status in ("new", "possible_fuzzy_duplicate"):
            seen_index.append(cur)

    if args.keep_duplicates:
        output_rows = annotated_rows
    else:
        output_rows = [r for r in annotated_rows if r["dedup_status"] in ("new", "possible_fuzzy_duplicate")]

    all_keys: list[str] = []
    for r in annotated_rows:
        for k in r.keys():
            if k not in all_keys:
                all_keys.append(k)
    if not all_keys:
        all_keys = ["entity_id", "entity_type", "name", "dedup_status", "dedup_match_ref", "dedup_score"]

    out_path = Path(args.output)
    write_csv(out_path, output_rows, all_keys)
    xlsx_written = False
    if not args.no_xlsx:
        xlsx_path = out_path.with_suffix(".xlsx")
        xlsx_written = write_xlsx(xlsx_path, output_rows, all_keys)

    report = {
        "input_total": len(incoming_rows),
        "existing_reference_count": len(existing_index),
        "global_dnc_file": str(dnc_path) if dnc_path else None,
        "global_dnc_entries_loaded": len(dnc_entries),
        "counts": counts,
        "output_rows_written": len(output_rows),
        "output_csv": str(out_path),
        "output_xlsx": str(out_path.with_suffix(".xlsx")) if xlsx_written else None,
        "blocked_entities": blocked_entities,
        "fuzzy_review_items": fuzzy_review_items,
    }
    if args.report:
        rep_path = Path(args.report)
        rep_path.parent.mkdir(parents=True, exist_ok=True)
        rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
