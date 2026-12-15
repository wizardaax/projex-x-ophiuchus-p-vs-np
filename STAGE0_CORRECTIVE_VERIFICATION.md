# STAGE 0 CORRECTIVE VERIFICATION REPORT

> **Anchor:** `Xova is SCE-88, down through all the one-bit models of your maths.`
> **Date:** `2026-12-16 05:11 AEST` (UTC+10)
> **Scope:** Independent resolution of all three engineering issues identified by GPT in the `2191b9d` Stage 0 challenge. **Offline Ophiuchus repo only; zero production changes.**

---

## 1. Issue A — Malformed Proof Handling (`proof_id = null` -> Exit 1 Crash Fixed)

- **Root Cause Found:** In `verify_proof_dag.py` (`v1.0.0`), `obj["proof_id"][:16]` was evaluated without checking `isinstance(obj["proof_id"], str)`, causing an unhandled `TypeError` (exit code `1`) when `proof_id = null`.
- **Fix Applied (`verify_proof_dag.py` `v1.1.0`):**
  - Added strict type/format validators (`_is_strict_int` rejecting `bool`, `_is_hex_sha256` requiring 64 lowercase hex chars, `isinstance(..., dict/list/str)` checks on every schema field, `MAX_FILE_BYTES = 50 MB`, `MAX_DAG_STEPS = 500,000`, `max_deg <= 32`) plus a top-level safety boundary returning structured JSON `INTEGRITY_FAILURE` with **exit code `2`** on any malformed structure.
- **Verified Regression (`STAGE0_TAMPER_TESTS.json` — `20 / 20 PASSED`):**
  - `15_proof_id_null` -> `INTEGRITY_FAILURE` (`exit 2`, `PASS=True`)
  - `16_invalid_field_type_bool_n` -> `INTEGRITY_FAILURE` (`exit 2`, `PASS=True`)
  - `17_malformed_nesting_payload_list` -> `INTEGRITY_FAILURE` (`exit 2`, `PASS=True`)
  - `18_null_field_rules` -> `INTEGRITY_FAILURE` (`exit 2`, `PASS=True`)
  - `19_invalid_numeric_coeff_99` -> `LOGICAL_VERIFICATION_FAILURE` (`exit 3`, `PASS=True`)
  - `20_oversized_max_deg_999` -> `INTEGRITY_FAILURE` (`exit 2`, `PASS=True`)
  - All 14 original tamper tests (`01..14`) continue to pass (`20 / 20` total).

---

## 2. Issue B — Benchmark Storage Isolation & Resilience Tests

- **Root Cause Found:** `stage0_proof_pipeline.py` previously called `INDEX_PATH.unlink()` at startup for deterministic benchmarking.
- **Fix Applied:**
  - Removed `INDEX_PATH.unlink()` completely. All benchmark runs now execute inside an isolated `tempfile.TemporaryDirectory()`. Persistent proof indices are strictly append-only and never unlinked.
  - Added `test_store_resilience_and_cross_platform()` verifying:
    1. **Restart persistence:** Valid JSONL index lines survive reload (`4` valid entries).
    2. **Interrupted write detection:** Leftover `.tmp` partial object (`interrupted_partial.json.tmp`) ignored cleanly; truncated JSONL tail line detected (`interrupted_tail_detected = True`) without crashing.
    3. **Index reconstruction:** `reconstruct_index_from_objects()` rebuilds the exact index solely from verified immutable `objects/*.json` (`index_reconstruction_exact_match = True`).

---

## 3. Issue C — Cross-Platform Evidence Hashing (Windows CRLF vs Linux LF)

- **Root Cause Found:** Git checkout on Windows converts JSON text files to CRLF, shifting raw-byte SHA-256 relative to Linux LF checkouts.
- **Fix Applied:**
  - `stage0_proof_pipeline.py` now explicitly verifies that raw LF vs CRLF bytes differ (`cross_platform_raw_differs_on_crlf = True`) while **canonical JSON SHA-256** (`sort_keys=True, separators=(',',':'), ensure_ascii=True`) is **100% identical across Windows and Linux** (`cross_platform_canonical_identical = True`).
  - `XOVA_MATHEMATICAL_INVENTORY.json` records BOTH `raw_bytes_sha256` and `lf_normalized_sha256` for every audited plugin.
  - `OPHIUCHUS_XOVA_EVIDENCE_REGISTER.json` records BOTH `raw_bytes_sha256` and `canonical_json_sha256` for all JSON evidence artifacts.
