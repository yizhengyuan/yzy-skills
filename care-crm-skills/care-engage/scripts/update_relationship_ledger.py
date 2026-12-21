#!/usr/bin/env python3
"""
CARE Engage — Stateful Relationship Ledger, Commitment Tracker, Global DNC Sync & Feedback Engine (stdlib-first).

Tracks post-outreach threads across email and social channels while enforcing
CARE's relationship-respect guardrails:
  1. Strict Input Validation (fail-fast exit code 2): invalid `status`,
     missing/invalid `last_touch_date`, unknown `channel`, or invalid
     commitment `owner`/`status` abort immediately instead of silently
     defaulting into follow-up queues.
  2. Config-Driven Cadence (`--config engage_config.yaml`): reads per-channel
     `max_followups`, `intervals_days`, and dormant care intervals from YAML/JSON.
  3. Cross-Project Global Do-Not-Contact Sync (`~/.care/do_not_contact.json` or
     `--dnc-file`): reads global opt-outs on startup and writes every
     `hard_opt_out` contact permanently into the global suppression list.
  4. Stable Persistent ID (`entity_uid`) keyed cleanly across batches.
  5. Quote-Backed Commitment Ledger (`owner: us | them`, `what`, `due_date`,
     `source_quote`, `status: open | done | cancelled`) — flags unverified
     `them` commitments lacking a verbatim `source_quote`.
  6. Closed-Loop Feedback (`curate_feedback_summary.md`) back to Stage 1.

Outputs:
  - relationship_ledger.json
  - today_action_queue.json
  - relationship_ledger.csv (+ optional .xlsx when `openpyxl` is installed)
  - engage_brief.md
  - curate_feedback_summary.md
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

try:
    import openpyxl  # type: ignore
except ImportError:
    openpyxl = None

DEFAULT_CADENCE: dict[str, list[int]] = {
    "email_direct": [4, 6, 8],      # max 3 follow-ups
    "email_formal": [6, 10],        # max 2 follow-ups
    "linkedin": [5, 9],             # max 2 follow-ups
    "x_dm": [4],                    # max 1 follow-up
    "instagram_dm": [4],            # max 1 follow-up
    "xiaohongshu_dm": [5],          # max 1 follow-up
    "douyin_dm": [5],               # max 1 follow-up
    "wechat": [4],                  # max 1 follow-up
}

VALID_STATUSES = {
    "positive_ready",
    "curious_asking_info",
    "delegated_to_colleague",
    "timing_not_now",
    "polite_decline",
    "silent_no_reply",
    "closed_no_reply",
    "hard_opt_out",
    "active_or_dormant_tie",
}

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

REASON_HINTS: dict[str, str] = {
    "topic_mismatch": "Tighten domain keywords or add negative exclusions in care-curate project_profile.yaml.",
    "timing_conflict": "Keep persona; shift outreach lead time earlier for this segment's calendar cycle.",
    "wrong_contact_or_role": "Adjust target seniority/title in care-curate (e.g., editors/program leads instead of C-suite).",
    "channel_unresponsive": "Test an alternate primary channel (e.g., social warm-up or direct desk email) for this segment.",
    "capacity_or_policy": "Flag this institution class as lower priority or prefer warm introductions.",
    "other": "Review contact notes manually during batch retrospective.",
}

CSV_COLUMNS = [
    "target_id",
    "recipient_name",
    "organization",
    "channel",
    "contact_destination",
    "status",
    "do_not_contact",
    "followups_sent",
    "max_followups",
    "last_touch_date",
    "due_date",
    "priority",
    "next_action",
    "open_us_commitments",
    "missing_info",
    "outcome_reason",
    "last_reply_summary",
    "notes",
]


class LedgerValidationError(ValueError):
    """Raised when input records violate strict CARE Engage schema guarantees."""


def clean(val: Any) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val).replace("\r", " ").replace("\n", " ")).strip()


def parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    return clean(val).lower() in ("true", "1", "yes", "y", "on")


def parse_date(val: str) -> date | None:
    s = clean(val)
    if not s:
        return None
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", s[:10]):
        return None
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def norm_key(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", clean(text).lower(), flags=re.UNICODE)
    tokens = [t for t in cleaned.split() if t and t not in LEGAL_SUFFIXES]
    return " ".join(tokens) if tokens else " ".join(cleaned.split())


def normalize_email(val: str) -> str:
    s = clean(val).lower()
    return s if "@" in s else ""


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


def compute_entity_uid(name: str, org: str, dest: str) -> str:
    anchor = norm_key(org) or extract_domain(dest)
    digest = hashlib.sha256(f"person|{norm_key(name)}|{anchor}".encode("utf-8")).hexdigest()[:12]
    return f"care-per-{digest}"


def parse_engage_config(path: Path | None) -> dict[str, Any]:
    """Stdlib parser for engage_config.yaml or .json (channel_cadence + relationship_care)."""
    cadence: dict[str, list[int]] = {k: list(v) for k, v in DEFAULT_CADENCE.items()}
    care = {"timing_not_now_recheck_days": 90, "dormant_tie_ping_days": 120}

    if not path or not path.exists():
        return {"cadence": cadence, "care": care}

    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        raw = json.loads(text)
        ch_raw = raw.get("channel_cadence") or {}
        for ch, spec in ch_raw.items():
            if not isinstance(spec, dict):
                continue
            ch_key = clean(ch).lower()
            base = list(cadence.get(ch_key, [5]))
            intervals = [int(x) for x in spec["intervals_days"]] if isinstance(spec.get("intervals_days"), list) and spec["intervals_days"] else base
            max_fu = int(spec["max_followups"]) if spec.get("max_followups") is not None else len(intervals)
            cadence[ch_key] = _fit_intervals(intervals, max_fu)
        rc = raw.get("relationship_care") or {}
        if rc.get("timing_not_now_recheck_days"):
            care["timing_not_now_recheck_days"] = int(rc["timing_not_now_recheck_days"])
        if rc.get("dormant_tie_ping_days"):
            care["dormant_tie_ping_days"] = int(rc["dormant_tie_ping_days"])
        return {"cadence": cadence, "care": care}

    # Lightweight zero-dependency YAML parser for engage_config.yaml
    section = ""
    current_ch = ""
    parsed_ch: dict[str, dict[str, Any]] = {}
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if indent == 0 and stripped.endswith(":"):
            section = stripped[:-1].strip()
            current_ch = ""
            continue
        if section == "channel_cadence":
            if indent == 2 and stripped.endswith(":"):
                current_ch = stripped[:-1].strip().lower()
                parsed_ch.setdefault(current_ch, {})
                continue
            if current_ch and indent >= 4:
                m_max = re.match(r"^max_followups:\s*(\d+)\s*$", stripped)
                if m_max:
                    parsed_ch[current_ch]["max_followups"] = int(m_max.group(1))
                    continue
                m_int = re.match(r"^intervals_days:\s*\[([^\]]*)\]\s*$", stripped)
                if m_int:
                    nums = [int(x.strip()) for x in m_int.group(1).split(",") if x.strip().isdigit()]
                    if nums:
                        parsed_ch[current_ch]["intervals_days"] = nums
                    continue
        elif section == "relationship_care" and indent >= 2:
            m_kv = re.match(r"^([A-Za-z0-9_]+):\s*(\d+)\s*$", stripped)
            if m_kv and m_kv.group(1) in care:
                care[m_kv.group(1)] = int(m_kv.group(2))

    for ch_key, spec in parsed_ch.items():
        base = list(cadence.get(ch_key, [5]))
        intervals = spec.get("intervals_days") or base
        max_fu = spec.get("max_followups") if "max_followups" in spec else len(intervals)
        cadence[ch_key] = _fit_intervals(intervals, max_fu)

    return {"cadence": cadence, "care": care}


def _fit_intervals(intervals: list[int], max_fu: int) -> list[int]:
    if max_fu <= 0:
        return []
    if not intervals:
        return [5] * max_fu
    if len(intervals) >= max_fu:
        return intervals[:max_fu]
    return intervals + [intervals[-1]] * (max_fu - len(intervals))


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


def match_global_dnc(contact: dict[str, Any], dnc_entries: list[dict[str, Any]]) -> bool:
    uid = clean(contact.get("entity_uid") or contact.get("target_id")).lower()
    n_name = norm_key(str(contact.get("recipient_name") or ""))
    n_org = norm_key(str(contact.get("organization") or ""))
    dest = clean(contact.get("contact_destination"))
    email = normalize_email(dest)
    u_key = normalize_url_key(dest) if not email and dest else ""

    for e in dnc_entries:
        e_uid = clean(e.get("entity_uid")).lower()
        if e_uid and uid == e_uid:
            return True
        e_emails = {normalize_email(x) for x in (e.get("emails") or []) if normalize_email(x)}
        if email and email in e_emails:
            return True
        e_urls = {normalize_url_key(x) for x in (e.get("urls") or []) if normalize_url_key(x)}
        if u_key and u_key in e_urls:
            return True
        e_name = norm_key(str(e.get("norm_name") or e.get("name") or ""))
        e_org = norm_key(str(e.get("norm_org") or e.get("organization") or ""))
        if e_name and n_name == e_name:
            if not e_org or not n_org or n_org == e_org:
                return True
    return False


def sync_global_dnc(path: Path | None, existing_entries: list[dict[str, Any]], contacts: list[dict[str, Any]], as_of: date) -> int:
    if not path:
        return 0
    by_key: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    def entry_key(e: dict[str, Any]) -> str:
        uid = clean(e.get("entity_uid")).lower()
        if uid:
            return f"uid:{uid}"
        return f"name:{norm_key(str(e.get('norm_name') or e.get('name') or ''))}|{norm_key(str(e.get('norm_org') or e.get('organization') or ''))}"

    for e in existing_entries:
        k = entry_key(e)
        by_key[k] = dict(e)
        order.append(k)

    added_or_updated = 0
    for c in contacts:
        if not (parse_bool(c.get("do_not_contact")) or clean(c.get("status")) == "hard_opt_out"):
            continue
        uid = clean(c.get("entity_uid") or c.get("target_id"))
        name = clean(c.get("recipient_name"))
        org = clean(c.get("organization"))
        dest = clean(c.get("contact_destination"))
        emails = [normalize_email(dest)] if normalize_email(dest) else []
        urls = [dest] if (dest and not emails and ("." in dest or "://" in dest)) else []
        new_e = {
            "entity_uid": uid,
            "name": name,
            "norm_name": norm_key(name),
            "organization": org,
            "norm_org": norm_key(org),
            "emails": emails,
            "urls": urls,
            "recorded_at": as_of.isoformat(),
            "reason": "hard_opt_out",
        }
        k = entry_key(new_e)
        if k in by_key:
            cur = by_key[k]
            cur["emails"] = sorted(set((cur.get("emails") or []) + emails))
            cur["urls"] = sorted(set((cur.get("urls") or []) + urls))
            if name and not cur.get("name"):
                cur["name"] = name
                cur["norm_name"] = norm_key(name)
            if org and not cur.get("organization"):
                cur["organization"] = org
                cur["norm_org"] = norm_key(org)
        else:
            by_key[k] = new_e
            order.append(k)
        added_or_updated += 1

    if added_or_updated > 0 or path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": "care-global-dnc/1.0",
            "updated_at": as_of.isoformat(),
            "entries": [by_key[k] for k in order],
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(order)


def validate_status(raw_status: Any, tid: str) -> str:
    st = clean(raw_status).lower()
    if st not in VALID_STATUSES:
        hint = " Did you mean 'hard_opt_out'?" if any(tok in st for tok in ("opt", "unsub", "dnc", "stop", "remove", "block", "退订", "勿扰")) else ""
        raise LedgerValidationError(
            f"Invalid status '{raw_status}' for target_id '{tid}'. Allowed: {sorted(VALID_STATUSES)}.{hint}"
        )
    return st


def validate_channel(raw_channel: Any, tid: str, cadence: dict[str, list[int]]) -> str:
    ch = clean(raw_channel).lower()
    if ch not in cadence:
        raise LedgerValidationError(
            f"Unknown channel '{raw_channel}' for target_id '{tid}'. Allowed channels: {sorted(cadence.keys())}."
        )
    return ch


def validate_last_touch_date(raw_dt: Any, tid: str) -> date:
    dt = parse_date(str(raw_dt or ""))
    if dt is None:
        raise LedgerValidationError(
            f"Missing or invalid last_touch_date '{raw_dt}' for target_id '{tid}'. Expected YYYY-MM-DD."
        )
    return dt


def normalize_missing_info(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, list):
        return [clean(x) for x in val if clean(x)]
    s = clean(val)
    if not s:
        return []
    return [p.strip() for p in re.split(r"[;；|]+", s) if p.strip()]


def normalize_commitments(raw: Any, tid: str) -> list[dict[str, Any]]:
    if not raw:
        return []
    if not isinstance(raw, list):
        raise LedgerValidationError(f"`commitments` for target_id '{tid}' must be a list.")
    out: list[dict[str, Any]] = []
    for idx, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise LedgerValidationError(f"Commitment #{idx} for target_id '{tid}' must be an object.")
        what = clean(item.get("what"))
        if not what:
            raise LedgerValidationError(f"Commitment #{idx} for target_id '{tid}' is missing `what`.")
        owner = clean(item.get("owner")).lower()
        if owner not in ("us", "them"):
            raise LedgerValidationError(
                f"Invalid commitment owner '{item.get('owner')}' on commitment #{idx} for target_id '{tid}'. Expected 'us' or 'them'."
            )
        st = clean(item.get("status") or "open").lower()
        if st not in ("open", "done", "cancelled"):
            raise LedgerValidationError(
                f"Invalid commitment status '{item.get('status')}' on commitment #{idx} for target_id '{tid}'. Expected 'open', 'done', or 'cancelled'."
            )
        due = clean(item.get("due_date"))
        if due and parse_date(due) is None:
            raise LedgerValidationError(
                f"Invalid commitment due_date '{due}' on commitment #{idx} for target_id '{tid}'. Expected YYYY-MM-DD."
            )
        quote = clean(item.get("source_quote"))
        ev_status = "unverified_missing_quote" if (owner == "them" and not quote) else "verified"
        out.append({
            "owner": owner,
            "what": what,
            "due_date": due,
            "source_quote": quote,
            "status": st,
            "evidence_status": ev_status,
        })
    return out


def merge_commitments(existing: list[dict[str, Any]], incoming: list[dict[str, Any]], tid: str) -> list[dict[str, Any]]:
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    order: list[tuple[str, str]] = []
    for c in normalize_commitments(existing, tid):
        k = (c["owner"], c["what"].lower())
        by_key[k] = c
        order.append(k)
    for c in normalize_commitments(incoming, tid):
        k = (c["owner"], c["what"].lower())
        if k in by_key:
            merged = dict(by_key[k])
            if c["due_date"]:
                merged["due_date"] = c["due_date"]
            if c["source_quote"]:
                merged["source_quote"] = c["source_quote"]
            merged["status"] = c["status"]
            merged["evidence_status"] = "unverified_missing_quote" if (merged["owner"] == "them" and not merged["source_quote"]) else "verified"
            by_key[k] = merged
        else:
            by_key[k] = c
            order.append(k)
    return [by_key[k] for k in order]


def normalize_referrals(raw: Any) -> list[dict[str, str]]:
    if not raw or not isinstance(raw, list):
        return []
    out: list[dict[str, str]] = []
    for item in raw:
        if isinstance(item, str) and clean(item):
            out.append({"name": clean(item), "organization": "", "context": "", "source_quote": ""})
        elif isinstance(item, dict) and (clean(item.get("name")) or clean(item.get("organization"))):
            out.append({
                "name": clean(item.get("name")),
                "organization": clean(item.get("organization")),
                "context": clean(item.get("context")),
                "source_quote": clean(item.get("source_quote")),
            })
    return out


def merge_referrals(existing: list[dict[str, str]], incoming: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: dict[tuple[str, str], dict[str, str]] = {}
    order: list[tuple[str, str]] = []
    for r in normalize_referrals(existing) + normalize_referrals(incoming):
        k = (r["name"].lower(), r["organization"].lower())
        if k not in seen:
            seen[k] = r
            order.append(k)
        else:
            for f in ("context", "source_quote"):
                if r[f] and not seen[k][f]:
                    seen[k][f] = r[f]
    return [seen[k] for k in order]


def load_list_file(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for k in ("contacts", "updates", "records", "drafts", "items", "data"):
                if isinstance(raw.get(k), list):
                    raw = raw[k]
                    break
        return [r for r in raw if isinstance(r, dict)] if isinstance(raw, list) else []
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return [{clean(k): clean(v) for k, v in r.items() if k is not None} for r in csv.DictReader(f) if any(clean(v) for v in r.values())]
    raise ValueError(f"Unsupported file format: {path.suffix}. Use .json or .csv.")


def compute_next_state(contact: dict[str, Any], as_of: date, cadence: dict[str, list[int]], care_cfg: dict[str, int]) -> dict[str, Any]:
    tid = clean(contact.get("target_id")) or "<missing_target_id>"
    channel = validate_channel(contact.get("channel") or "email_direct", tid, cadence)
    intervals = cadence[channel]
    max_fu = len(intervals)
    followups_sent = int(contact.get("followups_sent") or 0)
    status = validate_status(contact.get("status"), tid)
    last_dt = validate_last_touch_date(contact.get("last_touch_date"), tid)

    dnc = parse_bool(contact.get("do_not_contact")) or status == "hard_opt_out"
    if dnc:
        status = "hard_opt_out"
        contact["do_not_contact"] = True
        contact["status"] = status
        return {
            "max_followups": max_fu,
            "priority": "BLOCKED_DNC",
            "next_action": "permanent_do_not_contact",
            "due_date": "",
            "is_due_today": False,
            "days_overdue": 0,
        }

    ooo_dt = parse_date(contact.get("ooo_return_date", ""))
    dormant_dt = parse_date(contact.get("dormant_ping_date", ""))

    # Priority P0: active incoming replies needing prompt human response
    if status == "positive_ready":
        return {"max_followups": max_fu, "priority": "P0_REPLY_NOW", "next_action": "send_concrete_next_step", "due_date": as_of.isoformat(), "is_due_today": True, "days_overdue": max(0, (as_of - last_dt).days)}
    if status == "curious_asking_info":
        return {"max_followups": max_fu, "priority": "P0_REPLY_NOW", "next_action": "answer_precisely_and_nudge", "due_date": as_of.isoformat(), "is_due_today": True, "days_overdue": max(0, (as_of - last_dt).days)}
    if status == "delegated_to_colleague":
        return {"max_followups": max_fu, "priority": "P0_REPLY_NOW", "next_action": "thank_and_handoff_new_contact", "due_date": as_of.isoformat(), "is_due_today": True, "days_overdue": max(0, (as_of - last_dt).days)}

    if status == "polite_decline":
        acknowledged = parse_bool(contact.get("decline_acknowledged", False))
        if not acknowledged:
            return {"max_followups": max_fu, "priority": "P1_GRACEFUL_REPLY", "next_action": "graceful_decline_and_bridge", "due_date": as_of.isoformat(), "is_due_today": True, "days_overdue": max(0, (as_of - last_dt).days)}
        return {"max_followups": max_fu, "priority": "ARCHIVED", "next_action": "archived_declined_bridge", "due_date": "", "is_due_today": False, "days_overdue": 0}

    if status == "timing_not_now":
        target_dt = dormant_dt or (last_dt + timedelta(days=care_cfg["timing_not_now_recheck_days"]))
        contact["dormant_ping_date"] = target_dt.isoformat()
        due_now = as_of >= target_dt
        return {"max_followups": max_fu, "priority": "P2_DORMANT_PING" if due_now else "PARKED", "next_action": "gentle_recheck_new_cycle" if due_now else "wait_for_recheck_date", "due_date": target_dt.isoformat(), "is_due_today": due_now, "days_overdue": max(0, (as_of - target_dt).days)}

    if status == "active_or_dormant_tie":
        target_dt = dormant_dt or (last_dt + timedelta(days=care_cfg["dormant_tie_ping_days"]))
        contact["dormant_ping_date"] = target_dt.isoformat()
        due_now = as_of >= target_dt
        return {"max_followups": max_fu, "priority": "P2_DORMANT_PING" if due_now else "WARM_ACTIVE", "next_action": "send_zero_ask_ping" if due_now else "maintain_organically", "due_date": target_dt.isoformat(), "is_due_today": due_now, "days_overdue": max(0, (as_of - target_dt).days)}

    if status == "closed_no_reply":
        return {"max_followups": max_fu, "priority": "ARCHIVED", "next_action": "stop_archive_closed", "due_date": "", "is_due_today": False, "days_overdue": 0}

    # status == "silent_no_reply"
    if followups_sent >= max_fu:
        contact["status"] = "closed_no_reply"
        return {"max_followups": max_fu, "priority": "ARCHIVED", "next_action": "stop_archive_closed", "due_date": "", "is_due_today": False, "days_overdue": 0}

    if ooo_dt and ooo_dt >= last_dt:
        due_dt = ooo_dt + timedelta(days=2)
    else:
        wait_days = intervals[min(followups_sent, len(intervals) - 1)]
        due_dt = last_dt + timedelta(days=wait_days)

    is_final = followups_sent == (max_fu - 1)
    action = "send_graceful_close" if is_final else "send_value_add_bump"
    due_now = as_of >= due_dt
    return {
        "max_followups": max_fu,
        "priority": "P1_FOLLOWUP_DUE" if due_now else "WAITING",
        "next_action": action,
        "due_date": due_dt.isoformat(),
        "is_due_today": due_now,
        "days_overdue": max(0, (as_of - due_dt).days),
    }


def collect_commitment_alerts(contacts: list[dict[str, Any]], as_of: date) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    due_alerts: list[dict[str, Any]] = []
    unverified_them: list[dict[str, Any]] = []
    horizon = as_of + timedelta(days=2)

    for c in contacts:
        if c.get("do_not_contact"):
            continue
        for cm in c.get("commitments") or []:
            if cm.get("status") != "open":
                continue
            entry = {
                "target_id": c["target_id"],
                "recipient_name": c.get("recipient_name", ""),
                "organization": c.get("organization", ""),
                "owner": cm["owner"],
                "what": cm["what"],
                "due_date": cm.get("due_date", ""),
                "source_quote": cm.get("source_quote", ""),
                "evidence_status": cm.get("evidence_status", "verified"),
            }
            if cm["owner"] == "them" and cm.get("evidence_status") == "unverified_missing_quote":
                unverified_them.append(entry)
                continue
            due_dt = parse_date(cm.get("due_date", ""))
            if due_dt and due_dt <= horizon:
                entry["days_until_due"] = (due_dt - as_of).days
                entry["urgency"] = "OVERDUE" if due_dt < as_of else ("DUE_TODAY" if due_dt == as_of else "DUE_SOON")
                due_alerts.append(entry)

    due_alerts.sort(key=lambda x: (0 if x["owner"] == "us" else 1, x["days_until_due"], x["target_id"]))
    return due_alerts, unverified_them


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_xlsx(path: Path, rows: list[dict[str, str]]) -> bool:
    if openpyxl is None:
        return False
    from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Relationship Ledger"
    ws.append(CSV_COLUMNS)
    hfill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    hfont = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = hfill
        cell.font = hfont
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for r in rows:
        ws.append([r.get(c, "") for c in CSV_COLUMNS])
    ws.freeze_panes = "A2"
    wide_cols = {"last_reply_summary", "notes", "open_us_commitments", "missing_info"}
    for idx, col in enumerate(CSV_COLUMNS, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = 34 if col in wide_cols else 20
    wb.save(path)
    return True


def build_brief_md(
    as_of: date,
    due_items: list[dict[str, Any]],
    all_contacts: list[dict[str, Any]],
    commitment_alerts: list[dict[str, Any]],
    unverified_them: list[dict[str, Any]],
) -> str:
    p0 = [x for x in due_items if x["priority"] == "P0_REPLY_NOW"]
    p1 = [x for x in due_items if x["priority"] in ("P1_FOLLOWUP_DUE", "P1_GRACEFUL_REPLY")]
    p2 = [x for x in due_items if x["priority"] == "P2_DORMANT_PING"]
    dnc_n = sum(1 for c in all_contacts if c.get("do_not_contact"))
    closed_n = sum(1 for c in all_contacts if c.get("status") == "closed_no_reply")
    us_alerts = [a for a in commitment_alerts if a["owner"] == "us"]

    lines = [
        f"# CARE Engage — Daily Relationship Action Brief ({as_of.isoformat()})",
        "",
        f"- **Total Tracked Contacts**: {len(all_contacts)} · **Due Today**: **{len(due_items)}** (P0 Reply Now: {len(p0)} · P1 Follow-Up/Close: {len(p1)} · P2 Dormant Ping: {len(p2)})",
        f"- **Commitments Alert**: Our Open Promises Due/Overdue = **{len(us_alerts)}** · Unverified `them` Commitments (Missing Quote) = {len(unverified_them)}",
        f"- **Protected Boundaries**: Permanent Do-Not-Contact = {dnc_n} · Auto-Closed (Cap Reached) = {closed_n}",
        "",
    ]

    lines.append("## 0. Commitments Watchlist (Quote-Backed Reliability Guard)")
    lines.append("")
    if not commitment_alerts and not unverified_them:
        lines.append("_No overdue/due-soon commitments or missing-quote warnings._")
        lines.append("")
    else:
        for a in commitment_alerts:
            owner_lbl = "OUR PROMISE" if a["owner"] == "us" else "THEIR PROMISE"
            q = f' (Quote: "{a["source_quote"]}")' if a.get("source_quote") else ""
            lines.append(f"- **[{a['urgency']} · {owner_lbl}] `{a['target_id']}` {a['recipient_name']}** — {a['what']} (due `{a['due_date']}`){q}")
        for u in unverified_them:
            lines.append(f"- **[UNVERIFIED · MISSING QUOTE] `{u['target_id']}` {u['recipient_name']}** — \"{u['what']}\" lacks a verbatim `source_quote`; do NOT treat as confirmed until verified.")
        lines.append("")

    def render_section(title: str, items: list[dict[str, Any]]) -> None:
        lines.append(f"## {title}")
        lines.append("")
        if not items:
            lines.append("_None due today._")
            lines.append("")
            return
        for c in items:
            fu_str = f"follow-ups {c['followups_sent']}/{c['max_followups']}"
            lines.append(f"- **`{c['target_id']}` — {c['recipient_name']}** ({c.get('organization') or 'Independent'} · `{c['channel']}` · {fu_str})")
            lines.append(f"  - **Status**: `{c['status']}` → **Next Action**: `{c['next_action']}` (due `{c['due_date']}`)")
            if c.get("last_reply_summary"):
                lines.append(f"  - **Last Reply**: {c['last_reply_summary']}")
            open_cms = [cm for cm in (c.get("commitments") or []) if cm.get("status") == "open"]
            if open_cms:
                cm_text = "; ".join(f"[{cm['owner']}] {cm['what']} (due {cm.get('due_date') or 'TBD'})" for cm in open_cms)
                lines.append(f"  - **Open Commitments**: {cm_text}")
            if c.get("missing_info"):
                lines.append(f"  - **Missing Info Before Reply (Resolve First)**: {'; '.join(c['missing_info'])}")
            if c.get("notes"):
                lines.append(f"  - **Notes**: {c['notes']}")
        lines.append("")

    render_section("1. P0 — Reply Promptly (Incoming Replies)", p0)
    render_section("2. P1 — Due Value-Add Follow-Ups & Graceful Closes", p1)
    render_section("3. P2 — Dormant-Tie Zero-Ask Pings & Re-Checks", p2)
    return "\n".join(lines)


def build_curate_feedback_md(as_of: date, all_contacts: list[dict[str, Any]]) -> str:
    reason_counts: Counter[str] = Counter()
    referrals: list[dict[str, str]] = []
    chan_stats: dict[str, Counter[str]] = defaultdict(Counter)

    engaged_statuses = {"positive_ready", "curious_asking_info", "delegated_to_colleague", "active_or_dormant_tie"}
    negative_or_cold = {"polite_decline", "timing_not_now", "closed_no_reply", "hard_opt_out"}

    for c in all_contacts:
        ch = c.get("channel") or "email_direct"
        st = c.get("status") or "silent_no_reply"
        chan_stats[ch]["total"] += 1
        if st in engaged_statuses:
            chan_stats[ch]["engaged"] += 1
        elif st in negative_or_cold:
            chan_stats[ch]["closed_or_declined"] += 1

        reason = clean(c.get("outcome_reason")).lower()
        if reason:
            reason_counts[reason] += 1
        elif st in ("polite_decline", "closed_no_reply"):
            reason_counts["unspecified"] += 1

        for ref in c.get("referral_leads") or []:
            referrals.append({
                "from_id": c["target_id"],
                "from_name": c.get("recipient_name", ""),
                "name": ref.get("name", ""),
                "organization": ref.get("organization", ""),
                "context": ref.get("context", ""),
                "source_quote": ref.get("source_quote", ""),
            })

    lines = [
        f"# CARE Closed-Loop Feedback for Stage 1 (`care-curate`) — {as_of.isoformat()}",
        "",
        "> Feed decline/silence patterns and warm referrals back into `care-curate` (`project_profile.yaml` & seed list) so each CARE cycle sharpens targeting accuracy.",
        "",
        "## 1. Decline & Silence Attribution (`outcome_reason`)",
        "",
    ]
    if not reason_counts:
        lines.append("_No decline or closed-no-reply outcomes recorded yet._")
        lines.append("")
    else:
        lines.append("| Outcome Reason | Count | Recommended Calibration for `care-curate` |")
        lines.append("| :--- | :---: | :--- |")
        for reason, cnt in reason_counts.most_common():
            hint = REASON_HINTS.get(reason, "Add specific `outcome_reason` tags on declined/closed contacts to surface patterns.")
            lines.append(f"| `{reason}` | {cnt} | {hint} |")
        lines.append("")

    lines.append("## 2. Warm Referral Leads (Seed Candidates for Next `care-curate` Run)")
    lines.append("")
    if not referrals:
        lines.append("_No referral leads captured yet._")
        lines.append("")
    else:
        for r in referrals:
            org_str = f" ({r['organization']})" if r["organization"] else ""
            ctx_str = f" — {r['context']}" if r["context"] else ""
            q_str = f' [Quote: "{r["source_quote"]}"]' if r["source_quote"] else ""
            lines.append(f"- **{r['name'] or 'Unnamed Lead'}**{org_str} ← referred by `{r['from_id']}` ({r['from_name']}){ctx_str}{q_str}")
        lines.append("")

    lines.append("## 3. Channel Responsiveness Snapshot")
    lines.append("")
    lines.append("| Channel | Tracked | Engaged (`positive` / `curious` / `delegated` / `active`) | Declined / Closed / Opt-Out |")
    lines.append("| :--- | :---: | :---: | :---: |")
    for ch in sorted(chan_stats.keys()):
        st = chan_stats[ch]
        lines.append(f"| `{ch}` | {st['total']} | {st['engaged']} | {st['closed_or_declined']} |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Update CARE Engage relationship ledger, commitment alerts, global DNC registry, daily queue, and Stage 1 feedback.")
    parser.add_argument("--ledger", help="Existing relationship_ledger.json (created if missing)")
    parser.add_argument("--config", help="Optional engage_config.yaml or .json to customize per-channel max_followups, intervals_days, and dormant care days")
    parser.add_argument("--dnc-file", help="Global Do-Not-Contact JSON path (default: $CARE_DNC_FILE or ~/.care/do_not_contact.json)")
    parser.add_argument("--no-global-dnc", action="store_true", help="Disable global Do-Not-Contact read/write sync (not recommended)")
    parser.add_argument("--import-reach", help="Optional care-reach review CSV/JSON to seed newly sent touches (rows with human_approval_status=SENT or all if --import-all)")
    parser.add_argument("--import-all", action="store_true", help="Import all rows from --import-reach regardless of approval status")
    parser.add_argument("--updates", help="Optional JSON/CSV with new replies, sent follow-ups, commitments, missing_info, OOO dates, outcome_reason, referral_leads, or opt-outs")
    parser.add_argument("--output-dir", required=True, help="Output directory for updated ledger, today_action_queue.json, CSV/XLSX, engage_brief.md, and curate_feedback_summary.md")
    parser.add_argument("--as-of", default=date.today().isoformat(), help="Evaluation date YYYY-MM-DD (default: today)")
    parser.add_argument("--no-xlsx", action="store_true", help="Skip optional .xlsx output")
    args = parser.parse_args()

    as_of = parse_date(args.as_of)
    if as_of is None:
        print(json.dumps({"status": "error", "error": f"Invalid --as-of date '{args.as_of}'. Expected YYYY-MM-DD."}), file=sys.stderr)
        return 2

    cfg = parse_engage_config(Path(args.config)) if args.config else parse_engage_config(None)
    cadence: dict[str, list[int]] = cfg["cadence"]
    care_cfg: dict[str, int] = cfg["care"]

    dnc_path = resolve_dnc_path(args.dnc_file, args.no_global_dnc)
    dnc_entries = load_global_dnc(dnc_path)

    contacts_by_id: dict[str, dict[str, Any]] = {}

    try:
        if args.ledger and Path(args.ledger).exists():
            for rec in load_list_file(Path(args.ledger)):
                tid = clean(rec.get("target_id"))
                if not tid:
                    raise LedgerValidationError("Found record in --ledger missing `target_id`.")
                c = dict(rec)
                c["status"] = validate_status(c.get("status"), tid)
                c["channel"] = validate_channel(c.get("channel") or "email_direct", tid, cadence)
                validate_last_touch_date(c.get("last_touch_date"), tid)
                c["commitments"] = normalize_commitments(c.get("commitments"), tid)
                c["missing_info"] = normalize_missing_info(c.get("missing_info"))
                c["referral_leads"] = normalize_referrals(c.get("referral_leads"))
                c["outcome_reason"] = clean(c.get("outcome_reason")).lower()
                contacts_by_id[tid] = c

        if args.import_reach and Path(args.import_reach).exists():
            for row in load_list_file(Path(args.import_reach)):
                if not args.import_all and clean(row.get("human_approval_status")).upper() not in ("SENT", "APPROVED_SENT"):
                    continue
                name = clean(row.get("recipient_name"))
                org = clean(row.get("organization"))
                dest = clean(row.get("contact_destination"))
                tid = clean(row.get("entity_uid") or row.get("target_id")) or compute_entity_uid(name, org, dest)
                if not tid or tid in contacts_by_id:
                    continue
                ch = validate_channel(row.get("channel") or "email_direct", tid, cadence)
                sent_dt_str = clean(row.get("sent_date")) or as_of.isoformat()
                validate_last_touch_date(sent_dt_str, tid)
                contacts_by_id[tid] = {
                    "target_id": tid,
                    "entity_uid": tid,
                    "recipient_name": name,
                    "organization": org,
                    "channel": ch,
                    "contact_destination": dest,
                    "status": "silent_no_reply",
                    "do_not_contact": False,
                    "followups_sent": 0,
                    "first_sent_date": sent_dt_str,
                    "last_touch_date": sent_dt_str,
                    "last_sent_excerpt": clean(row.get("body"))[:220],
                    "last_reply_summary": "",
                    "ooo_return_date": "",
                    "dormant_ping_date": "",
                    "commitments": [],
                    "missing_info": [],
                    "outcome_reason": "",
                    "referral_leads": [],
                    "notes": "",
                }

        if args.updates and Path(args.updates).exists():
            for upd in load_list_file(Path(args.updates)):
                tid = clean(upd.get("target_id") or upd.get("entity_uid"))
                if not tid:
                    raise LedgerValidationError("Found record in --updates missing `target_id`.")
                is_new = tid not in contacts_by_id
                if is_new:
                    if "status" not in upd or not clean(upd.get("status")):
                        raise LedgerValidationError(f"New contact '{tid}' in --updates must explicitly specify `status`.")
                    if "last_touch_date" not in upd or not clean(upd.get("last_touch_date")):
                        raise LedgerValidationError(f"New contact '{tid}' in --updates must explicitly specify `last_touch_date` (YYYY-MM-DD).")
                    cur: dict[str, Any] = {
                        "target_id": tid,
                        "entity_uid": clean(upd.get("entity_uid")) or tid,
                        "recipient_name": clean(upd.get("recipient_name")),
                        "organization": clean(upd.get("organization")),
                        "channel": validate_channel(upd.get("channel") or "email_direct", tid, cadence),
                        "contact_destination": clean(upd.get("contact_destination")),
                        "status": validate_status(upd.get("status"), tid),
                        "do_not_contact": False,
                        "followups_sent": 0,
                        "first_sent_date": clean(upd.get("first_sent_date")) or clean(upd.get("last_touch_date")),
                        "last_touch_date": clean(upd.get("last_touch_date")),
                        "last_sent_excerpt": "",
                        "last_reply_summary": "",
                        "ooo_return_date": "",
                        "dormant_ping_date": "",
                        "commitments": [],
                        "missing_info": [],
                        "outcome_reason": "",
                        "referral_leads": [],
                        "notes": "",
                    }
                    validate_last_touch_date(cur["last_touch_date"], tid)
                    contacts_by_id[tid] = cur
                else:
                    cur = contacts_by_id[tid]

                # Permanent DNC protection: once True, never overwrite back to False
                was_dnc = parse_bool(cur.get("do_not_contact")) or clean(cur.get("status")) == "hard_opt_out"
                if "status" in upd and upd["status"] not in (None, ""):
                    cur["status"] = validate_status(upd["status"], tid)
                if "channel" in upd and upd["channel"] not in (None, ""):
                    cur["channel"] = validate_channel(upd["channel"], tid, cadence)
                if "last_touch_date" in upd and upd["last_touch_date"] not in (None, ""):
                    validate_last_touch_date(upd["last_touch_date"], tid)
                    cur["last_touch_date"] = clean(upd["last_touch_date"])
                for field in ("recipient_name", "organization", "contact_destination", "last_sent_excerpt", "last_reply_summary", "ooo_return_date", "dormant_ping_date", "notes"):
                    if field in upd and upd[field] not in (None, ""):
                        cur[field] = clean(upd[field])
                if "outcome_reason" in upd and upd["outcome_reason"] not in (None, ""):
                    cur["outcome_reason"] = clean(upd["outcome_reason"]).lower()
                if "missing_info" in upd and upd["missing_info"] is not None:
                    cur["missing_info"] = normalize_missing_info(upd["missing_info"])
                if "commitments" in upd and upd["commitments"] is not None:
                    cur["commitments"] = merge_commitments(cur.get("commitments") or [], upd["commitments"], tid)
                if "referral_leads" in upd and isinstance(upd["referral_leads"], list):
                    cur["referral_leads"] = merge_referrals(cur.get("referral_leads") or [], upd["referral_leads"])
                if parse_bool(upd.get("increment_followup")):
                    cur["followups_sent"] = int(cur.get("followups_sent") or 0) + 1
                elif "followups_sent" in upd and upd["followups_sent"] not in (None, ""):
                    cur["followups_sent"] = int(upd["followups_sent"])
                if "decline_acknowledged" in upd and upd["decline_acknowledged"] not in (None, ""):
                    cur["decline_acknowledged"] = parse_bool(upd["decline_acknowledged"])
                if was_dnc or parse_bool(upd.get("do_not_contact")) or clean(cur.get("status")) == "hard_opt_out":
                    cur["do_not_contact"] = True
                    cur["status"] = "hard_opt_out"

        enriched: list[dict[str, Any]] = []
        due_queue: list[dict[str, Any]] = []
        for tid in sorted(contacts_by_id.keys()):
            c = contacts_by_id[tid]
            c["commitments"] = normalize_commitments(c.get("commitments"), tid)
            c["missing_info"] = normalize_missing_info(c.get("missing_info"))
            c["referral_leads"] = normalize_referrals(c.get("referral_leads"))
            c["outcome_reason"] = clean(c.get("outcome_reason")).lower()
            if match_global_dnc(c, dnc_entries):
                c["do_not_contact"] = True
                c["status"] = "hard_opt_out"
            state = compute_next_state(c, as_of, cadence, care_cfg)
            merged = {**c, **state}
            enriched.append(merged)
            if state["is_due_today"]:
                due_queue.append(merged)
    except LedgerValidationError as exc:
        print(json.dumps({"status": "validation_error", "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2

    global_dnc_total = sync_global_dnc(dnc_path, dnc_entries, enriched, as_of)

    prio_rank = {"P0_REPLY_NOW": 0, "P1_GRACEFUL_REPLY": 1, "P1_FOLLOWUP_DUE": 2, "P2_DORMANT_PING": 3}
    due_queue.sort(key=lambda x: (prio_rank.get(x["priority"], 9), -x["days_overdue"], x["target_id"]))
    commitment_alerts, unverified_them = collect_commitment_alerts(enriched, as_of)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    ledger_out = out_dir / "relationship_ledger.json"
    queue_out = out_dir / "today_action_queue.json"
    csv_out = out_dir / "relationship_ledger.csv"
    xlsx_out = out_dir / "relationship_ledger.xlsx"
    md_out = out_dir / "engage_brief.md"
    fb_out = out_dir / "curate_feedback_summary.md"

    ledger_payload = {
        "schema_version": "care-relationship-ledger/1.2",
        "as_of": as_of.isoformat(),
        "config_used": str(args.config) if args.config else "defaults",
        "global_dnc_file": str(dnc_path) if dnc_path else None,
        "total_contacts": len(enriched),
        "contacts": enriched,
    }
    ledger_out.write_text(json.dumps(ledger_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    queue_out.write_text(
        json.dumps(
            {
                "schema_version": "care-engage-queue/1.2",
                "as_of": as_of.isoformat(),
                "due_count": len(due_queue),
                "open_commitments_alert": commitment_alerts,
                "unverified_them_commitments": unverified_them,
                "items": due_queue,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    csv_rows: list[dict[str, str]] = []
    for c in enriched:
        open_us = "; ".join(
            f"{cm['what']} ({cm.get('due_date') or 'TBD'})"
            for cm in (c.get("commitments") or [])
            if cm.get("owner") == "us" and cm.get("status") == "open"
        )
        row: dict[str, str] = {}
        for col in CSV_COLUMNS:
            if col == "do_not_contact":
                row[col] = "yes" if c.get(col) else "no"
            elif col == "open_us_commitments":
                row[col] = open_us
            elif col == "missing_info":
                row[col] = "; ".join(c.get("missing_info") or [])
            else:
                row[col] = str(c.get(col, ""))
        csv_rows.append(row)

    write_csv(csv_out, csv_rows)
    xlsx_ok = False if args.no_xlsx else write_xlsx(xlsx_out, csv_rows)
    md_out.write_text(build_brief_md(as_of, due_queue, enriched, commitment_alerts, unverified_them), encoding="utf-8")
    fb_out.write_text(build_curate_feedback_md(as_of, enriched), encoding="utf-8")

    summary = {
        "status": "ok",
        "as_of": as_of.isoformat(),
        "config_used": str(args.config) if args.config else "defaults",
        "global_dnc_file": str(dnc_path) if dnc_path else None,
        "global_dnc_entries_total": global_dnc_total,
        "total_contacts": len(enriched),
        "due_today_count": len(due_queue),
        "p0_reply_now": sum(1 for x in due_queue if x["priority"] == "P0_REPLY_NOW"),
        "p1_followup_or_close": sum(1 for x in due_queue if x["priority"] in ("P1_FOLLOWUP_DUE", "P1_GRACEFUL_REPLY")),
        "p2_dormant_ping": sum(1 for x in due_queue if x["priority"] == "P2_DORMANT_PING"),
        "open_commitments_alert": len(commitment_alerts),
        "unverified_them_commitments": len(unverified_them),
        "referral_leads_captured": sum(len(c.get("referral_leads") or []) for c in enriched),
        "do_not_contact_locked": sum(1 for x in enriched if x.get("do_not_contact")),
        "closed_cap_reached": sum(1 for x in enriched if x.get("status") == "closed_no_reply"),
        "outputs": {
            "ledger_json": str(ledger_out),
            "today_queue_json": str(queue_out),
            "ledger_csv": str(csv_out),
            "ledger_xlsx": str(xlsx_out) if xlsx_ok else None,
            "engage_brief_md": str(md_out),
            "curate_feedback_md": str(fb_out),
        },
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
