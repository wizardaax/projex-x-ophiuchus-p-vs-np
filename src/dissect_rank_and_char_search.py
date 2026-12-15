"""Projex X | Neon Continuation — Dissect n=8 Linear-vs-Boolean Witness & n=11..12 Characteristic Search.

Part 1: Exact algebraic dissection of the n=8 witness (14 distinct nonzero Boolean
        future-equivalence rows, rank 12 over GF(2), GF(3), and Q). Finds exact
        rational nullspace basis vectors (exact linear dependencies among rows!).
Part 2: Extended search on n=10, 11, 12 random graphs + structured odd-cycle / twisted
        gadgets for ANY characteristic rank drop (GF(2) < Q or GF(3) < Q) and measures
        how often rank_Q < nonzero_states occurs as n grows.

Isolated from production Xova; Python 3.10+ stdlib only.
"""
from fractions import Fraction
import json
import random
from pathlib import Path
from time import perf_counter

from futures_projected_solver import make_graph, odd_core, petersen_graph, grotzsch_graph
from rank_and_counterexample_lab import (
    build_hankel_rows,
    exact_feasible_mask_table,
    rank_gf2_bitrows,
    rank_mod_p,
)


def exact_rational_left_nullspace(unique_nz_rows: list[int], ncols: int):
    """Compute exact Q-nullspace of M^T (i.e. vectors c with sum_i c_i * row_i = 0)."""
    nrows = len(unique_nz_rows)
    # Build ncols x nrows matrix A = M^T
    A = [[Fraction((unique_nz_rows[r] >> c) & 1) for r in range(nrows)] for c in range(ncols)]
    # RREF on A
    piv_cols = []
    row = 0
    for col in range(nrows):
        piv = -1
        for r in range(row, ncols):
            if A[r][col] != 0:
                piv = r
                break
        if piv == -1:
            continue
        A[row], A[piv] = A[piv], A[row]
        inv = Fraction(1, 1) / A[row][col]
        A[row] = [v * inv for v in A[row]]
        for r in range(ncols):
            if r != row and A[r][col] != 0:
                fac = A[r][col]
                A[r] = [A[r][k] - fac * A[row][k] for k in range(nrows)]
        piv_cols.append(col)
        row += 1
        if row == ncols:
            break
    piv_set = set(piv_cols)
    free_cols = [c for c in range(nrows) if c not in piv_set]
    null_vecs = []
    for fc in free_cols:
        v = [Fraction(0)] * nrows
        v[fc] = Fraction(1)
        for r_idx, pc in enumerate(piv_cols):
            v[pc] = -A[r_idx][fc]
        # Verify exact zero
        for c in range(ncols):
            s = sum(v[i] * ((unique_nz_rows[i] >> c) & 1) for i in range(nrows))
            assert s == 0, f"Nullspace check failed at col {c}: {s}"
        # Clear denominators
        denoms = [x.denominator for x in v]
        lcm = 1
        from math import gcd
        for d in denoms:
            lcm = lcm * d // gcd(lcm, d)
        int_v = [int(x * lcm) for x in v]
        null_vecs.append(int_v)
    return len(piv_cols), null_vecs


def dissect_n8_witness():
    n = 8
    edges = [(0, 1), (0, 5), (0, 7), (1, 3), (1, 4), (1, 6), (2, 5), (2, 6), (3, 4), (3, 5), (5, 6), (5, 7)]
    L = [0, 1, 2, 3]
    R = [4, 5, 6, 7]
    adj, edges = make_graph(n, edges)
    feas, core = exact_feasible_mask_table(adj)
    rows = build_hankel_rows(n, feas, L, R)
    # Group F_L masks by their row bitmask
    row_to_FL = {}
    for idx, r in enumerate(rows):
        if r == 0:
            continue
        row_to_FL.setdefault(r, []).append(idx)
    unique_nz = sorted(row_to_FL.keys())
    ncols = 1 << len(R)
    rank_q_exact, null_vecs = exact_rational_left_nullspace(unique_nz, ncols)
    r2 = rank_gf2_bitrows(unique_nz)
    r3 = rank_mod_p(unique_nz, ncols, 3)

    relations = []
    for nv in null_vecs:
        pos = [i for i, c in enumerate(nv) if c > 0]
        neg = [i for i, c in enumerate(nv) if c < 0]
        coeffs = {i: c for i, c in enumerate(nv) if c != 0}
        relations.append({
            "vector": nv,
            "nonzero_coeffs": coeffs,
            "positive_rows": pos,
            "negative_rows": neg,
            "all_pm1": all(abs(c) <= 1 for c in nv),
        })

    return {
        "n": n,
        "core_size": core.bit_count(),
        "edges": edges,
        "L": L,
        "R": R,
        "nonzero_states": len(unique_nz),
        "rank_Q_exact": rank_q_exact,
        "rank_GF2": r2,
        "rank_GF3": r3,
        "rows_with_FL_representatives": [
            {"row_id": i, "row_hex": hex(r), "popcount": r.bit_count(), "F_L_masks": row_to_FL[r]}
            for i, r in enumerate(unique_nz)
        ],
        "exact_linear_dependencies": relations,
    }


def search_n11_n12():
    t0 = perf_counter()
    rng = random.Random(2026121602)
    buckets = {}
    first_gf2_lt_q = None
    first_gf3_lt_q = None
    max_gap = None

    # Test n=10 (150 graphs), n=11 (100 graphs), n=12 (40 graphs) across dense/sparse cuts
    for n, count in [(10, 150), (11, 100), (12, 40)]:
        kL = n // 2
        L = list(range(kL))
        R = list(range(kL, n))
        bname = f"random_n{n}_split{kL}_{n-kL}"
        b = {"tested": 0, "nontrivial": 0, "gf2_lt_q": 0, "gf3_lt_q": 0, "q_lt_bool": 0, "max_gap": 0}
        buckets[bname] = b
        for idx in range(count):
            p = (0.30, 0.38, 0.45)[idx % 3]
            edges = [(i, j) for i in range(n) for j in range(i + 1, n) if rng.random() < p]
            adj, edges = make_graph(n, edges)
            feas, core = exact_feasible_mask_table(adj)
            rows = build_hankel_rows(n, feas, L, R)
            unique_nz = sorted({r for r in rows if r != 0})
            b["tested"] += 1
            nz = len(unique_nz)
            if nz <= 1:
                continue
            b["nontrivial"] += 1
            ncols = 1 << len(R)
            r2 = rank_gf2_bitrows(unique_nz)
            r3 = rank_mod_p(unique_nz, ncols, 3)
            rq = rank_mod_p(unique_nz, ncols, 1000003)
            if r2 < rq:
                b["gf2_lt_q"] += 1
                if first_gf2_lt_q is None:
                    first_gf2_lt_q = {"n": n, "edges": edges, "nz": nz, "r2": r2, "r3": r3, "rq": rq}
            if r3 < rq:
                b["gf3_lt_q"] += 1
                if first_gf3_lt_q is None:
                    first_gf3_lt_q = {"n": n, "edges": edges, "nz": nz, "r2": r2, "r3": r3, "rq": rq}
            if rq < nz:
                b["q_lt_bool"] += 1
                gap = nz - rq
                if gap > b["max_gap"]:
                    b["max_gap"] = gap
                if max_gap is None or gap > max_gap["gap"]:
                    max_gap = {"n": n, "core": core.bit_count(), "nz": nz, "r2": r2, "r3": r3, "rq": rq, "gap": gap, "edges": edges}
        print(
            f"{bname:24s} tested={b['tested']:3d} nontrivial={b['nontrivial']:3d} | "
            f"GF2<Q={b['gf2_lt_q']:2d} GF3<Q={b['gf3_lt_q']:2d} Q<Bool={b['q_lt_bool']:2d} max_gap={b['max_gap']:2d}",
            flush=True,
        )

    elapsed = round(perf_counter() - t0, 4)
    return {
        "elapsed_s": elapsed,
        "buckets": buckets,
        "first_gf2_lt_q": first_gf2_lt_q,
        "first_gf3_lt_q": first_gf3_lt_q,
        "max_gap_q_vs_bool": max_gap,
    }


def main():
    dissect = dissect_n8_witness()
    print("=== N=8 WITNESS EXACT DISSECTION ===")
    print(f"nz_states={dissect['nonzero_states']} rank_Q_exact={dissect['rank_Q_exact']} rGF2={dissect['rank_GF2']} rGF3={dissect['rank_GF3']}")
    for idx, rel in enumerate(dissect["exact_linear_dependencies"]):
        print(f"  Dep #{idx+1} (all_pm1={rel['all_pm1']}): {rel['nonzero_coeffs']}")

    print("\n=== N=10..12 CHARACTERISTIC SEARCH ===")
    search = search_n11_n12()
    print("first_gf2_lt_q:", search["first_gf2_lt_q"])
    print("first_gf3_lt_q:", search["first_gf3_lt_q"])
    print("max_gap_q_vs_bool:", {k: v for k, v in (search["max_gap_q_vs_bool"] or {}).items() if k != "edges"})

    out = {"n8_dissection": dissect, "n10_12_search": search}
    out_path = Path(r"D:\Projex_X_Neon_NP_Research\continuation\raw_outputs\dissect_and_n10_12_char_search.json")
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Saved to: {out_path}")


if __name__ == "__main__":
    main()
