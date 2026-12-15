# PROJEX X OPHIUCHUS — STAGE 0 PROOF DAG EXPORT, ZERO-TRUST VERIFIER & TAMPER REPORT

> **Anchor:** `Xova is SCE-88, down through all the one-bit models of your maths.`
> **Date:** `2026-12-16 05:04 AEST` (UTC+10)
> **Scope:** **OFFLINE STAGE 0 ONLY** inside `D:\projex-x-ophiuchus-p-vs-np`. Zero production deployments, zero AOOSTAR modifications, zero private Xova operational logs in this public repo. **Stages 1–4 remain HELD pending Commander X & GPT approval.**

---

## 1. Architecture Delivered (Zero-Trust & Content-Addressed)

1. **Standalone Zero-Trust Verifier:** `src/verify_proof_dag.py` (`SHA-256: 88acdd9ea13d77201205b9412130941c688df008cc23feca9b628b5fba4b2ef5`, stdlib-only, **zero solver imports**).
   - Independently reconstructs every `GF(3)` edge axiom `(c_u - c_v)^2 - 1 = 0 (mod 3)` from the canonical graph `(n, edges)` and `pins` — **never trusts solver-provided axioms blindly**.
   - Independently checks symmetry justification (`S3_EDGE_PIN` and `S3_C5_ANCHOR_PARTITION`, verifying all 30 valid 3-colourings of the anchored 5-cycle are covered modulo `S_3` across the 5 canonical orbits!).
   - Independently verifies `GLOBAL_C4_GF2_PARITY` certificates (every cycle is a genuine simple 4-cycle of `G`, every edge appears an even number of times, total descending parity is odd -> `0 = 1 mod 2`).
   - Strictly separates `INTEGRITY_FAILURE` (exit code `2`) from `LOGICAL_VERIFICATION_FAILURE` (exit code `3`) and `VALID_REFUTATION` (exit code `0`). A corrupted proof is `INVALID` — it **never** establishes SAT or the opposite claim.
2. **Content-Addressed Immutable Object Store + Append-Only Index:**
   - Immutable objects stored at `proof_store/objects/<full_sha256>.json` (atomic `.tmp` replace, automatic deduplication).
   - Lightweight append-only index at `proof_store/index.jsonl`.
   - Every exported proof was verified in a **fresh Python subprocess** (`python src/verify_proof_dag.py <object>`).

---

## 2. Regression Suite Results (`STAGE0_VERIFICATION_RESULTS.json`)

| Regression Test | Claim Status | Execution Status | Fresh-Subprocess Verifier | Pruned Steps / Cycles | Object Size |
|---|---|---|---|---:|---:|
| **Grötzsch `PC_3`** | `REFUTED` | `COMPLETED` | **`VALID_REFUTATION`** (`exit 0`) | `134` DAG steps | `9,808 B` |
| **Grötzsch `20` edge deletions** | `PROVEN_SAT_BY_WITNESS` | `COMPLETED` | `20/20` DSATUR SAT, `0/20` false UNSAT | — | — |
| **Brinkmann `C_5 + PC_3` (`5/5` partition)** | `REFUTED` | `COMPLETED` | **`VALID_REFUTATION`** (`exit 0`, `5/5` branches) | `2,489` DAG steps | `173,810 B` |
| **Brinkmann unanchored `PC_3`** | `UNKNOWN` | `COMPLETED_FIXED_POINT` | `UNKNOWN` (`rank 869`, `6` deg falls) | — | — |
| **Rampone `G64` unanchored `PC_3`** | `UNKNOWN` | `COMPLETED_FIXED_POINT` | `UNKNOWN` (`rank 9,362`, `0` deg falls) | — | — |
| **Resource `TIMEOUT` (`0.05 s` cap)** | `UNKNOWN` | **`TIMEOUT`** | Strictly separated (never coerced to `REFUTED`) | — | — |
| **`SG(10,4)` `C_4` Parity** | `REFUTED` | `COMPLETED` | **`VALID_REFUTATION`** (`exit 0`) | `27` 4-cycles | `1,263 B` |
| **`SG(12,5)` `C_4` Parity** | `REFUTED` | `COMPLETED` | **`VALID_REFUTATION`** (`exit 0`) | `39` 4-cycles | `1,699 B` |

- **Deduplication verified:** Second write of identical Grötzsch `PC_3` proof object returned `deduplicated = True` (zero duplicate object bytes written).

---

## 3. Tamper & Negative Tests — `14 / 14 PASSED` (`STAGE0_TAMPER_TESTS.json`)

All logical tamper tests recomputed `input_sha256` and `proof_id` so they genuinely tested the **logical verifier**, while integrity tests tested raw corruption/truncation/hash mismatches:

| # | Test ID | Expected Category | Actual Category | Exit Code | Pass |
|---:|---|---|---|---:|---|
| 1 | `01_altered_input_graph` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 2 | `02_altered_pins` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 3 | `03_incorrect_field_arithmetic` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 4 | `04_mutated_coefficients` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 5 | `05_missing_parents` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 6 | `06_duplicate_step_ids` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 7 | `07_circular_dependencies` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 8 | `08_invalid_degree_claim` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 9 | `09_incomplete_anchor_coverage` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 10 | `10_malformed_proof_object` | `INTEGRITY_FAILURE` | `INTEGRITY_FAILURE` | `2` | **PASS** |
| 11 | `11_substituted_proof_target` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 12 | `12_replay_against_another_graph` | `LOGICAL_VERIFICATION_FAILURE` | `LOGICAL_VERIFICATION_FAILURE` | `3` | **PASS** |
| 13 | `13_truncated_storage_write` | `INTEGRITY_FAILURE` | `INTEGRITY_FAILURE` | `2` | **PASS** |
| 14 | `14_hash_mismatch_no_rehash` | `INTEGRITY_FAILURE` | `INTEGRITY_FAILURE` | `2` | **PASS** |

---

## 4. Storage Benchmark (`STAGE0_STORAGE_BENCHMARK.json`)

- **4 unique immutable proof objects:** **`186,580` bytes total (`182.2 KB`)** — average `~70–73 bytes/DAG step` for `PC_3` proofs, `~44–47 bytes/cycle` for `C_4` parity proofs.
- **Append-only index (`proof_store/index.jsonl`):** **`1,673` bytes** across 5 index entries (including 1 deduplicated write).

---

## 5. Accepted Architectural Amendments for Future Stages 1–4 (Held Pending Approval)

1. Keep Xova's ternary decision chain `{-1, 0, +1}` intact; store **five separate fields** alongside it: `claim_status`, `evidence_origin`, `execution_status`, `verification_status`, and `decision_trit`.
2. Retain individual evidence IDs behind Hidden-Zero `(P, N, D, S)` rather than collapsing history to 4 scalars.
3. Distinguish `proof_support_axiom_indices` (leaves used in this DAG) from **counterfactually necessary dependencies** (proven only by removing the axiom and checking satisfiability, e.g., our 20/20 Grötzsch edge-deleted controls).
4. Before wiring new plugins in Stages 1–4, audit which of Xova's 26 existing `xova_v262..v292` plugins + `xova_v338` can actually be invoked cleanly by her live loop.
