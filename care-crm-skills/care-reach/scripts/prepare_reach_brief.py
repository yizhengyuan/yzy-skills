#!/usr/bin/env python3
"""
CARE Reach — Audit-Gated Intake, Global DNC Blocker & Multi-Channel Router (stdlib-first).

Connects `care-audit` (`final_verdicts.json`), `care-curate` (public contact
channels), and the cross-project Global Do-Not-Contact registry
(`~/.care/do_not_contact.json` or `--dnc-file`) to produce a clean, draft-only
`reach_queue.json`:
  1. GLOBAL DNC HARD GATE: blocks any entity matching the cross-project
     Do-Not-Contact registry (`global_do_not_contact`) by persistent
     `entity_uid`, email, profile URL, or normalized name + organization.
  2. AUDIT HARD GATE: blocks `High Risk` entities and unapproved `Needs Review`
     entities unless explicitly approved via `--approved-ids` or `--allow-group-a`.
  3. STABLE PERSISTENT ID: uses deterministic `entity_uid` as `target_id` so
     multi-batch runs never collide on per-batch display IDs like `PER-0001`.
  4. Routes each admitted entity to a channel and initializes evidence-backed
     personalization anchor slots (`anchor_source_url`, `anchor_quote`,
     `anchor_verified: false`).
  5. Never sends any message; strictly prepares research & drafting briefs.
"""

from __future__ import annotations

import argparse
import csv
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


def clean(val: Any) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val).replace("\r", " ").replace("\n", " ")).strip()


def norm_key(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", clean(text).lower(), flags=re.UNICODE)
    tokens = [t for t in cleaned.split() if t and t not in LEGAL_SUFFIXES]
    return " ".join(tokens) if tokens else " ".join(cleaned.split())


def norm_name(val: str) -> str:
    return re.sub(r"[\s\-_（）()·•,，.。]+", "", clean(val).lower())


def normalize_email(email: str) -> str:
    val = clean(email).lower()
    return val if "@" in val else ""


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


def normalize_url_key(url: str) -> str:
    val = clean(url).lower()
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
    anchor = (norm_key(org) or extract_domain(url_or_email)) if etype == "person" else extract_domain(url_or_email)
    digest = hashlib.sha256(f"{etype}|{norm_key(name)}|{anchor}".encode("utf-8")).hexdigest()[:12]
    return f"care-{'per' if etype == 'person' else 'org'}-{digest}"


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


def match_global_dnc(
    entity_uid: str,
    name: str,
    org: str,
    email: str,
    urls: list[str],
    dnc_entries: list[dict[str, Any]],
) -> str:
    n_name = norm_key(name)
    n_org = norm_key(org)
    n_email = normalize_email(email)
    u_keys = [normalize_url_key(u) for u in urls if normalize_url_key(u)]

    for e in dnc_entries:
        e_uid = clean(e.get("entity_uid")).lower()
        if e_uid and entity_uid.lower() == e_uid:
            return f"uid:{e_uid}"
        e_emails = {normalize_email(x) for x in (e.get("emails") or []) if normalize_email(x)}
        if n_email and n_email in e_emails:
            return f"email:{n_email}"
        e_urls = {normalize_url_key(x) for x in (e.get("urls") or []) if normalize_url_key(x)}
        for uk in u_keys:
            if uk in e_urls:
                return f"url:{uk}"
        e_name = norm_key(str(e.get("norm_name") or e.get("name") or ""))
        e_org = norm_key(str(e.get("norm_org") or e.get("organization") or ""))
        if e_name and n_name == e_name:
            if not e_org or not n_org or n_org == e_org:
                return f"name:{e.get('name') or e_name}"
    return ""


def load_table(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for k in ("records", "entities", "items", "candidates", "data"):
                if isinstance(raw.get(k), list):
                    raw = raw[k]
                    break
        if not isinstance(raw, list):
            raise ValueError(f"JSON file {path} must contain a list of records.")
        return [r for r in raw if isinstance(r, dict)]

    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return [{clean(k): clean(v) for k, v in r.items() if k is not None} for r in csv.DictReader(f) if any(clean(v) for v in r.values())]

    if suffix in (".xlsx", ".xlsm"):
        if openpyxl is None:
            raise RuntimeError("Reading .xlsx requires `openpyxl`. Install it or provide CSV/JSON.")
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


def pick(row: dict[str, Any], keys: tuple[str, ...]) -> str:
    lower = {str(k).lower(): v for k, v in row.items()}
    for k in keys:
        if k in row and clean(row[k]):
            return clean(row[k])
        if k.lower() in lower and clean(lower[k.lower()]):
            return clean(lower[k.lower()])
    return ""


def detect_channel(contact_email: str, contact_url: str, official_url: str, channel_type: str, default_email_mode: str) -> tuple[str, bool, str]:
    """Return (recommended_channel, requires_warmup, destination_hint)."""
    ctype = channel_type.lower()
    urls_blob = " ".join([contact_url, official_url]).lower()

    if contact_email:
        is_formal = any(tok in contact_email.lower() for tok in (".ac.", ".edu", ".gov", "office@", "editorial@", "press@", "secretariat@"))
        ch = "email_formal" if (is_formal or default_email_mode == "email_formal") else "email_direct"
        return ch, False, contact_email

    if "public_wechat" in ctype or "wechat" in ctype:
        return "wechat", False, contact_url or "public_wechat_biz (check curate notes)"
    if "xiaohongshu.com" in urls_blob or "xhslink.com" in urls_blob or "xiaohongshu" in ctype:
        return "xiaohongshu_dm", True, contact_url or official_url
    if "douyin.com" in urls_blob or "bilibili.com" in urls_blob or "douyin" in ctype:
        return "douyin_dm", True, contact_url or official_url
    if "linkedin.com" in urls_blob or "linkedin" in ctype:
        return "linkedin", True, contact_url or official_url
    if "x.com/" in urls_blob or "twitter.com/" in urls_blob or "twitter" in ctype:
        return "x_dm", True, contact_url or official_url
    if "instagram.com" in urls_blob or "instagram" in ctype:
        return "instagram_dm", True, contact_url or official_url

    return default_email_mode, False, contact_url or official_url or "manual_contact_lookup_needed"


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply global DNC + care-audit gates and prepare multi-channel outreach brief queue.")
    parser.add_argument("--audit", help="final_verdicts.json from care-audit merge_audit_verdicts.py")
    parser.add_argument("--curate", help="Optional curated list (.csv, .json, .xlsx) to join public contact channels")
    parser.add_argument("--input", help="Standalone prospect list (.csv, .json, .xlsx) when not using --audit (requires --skip-audit-gate)")
    parser.add_argument("--skip-audit-gate", action="store_true", help="Explicitly acknowledge bypassing care-audit gate for standalone pre-cleared lists")
    parser.add_argument("--dnc-file", help="Global Do-Not-Contact JSON path (default: $CARE_DNC_FILE or ~/.care/do_not_contact.json)")
    parser.add_argument("--no-global-dnc", action="store_true", help="Disable global Do-Not-Contact check (not recommended)")
    parser.add_argument("--approved-ids", nargs="*", default=[], help="Audit IDs or persistent entity_uids of Needs Review entities explicitly approved by human reviewer")
    parser.add_argument("--allow-group-a", action="store_true", help="Admit Needs Review Group A (conditional clearance) entities")
    parser.add_argument("--include-extracted-orgs", action="store_true", help="Include orgs auto-extracted only for audit propagation (default: skip)")
    parser.add_argument("--default-email-mode", choices=("email_direct", "email_formal"), default="email_direct", help="Default email tone when email is present")
    parser.add_argument("--default-scenario", default="partnership_bd", help="Default scenario playbook key")
    parser.add_argument("--output", required=True, help="Output reach_queue.json path")
    args = parser.parse_args()

    if not args.audit and not args.input:
        raise SystemExit("Provide --audit <final_verdicts.json> (recommended) or --input <file> --skip-audit-gate.")
    if args.input and not args.audit and not args.skip_audit_gate:
        raise SystemExit("Refusing to bypass care-audit without explicit --skip-audit-gate flag.")

    dnc_path = resolve_dnc_path(args.dnc_file, args.no_global_dnc)
    dnc_entries = load_global_dnc(dnc_path)

    curate_by_uid: dict[str, dict[str, Any]] = {}
    curate_by_id: dict[str, dict[str, Any]] = {}
    curate_by_name: dict[str, dict[str, Any]] = {}
    if args.curate and Path(args.curate).exists():
        for row in load_table(Path(args.curate)):
            euid = pick(row, ("entity_uid",))
            eid = pick(row, ("entity_id", "source_entity_id", "id"))
            nm = norm_name(pick(row, ("name", "entity_name", "full_name")))
            if euid:
                curate_by_uid[euid] = row
            if eid:
                curate_by_id[eid] = row
            if nm:
                curate_by_name[nm] = row

    approved_set = {x.strip() for x in args.approved_ids if x.strip()}
    admitted: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []

    if args.audit:
        audit_data = json.loads(Path(args.audit).read_text(encoding="utf-8"))
        records = audit_data.get("records") if isinstance(audit_data, dict) else audit_data
        for rec in records or []:
            aid = clean(rec.get("audit_id"))
            origin = clean(rec.get("origin"))
            if origin == "extracted_from_person" and not args.include_extracted_orgs:
                continue

            verdict = clean(rec.get("final_verdict"))
            rgroup = clean(rec.get("review_group"))
            name = clean(rec.get("name"))
            org = clean(rec.get("organization"))
            etype = clean(rec.get("entity_type")) or "person"
            src_id = clean(rec.get("source_entity_id"))
            cur = curate_by_uid.get(clean(rec.get("entity_uid"))) or curate_by_id.get(src_id) or curate_by_name.get(norm_name(name)) or {}
            email = pick(cur, ("contact_email", "email"))
            curl = pick(cur, ("contact_url",))
            ourl = clean(rec.get("official_url")) or pick(cur, ("official_url", "website", "url"))
            surl = pick(cur, ("source_url",))
            euid = clean(rec.get("entity_uid")) or pick(cur, ("entity_uid",)) or compute_entity_uid(etype, name, org, ourl or email)

            dnc_hit = match_global_dnc(euid, name, org, email, [ourl, curl, surl], dnc_entries)
            if dnc_hit:
                blocked.append({
                    "target_id": euid,
                    "audit_id": aid,
                    "name": name,
                    "reason": "global_do_not_contact",
                    "key_finding": f"Matched global Do-Not-Contact registry ({dnc_hit}).",
                })
                continue

            if verdict == "High Risk":
                blocked.append({"target_id": euid, "audit_id": aid, "name": name, "reason": "audit_high_risk_blocked", "key_finding": clean(rec.get("key_finding"))})
                continue
            if verdict == "Needs Review":
                is_approved = (aid in approved_set) or (euid in approved_set) or (args.allow_group_a and rgroup == "A")
                if not is_approved:
                    blocked.append({"target_id": euid, "audit_id": aid, "name": name, "reason": f"audit_needs_review_unapproved (Group {rgroup or 'B'})", "key_finding": clean(rec.get("key_finding"))})
                    continue
            elif verdict != "Pass":
                blocked.append({"target_id": euid, "audit_id": aid, "name": name, "reason": f"unrecognized_verdict:{verdict}"})
                continue

            ctype = pick(cur, ("contact_channel_type",))
            channel, warmup, dest = detect_channel(email, curl, ourl, ctype, args.default_email_mode)

            admitted.append({
                "target_id": euid,
                "entity_uid": euid,
                "batch_audit_id": aid,
                "source_entity_id": src_id,
                "entity_type": etype,
                "recipient_name": name,
                "organization": org,
                "role_or_title": clean(rec.get("role_or_title")),
                "country_or_region": clean(rec.get("country_or_region")),
                "city": clean(rec.get("city")),
                "audit_verdict": verdict,
                "audit_review_group": rgroup or None,
                "audit_caution_note": clean(rec.get("org_propagation_note") or (rec.get("key_finding") if verdict == "Needs Review" else "")),
                "recommended_channel": channel,
                "recommended_scenario": args.default_scenario,
                "requires_warmup": warmup,
                "contact_destination": dest,
                "public_context_hints": {
                    "official_url": ourl,
                    "source_url": surl,
                    "bio_or_summary": pick(cur, ("bio_or_summary",)),
                    "relevance_reason": pick(cur, ("relevance_reason",)),
                },
                "personalization_anchors_to_verify": {
                    "recent_work_or_post": "",
                    "specific_observation": "",
                    "shared_question": "",
                    "anchor_source_url": "",
                    "anchor_quote": "",
                    "anchor_verified": False,
                },
            })
    else:
        for idx, row in enumerate(load_table(Path(args.input)), start=1):
            name = pick(row, ("name", "recipient_name", "entity_name", "full_name"))
            if not name:
                continue
            org = pick(row, ("organization", "org", "affiliation"))
            etype = pick(row, ("entity_type", "type")) or "person"
            email = pick(row, ("contact_email", "email"))
            curl = pick(row, ("contact_url",))
            ourl = pick(row, ("official_url", "website", "url"))
            surl = pick(row, ("source_url",))
            src_id = pick(row, ("target_id", "audit_id", "entity_id", "id")) or f"TGT-{idx:04d}"
            euid = pick(row, ("entity_uid",)) or compute_entity_uid(etype, name, org, ourl or email)

            dnc_hit = match_global_dnc(euid, name, org, email, [ourl, curl, surl], dnc_entries)
            if dnc_hit:
                blocked.append({
                    "target_id": euid,
                    "audit_id": src_id,
                    "name": name,
                    "reason": "global_do_not_contact",
                    "key_finding": f"Matched global Do-Not-Contact registry ({dnc_hit}).",
                })
                continue

            ctype = pick(row, ("contact_channel_type",))
            channel, warmup, dest = detect_channel(email, curl, ourl, ctype, args.default_email_mode)
            admitted.append({
                "target_id": euid,
                "entity_uid": euid,
                "batch_audit_id": src_id,
                "source_entity_id": src_id,
                "entity_type": etype,
                "recipient_name": name,
                "organization": org,
                "role_or_title": pick(row, ("role_or_title", "role", "title")),
                "country_or_region": pick(row, ("country_or_region", "country", "region")),
                "city": pick(row, ("city",)),
                "audit_verdict": "SKIPPED_BY_USER_FLAG",
                "audit_review_group": None,
                "audit_caution_note": "",
                "recommended_channel": channel,
                "recommended_scenario": args.default_scenario,
                "requires_warmup": warmup,
                "contact_destination": dest,
                "public_context_hints": {
                    "official_url": ourl,
                    "source_url": surl,
                    "bio_or_summary": pick(row, ("bio_or_summary",)),
                    "relevance_reason": pick(row, ("relevance_reason",)),
                },
                "personalization_anchors_to_verify": {
                    "recent_work_or_post": "",
                    "specific_observation": "",
                    "shared_question": "",
                    "anchor_source_url": "",
                    "anchor_quote": "",
                    "anchor_verified": False,
                },
            })

    channel_counts: dict[str, int] = {}
    for item in admitted:
        ch = item["recommended_channel"]
        channel_counts[ch] = channel_counts.get(ch, 0) + 1

    payload = {
        "schema_version": "care-reach-queue/1.1",
        "draft_only": True,
        "audit_gate_enforced": bool(args.audit),
        "global_dnc_file": str(dnc_path) if dnc_path else None,
        "global_dnc_entries_loaded": len(dnc_entries),
        "summary": {
            "admitted_count": len(admitted),
            "blocked_count": len(blocked),
            "blocked_global_dnc_count": sum(1 for b in blocked if b.get("reason") == "global_do_not_contact"),
            "requires_warmup_count": sum(1 for x in admitted if x["requires_warmup"]),
            "by_channel": channel_counts,
        },
        "blocked_entities": blocked,
        "targets": admitted,
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({"status": "ok", "output": str(out_path), "summary": payload["summary"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
