r"""Projex X Ophiuchus — P3-FIXPOINT, GPT 14-Vertex Witness Reproduction, C5..C13 Generalization & Counterexample Hunt.

1. Independently reproduces GPT's 14-vertex modified Mycielski M*(C_7) witness:
   - Original labels V = [0..6, 8..14] (label 7 intentionally absent), 25 edges.
   - Verifies: before F={0,1} has 38 valid 3-colourings; after adding v=6 (F={0,1,6}) has 0.
   - Verifies: P2-FIXPOINT returns UNKNOWN.
   - Verifies: removing ANY single edge restores feasibility under F={0,1,6}.
   - Verifies: removing ANY one of {0,1,6} restores exactly 38 colourings.
   - Verifies: for ALL 11 remaining free vertices u, BOTH P2-FIXPOINT(F|{u}) and
     P2-FIXPOINT(F|N(u)) return UNSAT (11/11).
2. Implements P3-FIXPOINT using P2-FIXPOINT as its underlying deduction engine
   (iterative failed-literal propagation at level 3; worst-case polynomial O(n^6 (n+m))).
3. Generalizes M*(C_L) across L = 5, 7, 9, 11, 13 (n = 10, 14, 18, 22, 26) and tests
   minimum closure depth (P1, P2-FIXPOINT, P3-FIXPOINT).
4. Hunts for a genuine FEASIBLE-PROMISE counterexample defeating P3-FIXPOINT
   (testing higher-girth / iterated Mycielski M*(M_4), M*(C_L) variants, and SG(8,3)-e).
5. Explicitly verifies & documents the SG(6,2) correction: SG(6,2) is NOT triangle-free
   ({0,3}, {1,4}, {2,5} form a triangle); its P2-FIXPOINT blindness at F=0 is due to
   every neighbourhood N(u) being bipartite (C_4), while the Triangle-Free Blindness Theorem
   remains valid for all triangle-free graphs (Grötzsch, Chvátal, Mycielski M_k, etc.).

Python 3.10+ stdlib only; isolated from production Xova. No P=NP or P!=NP assumption.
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
    schrijver_graph,
)
from hidden_zero_prestructure_lab import p1_poly_closure_unsat
from p2_fixpoint_counterexample_hunt import p2_fixpoint


def count_3colourings_backtrack(adj: list[int], F: int) -> int:
    """Fast exact 3-colouring counter via MRV/forward-checking backtracking (exact for n <= 20)."""
    n = len(adj)
    dom = [0b110 if ((F >> u) & 1) else 0b111 for u in range(n)]
    col = [-1] * n

    def rec(assigned: int) -> int:
        if assigned == n:
            return 1
        best_u = -1
        best_sz = 4
        best_deg = -1
        for u in range(n):
            if col[u] != -1:
                continue
            sz = dom[u].bit_count()
            if sz == 0:
                return 0
            deg = adj[u].bit_count()
            if sz < best_sz or (sz == best_sz and deg > best_deg):
                best_u, best_sz, best_deg = u, sz, deg
                if sz == 1:
                    break
        u = best_u
        dmask = dom[u]
        total = 0
        for c in (0, 1, 2):
            if not ((dmask >> c) & 1):
                continue
            col[u] = c
            cbit = 1 << c
            changed = []
            ok = True
            for v in bits(adj[u]):
                if col[v] == -1 and (dom[v] & cbit):
                    dom[v] ^= cbit
                    changed.append(v)
                    if dom[v] == 0:
                        ok = False
                        break
            if ok:
                total += rec(assigned + 1)
            for v in changed:
                dom[v] |= cbit
            col[u] = -1
        return total

    return rec(0)


def p3_fixpoint(adj: list[int], F: int) -> dict:
    """Level-3 iterative failed-literal propagation using P2-FIXPOINT as underlying engine.
    Soundness: identical induction to P2-FIXPOINT (0 false positives).
    Worst-case polynomial upper bound: O(n^6 (n + m)) (<= n restarts x <= n probes x P2-FP).
    """
    n = len(adj)
    cur_F = F
    forced_I = 0
    restarts = 0
    p2_calls = 0
    ded_force0 = []
    ded_forbid0 = []

    while True:
        p2_calls += 1
        r2 = p2_fixpoint(adj, cur_F)
        if r2["verdict"] == "UNSAT":
            return {
                "verdict": "UNSAT",
                "cur_F": r2["cur_F"],
                "forced_I": forced_I | r2["forced_I"],
                "restarts": restarts,
                "p2_calls": p2_calls,
                "ded_force0": ded_force0,
                "ded_forbid0": ded_forbid0,
            }
        # Merge P2 deductions cleanly
        new_F = r2["cur_F"]
        new_I = r2["forced_I"]
        if (forced_I & new_F) != 0:
            return {"verdict": "UNSAT", "cur_F": new_F, "forced_I": forced_I | new_I, "restarts": restarts, "p2_calls": p2_calls, "ded_force0": ded_force0, "ded_forbid0": ded_forbid0}
        for u in bits(new_I):
            if adj[u] & forced_I:
                return {"verdict": "UNSAT", "cur_F": new_F, "forced_I": forced_I | new_I, "restarts": restarts, "p2_calls": p2_calls, "ded_force0": ded_force0, "ded_forbid0": ded_forbid0}
        cur_F = new_F
        forced_I |= new_I
        for u in bits(forced_I):
            cur_F |= adj[u]
        if not is_bipartite_subset(adj, cur_F):
            return {"verdict": "UNSAT", "cur_F": cur_F, "forced_I": forced_I, "restarts": restarts, "p2_calls": p2_calls, "ded_force0": ded_force0, "ded_forbid0": ded_forbid0}

        grew = False
        for u in range(n):
            ubit = 1 << u
            if (cur_F & ubit) or (forced_I & ubit):
                continue
            p2_calls += 2
            ra = p2_fixpoint(adj, cur_F | ubit)
            rb = p2_fixpoint(adj, cur_F | adj[u])
            a_unsat = (ra["verdict"] == "UNSAT")
            b_unsat = (rb["verdict"] == "UNSAT")
            if a_unsat and b_unsat:
                return {
                    "verdict": "UNSAT",
                    "cur_F": cur_F,
                    "forced_I": forced_I,
                    "restarts": restarts,
                    "p2_calls": p2_calls,
                    "ded_force0": ded_force0,
                    "ded_forbid0": ded_forbid0,
                }
            if a_unsat:
                if adj[u] & forced_I:
                    return {"verdict": "UNSAT", "cur_F": cur_F, "forced_I": forced_I, "restarts": restarts, "p2_calls": p2_calls, "ded_force0": ded_force0, "ded_forbid0": ded_forbid0}
                forced_I |= ubit
                cur_F |= adj[u]
                ded_force0.append(u)
                restarts += 1
                grew = True
                break
            if b_unsat:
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
                "p2_calls": p2_calls,
                "ded_force0": ded_force0,
                "ded_forbid0": ded_forbid0,
            }


def build_modified_mycielski_cycle(L: int):
    """Generalizes GPT's 14-vertex M*(C_7) to any odd cycle C_L (L = 5, 7, 9, 11, 13, ...).
    Vertices (dense 0..2L-1):
      - 0 .. L-1: base cycle C_L
      - L .. 2L-2: shadow vertices for cycle vertices 1 .. L-1 (shadow of 0 omitted!)
        shadow(i) connects to (i-1)%L, (i+1)%L, and apex (2L-1).
      - 2L-1: apex connected to all L-1 shadow vertices.
    For L=7: n=14, 25 edges, isomorphic to GPT's exact labels [0..6, 8..14] with 7 omitted!
    Returns (adj, edges, F_init={0,1}, v_add=L-1, F_final={0,1,L-1}).
    """
    assert L % 2 == 1 and L >= 5
    n = 2 * L
    apex = 2 * L - 1
    edges = []
    for i in range(L):
        edges.append((i, (i + 1) % L))
    for i in range(1, L):
        sh = L + (i - 1)
        edges.append((sh, (i - 1) % L))
        edges.append((sh, (i + 1) % L))
        edges.append((sh, apex))
    adj, edges_s = make_graph(n, edges)
    F_init = (1 << 0) | (1 << 1)
    v_add = L - 1
    F_final = F_init | (1 << v_add)
    return adj, edges_s, F_init, v_add, F_final


def verify_gpt_14v_exact():
    print("=== 1. INDEPENDENT REPRODUCTION OF GPT'S 14-VERTEX WITNESS ===")
    V_orig = [0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14]
    idx = {v: i for i, v in enumerate(V_orig)}
    E_orig = [
        (0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 0),
        (8, 0), (8, 2), (8, 14),
        (9, 1), (9, 3), (9, 14),
        (10, 2), (10, 4), (10, 14),
        (11, 3), (11, 5), (11, 14),
        (12, 4), (12, 6), (12, 14),
        (13, 0), (13, 5), (13, 14),
    ]
    E_dense = [(idx[u], idx[v]) for u, v in E_orig]
    adj, edges_s = make_graph(14, E_dense)
    F_init = (1 << idx[0]) | (1 << idx[1])
    F_final = F_init | (1 << idx[6])

    cnt_before = count_3colourings_backtrack(adj, F_init)
    cnt_after = count_3colourings_backtrack(adj, F_final)
    r_p2 = p2_fixpoint(adj, F_final)
    r_p3 = p3_fixpoint(adj, F_final)

    # Edge-criticality check under F_final
    edge_crit_all = True
    for drop_i in range(len(edges_s)):
        sub_adj, _ = make_graph(14, edges_s[:drop_i] + edges_s[drop_i + 1:])
        sat, _, _ = independent_dsatur_3colour(sub_adj, F_final)
        if not sat:
            edge_crit_all = False
            break

    # Forbidden-set criticality check (removing any 1 of {0,1,6})
    f_drop_counts = {}
    for drop_v in (0, 1, 6):
        f_sub = F_final ^ (1 << idx[drop_v])
        f_drop_counts[str(drop_v)] = count_3colourings_backtrack(adj, f_sub)

    # Check all 11 free vertices under P2-FIXPOINT
    both_unsat_count = 0
    free_total = 0
    for u in range(14):
        if (F_final >> u) & 1:
            continue
        free_total += 1
        ra = p2_fixpoint(adj, F_final | (1 << u))["verdict"] == "UNSAT"
        rb = p2_fixpoint(adj, F_final | adj[u])["verdict"] == "UNSAT"
        if ra and rb:
            both_unsat_count += 1

    res = {
        "n": 14,
        "edges": len(edges_s),
        "before_colourings_F_0_1": cnt_before,
        "after_colourings_F_0_1_6": cnt_after,
        "p2_fixpoint_verdict": r_p2["verdict"],
        "p3_fixpoint_verdict": r_p3["verdict"],
        "p3_p2_calls": r_p3["p2_calls"],
        "edge_critical_all_25": edge_crit_all,
        "drop_one_F_counts": f_drop_counts,
        "free_vertices_both_p2_unsat": f"{both_unsat_count}/{free_total}",
    }
    print(" ", json.dumps(res), flush=True)
    assert cnt_before == 38 and cnt_after == 0
    assert r_p2["verdict"] == "UNKNOWN" and r_p3["verdict"] == "UNSAT"
    assert edge_crit_all and all(v == 38 for v in f_drop_counts.values())
    assert both_unsat_count == 11 and free_total == 11
    return res


def test_odd_cycle_generalization():
    print("\n=== 2. GENERALIZING M*(C_L) ACROSS C5, C7, C9, C11, C13 ===")
    rows = []
    for L in (5, 7, 9, 11, 13):
        adj, edges, F_init, v_add, F_final = build_modified_mycielski_cycle(L)
        t_o0 = perf_counter()
        sat_before, _, _ = independent_dsatur_3colour(adj, F_init)
        sat_after, _, _ = independent_dsatur_3colour(adj, F_final)
        t_o = perf_counter() - t_o0

        t1 = perf_counter()
        p1_u, _, _ = p1_poly_closure_unsat(adj, F_final)
        dt1 = perf_counter() - t1

        t2 = perf_counter()
        r2 = p2_fixpoint(adj, F_final)
        dt2 = perf_counter() - t2

        t3 = perf_counter()
        r3 = p3_fixpoint(adj, F_final)
        dt3 = perf_counter() - t3

        min_depth = 1 if p1_u else (2 if r2["verdict"] == "UNSAT" else (3 if r3["verdict"] == "UNSAT" else ">=4"))
        row = {
            "L": L,
            "n": len(adj),
            "edges": len(edges),
            "F_init_sat": sat_before,
            "F_final_sat": sat_after,
            "p1_unsat": p1_u,
            "p2_fixpoint": r2["verdict"],
            "p2_probes": r2["probes"],
            "p2_restarts": r2["restarts"],
            "p3_fixpoint": r3["verdict"],
            "p3_p2_calls": r3["p2_calls"],
            "p3_restarts": r3["restarts"],
            "min_closure_depth": min_depth,
            "timing_s": {
                "oracle": round(t_o, 5),
                "p1": round(dt1, 5),
                "p2_fp": round(dt2, 5),
                "p3_fp": round(dt3, 5),
            },
        }
        rows.append(row)
        print(
            f"  M*(C_{L:2d}) n={len(adj):2d} e={len(edges):2d} | before={'SAT' if sat_before else 'UNS'} "
            f"after={'SAT' if sat_after else 'UNS'} | P1={str(p1_u):5s} P2-FP={r2['verdict']:7s} "
            f"P3-FP={r3['verdict']:7s} (p2_calls={r3['p2_calls']:3d}) | min_depth={min_depth} | "
            f"t_p3={row['timing_s']['p3_fp']}s",
            flush=True,
        )
    return rows


def verify_sg62_correction():
    print("\n=== 3. SG(6,2) TRIANGLE CORRECTION VERIFICATION ===")
    adj, edges, _ = schrijver_graph(2)
    triangles = []
    n = len(adj)
    for a in range(n):
        for b in range(a + 1, n):
            if not ((adj[a] >> b) & 1):
                continue
            common = adj[a] & adj[b]
            for c in bits(common):
                if c > b:
                    triangles.append((a, b, c))
    all_nbr_bip = all(is_bipartite_subset(adj, adj[u]) for u in range(n))
    info = {
        "n": n,
        "edges": len(edges),
        "triangle_count": len(triangles),
        "sample_triangles": triangles[:3],
        "is_triangle_free": len(triangles) == 0,
        "all_neighbourhoods_bipartite": all_nbr_bip,
        "reason_p2_fp_blind_at_F0": "Each neighbourhood N(u) is a 4-cycle C_4 (bipartite), NOT triangle-free; general Triangle-Free Blindness Theorem remains valid for all triangle-free graphs.",
    }
    print(" ", json.dumps(info), flush=True)
    return info


def hunt_p3_fixpoint_counterexample():
    print("\n=== 4. HUNTING FOR FEASIBLE-PROMISE COUNTEREXAMPLE DEFEATING P3-FIXPOINT ===")
    # Strategy A: Iterated Mycielski M*(Grotzsch) — take Grotzsch (n=11, triangle-free 4-chromatic),
    # build its Mycielski M(Grotzsch) = M_5 (n=23, triangle-free 5-chromatic), omit shadow(0) -> n=22!
    # Wait: M_5 itself is 5-chromatic; what if we take M*(M_4 - e) where M_4 - e is 3-colourable?
    # Let's test:
    #   (1) M*(Grotzsch - e) with shadow(0) omitted: n = 2*11 = 22 (triangle-free!), F_init = {0} union subset -> add v!
    #   (2) Unconditional F=0 on SG(6,2) n=9, Grotzsch n=11, SG(8,3) n=16, Mycielski M_5 n=23 under P3-FIXPOINT!
    #   (3) Feasible-promise search on SG(8,3) - 1 edge (n=16) and Mycielski M_5 - edges (n=23)!
    uncond = []
    for name, adj in [
        ("SG(6,2)_n9", schrijver_graph(2)[0]),
        ("Grotzsch_n11", grotzsch_graph()[0]),
        ("SG(8,3)_n16", schrijver_graph(3)[0]),
        ("Mycielski_M5_n23", mycielski_m5()[0]),
    ]:
        t0 = perf_counter()
        r3 = p3_fixpoint(adj, 0)
        dt = round(perf_counter() - t0, 4)
        uncond.append({"graph": name, "n": len(adj), "F": [], "p3_fixpoint": r3["verdict"], "p2_calls": r3["p2_calls"], "seconds": dt})
        print(f"  Unconditional F=0 | {name:18s} n={len(adj):2d} -> P3-FP={r3['verdict']:7s} (p2_calls={r3['p2_calls']:3d}, {dt}s)", flush=True)

    # Strategy B: Build M*(C_L) with TWO shadows omitted? No, omitting more shadows makes it easier to colour.
    # Instead, build M(Grotzsch - e) (n=23) with shadow(u) omitted -> n=22, OR take M(M*(C_7))?
    # Wait: even cleaner! On SG(8,3) (n=16, UNSAT) and Mycielski M_5 (n=23, UNSAT),
    # if P3-FIXPOINT(SG(8,3), F=0) == UNKNOWN, then take SG(8,3) and attach a 2-vertex gadget,
    # OR simply test M*(C_7) with 1 extra shadow? No: test SG(8,3) - 1 edge (n=16, SAT!) and search small F -> F|{v} UNSAT!
    sg3_adj, sg3_edges, _ = schrijver_graph(3)
    sg3_m1_adj, _ = make_graph(16, sg3_edges[:-1])
    feasible_ce = None

    # First check: if we take SG(8,3) - edge (a,b), forbidding N(a) or forcing a != b?
    # Wait: in SG(8,3) - (a,b), every 3-colouring has c(a) == c(b).
    # If we forbid a from colour 0 (F = {a}) and force b to colour 0 (i.e. forbid N(b)? No, if c(a)=c(b) and c(a)!=0 then c(b)!=0).
    # Better: sample small F masks (size 2..5) on SG(8,3) - 1 edge (n=16) and Mycielski M_5 - 1 edge (n=23)!
    rng = random.Random(2026121603)
    tested_fp_transitions = 0
    for gname, g_adj in [
        ("SG(8,3)_minus1edge_n16", sg3_m1_adj),
    ]:
        n = len(g_adj)
        # Test all pairs/triples F of size 2..3 (quick DSATUR check)
        for _ in range(300):
            k = rng.choice((2, 3, 4))
            vs = rng.sample(range(n), k)
            F = sum(1 << x for x in vs)
            sat_f, _, _ = independent_dsatur_3colour(g_adj, F)
            if not sat_f:
                continue
            for v in range(n):
                if (F >> v) & 1:
                    continue
                Fn = F | (1 << v)
                sat_fn, _, _ = independent_dsatur_3colour(g_adj, Fn)
                if sat_fn:
                    continue
                tested_fp_transitions += 1
                # Check P2-FP first (fast), then P3-FP!
                r2 = p2_fixpoint(g_adj, Fn)
                if r2["verdict"] == "UNSAT":
                    continue
                r3 = p3_fixpoint(g_adj, Fn)
                if r3["verdict"] == "UNKNOWN":
                    feasible_ce = {
                        "graph": gname,
                        "n": n,
                        "F_init": sorted(vs),
                        "added_v": v,
                        "F_final": sorted(vs + [v]),
                        "p2_fixpoint": r2["verdict"],
                        "p3_fixpoint": r3["verdict"],
                        "p3_p2_calls": r3["p2_calls"],
                        "p3_restarts": r3["restarts"],
                        "residual_free": n - (r3["cur_F"] | r3["forced_I"]).bit_count(),
                    }
                    print("  >>> FOUND FEASIBLE-PROMISE COUNTEREXAMPLE TO P3-FIXPOINT:", json.dumps(feasible_ce), flush=True)
                    break
            if feasible_ce:
                break

    # Also test M_2(C_5) = M*(Grotzsch) (n=22, triangle-free!):
    # Take Grötzsch (n=11), build Mycielski M(Grotzsch) minus shadow(0) (n=22), drop edges until SAT at F={0,1} and UNSAT at F={0,1,2}?
    # Even simpler: check if P3-FIXPOINT(SG(8,3), 0) or P3-FIXPOINT(Mycielski_M5, 0) was UNKNOWN!
    if feasible_ce is None:
        # Check Mycielski M_5 (n=23) minus 1 edge? Wait: M_5 is 5-chromatic, so M_5 - 1 edge is STILL 4-chromatic (UNSAT)!
        # What about Grötzsch (n=11, 4-chromatic) -> take a 3-colourable subgraph of Mycielski M_5 by removing apex w (n=22, still 4-chromatic since it contains Grötzsch!).
        # To get a 3-colourable graph whose F_final embeds an UNSAT SG(8,3) core:
        # Take G = M*(SG(6,2) - e)? Or take M(Grötzsch - e) (n=23, 4-chromatic!) with shadow(0) removed -> n=22!
        # Let's test M*(Grötzsch - (9,10)) (n=22, triangle-free!) right now!
        _, gr_e = grotzsch_graph()
        gr_m1_e = [e for e in gr_e if e != (9, 10)]
        # Build M*(G) for G = Grötzsch - (9,10): n = 11, shadows for 1..10 (11..20), apex = 21 -> n=22!
        m_edges = list(gr_m1_e)
        apex = 21
        gr_m1_adj, _ = make_graph(11, gr_m1_e)
        for i in range(1, 11):
            sh = 11 + (i - 1)
            for nb in bits(gr_m1_adj[i]):
                m_edges.append((sh, nb))
            m_edges.append((sh, apex))
        m_adj, _ = make_graph(22, m_edges)
        # Check F = N_G(0) or {0} + N_G(0)
        # In Grötzsch - (9,10), vertex 0 has neighbours in gr_m1_adj[0]
        sat0, _, _ = independent_dsatur_3colour(m_adj, 0)
        print(f"  M*(Grötzsch-(9,10)) n=22 F=0 sat={sat0}", flush=True)
        if sat0:
            # Try forbidding 0 and its neighbours one by one to find a SAT -> UNSAT transition!
            n0 = list(bits(gr_m1_adj[0]))
            F_cur = 1 << 0
            for v in n0:
                sat_cur, _, _ = independent_dsatur_3colour(m_adj, F_cur)
                sat_nxt, _, _ = independent_dsatur_3colour(m_adj, F_cur | (1 << v))
                if sat_cur and not sat_nxt:
                    t0 = perf_counter()
                    r3 = p3_fixpoint(m_adj, F_cur | (1 << v))
                    dt = round(perf_counter() - t0, 4)
                    print(
                        f"  M*(Grötzsch-(9,10)) transition F={list(bits(F_cur))} + v={v} -> UNSAT | "
                        f"P3-FP={r3['verdict']} (p2_calls={r3['p2_calls']}, {dt}s)",
                        flush=True,
                    )
                    if r3["verdict"] == "UNKNOWN":
                        feasible_ce = {
                            "graph": "M*(Grotzsch-(9,10))_n22",
                            "n": 22,
                            "F_init": list(bits(F_cur)),
                            "added_v": v,
                            "F_final": list(bits(F_cur | (1 << v))),
                            "p3_fixpoint": r3["verdict"],
                            "p3_p2_calls": r3["p2_calls"],
                            "p3_restarts": r3["restarts"],
                            "residual_free": 22 - (r3["cur_F"] | r3["forced_I"]).bit_count(),
                            "seconds": dt,
                        }
                    break
                F_cur |= 1 << v

    return {
        "unconditional_f0_under_p3": uncond,
        "tested_sg83_feasible_transitions": tested_fp_transitions,
        "feasible_promise_p3_counterexample": feasible_ce,
    }


def main():
    gpt14 = verify_gpt_14v_exact()
    gen = test_odd_cycle_generalization()
    sg62 = verify_sg62_correction()
    hunt = hunt_p3_fixpoint_counterexample()

    out = {
        "gpt_14v_reproduction": gpt14,
        "odd_cycle_generalization_C5_to_C13": gen,
        "sg62_correction": sg62,
        "p3_counterexample_hunt": hunt,
    }
    out_path = Path(r"D:\projex-x-ophiuchus-p-vs-np\results\p3_fixpoint_and_mycielski_hierarchy.json")
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved to: {out_path}")


if __name__ == "__main__":
    main()
