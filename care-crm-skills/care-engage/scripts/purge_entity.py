#!/usr/bin/env python3
"""
CARE Data Hygiene — Local Entity Record Purge Utility (stdlib-only).

Removes all locally stored records matching a given person or organization
across JSON and CSV files inside a CARE workspace directory (supports
GDPR/CCPA erasure requests and routine retention cleanup).

By default, if the entity is present in the Global Do-Not-Contact suppression
list (`~/.care/do_not_contact.json` or `--dnc-file`), a minimal suppression
entry is preserved so the person is not accidentally re-contacted in future
projects (standard marketing-suppression best practice). Pass
`--also-remove-from-dnc` to erase the DNC entry as well.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


def clean(val: Any) -> str:
    return "" if val is None else str(val).strip()


def norm_text(val: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]+", " ", clean(val).lower()).strip()


def norm_url(val: str) -> str:
    s = clean(val).lower()
    if not s:
        return ""
    if "://" not in s:
        s = "https://" + s
    p = urlparse(s)
    host = (p.netloc or "").split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return f"{host}{(p.path or '').rstrip('/')}" if host else ""


def record_matches(rec: dict[str, Any], uids: set[str], names: set[str], emails: set[str], urls: set[str]) -> bool:
    if not isinstance(rec, dict):
        return False
    for k in ("entity_uid", "target_id", "audit_id", "entity_id", "source_entity_id"):
        v = clean(rec.get(k)).lower()
        if v and v in uids:
            return True
    for k in ("name", "recipient_name", "entity_name", "full_name", "norm_name"):
        v = norm_text(str(rec.get(k) or ""))
        if v and v in names:
            return True
    for k in ("contact_email", "email", "contact_destination"):
        v = clean(rec.get(k)).lower()
        if v and "@" in v and v in emails:
            return True
    if isinstance(rec.get("emails"), list):
        for e in rec["emails"]:
            if clean(e).lower() in emails:
                return True
    for k in ("official_url", "source_url", "contact_url", "contact_destination"):
        u = norm_url(str(rec.get(k) or ""))
        if u and u in urls:
            return True
    if isinstance(rec.get("urls"), list):
        for u in rec["urls"]:
            if norm_url(str(u)) in urls:
                return True
    return False


def purge_json_file(path: Path, uids: set[str], names: set[str], emails: set[str], urls: set[str], dry_run: bool) -> int:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return 0
    removed = 0

    def filter_list(lst: list[Any]) -> list[Any]:
        nonlocal removed
        kept = []
        for item in lst:
            if isinstance(item, dict) and record_matches(item, uids, names, emails, urls):
                removed += 1
            else:
                kept.append(item)
        return kept

    if isinstance(data, list):
        data = filter_list(data)
    elif isinstance(data, dict):
        for list_key in ("contacts", "records", "entities", "targets", "drafts", "items", "blocked_entities", "entries", "results", "decisions", "open_commitments_alert", "unverified_them_commitments"):
            val = data.get(list_key)
            if isinstance(val, list):
                data[list_key] = filter_list(val)
            elif isinstance(val, dict) and list_key == "entities":
                new_map = {}
                for k, v in val.items():
                    if k.lower() in uids or (isinstance(v, dict) and record_matches(v, uids, names, emails, urls)):
                        removed += 1
                    else:
                        new_map[k] = v
                data[list_key] = new_map

    if removed > 0 and not dry_run:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return removed


def purge_csv_file(path: Path, uids: set[str], names: set[str], emails: set[str], urls: set[str], dry_run: bool) -> int:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = reader.fieldnames or []
            if not fieldnames:
                return 0
            rows = list(reader)
    except Exception:
        return 0

    kept = []
    removed = 0
    for r in rows:
        if record_matches(r, uids, names, emails, urls):
            removed += 1
        else:
            kept.append(r)

    if removed > 0 and not dry_run:
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(kept)
    return removed


def resolve_dnc_path(cli_path: str | None) -> Path:
    if cli_path:
        return Path(cli_path).expanduser()
    env_p = os.environ.get("CARE_DNC_FILE", "").strip()
    if env_p:
        return Path(env_p).expanduser()
    return Path.home() / ".care" / "do_not_contact.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Purge all local records for an entity across a CARE workspace (JSON/CSV).")
    parser.add_argument("--workspace", required=True, help="Workspace directory to scan and purge")
    parser.add_argument("--entity-uid", nargs="*", default=[], help="Persistent entity_uid(s) or target_id(s) to purge")
    parser.add_argument("--name", nargs="*", default=[], help="Exact person/organization name(s) to purge")
    parser.add_argument("--email", nargs="*", default=[], help="Email address(es) to purge")
    parser.add_argument("--url", nargs="*", default=[], help="Official or profile URL(s) to purge")
    parser.add_argument("--dnc-file", help="Global Do-Not-Contact JSON path (default: $CARE_DNC_FILE or ~/.care/do_not_contact.json)")
    parser.add_argument("--also-remove-from-dnc", action="store_true", help="Also remove matching entries from global Do-Not-Contact registry (default: preserve suppression tombstone)")
    parser.add_argument("--dry-run", action="store_true", help="Report matching files and counts without modifying any files")
    args = parser.parse_args()

    uids = {clean(x).lower() for x in args.entity_uid if clean(x)}
    names = {norm_text(x) for x in args.name if norm_text(x)}
    emails = {clean(x).lower() for x in args.email if clean(x)}
    urls = {norm_url(x) for x in args.url if norm_url(x)}

    if not (uids or names or emails or urls):
        print(json.dumps({"status": "error", "error": "Provide at least one selector: --entity-uid, --name, --email, or --url."}), file=sys.stderr)
        return 2

    ws = Path(args.workspace).expanduser()
    if not ws.exists():
        print(json.dumps({"status": "error", "error": f"Workspace not found: {ws}"}), file=sys.stderr)
        return 2

    per_file: dict[str, int] = {}
    total_removed = 0
    for fp in sorted(ws.rglob("*")):
        if not fp.is_file():
            continue
        suf = fp.suffix.lower()
        n = 0
        if suf == ".json":
            n = purge_json_file(fp, uids, names, emails, urls, args.dry_run)
        elif suf == ".csv":
            n = purge_csv_file(fp, uids, names, emails, urls, args.dry_run)
        if n > 0:
            per_file[str(fp)] = n
            total_removed += n

    dnc_removed = 0
    dnc_path = resolve_dnc_path(args.dnc_file)
    if args.also_remove_from_dnc and dnc_path.exists():
        dnc_removed = purge_json_file(dnc_path, uids, names, emails, urls, args.dry_run)

    print(json.dumps({
        "status": "ok",
        "dry_run": args.dry_run,
        "workspace": str(ws),
        "workspace_records_removed": total_removed,
        "files_modified": per_file,
        "global_dnc_action": "removed" if args.also_remove_from_dnc else "suppression_preserved",
        "global_dnc_records_removed": dnc_removed,
        "note": "Remember to also delete or regenerate any local .xlsx or .md exports if you need complete erasure.",
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
