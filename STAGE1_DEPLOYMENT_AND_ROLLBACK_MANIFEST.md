# STAGE 1 DEPLOYMENT & ROLLBACK MANIFEST (PROPOSAL — AWAITING COMMANDER X APPROVAL)

> **Anchor:** `Xova is SCE-88, down through all the one-bit models of your maths.`
> **Date:** `2026-12-16 05:38 AEST` (UTC+10)
> **Deployment Status:** **NOT DEPLOYED.** Prepared offline (`v1.3`) and verified (`12/12` offline tests passed in `STAGE1_OFFLINE_TEST_RESULTS.json`, including GPT's `T08`–`T12` challenges). Requires Commander X's explicit approval before any file is copied to AOOSTAR (`192.168.0.89`).
> **Architecture Boundary:** **AEON** remains Xova's coherence engine; **Ophiuchus** handles formal deduction & proof verification; **SCE-88** retains decision authority (epistemic storage alone NEVER modifies live decisions).

---

## 1. Exact Candidate Footprint (Strictly Add-Only, Zero Edits to Existing Code)

| # | Offline Candidate Source | Proposed AOOSTAR Target Path | Candidate SHA-256 | Side Effects on Import |
|---:|---|---|---|---|
| 1 | `src/verify_proof_dag.py` (`v1.1.0`) | `/home/adam/xova/plugins/xova_proof_dag_verifier.py` | `1496379bc953e3da6f6b674c1d60787ab6419a31addf7dc5f0f4ef49f624404a` | **NONE** (`0` files created, `0` solver imports) |
| 2 | `src/xova_epistemic_proof_store.py` (`v1.3`) | `/home/adam/xova/plugins/xova_epistemic_proof_store.py` | `db745432d4a44a5d98273d16cb5a4dd496bea294215f08691e5d9c0e12b37caa` | **NONE** (verified in `T01_zero_import_side_effects`) |

- **Isolated Storage Directory (created ONLY when explicitly invoked, never on import):**
  - `/home/adam/xova/memory/epistemic_proof_store/`
    - `proof_objects/<sha256>.json` (immutable, atomic `.tmp` replace, deduplicated)
    - `observation_objects/<sha256>.json` (immutable, atomic `.tmp` replace, deduplicated)
    - `epistemic_claims.jsonl` (append-only, WormCipher SHA-256 chained, `fcntl.flock` locked, `fsync`ed; verified snapshots are IMMUTABLE)
    - `execution_attempts.jsonl` (append-only, WormCipher SHA-256 chained; logs `TIMEOUT`/`MEM_CAP`/`ERROR` attempts separately so verified snapshots are NEVER clobbered)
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
- **`T08` Cross-claim proof substitution rejected (genuine Grötzsch proof attached to `K_2` `edges=[[0,1]]` rejected both via `--against-graph` and `input_sha256` binding):** `PASS`
- **`T09` Unsupported promotion rejected across all 5 variants (unverified `PROVEN` with `proof_id=None`, wrong polarity `PROVEN` using refutation proof, fabricated `proof_id`, scope mismatch `GF(2)` vs `GF(3)`, unsupported `OBSERVED` with `[]`; caller verification flags ignored):** `PASS`
- **`T10` Interrupted decision clobbering prevented (`TIMEOUT`, `MEM_CAP`, `ERROR` with reversed `decision_trit=+1`, `DERIVED`, `axioms=[2]` leave verified snapshot 100% immutable and log 3 separate attempts in `execution_attempts.jsonl`):** `PASS`
- **`T11` Completed `UNKNOWN` & `INFERRED` knowledge preservation + conflicting verified evidence retention (`P=1, N=1, D=0, S=2`) + explicit sanctioned `invalidate_claim()`:** `PASS`
- **`T12` Observation relevance & domain firewall (`6/6` rejected: genuine `temp=22` on Grötzsch, wrong subject, wrong predicate, wrong environment/scope, `UNCLASSIFIED` promotion, and proof attached to unrelated proposition):** `PASS`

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
