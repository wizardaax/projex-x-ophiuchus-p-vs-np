#!/usr/bin/env python3
"""
g64_virtual_edge_and_pc4_lab.py — Derived-Equation Anatomy, Virtual-Edge C4-Parity Feedback
on Rampone G64, and Unanchored Dynamic PC_4 Probe on Brinkmann
===========================================================================================
Experiment A (Rampone G64):
  1. Runs Dynamic PC_3 on Rampone G64 (and SAT control G64 - (0,24)) under:
     - Single anchor hexagon C_6[0] (11 S_3-canonical orbits)
     - Coupled double-hexagon theta(3,3,3) (31 S_3-canonical orbits)
  2. Extracts EVERY soundly derived low-degree polynomial (deg <= 2) from the reduced GF(3)
     basis and classifies them into exact combinatorial deductions:
     - Forced colour:      z_u = c
     - Forced forbidden:   z_u != c  (univariate quadratic with 2 roots in GF(3))
     - Forced equality:    z_u = z_v (or fixed nonzero shift z_u - z_v = c)
     - NEW Virtual Edge:   (z_u - z_v)^2 = 1 for (u,v) NOT in E(G64)!
  3. Feeds all soundly derived forced colours, forbidden colours, and NEW virtual edges into
     our GF(2) C_4 Global Parity engine to test whether PC_3-derived virtual edges break
     G64's girth-6 barrier and trigger a 0 = 1 (mod 2) contradiction!

Experiment B (Brinkmann, n=21, m=42, girth 5):
  - Tests unanchored Dynamic PC_4 (strict 25s / 2.5M NNZ cap) on Brinkmann and its
    edge-deleted SAT control Brinkmann - (0,1).

Strictly offline; zero production changes; zero P=NP claims.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from rampone_g64_and_unified_lab import (
    build_rampone_g64,
    dsatur_3col_with_stats,
    enumerate_simple_c6,
    C6_S3_CANON_11,
)
from global_c4_parity_lab import canonical_brinkmann_girth5, c4_gf2_parity_test
from global_ternary_gf3_macaulay_lab import mon_deg, remove_edge
from dynamic_pc_gf3_lab import (
    build_gf3_axioms_with_pins,
    poly_max_deg,
    poly_mul_var,
    run_dynamic_pc_gf3,
)
from g64_coupled_c6_v315_lab import (
    enumerate_s3_orbits_induced,
    find_best_coupled_c6_pair,
)


def run_pc3_return_basis(
    adj: List[int],
    pins: Dict[int, int],
    max_deg: int = 3,
    time_limit_s: float = 8.0,
) -> Tuple[str, Dict[tuple, Dict[tuple, int]], Dict[int, int], int, int]:
    """Run Dynamic PC_{max_deg} and return (verdict, basis_polys, var_map, degree_falls, rounds)."""
    t0 = time.perf_counter()
    k, var_map, axioms = build_gf3_axioms_with_pins(adj, pins=pins)
    basis: Dict[tuple, Dict[tuple, int]] = {}
    contra = False
    degree_falls = 0
    total_cand = 0

    def insert_poly(raw_poly: Dict[tuple, int]) -> Tuple[bool, tuple | None]:
        nonlocal contra, degree_falls, total_cand
        total_cand += 1
        row = {m: c % 3 for m, c in raw_poly.items() if c % 3 != 0}
        if not row:
            return False, None
        orig_deg = poly_max_deg(row)
        while row:
            lead = max(row.keys(), key=lambda m: (mon_deg(m), m))
            if lead in basis:
                prow = basis[lead]
                fac = row[lead]
                for m, pv in prow.items():
                    nv = (row.get(m, 0) - fac * pv) % 3
                    if nv:
                        row[m] = nv
                    elif m in row:
                        del row[m]
            else:
                if row[lead] == 2:
                    row = {m: (2 * v) % 3 for m, v in row.items()}
                basis[lead] = row
                if mon_deg(lead) < orig_deg:
                    degree_falls += 1
                if lead == ():
                    contra = True
                return True, lead
        return False, None

    queue: List[Dict[tuple, int]] = []
    for ax in axioms:
        if poly_max_deg(ax) > max_deg:
            continue
        added, lead = insert_poly(ax)
        if added and lead is not None and mon_deg(lead) < max_deg:
            queue.append(basis[lead])
        if contra:
            break

    rounds = 0
    while queue and not contra:
        rounds += 1
        next_q: List[Dict[tuple, int]] = []
        for row in queue:
            for v in range(k):
                if (total_cand & 511) == 0 and (time.perf_counter() - t0) > time_limit_s:
                    return "TIMEOUT", basis, var_map, degree_falls, rounds
                mp = poly_mul_var(row, v)
                if not mp or poly_max_deg(mp) > max_deg:
                    continue
                added, lead = insert_poly(mp)
                if added and lead is not None and mon_deg(lead) < max_deg:
                    next_q.append(basis[lead])
                if contra:
                    break
            if contra:
                break
        queue = next_q

    verdict = "UNSAT" if contra else "UNKNOWN"
    return verdict, basis, var_map, degree_falls, rounds


def analyze_low_deg_basis(
    basis: Dict[tuple, Dict[tuple, int]],
    var_map: Dict[int, int],
    adj: List[int],
) -> Dict[str, object]:
    """Classify all deg <= 2 basis rows into exact combinatorial deductions."""
    inv_var = {idx: u for u, idx in var_map.items()}
    deg1_rows = 0
    deg2_rows = 0
    forced_colors: Dict[int, int] = {}
    forced_forbidden: Dict[int, Set[int]] = {}
    forced_equalities: List[Tuple[int, int, int]] = []  # (u, v, shift) meaning c_u - c_v = shift mod 3
    virtual_edges: Set[Tuple[int, int]] = set()
    other_deg2_bivar = 0
    other_deg2_multi = 0

    deg1_samples: List[str] = []

    for lead, row in basis.items():
        d = mon_deg(lead)
        if d == 1:
            deg1_rows += 1
            if len(deg1_samples) < 8:
                terms = []
                for m, c in sorted(row.items()):
                    if not m:
                        terms.append(str(c))
                    else:
                        vname = f"z{inv_var[m[0][0]]}"
                        terms.append(vname if c == 1 else f"2*{vname}")
                deg1_samples.append(" + ".join(terms) + " = 0")
            vars_in = sorted({v for m in row for (v, _) in m})
            if len(vars_in) == 1:
                vi = vars_in[0]
                u = inv_var[vi]
                # a*z + b = 0 mod 3 -> z = (-b * inv(a)) mod 3
                a = row.get(((vi, 1),), 0)
                b = row.get((), 0)
                if a:
                    val = (-b * a) % 3  # since a in {1,2}, inv(a) == a mod 3
                    forced_colors[u] = val
            elif len(vars_in) == 2:
                v0, v1 = vars_in
                a0 = row.get(((v0, 1),), 0)
                a1 = row.get(((v1, 1),), 0)
                b = row.get((), 0)
                # Check if a0*z0 + a1*z1 + b = 0 gives z0 - z1 = shift (when a0 + a1 == 0 mod 3)
                if (a0 + a1) % 3 == 0:
                    # Multiply by a0 (inv(a0)) -> z0 - z1 + (a0*b) = 0 -> z0 - z1 = (-a0*b) mod 3
                    shift = (-a0 * b) % 3
                    u0, u1 = inv_var[v0], inv_var[v1]
                    forced_equalities.append((u0, u1, shift))
                    if shift != 0:
                        e = (min(u0, u1), max(u0, u1))
                        if not ((adj[e[0]] >> e[1]) & 1):
                            virtual_edges.add(e)
        elif d == 2:
            deg2_rows += 1
            vars_in = sorted({v for m in row for (v, _) in m})
            if len(vars_in) == 1:
                vi = vars_in[0]
                u = inv_var[vi]
                # Evaluate polynomial at z = 0, 1, 2
                c2 = row.get(((vi, 2),), 0)
                c1 = row.get(((vi, 1),), 0)
                c0 = row.get((), 0)
                roots = [z for z in (0, 1, 2) if (c2 * z * z + c1 * z + c0) % 3 == 0]
                if len(roots) == 1:
                    forced_colors[u] = roots[0]
                elif len(roots) == 2:
                    forb = ({0, 1, 2} - set(roots)).pop()
                    forced_forbidden.setdefault(u, set()).add(forb)
            elif len(vars_in) == 2:
                v0, v1 = vars_in
                u0, u1 = inv_var[v0], inv_var[v1]
                # Check if row == (z0 - z1)^2 - 1 = z0^2 + z1^2 + z0*z1 + 2 (mod 3)
                # Evaluate at all 9 pairs (z0, z1) in GF(3)^2
                allowed_same = False
                for z in (0, 1, 2):
                    val = 0
                    for m, c in row.items():
                        term = c
                        for (mv, me) in m:
                            term = (term * ((z if mv == v0 else z) ** me)) % 3
                        val = (val + term) % 3
                    if val == 0:
                        allowed_same = True
                        break
                if not allowed_same:
                    e = (min(u0, u1), max(u0, u1))
                    if not ((adj[e[0]] >> e[1]) & 1):
                        virtual_edges.add(e)
                else:
                    other_deg2_bivar += 1
            else:
                other_deg2_multi += 1

    return {
        "deg1_rows": deg1_rows,
        "deg2_rows": deg2_rows,
        "forced_colors_count": len(forced_colors),
        "forced_forbidden_count": sum(len(s) for s in forced_forbidden.values()),
        "forced_equalities_count": len(forced_equalities),
        "new_virtual_edges_count": len(virtual_edges),
        "other_deg2_bivar": other_deg2_bivar,
        "other_deg2_multi": other_deg2_multi,
        "forced_colors": forced_colors,
        "forced_forbidden": {u: sorted(s) for u, s in forced_forbidden.items()},
        "virtual_edges": sorted(virtual_edges),
        "deg1_samples": deg1_samples,
    }


def check_c4_parity_with_virtual_edges(
    adj: List[int],
    pins: Dict[int, int],
    virtual_edges: List[Tuple[int, int]],
    forced_colors: Dict[int, int],
) -> Dict[str, object]:
    """Augment graph with derived virtual edges + 3 colour-anchor vertices for pins/forced_colors,
    then run exact GF(2) C_4 Global Parity!"""
    n = len(adj)
    # Add 3 anchor vertices n, n+1, n+2 forming a triangle (colours 0, 1, 2)
    aug = list(adj) + [0, 0, 0]
    for a, b in ((n, n + 1), (n + 1, n + 2), (n, n + 2)):
        aug[a] |= (1 << b)
        aug[b] |= (1 << a)
    # Add soundly derived virtual edges
    for u, v in virtual_edges:
        aug[u] |= (1 << v)
        aug[v] |= (1 << u)
    # Connect every pinned/forced vertex u of colour c to the OTHER two colour anchors!
    all_pins = dict(pins)
    all_pins.update(forced_colors)
    for u, c in all_pins.items():
        for other_c in (0, 1, 2):
            if other_c != c:
                anc = n + other_c
                aug[u] |= (1 << anc)
                aug[anc] |= (1 << u)
    return c4_gf2_parity_test(aug, F=0)


def main() -> None:
    t0 = time.perf_counter()
    g64_adj, g64_edges = build_rampone_g64()
    c6_list = enumerate_simple_c6(g64_adj)
    motif_verts, overlap, motif_edges = find_best_coupled_c6_pair(c6_list, g64_adj)
    orbits = enumerate_s3_orbits_induced(g64_adj, motif_verts)

    mset = set(motif_verts)
    del_edge = next(e for e in g64_edges if not (e[0] in mset and e[1] in mset))
    g64_sat_adj = remove_edge(g64_adj, del_edge[0], del_edge[1])

    print("=== EXPERIMENT A: G64 DERIVED-EQUATION ANATOMY + VIRTUAL-EDGE C4 PARITY ===")
    exp_a_rows = []
    g64_c4_refuted = 0
    sat_c4_refuted = 0
    max_virt_g64 = 0
    max_deg1_g64 = 0
    max_forb_g64 = 0

    for idx, pat in enumerate(orbits):
        pat_str = "".join(str(x) for x in pat)
        pins = {motif_verts[i]: pat[i] for i in range(len(motif_verts))}
        vu, bu, vmu, dfu, rdu = run_pc3_return_basis(g64_adj, pins, max_deg=3, time_limit_s=6.0)
        au = analyze_low_deg_basis(bu, vmu, g64_adj)
        c4u = check_c4_parity_with_virtual_edges(g64_adj, pins, au["virtual_edges"], au["forced_colors"])

        vs, bs, vms, dfs, rds = run_pc3_return_basis(g64_sat_adj, pins, max_deg=3, time_limit_s=6.0)
        asat = analyze_low_deg_basis(bs, vms, g64_sat_adj)
        c4s = check_c4_parity_with_virtual_edges(g64_sat_adj, pins, asat["virtual_edges"], asat["forced_colors"])

        if c4u["verdict"] == "UNSAT":
            g64_c4_refuted += 1
        if c4s["verdict"] == "UNSAT":
            sat_c4_refuted += 1
        max_virt_g64 = max(max_virt_g64, au["new_virtual_edges_count"])
        max_deg1_g64 = max(max_deg1_g64, au["deg1_rows"])
        max_forb_g64 = max(max_forb_g64, au["forced_forbidden_count"])

        row_rec = {
            "orbit": pat_str,
            "g64_pc3": vu,
            "g64_deg1": au["deg1_rows"],
            "g64_deg1_samples": au["deg1_samples"],
            "g64_forced_col": au["forced_colors_count"],
            "g64_forced_forb": au["forced_forbidden_count"],
            "g64_forced_eq": au["forced_equalities_count"],
            "g64_virt_edges": au["new_virtual_edges_count"],
            "g64_c4_cycles": c4u["c4_count"],
            "g64_c4_verdict": c4u["verdict"],
            "sat_virt_edges": asat["new_virtual_edges_count"],
            "sat_c4_verdict": c4s["verdict"],
        }
        exp_a_rows.append(row_rec)
        if idx < 8 or c4u["verdict"] == "UNSAT" or au["new_virtual_edges_count"] > 0 or au["deg1_rows"] > 0:
            print(
                f"  [{idx+1:2d}/{len(orbits)} {pat_str}] deg1={au['deg1_rows']:2d} col={au['forced_colors_count']:2d} "
                f"forb={au['forced_forbidden_count']:2d} eq={au['forced_equalities_count']:2d} "
                f"virtE={au['new_virtual_edges_count']:2d} | C4({c4u['c4_count']:3d})={c4u['verdict']:7s} "
                f"| SAT_C4={c4s['verdict']:7s}"
            )

    print(
        f"[EXP A SUMMARY] G64 C4-after-PC3 refuted: {g64_c4_refuted}/{len(orbits)} | "
        f"SAT-control refuted: {sat_c4_refuted}/{len(orbits)} | "
        f"max_deg1={max_deg1_g64}, max_forb={max_forb_g64}, max_virtE={max_virt_g64}"
    )

    print("\n=== EXPERIMENT B: BRINKMANN UNANCHORED DYNAMIC PC_4 (CAP 25s / 2.5M NNZ) ===")
    b_adj, _ = canonical_brinkmann_girth5()
    b_sat_adj = remove_edge(b_adj, 0, 1)
    # Verify Brinkmann - (0,1) is SAT
    b_sat_check = dsatur_3col_with_stats(b_sat_adj, time_limit_s=5.0)
    b_pc4 = run_dynamic_pc_gf3(
        "Brinkmann_unanchored_PC4",
        b_adj,
        max_deg=4,
        pins=None,
        record_provenance=False,
        time_limit_s=25.0,
        max_pivot_nnz=2_500_000,
    )
    print(
        f"  [BRINKMANN PC_4] verdict={b_pc4['verdict']} rank={b_pc4['final_rank']} "
        f"falls={b_pc4['degree_falls']} rounds={b_pc4['closure_rounds']} "
        f"nnz={b_pc4.get('pivot_nnz', b_pc4.get('total_nnz'))} timed_out={b_pc4.get('timed_out')} "
        f"mem_capped={b_pc4.get('mem_capped')} s={b_pc4['seconds']}"
    )

    out = {
        "schema_version": "g64-virtual-edge-and-pc4-1.0",
        "experiment_a_g64_coupled_anatomy": {
            "motif_verts": motif_verts,
            "orbit_count": len(orbits),
            "g64_c4_refuted": g64_c4_refuted,
            "sat_control_c4_refuted": sat_c4_refuted,
            "max_deg1_rows": max_deg1_g64,
            "max_forced_forbidden": max_forb_g64,
            "max_new_virtual_edges": max_virt_g64,
            "orbits": exp_a_rows,
        },
        "experiment_b_brinkmann_unanchored_pc4": {
            "sat_control_dsatur": b_sat_check,
            "pc4_result": b_pc4,
        },
        "total_seconds": round(time.perf_counter() - t0, 3),
    }
    out_path = REPO_ROOT / "results" / "g64_virtual_edge_and_pc4_lab.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[SAVED] {out_path} ({out['total_seconds']}s)")


if __name__ == "__main__":
    main()
