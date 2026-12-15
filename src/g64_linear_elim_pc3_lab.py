#!/usr/bin/env python3
"""
g64_linear_elim_pc3_lab.py — Iterative GF(3) Linear-Reflection Variable Elimination + PC_3
on Rampone G64 (with SAT Negative Control G64 - (0,24))
==========================================================================================
Directly tests the discovery from commit b0a96c4:
  Dynamic PC_3 on G64 with theta(3,3,3) anchored derives degree-1 GF(3) affine reflection
  equations (e.g. z36 + z40 = 0, z24 + z48 = 0, 1 + z12 + z59 = 0, 2*z12 + z37 = 0).

In standard PC_3, keeping both z_a and z_b alive means substituting z_b = c - z_a across
incident edges requires higher-degree intermediate products.
By explicitly substituting every soundly derived degree-1 affine relation z_hi = linear(z_lo)
directly into the raw GF(3) edge axioms and re-running PC_3 until fixed point:
  - Every step is 100% sound over GF(3).
  - Variable count strictly shrinks at each elimination round.
  - Polynomial degree stays <= 3 (polynomial time per round).

Measures on all 31 S_3-canonical orbits of theta(3,3,3) on G64 AND SAT control G64 - (0,24):
  - Total variables eliminated per orbit
  - Elimination rounds until UNSAT or fixed point
  - Exact verdicts (UNSAT vs UNKNOWN) and zero false global UNSAT check.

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
)
from global_ternary_gf3_macaulay_lab import mon_deg, mul_mon, remove_edge
from dynamic_pc_gf3_lab import (
    build_gf3_axioms_with_pins,
    poly_max_deg,
    poly_mul_var,
)
from g64_coupled_c6_v315_lab import (
    enumerate_s3_orbits_induced,
    find_best_coupled_c6_pair,
)


def poly_add_scaled(dst: Dict[tuple, int], src: Dict[tuple, int], scale: int) -> None:
    if scale % 3 == 0:
        return
    for m, c in src.items():
        nv = (dst.get(m, 0) + scale * c) % 3
        if nv:
            dst[m] = nv
        elif m in dst:
            del dst[m]


def poly_mul(p1: Dict[tuple, int], p2: Dict[tuple, int]) -> Dict[tuple, int]:
    out: Dict[tuple, int] = {}
    for m1, c1 in p1.items():
        for m2, c2 in p2.items():
            mm = mul_mon(m1, m2)
            nv = (out.get(mm, 0) + c1 * c2) % 3
            if nv:
                out[mm] = nv
            elif mm in out:
                del out[mm]
    return out


def substitute_linear_in_poly(
    poly: Dict[tuple, int],
    subs: Dict[int, Dict[tuple, int]],
) -> Dict[tuple, int]:
    """Substitute each eliminated variable v -> linear polynomial subs[v] into poly (mod z_i^3 = z_i)."""
    out: Dict[tuple, int] = {}
    for m, c in poly.items():
        term: Dict[tuple, int] = {(): c % 3}
        for (v, e) in m:
            if v in subs:
                base = subs[v]
                for _ in range(e):
                    term = poly_mul(term, base)
            else:
                term = poly_mul(term, {((v, e),): 1})
        poly_add_scaled(out, term, 1)
    return out


def run_pc3_on_axioms(
    axioms: List[Dict[tuple, int]],
    active_vars: List[int],
    max_deg: int = 3,
    time_limit_s: float = 5.0,
) -> Tuple[str, Dict[tuple, Dict[tuple, int]], int]:
    """Run Dynamic PC_{max_deg} directly on a list of GF(3) axioms over active_vars."""
    t0 = time.perf_counter()
    basis: Dict[tuple, Dict[tuple, int]] = {}
    contra = False
    falls = 0
    cand = 0

    def insert_poly(raw_poly: Dict[tuple, int]) -> Tuple[bool, tuple | None]:
        nonlocal contra, falls, cand
        cand += 1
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
                    falls += 1
                if lead == ():
                    contra = True
                return True, lead
        return False, None

    queue: List[Dict[tuple, int]] = []
    for ax in axioms:
        if not ax:
            continue
        if poly_max_deg(ax) > max_deg:
            continue
        added, lead = insert_poly(ax)
        if added and lead is not None and mon_deg(lead) < max_deg:
            queue.append(basis[lead])
        if contra:
            break

    while queue and not contra:
        next_q: List[Dict[tuple, int]] = []
        for row in queue:
            for v in active_vars:
                if (cand & 511) == 0 and (time.perf_counter() - t0) > time_limit_s:
                    return "TIMEOUT", basis, falls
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

    return ("UNSAT" if contra else "UNKNOWN"), basis, falls


def extract_linear_substitutions(basis: Dict[tuple, Dict[tuple, int]]) -> Dict[int, Dict[tuple, int]]:
    """Extract triangularized degree-1 substitutions z_lead = -tail (mod 3).
    Because `basis` is already echelonized with highest variable as pivot `lead`,
    solving in ascending variable order guarantees acyclic substitutions!"""
    lin_rows: List[Tuple[int, Dict[tuple, int]]] = []
    for lead, row in basis.items():
        if mon_deg(lead) == 1:
            v = lead[0][0]
            # row is 1*z_v + tail = 0 => z_v = -tail (mod 3)
            rhs = {m: (-c) % 3 for m, c in row.items() if m != lead}
            lin_rows.append((v, rhs))

    # Resolve in ascending order of v so no RHS references another eliminated variable
    lin_rows.sort(key=lambda x: x[0])
    subs: Dict[int, Dict[tuple, int]] = {}
    for v, rhs in lin_rows:
        resolved = substitute_linear_in_poly(rhs, subs)
        subs[v] = resolved
    return subs


def run_iter_linear_elim_pc3(
    adj: List[int],
    pins: Dict[int, int],
    max_outer_rounds: int = 10,
) -> Dict[str, object]:
    """Iteratively run PC_3 -> extract deg-1 GF(3) linear substitutions -> substitute -> repeat!"""
    k, var_map, axioms = build_gf3_axioms_with_pins(adj, pins=pins)
    active_vars = list(range(k))
    total_elim = 0
    total_falls = 0
    outer = 0

    for outer in range(1, max_outer_rounds + 1):
        verdict, basis, falls = run_pc3_on_axioms(axioms, active_vars, max_deg=3, time_limit_s=5.0)
        total_falls += falls
        if verdict != "UNKNOWN":
            return {
                "verdict": verdict,
                "outer_rounds": outer,
                "vars_eliminated": total_elim,
                "remaining_vars": len(active_vars),
                "total_falls": total_falls,
                "final_rank": len(basis),
            }
        subs = extract_linear_substitutions(basis)
        if not subs:
            return {
                "verdict": "UNKNOWN",
                "outer_rounds": outer,
                "vars_eliminated": total_elim,
                "remaining_vars": len(active_vars),
                "total_falls": total_falls,
                "final_rank": len(basis),
            }
        total_elim += len(subs)
        active_vars = [v for v in active_vars if v not in subs]
        # Substitute into ALL axioms (and check if any axiom collapses to nonzero constant!)
        new_axioms: List[Dict[tuple, int]] = []
        seen: Set[Tuple[Tuple[tuple, int], ...]] = set()
        for ax in axioms:
            sax = substitute_linear_in_poly(ax, subs)
            if not sax:
                continue
            if len(sax) == 1 and () in sax:
                return {
                    "verdict": "UNSAT",
                    "outer_rounds": outer,
                    "vars_eliminated": total_elim,
                    "remaining_vars": len(active_vars),
                    "total_falls": total_falls,
                    "final_rank": len(basis),
                }
            key = tuple(sorted(sax.items()))
            if key not in seen:
                seen.add(key)
                new_axioms.append(sax)
        axioms = new_axioms

    return {
        "verdict": "UNKNOWN",
        "outer_rounds": outer,
        "vars_eliminated": total_elim,
        "remaining_vars": len(active_vars),
        "total_falls": total_falls,
        "final_rank": len(basis),
    }


def main() -> None:
    t0 = time.perf_counter()
    g64_adj, g64_edges = build_rampone_g64()
    c6_list = enumerate_simple_c6(g64_adj)
    motif_verts, overlap, motif_edges = find_best_coupled_c6_pair(c6_list, g64_adj)
    orbits = enumerate_s3_orbits_induced(g64_adj, motif_verts)

    mset = set(motif_verts)
    del_edge = next(e for e in g64_edges if not (e[0] in mset and e[1] in mset))
    g64_sat_adj = remove_edge(g64_adj, del_edge[0], del_edge[1])
    sat_check = dsatur_3col_with_stats(g64_sat_adj, time_limit_s=5.0)
    assert sat_check["verdict"] == "SAT"

    print(f"=== ITERATIVE LINEAR-ELIMINATION PC_3 ON G64 (31 theta(3,3,3) orbits) ===")
    u_refuted = 0
    s_refuted = 0
    max_elim_u = 0
    max_rounds_u = 0
    rows = []

    for idx, pat in enumerate(orbits):
        pat_str = "".join(str(x) for x in pat)
        pins = {motif_verts[i]: pat[i] for i in range(len(motif_verts))}
        ru = run_iter_linear_elim_pc3(g64_adj, pins)
        rs = run_iter_linear_elim_pc3(g64_sat_adj, pins)
        if ru["verdict"] == "UNSAT":
            u_refuted += 1
        if rs["verdict"] == "UNSAT":
            s_refuted += 1
        max_elim_u = max(max_elim_u, ru["vars_eliminated"])
        max_rounds_u = max(max_rounds_u, ru["outer_rounds"])
        rows.append({"orbit": pat_str, "g64": ru, "g64_minus_e": rs})
        if ru["vars_eliminated"] > 0 or ru["verdict"] == "UNSAT" or idx < 5:
            print(
                f"  [{idx+1:2d}/{len(orbits)} {pat_str}] "
                f"G64={ru['verdict']:7s} (outer={ru['outer_rounds']}, elim={ru['vars_eliminated']:2d}, rem={ru['remaining_vars']:2d}, r={ru['final_rank']:5d}) | "
                f"SAT={rs['verdict']:7s} (outer={rs['outer_rounds']}, elim={rs['vars_eliminated']:2d}, r={rs['final_rank']:5d})"
            )

    g64_global = "UNSAT" if u_refuted == len(orbits) else "UNKNOWN"
    sat_global = "UNSAT" if s_refuted == len(orbits) else "UNKNOWN"
    elapsed = round(time.perf_counter() - t0, 3)

    print("")
    print(f"[SUMMARY] Iterative GF(3) Linear-Elimination + PC_3 ({elapsed}s):")
    print(f"  G64 (UNSAT):   {u_refuted}/{len(orbits)} orbits refuted -> GLOBAL={g64_global}")
    print(f"  G64-e (SAT):   {s_refuted}/{len(orbits)} orbits refuted -> GLOBAL={sat_global} (false_global_unsat={sat_global == 'UNSAT'})")
    print(f"  Max vars eliminated={max_elim_u}, max outer rounds={max_rounds_u}")

    out = {
        "schema_version": "g64-linear-elim-pc3-1.0",
        "motif_verts": motif_verts,
        "orbit_count": len(orbits),
        "g64_orbits_refuted": u_refuted,
        "g64_global_verdict": g64_global,
        "sat_control_orbits_refuted": s_refuted,
        "sat_control_global_verdict": sat_global,
        "false_global_unsat": (sat_global == "UNSAT"),
        "max_vars_eliminated_g64": max_elim_u,
        "max_outer_rounds_g64": max_rounds_u,
        "elapsed_s": elapsed,
        "orbits": rows,
    }
    out_path = REPO_ROOT / "results" / "g64_linear_elim_pc3_lab.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[SAVED] {out_path}")


if __name__ == "__main__":
    main()
