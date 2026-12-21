#!/usr/bin/env python3
"""
CARE CRM Skills — Full End-to-End Smoke Test (Curate -> Audit -> Reach -> Engage -> Purge).

Runs every stage script in an isolated temporary directory using 100% synthetic
fixtures under `examples/data/` and asserts all 6 release acceptance criteria:
  1. Cross-project Global Do-Not-Contact suppression blocks opted-out contacts
     in both `dedup_list.py` and `prepare_reach_brief.py` (0 drafts).
  2. Invalid `status`, missing `last_touch_date`, or invalid commitment `owner`
     causes `update_relationship_ledger.py` to fail fast (exit code 2).
  3. An outreach draft referencing a recipient's work without `anchor_source_url`
     and `anchor_quote` fails lint (`FAIL`, exit code 2 under `--strict`).
  4. Modifying `engage_config.yaml` (`email_direct.max_followups: 2`) directly
     changes `max_followups` and archival behavior in `update_relationship_ledger.py`.
  5. Full 4-stage pipeline runs cleanly with persistent `entity_uid` (proving
     Batch 2 `PER-0001` does not collide with Batch 1 `PER-0001`), blocks
     High Risk & unapproved Needs Review, flags unverified commitments, emits
     `curate_feedback_summary.md`, and verifies `purge_entity.py`.
  6. Version metadata stays synchronized across `VERSION.json`, READMEs, and
     the documentation site (when present in the repo).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SUITE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SUITE_ROOT.parent
DATA_DIR = Path(__file__).resolve().parent / "data"

SCRIPTS = {
    "dedup": SUITE_ROOT / "care-curate/scripts/dedup_list.py",
    "export_curate": SUITE_ROOT / "care-curate/scripts/export_sourcing_table.py",
    "handoff": SUITE_ROOT / "care-curate/scripts/handoff_to_audit.py",
    "normalize": SUITE_ROOT / "care-audit/scripts/normalize_audit_input.py",
    "triage": SUITE_ROOT / "care-audit/scripts/triage_and_anonymize.py",
    "merge": SUITE_ROOT / "care-audit/scripts/merge_audit_verdicts.py",
    "export_audit": SUITE_ROOT / "care-audit/scripts/export_audit_deliverables.py",
    "prepare_reach": SUITE_ROOT / "care-reach/scripts/prepare_reach_brief.py",
    "lint_reach": SUITE_ROOT / "care-reach/scripts/lint_outreach_drafts.py",
    "ledger": SUITE_ROOT / "care-engage/scripts/update_relationship_ledger.py",
    "lint_engage": SUITE_ROOT / "care-engage/scripts/lint_followup_drafts.py",
    "purge": SUITE_ROOT / "care-engage/scripts/purge_entity.py",
    "ingest_cards": SUITE_ROOT / "care-audit/scripts/ingest_evidence_cards.py",
}


def run_cmd(cmd: list[str], expect_rc: int = 0) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != expect_rc:
        raise AssertionError(
            f"Command failed (rc={res.returncode}, expected={expect_rc}): {' '.join(cmd)}\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return res


def main() -> int:
    # 0. Sanity-check all 13 scripts respond to --help
    for name, spath in SCRIPTS.items():
        assert spath.exists(), f"Missing script: {spath}"
        run_cmd([sys.executable, str(spath), "--help"], expect_rc=0)
    print(f"[PASS] 0/6 All {len(SCRIPTS)} scripts respond cleanly to --help")

    with tempfile.TemporaryDirectory(prefix="care_e2e_") as td:
        ws = Path(td)
        dnc_file = ws / "global_dnc.json"
        shutil.copy2(DATA_DIR / "prior_global_dnc.json", dnc_file)

        # =====================================================================
        # STAGE 1: CARE CURATE (dedup with global DNC + QA export + handoff)
        # =====================================================================
        dedup_csv = ws / "curate/deduped.csv"
        dedup_rep = ws / "curate/dedup_report.json"
        run_cmd([
            sys.executable, str(SCRIPTS["dedup"]),
            "--input", str(DATA_DIR / "curate_candidates.json"),
            "--dnc-file", str(dnc_file),
            "--output", str(dedup_csv),
            "--report", str(dedup_rep),
            "--no-xlsx",
        ])
        drep = json.loads(dedup_rep.read_text(encoding="utf-8"))
        assert drep["counts"]["global_do_not_contact"] == 1, drep
        assert any(b["name"] == "Claire Vance" and b["reason"] == "global_do_not_contact" for b in drep["blocked_entities"]), drep

        # Also run keep-duplicates export so Claire Vance reaches Stage 2 & Stage 3,
        # proving prepare_reach_brief.py ALSO blocks her even if Stage 1 dedup was bypassed!
        dedup_all_csv = ws / "curate/deduped_all.csv"
        run_cmd([
            sys.executable, str(SCRIPTS["dedup"]),
            "--input", str(DATA_DIR / "curate_candidates.json"),
            "--dnc-file", str(dnc_file),
            "--keep-duplicates",
            "--output", str(dedup_all_csv),
            "--no-xlsx",
        ])

        curate_out = ws / "curate/export"
        run_cmd([
            sys.executable, str(SCRIPTS["export_curate"]),
            "--input", str(dedup_all_csv),
            "--output-dir", str(curate_out),
            "--prefix", "batch1",
            "--allow-example-domains",
            "--no-xlsx",
        ])
        blind_json = curate_out / "blind_handoff.json"
        run_cmd([
            sys.executable, str(SCRIPTS["handoff"]),
            "--input", str(curate_out / "batch1.csv"),
            "--output", str(blind_json),
        ])
        blind_data = json.loads(blind_json.read_text(encoding="utf-8"))
        assert len(blind_data["entities"]) == 5
        assert all("relevance_reason" not in e and e.get("entity_uid", "").startswith("care-per-") for e in blind_data["entities"])

        # =====================================================================
        # STAGE 2: CARE AUDIT (normalize -> triage -> merge -> export)
        # =====================================================================
        audit_in = ws / "audit/input"
        run_cmd([
            sys.executable, str(SCRIPTS["normalize"]),
            "--input", str(blind_json),
            "--output-dir", str(audit_in),
            "--no-extract-orgs",
        ])
        manifest = json.loads((audit_in / "manifest.json").read_text(encoding="utf-8"))
        aid_by_name = {v["name"]: k for k, v in manifest["entities"].items()}
        uid_by_name = {v["name"]: v["entity_uid"] for v in manifest["entities"].values()}

        # Simulate Tier 2 dual-engine runs
        engine_a = [
            {"audit_id": aid_by_name["Dr. Maya Lindholm"], "name": "Dr. Maya Lindholm", "entity_type": "person", "verdict": "Pass", "risk_flags": [], "summary": "Clean academic profile.", "evidence_urls": ["https://nordic-timber.example.org/team/maya-lindholm"]},
            {"audit_id": aid_by_name["Victor Kroll"], "name": "Victor Kroll", "entity_type": "person", "verdict": "High Risk", "risk_flags": ["regulatory_sanction"], "summary": "Sanctioned by regulator.", "evidence_urls": ["https://regulator.example.gov/orders/kroll-2025"]},
            {"audit_id": aid_by_name["Dr. Kenji Takahashi"], "name": "Dr. Kenji Takahashi", "entity_type": "person", "verdict": "Needs Review", "risk_flags": ["naming_ambiguity"], "summary": "Possible namesake dispute requiring review.", "evidence_urls": ["https://news.example.jp/article/123"]},
            {"audit_id": aid_by_name["Claire Vance"], "name": "Claire Vance", "entity_type": "person", "verdict": "Pass", "risk_flags": [], "summary": "Clean public record.", "evidence_urls": ["https://vance-advisory.example.org/claire"]},
            {"audit_id": aid_by_name["Alex Mercer"], "name": "Alex Mercer", "entity_type": "person", "verdict": "Pass", "risk_flags": [], "summary": "Clean editorial record.", "evidence_urls": ["https://northwind-review.example.org/editors/alex-mercer"]},
        ]
        engine_b = list(engine_a)
        run_a = ws / "audit/run_a.json"
        run_b = ws / "audit/run_b.json"
        run_a.write_text(json.dumps({"engine_id": "EngineAlpha", "results": engine_a}, indent=2), encoding="utf-8")
        run_b.write_text(json.dumps({"engine_id": "EngineBeta", "results": engine_b}, indent=2), encoding="utf-8")

        triage_dir = ws / "audit/triage"
        run_cmd([
            sys.executable, str(SCRIPTS["triage"]),
            "--runs", str(run_a), str(run_b),
            "--output-dir", str(triage_dir),
            "--seed", "42",
        ])

        decisions = [
            {
                "audit_id": aid_by_name["Victor Kroll"],
                "final_verdict": "High Risk",
                "risk_flags": ["regulatory_sanction"],
                "key_finding": "Confirmed regulatory enforcement order.",
                "verdict_rationale": "Primary regulatory filing confirms disqualification.",
                "evidence_urls": ["https://regulator.example.gov/orders/kroll-2025"],
            },
            {
                "audit_id": aid_by_name["Dr. Kenji Takahashi"],
                "final_verdict": "Needs Review",
                "review_group": "B",
                "risk_flags": ["naming_ambiguity"],
                "key_finding": "Unresolved namesake match in regional press.",
                "verdict_rationale": "Requires human confirmation of institutional affiliation.",
                "evidence_urls": ["https://news.example.jp/article/123"],
            },
        ]
        dec_path = ws / "audit/decisions.json"
        dec_path.write_text(json.dumps(decisions, indent=2), encoding="utf-8")

        final_verdicts = ws / "audit/final_verdicts.json"
        run_cmd([
            sys.executable, str(SCRIPTS["merge"]),
            "--manifest", str(audit_in / "manifest.json"),
            "--auto-passed", str(triage_dir / "auto_passed.json"),
            "--decisions", str(dec_path),
            "--sealed-key", str(triage_dir / "sealed_key.json"),
            "--output", str(final_verdicts),
        ])
        run_cmd([
            sys.executable, str(SCRIPTS["export_audit"]),
            "--input", str(final_verdicts),
            "--output-dir", str(ws / "audit/deliverables"),
            "--no-xlsx",
        ])

        # =====================================================================
        # STAGE 3: CARE REACH (Global DNC + Audit Gate + Anchor Evidence Gate)
        # =====================================================================
        reach_queue = ws / "reach/reach_queue.json"
        run_cmd([
            sys.executable, str(SCRIPTS["prepare_reach"]),
            "--audit", str(final_verdicts),
            "--curate", str(curate_out / "batch1.csv"),
            "--dnc-file", str(dnc_file),
            "--output", str(reach_queue),
        ])
        rq = json.loads(reach_queue.read_text(encoding="utf-8"))
        admitted_names = {t["recipient_name"] for t in rq["targets"]}
        blocked_map = {b["name"]: b["reason"] for b in rq["blocked_entities"]}
        assert admitted_names == {"Dr. Maya Lindholm", "Alex Mercer"}, rq
        assert blocked_map["Claire Vance"] == "global_do_not_contact", blocked_map
        assert blocked_map["Victor Kroll"] == "audit_high_risk_blocked", blocked_map
        assert "audit_needs_review_unapproved" in blocked_map["Dr. Kenji Takahashi"], blocked_map
        print("[PASS] 1/6 Global DNC + High Risk + Needs Review strictly blocked (0 drafts for Claire Vance & Victor Kroll)")

        # Criterion 3: Draft referencing recipient's article WITHOUT source URL -> FAIL
        bad_anchor_drafts = ws / "reach/bad_anchor.json"
        bad_anchor_drafts.write_text(json.dumps([
            {
                "target_id": uid_by_name["Dr. Maya Lindholm"],
                "recipient_name": "Dr. Maya Lindholm",
                "organization": "Nordic Timber Institute",
                "channel": "email_direct",
                "language": "en",
                "contact_destination": "maya.lindholm@nordic-timber.example.org",
                "subject": "Question on Nordic timber codes",
                "body": "Hi Dr. Lindholm, I loved your recent article on cross-laminated timber fire insurance hurdles. Would it be worth sending our 1-page summary? No pressure if your schedule is full.",
            }
        ], indent=2), encoding="utf-8")
        run_cmd([
            sys.executable, str(SCRIPTS["lint_reach"]),
            "--input", str(bad_anchor_drafts),
            "--dnc-file", str(dnc_file),
            "--output-dir", str(ws / "reach/lint_bad"),
            "--strict", "--no-xlsx",
        ], expect_rc=2)
        bad_rep = json.loads((ws / "reach/lint_bad/lint_report.json").read_text(encoding="utf-8"))
        assert "unverified_anchor_missing_source_url" in bad_rep["drafts"][0]["lint_errors"], bad_rep
        print("[PASS] 3/6 Draft citing recipient's article without source URL & quote failed lint (FAIL)")

        # Valid anchor-backed drafts for the 2 admitted targets
        good_drafts = ws / "reach/good_drafts.json"
        good_drafts.write_text(json.dumps([
            {
                "target_id": uid_by_name["Dr. Maya Lindholm"],
                "recipient_name": "Dr. Maya Lindholm",
                "organization": "Nordic Timber Institute",
                "channel": "email_direct",
                "language": "en",
                "contact_destination": "maya.lindholm@nordic-timber.example.org",
                "anchor_source_url": "https://nordic-timber.example.org/papers/fire-insurance-2026",
                "anchor_quote": "Third-party fire-insurance templates delayed 7 of 9 mid-rise permits.",
                "subject": "Nordic mid-rise timber permit comparison",
                "body": "Hi Dr. Lindholm, your recent paper noting that fire-insurance templates delayed 7 of 9 permits resonated with our municipal comparison work. Worth sending a 1-page summary of our UK/Denmark findings, or is autumn too packed?",
            },
            {
                "target_id": uid_by_name["Alex Mercer"],
                "recipient_name": "Alex Mercer",
                "organization": "Northwind Review",
                "channel": "email_direct",
                "language": "en",
                "contact_destination": "alex@northwind-review.example.org",
                "anchor_source_url": "https://northwind-review.example.org/issue-14/civic-wood",
                "anchor_quote": "Municipal procurement remains the quietest bottleneck in European mass timber.",
                "subject": "Copenhagen municipal timber roundtable note",
                "body": "Hi Alex, I appreciated your editorial on municipal procurement bottlenecks in Issue 14. We are gathering 30 European practitioners in October for an off-the-record roundtable — would a 1-page brief be useful for your autumn notebook? Totally fine if coverage is locked.",
            },
        ], indent=2), encoding="utf-8")
        run_cmd([
            sys.executable, str(SCRIPTS["lint_reach"]),
            "--input", str(good_drafts),
            "--dnc-file", str(dnc_file),
            "--output-dir", str(ws / "reach/lint_good"),
            "--strict", "--no-xlsx",
        ], expect_rc=0)

        # =====================================================================
        # STAGE 4: CARE ENGAGE (Invalid status fail-fast, custom config, cap, DNC sync, collision test)
        # =====================================================================
        (ws / "engage").mkdir(parents=True, exist_ok=True)
        # Criterion 2: Invalid status ('opt_out') must FAIL FAST (exit code 2)
        invalid_upd = ws / "engage/invalid_status.json"
        invalid_upd.write_text(json.dumps([
            {"target_id": "care-per-deadbeef1234", "recipient_name": "Bad Status", "status": "opt_out", "last_touch_date": "2026-12-20"}
        ]), encoding="utf-8")
        run_cmd([
            sys.executable, str(SCRIPTS["ledger"]),
            "--updates", str(invalid_upd),
            "--dnc-file", str(dnc_file),
            "--output-dir", str(ws / "engage/invalid_out"),
            "--as-of", "2026-12-21",
            "--no-xlsx",
        ], expect_rc=2)

        # Missing last_touch_date must ALSO fail fast (exit code 2)
        missing_dt_upd = ws / "engage/missing_dt.json"
        missing_dt_upd.write_text(json.dumps([
            {"target_id": "care-per-deadbeef1235", "recipient_name": "No Date", "status": "silent_no_reply"}
        ]), encoding="utf-8")
        run_cmd([
            sys.executable, str(SCRIPTS["ledger"]),
            "--updates", str(missing_dt_upd),
            "--dnc-file", str(dnc_file),
            "--output-dir", str(ws / "engage/missing_dt_out"),
            "--as-of", "2026-12-21",
            "--no-xlsx",
        ], expect_rc=2)

        # Invalid commitment owner must ALSO fail fast (exit code 2)
        bad_owner_upd = ws / "engage/bad_owner.json"
        bad_owner_upd.write_text(json.dumps([
            {
                "target_id": "care-per-deadbeef1236", "recipient_name": "Bad Owner", "status": "curious_asking_info",
                "last_touch_date": "2026-12-20",
                "commitments": [{"owner": "bot", "what": "Send deck", "due_date": "2026-12-21"}]
            }
        ]), encoding="utf-8")
        run_cmd([
            sys.executable, str(SCRIPTS["ledger"]),
            "--updates", str(bad_owner_upd),
            "--dnc-file", str(dnc_file),
            "--output-dir", str(ws / "engage/bad_owner_out"),
            "--as-of", "2026-12-21",
            "--no-xlsx",
        ], expect_rc=2)
        print("[PASS] 2/6 Invalid status / missing last_touch_date / invalid owner fail fast (exit code 2)")

        # Criterion 4 + 5: Custom engage_config.yaml (email_direct.max_followups = 2),
        # unverified commitment flagging, cap archival, referral feedback, AND opt-out sync to global DNC
        engage_updates = ws / "engage/updates.json"
        engage_updates.write_text(json.dumps([
            {
                "target_id": uid_by_name["Dr. Maya Lindholm"],
                "recipient_name": "Dr. Maya Lindholm",
                "organization": "Nordic Timber Institute",
                "channel": "email_direct",
                "contact_destination": "maya.lindholm@nordic-timber.example.org",
                "status": "curious_asking_info",
                "last_touch_date": "2026-12-20",
                "last_reply_summary": "Interested if strictly non-commercial; asked for 1-page agenda.",
                "commitments": [
                    {"owner": "us", "what": "Send 1-page non-commercial agenda", "due_date": "2026-12-21", "source_quote": "Could you share a 1-page agenda?", "status": "open"},
                    {"owner": "them", "what": "Possibly invite lab director", "due_date": "2026-12-23", "source_quote": "", "status": "open"},
                ],
                "missing_info": ["Confirm remote dial-in availability"],
            },
            {
                "target_id": uid_by_name["Alex Mercer"],
                "recipient_name": "Alex Mercer",
                "organization": "Northwind Review",
                "channel": "email_direct",
                "contact_destination": "alex@northwind-review.example.org",
                "status": "polite_decline",
                "decline_acknowledged": True,
                "last_touch_date": "2026-12-19",
                "last_reply_summary": "Autumn issue full; suggested Dana Patel at Coastal Civic Press.",
                "outcome_reason": "timing_conflict",
                "referral_leads": [
                    {"name": "Dana Patel", "organization": "Coastal Civic Press", "context": "Covers Nordic timber policy", "source_quote": "Dana Patel at Coastal Civic Press would be a great fit."}
                ],
            },
            {
                "target_id": "care-per-captest00001",
                "recipient_name": "Samira Patel",
                "organization": "GreenGrid Lab",
                "channel": "email_direct",
                "contact_destination": "samira@greengrid.example.org",
                "status": "silent_no_reply",
                "followups_sent": 2,
                "last_touch_date": "2026-12-10",
            },
            {
                "target_id": "care-per-newoptout001",
                "recipient_name": "Jordan Blake",
                "organization": "Blake Studio",
                "channel": "email_direct",
                "contact_destination": "jordan@blake-studio.example.org",
                "status": "hard_opt_out",
                "last_touch_date": "2026-12-20",
            },
        ], indent=2), encoding="utf-8")

        eng_out = ws / "engage/run1"
        r_eng = run_cmd([
            sys.executable, str(SCRIPTS["ledger"]),
            "--config", str(DATA_DIR / "engage_config_custom.yaml"),
            "--updates", str(engage_updates),
            "--dnc-file", str(dnc_file),
            "--output-dir", str(eng_out),
            "--as-of", "2026-12-21",
            "--no-xlsx",
        ])
        s_eng = json.loads(r_eng.stdout)
        l_eng = json.loads((eng_out / "relationship_ledger.json").read_text(encoding="utf-8"))
        by_tid = {c["target_id"]: c for c in l_eng["contacts"]}

        # Custom config changed email_direct max_followups from 3 -> 2, so Samira (followups_sent=2) auto-archives!
        assert by_tid["care-per-captest00001"]["max_followups"] == 2, by_tid["care-per-captest00001"]
        assert by_tid["care-per-captest00001"]["status"] == "closed_no_reply", by_tid["care-per-captest00001"]
        assert s_eng["unverified_them_commitments"] == 1, s_eng
        fb_md = (eng_out / "curate_feedback_summary.md").read_text(encoding="utf-8")
        assert "Dana Patel" in fb_md and "timing_conflict" in fb_md
        print("[PASS] 4/6 engage_config.yaml overrides max_followups (3 -> 2), auto-archives capped threads, and flags unverified commitments")

        # Verify Jordan Blake's hard_opt_out was synced to global_dnc.json and blocks a brand-new Project 2!
        proj2_in = ws / "project2_input.json"
        proj2_in.write_text(json.dumps([
            {"entity_id": "P2-001", "entity_type": "person", "name": "Jordan Blake", "organization": "Blake Studio", "contact_email": "jordan@blake-studio.example.org"},
            {"entity_id": "P2-002", "entity_type": "person", "name": "Nora Svensson", "organization": "Malmo Wood Lab", "contact_email": "nora@malmo-wood.example.org"},
        ], indent=2), encoding="utf-8")
        proj2_q = ws / "project2_reach.json"
        run_cmd([
            sys.executable, str(SCRIPTS["prepare_reach"]),
            "--input", str(proj2_in),
            "--skip-audit-gate",
            "--dnc-file", str(dnc_file),
            "--output", str(proj2_q),
        ])
        p2q = json.loads(proj2_q.read_text(encoding="utf-8"))
        assert {t["recipient_name"] for t in p2q["targets"]} == {"Nora Svensson"}, p2q
        assert any(b["name"] == "Jordan Blake" and b["reason"] == "global_do_not_contact" for b in p2q["blocked_entities"]), p2q

        # Verify Batch 2 PER-0001 gets a distinct persistent entity_uid vs Batch 1 PER-0001
        b2_norm = ws / "batch2_norm"
        run_cmd([sys.executable, str(SCRIPTS["normalize"]), "--input", str(proj2_in), "--output-dir", str(b2_norm), "--no-extract-orgs"])
        m2 = json.loads((b2_norm / "manifest.json").read_text(encoding="utf-8"))
        assert m2["entities"]["PER-0001"]["entity_uid"] != manifest["entities"]["PER-0001"]["entity_uid"]

        # Verify lint_followup_drafts.py reads custom nag phrases from engage_config_custom.yaml
        fu_bad = ws / "engage/fu_bad.json"
        fu_bad.write_text(json.dumps([
            {"target_id": uid_by_name["Dr. Maya Lindholm"], "channel": "email_direct", "action_type": "answer_precisely_and_nudge", "body": "Hi Maya, gentle nudge on the agenda!"}
        ]), encoding="utf-8")
        run_cmd([
            sys.executable, str(SCRIPTS["lint_engage"]),
            "--input", str(fu_bad),
            "--ledger", str(eng_out / "relationship_ledger.json"),
            "--config", str(DATA_DIR / "engage_config_custom.yaml"),
            "--dnc-file", str(dnc_file),
            "--output-dir", str(ws / "engage/lint_out"),
            "--strict", "--no-xlsx",
        ], expect_rc=2)

        # Verify purge_entity.py removes Dr. Maya Lindholm cleanly from workspace while preserving DNC
        r_purge = run_cmd([
            sys.executable, str(SCRIPTS["purge"]),
            "--workspace", str(ws),
            "--entity-uid", uid_by_name["Dr. Maya Lindholm"],
            "--dnc-file", str(dnc_file),
        ])
        sp = json.loads(r_purge.stdout)
        assert sp["workspace_records_removed"] >= 3, sp
        assert sp["global_dnc_action"] == "suppression_preserved"
        print("[PASS] 5/6 Full E2E pipeline, cross-project DNC write-back, Batch 2 stable IDs & purge_entity.py verified")

    # =========================================================================
    # CRITERION 6: Version & stage consistency across VERSION.json, READMEs, and site
    # =========================================================================
    ver_meta = json.loads((SUITE_ROOT / "VERSION.json").read_text(encoding="utf-8"))
    ver = f"v{ver_meta['version']}"
    scripts_n = str(ver_meta["scripts_count"])
    check_targets = [
        SUITE_ROOT / "README.md",
        SUITE_ROOT / "docs/ARCHITECTURE.md",
        REPO_ROOT / "README.md",
        REPO_ROOT / "docs/care/index.html",
        REPO_ROOT / "docs/care/guide.html",
    ]
    for fp in check_targets:
        if not fp.exists():
            continue
        txt = fp.read_text(encoding="utf-8")
        assert ver in txt, f"Version {ver} missing in {fp}"
        assert "care-engage" in txt, f"care-engage missing in {fp}"
    print(f"[PASS] 6/6 Version ({ver}, {scripts_n} scripts) synchronized across VERSION.json, READMEs & site")
    print("\nALL 6 CARE SMOKE-TEST ACCEPTANCE CRITERIA PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
