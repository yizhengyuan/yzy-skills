#!/usr/bin/env python3
"""
CARE Curate -> Audit Blind Handoff Script.

Strips all subjective, evaluative, and outreach-priority fields (relevance_reason,
priority, bio_or_summary, notes, contact_email, track, etc.) and emits a clean,
bias-stripped JSON payload containing only objective identity anchors for
`care-audit`.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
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

STRIPPED_FIELDS_DOC = [
    "priority",
    "relevance_reason",
    "bio_or_summary",
    "track",
    "notes",
    "contact_email",
    "contact_channel_type",
    "verification_status",
]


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


def clean(val: Any) -> str:
    return "" if val is None else str(val).strip()


def norm_key(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", clean(text).lower(), flags=re.UNICODE)
    tokens = [t for t in cleaned.split() if t and t not in LEGAL_SUFFIXES]
    return " ".join(tokens) if tokens else " ".join(cleaned.split())


def extract_domain(url_or_email: str) -> str:
    val = clean(url_or_email).lower()
    if not val:
        return ""
    if "@" in val and "://" not in val:
        dom = val.split("@", 1)[1].strip()
    else:
        if "://" not in val:
            val = "https://" + val
        dom = (urlparse(val).netloc or "").lower().split(":")[0]
    if dom.startswith("www."):
        dom = dom[4:]
    return "" if dom in GENERIC_DOMAINS else dom


def compute_entity_uid(entity_type: str, name: str, org: str, url_or_email: str) -> str:
    etype = "person" if entity_type == "person" else "org"
    anchor = (norm_key(org) or extract_domain(url_or_email)) if etype == "person" else extract_domain(url_or_email)
    digest = hashlib.sha256(f"{etype}|{norm_key(name)}|{anchor}".encode("utf-8")).hexdigest()[:12]
    return f"care-{'per' if etype == 'person' else 'org'}-{digest}"


def load_rows(path: Path) -> list[dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            for k in ("records", "items", "entities", "candidates", "data"):
                if isinstance(data.get(k), list):
                    data = data[k]
                    break
        if not isinstance(data, list):
            raise ValueError("JSON input must be a list of objects.")
        return [{clean(k): clean(v) for k, v in row.items()} for row in data if isinstance(row, dict)]

    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return [{clean(k): clean(v) for k, v in row.items() if k is not None} for row in csv.DictReader(f) if any(clean(v) for v in row.values())]

    if suffix in (".xlsx", ".xlsm"):
        if openpyxl is None:
            raise RuntimeError("Reading .xlsx requires `openpyxl`. Convert to CSV or install openpyxl.")
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        it = ws.iter_rows(values_only=True)
        headers_raw = next(it, None)
        if not headers_raw:
            return []
        headers = [clean(h) or f"col_{i}" for i, h in enumerate(headers_raw)]
        out = []
        for vals in it:
            r = {headers[i]: clean(vals[i] if i < len(vals) else "") for i in range(len(headers))}
            if any(r.values()):
                out.append(r)
        return out

    raise ValueError(f"Unsupported format: {path.suffix}")


def get_first(row: dict[str, str], keys: tuple[str, ...]) -> str:
    lower = {k.lower(): v for k, v in row.items()}
    for k in keys:
        if row.get(k):
            return row[k]
        if lower.get(k.lower()):
            return lower[k.lower()]
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Strip evaluative/priority fields and emit blind JSON input for care-audit.")
    parser.add_argument("--input", required=True, help="Curated file (.csv, .json, or .xlsx)")
    parser.add_argument("--output", required=True, help="Blind handoff JSON output path")
    args = parser.parse_args()

    rows = load_rows(Path(args.input))
    blind_entities: list[dict[str, Any]] = []

    for idx, row in enumerate(rows, start=1):
        entity_type = get_first(row, ("entity_type", "type", "类型")).lower()
        if entity_type not in ("org", "person"):
            entity_type = "person" if get_first(row, ("organization", "role_or_title")) else "org"

        aliases_raw = get_first(row, ("aliases", "alias", "别名"))
        aliases = [a.strip() for a in aliases_raw.split(",") if a.strip()] if aliases_raw else []

        links: list[str] = []
        for k in ("official_url", "source_url", "contact_url", "website", "url"):
            u = get_first(row, (k,))
            if u and u.startswith(("http://", "https://")) and u not in links:
                links.append(u)

        name_val = get_first(row, ("name", "entity_name", "full_name", "名称", "姓名"))
        org_val = get_first(row, ("organization", "org", "affiliation", "机构", "所属机构"))
        ourl_val = get_first(row, ("official_url", "website", "url"))
        uid_val = get_first(row, ("entity_uid",)) or compute_entity_uid(entity_type, name_val, org_val, ourl_val or (links[0] if links else ""))

        blind_entities.append({
            "entity_uid": uid_val,
            "source_entity_id": get_first(row, ("entity_id", "id")) or f"SRC-{idx:04d}",
            "entity_type": entity_type,
            "name": name_val,
            "aliases": aliases,
            "country_or_region": get_first(row, ("country_or_region", "country", "region", "国家", "地区")),
            "city": get_first(row, ("city", "城市")),
            "organization": org_val,
            "role_or_title": get_first(row, ("role_or_title", "role", "title", "职务", "头衔")),
            "official_url": ourl_val,
            "public_links": links,
        })

    payload = {
        "schema_version": "care-blind-handoff/1.0",
        "bias_stripped": True,
        "excluded_subjective_fields": STRIPPED_FIELDS_DOC,
        "count": len(blind_entities),
        "entities": blind_entities,
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "status": "ok",
        "entities_exported": len(blind_entities),
        "output": str(out_path),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
