# Projex X — Ophiuchus (`P vs NP` Mathematical Frontier)

> **Author:** Adam Snellman (`wizardaax`) | **Started:** 2026-12-16 AEST
> **Design Law:** Python 3.10+ standard library only. Zero cloud, zero LLMs, zero external dependencies, self-verifying SHA-256 checksums, independent exact oracles on every experiment.
> **Strict Neutrality:** This repository does **not** assume `P = NP` or `P != NP`. Every positive speedup, lower bound, and deliberate counterexample is preserved as reproducible mathematical evidence.

---

## Primary Objective

Determine the **minimum mathematical information** required to decide arbitrary graph 3-colourability, and map the exact boundary between:
- What compresses structurally (`odd_core` non-bipartite block reduction, dual bit-indexed antitone nogoods, `±1` lattice/ring cancellation), and
- What resists compression across every transformation (bridge interactions, disjoint-partition exact-cache zero-hit barrier, `2^w` Kronecker separator/Hankel rank across `GF(2)`, `GF(3)`, and `Q`).

---

## Repository Layout

- `original/` — Untouched baseline archive (`odd_core.py`, `Projex_X_futures.py`, `results.json`, `README.md`, `SHA256SUMS`). **Never modified.**
- `src/` — Self-contained stdlib Python continuation scripts:
  - `verify_original.py` — Verifies `original/SHA256SUMS` and exact JSON match against `results/odd_core_rerun.json`.
  - `futures_projected_solver.py` — Generalized `(I, F)` futures solver with `F & odd_core(G)` projected refutation cache, verified `Aut(G)` symmetry, independent DSATUR exact cross-checker, positive/negative witness verification, and naive bridge-dropping counterexample.
  - `indexed_nogood_solver.py` — Dual bit-indexed antitone nogood engine (`ng_index[v]` + bit-parallel backward subsumption + non-chronological backjumping, zero automorphisms required).
  - `sg16_7_scaling_and_hybrid.py` — Hybrid `bitNG + Aut(G)` orbit-cut scaling benchmark (`SG(10,4)` through `SG(16,7)` at `n = 64`).
  - `rank_and_counterexample_lab.py` — Exact Myhill-Nerode / Hankel feasibility matrix `H[F_L, F_R]` rank analyzer across `GF(2)`, `GF(3)`, and `Q`, verifying the `2^w` Kronecker lower bound on bridged triangles.
  - `algebra_switching_rank_search.py` — Systematic search over `2,318` graphs (`n = 4..10`) for `GF(2) < Q`, `GF(3) < Q`, and `Q < Boolean` Hankel separations.
  - `dissect_rank_and_char_search.py` — Exact rational left-nullspace dissection of the `n = 8` witness (`14` Boolean states -> `rank 12` via `±1` 4-term identities) + extended `n = 10..12` characteristic search.
  - `superset_nogood_experiment.py` — Initial linear-scan conflict-support nogood prototype (preserved for honest wall-clock vs node-count comparison).
- `results/` — Raw JSON and text outputs from every executed benchmark.
- `docs/` — Durable continuation record (`CONTINUATION_RECORD_2026_12_16.md`) with full derivations, theorems, raw measurements, counterexamples, and open proof obligations.
- `SHA256SUMS` — Root SHA-256 manifest of all tracked repository files.

---

## Verified Key Results (2026-12-16)

1. **Original Reproduction (`4/4` SHA-256 match):** `odd_core.py` matches `results.json` identically across all `n = 1..6` (`2,097,152` cases at `n = 6`, `0` mismatches); `Projex_X_futures.py` passes all 6 independent MIS coverage checks (`4, 8, 24, 132, 1484, 23720`).
2. **Disjoint Partition Theorem:** Exact-key `F` and `F & odd_core(G)` refutation caches mathematically yield **`0` cross-branch hits** under odd-cycle disjoint-partition branching (verified across `24/24` benchmarks).
3. **Dual Bit-Indexed Antitone Nogoods:** Breaks the zero-hit barrier without automorphisms — reducing `SG(14, 6)` (`n = 49`) from `152,537` nodes to **`16,216` nodes (`-89.37%`, `0.5862s`, `3.58x` wall speedup)** without symmetry, and **`8,384` nodes (`-94.50%`, `0.3748s`)** with verified orbit cuts (`25.6x` faster than unindexed baseline). Exponential scaling still persists at `SG(16, 7)` (`n = 64`).
4. **Exact `2^w` Separator Rank Barrier Across Every Field:** Planar max-degree-3 bridged triangle pairs `G_w` (`n = 6w`, `core = V`) have `det([[1,1],[1,0]]) = -1 != 0` over every field (`GF(2)`, `GF(3)`, `Q`, `R`, `C`), forcing `rank(H_w) = 2^w` and `2^w + 1` exact future states.
5. **Linear-vs-Boolean Separation (`n = 8` Witness):** Across `1,411` nontrivial cuts (`n = 4..12`), `0` showed a prime-characteristic drop (`GF(2) < Q` or `GF(3) < Q`), while `16` showed `rank_Q < nonzero_states` starting at `n = 8` (`14 -> 12` via exact `±1` 4-term identities `row_0 + row_9 = row_4 + row_6` and `row_2 + row_12 = row_8 + row_11`).

---

## Quick Start

```bash
python src/verify_original.py
python original/odd_core.py
python src/indexed_nogood_solver.py
python src/rank_and_counterexample_lab.py
```
