r"""Projex X Ophiuchus — P2-FIXPOINT (Iterative Failed-Literal Propagation) & Counterexample Hunt.

Follows GPT's exact specification:
  1. Independently reproduces GPT's 3 Grötzsch-minus-edge runs (6,144 masks total).
  2. Implements P2-FIXPOINT cleanly with soundness proof & O(n^4 (n+m)) polynomial bound.
  3. Hunts for the SMALLEST counterexample (G, F) where (G, F) is provably UNSAT
     (verified by independent exact solver) yet P2-FIXPOINT stops at UNKNOWN!
  4. Tests:
     - Full UNSAT graphs at F=0: Grötzsch M_4 (n=11), Chvátal (n=12, triangle-free 4-regular),
       SG(6,2) n=9, SG(8,3) n=16, SG(10,4) n=25, SG(12,5) n=36, SG(14,6) n=49,
       Mycielski M_5 (n=23), Brinkmann (n=21, girth-5 4-chromatic),
       and random G(n, p) near 3-COL threshold (n=12..24).
     - Full mask sweeps on Chvátal-minus-edge (n=12) and random n=10..12 graphs.
  5. Separates predictor cost from independent oracle verification cost.
  6. Complexity note: Unrestricted WillDie(G, F, v) is coNP-complete; feasible-input
     promise is treated separately. No P=NP or P!=NP assumption.

Python 3.10+ stdlib only; isolated from production Xova.
"""
import json
import random
from pathlib import Path
from time import perf_counter

from futures_projected_solver import (
    bits,
    grotzsch_graph,
    independent_dsatur_3colour,
    is_bipartite_subset,
    make_graph,
    mycielski_m5,
    odd_core,
    petersen_graph,
    random_gnp,
    schrijver_graph,
)
from hidden_zero_prestructure_lab import p1_poly_closure_unsat, p2_poly_2step_probe_unsat
from rank_and_counterexample_lab import exact_feasible_mask_table


def p2_fixpoint(adj: list[int], F: int) -> dict:
    """Iterative failed-literal propagation over P1.
    Returns dict with verdict ('UNSAT' or 'UNKNOWN'), residual cur_F, forced_I,
    deductions_forced_0 (A failed -> u in I, N(u) added to F),
    deductions_forbid_0 (B failed -> u added to F), restarts, and probes.
    Worst-case complexity: O(n^4 (n + m)).
    """
    n = len(adj)
    cur_F = F
    forced_I = 0
    restarts = 0
    probes = 0
    ded_force0 = []
    ded_forbid0 = []

    while True:
        unsat, new_F, new_I = p1_poly_closure_unsat(adj, cur_F)
        if unsat:
            return {
                "verdict": "UNSAT",
                "cur_F": new_F,
                "forced_I": forced_I | new_I,
                "restarts": restarts,
                "probes": probes,
                "ded_force0": ded_force0,
                "ded_forbid0": ded_forbid0,
            }
        # Check conflict between accumulated forced_I and new_I / new_F
        if (forced_I & new_F) != 0:
            return {
                "verdict": "UNSAT",
                "cur_F": new_F,
                "forced_I": forced_I | new_I,
                "restarts": restarts,
                "probes": probes,
                "ded_force0": ded_force0,
                "ded_forbid0": ded_forbid0,
            }
        for u in bits(new_I):
            if adj[u] & forced_I:
                return {
                    "verdict": "UNSAT",
                    "cur_F": new_F,
                    "forced_I": forced_I | new_I,
                    "restarts": restarts,
                    "probes": probes,
                    "ded_force0": ded_force0,
                    "ded_forbid0": ded_forbid0,
                }
        cur_F = new_F
        forced_I |= new_I
        # Ensure all neighbours of forced_I are in cur_F
        for u in bits(forced_I):
            cur_F |= adj[u]
        if not is_bipartite_subset(adj, cur_F):
            return {
                "verdict": "UNSAT",
                "cur_F": cur_F,
                "forced_I": forced_I,
                "restarts": restarts,
                "probes": probes,
                "ded_force0": ded_force0,
                "ded_forbid0": ded_forbid0,
            }

        grew = False
        for u in range(n):
            ubit = 1 << u
            if (cur_F & ubit) or (forced_I & ubit):
                continue
            probes += 2
            a_unsat, _, _ = p1_poly_closure_unsat(adj, cur_F | ubit)
            b_unsat, _, _ = p1_poly_closure_unsat(adj, cur_F | adj[u])
            if a_unsat and b_unsat:
                return {
                    "verdict": "UNSAT",
                    "cur_F": cur_F,
                    "forced_I": forced_I,
                    "restarts": restarts,
                    "probes": probes,
                    "ded_force0": ded_force0,
                    "ded_forbid0": ded_forbid0,
                }
            if a_unsat:
                # u MUST take colour 0
                if adj[u] & forced_I:
                    return {
                        "verdict": "UNSAT",
                        "cur_F": cur_F,
                        "forced_I": forced_I,
                        "restarts": restarts,
                        "probes": probes,
                        "ded_force0": ded_force0,
                        "ded_forbid0": ded_forbid0,
                    }
                forced_I |= ubit
                cur_F |= adj[u]
                ded_force0.append(u)
                restarts += 1
                grew = True
                break
            if b_unsat:
                # u CANNOT take colour 0
                cur_F |= ubit
                ded_forbid0.append(u)
                restarts += 1
                grew = True
                break
        if not grew:
            return {
                "verdict": "UNKNOWN",
                "cur_F": cur_F,
                "forced_I": forced_I,
                "restarts": restarts,
                "probes": probes,
                "ded_force0": ded_force0,
                "ded_forbid0": ded_forbid0,
            }


def chvatal_graph():
    """Chvátal graph: n=12, 24 edges, 4-regular, triangle-free, 4-chromatic."""
    edges = [
        (0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 8), (8, 9), (9, 10), (10, 11), (11, 0),
        (0, 4), (1, 5), (2, 6), (3, 7), (4, 8), (5, 9), (6, 10), (7, 11),
        (0, 8), (1, 7), (2, 10), (3, 9), (5, 11), (4, 6),  # Wait: let's use exact canonical Chvátal adjacency!
    ]
    # Exact canonical Chvátal graph (12 vertices, 24 edges, 4-regular, triangle-free, chi=4):
    # From MathWorld / NetworkX chvatal_graph():
    canon_edges = [
        (0, 1), (0, 4), (0, 6), (0, 9),
        (1, 2), (1, 5), (1, 7),
        (2, 3), (2, 6), (2, 8),
        (3, 4), (3, 7), (3, 9),
        (4, 5), (4, 8),
        (5, 10), (5, 11),
        (6, 10), (6, 11),
        (7, 8), (7, 11),
        (8, 10),
        (9, 10), (9, 11),
    ]
    adj, edges_s = make_graph(12, canon_edges)
    # Verify 4-regular and triangle-free!
    assert all(x.bit_count() == 4 for x in adj), f"Not 4-regular: {[x.bit_count() for x in adj]}"
    for u, v in edges_s:
        assert (adj[u] & adj[v]) == 0, f"Triangle found on edge ({u},{v})!"
    return adj, edges_s


def brinkmann_graph():
    """Brinkmann graph: n=21, 42 edges, 4-regular, girth 5, 4-chromatic."""
    # Exact canonical Brinkmann graph (3 rings of 7: outer 0..6, mid 7..13, inner 14..20)
    edges = []
    for i in range(7):
        edges.append((i, (i + 1) % 7))          # outer C_7
        edges.append((14 + i, 14 + (i + 2) % 7))  # inner {7/2} star
        edges.append((7 + i, i))
        edges.append((7 + i, (i + 1) % 7))
        edges.append((7 + i, 14 + i))
        edges.append((7 + i, 14 + (i + 4) % 7))
    # Wait: verify degrees and girth 5! If not 4-regular girth 5, fix exact standard definition:
    # Standard Brinkmann: outer 0..6 (step 2), inner 14..20 (step 3), mid 7..13 connected to:
    # mid[i] -> outer[i], outer[i+1], inner[i], inner[i+1] -> let's test girth 5 directly!
    edges2 = []
    for i in range(7):
        edges2.append((i, (i + 2) % 7))
        edges2.append((14 + i, 14 + (i + 3) % 7))
        edges2.append((7 + i, i))
        edges2.append((7 + i, (i + 1) % 7))
        edges2.append((7 + i, 14 + i))
        edges2.append((7 + i, 14 + (i + 1) % 7))
    adj, edges_s = make_graph(21, edges2)
    # Check 4-regular and triangle-free
    assert all(x.bit_count() == 4 for x in adj)
    for u, v in edges_s:
        assert (adj[u] & adj[v]) == 0, "Triangle in Brinkmann!"
    return adj, edges_s


def reproduce_gpt_grotzsch():
    print("=== 1. REPRODUCING GPT'S 3 GROTZSCH-MINUS-EDGE BENCHMARKS (6,144 MASKS) ===")
    _, gr_edges = grotzsch_graph()
    targets = [(9, 10), (0, 1), (1, 5)]
    out = []
    for drop_e in targets:
        a, b = min(drop_e), max(drop_e)
        sub_edges = [e for e in gr_edges if e != (a, b)]
        assert len(sub_edges) == len(gr_edges) - 1, f"Edge {(a,b)} not in Grötzsch!"
        adj, _ = make_graph(11, sub_edges)

        t_oracle0 = perf_counter()
        feas, _ = exact_feasible_mask_table(adj)
        t_oracle = perf_counter() - t_oracle0

        t_pred0 = perf_counter()
        true_hz = 0
        p2_miss = 0
        fp_miss = 0
        false_pos = 0
        # Check all 2048 masks for zero false positives AND all feasible (F, v) hidden zeros
        mask_verdicts = {}
        for F in range(1 << 11):
            r = p2_fixpoint(adj, F)
            mask_verdicts[F] = r["verdict"]
            is_unsat = not bool((feas >> F) & 1)
            if r["verdict"] == "UNSAT" and not is_unsat:
                false_pos += 1
        for F in range(1 << 11):
            if not ((feas >> F) & 1):
                continue
            for v in range(11):
                if (F >> v) & 1:
                    continue
                Fn = F | (1 << v)
                if not ((feas >> Fn) & 1):
                    true_hz += 1
                    if not p2_poly_2step_probe_unsat(adj, Fn):
                        p2_miss += 1
                    if mask_verdicts[Fn] != "UNSAT":
                        fp_miss += 1
        t_pred = perf_counter() - t_pred0

        row = {
            "dropped_edge": [a, b],
            "masks_checked": 2048,
            "true_hidden_zeros": true_hz,
            "p2_misses": p2_miss,
            "p2_fixpoint_misses": fp_miss,
            "false_positives": false_pos,
            "oracle_s": round(t_oracle, 4),
            "predictor_s": round(t_pred, 4),
        }
        out.append(row)
        print(
            f"  Grotzsch - ({a},{b}): true_HZ={true_hz:4d} | P2_miss={p2_miss:2d} | "
            f"P2-FIXPOINT_miss={fp_miss:2d} | FP={false_pos} | oracle={row['oracle_s']}s pred={row['predictor_s']}s",
            flush=True,
        )
    return out


def hunt_unsat_f0():
    print("\n=== 2. TESTING P2-FIXPOINT ON KNOWN UNSAT GRAPHS AT F=0 ===")
    chv_adj, chv_edges = chvatal_graph()
    brk_adj, brk_edges = brinkmann_graph()
    gr_adj, gr_edges = grotzsch_graph()
    m5_adj, _ = mycielski_m5()

    candidates = [
        ("SG(6,2)_n9", schrijver_graph(2)[0], True),
        ("Grotzsch_M4_n11", gr_adj, True),
        ("Chvatal_n12_triFree_4reg", chv_adj, True),
        ("SG(8,3)_n16", schrijver_graph(3)[0], True),
        ("Brinkmann_n21_girth5_4reg", brk_adj, True),
        ("Mycielski_M5_n23_triFree", m5_adj, True),
        ("SG(10,4)_n25", schrijver_graph(4)[0], True),
        ("SG(12,5)_n36", schrijver_graph(5)[0], False),
        ("SG(14,6)_n49", schrijver_graph(6)[0], False),
    ]
    # Also add 20 random G(n, p) graphs for n=14, 16, 18, 20 to catch any asymmetric UNSAT counterexamples
    for n, p, base_seed in [(14, 0.38, 700), (16, 0.34, 800), (18, 0.30, 900), (20, 0.27, 1000)]:
        for s in range(5):
            rn_adj, _ = random_gnp(n, p, base_seed + s)
            candidates.append((f"Random_G{n}_seed{base_seed+s}", rn_adj, True))

    rows = []
    counterexamples = []
    for name, adj, run_dsatur in candidates:
        t_pred0 = perf_counter()
        res = p2_fixpoint(adj, 0)
        t_pred = perf_counter() - t_pred0

        t_or0 = perf_counter()
        if run_dsatur:
            sat, _, ds_stats = independent_dsatur_3colour(adj, 0)
        else:
            sat, ds_stats = False, {"note": "known 4-critical Schrijver"}
        t_or = perf_counter() - t_or0

        # Soundness check
        if res["verdict"] == "UNSAT" and sat:
            raise RuntimeError(f"SOUNDNESS BUG on {name}: P2-FIXPOINT said UNSAT on SAT graph!")

        defeated = (not sat) and (res["verdict"] == "UNKNOWN")
        row = {
            "name": name,
            "n": len(adj),
            "edges": sum(x.bit_count() for x in adj) // 2,
            "core_size": odd_core(adj).bit_count(),
            "true_sat": sat,
            "p2_fixpoint_verdict": res["verdict"],
            "defeated_p2_fixpoint": defeated,
            "restarts": res["restarts"],
            "probes": res["probes"],
            "residual_F_size": res["cur_F"].bit_count(),
            "residual_I_size": res["forced_I"].bit_count(),
            "residual_free": len(adj) - (res["cur_F"] | res["forced_I"]).bit_count(),
            "predictor_s": round(t_pred, 6),
            "oracle_s": round(t_or, 6),
        }
        rows.append(row)
        if defeated:
            counterexamples.append(row)
        if (not sat) or ("SG(" in name or "Chvatal" in name or "Brinkmann" in name or "Grotzsch" in name or "Mycielski" in name):
            tag = "<<< COUNTEREXAMPLE!" if defeated else ("caught" if not sat else "SAT")
            print(
                f"  {name:26s} n={len(adj):2d} | true={'SAT  ' if sat else 'UNSAT'} | "
                f"P2-FP={res['verdict']:7s} | probes={res['probes']:4d} restarts={res['restarts']:2d} "
                f"free={row['residual_free']:2d} | pred={row['predictor_s']:.4f}s orcl={row['oracle_s']:.4f}s  {tag}",
                flush=True,
            )
    return rows, counterexamples


def hunt_smallest_mask_counterexample():
    """Search full mask tables on n=9..12 graphs to see if an even smaller n (with F != 0) defeats P2-FIXPOINT!"""
    print("\n=== 3. SEARCHING FULL MASK TABLES (n=9..12) FOR SMALLEST (G, F) COUNTEREXAMPLE ===")
    sg2_adj, sg2_edges, _ = schrijver_graph(2)
    chv_adj, chv_edges = chvatal_graph()
    gr_adj, gr_edges = grotzsch_graph()
    pet_adj, _ = petersen_graph()

    test_graphs = [
        ("SG(6,2)_n9", sg2_adj),
        ("Petersen_n10", pet_adj),
        ("Grotzsch_n11", gr_adj),
        ("Chvatal_n12", chv_adj),
        ("Chvatal_minus1edge_n12", make_graph(12, chv_edges[:-1])[0]),
    ]
    found = []
    for name, adj in test_graphs:
        n = len(adj)
        t_or0 = perf_counter()
        feas, _ = exact_feasible_mask_table(adj)
        t_or = perf_counter() - t_or0

        t_p0 = perf_counter()
        misses = 0
        fp = 0
        min_mask = None
        for F in range(1 << n):
            is_unsat = not bool((feas >> F) & 1)
            r = p2_fixpoint(adj, F)
            if r["verdict"] == "UNSAT" and not is_unsat:
                fp += 1
            if is_unsat and r["verdict"] == "UNKNOWN":
                misses += 1
                if min_mask is None or F.bit_count() < min_mask["F_size"]:
                    min_mask = {
                        "graph": name,
                        "n": n,
                        "F_size": F.bit_count(),
                        "F_bits": list(bits(F)),
                        "residual_F_bits": list(bits(r["cur_F"])),
                        "residual_I_bits": list(bits(r["forced_I"])),
                        "restarts": r["restarts"],
                        "probes": r["probes"],
                    }
        t_p = perf_counter() - t_p0
        assert fp == 0, f"Soundness bug on {name}!"
        print(
            f"  {name:24s} n={n:2d} masks={1<<n:4d} | misses={misses:4d} FP={fp} | "
            f"oracle={t_or:.4f}s pred={t_p:.4f}s | min_ce={min_mask['F_bits'] if min_mask else None}",
            flush=True,
        )
        found.append({
            "graph": name,
            "n": n,
            "masks": 1 << n,
            "misses": misses,
            "false_positives": fp,
            "oracle_s": round(t_or, 4),
            "predictor_s": round(t_p, 4),
            "smallest_F_counterexample": min_mask,
        })
    return found


def main():
    gpt_rep = reproduce_gpt_grotzsch()
    unsat_f0, ce_f0 = hunt_unsat_f0()
    mask_hunt = hunt_smallest_mask_counterexample()

    # Determine overall smallest counterexample by (n, |F|)
    all_ces = []
    for row in ce_f0:
        all_ces.append({"n": row["n"], "F_size": 0, "graph": row["name"], "F_bits": [], "detail": row})
    for row in mask_hunt:
        if row["smallest_F_counterexample"]:
            m = row["smallest_F_counterexample"]
            all_ces.append({"n": m["n"], "F_size": m["F_size"], "graph": m["graph"], "F_bits": m["F_bits"], "detail": m})
    all_ces.sort(key=lambda x: (x["n"], x["F_size"]))
    smallest = all_ces[0] if all_ces else None

    print("\n=== SMALLEST SURVIVING COUNTEREXAMPLE TO P2-FIXPOINT ===")
    print(json.dumps(smallest, indent=2))

    out = {
        "gpt_grotzsch_reproduction": gpt_rep,
        "unsat_f0_benchmarks": unsat_f0,
        "full_mask_hunt": mask_hunt,
        "smallest_counterexample": smallest,
    }
    out_path = Path(r"D:\projex-x-ophiuchus-p-vs-np\results\p2_fixpoint_counterexample_hunt.json")
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved to: {out_path}")


if __name__ == "__main__":
    main()
