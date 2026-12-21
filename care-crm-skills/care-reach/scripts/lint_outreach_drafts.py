#!/usr/bin/env python3
"""
CARE Reach — Anti-AI-Slop, Anchor-Evidence & Anti-Spam Draft Linter (stdlib-first).

Implements "Use Agents to scale care, not spam" in code. Checks every draft
across 6 quality gates and exports human-review deliverables (draft-only;
never sends messages):
  1. Global Do-Not-Contact check & valid channel validation (rejects unknown channels)
  2. Channel length caps (EN words / ZH characters, plus verification-note caps)
  3. AI-cliche & low-reply phrase blacklist (EN + ZH + optional profile phrases)
  4. First-touch friction guard (no Calendly/scheduling links, social DM link
     blocks, domestic Xiaohongshu/Douyin off-platform contact protection)
  5. Personalization anchor primary-evidence hard gate (`anchor_verified`
     defaults to False; drafts citing a recipient's work/article MUST provide
     both a valid HTTP(S) `anchor_source_url` and verbatim `anchor_quote`)
  6. Unresolved placeholder guard + cross-draft anti-blast similarity guard

Outputs:
  - reach_drafts_review.csv   (UTF-8-SIG, Excel-ready, human_approval_status)
  - reach_drafts_review.xlsx  (auto-generated when `openpyxl` is installed)
  - reach_drafts.md           (scannable per-recipient review cards)
  - lint_report.json          (full structured QA summary)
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

CHANNEL_CAPS: dict[str, dict[str, int]] = {
    "email_direct": {"en_words": 135, "zh_chars": 260, "max_urls": 1, "note_chars": 0},
    "email_formal": {"en_words": 260, "zh_chars": 480, "max_urls": 2, "note_chars": 0},
    "linkedin": {"en_words": 65, "zh_chars": 140, "max_urls": 0, "note_chars": 280},
    "x_dm": {"en_words": 50, "zh_chars": 110, "max_urls": 0, "note_chars": 0},
    "instagram_dm": {"en_words": 50, "zh_chars": 110, "max_urls": 0, "note_chars": 0},
    "xiaohongshu_dm": {"en_words": 60, "zh_chars": 120, "max_urls": 0, "note_chars": 0},
    "douyin_dm": {"en_words": 60, "zh_chars": 120, "max_urls": 0, "note_chars": 0},
    "wechat": {"en_words": 80, "zh_chars": 160, "max_urls": 1, "note_chars": 30},
}

DEFAULT_FORBIDDEN_EN = [
    "i hope this email finds you well",
    "hope this finds you well",
    "pick your brain",
    "synergy",
    "game-changer",
    "delve into",
    "circle back",
    "touching base",
    "thoughts?",
    "i never heard back",
    "unlock your potential",
    "revolutionary solution",
]

DEFAULT_FORBIDDEN_ZH = [
    "打扰了冒昧联系",
    "冒昧打扰您",
    "深度赋能",
    "生态抓手",
    "强强联合",
    "战略共创",
    "期待您的回复并尽快安排会议",
    "久仰大名",
]

LEGAL_SUFFIXES = {
    "ltd", "limited", "inc", "incorporated", "llc", "llp", "plc", "corp",
    "corporation", "co", "company", "gmbh", "ag", "sa", "sarl", "bv", "nv",
    "pty", "foundation", "trust", "charity", "cic", "cio", "association",
    "institute", "the",
}

CALENDAR_RE = re.compile(r"(calendly\.com|cal\.com/|tidycal\.com|youcanbook\.me|meetings\.hubspot\.com)", flags=re.IGNORECASE)
URL_RE = re.compile(r"https?://[^\s<>\"'）)]+", flags=re.IGNORECASE)
PLACEHOLDER_RE = re.compile(r"(\{\{[^}]+\}\}|\[(?:Name|First Name|Company|Topic|Link|Insert[^\]]*)\]|【(?:填入|此处|待补)[^】]*】|\bTBD\b|\bTODO\b)", flags=re.IGNORECASE)
DOMESTIC_OFFPLATFORM_RE = re.compile(r"(加我微信|加个微信|微信号|v信|加v|\+v\b|vx[:：\s]*[a-z0-9_\-]|1[3-9]\d{9})", flags=re.IGNORECASE)
ANCHOR_CLAIM_RE = re.compile(
    r"(\byour\s+(?:recent\s+|latest\s+|new\s+|last\s+)?(?:article|essay|paper|post|piece|book|talk|podcast|report|study|interview|work|thread|video|note|analysis|editorial|newsletter|keynote)\b"
    r"|\b(?:read|loved|saw|enjoyed|listened\s+to|watched)\s+your\b"
    r"|看了[您你].{0,10}(?:文章|笔记|视频|播客|报告|论文|演讲|专访|观点|帖子|作品)"
    r"|读了[您你]|拜读了?[您你]?|[您你](?:上篇|最近|近期|那篇|那期|这篇).{0,10}(?:文章|笔记|视频|播客|报告|论文|分享|专题))",
    flags=re.IGNORECASE,
)
CJK_RE = re.compile(r"[\u4e00-\u9fff]")

CSV_COLUMNS = [
    "target_id",
    "recipient_name",
    "organization",
    "channel",
    "scenario",
    "language",
    "contact_destination",
    "lint_status",
    "human_approval_status",
    "length_metric",
    "anchor_verified",
    "anchor_source_url",
    "anchor_quote",
    "lint_errors",
    "lint_warnings",
    "warmup_plan",
    "subject",
    "verification_note",
    "body",
]


def clean(val: Any) -> str:
    return "" if val is None else str(val).strip()


def parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    return clean(val).lower() in ("true", "1", "yes", "y", "on")


def is_valid_http_url(url: str) -> bool:
    parsed = urlparse(clean(url))
    return parsed.scheme in ("http", "https") and bool(parsed.netloc) and "." in parsed.netloc


def norm_key(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", clean(text).lower(), flags=re.UNICODE)
    tokens = [t for t in cleaned.split() if t and t not in LEGAL_SUFFIXES]
    return " ".join(tokens) if tokens else " ".join(cleaned.split())


def normalize_email(email: str) -> str:
    val = clean(email).lower()
    return val if "@" in val else ""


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
    n_email = normalize_email(dest)
    u_key = normalize_url_key(dest) if not n_email and dest else ""
    for e in dnc_entries:
        e_uid = clean(e.get("entity_uid")).lower()
        if e_uid and tid.lower() == e_uid:
            return f"uid:{e_uid}"
        e_emails = {normalize_email(x) for x in (e.get("emails") or []) if normalize_email(x)}
        if n_email and n_email in e_emails:
            return f"email:{n_email}"
        e_urls = {normalize_url_key(x) for x in (e.get("urls") or []) if normalize_url_key(x)}
        if u_key and u_key in e_urls:
            return f"url:{u_key}"
        e_name = norm_key(str(e.get("norm_name") or e.get("name") or ""))
        e_org = norm_key(str(e.get("norm_org") or e.get("organization") or ""))
        if e_name and n_name == e_name:
            if not e_org or not n_org or n_org == e_org:
                return f"name:{e.get('name') or e_name}"
    return ""


def parse_profile_forbidden(path: Path | None) -> list[str]:
    if not path or not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    out: list[str] = []
    in_block = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if re.match(r"^\s*forbidden_phrases:\s*$", line):
            in_block = True
            continue
        if in_block:
            m = re.match(r"^\s*-\s+(.+)$", line)
            if m:
                out.append(m.group(1).strip().strip('"').strip("'"))
            elif line.strip() and not line.startswith(" "):
                in_block = False
    return out


def measure_length(text: str, language: str) -> tuple[int, str, str]:
    cjk_count = len(CJK_RE.findall(text))
    words = re.findall(r"[A-Za-z0-9]+(?:['\-][A-Za-z0-9]+)*", text)
    if language.lower().startswith("zh") or cjk_count >= 12:
        non_ws = len(re.sub(r"\s+", "", text))
        return non_ws, "zh_chars", f"{non_ws} chars"
    return len(words), "en_words", f"{len(words)} words"


def normalize_for_similarity(text: str, recipient_name: str, org: str) -> str:
    s = text.lower()
    for token in (recipient_name, org):
        t = token.strip().lower()
        if len(t) >= 2:
            s = s.replace(t, " ")
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"[^\w\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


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
    ws.title = "Reach Drafts Review"
    ws.append(CSV_COLUMNS)
    hfill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    hfont = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = hfill
        cell.font = hfont
        cell.alignment = Alignment(vertical="center", wrap_text=True)

    status_fills = {
        "PASS": PatternFill(start_color="E6F4EA", end_color="E6F4EA", fill_type="solid"),
        "WARN": PatternFill(start_color="FEF7E0", end_color="FEF7E0", fill_type="solid"),
        "FAIL": PatternFill(start_color="FCE8E6", end_color="FCE8E6", fill_type="solid"),
    }
    st_idx = CSV_COLUMNS.index("lint_status") + 1
    for r_i, row in enumerate(rows, start=2):
        ws.append([row.get(c, "") for c in CSV_COLUMNS])
        cell = ws.cell(row=r_i, column=st_idx)
        if row.get("lint_status") in status_fills:
            cell.fill = status_fills[row["lint_status"]]
            cell.font = Font(bold=True)
    ws.freeze_panes = "A2"
    for idx, col in enumerate(CSV_COLUMNS, start=1):
        width = 48 if col in ("body", "warmup_plan", "anchor_quote") else 22
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = width
    wb.save(path)
    return True


def build_review_markdown(audited: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> str:
    pass_n = sum(1 for x in audited if x["lint_status"] == "PASS")
    warn_n = sum(1 for x in audited if x["lint_status"] == "WARN")
    fail_n = sum(1 for x in audited if x["lint_status"] == "FAIL")
    lines = [
        "# CARE Reach — Human Review Draft Pack (Draft-Only)",
        "",
        "> **Reminder**: CARE Reach never auto-sends. Review each card, confirm personalization anchor provenance, and send manually via the target's preferred channel.",
        "",
        f"- **Total Drafts**: {len(audited)} (`PASS`: {pass_n} · `WARN`: {warn_n} · `FAIL`: {fail_n})",
        f"- **Cross-Draft Similarity Alerts**: {len(pairs)}",
        "",
    ]
    if pairs:
        lines.append("## Anti-Blast Similarity Alerts")
        lines.append("")
        for p in pairs:
            lines.append(f"- `{p['draft_a']}` vs `{p['draft_b']}` ({p['channel']}): similarity **{p['similarity']:.2f}** — rewrite unique personalization anchors before sending.")
        lines.append("")

    lines.append("## Draft Cards for Human Sign-Off")
    lines.append("")
    for d in audited:
        lines.append(f"### `{d['target_id']}` — {d['recipient_name']} ({d['organization'] or 'Independent'}) · `{d['channel']}` · **{d['lint_status']}**")
        lines.append(f"- **Scenario / Language**: `{d['scenario']}` / `{d['language']}` · **Length**: {d['length_metric']} · **Anchor Verified**: {'Yes' if d['anchor_verified'] else 'No (verify source before sending)'}")
        if d["anchor_source_url"] or d["anchor_quote"]:
            lines.append(f"- **Anchor Evidence**: {d['anchor_source_url'] or '—'} · Quote: `{d['anchor_quote'] or '—'}`")
        lines.append(f"- **Destination**: {d['contact_destination'] or '—'}")
        if d["warmup_plan"]:
            lines.append(f"- **Pre-DM Warm-Up Plan**: {d['warmup_plan']}")
        if d["lint_errors"]:
            lines.append(f"- **Lint Errors (Fix Required)**: {'; '.join(d['lint_errors'])}")
        if d["lint_warnings"]:
            lines.append(f"- **Lint Warnings**: {'; '.join(d['lint_warnings'])}")
        if d["subject"]:
            lines.append(f"- **Subject**: `{d['subject']}`")
        if d["verification_note"]:
            lines.append(f"- **Connection / Verification Note**: {d['verification_note']}")
        lines.append("")
        lines.append("```text")
        lines.append(d["body"])
        lines.append("```")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint outreach drafts for DNC compliance, anchor evidence, anti-AI-slop, length, friction, placeholders, and anti-blast similarity.")
    parser.add_argument("--input", required=True, help="Drafts JSON file (list or {'drafts': [...]})")
    parser.add_argument("--output-dir", required=True, help="Output directory for review CSV/XLSX/MD and lint_report.json")
    parser.add_argument("--profile", help="Optional reach_profile.yaml to import custom forbidden_phrases")
    parser.add_argument("--dnc-file", help="Global Do-Not-Contact JSON path (default: $CARE_DNC_FILE or ~/.care/do_not_contact.json)")
    parser.add_argument("--no-global-dnc", action="store_true", help="Disable global Do-Not-Contact check (not recommended)")
    parser.add_argument("--max-similarity", type=float, default=0.72, help="Max allowed cross-draft similarity ratio within same channel (default: 0.72)")
    parser.add_argument("--strict", action="store_true", help="Exit code 2 if any draft has FAIL status")
    parser.add_argument("--no-xlsx", action="store_true", help="Skip optional .xlsx generation")
    args = parser.parse_args()

    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    drafts = raw.get("drafts") if isinstance(raw, dict) else raw
    if not isinstance(drafts, list):
        raise SystemExit("Input JSON must be a list of draft objects or {'drafts': [...]}.")

    dnc_path = resolve_dnc_path(args.dnc_file, args.no_global_dnc)
    dnc_entries = load_global_dnc(dnc_path)

    extra_forbidden = parse_profile_forbidden(Path(args.profile)) if args.profile else []
    forbidden_en = sorted({p.lower() for p in DEFAULT_FORBIDDEN_EN + [x for x in extra_forbidden if not CJK_RE.search(x)]})
    forbidden_zh = sorted({p for p in DEFAULT_FORBIDDEN_ZH + [x for x in extra_forbidden if CJK_RE.search(x)]})

    audited: list[dict[str, Any]] = []
    for idx, d in enumerate(drafts, start=1):
        tid = clean(d.get("target_id") or d.get("entity_uid") or d.get("audit_id")) or f"DRAFT-{idx:04d}"
        name = clean(d.get("recipient_name") or d.get("name"))
        org = clean(d.get("organization"))
        channel = clean(d.get("channel") or "email_direct").lower()
        scenario = clean(d.get("scenario") or "partnership_bd")
        lang = clean(d.get("language") or "en")
        subject = clean(d.get("subject"))
        note = clean(d.get("verification_note") or d.get("connection_note"))
        body = clean(d.get("body"))
        warmup = clean(d.get("warmup_plan"))
        dest = clean(d.get("contact_destination"))
        anchor_url = clean(d.get("anchor_source_url"))
        anchor_quote = clean(d.get("anchor_quote"))
        # Default anchor_verified is strictly False (must be backed by source URL + quote)
        explicit_verified = parse_bool(d.get("anchor_verified", False))
        allow_cal = parse_bool(d.get("allow_calendar_link", False))

        errors: list[str] = []
        warnings: list[str] = []

        # Gate 1: Global DNC & valid channel check
        dnc_hit = match_global_dnc(tid, name, org, dest, dnc_entries)
        if dnc_hit:
            errors.append(f"blocked_global_do_not_contact ({dnc_hit})")

        if channel not in CHANNEL_CAPS:
            errors.append(f"unknown_channel:{channel}")
            caps = CHANNEL_CAPS["email_direct"]
        else:
            caps = CHANNEL_CAPS[channel]

        if not body:
            errors.append("empty_body")

        # Gate 2: Channel length caps
        count_val, metric_key, metric_label = measure_length(body, lang)
        cap_limit = caps.get(metric_key, 260)
        if count_val > cap_limit:
            warnings.append(f"length_exceeds_{channel}_cap ({metric_label} > {cap_limit})")
        if channel in ("email_direct", "email_formal") and not subject:
            errors.append("missing_email_subject")
        if caps["note_chars"] > 0 and note:
            nlen = len(note)
            if nlen > caps["note_chars"]:
                errors.append(f"verification_note_too_long ({nlen} > {caps['note_chars']} chars)")
        if channel == "wechat" and not note:
            warnings.append("missing_wechat_verification_note")

        # Gate 3: AI cliches & low-reply phrases
        combined = "\n".join([subject, note, body])
        combined_low = combined.lower()
        for phrase in forbidden_en:
            if phrase in combined_low:
                errors.append(f"cliche_detected:{phrase}")
        for phrase in forbidden_zh:
            if phrase in combined:
                errors.append(f"cliche_detected:{phrase}")
        if channel == "wechat" and re.match(r"^(在吗|你好|您好)[？?！!。.]?$", body):
            errors.append("empty_greeting_only")

        # Gate 4: First-touch high-friction & platform risk guard
        if CALENDAR_RE.search(combined) and not allow_cal:
            errors.append("first_touch_calendar_link_blocked")
        urls_found = URL_RE.findall(body)
        if len(urls_found) > caps["max_urls"]:
            if caps["max_urls"] == 0:
                errors.append(f"first_touch_social_dm_url_not_allowed ({len(urls_found)} URLs)")
            else:
                warnings.append(f"too_many_urls ({len(urls_found)} > {caps['max_urls']})")
        if channel in ("xiaohongshu_dm", "douyin_dm") and DOMESTIC_OFFPLATFORM_RE.search(combined):
            errors.append("domestic_dm_offplatform_contact_risk")

        # Gate 5: Personalization anchor primary-evidence hard gate
        claims_work_anchor = bool(ANCHOR_CLAIM_RE.search(combined)) or bool(anchor_url) or bool(anchor_quote)
        has_valid_anchor_url = is_valid_http_url(anchor_url)
        has_anchor_quote = bool(anchor_quote)
        if claims_work_anchor or explicit_verified:
            if not has_valid_anchor_url:
                errors.append("unverified_anchor_missing_source_url")
            if not has_anchor_quote:
                errors.append("unverified_anchor_missing_quote")
            anchor_verified = has_valid_anchor_url and has_anchor_quote
        else:
            anchor_verified = False
            warnings.append("personalization_anchor_unverified")

        # Gate 6a: Unresolved placeholders
        ph_matches = PLACEHOLDER_RE.findall(combined)
        if ph_matches:
            errors.append(f"unresolved_placeholders:{', '.join(sorted(set(ph_matches)))}")

        audited.append({
            "target_id": tid,
            "recipient_name": name,
            "organization": org,
            "channel": channel,
            "scenario": scenario,
            "language": lang,
            "contact_destination": dest,
            "length_metric": metric_label,
            "anchor_verified": anchor_verified,
            "anchor_source_url": anchor_url,
            "anchor_quote": anchor_quote,
            "warmup_plan": warmup,
            "subject": subject,
            "verification_note": note,
            "body": body,
            "norm_body": normalize_for_similarity(body, name, org),
            "lint_errors": errors,
            "lint_warnings": warnings,
            "lint_status": "PASS",
        })

    # Gate 6b: Cross-draft anti-blast similarity guard within same channel
    similarity_alerts: list[dict[str, Any]] = []
    for i in range(len(audited)):
        for j in range(i + 1, len(audited)):
            a, b = audited[i], audited[j]
            if a["channel"] != b["channel"] or not a["norm_body"] or not b["norm_body"]:
                continue
            ratio = difflib.SequenceMatcher(None, a["norm_body"], b["norm_body"]).ratio()
            if ratio >= args.max_similarity:
                similarity_alerts.append({
                    "draft_a": a["target_id"],
                    "draft_b": b["target_id"],
                    "channel": a["channel"],
                    "similarity": round(ratio, 3),
                })
                msg = f"anti_blast_high_similarity_with_{b['target_id']} ({ratio:.2f} >= {args.max_similarity:.2f})"
                a["lint_errors"].append(msg)
                b["lint_errors"].append(f"anti_blast_high_similarity_with_{a['target_id']} ({ratio:.2f} >= {args.max_similarity:.2f})")

    for d in audited:
        if d["lint_errors"]:
            d["lint_status"] = "FAIL"
        elif d["lint_warnings"]:
            d["lint_status"] = "WARN"
        else:
            d["lint_status"] = "PASS"
        d.pop("norm_body", None)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_rows = [
        {
            "target_id": d["target_id"],
            "recipient_name": d["recipient_name"],
            "organization": d["organization"],
            "channel": d["channel"],
            "scenario": d["scenario"],
            "language": d["language"],
            "contact_destination": d["contact_destination"],
            "lint_status": d["lint_status"],
            "human_approval_status": "PENDING_REVIEW",
            "length_metric": d["length_metric"],
            "anchor_verified": "yes" if d["anchor_verified"] else "no",
            "anchor_source_url": d["anchor_source_url"],
            "anchor_quote": d["anchor_quote"],
            "lint_errors": "; ".join(d["lint_errors"]),
            "lint_warnings": "; ".join(d["lint_warnings"]),
            "warmup_plan": d["warmup_plan"],
            "subject": d["subject"],
            "verification_note": d["verification_note"],
            "body": d["body"],
        }
        for d in audited
    ]

    csv_path = out_dir / "reach_drafts_review.csv"
    xlsx_path = out_dir / "reach_drafts_review.xlsx"
    md_path = out_dir / "reach_drafts.md"
    rep_path = out_dir / "lint_report.json"

    write_csv(csv_path, csv_rows)
    xlsx_ok = False if args.no_xlsx else write_xlsx(xlsx_path, csv_rows)
    md_path.write_text(build_review_markdown(audited, similarity_alerts), encoding="utf-8")

    summary = {
        "total_drafts": len(audited),
        "pass": sum(1 for d in audited if d["lint_status"] == "PASS"),
        "warn": sum(1 for d in audited if d["lint_status"] == "WARN"),
        "fail": sum(1 for d in audited if d["lint_status"] == "FAIL"),
        "similarity_alerts": len(similarity_alerts),
    }
    report = {
        "status": "ok" if summary["fail"] == 0 else "lint_failed",
        "summary": summary,
        "similarity_alerts": similarity_alerts,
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
