# CARE End-to-End Synthetic Examples & Smoke Test (`examples/`)

This directory contains **100% synthetic placeholder data** covering all 4 CARE stages (`care-curate` → `care-audit` → `care-reach` → `care-engage` → `care-curate` feedback loop + `purge_entity.py`) and an executable smoke test script.

## Synthetic Scenario (5 Entities + Batch 2 Collision Check)

| Entity | Role / Organization | Scenario Exercised |
| :--- | :--- | :--- |
| **Dr. Maya Lindholm** | Nordic Timber Institute | Clean `Pass` → admitted to Reach → drafted with verified `anchor_source_url` + `anchor_quote` → replies `curious_asking_info` with 1 verified `us` promise + 1 unverified `them` promise (missing `source_quote`) |
| **Victor Kroll** | Kroll Industrial Holdings | `High Risk` (with primary HTTP URL) → strictly blocked by `prepare_reach_brief.py` (0 drafts) |
| **Dr. Kenji Takahashi** | Kyoto Civic Lab | `Needs Review (Group B)` → blocked by default in `prepare_reach_brief.py` until explicit human approval |
| **Claire Vance** | Vance Advisory | Already recorded in `prior_global_dnc.json` (cross-project opt-out) → blocked in both `dedup_list.py` and `prepare_reach_brief.py` (`reason: global_do_not_contact`, 0 drafts) |
| **Alex Mercer** | Northwind Review | Clean `Pass` → admitted to Reach → replies `polite_decline` with `outcome_reason: timing_conflict` and warm referral lead → exported into `curate_feedback_summary.md` |

## Run the End-to-End Smoke Test

From the repository root (zero third-party packages required; runs in an isolated temporary directory):

```bash
python3 care-crm-skills/examples/run_smoke_test.py
```

The test verifies all 6 core guarantees:
1. Cross-project Global Do-Not-Contact suppression blocks opted-out contacts in new projects (`0` drafts);
2. Invalid `status` / missing `last_touch_date` / invalid commitment `owner` cause `update_relationship_ledger.py` to fail fast (exit code `2`);
3. Outreach drafts referencing a recipient's work without `anchor_source_url` + `anchor_quote` fail lint (`FAIL`);
4. Editing `engage_config.yaml` (`max_followups: 2`) immediately updates `max_followups` and archival behavior;
5. Full Curate → Audit → Reach → Engage → Purge pipeline runs end-to-end with stable `entity_uid` non-collision across batches;
6. Version metadata across `VERSION.json`, both `README.md` files, and the website pages stays synchronized.
