#!/usr/bin/env python3
"""
CARE Audit — Final Verdict Merger with Org-First Propagation & Primary Evidence Hard Gate.

Merges auto-passed items and Pass-2 / arbitration decisions against manifest.json:
  1. Applies org-first propagation (linked org High Risk -> escalates clean
     individual Pass to Needs Review Group B; linked org Needs Review -> adds
     informational note).
  2. Enforces Primary Evidence Hard Gate: any `High Risk` verdict must carry
     EITHER at least one valid HTTP(S) `evidence_urls` entry OR at least one
     complete structured Evidence Card (`evidence_refs`, verified via
     `--evidence-bundle` or inline 5-field completeness check). Otherwise it is
     automatically downgraded to `Needs Review` with
     `qa_downgrade_reason: "missing_primary_evidence_for_high_risk"`.
  3. Unseals `sealed_key.json` ONLY after verdicts are finalized for audit trail.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


def is_valid_http_url(url: str) -> bool:
    parsed = urlparse((url or "").strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc) and "." in parsed.netloc


def resolve_verified_evidence_cards(raw_refs: list[Any], cards_by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Resolve card IDs against evidence_bundle.json or validate inline structured evidence cards."""
    resolved: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for ref in raw_refs or []:
        card: dict[str, Any] | None = None
        if isinstance(ref, str):
            cid = ref.strip()
            if cid and cid in cards_by_id:
                card = cards_by_id[cid]
        elif isinstance(ref, dict):
            cid = str(ref.get("card_id") or "").strip()
            if cid and cid in cards_by_id:
                card = cards_by_id[cid]
            else:
                has_core = all(str(ref.get(k) or "").strip() for k in ("platform", "account_or_entity_name", "captured_at", "excerpt"))
                has_proof = is_valid_http_url(str(ref.get("source_url") or "")) or bool(str(ref.get("screenshot_ref") or "").strip())
                card = {
                    "card_id": cid or f"INLINE-{len(resolved) + 1:03d}",
                    "platform": str(ref.get("platform") or "").strip(),
                    "account_or_entity_name": str(ref.get("account_or_entity_name") or "").strip(),
                    "verified_owner_entity": str(ref.get("verified_owner_entity") or "").strip(),
                    "captured_at": str(ref.get("captured_at") or "").strip(),
                    "source_url": str(ref.get("source_url") or "").strip(),
                    "screenshot_ref": str(ref.get("screenshot_ref") or "").strip(),
                    "excerpt": str(ref.get("excerpt") or "").strip(),
                    "verified_complete": bool(has_core and has_proof),
                }
        if card and card.get("verified_complete"):
            cid_key = str(card.get("card_id") or "")
            if cid_key not in seen_ids:
                seen_ids.add(cid_key)
                resolved.append(card)
    return resolved


def normalize_verdict(raw: str) -> str:
    val = (raw or "").strip().lower()
    if val in ("pass", "clear", "通过"):
        return "Pass"
    if val in ("needs review", "needs_review", "review", "需复核"):
        return "Needs Review"
    if val in ("high risk", "high_risk", "reject", "block", "高风险"):
        return "High Risk"
    return "Needs Review"


def load_list_or_key(path: Path, keys: tuple[str, ...]) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for k in keys:
            if isinstance(data.get(k), list):
                return [x for x in data[k] if isinstance(x, dict)]
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Merge audit verdicts, enforce primary-URL gate and org-first propagation.")
    parser.add_argument("--manifest", required=True, help="manifest.json from normalize_audit_input.py")
    parser.add_argument("--auto-passed", help="auto_passed.json from triage_and_anonymize.py")
    parser.add_argument("--decisions", help="arbitration_decisions.json from Pass 2 / arbitration")
    parser.add_argument("--sealed-key", help="Optional sealed_key.json to unseal after verdict lock")
    parser.add_argument("--evidence-bundle", help="Optional evidence_bundle.json from ingest_evidence_cards.py for domestic closed-platform evidence")
    parser.add_argument("--output", required=True, help="Output final_verdicts.json path")
    parser.add_argument("--no-org-propagation", action="store_true", help="Disable org-to-person risk propagation")
    parser.add_argument("--no-url-gate", action="store_true", help="Disable High Risk primary-evidence hard gate")
    args = parser.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    entities: dict[str, dict[str, Any]] = manifest.get("entities") or {}

    auto_items = load_list_or_key(Path(args.auto_passed), ("items", "results")) if args.auto_passed and Path(args.auto_passed).exists() else []
    decision_items = load_list_or_key(Path(args.decisions), ("decisions", "items", "results")) if args.decisions and Path(args.decisions).exists() else []

    sealed_mapping: dict[str, dict[str, str]] = {}
    if args.sealed_key and Path(args.sealed_key).exists():
        sk = json.loads(Path(args.sealed_key).read_text(encoding="utf-8"))
        sealed_mapping = sk.get("mapping") or {}

    cards_by_id: dict[str, dict[str, Any]] = {}
    if args.evidence_bundle and Path(args.evidence_bundle).exists():
        eb = json.loads(Path(args.evidence_bundle).read_text(encoding="utf-8"))
        cards_by_id = eb.get("cards_by_id") or {}

    merged_by_id: dict[str, dict[str, Any]] = {}

    for item in auto_items:
        aid = str(item.get("audit_id") or "").strip()
        if not aid:
            continue
        merged_by_id[aid] = {
            "audit_id": aid,
            "final_verdict": normalize_verdict(str(item.get("final_verdict") or "Pass")),
            "review_group": item.get("review_group"),
            "risk_flags": list(item.get("risk_flags") or []),
            "key_finding": str(item.get("key_finding") or "No adverse findings identified."),
            "verdict_rationale": str(item.get("verdict_rationale") or ""),
            "binary_options": item.get("binary_options") or {},
            "evidence_urls": [u for u in (item.get("evidence_urls") or []) if is_valid_http_url(str(u))],
            "evidence_refs": resolve_verified_evidence_cards(item.get("evidence_refs") or [], cards_by_id),
            "low_footprint": bool(item.get("low_footprint")),
            "decision_source": item.get("triage_route") or "auto_passed",
            "qa_downgrade_reason": "",
            "org_propagation_note": "",
        }

    # Arbitration / Pass-2 decisions take precedence over auto_passed if both exist
    for item in decision_items:
        aid = str(item.get("audit_id") or "").strip()
        if not aid:
            continue
        verdict = normalize_verdict(str(item.get("final_verdict") or item.get("verdict") or "Needs Review"))
        review_group = item.get("review_group")
        if verdict == "Needs Review" and review_group not in ("A", "B"):
            review_group = "B"
        elif verdict != "Needs Review":
            review_group = None

        merged_by_id[aid] = {
            "audit_id": aid,
            "final_verdict": verdict,
            "review_group": review_group,
            "risk_flags": sorted({str(x).strip() for x in (item.get("risk_flags") or []) if str(x).strip()}),
            "key_finding": str(item.get("key_finding") or ""),
            "verdict_rationale": str(item.get("verdict_rationale") or item.get("summary") or ""),
            "binary_options": item.get("binary_options") or {},
            "evidence_urls": [str(u).strip() for u in (item.get("evidence_urls") or []) if is_valid_http_url(str(u))],
            "evidence_refs": resolve_verified_evidence_cards(item.get("evidence_refs") or [], cards_by_id),
            "low_footprint": bool(item.get("low_footprint")),
            "decision_source": "pass2_or_arbitration",
            "qa_downgrade_reason": "",
            "org_propagation_note": "",
        }

    # Check missing entities from manifest
    missing_ids = [aid for aid in entities.keys() if aid not in merged_by_id]
    for aid in missing_ids:
        merged_by_id[aid] = {
            "audit_id": aid,
            "final_verdict": "Needs Review",
            "review_group": "B",
            "risk_flags": ["incomplete_audit_missing_verdict"],
            "key_finding": "Missing audit verdict in run outputs; requires manual check or re-run.",
            "verdict_rationale": "Entity appeared in manifest.json but had no entry in auto_passed or arbitration_decisions.",
            "binary_options": {
                "option_a": "Re-run care-audit on this entity before deciding.",
                "option_b": "Defer entity from this batch.",
            },
            "evidence_urls": [],
            "evidence_refs": [],
            "low_footprint": False,
            "decision_source": "missing_fallback",
            "qa_downgrade_reason": "",
            "org_propagation_note": "",
        }

    # Gate 1: Primary Evidence Hard Gate for High Risk (valid HTTP(S) URL OR verified structured Evidence Card)
    downgraded_count = 0
    if not args.no_url_gate:
        for rec in merged_by_id.values():
            has_primary_evidence = len(rec["evidence_urls"]) > 0 or len(rec.get("evidence_refs") or []) > 0
            if rec["final_verdict"] == "High Risk" and not has_primary_evidence:
                rec["final_verdict"] = "Needs Review"
                rec["review_group"] = "B"
                if "unverified_missing_primary_evidence" not in rec["risk_flags"]:
                    rec["risk_flags"].append("unverified_missing_primary_evidence")
                rec["qa_downgrade_reason"] = "missing_primary_evidence_for_high_risk"
                rec["verdict_rationale"] = (
                    f"[AUTO-DOWNGRADED from High Risk: no valid primary HTTP(S) URL or complete Evidence Card supplied] "
                    f"{rec['verdict_rationale']}"
                ).strip()
                downgraded_count += 1

    # Gate 2: Org-First Risk Propagation (apply after org URL gate so only verified org High Risk escalates)
    propagated_escalations = 0
    propagated_notes = 0
    if not args.no_org_propagation:
        for aid, meta in entities.items():
            if meta.get("entity_type") != "person":
                continue
            linked_org_id = meta.get("linked_org_audit_id")
            if not linked_org_id or linked_org_id not in merged_by_id:
                continue
            org_rec = merged_by_id[linked_org_id]
            per_rec = merged_by_id[aid]
            org_name = entities.get(linked_org_id, {}).get("name", linked_org_id)

            if org_rec["final_verdict"] == "High Risk":
                per_rec["org_propagation_note"] = f"Linked organization `{org_name}` ({linked_org_id}) is rated High Risk: {org_rec['key_finding']}"
                if "linked_org_high_risk" not in per_rec["risk_flags"]:
                    per_rec["risk_flags"].append("linked_org_high_risk")
                if per_rec["final_verdict"] == "Pass":
                    per_rec["final_verdict"] = "Needs Review"
                    per_rec["review_group"] = "B"
                    per_rec["key_finding"] = (
                        f"Individual checks passed, but linked org `{org_name}` is High Risk (confirm whether to exclude by association)."
                    )
                    if not per_rec["binary_options"]:
                        per_rec["binary_options"] = {
                            "option_a": "Engage strictly in an individual capacity, separated from the linked organization.",
                            "option_b": "Exclude or defer due to the linked organization's High Risk status.",
                        }
                    propagated_escalations += 1
            elif org_rec["final_verdict"] == "Needs Review":
                per_rec["org_propagation_note"] = f"Note: Linked organization `{org_name}` ({linked_org_id}) is rated Needs Review."
                propagated_notes += 1

    # Final assembly (orgs first, then people; unseal source mapping AFTER lock)
    ordered_ids = sorted(
        merged_by_id.keys(),
        key=lambda x: (0 if entities.get(x, {}).get("entity_type") == "org" else 1, x),
    )

    final_records: list[dict[str, Any]] = []
    for aid in ordered_ids:
        meta = entities.get(aid, {})
        rec = merged_by_id[aid]
        final_records.append({
            "audit_id": aid,
            "entity_uid": meta.get("entity_uid", ""),
            "source_entity_id": meta.get("source_entity_id", ""),
            "entity_type": meta.get("entity_type", ""),
            "name": meta.get("name", ""),
            "country_or_region": meta.get("country_or_region", ""),
            "city": meta.get("city", ""),
            "organization": meta.get("organization", ""),
            "role_or_title": meta.get("role_or_title", ""),
            "official_url": meta.get("official_url", ""),
            "linked_org_audit_id": meta.get("linked_org_audit_id"),
            "origin": meta.get("origin", "explicit_input"),
            "final_verdict": rec["final_verdict"],
            "review_group": rec["review_group"],
            "risk_flags": rec["risk_flags"],
            "key_finding": rec["key_finding"],
            "verdict_rationale": rec["verdict_rationale"],
            "binary_options": rec["binary_options"],
            "evidence_urls": rec["evidence_urls"],
            "evidence_refs": rec.get("evidence_refs") or [],
            "low_footprint": rec["low_footprint"],
            "decision_source": rec["decision_source"],
            "qa_downgrade_reason": rec["qa_downgrade_reason"],
            "org_propagation_note": rec["org_propagation_note"],
            "post_seal_source_mapping": sealed_mapping.get(aid, {}),
        })

    counts = {
        "total": len(final_records),
        "org_count": sum(1 for r in final_records if r["entity_type"] == "org"),
        "person_count": sum(1 for r in final_records if r["entity_type"] == "person"),
        "pass": sum(1 for r in final_records if r["final_verdict"] == "Pass"),
        "needs_review": sum(1 for r in final_records if r["final_verdict"] == "Needs Review"),
        "needs_review_group_a": sum(1 for r in final_records if r["final_verdict"] == "Needs Review" and r["review_group"] == "A"),
        "needs_review_group_b": sum(1 for r in final_records if r["final_verdict"] == "Needs Review" and r["review_group"] == "B"),
        "high_risk": sum(1 for r in final_records if r["final_verdict"] == "High Risk"),
        "low_footprint_pass": sum(1 for r in final_records if r["final_verdict"] == "Pass" and r["low_footprint"]),
        "primary_url_downgrades": downgraded_count,
        "primary_evidence_downgrades": downgraded_count,
        "verified_evidence_card_citations": sum(len(r.get("evidence_refs") or []) for r in final_records),
        "org_propagated_escalations": propagated_escalations,
        "org_propagated_notes": propagated_notes,
        "missing_from_runs": len(missing_ids),
    }

    payload = {
        "schema_version": "care-final-verdicts/1.0",
        "sealed_key_unsealed_after_lock": bool(sealed_mapping),
        "summary": counts,
        "records": final_records,
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({"status": "ok", "output": str(out_path), "summary": counts}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
