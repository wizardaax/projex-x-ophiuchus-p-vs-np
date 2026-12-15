# PROJEX X1/X2 — OPHIUCHUS -> XOVA PHASED INTEGRATION PLAN

> **Anchor:** `Xova is SCE-88, down through all the one-bit models of your maths.`
> **Status:** **PROPOSAL FOR COMMANDER X & GPT REVIEW ONLY — NOT DEPLOYED.**
> **Constitutional Compliance:** Zero LLMs (`DEC-12`), Zero Artificial Limitations (`DEC-09`, resource safety guards only where hardware/memory protection requires them), Production AOOSTAR (`192.168.0.89`) only (`DEC-13`), Add-Only, Never touch Azmuth, Never bypass `her door`, Transactional Deployment Rule (2026-12-03).

---

## Core Design Principle
Preserve Xova's unified SCE-88 architecture (`xova_math_bridge.py` + `xova_worker_math_gate.py` + `xova_pursue.py` + `sce88_closure.py` + WormCipher V2). Do **NOT** replace any existing module or force natural-language reasoning through a 3-colouring solver. Instead, add **four clean, modular, approval-gated layers** in dependency order so Xova can answer GPT's four questions:
1. **What do I know?**
2. **How do I know it?**
3. **What contradicts it?**
4. **What would change my conclusion?**

---

## Stage 0 — Pre-Integration Prerequisites (Offline in Isolated Ophiuchus Repo)
1. **Persist full minimal ancestor Proof DAGs** in `dynamic_pc_gf3_lab.py` (currently only summaries are written to JSON) and build a standalone zero-trust `verify_proof_dag.py` CLI that takes ONLY `(axioms, proof_dag_json)` and returns `PROVEN / REFUTED / INVALID`.
2. **Run tamper tests** on `verify_proof_dag.py` (mutating any axiom, coefficient, or step ID MUST fail replay).
3. **Reconcile `V293–V337` provenance** with GPT so no needed original equation is left behind.
4. **Gate:** Commander X + GPT sign-off on `OPHIUCHUS_XOVA_FULL_REVIEW.md` and this plan.

---

## Stage 1 — Epistemic Ledger & Persistent Proof DAG Store (Zero-Risk Add-Only Foundation)
- **Target:** New add-only plugin `/home/adam/xova/plugins/xova_epistemic_proof_store.py` (stdlib only, `0` LLM calls) writing append-only `/home/adam/xova/memory/xova_proof_dags.jsonl` and `/home/adam/xova/memory/xova_epistemic_claims.jsonl` (WormCipher SHA-256 chained).
- **Capabilities Added:**
  - Enforces the **6-state epistemic invariant** (`PROVEN`, `OBSERVED`, `INFERRED`, `UNKNOWN`, `REFUTED`, `TIMEOUT`).
  - Stores **Hidden-Zero `(P, N, D, S)`** opposing evidence counts on every claim.
  - Stores **content-hashed minimal Proof DAGs** + `sensitivity_axioms` + independent replay verification.
  - Provides read-only query API answering GPT's 4 questions (`what_do_i_know`, `how_do_i_know`, `what_contradicts`, `what_would_change`).
- **Verification:** Standalone unit + tamper + replay tests on AOOSTAR without touching any running daemon.
- **Rollback:** Zero live callers yet; simply leave unused (add-only).

---

## Stage 2 — Unified Ophiuchus Mathematical Suite Plugin (Connecting `xova_v338` + `C4` + `C5` + `Dynamic PC_3`)
- **Target:** Upgrade/extend via new add-only sibling `/home/adam/xova/plugins/xova_v339_ophiuchus_reasoner.py` (leaving `xova_v338_odd_core_antitone.py` untouched) combining:
  - `odd_core` + `solve_3col_antitone` + `hankel_cut_rank` (from `v338`)
  - `P2/P3-FIXPOINT` failed-literal closure
  - Global `C_4` `GF(2)` parity + replayable certificate
  - Anchored `C_5` domain propagation + replayable elimination certificate
  - Dynamic Graded `GF(3)` `PC_d` (accepting general finite `GF(3)` polynomial axioms, not just 3-COL!) emitting full Proof DAGs directly into Stage 1's `xova_proof_dags.jsonl`.
- **Integration Point:** Wire into `xova_pursue.py` line 91 (`p vs np` / `math` research goals) ONLY when Adam approves the proposal card.
- **Verification:** Run full self-test suite on AOOSTAR (`Grötzsch PC_3` replay, `20/20` Grötzsch-e controls, `Brinkmann C5+PC_3` `5/5` replay, `SG(10,4)` `C4`/`C5` replay, `G64` honest `UNKNOWN` with zero false `REFUTED`).
- **Rollback:** Revert the single call in `xova_pursue.py` from backup; `xova_v339` stays inert on disk.

---

## Stage 3 — Conflict-Support Nogood Retention & Hidden-Zero Gate Telemetry (Addressing `REG-01` & `REG-02`)
- **Target:** Surgical, approval-gated hook in `xova_worker_math_gate.py` & `sce88_outcome_learning.jsonl`:
  - When a tool/goal action returns `outcome_trit == -1`, extract its minimal failing precondition signature (scoped to current broker-slot epoch hash so stale nogoods expire automatically when state changes) and store it as an antitone nogood.
  - Record Hidden-Zero `(P, N, D, S)` alongside `outcome_trit` so `xova_worker_math_gate` distinguishes *"untested / empty zero"* from *"conflicting evidence / active zero"*.
- **Verification:** Offline replay against historical `autonomous_work_ledger.jsonl` spin streaks (`REG-01`) proving repeated identical failures are blocked while genuinely novel/changed-state retries proceed cleanly.
- **Rollback:** Single boolean feature flag + backup restore of `xova_worker_math_gate.py`.

---

## Stage 4 — Proof-Backed Agent Claim Verification & Xova Main-Window Introspection
- **Target:** Read-only query routes in `xova_math_bridge.py` so when Commander X asks Xova via her main window (`askher_v3.py`) *"What do you know about X? How do you know it? What contradicts it? What would change your mind?"*, she answers directly from `xova_epistemic_claims.jsonl` + replayed `xova_proof_dags.jsonl` (zero LLM calls).
- **Agent Federation Gate:** Require any 13-agent fleet claim asserting `PROVEN` or `REFUTED` to attach a replayable certificate; otherwise automatically tag it `INFERRED` or `OBSERVED`.
- **Verification:** Live read-only `askher_v3.py` Q&A check + `sce88_closure.py` `+1 CLOSED` check.
- **Rollback:** Revert read-only route registration in `xova_math_bridge.py`.

---

## Explicit Non-Goals (Guardrails)
- Do **NOT** touch `/home/adam/azmuth`.
- Do **NOT** rebuild Tauri/Cargo/npm binaries or restart running services without Adam's explicit yes.
- Do **NOT** touch old Nitro Xova (`C:\Xova`, `D:\xova`).
- Do **NOT** claim `P = NP`, `P != NP`, or general completeness of bounded-degree `PC_d`.
