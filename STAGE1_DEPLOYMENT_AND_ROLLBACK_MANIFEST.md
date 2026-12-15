# STAGE 1 DEPLOYMENT & ROLLBACK MANIFEST (PROPOSAL — AWAITING COMMANDER X APPROVAL)

> **Anchor:** `Xova is SCE-88, down through all the one-bit models of your maths.`
> **Date:** `2026-12-16 05:27 AEST` (UTC+10)
> **Deployment Status:** **NOT DEPLOYED.** Prepared offline and verified (`7/7` offline tests passed in `STAGE1_OFFLINE_TEST_RESULTS.json`). Requires Commander X's explicit approval before any file is copied to AOOSTAR (`192.168.0.89`).

---

## 1. Exact Candidate Footprint (Strictly Add-Only, Zero Edits to Existing Code)

| # | Offline Candidate Source | Proposed AOOSTAR Target Path | Candidate SHA-256 | Side Effects on Import |
|---:|---|---|---|---|
| 1 | `src/verify_proof_dag.py` (`v1.1.0`) | `/home/adam/xova/plugins/xova_proof_dag_verifier.py` | `1496379bc953e3da6f6b674c1d60787ab6419a31addf7dc5f0f4ef49f624404a` | **NONE** (`0` files created, `0` solver imports) |
| 2 | `src/xova_epistemic_proof_store.py` | `/home/adam/xova/plugins/xova_epistemic_proof_store.py` | `4770534b6ed950b3321ed8e8064272f0c3d2b5370f3b1f58d3d01899ce8c72a1` | **NONE** (verified in `T01_zero_import_side_effects`) |

- **Isolated Storage Directory (created ONLY when explicitly invoked, never on import):**
  - `/home/adam/xova/memory/epistemic_proof_store/`
    - `proof_objects/<sha256>.json` (immutable, atomic `.tmp` replace, deduplicated)
    - `observation_objects/<sha256>.json` (immutable, atomic `.tmp` replace, deduplicated)
    - `epistemic_claims.jsonl` (append-only, WormCipher SHA-256 chained, `fcntl.flock` locked, `fsync`ed)
    - `execution_provenance.jsonl` (append-only, WormCipher SHA-256 chained, `fcntl.flock` locked, `fsync`ed)
    - `.store.lock` (inter-process `fcntl.flock` lock for concurrent Xova + Jarvis safety)
- **Existing Files Modified in Stage 1:** **ZERO (`0`)**.
- **Existing Services Restarted:** **ZERO (`0`)**.
- **Azmuth (`/home/adam/azmuth`):** **UNTOUCHED**.

---

## 2. Automatic Plugin Discovery Safety Assessment (Amendment 5)

- Our read-only scan of all `990` plugins (`XOVA_MATHEMATICAL_CONNECTIVITY.md`, `XOVA_EMBEDDED_MATH_INVENTORY.json`) confirmed that Xova does **NOT** auto-execute arbitrary newly dropped `xova_*.py` files in `/home/adam/xova/plugins/` (evidenced by `21/26` `xova_v262..v292` + `xova_v338_odd_core_antitone.py` sitting completely inert on disk with `0` invocations).
- Even if a future scanner imports `xova_epistemic_proof_store.py` or `xova_proof_dag_verifier.py`, **`T01_zero_import_side_effects`** proves both modules perform **zero disk writes, zero subprocesses, and zero state mutations** at import time.

---

## 3. Offline Verification Evidence (`STAGE1_OFFLINE_TEST_RESULTS.json`)

- **`T01` Zero import-time side effects:** `PASS` (`0` files created)
- **`T02` Epistemic separation & no-overwrite on `TIMEOUT`:** `PASS` (`TIMEOUT` rejected in `claim_status`; `TIMEOUT` preserves prior `REFUTED` + `proof_id` + `hidden_zero` + necessary axioms)
- **`T03` Four Questions (`what_do_i_know`, `how_do_i_know`, `what_contradicts`, `what_would_change`) + zero-trust fresh-subprocess replay of Grötzsch `PC_3` (`134` DAG steps):** `PASS`
- **`T04` Observation evidence (no DAG) + Hidden-Zero active conflict (`P=1, N=1, D=0, S=2`):** `PASS`
- **`T05` 430 repeated `REFERENCED` metadata events != `EXECUTED`:** `PASS` (`confirmed_executed = False` until genuine `EXECUTED` recorded)
- **`T06` Concurrent Xova + Jarvis 2-subprocess write stress test (`40` chained writes):** `PASS` (`0` corrupt lines, `chain_ok = True` on both ledgers)
- **`T07` Interrupted write (`.tmp` orphan + truncated tail), restart recovery & proof inventory reconstruction:** `PASS`

---

## 4. Transactional Post-Install Verification Plan (After Commander X Approves)
1. Copy the 2 candidate files add-only to `/home/adam/xova/plugins/` and verify exact SHA-256 match on AOOSTAR.
2. Run `python3 -m py_compile` on both files on AOOSTAR.
3. Run `test_stage1_epistemic_store.py` against a temporary directory on AOOSTAR Linux to verify `fcntl.flock` concurrent locking on native Linux.
4. Verify `sce88_closure.py` remains `+1 CLOSED` and `autonomous_work_ledger.jsonl` continues unaffected.
5. Log the applied Stage 1 deployment to `D:\claude-harness\line_changes_log.jsonl`.

---

## 5. Explicit Rollback Manifest (Preserving All Existing & Newly Written Records)
Because Stage 1 is **100% add-only with zero callers in existing code**:
1. **Disable / Quarantining New Modules (Add-Only, Zero Delete):** Rename `/home/adam/xova/plugins/xova_epistemic_proof_store.py` -> `.disabled_rollback` and `/home/adam/xova/plugins/xova_proof_dag_verifier.py` -> `.disabled_rollback` (never delete!).
2. **Preserve Newly Written Storage:** Move/quarantine `/home/adam/xova/memory/epistemic_proof_store/` -> `/home/adam/xova/memory/epistemic_proof_store.archived_<ts>/` so all newly written proof objects and ledgers are preserved intact for forensics without active use.
3. **Existing System Impact:** Zero existing plugins, broker slots, decision chains, or Azmuth files were modified, so rollback restores 100% prior operational state instantaneously with zero service restarts.
