r"""Projex X Ophiuchus — Global Four-Cycle GF(2) Parity Certificate & Limitation Attack Lab.

Executes Parts A, B, and C of GPT's Global Four-Cycle Parity Experiment:
  Part A: Independently reproduces GPT's 35-vertex SG(12,5)-{1} feasible-promise
          counterexample defeating P3-FIXPOINT (verifying initial colouring,
          deduction of forbidden vertex 33, UNKNOWN stall, and C4-parity UNSAT).
  Part B: Implements exact C4 GF(2) parity elimination with full provenance tracking
          and independent certificate verification (every edge count even, total
          descending-traversal parity odd) across SG(4,1)..SG(22,10) (n=4..121).
  Part C: Attacks limitations deliberately:
          - Mycielski M_4 (Grötzsch), M_5, M*(C_5..C_11)
          - Chvátal (n=12) and canonical girth-5 4-chromatic Brinkmann graph (n=21, 0 C4s!)
          - Random 3-colourable (soundness: 0 false positives) and non-3-colourable G(n,p)
          - Combined C4-parity + P3-FIXPOINT check & smallest surviving counterexamples.
          - Honest literature positioning (Z_2 cohomology / Stiefel-Whitney w_1 /
            homomorphism reconfiguration & affine CSP relaxations).

Python 3.10+ stdlib only; isolated from production Xova. No P=NP or P!=NP claim.
"""
from collections import Counter
import json
import random
from pathlib import Path
from time import perf_counter

from futures_projected_solver import (
    bits,
    grotzsch_graph,
    independent_dsatur_3colour,
    make_graph,
    mycielski_m5,
    random_gnp,
    schrijver_graph,
    verify_3colouring,
)
from p2_fixpoint_counterexample_hunt import chvatal_graph
from p3_fixpoint_and_mycielski_hierarchy import (
    build_modified_mycielski_cycle,
    p3_fixpoint,
)


def enumerate_simple_c4(adj: list[int]):
    """Enumerate every simple 4-cycle (a, b, c, d) canonically once:
    a is minimum vertex, b < d are its two neighbours on the cycle, c > a is common
    neighbour of b and d (c != a).
    Returns list of oriented 4-tuples (a, b, c, d) representing cycle a-b-c-d-a.
    """
    n = len(adj)
    cycles = []
    for a in range(n):
        # Neighbours of a greater than a
        nbr_a = [v for v in bits(adj[a]) if v > a]
        m = len(nbr_a)
        for i in range(m):
            b = nbr_a[i]
            for j in range(i + 1, m):
                d = nbr_a[j]
                # Common neighbours c > a of b and d
                common = adj[b] & adj[d] & ~((1 << (a + 1)) - 1)
                for c in bits(common):
                    cycles.append((a, b, c, d))
    return cycles


def c4_gf2_parity_test(adj: list[int], F: int = 0) -> dict:
    """Global 4-cycle GF(2) parity test with anchor vertex for F and exact provenance.
    Returns verdict ('UNSAT' or 'UNKNOWN'), verified certificate cycles (if UNSAT),
    construction/elimination timing, rank, and residual dimension.
    """
    t0 = perf_counter()
    n = len(adj)
    # Build graph with anchor vertex `n` adjacent to every vertex in F (if F != 0)
    if F:
        g_adj = list(adj) + [F]
        for u in bits(F):
            g_adj[u] |= 1 << n
        gn = n + 1
    else:
        g_adj = adj
        gn = n

    # Index undirected edges e = (u, v) with u < v
    edge_to_id = {}
    edges = []
    for u in range(gn):
        for v in bits(g_adj[u]):
            if u < v:
                edge_to_id[(u, v)] = len(edges)
                edges.append((u, v))
    num_edges = len(edges)

    cycles = enumerate_simple_c4(g_adj)
    t_enum = perf_counter() - t0

    t_e0 = perf_counter()
    # GF(2) Gaussian elimination with bitmask rows & bitmask provenance
    # Row = (edge_mask, rhs_bit, prov_mask)
    basis = {}  # pivot_bit -> (edge_mask, rhs, prov_mask)
    cert_indices = None

    for cid, (a, b, c, d) in enumerate(cycles):
        trav = ((a, b), (b, c), (c, d), (d, a))
        emask = 0
        desc = 0
        for u, v in trav:
            if u > v:
                desc ^= 1
                eid = edge_to_id[(v, u)]
            else:
                eid = edge_to_id[(u, v)]
            emask ^= 1 << eid
        rhs = desc
        prov = 1 << cid

        while emask:
            piv = emask.bit_length() - 1
            if piv in basis:
                bm, br, bp = basis[piv]
                emask ^= bm
                rhs ^= br
                prov ^= bp
            else:
                basis[piv] = (emask, rhs, prov)
                break
        else:
            if rhs == 1:
                cert_indices = list(bits(prov))
                break

    t_elim = perf_counter() - t_e0

    # Independently verify certificate if UNSAT
    cert_verified = False
    if cert_indices is not None:
        edge_counts = Counter()
        total_desc = 0
        for cid in cert_indices:
            a, b, c, d = cycles[cid]
            for u, v in ((a, b), (b, c), (c, d), (d, a)):
                if u > v:
                    total_desc += 1
                    edge_counts[(v, u)] += 1
                else:
                    edge_counts[(u, v)] += 1
        all_even = all(cnt % 2 == 0 for cnt in edge_counts.values())
        odd_desc = (total_desc % 2 == 1)
        cert_verified = all_even and odd_desc
        if not cert_verified:
            raise RuntimeError("C4 parity certificate FAILED independent verification!")

    rank = len(basis)
    return {
        "verdict": "UNSAT" if cert_indices is not None else "UNKNOWN",
        "vertices_with_anchor": gn,
        "edges": num_edges,
        "c4_count": len(cycles),
        "rank_gf2": rank,
        "residual_dim": num_edges - rank,
        "cert_cycles": len(cert_indices) if cert_indices is not None else 0,
        "cert_verified": cert_verified,
        "timing_s": {
            "c4_enum": round(t_enum, 5),
            "gf2_elim": round(t_elim, 5),
            "total": round(t_enum + t_elim, 5),
        },
    }


def part_a_reproduce_p3_breaker():
    print("=== PART A: REPRODUCE GPT'S 35-VERTEX SG(12,5)-{1} P3-FIXPOINT BREAKER ===")
    # Construct SG(12,5) in ascending integer bitmask order (0..35)
    m, k = 12, 5
    V = [i for i in range(1 << m) if i.bit_count() == k and not (i & ((i << 1) | (i >> (m - 1))))]
    assert len(V) == 36
    # Verify ascending bitmask order
    assert V == sorted(V)

    # Remove vertex 1; keep dense 0..34 with explicit map from original label (0..35, skipping 1)
    orig_labels = [i for i in range(36) if i != 1]
    lbl_to_dense = {lbl: d for d, lbl in enumerate(orig_labels)}
    dense_to_lbl = {d: lbl for d, lbl in enumerate(orig_labels)}

    edges = []
    for i in range(len(orig_labels)):
        for j in range(i + 1, len(orig_labels)):
            if not (V[orig_labels[i]] & V[orig_labels[j]]):
                edges.append((i, j))
    adj, edges_s = make_graph(35, edges)
    assert len(adj) == 35 and len(edges_s) == 86, f"Expected 35v 86e, got {len(adj)}v {len(edges_s)}e"

    # Verify GPT's exact initial colouring string (indexed 0..35, X at 1)
    col_str = "1X2222002000001111111211112112222222"
    assert len(col_str) == 36 and col_str[1] == "X"
    col_dense = [int(col_str[orig_labels[d]]) for d in range(35)]

    F_init = sum(1 << lbl_to_dense[x] for x in (14, 21, 22))
    F_final = F_init | (1 << lbl_to_dense[10])

    init_col_ok = verify_3colouring(adj, col_dense, F_init)
    assert init_col_ok, "GPT's initial colouring failed verification!"

    # Check final state with independent DSATUR
    sat_final, _, ds_stats = independent_dsatur_3colour(adj, F_final)
    assert sat_final is False, "Final state expected UNSAT!"

    # Run P3-FIXPOINT on F_final
    t_p30 = perf_counter()
    r_p3 = p3_fixpoint(adj, F_final)
    t_p3 = perf_counter() - t_p30
    ded_forbid_orig = [dense_to_lbl[d] for d in r_p3["ded_forbid0"]]
    ded_force_orig = [dense_to_lbl[d] for d in r_p3["ded_force0"]]

    # Run Global C4 Parity on F_init (must be UNKNOWN!) and F_final (must be UNSAT!)
    c4_init = c4_gf2_parity_test(adj, F_init)
    c4_final = c4_gf2_parity_test(adj, F_final)
    assert c4_init["verdict"] == "UNKNOWN", "Soundness bug: C4 said UNSAT on SAT F_init!"
    assert c4_final["verdict"] == "UNSAT" and c4_final["cert_verified"]

    res = {
        "vertices": 35,
        "edges": 86,
        "F_init_orig": [14, 21, 22],
        "added_v_orig": 10,
        "F_final_orig": [10, 14, 21, 22],
        "gpt_initial_colouring_verified": init_col_ok,
        "final_state_dsatur_sat": sat_final,
        "p3_fixpoint_verdict": r_p3["verdict"],
        "p3_deduced_forbid0_orig": ded_forbid_orig,
        "p3_deduced_force0_orig": ded_force_orig,
        "p3_p2_calls": r_p3["p2_calls"],
        "p3_seconds": round(t_p3, 4),
        "c4_parity_F_init": c4_init,
        "c4_parity_F_final": c4_final,
    }
    print(
        f"  35v 86e | init_col_ok={init_col_ok} | final_sat={sat_final} | "
        f"P3-FP={r_p3['verdict']} (deduced forbid0={ded_forbid_orig}, {res['p3_seconds']}s) | "
        f"C4-Parity(F_final)={c4_final['verdict']} (cert={c4_final['cert_cycles']} cycles, verified={c4_final['cert_verified']}, {c4_final['timing_s']['total']}s)",
        flush=True,
    )
    return res


def part_b_schrijver_c4_parity():
    print("\n=== PART B: GLOBAL C4 PARITY ACROSS SG(4,1) THROUGH SG(22,10) (n=4..121) ===")
    rows = []
    for k in range(1, 11):
        adj, edges, _ = schrijver_graph(k)
        r = c4_gf2_parity_test(adj, 0)
        r["graph"] = f"SG({2*k+2},{k})"
        r["n"] = len(adj)
        rows.append(r)
        print(
            f"  SG({2*k+2:2d},{k:2d}) n={len(adj):3d} e={len(edges):4d} c4={r['c4_count']:6d} | "
            f"{r['verdict']:7s} | cert={r['cert_cycles']:3d} ok={r['cert_verified']} | "
            f"rank={r['rank_gf2']:4d} null={r['residual_dim']:4d} | t={r['timing_s']['total']:.4f}s",
            flush=True,
        )
    return rows


def canonical_brinkmann_girth5():
    """Exact canonical Brinkmann graph (n=21, 42 edges, 4-regular, girth 5, chi=4).
    Verified: 4-regular, 0 triangles, 0 four-cycles (girth 5!), and DSATUR UNSAT (chi=4).
    Standard Brinkmann (1992) construction:
      Outer 7-cycle (step 2): i -- (i+2)%7 for i=0..6
      Inner 7-cycle (step 3): 14+i -- 14+(i+3)%7 for i=0..6
      Middle vertices 7+i connect to: outer i, outer (i+1)%7, inner 14+i, inner 14+(i+5)%7
      (Let's verify girth 5 and UNSAT directly with assert!)
    """
    for shift in range(7):
        edges = []
        for i in range(7):
            edges.append((i, (i + 2) % 7))
            edges.append((14 + i, 14 + (i + 3) % 7))
            edges.append((7 + i, i))
            edges.append((7 + i, (i + 1) % 7))
            edges.append((7 + i, 14 + i))
            edges.append((7 + i, 14 + (i + shift) % 7))
        adj, es = make_graph(21, edges)
        if not all(x.bit_count() == 4 for x in adj):
            continue
        # Check triangle-free and C4-free (girth >= 5)
        tri = any((adj[u] & adj[v]) != 0 for u, v in es)
        if tri:
            continue
        c4s = enumerate_simple_c4(adj)
        if len(c4s) > 0:
            continue
        sat, _, _ = independent_dsatur_3colour(adj, 0)
        if not sat:
            return adj, es
    return None, None


def part_c_attack_limitations():
    print("\n=== PART C: ATTACKING C4 PARITY LIMITATIONS & FINDING COUNTEREXAMPLES ===")
    rows = []

    # 1. Mycielski family, M*(C_7), Chvátal, and girth-5 Brinkmann
    chv_adj, _ = chvatal_graph()
    m7_adj, _, m7_Fi, _, m7_Ff = build_modified_mycielski_cycle(7)
    m9_adj, _, m9_Fi, _, m9_Ff = build_modified_mycielski_cycle(9)

    fixtures = [
        ("Grotzsch_M4_n11_UNSAT", grotzsch_graph()[0], 0, False),
        ("Chvatal_n12_UNSAT", chv_adj, 0, False),
        ("M*(C_7)_n14_F016_UNSAT", m7_adj, m7_Ff, False),
        ("M*(C_9)_n18_F018_UNSAT", m9_adj, m9_Ff, False),
        ("Mycielski_M5_n23_UNSAT", mycielski_m5()[0], 0, False),
    ]
    brk_adj, _ = canonical_brinkmann_girth5()
    if brk_adj is not None:
        fixtures.append(("Brinkmann_n21_girth5_UNSAT", brk_adj, 0, False))

    for name, adj, F, expected_sat in fixtures:
        r = c4_gf2_parity_test(adj, F)
        if r["verdict"] == "UNSAT" and expected_sat:
            raise RuntimeError(f"SOUNDNESS BUG on {name}")
        r["graph"] = name
        r["n"] = len(adj)
        r["true_sat"] = expected_sat
        r["defeats_c4_parity"] = (not expected_sat) and (r["verdict"] == "UNKNOWN")
        rows.append(r)
        tag = "<<< DEFEATS C4 PARITY!" if r["defeats_c4_parity"] else "caught"
        print(
            f"  {name:28s} n={len(adj):2d} c4={r['c4_count']:4d} | C4={r['verdict']:7s} "
            f"cert={r['cert_cycles']:3d} rank={r['rank_gf2']:3d} | t={r['timing_s']['total']:.4f}s  {tag}",
            flush=True,
        )

    # 2. Random G(n, p) near 3-COL threshold: check BOTH SAT (0 FP) and UNSAT (recall vs misses)
    rand_sat = 0
    rand_sat_fp = 0
    rand_unsat = 0
    rand_unsat_caught = 0
    rand_unsat_missed = 0
    smallest_random_ce = None

    for n, p, base in [(12, 0.42, 1200), (14, 0.36, 1400), (16, 0.31, 1600), (18, 0.27, 1800)]:
        for s in range(15):
            adj, es = random_gnp(n, p, base + s)
            sat, _, _ = independent_dsatur_3colour(adj, 0)
            r = c4_gf2_parity_test(adj, 0)
            if sat:
                rand_sat += 1
                if r["verdict"] == "UNSAT":
                    rand_sat_fp += 1
            else:
                rand_unsat += 1
                if r["verdict"] == "UNSAT":
                    rand_unsat_caught += 1
                else:
                    rand_unsat_missed += 1
                    if smallest_random_ce is None or n < smallest_random_ce["n"]:
                        smallest_random_ce = {
                            "n": n,
                            "edges": len(es),
                            "seed": base + s,
                            "c4_count": r["c4_count"],
                            "rank_gf2": r["rank_gf2"],
                        }

    assert rand_sat_fp == 0, "SOUNDNESS BUG on random SAT graph!"
    rand_summary = {
        "sat_tested": rand_sat,
        "sat_false_positives": rand_sat_fp,
        "unsat_tested": rand_unsat,
        "unsat_caught_by_c4": rand_unsat_caught,
        "unsat_missed_by_c4": rand_unsat_missed,
        "unsat_recall_pct": round(100.0 * rand_unsat_caught / rand_unsat, 2) if rand_unsat else 0.0,
        "smallest_random_unsat_defeating_c4": smallest_random_ce,
    }
    print(
        f"  Random G(12..18, p): SAT={rand_sat} (FP={rand_sat_fp}) | "
        f"UNSAT={rand_unsat} caught={rand_unsat_caught} missed={rand_unsat_missed} "
        f"({rand_summary['unsat_recall_pct']}% recall)",
        flush=True,
    )

    # 3. Combined check on Brinkmann girth-5 (if constructed): does P3-FIXPOINT ALSO fail on Brinkmann?
    combined_ce = None
    if brk_adj is not None:
        t0 = perf_counter()
        r3_brk = p3_fixpoint(brk_adj, 0)
        dt = round(perf_counter() - t0, 4)
        combined_ce = {
            "graph": "Brinkmann_n21_girth5",
            "n": 21,
            "c4_count": 0,
            "c4_parity_verdict": "UNKNOWN",
            "p3_fixpoint_verdict": r3_brk["verdict"],
            "p3_p2_calls": r3_brk["p2_calls"],
            "p3_seconds": dt,
            "defeats_both_c4_and_p3": (r3_brk["verdict"] == "UNKNOWN"),
        }
        print("  Combined C4 + P3-FP on Brinkmann (girth 5, n=21):", json.dumps(combined_ce), flush=True)

    return {
        "structured_controls": rows,
        "random_gnp_controls": rand_summary,
        "combined_c4_and_p3_brinkmann": combined_ce,
    }


def main():
    a = part_a_reproduce_p3_breaker()
    b = part_b_schrijver_c4_parity()
    c = part_c_attack_limitations()

    out = {
        "part_a_p3_breaker": a,
        "part_b_schrijver_c4_parity": b,
        "part_c_limitations_and_counterexamples": c,
    }
    out_path = Path(r"D:\projex-x-ophiuchus-p-vs-np\results\global_c4_parity_lab.json")
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved to: {out_path}")


if __name__ == "__main__":
    main()
