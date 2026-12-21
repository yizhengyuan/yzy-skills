#!/usr/bin/env python3
"""
CARE Audit — Domestic Capture-vs-Audit Evidence Card Ingestor (stdlib-first).

Ingests neutral objective evidence cards collected from login-gated or closed
domestic platforms (WeChat OA / Channels, Xiaohongshu, Douyin, Qichacha, etc.)
in JSON, CSV, XLSX (optional openpyxl), or Markdown table format:
  1. Strips any accidental subjective verdict/opinion fields (enforcing strict
     Capture-vs-Audit bias separation).
  2. Links cards to `manifest.json` entities by `audit_id` or normalized name.
  3. Validates the 5-field completeness rule required to satisfy CARE Audit's
     Primary Evidence Hard Gate (`platform`, `account_or_entity_name`,
     `captured_at`, `excerpt`, and either valid `source_url` or `screenshot_ref`).
  4. Emits `evidence_bundle.json` (for `merge_audit_verdicts.py --evidence-bundle`)
     and optionally attaches neutral cards onto blind shards (`--attach-shards`).
"""

from __future__ import annotations

import argparse
import csv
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

SUBJECTIVE_FIELDS_TO_STRIP = {
    "verdict", "suggested_verdict", "final_verdict", "risk_level", "priority",
    "rating", "score", "reviewer_opinion", "opinion", "recommendation",
    "internal_note", "bias_note",
}


def clean(val: Any) -> str:
    if val is None:
        return ""
    text = str(val).replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    return re.sub(r"\s+", " ", text).strip()


def norm_name(val: str) -> str:
    return re.sub(r"[\s\-_（）()·•,，.。]+", "", clean(val).lower())


def is_valid_http_url(url: str) -> bool:
    parsed = urlparse(clean(url))
    return parsed.scheme in ("http", "https") and bool(parsed.netloc) and "." in parsed.netloc


def parse_markdown_table(text: str) -> list[dict[str, str]]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("|")]
    if len(lines) < 3:
        return []
    headers = [clean(c).strip("`*") for c in lines[0].strip("|").split("|")]
    rows: list[dict[str, str]] = []
    for ln in lines[2:]:
        if re.match(r"^\|[\s:\-|]+\|$", ln):
            continue
        cells = [clean(c) for c in ln.strip("|").split("|")]
        row = {headers[i]: (cells[i] if i < len(cells) else "") for i in range(len(headers)) if headers[i]}
        if any(row.values()):
            rows.append(row)
    return rows


def load_raw_cards(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for k in ("cards", "evidence_cards", "items", "records", "data"):
                if isinstance(raw.get(k), list):
                    raw = raw[k]
                    break
        if not isinstance(raw, list):
            raise ValueError(f"JSON file {path} must contain a list of evidence card objects.")
        return [r for r in raw if isinstance(r, dict)]

    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return [{clean(k): clean(v) for k, v in r.items() if k is not None} for r in csv.DictReader(f) if any(clean(v) for v in r.values())]

    if suffix in (".md", ".markdown"):
        return parse_markdown_table(path.read_text(encoding="utf-8"))

    if suffix in (".xlsx", ".xlsm"):
        if openpyxl is None:
            raise RuntimeError("Reading .xlsx requires `openpyxl`. Install it or use JSON/CSV/Markdown.")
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

    raise ValueError(f"Unsupported evidence card format: {path.suffix}. Use .json, .csv, .md, or .xlsx.")


def pick(row: dict[str, Any], keys: tuple[str, ...]) -> str:
    lower = {str(k).lower(): v for k, v in row.items()}
    for k in keys:
        if k in row and clean(row[k]):
            return clean(row[k])
        if k.lower() in lower and clean(lower[k.lower()]):
            return clean(lower[k.lower()])
    return ""


def validate_card(card: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    for req in ("platform", "account_or_entity_name", "captured_at", "excerpt"):
        if not card.get(req):
            issues.append(f"missing_{req}")
    has_url = is_valid_http_url(card.get("source_url", ""))
    has_shot = bool(card.get("screenshot_ref"))
    if card.get("source_url") and not has_url:
        issues.append("invalid_source_url")
    if not has_url and not has_shot:
        issues.append("missing_source_url_and_screenshot_ref")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate, bias-strip, and bundle domestic Capture-vs-Audit evidence cards.")
    parser.add_argument("--cards", nargs="+", required=True, help="One or more evidence card files (.json, .csv, .md, or .xlsx)")
    parser.add_argument("--manifest", help="Optional manifest.json from normalize_audit_input.py to link audit_id")
    parser.add_argument("--output", required=True, help="Output evidence_bundle.json path")
    parser.add_argument("--attach-shards", help="Optional output dir to write blind entity files with neutral cards attached")
    args = parser.parse_args()

    entities: dict[str, dict[str, Any]] = {}
    name_to_audit_id: dict[str, str] = {}
    if args.manifest and Path(args.manifest).exists():
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        entities = manifest.get("entities") or {}
        for aid, meta in entities.items():
            nm = norm_name(meta.get("name", ""))
            if nm:
                name_to_audit_id[nm] = aid
            for al in meta.get("aliases") or []:
                an = norm_name(al)
                if an and an not in name_to_audit_id:
                    name_to_audit_id[an] = aid

    cards_by_id: dict[str, dict[str, Any]] = {}
    cards_by_audit_id: dict[str, list[str]] = {}
    unmatched_cards: list[str] = []
    stripped_field_hits = 0
    counter = 0

    for card_path_str in args.cards:
        for raw in load_raw_cards(Path(card_path_str)):
            counter += 1
            for k in list(raw.keys()):
                if str(k).lower() in SUBJECTIVE_FIELDS_TO_STRIP and clean(raw[k]):
                    stripped_field_hits += 1

            cid = pick(raw, ("card_id", "id", "证据卡编号")) or f"CARD-{counter:04d}"
            while cid in cards_by_id:
                cid = f"{cid}_{counter}"

            explicit_aid = pick(raw, ("audit_id", "主体编号"))
            entity_name = pick(raw, ("entity_name", "name", "主体名称", "被查对象"))
            account_name = pick(raw, ("account_or_entity_name", "account_name", "账号名", "主体名")) or entity_name

            resolved_aid = ""
            if explicit_aid and (not entities or explicit_aid in entities):
                resolved_aid = explicit_aid
            elif entity_name and norm_name(entity_name) in name_to_audit_id:
                resolved_aid = name_to_audit_id[norm_name(entity_name)]
            elif account_name and norm_name(account_name) in name_to_audit_id:
                resolved_aid = name_to_audit_id[norm_name(account_name)]

            card = {
                "card_id": cid,
                "audit_id": resolved_aid or explicit_aid,
                "entity_name": entity_name or (entities.get(resolved_aid, {}).get("name", "") if resolved_aid else ""),
                "platform": pick(raw, ("platform", "平台")),
                "account_or_entity_name": account_name,
                "verified_owner_entity": pick(raw, ("verified_owner_entity", "owner_entity", "认证主体", "企业全称")),
                "fact_category": pick(raw, ("fact_category", "category", "事实类别")) or "general_public_record",
                "published_date": pick(raw, ("published_date", "date", "发布日期")),
                "captured_at": pick(raw, ("captured_at", "采集时间")),
                "source_url": pick(raw, ("source_url", "url", "链接")),
                "screenshot_ref": pick(raw, ("screenshot_ref", "screenshot", "截图编号", "截图路径")),
                "excerpt": pick(raw, ("excerpt", "quote", "fact", "原文摘录", "客观事实")),
            }

            issues = validate_card(card)
            card["verified_complete"] = len(issues) == 0
            card["validation_issues"] = issues

            cards_by_id[cid] = card
            if card["audit_id"]:
                cards_by_audit_id.setdefault(card["audit_id"], []).append(cid)
            else:
                unmatched_cards.append(cid)

    verified_count = sum(1 for c in cards_by_id.values() if c["verified_complete"])
    incomplete_count = len(cards_by_id) - verified_count

    bundle = {
        "schema_version": "care-evidence-bundle/1.0",
        "bias_stripped": True,
        "subjective_fields_stripped_count": stripped_field_hits,
        "summary": {
            "total_cards": len(cards_by_id),
            "verified_complete_cards": verified_count,
            "incomplete_cards": incomplete_count,
            "linked_entities": len(cards_by_audit_id),
            "unmatched_cards": len(unmatched_cards),
        },
        "unmatched_card_ids": unmatched_cards,
        "cards_by_audit_id": cards_by_audit_id,
        "cards_by_id": cards_by_id,
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    attached_files: list[str] = []
    if args.attach_shards and entities:
        attach_dir = Path(args.attach_shards)
        attach_dir.mkdir(parents=True, exist_ok=True)
        orgs_enriched: list[dict[str, Any]] = []
        people_enriched: list[dict[str, Any]] = []
        for aid, meta in entities.items():
            rec = dict(meta)
            rec["attached_evidence_cards"] = [cards_by_id[cid] for cid in cards_by_audit_id.get(aid, [])]
            if meta.get("entity_type") == "org":
                orgs_enriched.append(rec)
            else:
                people_enriched.append(rec)
        p_org = attach_dir / "blind_orgs_with_evidence.json"
        p_per = attach_dir / "blind_people_with_evidence.json"
        p_org.write_text(json.dumps(orgs_enriched, ensure_ascii=False, indent=2), encoding="utf-8")
        p_per.write_text(json.dumps(people_enriched, ensure_ascii=False, indent=2), encoding="utf-8")
        attached_files = [str(p_org), str(p_per)]

    print(json.dumps({
        "status": "ok",
        "output": str(out_path),
        "summary": bundle["summary"],
        "subjective_fields_stripped_count": stripped_field_hits,
        "attached_files": attached_files,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
