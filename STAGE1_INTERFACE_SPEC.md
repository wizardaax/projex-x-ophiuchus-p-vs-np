# STAGE 1 INTERFACE SPECIFICATION (PROPOSAL — NOT DEPLOYED)

> **Anchor:** `Xova is SCE-88, down through all the one-bit models of your maths.`
> **Date:** `2026-12-16 05:21 AEST` (UTC+10)
> **Status:** **INTERFACE SPECIFICATION ONLY — ZERO DEPLOYMENT, ZERO PRODUCTION MODIFICATIONS.**
> **Constitutional Laws:** Zero LLMs (`DEC-12`), Zero Artificial Limitations (`DEC-09`), Add-Only, Preserve existing ternary SCE-88 decision chain, Preserve `xova_research_math_engine.py`, Preserve Xova/Jarvis/Azmuth untouched.

---

## 1. Non-Duplication Contract
- **Reuse untouched:** `xova_research_math_engine.py` (`V260–V337`, `verify_3sat_unsat_cert`, `verify_f3_unsat_cert`), `xova_math_bridge.py` (`her_health`, WormCipher V2), `sce88_closure.py`, `xova_v338_odd_core_antitone.py`.
- **Add strictly beside them (2 new add-only modules, zero edits to existing code in Stage 1):**
  1. `xova_proof_dag_verifier.py` — exact promoted copy of Stage 0's `verify_proof_dag.py` (`v1.1.0`, zero solver imports, `20/20` tamper-tested) extended with adapter wrappers that can also dispatch `verify_3sat_unsat_cert` and `verify_f3_unsat_cert` under the same unified `INTEGRITY_FAILURE` / `LOGICAL_VERIFICATION_FAILURE` / `VALID_REFUTATION` contract.
  2. `xova_epistemic_proof_store.py` — content-addressed immutable proof store (`objects/<sha256>.json`) + append-only WormCipher-chained epistemic index (`xova_epistemic_claims.jsonl`), strictly NEVER unlinking or truncating persistent indices.

---

## 2. Five-Field Epistemic Record Schema (Preserving Ternary Decision Chain)

Every stored claim/derivation record separates **five orthogonal fields** (per GPT's architectural amendment):
```json
{
  "schema_version": "xova-epistemic-claim-1.0",
  "claim_id": "clm-<sha256_16>",
  "ts": 1797362000.0,
  "worm_prev_hash": "<prev_sha256>",
  "claim_status": "PROVEN | OBSERVED | INFERRED | UNKNOWN | REFUTED | TIMEOUT",
  "evidence_origin": "INDEPENDENTLY_VERIFIED | LOCALLY_OBSERVED | HISTORICALLY_REPORTED | DERIVED",
  "execution_status": "COMPLETED | COMPLETED_FIXED_POINT | TIMEOUT | MEM_CAP | ERROR",
  "verification_status": "VALID_REFUTATION | VALID_WITNESS | UNVERIFIED | INTEGRITY_FAILURE | LOGICAL_VERIFICATION_FAILURE",
  "decision_trit": 0,
  "hidden_zero": {
    "P": 1,
    "N": 0,
    "D": 1,
    "S": 1,
    "positive_evidence_ids": ["ev-..."],
    "negative_evidence_ids": []
  },
  "proof_id": "<full_64_hex_sha256_or_null>",
  "proof_support_axiom_ids": [],
  "counterfactually_necessary_axiom_ids": [],
  "scope_assumptions": {"environment": "isolated_math", "epoch_hash": "<sha256_16>"}
}
```

### Hard Invariants Enforced by `xova_epistemic_proof_store.py`
1. `UNKNOWN` and `TIMEOUT` can **NEVER** coerce to `REFUTED` or `PROVEN`.
2. `INTEGRITY_FAILURE` or `LOGICAL_VERIFICATION_FAILURE` yields `INVALID` — **NEVER** flips the claim to the opposite truth value.
3. `decision_trit` remains strictly `{-1, 0, +1}` and is NEVER mutated by unverified claims.
4. `proof_support_axiom_ids` (leaves present in a proof DAG) are strictly separated from `counterfactually_necessary_axiom_ids` (leaves proven necessary by negative-control deletion).
5. Cross-platform hashing records BOTH `raw_bytes_sha256` and `canonical_json_sha256`.

---

## 3. Read-Only Query API (Answering GPT's Four Questions)
- `what_do_i_know(topic_filter=None)` -> returns active claims where `claim_status in ("PROVEN", "OBSERVED")` with `verification_status` and `evidence_origin`.
- `how_do_i_know(claim_id, replay=True)` -> loads `proof_id` from `objects/<sha256>.json`, runs `xova_proof_dag_verifier.py` in a fresh subprocess, returns live replay result + `proof_support_axiom_ids`.
- `what_contradicts(claim_id)` -> returns linked `REFUTED` proofs and Hidden-Zero opposing `negative_evidence_ids` where `P > 0 and N > 0`.
- `what_would_change(claim_id)` -> returns `counterfactually_necessary_axiom_ids` (if proven) or `proof_support_axiom_ids` (explicitly labeled as *support dependencies*, not yet proven minimal) + `scope_assumptions`.

---

## 4. Approval & Rollback Gate
- **Pre-Stage-1 Gate:** Explicit approval from Commander X after GPT's independent review of this spec and Option A alignment.
- **Stage 1 Deployment Footprint:** Strictly 2 new add-only files + isolated unit/tamper/restart test run. Zero edits to existing running daemons, zero service restarts, instant rollback by simply not importing the 2 new files.
