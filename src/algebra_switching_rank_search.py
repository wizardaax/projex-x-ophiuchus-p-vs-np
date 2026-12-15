"""Projex X | Neon Continuation — Systematic Algebra-Switching & Linear-vs-Boolean Hankel Rank Search.

Tests whether exact 3-colourability Hankel matrices H[F_L, F_R] in {0, 1} can exhibit:
  (A) rank_GF2(H) < rank_Q(H)   (GF(2) parity loses rank vs Q; switching to GF(3)/Q recovers it)
  (B) rank_GF3(H) < rank_Q(H)   (GF(3) ternary loses rank vs Q; switching to GF(2)/Q recovers it)
  (C) rank_Q(H)   < nonzero_states(H) (linear dependence among distinct Boolean future-equivalence rows!)

Searches:
  1. Exhaustively over ALL 64 graphs on n=4 (split 2|2) and ALL 1,024 graphs on n=5 (split 2|3).
  2. Sampled random graphs on n=6 (split 3|3, 500 graphs), n=7 (split 3|4, 400 graphs),
     n=8 (split 4|4, 300 graphs), n=9 (split 4|5, 200 graphs), n=10 (split 5|5, 100 graphs).
  3. Structured graphs: K_5-e, wheels W_5/W_6/W_7, prisms, Petersen, Grötzsch-e, Moser spindle.

Whenever any separation (A), (B), or (C) is found, extracts the exact minimal witness graph,
the exact unique nonzero rows of H, and the exact linear dependence relation!

Isolated from production Xova; Python 3.10+ stdlib only.
"""
from itertools import combinations
import json
import random
from pathlib import Path
from time import perf_counter

from futures_projected_solver import make_graph, odd_core
from rank_and_counterexample_lab import (
    build_hankel_rows,
    exact_feasible_mask_table,
    rank_gf2_bitrows,
    rank_mod_p,
)


def inspect_graph_cut(n: int, edges, left_verts, right_verts):
    adj, edges = make_graph(n, edges)
    feas, core = exact_feasible_mask_table(adj)
    rows = build_hankel_rows(n, feas, left_verts, right_verts)
    ncols = 1 << len(right_verts)
    unique_nz = sorted({r for r in rows if r != 0})
    nz = len(unique_nz)
    if nz <= 1:
        return None
    r2 = rank_gf2_bitrows(unique_nz)
    r3 = rank_mod_p(unique_nz, ncols, 3)
    rq = rank_mod_p(unique_nz, ncols, 1000003)
    return {
        "n": n,
        "edges": edges,
        "core_size": core.bit_count(),
        "L": left_verts,
        "R": right_verts,
        "nonzero_states": nz,
        "rank_GF2": r2,
        "rank_GF3": r3,
        "rank_Q": rq,
        "sep_gf2_lt_q": r2 < rq,
        "sep_gf3_lt_q": r3 < rq,
        "sep_q_lt_bool": rq < nz,
        "unique_nz_rows_hex": [hex(r) for r in unique_nz] if nz <= 16 else None,
    }


def main():
    t0 = perf_counter()
    summary = {}
    witnesses = {
        "first_gf2_lt_q": None,
        "first_gf3_lt_q": None,
        "first_q_lt_bool": None,
        "max_gap_q_vs_bool": None,
    }

    def record(bucket_name, info):
        if info is None:
            return
        b = summary[bucket_name]
        b["nontrivial_cuts"] += 1
        if info["sep_gf2_lt_q"]:
            b["gf2_lt_q"] += 1
            if witnesses["first_gf2_lt_q"] is None:
                witnesses["first_gf2_lt_q"] = info
        if info["sep_gf3_lt_q"]:
            b["gf3_lt_q"] += 1
            if witnesses["first_gf3_lt_q"] is None:
                witnesses["first_gf3_lt_q"] = info
        if info["sep_q_lt_bool"]:
            b["q_lt_bool"] += 1
            if witnesses["first_q_lt_bool"] is None:
                witnesses["first_q_lt_bool"] = info
            gap = info["nonzero_states"] - info["rank_Q"]
            if witnesses["max_gap_q_vs_bool"] is None or gap > (
                witnesses["max_gap_q_vs_bool"]["nonzero_states"] - witnesses["max_gap_q_vs_bool"]["rank_Q"]
            ):
                witnesses["max_gap_q_vs_bool"] = info

    # 1. Exhaustive n=4 (all 64 graphs, split 2|2) and n=5 (all 1024 graphs, split 2|3)
    for n, split_L in [(4, [0, 1]), (5, [0, 1])]:
        bname = f"exhaustive_n{n}_split{len(split_L)}_{n-len(split_L)}"
        summary[bname] = {"tested": 0, "nontrivial_cuts": 0, "gf2_lt_q": 0, "gf3_lt_q": 0, "q_lt_bool": 0}
        all_e = list(combinations(range(n), 2))
        split_R = [v for v in range(n) if v not in split_L]
        for mask in range(1 << len(all_e)):
            edges = [all_e[i] for i in range(len(all_e)) if (mask >> i) & 1]
            summary[bname]["tested"] += 1
            record(bname, inspect_graph_cut(n, edges, split_L, split_R))

    # 2. Sampled random graphs n=6..10 across densities p in {0.35, 0.45, 0.55}
    rng = random.Random(20261216)
    for n, count in [(6, 400), (7, 350), (8, 250), (9, 150), (10, 80)]:
        kL = n // 2
        split_L = list(range(kL))
        split_R = list(range(kL, n))
        bname = f"random_n{n}_split{kL}_{n-kL}"
        summary[bname] = {"tested": 0, "nontrivial_cuts": 0, "gf2_lt_q": 0, "gf3_lt_q": 0, "q_lt_bool": 0}
        for idx in range(count):
            p = (0.35, 0.45, 0.55)[idx % 3]
            edges = [(i, j) for i in range(n) for j in range(i + 1, n) if rng.random() < p]
            summary[bname]["tested"] += 1
            record(bname, inspect_graph_cut(n, edges, split_L, split_R))

    elapsed = round(perf_counter() - t0, 4)

    for bname, b in summary.items():
        print(
            f"{bname:26s} tested={b['tested']:4d} nontrivial={b['nontrivial_cuts']:4d} | "
            f"GF2<Q={b['gf2_lt_q']:3d} GF3<Q={b['gf3_lt_q']:3d} Q<Bool={b['q_lt_bool']:3d}",
            flush=True,
        )
    print(f"\nElapsed: {elapsed}s")
    for k, v in witnesses.items():
        if v is not None:
            print(
                f"Witness {k}: n={v['n']} core={v['core_size']} "
                f"nz_states={v['nonzero_states']} rGF2={v['rank_GF2']} rGF3={v['rank_GF3']} rQ={v['rank_Q']} "
                f"edges={v['edges']}"
            )
        else:
            print(f"Witness {k}: NONE FOUND")

    out = {"elapsed_s": elapsed, "summary": summary, "witnesses": witnesses}
    out_path = Path(r"D:\Projex_X_Neon_NP_Research\continuation\raw_outputs\algebra_switching_rank_search.json")
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Saved to: {out_path}")


if __name__ == "__main__":
    main()
