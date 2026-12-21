#!/usr/bin/env python3
"""
CARE Engage — Anti-Nag, Global-DNC & Config-Aware Follow-Up Draft Linter (stdlib-first).

Strictly draft-only (never sends). Checks every drafted follow-up or reply
against 6 CARE relationship-respect rules:
  1. Global & Ledger Permanent Do-Not-Contact + hard follow-up cap + valid channel check.
  2. Anti-nag & guilt-trip phrase blacklist (defaults + custom phrases from `--config`).
  3. Anti-copy-paste check against `last_sent_excerpt` for silent follow-ups
     (threshold configurable via `--config` or `--max-repeat-similarity`).
  4. Channel length limits & domestic social off-platform contact guard.
  5. Single-ask / low-reply-cost check (flags > max_questions in one message) &
     ledger `missing_info` pre-send reminder.
  6. Unresolved placeholder guard (`[Name]`, `{{...}}`, `TBD`, `【填入...】`).

Outputs:
  - followup_drafts_review.csv (+ optional .xlsx)
  - followup_drafts.md
  - lint_report.json
"""

from __future__ import annotations

import argparse
import csv
import difflib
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

NAG_PHRASES_EN = [
    "just checking in",
    "just wanted to check in",
    "bumping this",
    "bubble this up",
    "circling back",
    "did you see my last email",
    "did you get a chance to read",
    "i never heard back",
    "haven't heard from you",
    "following up again",
    "any update?",
    "thoughts?",
]

NAG_PHRASES_ZH = [
    "您看到了吗",
    "看到我上次",
    "怎么还没回复",
    "怎么还没回",
    "一直没收到您的回复",
    "再问一下进展",
    "麻烦尽快回复",
    "给个准话",
    "已读不回",
]

FOLLOWUP_CAPS: dict[str, dict[str, int]] = {
    "email_direct": {"en_words": 140, "zh_chars": 260},
    "email_formal": {"en_words": 200, "zh_chars": 360},
    "linkedin": {"en_words": 70, "zh_chars": 150},
    "x_dm": {"en_words": 45, "zh_chars": 100},
    "instagram_dm": {"en_words": 45, "zh_chars": 100},
    "xiaohongshu_dm": {"en_words": 50, "zh_chars": 110},
    "douyin_dm": {"en_words": 50, "zh_chars": 110},
    "wechat": {"en_words": 75, "zh_chars": 150},
}

LEGAL_SUFFIXES = {
    "ltd", "limited", "inc", "incorporated", "llc", "llp", "plc", "corp",
    "corporation", "co", "company", "gmbh", "ag", "sa", "sarl", "bv", "nv",
    "pty", "foundation", "trust", "charity", "cic", "cio", "association",
    "institute", "the",
}

PLACEHOLDER_RE = re.compile(r"(\{\{[^}]+\}\}|\[(?:Name|First Name|Company|Date|Link|Insert[^\]]*)\]|【(?:填入|此处|待补)[^】]*】|\bTBD\b|\bTODO\b)", flags=re.IGNORECASE)
DOMESTIC_OFFPLATFORM_RE = re.compile(r"(加我微信|加个微信|微信号|v信|加v|\+v\b|vx[:：\s]*[a-z0-9_\-]|1[3-9]\d{9})", flags=re.IGNORECASE)
URL_RE = re.compile(r"https?://\S+", flags=re.IGNORECASE)
CJK_RE = re.compile(r"[\u4e00-\u9fff]")

CSV_COLUMNS = [
    "target_id",
    "recipient_name",
    "channel",
    "action_type",
    "contact_destination",
    "lint_status",
    "human_approval_status",
    "length_metric",
    "lint_errors",
    "lint_warnings",
    "subject",
    "body",
]


def clean(val: Any) -> str:
    return "" if val is None else str(val).strip()


def norm_key(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", clean(text).lower(), flags=re.UNICODE)
    tokens = [t for t in cleaned.split() if t and t not in LEGAL_SUFFIXES]
    return " ".join(tokens) if tokens else " ".join(cleaned.split())


def normalize_email(val: str) -> str:
    s = clean(val).lower()
    return s if "@" in s else ""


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


def match_global_dnc(tid: str, name: str, org: str, dest: str, dnc_entries: list[dict[str, Any]]) -> str:
    n_name = norm_key(name)
    n_org = norm_key(org)
    email = normalize_email(dest)
    u_key = normalize_url_key(dest) if not email and dest else ""
    for e in dnc_entries:
        e_uid = clean(e.get("entity_uid")).lower()
        if e_uid and tid.lower() == e_uid:
            return f"uid:{e_uid}"
        e_emails = {normalize_email(x) for x in (e.get("emails") or []) if normalize_email(x)}
        if email and email in e_emails:
            return f"email:{email}"
        e_urls = {normalize_url_key(x) for x in (e.get("urls") or []) if normalize_url_key(x)}
        if u_key and u_key in e_urls:
            return f"url:{u_key}"
        e_name = norm_key(str(e.get("norm_name") or e.get("name") or ""))
        e_org = norm_key(str(e.get("norm_org") or e.get("organization") or ""))
        if e_name and n_name == e_name:
            if not e_org or not n_org or n_org == e_org:
                return f"name:{e.get('name') or e_name}"
    return ""


def parse_lint_config(path: Path | None) -> dict[str, Any]:
    out: dict[str, Any] = {"forbidden_nag_phrases": [], "max_repeat_similarity": None, "max_questions": None}
    if not path or not path.exists():
        return out
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        raw = json.loads(text)
        pol = raw.get("policies") or raw
        if isinstance(pol.get("forbidden_nag_phrases"), list):
            out["forbidden_nag_phrases"] = [clean(x) for x in pol["forbidden_nag_phrases"] if clean(x)]
        if pol.get("max_repeat_similarity_vs_last_touch") is not None:
            out["max_repeat_similarity"] = float(pol["max_repeat_similarity_vs_last_touch"])
        if pol.get("max_questions_per_draft") is not None:
            out["max_questions"] = int(pol["max_questions_per_draft"])
        return out

    in_nag_list = False
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        if re.match(r"^forbidden_nag_phrases:\s*$", stripped):
            in_nag_list = True
            continue
        if in_nag_list:
            m = re.match(r"^\s*-\s+(.+)$", line)
            if m:
                out["forbidden_nag_phrases"].append(m.group(1).strip().strip('"').strip("'"))
                continue
            elif not line.startswith("    ") and not line.startswith("\t"):
                in_nag_list = False
        m_sim = re.match(r"^max_repeat_similarity_vs_last_touch:\s*([0-9.]+)\s*$", stripped)
        if m_sim:
            out["max_repeat_similarity"] = float(m_sim.group(1))
        m_q = re.match(r"^max_questions_per_draft:\s*(\d+)\s*$", stripped)
        if m_q:
            out["max_questions"] = int(m_q.group(1))
    return out


def measure_length(text: str, language: str) -> tuple[int, str, str]:
    cjk_count = len(CJK_RE.findall(text))
    words = re.findall(r"[A-Za-z0-9]+(?:['\-][A-Za-z0-9]+)*", text)
    if language.lower().startswith("zh") or cjk_count >= 10:
        n = len(re.sub(r"\s+", "", text))
        return n, "zh_chars", f"{n} chars"
    return len(words), "en_words", f"{len(words)} words"


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\u4e00-\u9fff]+", " ", s.lower())).strip()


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
    ws.title = "Follow-Up Review"
    ws.append(CSV_COLUMNS)
    hfill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    hfont = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = hfill
        cell.font = hfont
        cell.alignment = Alignment(vertical="center", wrap_text=True)

    fills = {
        "PASS": PatternFill(start_color="E6F4EA", end_color="E6F4EA", fill_type="solid"),
        "WARN": PatternFill(start_color="FEF7E0", end_color="FEF7E0", fill_type="solid"),
        "FAIL": PatternFill(start_color="FCE8E6", end_color="FCE8E6", fill_type="solid"),
    }
    st_idx = CSV_COLUMNS.index("lint_status") + 1
    for r_i, row in enumerate(rows, start=2):
        ws.append([row.get(c, "") for c in CSV_COLUMNS])
        c = ws.cell(row=r_i, column=st_idx)
        if row.get("lint_status") in fills:
            c.fill = fills[row["lint_status"]]
            c.font = Font(bold=True)
    ws.freeze_panes = "A2"
    for idx, col in enumerate(CSV_COLUMNS, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = 50 if col == "body" else 22
    wb.save(path)
    return True


def build_md(audited: list[dict[str, Any]]) -> str:
    p = sum(1 for x in audited if x["lint_status"] == "PASS")
    w = sum(1 for x in audited if x["lint_status"] == "WARN")
    f = sum(1 for x in audited if x["lint_status"] == "FAIL")
    lines = [
        "# CARE Engage — Follow-Up & Reply Review Pack (Draft-Only)",
        "",
        "> **Reminder**: CARE Engage never auto-sends. Review each reply/follow-up, verify thread context, and send manually.",
        "",
        f"- **Total Drafts**: {len(audited)} (`PASS`: {p} · `WARN`: {w} · `FAIL`: {f})",
        "",
    ]
    for d in audited:
        lines.append(f"### `{d['target_id']}` — {d['recipient_name']} · `{d['channel']}` · `{d['action_type']}` · **{d['lint_status']}**")
        lines.append(f"- **Length**: {d['length_metric']} · **Destination**: {d['contact_destination'] or '—'}")
        if d["lint_errors"]:
            lines.append(f"- **Lint Errors (Fix Required)**: {'; '.join(d['lint_errors'])}")
        if d["lint_warnings"]:
            lines.append(f"- **Lint Warnings**: {'; '.join(d['lint_warnings'])}")
        if d["subject"]:
            lines.append(f"- **Subject**: `{d['subject']}`")
        lines.append("")
        lines.append("```text")
        lines.append(d["body"])
        lines.append("```")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint CARE Engage follow-up/reply drafts for DNC compliance, config rules, anti-nagging, and value-add freshness.")
    parser.add_argument("--input", required=True, help="Follow-up drafts JSON file (list or {'drafts': [...]})")
    parser.add_argument("--ledger", help="Optional relationship_ledger.json to enforce DNC lock, follow-up caps, and anti-repeat check")
    parser.add_argument("--config", help="Optional engage_config.yaml or .json to import custom forbidden_nag_phrases and thresholds")
    parser.add_argument("--dnc-file", help="Global Do-Not-Contact JSON path (default: $CARE_DNC_FILE or ~/.care/do_not_contact.json)")
    parser.add_argument("--no-global-dnc", action="store_true", help="Disable global Do-Not-Contact check (not recommended)")
    parser.add_argument("--output-dir", required=True, help="Output directory for review CSV/XLSX/MD and lint_report.json")
    parser.add_argument("--max-repeat-similarity", type=float, default=None, help="Max similarity against last_sent_excerpt for silent follow-ups (default: config or 0.70)")
    parser.add_argument("--max-questions", type=int, default=None, help="Warn when a single draft contains more than this many questions (default: config or 2)")
    parser.add_argument("--strict", action="store_true", help="Exit code 2 if any draft fails lint")
    parser.add_argument("--no-xlsx", action="store_true", help="Skip optional .xlsx output")
    args = parser.parse_args()

    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    drafts = raw.get("drafts") if isinstance(raw, dict) else raw
    if not isinstance(drafts, list):
        raise SystemExit("Input JSON must be a list of draft objects or {'drafts': [...]}.")

    cfg = parse_lint_config(Path(args.config)) if args.config else parse_lint_config(None)
    max_repeat_sim = args.max_repeat_similarity if args.max_repeat_similarity is not None else (cfg["max_repeat_similarity"] if cfg["max_repeat_similarity"] is not None else 0.70)
    max_questions = args.max_questions if args.max_questions is not None else (cfg["max_questions"] if cfg["max_questions"] is not None else 2)

    extra_nags = cfg["forbidden_nag_phrases"]
    nag_en = sorted({p.lower() for p in NAG_PHRASES_EN + [x for x in extra_nags if not CJK_RE.search(x)]})
    nag_zh = sorted({p for p in NAG_PHRASES_ZH + [x for x in extra_nags if CJK_RE.search(x)]})

    dnc_path = resolve_dnc_path(args.dnc_file, args.no_global_dnc)
    dnc_entries = load_global_dnc(dnc_path)

    ledger_by_id: dict[str, dict[str, Any]] = {}
    if args.ledger and Path(args.ledger).exists():
        ldata = json.loads(Path(args.ledger).read_text(encoding="utf-8"))
        for c in (ldata.get("contacts") if isinstance(ldata, dict) else ldata) or []:
            tid = clean(c.get("target_id"))
            if tid:
                ledger_by_id[tid] = c

    audited: list[dict[str, Any]] = []
    for idx, d in enumerate(drafts, start=1):
        tid = clean(d.get("target_id")) or f"FU-{idx:04d}"
        lrec = ledger_by_id.get(tid, {})
        name = clean(d.get("recipient_name") or lrec.get("recipient_name"))
        org = clean(d.get("organization") or lrec.get("organization"))
        channel = clean(d.get("channel") or lrec.get("channel") or "email_direct").lower()
        action_type = clean(d.get("action_type") or lrec.get("next_action") or "send_value_add_bump")
        lang = clean(d.get("language") or "en")
        dest = clean(d.get("contact_destination") or lrec.get("contact_destination"))
        subject = clean(d.get("subject"))
        body = clean(d.get("body"))

        errors: list[str] = []
        warnings: list[str] = []

        if not body:
            errors.append("empty_body")

        # Gate 1: Global DNC, Ledger DNC, cap enforcement & valid channel
        gdnc_hit = match_global_dnc(tid, name, org, dest, dnc_entries)
        if gdnc_hit:
            errors.append(f"blocked_global_do_not_contact ({gdnc_hit})")
        if channel not in FOLLOWUP_CAPS:
            errors.append(f"unknown_channel:{channel}")
            caps = FOLLOWUP_CAPS["email_direct"]
        else:
            caps = FOLLOWUP_CAPS[channel]
        if lrec:
            if bool(lrec.get("do_not_contact")) or clean(lrec.get("status")) == "hard_opt_out":
                errors.append("blocked_permanent_do_not_contact")
            if clean(lrec.get("status")) == "closed_no_reply" and action_type in ("send_value_add_bump", "send_graceful_close"):
                errors.append("followup_cap_already_reached_closed")
            max_fu = int(lrec.get("max_followups") or 99)
            sent_fu = int(lrec.get("followups_sent") or 0)
            if action_type in ("send_value_add_bump", "send_graceful_close") and sent_fu >= max_fu:
                errors.append(f"followup_cap_exceeded ({sent_fu}/{max_fu})")

        # Gate 2: Anti-nag & guilt-trip phrase scan
        combined = "\n".join([subject, body])
        combined_low = combined.lower()
        for ph in nag_en:
            if ph in combined_low:
                errors.append(f"nag_phrase_detected:{ph}")
        for ph in nag_zh:
            if ph in combined:
                errors.append(f"nag_phrase_detected:{ph}")
        if re.match(r"^(在吗|你好|您好)[？?！!。.]?$", body):
            errors.append("empty_greeting_only")

        # Gate 3: Anti-copy-paste check vs last_sent_excerpt for silent follow-ups
        last_sent = clean(lrec.get("last_sent_excerpt"))
        if last_sent and body and action_type in ("send_value_add_bump", "send_graceful_close"):
            sim = difflib.SequenceMatcher(None, norm_text(last_sent), norm_text(body)).ratio()
            if sim >= max_repeat_sim:
                errors.append(f"repeat_copy_paste_no_new_value (similarity={sim:.2f} >= {max_repeat_sim:.2f})")

        # Gate 4: Length cap & domestic social off-platform contact guard
        cnt, mkey, mlabel = measure_length(body, lang)
        if cnt > caps.get(mkey, 260):
            warnings.append(f"length_exceeds_{channel}_followup_cap ({mlabel} > {caps[mkey]})")
        if channel in ("xiaohongshu_dm", "douyin_dm") and DOMESTIC_OFFPLATFORM_RE.search(body):
            errors.append(f"domestic_offplatform_contact_in_{channel}_dm")

        # Gate 5: Single-ask / low-reply-cost question count & unresolved missing_info check
        body_no_urls = URL_RE.sub("", body)
        q_count = len(re.findall(r"[?？]+", body_no_urls))
        if q_count > max_questions:
            warnings.append(f"too_many_questions_high_reply_friction ({q_count} > {max_questions}; keep to 1 clear low-friction ask)")
        missing_info = lrec.get("missing_info") or []
        if isinstance(missing_info, list) and missing_info:
            warnings.append(f"contact_has_unresolved_missing_info ({'; '.join(str(x) for x in missing_info)})")

        # Gate 6: Unresolved placeholders
        phs = PLACEHOLDER_RE.findall(combined)
        if phs:
            errors.append(f"unresolved_placeholders:{', '.join(sorted(set(phs)))}")

        status = "FAIL" if errors else ("WARN" if warnings else "PASS")
        audited.append({
            "target_id": tid,
            "recipient_name": name,
            "channel": channel,
            "action_type": action_type,
            "contact_destination": dest,
            "length_metric": mlabel,
            "subject": subject,
            "body": body,
            "lint_status": status,
            "lint_errors": errors,
            "lint_warnings": warnings,
        })

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_rows = [
        {
            "target_id": d["target_id"],
            "recipient_name": d["recipient_name"],
            "channel": d["channel"],
            "action_type": d["action_type"],
            "contact_destination": d["contact_destination"],
            "lint_status": d["lint_status"],
            "human_approval_status": "PENDING_REVIEW",
            "length_metric": d["length_metric"],
            "lint_errors": "; ".join(d["lint_errors"]),
            "lint_warnings": "; ".join(d["lint_warnings"]),
            "subject": d["subject"],
            "body": d["body"],
        }
        for d in audited
    ]
    csv_path = out_dir / "followup_drafts_review.csv"
    xlsx_path = out_dir / "followup_drafts_review.xlsx"
    md_path = out_dir / "followup_drafts.md"
    rep_path = out_dir / "lint_report.json"

    write_csv(csv_path, csv_rows)
    xlsx_ok = False if args.no_xlsx else write_xlsx(xlsx_path, csv_rows)
    md_path.write_text(build_md(audited), encoding="utf-8")

    summary = {
        "total_drafts": len(audited),
        "pass": sum(1 for d in audited if d["lint_status"] == "PASS"),
        "warn": sum(1 for d in audited if d["lint_status"] == "WARN"),
        "fail": sum(1 for d in audited if d["lint_status"] == "FAIL"),
    }
    report = {
        "status": "ok" if summary["fail"] == 0 else "lint_failed",
        "config_used": str(args.config) if args.config else "defaults",
        "max_repeat_similarity": max_repeat_sim,
        "max_questions": max_questions,
        "summary": summary,
        "outputs": {
            "review_csv": str(csv_path),
            "review_xlsx": str(xlsx_path) if xlsx_ok else None,
            "review_markdown": str(md_path),
        },
        "drafts": audited,
    }
    rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "drafts"}, ensure_ascii=False, indent=2))
    return 2 if (args.strict and summary["fail"] > 0) else 0


if __name__ == "__main__":
    sys.exit(main())
