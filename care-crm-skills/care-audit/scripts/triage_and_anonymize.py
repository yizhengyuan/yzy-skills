#!/usr/bin/env python3
"""
CARE Audit — Adaptive Triage, Model-Name Scrubber & Blind Anonymizer.

Supports 1, 2, or 3+ engine/pass result JSON files:
  - Tier 1 (single-pass mode): packages Pass 1 factual reports for independent
    Pass 2 skeptical verification.
  - Tier 2 / Tier 3 (multi-engine mode): auto-passes unanimous clean `Pass`
    entities, scrubs all model/vendor identifiers, shuffles source order per
    entity into `Source_A`, `Source_B`, ..., writes `sealed_key.json`, and
    runs a zero-leak regex audit on `arbitration_queue.json`.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path
from typing import Any

DEFAULT_REDACT_PATTERNS = [
    r"\bopenai\b",
    r"\bchatgpt\b",
    r"\bgpt[-\s]?\d[\w.\-]*\b",
    r"\bcodex\b",
    r"\bclaude[\w.\-\s]*\b",
    r"\banthropic\b",
    r"\bgemini[\w.\-\s]*\b",
    r"\bgrok[\w.\-\s]*\b",
    r"\bxai\b",
    r"\bdeepseek[\w.\-\s]*\b",
    r"\bperplexity\b",
    r"\bmistral\b",
    r"\bqwen[\w.\-\s]*\b",
    r"\bllama[\w.\-\s]*\b",
]


def build_redactor(engine_ids: list[str]) -> re.Pattern[str]:
    patterns = list(DEFAULT_REDACT_PATTERNS)
    for eid in engine_ids:
        cleaned = eid.strip()
        if cleaned and len(cleaned) >= 3:
            patterns.append(r"\b" + re.escape(cleaned) + r"\b")
    return re.compile("|".join(patterns), flags=re.IGNORECASE)


def scrub_value(obj: Any, pattern: re.Pattern[str]) -> Any:
    if isinstance(obj, str):
        return pattern.sub("[REDACTED_ENGINE]", obj)
    if isinstance(obj, list):
        return [scrub_value(x, pattern) for x in obj]
    if isinstance(obj, dict):
        return {k: scrub_value(v, pattern) for k, v in obj.items()}
    return obj


def normalize_verdict(raw: str) -> str:
    val = (raw or "").strip().lower()
    if val in ("pass", "clear", "clean", "通过"):
        return "Pass"
    if val in ("needs review", "needs_review", "review", "caution", "需复核"):
        return "Needs Review"
    if val in ("high risk", "high_risk", "reject", "block", "fail", "高风险"):
        return "High Risk"
    if "pending" in val or "pass1" in val or "collected" in val:
        return "Pending_Pass2"
    return "Needs Review"


def load_run_file(path: Path, fallback_idx: int) -> tuple[str, list[dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        engine_id = path.stem or f"engine_{fallback_idx}"
        results = [r for r in data if isinstance(r, dict)]
    elif isinstance(data, dict):
        engine_id = str(data.get("engine_id") or path.stem or f"engine_{fallback_idx}").strip()
        results = data.get("results") or data.get("items") or data.get("entities") or []
    else:
        raise ValueError(f"Invalid JSON structure in {path}")
    return engine_id, results


def dedup_urls(urls: list[Any]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for u in urls:
        s = str(u).strip()
        if s.startswith(("http://", "https://")) and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Triage single-pass or multi-engine audit runs and anonymize contested records.")
    parser.add_argument("--runs", nargs="+", required=True, help="One or more engine/pass result JSON files")
    parser.add_argument("--output-dir", required=True, help="Output directory for triage artifacts")
    parser.add_argument("--mode", choices=("auto", "single-pass", "multi"), default="auto", help="Execution tier mode (default: auto)")
    parser.add_argument(
        "--single-pass-policy",
        choices=("all", "flagged"),
        default="all",
        help="In single-pass mode, queue `all` entities for Pass 2 verification (default) or only `flagged`/pending ones.",
    )
    parser.add_argument("--seed", type=int, default=None, help="Optional RNG seed for reproducible source shuffling")
    args = parser.parse_args()

    run_paths = [Path(p) for p in args.runs]
    mode = args.mode
    if mode == "auto":
        mode = "single-pass" if len(run_paths) == 1 else "multi"

    loaded_runs: list[tuple[str, list[dict[str, Any]]]] = []
    for idx, p in enumerate(run_paths, start=1):
        loaded_runs.append(load_run_file(p, idx))

    engine_ids = [eid for eid, _ in loaded_runs]
    redactor = build_redactor(engine_ids)
    rng = random.Random(args.seed)

    by_entity: dict[str, dict[str, dict[str, Any]]] = {}
    meta_by_entity: dict[str, dict[str, str]] = {}

    for eid, results in loaded_runs:
        for rec in results:
            aid = str(rec.get("audit_id") or "").strip()
            if not aid:
                continue
            by_entity.setdefault(aid, {})[eid] = rec
            if aid not in meta_by_entity:
                meta_by_entity[aid] = {
                    "name": str(rec.get("name") or "").strip(),
                    "entity_type": str(rec.get("entity_type") or "").strip(),
                }

    auto_passed: list[dict[str, Any]] = []
    arbitration_queue: list[dict[str, Any]] = []
    sealed_key: dict[str, dict[str, str]] = {}

    for aid in sorted(by_entity.keys()):
        reports = by_entity[aid]
        verdicts = {eid: normalize_verdict(str(r.get("verdict", ""))) for eid, r in reports.items()}
        all_flags = sorted({str(fl).strip() for r in reports.values() for fl in (r.get("risk_flags") or []) if str(fl).strip()})
        all_urls = dedup_urls([u for r in reports.values() for u in (r.get("evidence_urls") or [])])
        all_refs: list[Any] = []
        seen_ref_keys: set[str] = set()
        for r in reports.values():
            for ref in (r.get("evidence_refs") or []):
                rkey = json.dumps(ref, sort_keys=True, ensure_ascii=False) if isinstance(ref, dict) else str(ref).strip()
                if rkey and rkey not in seen_ref_keys:
                    seen_ref_keys.add(rkey)
                    all_refs.append(scrub_value(ref, redactor))
        low_fp = any(bool(r.get("low_footprint")) for r in reports.values())

        should_auto_pass = False
        reason = ""

        if mode == "single-pass":
            only_verdict = next(iter(verdicts.values()))
            if args.single_pass_policy == "flagged" and only_verdict == "Pass" and not all_flags and (all_urls or all_refs):
                should_auto_pass = True
                reason = "single_pass_clean_with_evidence"
            else:
                should_auto_pass = False
                reason = "tier1_pass2_independent_verification_required"
        else:
            full_coverage = len(reports) == len(engine_ids) and len(engine_ids) >= 2
            unanimous_pass = all(v == "Pass" for v in verdicts.values())
            if full_coverage and unanimous_pass and not all_flags:
                should_auto_pass = True
                reason = f"unanimous_pass_{len(engine_ids)}_engines"
            else:
                should_auto_pass = False
                if not full_coverage:
                    reason = "incomplete_engine_coverage"
                elif not unanimous_pass:
                    reason = "verdict_disagreement_or_risk_hit"
                else:
                    reason = "risk_flags_present"

        if should_auto_pass:
            summaries = [str(r.get("summary") or "").strip() for r in reports.values() if str(r.get("summary") or "").strip()]
            auto_passed.append({
                "audit_id": aid,
                "name": meta_by_entity[aid]["name"],
                "entity_type": meta_by_entity[aid]["entity_type"],
                "final_verdict": "Pass",
                "review_group": None,
                "risk_flags": [],
                "key_finding": "No adverse findings across independent checks.",
                "verdict_rationale": summaries[0] if summaries else "Unanimous Pass with zero adverse risk flags.",
                "evidence_urls": all_urls,
                "evidence_refs": all_refs,
                "low_footprint": low_fp,
                "triage_route": reason,
                "engine_verdicts": verdicts,
            })
        else:
            eids_shuffled = list(reports.keys())
            rng.shuffle(eids_shuffled)
            anon_reports: list[dict[str, Any]] = []
            key_map: dict[str, str] = {}

            for i, eid in enumerate(eids_shuffled):
                label = f"Source_{chr(65 + i)}"
                key_map[label] = eid
                r = reports[eid]
                clean_rep = {
                    "source_label": label,
                    "reported_verdict": verdicts[eid],
                    "confidence": str(r.get("confidence") or ""),
                    "risk_flags": [str(x).strip() for x in (r.get("risk_flags") or []) if str(x).strip()],
                    "dimensions": scrub_value(r.get("dimensions") or {}, redactor),
                    "summary": scrub_value(str(r.get("summary") or ""), redactor),
                    "evidence_urls": dedup_urls(r.get("evidence_urls") or []),
                    "evidence_refs": scrub_value(r.get("evidence_refs") or [], redactor),
                    "low_footprint": bool(r.get("low_footprint")),
                }
                anon_reports.append(clean_rep)

            sealed_key[aid] = key_map
            arbitration_queue.append({
                "audit_id": aid,
                "name": meta_by_entity[aid]["name"],
                "entity_type": meta_by_entity[aid]["entity_type"],
                "triage_reason": reason,
                "source_count": len(anon_reports),
                "anonymized_reports": anon_reports,
            })

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    queue_text = json.dumps(
        {
            "schema_version": "care-arbitration-queue/1.0",
            "mode": mode,
            "total_queued": len(arbitration_queue),
            "items": arbitration_queue,
        },
        ensure_ascii=False,
        indent=2,
    )

    # Zero-leak self-audit on serialized arbitration_queue.json
    leak_matches = sorted({m.group(0) for m in redactor.finditer(queue_text)})
    if leak_matches:
        raise RuntimeError(f"Anonymization leak audit FAILED! Residual identifiers detected: {leak_matches}")

    (out_dir / "auto_passed.json").write_text(json.dumps(auto_passed, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "arbitration_queue.json").write_text(queue_text, encoding="utf-8")
    (out_dir / "sealed_key.json").write_text(
        json.dumps({"sealed": True, "engine_ids": engine_ids, "mapping": sealed_key}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    summary = {
        "mode": mode,
        "engine_count": len(engine_ids),
        "total_entities_triaged": len(by_entity),
        "auto_passed_count": len(auto_passed),
        "arbitration_queue_count": len(arbitration_queue),
        "leak_check_passed": True,
        "outputs": {
            "auto_passed": str(out_dir / "auto_passed.json"),
            "arbitration_queue": str(out_dir / "arbitration_queue.json"),
            "sealed_key": str(out_dir / "sealed_key.json"),
        },
    }
    (out_dir / "triage_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
