#!/usr/bin/env python3
"""
CARE Audit — Universal Deliverables Exporter (CSV + Optional XLSX + Markdown Report).

Consumes `final_verdicts.json` from `merge_audit_verdicts.py` and produces:
  1. `audit_results_all.csv`       (UTF-8-SIG, Excel-friendly)
  2. `audit_needs_review.csv`      (Needs Review & High Risk items prioritized)
  3. `audit_results.xlsx`          (auto-generated when `openpyxl` is installed)
  4. `audit_report.md`             (executive summary, High Risk ledger, A/B
                                    Rapid Binary Review cards, and full appendix)

Requires zero third-party packages (bare Python 3.9+ stdlib).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import openpyxl  # type: ignore
except ImportError:
    openpyxl = None

CSV_COLUMNS = [
    "audit_id",
    "source_entity_id",
    "entity_type",
    "name",
    "country_or_region",
    "city",
    "organization",
    "role_or_title",
    "linked_org_audit_id",
    "final_verdict",
    "review_group",
    "low_footprint",
    "risk_flags",
    "key_finding",
    "verdict_rationale",
    "org_propagation_note",
    "qa_downgrade_reason",
    "evidence_urls",
    "evidence_refs",
    "decision_source",
]


def parse_simple_config(path: Path | None) -> dict[str, Any]:
    """Minimal stdlib parser for flat/list YAML or JSON audit_config files."""
    if not path or not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    cfg: dict[str, Any] = {}
    current_list_key: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        m_item = re.match(r"^\s*-\s+(.+)$", line)
        if m_item and current_list_key:
            val = m_item.group(1).strip().strip('"').strip("'")
            cfg.setdefault(current_list_key, []).append(val)
            continue
        m_kv = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line)
        if m_kv:
            k, v = m_kv.group(1), m_kv.group(2).strip().strip('"').strip("'")
            if v == "":
                current_list_key = k
                cfg.setdefault(k, [])
            else:
                current_list_key = None
                cfg[k] = v
    return cfg


def format_evidence_refs(refs: list[Any]) -> str:
    parts: list[str] = []
    for ref in refs or []:
        if isinstance(ref, dict):
            cid = ref.get("card_id") or "CARD"
            plat = ref.get("platform") or "platform"
            shot = ref.get("screenshot_ref") or ref.get("source_url") or ""
            parts.append(f"{cid} [{plat}: {shot}]" if shot else f"{cid} [{plat}]")
        else:
            parts.append(str(ref))
    return " | ".join(parts)


def flatten_row(rec: dict[str, Any]) -> dict[str, str]:
    return {
        "audit_id": str(rec.get("audit_id") or ""),
        "source_entity_id": str(rec.get("source_entity_id") or ""),
        "entity_type": str(rec.get("entity_type") or ""),
        "name": str(rec.get("name") or ""),
        "country_or_region": str(rec.get("country_or_region") or ""),
        "city": str(rec.get("city") or ""),
        "organization": str(rec.get("organization") or ""),
        "role_or_title": str(rec.get("role_or_title") or ""),
        "linked_org_audit_id": str(rec.get("linked_org_audit_id") or ""),
        "final_verdict": str(rec.get("final_verdict") or ""),
        "review_group": str(rec.get("review_group") or ""),
        "low_footprint": "yes" if rec.get("low_footprint") else "no",
        "risk_flags": ", ".join(rec.get("risk_flags") or []),
        "key_finding": str(rec.get("key_finding") or ""),
        "verdict_rationale": str(rec.get("verdict_rationale") or ""),
        "org_propagation_note": str(rec.get("org_propagation_note") or ""),
        "qa_downgrade_reason": str(rec.get("qa_downgrade_reason") or ""),
        "evidence_urls": " | ".join(rec.get("evidence_urls") or []),
        "evidence_refs": format_evidence_refs(rec.get("evidence_refs") or []),
        "decision_source": str(rec.get("decision_source") or ""),
    }


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def write_xlsx(path: Path, summary: dict[str, Any], all_rows: list[dict[str, str]], review_rows: list[dict[str, str]], title: str) -> bool:
    if openpyxl is None:
        return False
    from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore

    wb = openpyxl.Workbook()

    # Sheet 1: Summary
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append([title])
    ws_sum["A1"].font = Font(size=14, bold=True, color="1B365D")
    ws_sum.append(["Metric", "Count"])
    for cell in ws_sum[2]:
        cell.fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
        cell.font = Font(color="FFFFFF", bold=True)
    metrics = [
        ("Total Audited Entities", summary.get("total", 0)),
        ("Organizations", summary.get("org_count", 0)),
        ("Individuals", summary.get("person_count", 0)),
        ("Pass", summary.get("pass", 0)),
        ("Needs Review (Total)", summary.get("needs_review", 0)),
        ("Needs Review — Group A (Conditional Clearance)", summary.get("needs_review_group_a", 0)),
        ("Needs Review — Group B (Binary Decision)", summary.get("needs_review_group_b", 0)),
        ("High Risk", summary.get("high_risk", 0)),
        ("Low-Footprint Pass (Fairness Rule)", summary.get("low_footprint_pass", 0)),
        ("Primary-URL Hard-Gate Downgrades", summary.get("primary_url_downgrades", 0)),
        ("Org-to-Person Propagated Escalations", summary.get("org_propagated_escalations", 0)),
    ]
    for k, v in metrics:
        ws_sum.append([k, v])
    ws_sum.column_dimensions["A"].width = 46
    ws_sum.column_dimensions["B"].width = 16

    verdict_fills = {
        "Pass": PatternFill(start_color="E6F4EA", end_color="E6F4EA", fill_type="solid"),
        "Needs Review": PatternFill(start_color="FEF7E0", end_color="FEF7E0", fill_type="solid"),
        "High Risk": PatternFill(start_color="FCE8E6", end_color="FCE8E6", fill_type="solid"),
    }

    def populate_sheet(name: str, rows: list[dict[str, str]]) -> None:
        ws = wb.create_sheet(title=name)
        ws.append(CSV_COLUMNS)
        header_fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        verdict_col_idx = CSV_COLUMNS.index("final_verdict") + 1
        for r_idx, row in enumerate(rows, start=2):
            ws.append([row.get(c, "") for c in CSV_COLUMNS])
            vcell = ws.cell(row=r_idx, column=verdict_col_idx)
            if row.get("final_verdict") in verdict_fills:
                vcell.fill = verdict_fills[row["final_verdict"]]
                vcell.font = Font(bold=True)
        ws.freeze_panes = "A2"
        for idx, col in enumerate(CSV_COLUMNS, start=1):
            max_len = max([len(col)] + [min(len(r.get(col, "")), 44) for r in rows[:300]])
            ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = max(13, min(max_len + 4, 46))

    populate_sheet("All Results", all_rows)
    populate_sheet("Needs Review & High Risk", review_rows)
    wb.save(path)
    return True


def md_escape(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def build_markdown_report(title: str, summary: dict[str, Any], records: list[dict[str, Any]], cfg: dict[str, Any]) -> str:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    high_risk = [r for r in records if r["final_verdict"] == "High Risk"]
    group_b = [r for r in records if r["final_verdict"] == "Needs Review" and r.get("review_group") != "A"]
    group_a = [r for r in records if r["final_verdict"] == "Needs Review" and r.get("review_group") == "A"]
    passed = [r for r in records if r["final_verdict"] == "Pass"]

    lines: list[str] = [
        f"# {title}",
        "",
        f"- **Generated**: {now_str}",
        f"- **Engine Tier**: `{cfg.get('engine_tier', 'adaptive')}`",
        f"- **Adapter**: `{cfg.get('adapter', 'overseas_open_web')}`",
        f"- **Enabled Risk Packs**: {', '.join(f'`{p}`' for p in (cfg.get('enabled_risk_packs') or [])) or 'Core Dimensions Only'}",
        "",
        "## 1. Executive Summary",
        "",
        "| Metric | Count |",
        "| :--- | ---: |",
        f"| Total Audited Entities (`org` / `person`) | **{summary.get('total', 0)}** ({summary.get('org_count', 0)} / {summary.get('person_count', 0)}) |",
        f"| **Pass** | {summary.get('pass', 0)} (incl. {summary.get('low_footprint_pass', 0)} low-footprint) |",
        f"| **Needs Review** (Group A / Group B) | {summary.get('needs_review', 0)} ({summary.get('needs_review_group_a', 0)} / {summary.get('needs_review_group_b', 0)}) |",
        f"| **High Risk** (Primary-evidence verified) | {summary.get('high_risk', 0)} |",
        f"| QA Safeguards Triggered (Evidence Downgrades / Org Escalations) | {summary.get('primary_evidence_downgrades', summary.get('primary_url_downgrades', 0))} / {summary.get('org_propagated_escalations', 0)} |",
        "",
    ]

    # Section 2: High Risk Ledger
    lines.append("## 2. High Risk Evidence Ledger")
    lines.append("")
    if not high_risk:
        lines.append("_No High Risk entities identified in this batch._")
        lines.append("")
    else:
        for r in high_risk:
            lines.append(f"### `{r['audit_id']}` — {r['name']} ({r['entity_type']})")
            if r.get("organization") or r.get("role_or_title"):
                lines.append(f"- **Affiliation / Role**: {r.get('role_or_title', '')} @ {r.get('organization', '')}".strip(" @"))
            lines.append(f"- **Risk Flags**: {', '.join(f'`{f}`' for f in (r.get('risk_flags') or [])) or '—'}")
            lines.append(f"- **Key Finding**: {r.get('key_finding', '')}")
            lines.append(f"- **Rationale**: {r.get('verdict_rationale', '')}")
            if r.get("evidence_urls"):
                lines.append("- **Primary Evidence URLs**:")
                for u in r["evidence_urls"]:
                    lines.append(f"  - {u}")
            if r.get("evidence_refs"):
                lines.append("- **Verified Domestic Evidence Cards**:")
                for c in r["evidence_refs"]:
                    if isinstance(c, dict):
                        proof = c.get("screenshot_ref") or c.get("source_url") or "archived"
                        lines.append(f"  - `{c.get('card_id', 'CARD')}` ({c.get('platform', '')} · {c.get('account_or_entity_name', '')} · {c.get('captured_at', '')}): {c.get('excerpt', '')} [{proof}]")
                    else:
                        lines.append(f"  - `{c}`")
            lines.append("")

    # Section 3: Rapid Binary Review
    lines.append("## 3. Rapid Binary Review (`Needs Review`)")
    lines.append("")
    if not group_a and not group_b:
        lines.append("_No Needs Review items require human sign-off._")
        lines.append("")
    else:
        lines.append("### Group B — Substantive Binary Decisions (Action Needed)")
        lines.append("")
        if not group_b:
            lines.append("_None._")
            lines.append("")
        else:
            for r in group_b:
                lines.append(f"#### `{r['audit_id']}` — {r['name']} ({r['entity_type']})")
                lines.append(f"- **Core Issue**: {r.get('key_finding') or r.get('verdict_rationale')}")
                if r.get("org_propagation_note"):
                    lines.append(f"- **Org Propagation**: {r['org_propagation_note']}")
                if r.get("qa_downgrade_reason"):
                    lines.append(f"- **QA Notice**: `{r['qa_downgrade_reason']}`")
                opts = r.get("binary_options") or {}
                lines.append(f"- **Option A**: {opts.get('option_a') or 'Proceed conditionally (document scope boundaries).'}")
                lines.append(f"- **Option B**: {opts.get('option_b') or 'Defer or exclude from this batch.'}")
                if r.get("evidence_urls"):
                    lines.append(f"- **Evidence URLs**: {' | '.join(r['evidence_urls'][:3])}")
                if r.get("evidence_refs"):
                    lines.append(f"- **Evidence Cards**: {format_evidence_refs(r['evidence_refs'][:3])}")
                lines.append("")

        lines.append("### Group A — Conditional Clearance (Batch Approve Unless Objected)")
        lines.append("")
        if not group_a:
            lines.append("_None._")
            lines.append("")
        else:
            lines.append("| Audit ID | Name | Type | Summary Note | Evidence |")
            lines.append("| :--- | :--- | :--- | :--- | :--- |")
            for r in group_a:
                ev = r["evidence_urls"][0] if r.get("evidence_urls") else "—"
                lines.append(
                    f"| `{r['audit_id']}` | {md_escape(r['name'])} | {r['entity_type']} | "
                    f"{md_escape(r.get('key_finding') or r.get('verdict_rationale'))} | {md_escape(ev)} |"
                )
            lines.append("")

    # Section 4: Full Appendix
    lines.append("## 4. Full Audit Results Appendix")
    lines.append("")
    lines.append("| Audit ID | Name | Type | Org / Role | Verdict | Group | Flags | Key Finding |")
    lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    for r in records:
        org_role = " / ".join(x for x in (r.get("organization"), r.get("role_or_title")) if x) or "—"
        flags = ", ".join(r.get("risk_flags") or []) or ("low_footprint" if r.get("low_footprint") else "—")
        lines.append(
            f"| `{r['audit_id']}` | {md_escape(r['name'])} | {r['entity_type']} | "
            f"{md_escape(org_role)} | **{r['final_verdict']}** | {r.get('review_group') or '—'} | "
            f"{md_escape(flags)} | {md_escape(r.get('key_finding') or 'No adverse findings.')} |"
        )
    lines.append("")
    lines.append("---")
    lines.append(f"_Total Pass: {len(passed)} · Needs Review: {len(group_a) + len(group_b)} · High Risk: {len(high_risk)}. OSINT reference only; not legal advice._")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export CARE Audit deliverables (CSV, optional XLSX, and Markdown report).")
    parser.add_argument("--input", required=True, help="final_verdicts.json from merge_audit_verdicts.py")
    parser.add_argument("--output-dir", required=True, help="Directory for exported deliverables")
    parser.add_argument("--title", default="CARE Overseas Due Diligence Report", help="Report title")
    parser.add_argument("--config", help="Optional audit_config.yaml or .json to reflect active settings in report header")
    parser.add_argument("--no-xlsx", action="store_true", help="Skip optional .xlsx generation even if openpyxl is installed")
    args = parser.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    summary = payload.get("summary") or {}
    records: list[dict[str, Any]] = payload.get("records") or []
    cfg = parse_simple_config(Path(args.config)) if args.config else {}

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    all_rows = [flatten_row(r) for r in records]
    priority_order = {"High Risk": 0, "Needs Review": 1}
    review_records = sorted(
        [r for r in records if r.get("final_verdict") in ("High Risk", "Needs Review")],
        key=lambda r: (priority_order.get(r["final_verdict"], 9), 0 if r.get("review_group") == "B" else 1, r["audit_id"]),
    )
    review_rows = [flatten_row(r) for r in review_records]

    all_csv = out_dir / "audit_results_all.csv"
    review_csv = out_dir / "audit_needs_review.csv"
    xlsx_path = out_dir / "audit_results.xlsx"
    md_path = out_dir / "audit_report.md"

    write_csv(all_csv, all_rows)
    write_csv(review_csv, review_rows)
    xlsx_written = False if args.no_xlsx else write_xlsx(xlsx_path, summary, all_rows, review_rows, args.title)
    md_path.write_text(build_markdown_report(args.title, summary, records, cfg), encoding="utf-8")

    print(json.dumps({
        "status": "ok",
        "outputs": {
            "all_csv": str(all_csv),
            "needs_review_csv": str(review_csv),
            "xlsx": str(xlsx_path) if xlsx_written else None,
            "markdown_report": str(md_path),
        },
        "summary": summary,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
