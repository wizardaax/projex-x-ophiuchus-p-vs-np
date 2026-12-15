"""
Projex X Ophiuchus — Full-Matrix C4 Nullity Theorem, SG(10,4) Replay & P3-Only Indispensability Lab
==================================================================================================
1. Computes the FULL GF(2) C4-parity coefficient matrix A (WITHOUT early termination at 0=1)
   across SG(4,1)..SG(22,10) and bipartite/non-bipartite controls.
   Tests the exact algebraic explanation of nullity == n:
     - Cut space Im(B^T) has dim = n - c and lies in ker(A).
     - All-ones vector 1^m lies in ker(A) (every C4 has 4 = 0 mod 2 edges).
     - 1^m is in Im(B^T) IF AND ONLY IF G is bipartite.
     - Therefore, for ANY connected non-bipartite graph, dim(ker(A)) >= (n - 1) + 1 = n.
     - When dim(ker(A)) == n exactly, C4s span the entire even-cycle subspace of H_1(G; GF(2)),
       leaving ONLY the cut space plus the global colour-inversion vector 1^m.
2. Restores SG(10,4) C5 certificate replay with verify_cert=True.
3. Hunts for a P3-FIXPOINT-only witness (P3=UNSAT, C4=UNKNOWN, C5=UNKNOWN, and checks P2).
"""
from __future__ import annotations

import json
import random
import sys
import time
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from futures_projected_solver import (
    grotzsch_graph,
    independent_dsatur_3colour,
    make_graph,
    mycielski_m5,
    schrijver_graph,
)
from global_c4_parity_lab import (
    c4_gf2_parity_test,
    canonical_brinkmann_girth5,
    enumerate_simple_c4,
)
from p2_fixpoint_counterexample_hunt import p2_fixpoint
from p3_fixpoint_and_mycielski_hierarchy import p3_fixpoint
from c5_pentagon_propagation_lab import c5_anchored_test


def is_bipartite(adj: list[int]) -> tuple[bool, int]:
    """Return (bipartite, connected_components)."""
    n = len(adj)
    col = [-1] * n
    comps = 0
    bip = True
    for s in range(n):
        if col[s] != -1:
            continue
        comps += 1
        col[s] = 0
        q = deque([s])
        while q:
            u = q.popleft()
            m = adj[u]
            while m:
                lsb = m & -m
                v = lsb.bit_length() - 1
                m ^= lsb
                if col[v] == -1:
                    col[v] = 1 - col[u]
                    q.append(v)
                elif col[v] == col[u]:
                    bip = False
    return bip, comps


def gf2_rank(rows: list[int]) -> int:
    basis: dict[int, int] = {}
    for r in rows:
        x = r
        while x:
            piv = x.bit_length() - 1
            if piv in basis:
                x ^= basis[piv]
            else:
                basis[piv] = x
                break
    return len(basis)


def gf2_in_span(vec: int, basis_rows: list[int]) -> bool:
    basis: dict[int, int] = {}
    for r in basis_rows:
        x = r
        while x:
            piv = x.bit_length() - 1
            if piv in basis:
                x ^= basis[piv]
            else:
                basis[piv] = x
                break
    x = vec
    while x:
        piv = x.bit_length() - 1
        if piv in basis:
            x ^= basis[piv]
        else:
            return False
    return True


def full_c4_nullity_analysis(name: str, adj: list[int]) -> dict:
    t0 = time.perf_counter()
    n = len(adj)
    edges = []
    edge_idx = {}
    for u in range(n):
        m = adj[u]
        while m:
            lsb = m & -m
            v = lsb.bit_length() - 1
            m ^= lsb
            if u < v:
                edge_idx[(u, v)] = len(edges)
                edges.append((u, v))
    m_edges = len(edges)
    bip, comps = is_bipartite(adj)
    cut_dim = n - comps

    # Vertex cut space rows (one per vertex u: bitmask of incident edges)
    cut_rows = []
    for u in range(n):
        row = 0
        nb = adj[u]
        while nb:
            lsb = nb & -nb
            v = lsb.bit_length() - 1
            nb ^= lsb
            a, b = (u, v) if u < v else (v, u)
            row |= 1 << edge_idx[(a, b)]
        cut_rows.append(row)
    actual_cut_rank = gf2_rank(cut_rows)
    all_ones = (1 << m_edges) - 1
    ones_in_cut_space = gf2_in_span(all_ones, cut_rows)

    # Enumerate all simple C4s and build FULL coefficient matrix A and augmented [A | b]
    c4s = enumerate_simple_c4(adj)
    rows_A = []
    rows_Ab = []
    for cyc in c4s:
        mask = 0
        desc = 0
        for i in range(4):
            u = cyc[i]
            v = cyc[(i + 1) % 4]
            if u < v:
                idx = edge_idx[(u, v)]
            else:
                idx = edge_idx[(v, u)]
                desc ^= 1
            mask ^= 1 << idx
        rows_A.append(mask)
        rows_Ab.append(mask | (desc << m_edges))

    rank_A = gf2_rank(rows_A)
    rank_Ab = gf2_rank(rows_Ab)
    consistent = (rank_A == rank_Ab)
    nullity_A = m_edges - rank_A
    lower_bound = cut_dim + (0 if bip else 1)
    excess_over_bound = nullity_A - lower_bound

    cut_in_ker = all(((r & c).bit_count() & 1) == 0 for r in rows_A for c in cut_rows[:min(n, 20)])
    ones_in_ker = all(((r & all_ones).bit_count() & 1) == 0 for r in rows_A)

    return {
        "graph": name,
        "n": n,
        "m": m_edges,
        "components": comps,
        "bipartite": bip,
        "c4_count": len(c4s),
        "cut_dim": cut_dim,
        "actual_cut_rank": actual_cut_rank,
        "ones_in_cut_space": ones_in_cut_space,
        "full_rank_A": rank_A,
        "full_rank_Ab": rank_Ab,
        "consistent": consistent,
        "nullity_A": nullity_A,
        "theoretical_lower_bound": lower_bound,
        "excess_nullity": excess_over_bound,
        "cut_in_ker_sample": cut_in_ker,
        "ones_in_ker": ones_in_ker,
        "seconds": round(time.perf_counter() - t0, 5),
    }


def heawood_graph() -> list[int]:
    edges = [(i, (i + 1) % 14) for i in range(14)]
    for i in range(0, 14, 2):
        edges.append((i, (i + 5) % 14))
    adj, _ = make_graph(14, edges)
    return adj


def cube_q3() -> list[int]:
    edges = [(u, u ^ (1 << b)) for u in range(8) for b in range(3) if u < (u ^ (1 << b))]
    adj, _ = make_graph(8, edges)
    return adj


def complete_graph(k: int) -> list[int]:
    edges = [(u, v) for u in range(k) for v in range(u + 1, k)]
    adj, _ = make_graph(k, edges)
    return adj


def k33_graph() -> list[int]:
    edges = [(u, v) for u in range(3) for v in range(3, 6)]
    adj, _ = make_graph(6, edges)
    return adj


def hunt_p3_only_witness() -> dict:
    """
    Search for a graph (F=0 or feasible-promise F!=0) where:
      - P3-FIXPOINT returns UNSAT
      - C4 global parity returns UNKNOWN
      - C5 pentagon propagation (with cross-edges) returns UNKNOWN
    """
    found = []
    tested = 0
    for n in [10, 12, 14, 16]:
        for seed in range(250):
            rng = random.Random(90000 + n * 1000 + seed)
            p = 0.27 if n <= 12 else 0.23
            adj = [0] * n
            for u in range(n):
                for v in range(u + 1, n):
                    if rng.random() < p:
                        adj[u] |= 1 << v
                        adj[v] |= 1 << u
            col = independent_dsatur_3colour(adj)
            if col is not None:
                continue
            tested += 1
            c4_res = c4_gf2_parity_test(adj, 0)
            if c4_res["verdict"] == "UNSAT":
                continue
            p3_verdict, _, _ = p3_fixpoint(adj, 0)
            if p3_verdict != "UNSAT":
                continue
            c5_res = c5_anchored_test(adj, include_cross_edges=True, F=0, verify_cert=False)
            if c5_res["verdict"] == "UNKNOWN":
                p2_verdict, _, _ = p2_fixpoint(adj, 0)
                edges = [(u, v) for u in range(n) for v in range(u + 1, n) if (adj[u] >> v) & 1]
                found.append({
                    "kind": "random_unconditional_F0",
                    "n": n,
                    "m": len(edges),
                    "seed": 90000 + n * 1000 + seed,
                    "edges": edges,
                    "c4_verdict": c4_res["verdict"],
                    "c4_count": c4_res["c4_count"],
                    "c5_verdict": c5_res["verdict"],
                    "c5_count": c5_res["storage"]["c5_count"],
                    "p2_verdict": p2_verdict,
                    "p3_verdict": p3_verdict,
                })
                if len(found) >= 3:
                    return {"tested_unsat_random": tested, "witnesses": found}
    return {"tested_unsat_random": tested, "witnesses": found}


def main():
    out = {}

    # 1. Full-Matrix C4 Nullity Investigation (NO early termination)
    c4_only, _ = make_graph(4, [(0, 1), (1, 2), (2, 3), (3, 0)])
    grotzsch_adj, _ = grotzsch_graph()
    m5_adj, _ = mycielski_m5()
    brink_adj = canonical_brinkmann_girth5()[0]

    nullity_rows = []
    controls = [
        ("C_4 (bipartite)", c4_only),
        ("K_3,3 (bipartite)", k33_graph()),
        ("Q_3_cube (bipartite)", cube_q3()),
        ("Heawood_girth6 (bipartite)", heawood_graph()),
        ("K_4 (non-bipartite)", complete_graph(4)),
        ("K_5 (non-bipartite)", complete_graph(5)),
        ("Grotzsch_n11 (non-bipartite)", grotzsch_adj),
        ("Mycielski_M5_n23 (non-bipartite)", m5_adj),
        ("Brinkmann_n21 (non-bipartite, girth5)", brink_adj),
    ]
    for name, adj in controls:
        r = full_c4_nullity_analysis(name, adj)
        nullity_rows.append(r)
        print(
            f"[NULLITY] {name:38s} n={r['n']:3d} m={r['m']:3d} bip={str(r['bipartite']):5s} "
            f"C4={r['c4_count']:4d} rankA={r['full_rank_A']:3d} null={r['nullity_A']:3d} "
            f"lb={r['theoretical_lower_bound']:3d} excess={r['excess_nullity']:3d} "
            f"1inCut={str(r['ones_in_cut_space']):5s} cons={r['consistent']}"
        )

    for k in range(1, 11):
        n_sg = 2 * k + 2
        adj, _, _ = schrijver_graph(k)
        r = full_c4_nullity_analysis(f"SG({n_sg},{k})", adj)
        nullity_rows.append(r)
        print(
            f"[NULLITY] {r['graph']:38s} n={r['n']:3d} m={r['m']:3d} bip={str(r['bipartite']):5s} "
            f"C4={r['c4_count']:4d} rankA={r['full_rank_A']:3d} null={r['nullity_A']:3d} "
            f"lb={r['theoretical_lower_bound']:3d} excess={r['excess_nullity']:3d} "
            f"1inCut={str(r['ones_in_cut_space']):5s} cons={r['consistent']}"
        )
    out["full_matrix_c4_nullity"] = nullity_rows

    # 2. Restore SG(10,4) C5 certificate replay with verify_cert=True
    adj10, _, _ = schrijver_graph(4)
    sg10_c5_verified = c5_anchored_test(adj10, include_cross_edges=True, F=0, verify_cert=True)
    out["sg10_4_c5_cross_verified"] = sg10_c5_verified
    print(
        f"[SG(10,4) C5 REPLAY] verdict={sg10_c5_verified['verdict']} "
        f"cert_verified={sg10_c5_verified['cert_verified']} "
        f"verify_s={sg10_c5_verified['timing_s']['verify']} "
        f"total_s={sg10_c5_verified['timing_s']['total']}"
    )

    # 3. Hunt for a P3-only witness (P3=UNSAT, C4=UNKNOWN, C5=UNKNOWN)
    p3_only = hunt_p3_only_witness()
    out["p3_only_hunt"] = p3_only
    print(
        f"[P3-ONLY HUNT] tested_unsat_random={p3_only['tested_unsat_random']} "
        f"witnesses={len(p3_only['witnesses'])}"
    )
    for w in p3_only["witnesses"]:
        print(
            f"  WITNESS: n={w['n']} m={w['m']} seed={w['seed']} "
            f"C4={w['c4_verdict']}({w['c4_count']}) C5={w['c5_verdict']}({w['c5_count']}) "
            f"P2={w['p2_verdict']} P3={w['p3_verdict']}"
        )

    res_path = Path(__file__).resolve().parent.parent / "results" / "nullity_and_p3_only_lab.json"
    res_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[SAVED] {res_path}")


if __name__ == "__main__":
    main()
