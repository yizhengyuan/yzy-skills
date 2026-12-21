#!/usr/bin/env python3
"""
CARE Engage — Stateful Relationship Ledger & Daily Action Queue Engine (stdlib-first).

Tracks post-outreach threads across email and social channels while enforcing
CARE's relationship-respect guardrails:
  1. Permanent Do-Not-Contact lock on `hard_opt_out` (never re-enables).
  2. Per-channel hard follow-up caps (auto-transitions exhausted silent threads
     to `send_graceful_close` on final touch and `closed_no_reply` thereafter).
  3. Out-of-Office (OOO) deferral without penalizing follow-up count.
  4. Dormant-tie & timing-not-now scheduling for low-friction long-term care.

Outputs:
  - relationship_ledger.json
  - today_action_queue.json
  - relationship_ledger.csv (+ optional .xlsx when `openpyxl` is installed)
  - engage_brief.md
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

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
    "last_reply_summary",
    "notes",
]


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
    s = clean(val)[:10]
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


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


def compute_next_state(contact: dict[str, Any], as_of: date) -> dict[str, Any]:
    channel = clean(contact.get("channel") or "email_direct").lower()
    intervals = DEFAULT_CADENCE.get(channel, DEFAULT_CADENCE["email_direct"])
    max_fu = len(intervals)
    followups_sent = int(contact.get("followups_sent") or 0)
    status = clean(contact.get("status") or "silent_no_reply").lower()
    if status not in VALID_STATUSES:
        status = "silent_no_reply"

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

    last_dt = parse_date(contact.get("last_touch_date", "")) or as_of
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
        target_dt = dormant_dt or (last_dt + timedelta(days=90))
        contact["dormant_ping_date"] = target_dt.isoformat()
        due_now = as_of >= target_dt
        return {"max_followups": max_fu, "priority": "P2_DORMANT_PING" if due_now else "PARKED", "next_action": "gentle_recheck_new_cycle" if due_now else "wait_for_recheck_date", "due_date": target_dt.isoformat(), "is_due_today": due_now, "days_overdue": max(0, (as_of - target_dt).days)}

    if status == "active_or_dormant_tie":
        target_dt = dormant_dt or (last_dt + timedelta(days=120))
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
    for idx, col in enumerate(CSV_COLUMNS, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = 34 if col in ("last_reply_summary", "notes") else 20
    wb.save(path)
    return True


def build_brief_md(as_of: date, due_items: list[dict[str, Any]], all_contacts: list[dict[str, Any]]) -> str:
    p0 = [x for x in due_items if x["priority"] == "P0_REPLY_NOW"]
    p1 = [x for x in due_items if x["priority"] in ("P1_FOLLOWUP_DUE", "P1_GRACEFUL_REPLY")]
    p2 = [x for x in due_items if x["priority"] == "P2_DORMANT_PING"]
    dnc_n = sum(1 for c in all_contacts if c.get("do_not_contact"))
    closed_n = sum(1 for c in all_contacts if c.get("status") == "closed_no_reply")

    lines = [
        f"# CARE Engage — Daily Relationship Action Brief ({as_of.isoformat()})",
        "",
        f"- **Total Tracked Contacts**: {len(all_contacts)} · **Due Today**: **{len(due_items)}** (P0 Reply Now: {len(p0)} · P1 Follow-Up/Close: {len(p1)} · P2 Dormant Ping: {len(p2)})",
        f"- **Protected Boundaries**: Permanent Do-Not-Contact = {dnc_n} · Auto-Closed (Cap Reached) = {closed_n}",
        "",
    ]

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
            if c.get("notes"):
                lines.append(f"  - **Notes**: {c['notes']}")
        lines.append("")

    render_section("1. P0 — Reply Promptly (Incoming Replies)", p0)
    render_section("2. P1 — Due Value-Add Follow-Ups & Graceful Closes", p1)
    render_section("3. P2 — Dormant-Tie Zero-Ask Pings & Re-Checks", p2)
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Update CARE Engage relationship ledger and generate today's action queue.")
    parser.add_argument("--ledger", help="Existing relationship_ledger.json (created if missing)")
    parser.add_argument("--import-reach", help="Optional care-reach review CSV/JSON to seed newly sent touches (rows with human_approval_status=SENT or all if --import-all)")
    parser.add_argument("--import-all", action="store_true", help="Import all rows from --import-reach regardless of approval status")
    parser.add_argument("--updates", help="Optional JSON/CSV with new replies, sent follow-ups, OOO dates, or opt-outs")
    parser.add_argument("--output-dir", required=True, help="Output directory for updated ledger, today_action_queue.json, CSV/XLSX, and engage_brief.md")
    parser.add_argument("--as-of", default=date.today().isoformat(), help="Evaluation date YYYY-MM-DD (default: today)")
    parser.add_argument("--no-xlsx", action="store_true", help="Skip optional .xlsx output")
    args = parser.parse_args()

    as_of = parse_date(args.as_of) or date.today()
    contacts_by_id: dict[str, dict[str, Any]] = {}

    if args.ledger and Path(args.ledger).exists():
        for rec in load_list_file(Path(args.ledger)):
            tid = clean(rec.get("target_id"))
            if tid:
                contacts_by_id[tid] = dict(rec)

    if args.import_reach and Path(args.import_reach).exists():
        for row in load_list_file(Path(args.import_reach)):
            if not args.import_all and clean(row.get("human_approval_status")).upper() not in ("SENT", "APPROVED_SENT"):
                continue
            tid = clean(row.get("target_id"))
            if not tid or tid in contacts_by_id:
                continue
            contacts_by_id[tid] = {
                "target_id": tid,
                "recipient_name": clean(row.get("recipient_name")),
                "organization": clean(row.get("organization")),
                "channel": clean(row.get("channel") or "email_direct").lower(),
                "contact_destination": clean(row.get("contact_destination")),
                "status": "silent_no_reply",
                "do_not_contact": False,
                "followups_sent": 0,
                "first_sent_date": clean(row.get("sent_date")) or as_of.isoformat(),
                "last_touch_date": clean(row.get("sent_date")) or as_of.isoformat(),
                "last_sent_excerpt": clean(row.get("body"))[:220],
                "last_reply_summary": "",
                "ooo_return_date": "",
                "dormant_ping_date": "",
                "notes": "",
            }

    if args.updates and Path(args.updates).exists():
        for upd in load_list_file(Path(args.updates)):
            tid = clean(upd.get("target_id"))
            if not tid:
                continue
            cur = contacts_by_id.setdefault(tid, {
                "target_id": tid,
                "recipient_name": clean(upd.get("recipient_name")),
                "organization": clean(upd.get("organization")),
                "channel": clean(upd.get("channel") or "email_direct").lower(),
                "contact_destination": clean(upd.get("contact_destination")),
                "status": "silent_no_reply",
                "do_not_contact": False,
                "followups_sent": 0,
                "first_sent_date": as_of.isoformat(),
                "last_touch_date": as_of.isoformat(),
                "last_sent_excerpt": "",
                "last_reply_summary": "",
                "ooo_return_date": "",
                "dormant_ping_date": "",
                "notes": "",
            })
            # Permanent DNC protection: once True, never overwrite back to False
            was_dnc = parse_bool(cur.get("do_not_contact")) or clean(cur.get("status")) == "hard_opt_out"
            for field in ("recipient_name", "organization", "channel", "contact_destination", "status", "last_touch_date", "last_sent_excerpt", "last_reply_summary", "ooo_return_date", "dormant_ping_date", "notes"):
                if field in upd and upd[field] not in (None, ""):
                    cur[field] = clean(upd[field])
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
        state = compute_next_state(c, as_of)
        merged = {**c, **state}
        enriched.append(merged)
        if state["is_due_today"]:
            due_queue.append(merged)

    prio_rank = {"P0_REPLY_NOW": 0, "P1_GRACEFUL_REPLY": 1, "P1_FOLLOWUP_DUE": 2, "P2_DORMANT_PING": 3}
    due_queue.sort(key=lambda x: (prio_rank.get(x["priority"], 9), -x["days_overdue"], x["target_id"]))

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    ledger_out = out_dir / "relationship_ledger.json"
    queue_out = out_dir / "today_action_queue.json"
    csv_out = out_dir / "relationship_ledger.csv"
    xlsx_out = out_dir / "relationship_ledger.xlsx"
    md_out = out_dir / "engage_brief.md"

    ledger_payload = {
        "schema_version": "care-relationship-ledger/1.0",
        "as_of": as_of.isoformat(),
        "total_contacts": len(enriched),
        "contacts": enriched,
    }
    ledger_out.write_text(json.dumps(ledger_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    queue_out.write_text(
        json.dumps({"schema_version": "care-engage-queue/1.0", "as_of": as_of.isoformat(), "due_count": len(due_queue), "items": due_queue}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    csv_rows = [{col: ("yes" if col == "do_not_contact" and c.get(col) else ("no" if col == "do_not_contact" else str(c.get(col, "")))) for col in CSV_COLUMNS} for c in enriched]
    write_csv(csv_out, csv_rows)
    xlsx_ok = False if args.no_xlsx else write_xlsx(xlsx_out, csv_rows)
    md_out.write_text(build_brief_md(as_of, due_queue, enriched), encoding="utf-8")

    summary = {
        "status": "ok",
        "as_of": as_of.isoformat(),
        "total_contacts": len(enriched),
        "due_today_count": len(due_queue),
        "p0_reply_now": sum(1 for x in due_queue if x["priority"] == "P0_REPLY_NOW"),
        "p1_followup_or_close": sum(1 for x in due_queue if x["priority"] in ("P1_FOLLOWUP_DUE", "P1_GRACEFUL_REPLY")),
        "p2_dormant_ping": sum(1 for x in due_queue if x["priority"] == "P2_DORMANT_PING"),
        "do_not_contact_locked": sum(1 for x in enriched if x.get("do_not_contact")),
        "closed_cap_reached": sum(1 for x in enriched if x.get("status") == "closed_no_reply"),
        "outputs": {
            "ledger_json": str(ledger_out),
            "today_queue_json": str(queue_out),
            "ledger_csv": str(csv_out),
            "ledger_xlsx": str(xlsx_out) if xlsx_ok else None,
            "engage_brief_md": str(md_out),
        },
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
