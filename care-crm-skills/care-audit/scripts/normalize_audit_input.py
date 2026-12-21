#!/usr/bin/env python3
"""
CARE Audit — Input Normalizer, Bias Stripper & Org-First Sharder.

Accepts CSV, JSON (including care-curate blind_handoff.json), or XLSX
(optional openpyxl), removes all subjective/priority fields, deduplicates
records, extracts affiliated organizations for org-first auditing, and writes
clean blind shards + manifest.json.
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


def clean(val: Any) -> str:
    if val is None:
        return ""
    text = str(val).replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    return re.sub(r"\s+", " ", text).strip()


def norm_key(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", clean(text).lower(), flags=re.UNICODE)
    tokens = [t for t in cleaned.split() if t and t not in LEGAL_SUFFIXES]
    return " ".join(tokens) if tokens else " ".join(cleaned.split())


def load_rows(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for k in ("entities", "records", "items", "candidates", "data"):
                if isinstance(raw.get(k), list):
                    raw = raw[k]
                    break
        if not isinstance(raw, list):
            raise ValueError(f"JSON input {path} must contain a list of entity objects.")
        return [r for r in raw if isinstance(r, dict)]

    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            rows = []
            for row in csv.DictReader(f):
                cleaned = {clean(k): clean(v) for k, v in row.items() if k is not None}
                if any(cleaned.values()):
                    rows.append(cleaned)
            return rows

    if suffix in (".xlsx", ".xlsm"):
        if openpyxl is None:
            raise RuntimeError("Reading .xlsx requires `openpyxl`. Install it or convert to UTF-8 CSV.")
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        it = ws.iter_rows(values_only=True)
        headers_raw = next(it, None)
        if not headers_raw:
            return []
        headers = [clean(h) or f"col_{i}" for i, h in enumerate(headers_raw)]
        rows = []
        for vals in it:
            r = {headers[i]: clean(vals[i] if i < len(vals) else "") for i in range(len(headers))}
            if any(r.values()):
                rows.append(r)
        return rows

    raise ValueError(f"Unsupported input format: {path.suffix}. Use .json, .csv, or .xlsx.")


def pick(row: dict[str, Any], keys: tuple[str, ...]) -> Any:
    lower = {str(k).lower(): v for k, v in row.items()}
    for k in keys:
        if k in row and row[k] not in (None, "", []):
            return row[k]
        if k.lower() in lower and lower[k.lower()] not in (None, "", []):
            return lower[k.lower()]
    return ""


def parse_list_field(val: Any) -> list[str]:
    if isinstance(val, list):
        return [clean(x) for x in val if clean(x)]
    text = clean(val)
    if not text:
        return []
    return [x.strip() for x in re.split(r"[,;|]", text) if x.strip()]


def chunk_list(items: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    if size <= 0:
        return [items] if items else []
    return [items[i : i + size] for i in range(0, len(items), size)]


def main() -> int:
    parser = argparse.ArgumentParser(description="Normalize audit inputs, strip bias fields, extract linked orgs, and create blind shards.")
    parser.add_argument("--input", required=True, help="Input file (.json, .csv, or .xlsx)")
    parser.add_argument("--output-dir", required=True, help="Output directory for normalized blind inputs")
    parser.add_argument("--shard-size", type=int, default=15, help="Max entities per blind shard (default: 15)")
    parser.add_argument("--no-extract-orgs", action="store_true", help="Do not auto-extract unique organizations from person rows")
    args = parser.parse_args()

    raw_rows = load_rows(Path(args.input))
    orgs: list[dict[str, Any]] = []
    people: list[dict[str, Any]] = []
    org_by_key: dict[str, dict[str, Any]] = {}
    seen_people: set[tuple[str, str]] = set()
    duplicates_skipped = 0

    def next_org_id() -> str:
        return f"ORG-{len(orgs) + 1:04d}"

    def next_per_id() -> str:
        return f"PER-{len(people) + 1:04d}"

    # Pass A: register explicit org rows first so people link cleanly to them
    pending_people_raw: list[dict[str, Any]] = []
    for idx, row in enumerate(raw_rows, start=1):
        name = clean(pick(row, ("name", "entity_name", "full_name", "organization_name", "名称", "姓名")))
        if not name:
            continue
        etype = clean(pick(row, ("entity_type", "type", "类型"))).lower()
        org_field = clean(pick(row, ("organization", "org", "affiliation", "机构", "所属机构")))
        role_field = clean(pick(row, ("role_or_title", "role", "title", "职务", "头衔")))
        if etype not in ("org", "person"):
            etype = "person" if (org_field or role_field) else "org"

        if etype == "org":
            okey = norm_key(name)
            if okey in org_by_key:
                duplicates_skipped += 1
                continue
            links: list[str] = []
            for url_val in parse_list_field(pick(row, ("public_links",))) + [
                clean(pick(row, ("official_url", "website", "url"))),
                clean(pick(row, ("source_url",))),
                clean(pick(row, ("contact_url",))),
            ]:
                if url_val and url_val.startswith(("http://", "https://")) and url_val not in links:
                    links.append(url_val)

            ourl_val = clean(pick(row, ("official_url", "website", "url")))
            uid_val = clean(pick(row, ("entity_uid",))) or compute_entity_uid("org", name, org_field, ourl_val or (links[0] if links else ""))
            entry = {
                "audit_id": next_org_id(),
                "entity_uid": uid_val,
                "source_entity_id": clean(pick(row, ("source_entity_id", "entity_id", "id"))) or f"SRC-{idx:04d}",
                "entity_type": "org",
                "name": name,
                "aliases": parse_list_field(pick(row, ("aliases", "alias", "别名"))),
                "country_or_region": clean(pick(row, ("country_or_region", "country", "region", "国家", "地区"))),
                "city": clean(pick(row, ("city", "城市"))),
                "organization": org_field,
                "role_or_title": role_field,
                "official_url": ourl_val,
                "public_links": links,
                "origin": "explicit_input",
                "linked_org_audit_id": None,
            }
            orgs.append(entry)
            org_by_key[okey] = entry
        else:
            pending_people_raw.append((idx, row))

    # Pass B: process people & optionally auto-extract missing affiliated organizations
    for idx, row in pending_people_raw:
        name = clean(pick(row, ("name", "entity_name", "full_name", "名称", "姓名")))
        org_field = clean(pick(row, ("organization", "org", "affiliation", "机构", "所属机构")))
        role_field = clean(pick(row, ("role_or_title", "role", "title", "职务", "头衔")))
        pkey = (norm_key(name), norm_key(org_field))
        if pkey in seen_people:
            duplicates_skipped += 1
            continue
        seen_people.add(pkey)

        linked_org_id = None
        if org_field:
            okey = norm_key(org_field)
            if okey in org_by_key:
                linked_org_id = org_by_key[okey]["audit_id"]
            elif not args.no_extract_orgs and okey not in ("independent", "freelance", "self employed", "none", "n a"):
                extracted = {
                    "audit_id": next_org_id(),
                    "entity_uid": compute_entity_uid("org", org_field, "", ""),
                    "source_entity_id": "",
                    "entity_type": "org",
                    "name": org_field,
                    "aliases": [],
                    "country_or_region": clean(pick(row, ("country_or_region", "country", "region", "国家", "地区"))),
                    "city": clean(pick(row, ("city", "城市"))),
                    "organization": "",
                    "role_or_title": "",
                    "official_url": "",
                    "public_links": [],
                    "origin": "extracted_from_person",
                    "linked_org_audit_id": None,
                }
                orgs.append(extracted)
                org_by_key[okey] = extracted
                linked_org_id = extracted["audit_id"]

        links = []
        for url_val in parse_list_field(pick(row, ("public_links",))) + [
            clean(pick(row, ("official_url", "website", "url"))),
            clean(pick(row, ("source_url",))),
            clean(pick(row, ("contact_url",))),
        ]:
            if url_val and url_val.startswith(("http://", "https://")) and url_val not in links:
                links.append(url_val)

        ourl_val = clean(pick(row, ("official_url", "website", "url")))
        uid_val = clean(pick(row, ("entity_uid",))) or compute_entity_uid("person", name, org_field, ourl_val or (links[0] if links else ""))
        people.append({
            "audit_id": next_per_id(),
            "entity_uid": uid_val,
            "source_entity_id": clean(pick(row, ("source_entity_id", "entity_id", "id"))) or f"SRC-{idx:04d}",
            "entity_type": "person",
            "name": name,
            "aliases": parse_list_field(pick(row, ("aliases", "alias", "别名"))),
            "country_or_region": clean(pick(row, ("country_or_region", "country", "region", "国家", "地区"))),
            "city": clean(pick(row, ("city", "城市"))),
            "organization": org_field,
            "role_or_title": role_field,
            "official_url": ourl_val,
            "public_links": links,
            "origin": "explicit_input",
            "linked_org_audit_id": linked_org_id,
        })

    out_dir = Path(args.output_dir)
    shards_dir = out_dir / "shards"
    shards_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "blind_orgs.json").write_text(json.dumps(orgs, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "blind_people.json").write_text(json.dumps(people, ensure_ascii=False, indent=2), encoding="utf-8")

    shard_files: list[str] = []
    for i, shard in enumerate(chunk_list(orgs, args.shard_size), start=1):
        p = shards_dir / f"orgs_shard_{i:02d}.json"
        p.write_text(json.dumps(shard, ensure_ascii=False, indent=2), encoding="utf-8")
        shard_files.append(str(p))
    for i, shard in enumerate(chunk_list(people, args.shard_size), start=1):
        p = shards_dir / f"people_shard_{i:02d}.json"
        p.write_text(json.dumps(shard, ensure_ascii=False, indent=2), encoding="utf-8")
        shard_files.append(str(p))

    manifest = {
        "schema_version": "care-audit-manifest/1.0",
        "bias_stripped": True,
        "input_rows": len(raw_rows),
        "duplicates_skipped": duplicates_skipped,
        "org_count": len(orgs),
        "org_extracted_count": sum(1 for o in orgs if o["origin"] == "extracted_from_person"),
        "person_count": len(people),
        "total_audit_entities": len(orgs) + len(people),
        "shard_size": args.shard_size,
        "shards": shard_files,
        "entities": {e["audit_id"]: e for e in orgs + people},
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "status": "ok",
        "org_count": manifest["org_count"],
        "org_extracted_count": manifest["org_extracted_count"],
        "person_count": manifest["person_count"],
        "duplicates_skipped": duplicates_skipped,
        "shards_created": len(shard_files),
        "manifest": str(manifest_path),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
