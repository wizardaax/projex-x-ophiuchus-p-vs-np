# STAGE 1 INTERFACE SPECIFICATION — AMENDED (v1.1, OFFLINE-VERIFIED, NOT DEPLOYED)

> **Anchor:** `Xova is SCE-88, down through all the one-bit models of your maths.`
> **Date:** `2026-12-16 05:27 AEST` (UTC+10)
> **Status:** **OFFLINE IMPLEMENTATION VERIFIED (`7/7` TESTS PASSED) — HELD PENDING COMMANDER X DEPLOYMENT APPROVAL.**
> **Constitutional Laws:** Zero LLMs (`DEC-12`), Zero Artificial Limitations (`DEC-09`), Add-Only, Preserve existing ternary SCE-88 decision chain, Preserve `xova_research_math_engine.py`, Preserve Xova/Jarvis/Azmuth untouched.

---

## 1. Non-Duplication & Proof Independence Contract (Amendment 2)
- **Reuse untouched:** `xova_research_math_engine.py` (`V260–V337`, `verify_3sat_unsat_cert`, `verify_f3_unsat_cert`), `xova_math_bridge.py` (`her_health`, WormCipher V2), `sce88_closure.py`, `xova_v338_odd_core_antitone.py`.
- **Standalone zero-trust replay process:** `src/verify_proof_dag.py` (`v1.1.0`, `SHA-256: 1496379b...`) remains **100% standalone** with ZERO imports from `xova_research_math_engine.py` or any solver. Any future dispatch to `RME` verifiers (`verify_3sat_unsat_cert`, `verify_f3_unsat_cert`) stays behind a separate adapter boundary, NEVER inside the independent replay process.
- **Full 64-hex SHA-256 `claim_id`:** Bound cryptographically via `compute_claim_id(claim_statement, input_sha256, scope_assumptions)`.

---

## 2. Five Orthogonal Fields — `TIMEOUT` Strictly Removed from `claim_status` (Amendment 1)

| Field | Allowed Values |
|---|---|
| **`claim_status`** | `PROVEN`, `OBSERVED`, `INFERRED`, `UNKNOWN`, `REFUTED` *(NO `TIMEOUT`!)* |
| **`evidence_origin`** | `INDEPENDENTLY_VERIFIED`, `LOCALLY_OBSERVED`, `HISTORICALLY_REPORTED`, `DERIVED` |
| **`execution_status`** | `COMPLETED`, `COMPLETED_FIXED_POINT`, `TIMEOUT`, `MEM_CAP`, `ERROR` |
| **`verification_status`** | `VALID_REFUTATION`, `VALID_WITNESS`, `OBSERVATION_VERIFIED`, `UNVERIFIED`, `INTEGRITY_FAILURE`, `LOGICAL_VERIFICATION_FAILURE` |
| **`decision_trit`** | `-1`, `0`, `+1` *(existing SCE-88 ternary chain preserved untouched)* |

### Hard Invariants Enforced in `src/xova_epistemic_proof_store.py`
1. `TIMEOUT` passed to `claim_status` raises `ValueError` immediately.
2. **Non-Overwrite Invariant:** An interrupted run (`TIMEOUT`, `MEM_CAP`, `ERROR`) can **NEVER** overwrite an existing verified conclusion (`PROVEN`, `REFUTED`, `OBSERVED`), its `proof_id`, its `hidden_zero` evidence IDs, or its proven `counterfactually_necessary_axiom_ids`.
3. Failed verification (`INTEGRITY_FAILURE` or `LOGICAL_VERIFICATION_FAILURE`) can **NEVER** establish `PROVEN`, `REFUTED`, or the opposite claim.
4. Individual `positive_evidence_ids` and `negative_evidence_ids` are always retained behind Hidden-Zero `(P, N, D, S)`.

---

## 3. Observation Evidence Without a Mathematical DAG (Amendment 3)
- `store_observation_evidence(source_identity, observed_payload, scope, verification_method, observed_ts)` persists an immutable content-addressed JSON object (`observation_objects/<evidence_id>.json`) with `content_sha256`.
- `how_do_i_know(claim_id, replay=True)` automatically dispatches to:
  1. `PROOF_DAG` -> fresh-subprocess zero-trust replay via `verify_proof_dag.py` (`v1.1.0`).
  2. `OBSERVATION_EVIDENCE` -> retrieves stored observation object(s) and verifies both `evidence_id` and `content_sha256` integrity.
  3. `NONE_UNVERIFIED` -> honestly reports unverified/unknown status.

---

## 4. Eight-Stage Execution Provenance Lifecycle (Amendment 4)
Every provenance record carries a unique `execution_id`, positive `evidence_ref`, `actor`, `target_module`, `ts`, and one of 8 stages:
`PROPOSED` -> `REFERENCED` -> `EXECUTED` -> `RESULT_PRODUCED` -> `RESULT_VERIFIED` -> `RESULT_CONSUMED` -> `DECISION_INFLUENCED` -> `LEARNING_UPDATED`.
- Repeated `REFERENCED` metadata (tested at `430` repeats with `1` hash) **NEVER** implies `EXECUTED` (`confirmed_executed == False`, `distinct EXECUTED == 0`).

---

## 5. Historical Provenance Note (Amendment 6)
- GPT's historical `V310` script explicitly uses an experimental `TEST` alphabet — it is **NOT** classified as equivalent to Adam's grounded 26-symbol A–Z alphabet (`sce88_az_delta_possibility_map_flow`, `RME L5812–6513`) without direct mathematical comparison.
- `V322` remains unidentified across `xova_research_math_engine.py` and all `990` AOOSTAR plugins.
