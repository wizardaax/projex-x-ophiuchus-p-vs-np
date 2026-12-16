# PROJEX X OPHIUCHUS — DURABLE RESEARCH STATE & CONTINUATION HANDOVER

> **Anchor:** `Xova is SCE-88, down through all the one-bit models of your maths.`
> **Last Updated:** `2026-12-16 06:15 AEST` (UTC+10)
> **Repository:** `https://github.com/wizardaax/projex-x-ophiuchus-p-vs-np` (Public, MIT License)
> **Local Path:** `D:\projex-x-ophiuchus-p-vs-np`
> **Isolation Law:** Strictly isolated from production AOOSTAR Xova (`192.168.0.89`). Zero P=NP or P!=NP claims. Zero invented measurements. All failures preserved as mathematical evidence.

---

## 1. Original Research Objective & Guiding Principles

### Primary Objective
Determine the **minimum mathematical information** required to decide arbitrary graph 3-colourability (`3-COL`), and test whether recursive factorisation, residual contradiction reconstruction, global algebraic cancellation, and overlapping local compatibility can compress exponential search — while measuring **every** computational cost (discovery, construction, storage, propagation, elimination, certificate generation, and independent verification) and deliberately hunting counterexamples.

### Adam's Seven Research Principles & Hidden-Zero Foundation
1. Examine what remains after cancellation.
2. Study failures as information.
3. Distinguish identical observations from identical future behaviour.
4. Find the minimum retained information.
5. Investigate what determines an outcome before that outcome becomes observable.
6. Generalise across mathematical representations.
7. Account for the cost of discovering structure.

- **Hidden Zero:** `D = P - N`, `S = P + N`. Equal observable `D` does not guarantee equal future behaviour under weighted projection `D_w = ((w_P + w_N)/2) D + ((w_P - w_N)/2) S`.
- **Fact Pentagon Discipline:** Every claim is evaluated on `{Claim, Evidence, Method, Challenge, Scope}` with status `+1` (supported), `0` (unresolved), or `-1` (refuted).

---

## 2. Historical Mathematical Dependencies Reconnected

| Version | Mathematical Concept | Role in Ophiuchus |
|---|---|---|
| `V247–260` | SAT & algebraic constraints | Baseline constraint encodings |
| `V286` | Contragradient duality | Dual cycle/cut spaces |
| `V293` | Holonomy centralizers | Global sign-flip symmetry `1^m` |
| `V294` | Multiple fixed-point intersections | `C_5` / `C_6` overlapping domain propagation |
| `V298` | Separator interaction rank | Rank/Hankel frontier compression |
| `V303–305` | Recursive response compression, Hankel minimality, composition costs | Accounting for discovery & reuse costs |
| `V306–309` | Conflicting pathway reconstruction, moving-core factorisation | Odd-core & forbidden-mask (`F`) backbones |
| `V310–315` | Opposing states, nonlinear observability, ternary equivalence classes | Hidden-zero pre-structure & `{-1, 0, +1}` increments |
| `V329–332` | Complementary reconstruction | Three-way engine complementarity |
| `V336–337` | Mixed-prime kernel maths & ordered cycle traces / holonomy | `GF(2)` parity vs `GF(3)` winding projection theorem |
| `V338` | Odd-core antitone bridge (`src/xova_v338_odd_core_antitone.py`) | Zero-LLM stdlib bridge verified on AOOSTAR |

---

## 3. Verified Commit History

| Commit | Milestone | Key Files |
|---|---|---|
| `c4dc441` | Untouched original archive (`4/4` SHA-256 verified) + Dec 16 continuation | `original/*`, `src/verify_original.py`, `docs/CONTINUATION_RECORD_2026_12_16.md` |
| `0b49d59` | Zero-LLM stdlib bridge plugin for Xova/Jarvis | `src/xova_v338_odd_core_antitone.py` |
| `4a94d9a` | MIT License (Adam Snellman / wizardaax) & public visibility | `LICENSE` |
| `d304d18` | Hidden-zero polynomial probes (`P0/P1/P2`), GPT `n=8` pair, 20 Grötzsch blind spots | `src/hidden_zero_prestructure_lab.py` |
| `5228dfa` | `P2-FIXPOINT` (`0/6144` misses on Grötzsch-e), Triangle-Free Blindness Theorem, `SG(6,2)` counterexample | `src/p2_fixpoint_counterexample_hunt.py` |
| `e9eac76` | `P3-FIXPOINT`, GPT 14v `M*(C_7)` witness (`38->0`), `M*(C_5..C_13)` constant depth 3, `SG(6,2)` triangle correction, `SG(10,4)` & `SG(12,5)` P3 breakers | `src/p3_fixpoint_and_mycielski_hierarchy.py`, `src/hunt_p3_breaker.py` |
| `9246cfb` | Global `C_4` `GF(2)` parity certificates (`10/10` `SG(4,1)..SG(22,10)`), 35v `SG(12,5)-{1}` P3 breaker, `Brinkmann` (`n=21`, girth 5) combined breaker | `src/global_c4_parity_lab.py` |
| `6ed1d1b` | `V294/V337` `C_5` pentagon domain propagation on `Brinkmann` (`49/49` anchors, `42/42` edge-deleted SAT controls, `AC-3=SAC=UNKNOWN`, replay certificates) | `src/c5_pentagon_propagation_lab.py`, `src/hunt_combined_survivor.py` |
| `72454d2` | Full-matrix `C_4` nullity theorem (`nullity = n` proved), `SG(10,4)` `C_5` replay verified, Rampone `G64` (`arXiv:2608.23652`) full verification + pipeline defeat + sparse `C_6` defeat + `L=3..8` winding theorem + `P3`-only hunt | `src/nullity_and_p3_only_lab.py`, `src/rampone_g64_and_unified_lab.py`, `OPHIUCHUS_RESEARCH_STATE.md` |
| `fc6f9d2` | Global `GF(3)` cycle-space (`rank = 89`, `ker = 63 = gradients`), exact `G64` `C_6` cross-edge survival (`11/11` UNKNOWN), and sparse `GF(3)` Macaulay / Polynomial Calculus ladder (`d = 2..4`) across `K_4`, `SG(6,2)`, `Grötzsch`, `Brinkmann`, `G64`, and edge-deleted SAT controls | `src/global_ternary_gf3_macaulay_lab.py`, `results/global_ternary_gf3_macaulay_lab.json` |
| `5313565` | Dynamic Graded `GF(3)` Polynomial Calculus (`PC_d`) with independently replayable proof DAGs: reproduces Grötzsch `PC_3` UNSAT (`134`-step verified DAG, `20/20` edge-deleted SAT controls), Brinkmann `PC_3` (`779->869`), Brinkmann `C_5`-anchored `PC_3` (`5/5` UNSAT with verified DAGs), `SG(10,4)` `PC_3` (`0` degree falls), and Rampone `G64` `PC_3` (`0` degree falls unanchored vs `15–35` degree falls `C_6`-anchored, `UNKNOWN`) | `src/dynamic_pc_gf3_lab.py`, `results/dynamic_pc_gf3_lab.json` |
| `e8997c0` | Phase 1–7 Joint Ophiuchus–Xova Read-Only Integration Review, Capability Matrix, Integration Plan, and Evidence Register | `OPHIUCHUS_XOVA_FULL_REVIEW.md`, `OPHIUCHUS_XOVA_CAPABILITY_MATRIX.json`, `OPHIUCHUS_XOVA_INTEGRATION_PLAN.md`, `OPHIUCHUS_XOVA_EVIDENCE_REGISTER.json` |
| `2191b9d` | **Stage 0 Complete (Offline):** Standalone zero-trust `src/verify_proof_dag.py`, content-addressed `proof_store/` (`186.6 KB`, dedup verified), fresh-subprocess verification of Grötzsch `PC_3` + Brinkmann `C_5+PC_3` (`5/5`) + `SG(10,4)`/`SG(12,5)` `C_4`, `14/14` tamper tests passed, updated Evidence Register | `src/verify_proof_dag.py`, `src/stage0_proof_pipeline.py`, `STAGE0_*`, `proof_store/*` |
| `7d5cb11` | **Stage 0 Corrective Hardening + Option A Read-Only Math Plugin Audit:** Fixed `proof_id=null` crash (`20/20` tamper tests, `v1.1.0`), isolated benchmark tempdir (zero index unlink) + restart/interrupted-write/reconstruction tests, cross-platform CRLF/LF canonical JSON hashing verified; audited all `26` standalone `V262–V292` + `V338` plugins | `STAGE0_CORRECTIVE_VERIFICATION.md`, `XOVA_MATHEMATICAL_INVENTORY.json`, `XOVA_MATHEMATICAL_CONNECTIVITY.md`, `XOVA_MATHEMATICAL_DEPENDENCIES.json`, `XOVA_EXISTING_CAPABILITY_REUSE_PLAN.md` |
| `a1eaecd` | **Option 1 Read-Only Shared Engine Audit (`xova_research_math_engine.py`):** Discovered `xova_research_math_engine.py` is `651,750 B` (`13,354` lines, `153` functions) containing embedded `V293–V337`, imported by `agent_evolve.py` & `xova_converse.py` | `XOVA_RESEARCH_ENGINE_AUDIT.md`, `XOVA_EMBEDDED_MATH_INVENTORY.json`, `XOVA_MATH_EXECUTION_EVIDENCE.json`, `XOVA_V293_V337_RECONCILIATION.md` |
| `b050208` | **Option A Corrected Alignment + Forensic `V337` Trace + Stage 1 Interface Spec:** `44/45` coverage (`V316` confirmed, `V322` absent); proved `430` `v337` mentions = `1` cached `proposal_head` string; audited `verify_3sat/f3_unsat_cert` (zero overlap); initial Stage 1 spec | `XOVA_OPTION_A_ALIGNMENT_REPORT.md`, `XOVA_OPTION_A_ALIGNMENT_AND_V337_TRACE.json`, `STAGE1_INTERFACE_SPEC.md` |
| `6a473ae` | Initial offline Stage 1 implementation (`7/7` tests); GPT adversarial testing caught `T08` (cross-claim proof substitution), `T09` (unsupported `PROVEN` promotion), and `T10` (interrupted decision clobbering) | `src/xova_epistemic_proof_store.py`, `STAGE1_DEPLOYMENT_AND_ROLLBACK_MANIFEST.md` |
| `3336d2c` | Stage 1 `v1.2` offline (`10/10` tests); GPT retest confirmed `T08/T09/T10` fixed and found `T11` (completed `UNKNOWN` overwriting verified claim) & `T12` (unrelated sensor observation accepted as `OBSERVATION_VERIFIED`) | `src/xova_epistemic_proof_store.py`, `STAGE1_OFFLINE_TEST_RESULTS.json` |
| `4c0b7ce` | **Stage 1 `v1.3` Hardened Offline (`12/12` Tests Passed):** Fixed `T11` & `T12`; independently verified `12/12` on Linux by GPT | `src/xova_epistemic_proof_store.py`, `src/test_stage1_epistemic_store.py`, `STAGE1_OFFLINE_TEST_RESULTS.json` |
| `dee087b` | **Stage 1 & Stage 2 Live on AOOSTAR (`192.168.0.89`) + `V322` Solved by Xova:** Installed `xova_proof_dag_verifier.py`, `xova_epistemic_proof_store.py`, and `xova_v339_ophiuchus_reasoner.py` + `xova_pursue.py` hook; populated live proof vault (`3` verified proofs + `1` honest `UNKNOWN`) | `src/xova_v339_ophiuchus_reasoner.py`, `src/verify_stage1_aoostar_install.py`, `src/verify_stage2_aoostar_live.py` |
| *(this commit)* | **Stage 3 & Stage 4 Live on AOOSTAR (`192.168.0.89`) — End-to-End Verified via `askher_v3.py`:** Installed `xova_conflict_nogood_gate.py` (`9bc1ce59...`) add-only, wired non-blocking Stage 3 Hidden-Zero `(P,N,D,S)` & epoch-scoped conflict nogood hook in `xova_worker_math_gate.py`, and wired read-only Stage 4 4-question Proof Vault introspection in `xova_math_bridge.py` (backups saved in `backups_stage3_stage4_20261216/`). **Live main-window verification (`cid neon-1797365654881`, `0 LLM calls`):** Xova answered all 4 questions live (`what do you know`, `how do you know`, `what contradicts`, `what would change`), replaying Brinkmann's 2,489-step Proof DAG live on AOOSTAR Linux (`VALID_REFUTATION`, `WormChain ok=True`, `sce88.closure=True`, `line_changes_log.jsonl` `952` valid lines) | `src/xova_conflict_nogood_gate.py` |

---

## 4. Current Verified Research Position (Fact Pentagon Rated)

| Claim | Rating | Verified Evidence & Scope |
|---|---:|---|
| **`P2-FIXPOINT` closes Grötzsch-e blind spots** | `+1` | `0/6,144` misses across 3 Grötzsch-minus-edge graphs, `0` false positives (`5228dfa`). |
| **`P2-FIXPOINT` defeated by 14v `M*(C_7)` feasible-promise witness** | `+1` | `38 -> 0` colourings on `F={0,1} -> {0,1,6}`, edge-critical, `11/11` free vertices expose contradiction in both branches (`e9eac76`). |
| **`P3-FIXPOINT` closes `M*(C_5..C_13)` but defeated by `SG(10,4)`, `SG(12,5)`, and 35v `SG(12,5)-{1}`** | `+1` | Verified independently (`e9eac76`, `9246cfb`). On 35v `SG(12,5)-{1}` (`F={10,14,21,22}`), `P3` deduces `forbid0=[33]` then stalls `UNKNOWN`. |
| **Global `C_4` `GF(2)` parity certifies `SG(4,1)..SG(22,10)` & 35v P3 breaker** | `+1` | `10/10` Schrijver graphs (`n=4..121`) certified in `<= 7.5 ms` with independently replayed `0=1 (mod 2)` certificates (`9246cfb`). |
| **Full-Matrix `C_4` Nullity Theorem (`nullity >= n` for connected non-bipartite `G`; `nullity == n` on `SG(2k+2, k)`)** | `+1` | Computed FULL coefficient matrix `A` (no early stop) in `src/nullity_and_p3_only_lab.py`. Cut space `Im(B^T)` has dim `n-1` in `ker(A)`. All-ones vector `1^m` (global increment sign-flip) is in `ker(A)` because `4 = 0 (mod 2)`. `1^m in Im(B^T)` iff `G` is bipartite. Verified: bipartite controls (`C_4`, `K_{3,3}`, `Q_3`) give `nullity = n - 1` (`1inCut=True`); non-bipartite (`K_4`, `K_5`, `Grötzsch`, `M_5`, all 10 `SG(2k+2,k)`) give `nullity = n` (`1inCut=False`, `excess = 0`). Thus `C_4`s span the entire even-cycle subspace of `H_1(G; GF(2))` on `SG(2k+2,k)`. |
| **`C_5` pentagon domain propagation defeats `Brinkmann` (`n=21`, girth 5) where `P3`, `C_4`, `AC-3`, and `SAC` all return `UNKNOWN`** | `+1` | `49` pentagons, `49/49` anchors UNSAT, `42/42` edge-deleted SAT negative controls (`0` FP), replay certificates verified (`cert_verified=True`), `1` pass with cross-edges (`6ed1d1b`). `SG(10,4)` `C_5` replay also verified `cert_verified=True` in `0.00018 s` (`nullity_and_p3_only_lab.json`). |
| **`L = 4` is the UNIQUE cycle length (`L >= 3`) forcing a `GF(2)` parity equation** | `+1` | Verified for `L = 3..8` (`rampone_g64_and_unified_lab.json`). For any `L != 4`, shifting winding by `+/- 6` changes the `-1` increment count by `+/- 3`, flipping parity `mod 2`. Thus `L = 3, 5, 6, 7, 8, ...` all admit BOTH `GF(2)` parities (`gf2_parity_forced = False`). |
| **Rampone `G64` (`arXiv:2608.23652`, 24 Aug 2026) defeats the ENTIRE existing combined pipeline AND shared-vertex `C_6` propagation** | `+1` | Provenance verified from `https://arxiv.org/src/2608.23652` (`source.tar.gz` SHA-256 `76b80ec7...`). Independently verified: `n=64, m=152`, degrees `{4:16, 5:48}`, connected, `v -> v+8 mod 64` automorphism, `girth = 6` (`C3=0, C4=0, C5=0, C6=484`), `chi <= 4` (`COL4` valid), `chi >= 4` (independent DSATUR `UNSAT` in `0.1607 s`, `33,128` nodes). Pipeline: `P1=UNKNOWN` (`0.0001 s`), `P2=UNKNOWN` (`0.0202 s`), `P3=UNKNOWN` (`3.5872 s`), `C4=UNKNOWN`, `C5=UNKNOWN`, `AC-3=UNKNOWN`, `SAC=UNKNOWN`. Sparse shared-vertex `C_6` propagation (`484` hexagons, `40,512` pairs) ALSO stalls `UNKNOWN` in `5.8631 s` (`~14,860–14,912 / 31,879` alive across all `11` canonical patterns). Sparse `C_6` with cross-edges (`106,436` pairs) hit the `12 s` resource cap (`TIMEOUT` at `12.94 s`). |
| **Rampone `G64` `GF(3)` hexagon rank = `89` (full cycle space) & `ker(A)` = `63`-dim gradient space; exact `C_6` cross-edge propagation stalls `11/11` UNKNOWN** | `+1` | Independently verified in `src/global_ternary_gf3_macaulay_lab.py`: `484` hexagons have `rank_{GF(3)}(A) = 89/89` (direct RREF + spanning-tree chord projection `89/89`, `0.091 s`), `ker_dim = 63`, `A*B = 0`, `Im(B) =` vertex-potential gradients `{(c_v - c_u) mod 3}`. Exact bitmask-accelerated `C_6` cross-edge propagation (`106,436` pairs, `70,768` multi-constraint) confirms **`11/11` canonical patterns survive (`UNKNOWN`, `39.71 s`)**. |
| **Degree-bounded `GF(3)` Macaulay / Polynomial Calculus (`(c_u - c_v)^2 = 1 mod 3`, `S_3` reduced)** | `+1` | Refutes `K_4` at `d=3` (`rank=8/8`, `0.00017 s`) and `SG(6,2)` (`n=9`) at `d=3` (`rank=104/108`, `0.00237 s`). Triangle-free 4-chromatic graphs survive low degrees: `Grötzsch` (`n=11`) survives `d=2, 3, 4` (`free = 7, 19, 4` vs `8, 26, 16` on `Grötzsch-e`); `Brinkmann` (`n=21`) survives `d=2, 3` (`free = 17, 178` vs `18, 197` on `Brinkmann-e`); `G64` (`n=64`) survives `d=2, 3` (`free = 59, 2966` vs `60, 3028` on `G64-e`, `0.156 s`). `0` false `UNSAT` across all edge-deleted SAT controls (`Grötzsch-e`, `Brinkmann-e`, `G64-e`). |
| **Dynamic Graded `GF(3)` Polynomial Calculus (`PC_3`) with replayable proof DAGs** | `+1` | **Grötzsch (`n=11`):** `PC_2 = UNKNOWN`, **`PC_3 = UNSAT`** (`19->161->202->208/211`, `35` degree falls, `0.022 s`, **134-step proof DAG replay-verified `True`** at `max_deg=3`), `PC_4 = UNSAT`; **`20/20` single-edge-deleted controls SAT with `0/20` false UNSAT**. **Brinkmann (`n=21`):** unanchored `PC_3 = UNKNOWN` (`41->779->869/1521`, `6` degree falls, `0.022 s`); `PC_4` hit `25 s` timeout at `rank 7627/8475` (`289` degree falls); **Hybrid `C_5`-anchored `PC_3` refutes ALL `5/5` canonical patterns (`01012..01212`) with `76–93` degree falls and replay-verified `443–634`-step proof DAGs (`0.80 s` total)!** **`SG(10,4)` (`n=25`) & Rampone `G64` (`n=64`):** unanchored `PC_3` produces **`0` degree falls** (`1273` and `9362` -> `UNKNOWN` in `0.043 s` / `0.249 s`); anchoring one `C_6` on `G64` ignites `15–35` degree falls (`+804` to `+1,837` dynamic equations in `0.33 s`) but still stalls `UNKNOWN`. |
| **`P3-FIXPOINT` is individually indispensable to `(C4 + C5 + P3)`** | `0` | **UNRESOLVED.** Across `682` random UNSAT graphs (`n=10..14`), `663` were caught by `C_4`, `19` missed `C_4` and were caught by `P3`, and all `19/19` were ALSO caught by `C_5` (`0` `P3`-only witnesses found). |
| **`P = NP` or `P != NP`** | `0` | **UNRESOLVED.** No claim made. |

---

## 5. Disproven Assumptions & Recorded Corrections (Preserved as Evidence)

1. **Disproven (`e9eac76`):** `SG(6,2)` is NOT triangle-free (`{0,3}, {1,4}, {2,5}` form a triangle; `4` triangles total). Blindness of `P2-FIXPOINT` at `F=[]` is due to bipartite `C_4` neighbourhoods. The general Triangle-Free Blindness Theorem remains valid.
2. **Disproven (`9246cfb`):** Initial Brinkmann `edges2` constructor in `p2_fixpoint_counterexample_hunt.py` yielded a 3-colourable graph (caught by DSATUR). Replaced by verified `canonical_brinkmann_girth5()` (shift `2`, 4-regular, girth 5, 4-chromatic).
3. **Complexity Correction:** Having `O(n^5)` possible pentagons does NOT establish `O(n^5)` total propagation runtime; compatibility construction, storage, propagation, elimination, and certificate verification must each be accounted for separately. Fixed-`k` cycle propagation is a polynomial subclass of `k`-consistency and does NOT establish general polynomial completeness (confirmed empirically by Rampone `G64` defeating even shared-vertex `C_6`!).
4. **Terminology Correction:** Unrestricted `WillDie` is `coNP`-complete; feasible-input promise transitions are tracked separately.

---

## 6. Outstanding Obligations & Exact Next Execution Point

1. **Exact Nullstellensatz / Polynomial Calculus degree boundary:** Determine exact refutation degree on `Grötzsch` (`d >= 5`) and test whether adding `V294` / `C_5` / `C_6` local-domain eliminations or `GF(2)`+`GF(3)` mixed-prime ideal generators lowers the required Macaulay degree on `Grötzsch`, `Brinkmann`, and `G64` without exponential monomial blow-up.
2. **Test `GF(3)` Gröbner / dynamic Polynomial Calculus (Buchberger / F4-style low-degree S-polynomials with strict monomial caps)** vs static Macaulay matrices on `Grötzsch`, `Brinkmann`, and `G64`, comparing exact monomial counts and runtime against DSATUR (`33,128` nodes / `0.16 s` on `G64`).
3. **Find a `P3-FIXPOINT`-only witness** (or prove whether `C_4 + C_5` strictly dominates `P3` on unconditional `F = 0` instances while `P3` adds value on feasible-promise `F != 0`).
4. **Record edge-criticality negative controls on `G64`** before accepting any new engine that returns `UNSAT` on `G64`.

---

## 7. Reproducibility Commands & Key File Provenance

```powershell
Set-Location 'D:\projex-x-ophiuchus-p-vs-np'
python src\verify_original.py
python src\nullity_and_p3_only_lab.py
python src\rampone_g64_and_unified_lab.py
```

- **External Provenance (gitignored under `external/rampone_2608_23652/`):**
  - `https://arxiv.org/src/2608.23652` -> `source.tar.gz` SHA-256: `76b80ec7de840e9d637686868276b16c37381b4caca8ef4eaea7e30a311e2d66`
  - `anc/verify_G64.py` SHA-256: `3280827092808f66a0670f793540a5fe96f087990fd7b5c83c13e825a7223372`
  - `anc/record64.json` SHA-256: `01894ccbd3bc1e442b807217147194085a9dbd345cfa589a3ae2df0b81e8bdb5`
  - `anc/G64.g6` SHA-256: `08fba47932d51977ae3a9105a4decea4b7e5a3788b07115c6af2a0e4b79e0f79`
- **All repository file hashes:** see `SHA256SUMS` at repository root.

---

## 8. 2026-12-16 Follow-On: `G64` Full 11-Orbit `C_6 + PC_3` Sweep & `WormCipher V2/V3` Read-Only Audit

1. **Rampone `G64` Full 11-Orbit `C_6 + Dynamic PC_3` Sweep (`src/g64_deep_attack_lab.py` -> `results/g64_deep_attack_lab.json`, `5.492 s`):**
   - **All `11 / 11` canonical `C_6` anchor orbits** return **`UNKNOWN`** on both UNSAT `G64` (`ranks = 9,260..11,974`, `degree_falls = 15..42`, `rounds = 2..4`) and SAT edge-deleted control `G64 - (0,24)` (`0` false UNSAT).
   - **Consistent Strict Positive Rank Gap Across Every Single Orbit:** `G64` strictly exceeds `G64 - (0,24)` in dynamic `PC_3` rank by **`+162 .. +628`** on all `11 / 11` orbits (peak rank `11,974` vs `11,567` on `012102` with `42` vs `35` degree falls; peak gap `+628` on `012121`), proving degree-3 dynamic propagation detects real global excess constraint density on `G64` even though it has not yet reached contradiction (`1 = 0`).
   - **Edge-Criticality Control Sample:** **`16 / 16`** sampled single-edge deletions of `G64` independently verified **`SAT`** via DSATUR.
   - **Coupled Double-Hexagon (`C_6 U C_6'`, `theta(3,3,3)` motif) + `Dynamic PC_3` (`src/g64_coupled_c6_v315_lab.py` -> `results/g64_coupled_c6_v315_lab.json`, `25.56 s`):**
     - Tightest coupled hexagon pair in `G64`: `H = [0, 2, 15, 27, 34, 44, 49, 54]` (`|V|=8, overlap=4, |E|=9`, **`31` exact `S_3`-canonical orbits**).
     - **Result:** **`0 / 31` orbits refuted -> `GLOBAL = UNKNOWN`** on `G64` (`0 / 31` on SAT control `G64 - (0,24)`, `0` false UNSAT).
     - **Rank Gap Scaling:** `G64` strictly exceeds `G64 - (0,24)` on **`31 / 31` orbits** with rank gap jumping to **`+147 .. +1,972`** (peaking at `rank 15,071` vs `13,611`, up to `77` degree falls), proving `G64` resists even 8-vertex coupled-hexagon anchoring at degree 3 and pushing the refutation boundary to **degree `>= 4`** or non-local algebraic closure.
   - **Derived-Equation Anatomy, Virtual-Edge `C_4` Feedback & Unanchored `Brinkmann PC_4` (`src/g64_virtual_edge_and_pc4_lab.py` -> `results/g64_virtual_edge_and_pc4_lab.json`, `58.42 s`):**
     - **G64 `PC_3` Derived `deg <= 2` Anatomy (`31` `theta(3,3,3)` orbits):** `PC_3` derives **`0` new virtual edges** and **`0` forced single-vertex colours**, so augmenting `G64` for `GF(2) C_4` parity yields `0 / 31` refutations (`0 / 31` false UNSAT). **HOWEVER**, `PC_3` derives up to **`6` degree-1 `GF(3)` affine reflection equations** per orbit (e.g., orbit `01112020`: `z36 + z40 = 0`, `z24 + z48 = 0`, `z52 + z60 = 0`, `1 + z5 + z47 = 0`, `1 + z12 + z59 = 0`, `2*z12 + z37 = 0` — exact opposite-sign `GF(3)` reflections invisible to `C_4` parity!).
     - **Brinkmann Unanchored `Dynamic PC_4` (25 s / 2.5M NNZ cap):** Hit **`TIMEOUT`** at `33.24 s` (`rank = 7,832`, `377` degree falls, `3` rounds, `106,296` pivot NNZ), quantitatively proving that anchored `C_5 + PC_3` (`5/5` refuted in `< 1 s`, `2,489` steps) outperforms raw unanchored `PC_4` by **`> 30x` in runtime** and **`> 10x` in rank**.
   - **Iterative `GF(3)` Linear-Reflection Variable Elimination + `PC_3` (`src/g64_linear_elim_pc3_lab.py` -> `results/g64_linear_elim_pc3_lab.json`, `40.59 s`):**
     - Explicitly substituted every soundly derived `deg 1` `GF(3)` affine reflection (`z_b = a*z_a + c mod 3`) directly into `G64`'s raw edge axioms and re-ran `PC_3` to fixed point across all `31` `theta(3,3,3)` orbits.
     - **Result:** Eliminated up to **`6` variables** (`56 -> 50` free vars), then reached a clean fixed point at **outer round 2** with **`0 / 31` refuted -> `GLOBAL = UNKNOWN`** (`0 / 31` false UNSAT on `G64 - (0,24)`). This closes the entire degree-3 + linear-elimination + `C_4`/`C_6` hierarchy on Rampone `G64`, pinpointing the true algebraic refutation threshold at **degree `>= 4`** or a genuinely non-local invariant.
   - **Single-Orbit Head-to-Head: Failed-Literal `PC_3` (Option 1) & Selective `PC_4` (Option 2) (`src/g64_option1_option2_single_orbit_lab.py` -> `results/g64_option1_option2_single_orbit_lab.json`, `62.44 s`):**
     - **Anchor:** `theta(3,3,3)` `H = [0, 2, 15, 27, 34, 44, 49, 54]`, SAT-extending canonical orbit `01100220` (independently verified to extend to a concrete valid 3-colouring of `G64 - (0,24)`).
     - **Option 1 (Failed-Literal `PC_3` on top 6 free vertices `[5, 7, 12, 13, 22, 23]`, `5 s` cap per branch):** `0` non-trivial branches refuted (`0` orbits certified; `0` false UNSAT on SAT control). All `UNSAT` branches were direct 1-hop conflicts with `H`. **Key hotspot:** on `u=5 (c=2)` and `u=13 (c=1)`, SAT `G64 - (0,24)` finished cleanly as `UNKNOWN` in `< 5 s`, whereas UNSAT `G64` hit **`TIMEOUT` (`5 s`)** due to heavy extra `PC_3` degree-fall cascades.
     - **Option 2 (Selective `PC_4` promoting `PC_3` fall rows):** Both `G64` (`rank 11,398`, `0.48 s`) and `G64 - (0,24)` (`rank 11,064`, `0.445 s`) returned **`UNKNOWN`** with **`0` `pc4_falls`** — proving that promoting only `deg <= 2` fall rows by 1 variable stays inside `deg <= 3` (already saturated by `PC_3`); genuine degree-4 entry requires multiplying **degree-3 basis rows** into degree 4.
    - **Guided `PC_3` Timeout Resolution & Equal-Product Genuine `PC_4` (`src/g64_guided_pc3_and_equal_pc4_lab.py` -> `results/g64_guided_pc3_and_equal_pc4_lab.json`, `130.26 s`):**
      - **Part A (`25 s` cap on the two `5 s` timeout branches from `4764380`):**
        - `u=5, c=2` (SAT witness colour): `G64 - (0,24)` closes cleanly to `UNKNOWN` in **`2.03 s`** (`rank=15,715`, `130` falls), while UNSAT `G64` generates **`253` degree falls** (`rank=19,191`, `+3,476` higher) and hits **`TIMEOUT`** at `28.34 s` (no contradiction yet).
        - `u=13, c=1`: `G64 - (0,24)` closes cleanly to `UNKNOWN` in **`2.80 s`** (`rank=16,814`, `160` falls), while UNSAT `G64` generates **`234` degree falls** (`rank=18,559`, `+1,745` higher) and hits **`TIMEOUT`** at `41.32 s`.
      - **Part B1 (Exact Equal-Product Genuine `PC_4` on Base Orbit `01100220`, `15,000` genuine `deg=4` products each):**
        - Fixed `4764380`'s bug by seeding genuine cubic (`deg=3`) basis rows touching `u=5`, `u=13`, and `PC_3` fall variables, and enforcing the **exact same `15,000` genuine degree-4 product budget** on both graphs (`equal_candidates_verified = True`).
        - **G64:** `15,000` deg-4 candidates -> `13,545` deg-4 pivots, **`106` genuine `pc4_falls` (`12` falling to `deg <= 2`)**, rank `11,398 -> 25,049 (+13,651)` in `2.02 s` (`UNKNOWN_BUDGET_REACHED`).
        - **SAT Control `G64 - (0,24)`:** `15,000` deg-4 candidates -> `13,394` deg-4 pivots, **`88` genuine `pc4_falls` (`10` falling to `deg <= 2`)**, rank `11,064 -> 24,546 (+13,482)` in `2.13 s` (`UNKNOWN_BUDGET_REACHED`).
        - Clean apples-to-apples comparison: at equal product count (`15,000`), `G64` produces **`+18` more genuine degree-4 falls (`106` vs `88`)** and **`+169` more new rank**, with neither graph reaching `1 = 0` within `15,000` products.
      - **Part B2 (Guided Branch `u=5:c=2`, `10,000` deg-4 product budget, `45 s` total cap):** `G64` spent `25+ s` in `PC_3` (`pc3_r=19,189`), still generated **`75` deg-4 falls (`15` falling to `deg <= 2`)** in only `3,072` deg-4 products before hitting `TIMEOUT` (`48.88 s`), while SAT control completed all `10,000` products in `2.47 s` (`104` falls, `12` to `deg <= 2`, `UNKNOWN_BUDGET_REACHED`).
2. **WormCipher V2 / V3 Read-Only Cryptographic & Test-Vector Audit (`src/audit_worm_cipher_v2_v3_readonly.py`):**
   - Inspected isolated AOOSTAR candidate `worm_cipher_v3.py` (`V80`) strictly read-only using synthetic test passphrases (zero live keys, zero production edits).
   - **`15 / 15` PASS (`2.34 s`):** verifies exact integer femtoradian golden-angle phase (`< 1e-9 rad` error), empty/short/150KB multi-chunk round-trip, genuine `rounds` mixing (`rounds=1` vs `rounds=7`), V78 AD/CT boundary-shift attack fixed via 64-bit length-framed HMAC-SHA256, 1-bit ciphertext/header/tag/AD/passphrase/truncation tamper rejection, and legacy `WORMC2` backward decryption.
   - Outputs: `WORMCIPHER_V2_V3_AUDIT_REPORT.md` & `WORMCIPHER_V2_V3_TEST_VECTORS.json` (with honest cryptographic scope vs `AES-256-GCM`, `ChaCha20-Poly1305`, `ML-KEM`, `ML-DSA`).


---

## 9. Option 3 Parallel Verification — Track A (Ophiuchus Proof Identity) & Track B (Xova Minimum-Information Study) (`2026-12-17`)

### Track A — Mathematical Fingerprint vs Execution Receipt (`src/track_a_math_fingerprint_vs_receipt.py` -> `results/track_a_math_fingerprint_vs_receipt.json`)
- **Boundary:** Strictly offline on Nitro; **0** of the 6 historical proof files in `proof_store/objects/` modified (verified by pre/post SHA-256); historical `proof_id` values untouched.
- **Independent Reproduction via `src/verify_proof_dag.py` (`sha256=1496379bc953e3da...`):**
  - Original proofs replayed (`VALID_REFUTATION`): **6/6**
  - Timing perturbations preserving mathematical fingerprint: **12/12**
  - Proof-content mutations detected: **6/6**
  - Graph-input mutations detected: **6/6**
  - Distinct mathematical fingerprints recovered: **4**
    - Grötzsch (`4c8fd0e87abf6ee0...`): `6675eb3c...json` & `b98d1b3a...json` (differed only in `solve_s`)
    - Brinkmann (`54ec479bba58bde5...`): `24443f53...json` & `a12b971c...json` (differed only in branch `solve_s`)
    - `SG(10,4)` (`a4f22a6db6b92c91...`): `a4f22a6d...json`
    - `SG(12,5)` (`07a828cfc890ec66...`): `07a828cf...json`
- **Unresolved Boundary Preserved:** `G64` remains unresolved by all tested polynomial-calculus runs (`PC_3` fixed-point `31/31 UNKNOWN`; equal-product `PC_4` budget-capped).

### Track B — Xova 5-Axis Minimum-Information Study (`results/track_b_xova_min_info_study.json`, strictly read-only on AOOSTAR, zero production edits)
| Axis | Mathematical Measurement | Retrieval / Decision Result | What Must Survive vs What Can Be Discarded |
|---|---|---|---|
| **1. Equivalent meaning, different vocab (A vs B)** | `A`: `S=0.900999, A_flow=0.214227` · `B`: `S=0.703049, A_flow=0.497131` | `same_q1_retrieved=false` (different docs) | **Lost currently:** lexical tokens differ completely; no vocabulary-invariant relational class maps A & B together. |
| **2. Reversed relation, same vocab (A vs C)** | `S=0.900999` identical · `A_flow` separated (`0.214227` vs `1.091420`) | `same_q1_retrieved=true` (same doc) | **Must survive:** signed `A_flow` beyond integer `net_cov` tie-breaks without `max(0, A_flow)` clamping. |
| **3. Distinct histories, same observation (`V338` `n=8`)** | `14` distinct future states, `min_bits_exact=3.8074`, `rank=12` over `GF(2), GF(3), Q` | Independently verified via `v338.self_test()` | **Must survive:** future-state equivalence class / Hankel rank (cannot collapse to initial count `10`). |
| **4. Identical knowledge, different executions** | Same subject fingerprint identical (`true`); different subject separated (`true`) | Verified via `compute_tool_fingerprint()` | **Can discard:** timestamp, run ID, runtime duration; **must retain:** `(input_hash, engine_version, scope, subject_goal_id, target_agent, target_time_window)`. |
| **5. Balanced zero conflicting evidence** | `(0,0)` `inf` · `(1,1)` `2.529544` · `(3,3)` `1.460433` · `(30,30)` `0.461830` · `(300,300)` `0.146043` | All 5 have `D=0`, `ucb_mean=0.0`; `S` grows `0->600`, `live_weight_probe` `0.0->3.0` | **Must survive:** `(P, N, S=P+N, zero_reason)` alongside `D=P-N` without artificial clamps. |


---

## 10. Balanced-Zero Crossover, `601` Provenance & V274 A/C Selection Dependency (`2026-12-17`)
- **Artifact:** `src/track_b_crossover_and_ac_analysis.py` -> `results/track_b_crossover_and_ac_analysis.json` (zero equation changes, zero invented coefficients).
- **Exact Provenance of `601`:** `601 = T + 1` came from the fixed test horizon `T = 600` (`total_trials_across_actions=600`) passed in Track B so all 5 rows shared the horizon of `(300,300)` (`S=600`). In live `xova_conflict_nogood_gate.py`, `T` is computed dynamically as `max(all_actor_trials, n_trials)` from `hidden_zero_gate_telemetry.jsonl`.
- **Opposing Behaviour at Balanced Zero (`D = P - N = 0`, `S = 2k`):**
  - Exploration radius `R(S, T) = sqrt(2 * ln(T + 1) / S)` decreases as `O(S^(-1/2))`.
  - Asymmetric reweighting sensitivity `Delta(S, eps) = (1 + eps)P - N = (eps / 2) * S` increases linearly as `O(S)`.
  - Exact crossover `R = Delta`: `S*(T, eps) = (8 * ln(T + 1) / eps^2)^(1/3)`. At `T = 600, eps = 0.01`, **`S* = 79.9941`** (`k* = 39.9971`, right between `(30,30)` and `(300,300)`).
- **Why A (`A_flow=+0.214227`) and C (`A_flow=+1.091420`) Selected the Same `Q1`:**
  1. Both `A_flow` values were strictly positive, so `max(0.0, A_flow)` clamping was NOT the cause.
  2. `Zero Infinity and Persistence.docx` was the only candidate with `net_cov = 3` (all others `<= 2`), so integer `net_cov` overrode `sa_term` even on Statement A where rank #2 had higher `A_flow` (`0.463255`) and higher `sa_term` (`1.118396 > 1.115226`).
  3. The word `"different"` was dropped as a stopword from both bases before V274 ran; only swapping `"identical"` and `"observations"` shifted `A_flow`.
