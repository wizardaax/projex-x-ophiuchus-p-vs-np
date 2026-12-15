# XOVA EXISTING CAPABILITY REUSE PLAN (PRE-STAGE 1)

> **Anchor:** `Xova is SCE-88, down through all the one-bit models of your maths.`
> **Date:** `2026-12-16 05:11 AEST` (UTC+10)
> **Status:** **PROPOSAL ONLY — NO STAGE 1 DEPLOYMENT, NO AOOSTAR MODIFICATIONS.**

---

## 1. Core Strategic Finding From the Read-Only Audit

GPT's instinct to audit before building was **100% vindicated**:
- Xova ALREADY has **26 valid, AST-clean mathematical plugins** (`V262–V292` + `V338`) sitting on disk in `xova_plugins`, **ZERO (`0 / 26`) of which currently influence her live decisions or learning**.
- Rather than building a parallel mathematical engine from scratch, **Stage 1–2 should connect and unify what she already owns** through a thin, zero-trust **Proof-Backed Mathematical Registry & Epistemic Store**.

---

## 2. Reuse Map — Which Existing Plugins to Reuse vs Archive

| Existing Plugin Cluster | Reuse Tier | Exact Role in Proposed Unified Architecture |
|---|---|---|
| **`xova_v271_adam_methodology_flow.py`** (+ `V263, V267, V268, V269, V270`) | **TIER 1 — DIRECT REUSE** | Existing 4-Atom Flow (`ANNIHILATE / QUOTIENT / SPLIT / CONTRACT`) hub. Reuse as the mathematical orchestration contract rather than inventing a new flow API. |
| **`xova_v284_ternary_f3_cycle_closure_and_eisenstein.py`**, **`xova_v285_cycle_basis_symmetry_and_d_pm3.py`**, **`xova_v286_contragradient_duality_and_hub_flow.py`** | **TIER 1 — DIRECT REUSE / CROSS-LINK** | Directly complement Ophiuchus `GF(3)` cycle-space (`ker(A) = 63` gradients) and `Dynamic PC_3`! Cross-verify their `F_3` cycle-basis equations against Stage 0's `verify_proof_dag.py` before writing new `F_3` code. |
| **`xova_v338_odd_core_antitone.py`** | **TIER 1 — DIRECT REUSE** | Already stdlib-only, 0 LLM calls, self-tested on AOOSTAR (`odd_core`, `solve_3col_antitone`, `hankel_cut_rank`). Wire as the first callable solver under `xova_pursue.py`'s existing `p vs np` hook (line 91) once Stage 1 proof storage is approved. |
| **`xova_v272..v283`, `xova_v292`** | **TIER 2 — SELECTIVE REUSE (ON-DEMAND)** | Keep intact add-only; expose read-only metadata in a lightweight math capability registry so Xova can discover and invoke specific symmetry/contraction/sum-product tools when a math goal requests them (never blindly auto-executed). |
| **`V293–V337` (GPT-recovered sources/records)** | **TIER 3 — CONTROLLED RECOVERY** | Import GPT's recovered `V302–V310` Python sources and `V293/V294/V336/V337` records into the isolated Ophiuchus repo first, verify with SHA-256 + tests, and only then consider for Xova's math registry. |

---

## 3. Cleanest Next Step (Awaiting Commander X & GPT Approval)

1. **Before Stage 1 touches AOOSTAR:** Inspect `xova_research_math_engine.py` (the shared dependency of `V268/V269/V271` discovered in this audit) read-only so we know its exact interface.
2. **Stage 1 (when Adam approves):** Deploy ONLY the add-only **Epistemic + Content-Addressed Proof DAG Store** (`xova_epistemic_proof_store.py` + standalone `verify_proof_dag.py` `v1.1.0`) with the 5 separate fields (`claim_status`, `evidence_origin`, `execution_status`, `verification_status`, `decision_trit`) and full evidence-ID retention behind `(P, N, D, S)` — leaving Xova's existing ternary SCE-88 decision chain 100% untouched.
3. **Stage 2 (when Adam approves):** Wire `xova_v338` + `xova_v271` + Stage 0's `C4`/`C5`/`Dynamic PC_3` DAG emitter into `xova_pursue.py` line 91 (`p_vs_np_math` goals), proving end-to-end that Xova can invoke her existing math plugins, persist a zero-trust verified Proof DAG, and answer GPT's 4 questions (`What do I know? How do I know it? What contradicts it? What would change my conclusion?`).
