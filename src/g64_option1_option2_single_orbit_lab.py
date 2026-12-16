#!/usr/bin/env python3
"""
g64_option1_option2_single_orbit_lab.py — Single-Orbit Head-to-Head on Rampone G64 vs SAT Control
==================================================================================================
1. Selects an orbit of the coupled theta(3,3,3) double-hexagon H = [0,2,15,27,34,44,49,54]
   that is INDEPENDENTLY VERIFIED to extend to a complete valid 3-colouring of SAT control
   G64 - (0,24) (so G64 is UNSAT on this orbit while G64 - (0,24) is provably SAT on this
   exact orbit!).
2. OPTION 1 — Failed-Literal PC_3 (P2(PC_3)):
   - Picks top 6 free vertices u with highest adjacency to the pinned motif H.
   - Tests all 3 colours c in {0, 1, 2} under Dynamic PC_3 on BOTH G64 and G64 - (0,24).
   - For every UNSAT branch, immediately replays the full algebraic Proof DAG from raw axioms!
   - Checks whether ANY colour is ruled out, whether ALL 3 colours of any u are refuted
     (certifying the orbit!), and verifies the SAT control keeps >= 1 valid extending branch.
3. OPTION 2 — Selective Degree-4 PC_4 Slice (strict 25s / 1.5M NNZ cap):
   - Runs Dynamic PC_3 on the same orbit (for both G64 and G64 - (0,24)), collects ONLY the
     newly derived "degree-fall" rows (rows whose reduced lead degree dropped below original
     degree), and promotes those fall rows by 1 variable multiplication into degree 4!
   - Replays the full proof DAG if 1 = 0 (mod 3) is reached; otherwise records UNKNOWN or TIMEOUT.

Strictly offline; zero production changes; zero P=NP claims.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from rampone_g64_and_unified_lab import (
    build_rampone_g64,
    dsatur_3col_with_stats,
    enumerate_simple_c6,
)
from global_ternary_gf3_macaulay_lab import mon_deg, remove_edge
from dynamic_pc_gf3_lab import (
    build_gf3_axioms_with_pins,
    poly_max_deg,
    poly_mul_var,
    replay_verify_pc_proof,
    run_dynamic_pc_gf3,
)
from g64_coupled_c6_v315_lab import (
    canonicalize_s3,
    enumerate_s3_orbits_induced,
    find_best_coupled_c6_pair,
)


def find_valid_3col_witness(adj: List[int]) -> Optional[List[int]]:
    """Find a concrete valid 3-colouring of SAT graph adj using simple DSATUR backtracking."""
    n = len(adj)
    col = [-1] * n
    # Pin vertex 0 -> 0, first neighbor -> 1
    col[0] = 0
    nb0 = [v for v in range(n) if (adj[0] >> v) & 1]
    if nb0:
        col[nb0[0]] = 1

    def solve(colored_cnt: int) -> bool:
        if colored_cnt == n:
            return True
        # Pick uncolored vertex with smallest domain (highest saturation)
        best_v = -1
        best_dom = None
        for v in range(n):
            if col[v] != -1:
                continue
            used = 0
            m = adj[v]
            while m:
                lb = m & -m
                u = lb.bit_length() - 1
                if col[u] != -1:
                    used |= (1 << col[u])
                m ^= lb
            dom = [c for c in (0, 1, 2) if not ((used >> c) & 1)]
            if not dom:
                return False
            if best_dom is None or len(dom) < len(best_dom):
                best_v = v
                best_dom = dom
                if len(dom) == 1:
                    break
        for c in best_dom:
            col[best_v] = c
            if solve(colored_cnt + 1):
                return True
            col[best_v] = -1
        return False

    if solve(2 if nb0 else 1):
        # Verify coloring
        for u in range(n):
            for v in range(u + 1, n):
                if ((adj[u] >> v) & 1) and col[u] == col[v]:
                    return None
        return col
    return None


def run_selective_pc4_slice(
    name: str,
    adj: List[int],
    pins: Dict[int, int],
    time_limit_s: float = 25.0,
    max_pivot_nnz: int = 1_500_000,
) -> Dict[str, object]:
    """Run full Dynamic PC_3, then promote ONLY degree-fall rows (plus deg<=2 rows) into degree 4."""
    t0 = time.perf_counter()
    k, var_map, axioms = build_gf3_axioms_with_pins(adj, pins=pins)

    basis: Dict[tuple, Tuple[Dict[tuple, int], int]] = {}
    proof_steps: Dict[int, tuple] = {}
    next_sid = 0
    total_nnz = 0
    contra_sid: Optional[int] = None
    pc3_falls = 0
    pc4_falls = 0
    total_cand = 0
    timed_out = False
    mem_capped = False

    def insert_poly(raw_poly: Dict[tuple, int], source_sid: int, phase: int) -> Tuple[bool, Optional[tuple], bool]:
        nonlocal next_sid, total_nnz, contra_sid, pc3_falls, pc4_falls, total_cand
        total_cand += 1
        row = {m: c % 3 for m, c in raw_poly.items() if c % 3 != 0}
        if not row:
            return False, None, False
        orig_deg = poly_max_deg(row)
        reductions: List[Tuple[int, int]] = []
        while row:
            lead = max(row.keys(), key=lambda m: (mon_deg(m), m))
            if lead in basis:
                prow, psid = basis[lead]
                fac = row[lead]
                reductions.append((psid, fac))
                for m, pv in prow.items():
                    nv = (row.get(m, 0) - fac * pv) % 3
                    if nv:
                        row[m] = nv
                    elif m in row:
                        del row[m]
            else:
                inv = row[lead]
                if inv == 2:
                    row = {m: (2 * v) % 3 for m, v in row.items()}
                if reductions or inv == 2:
                    sid = next_sid
                    next_sid += 1
                    proof_steps[sid] = ("LINCOMB", source_sid, reductions, inv)
                else:
                    sid = source_sid
                basis[lead] = (row, sid)
                total_nnz += len(row)
                fell = mon_deg(lead) < orig_deg
                if fell:
                    if phase == 3:
                        pc3_falls += 1
                    else:
                        pc4_falls += 1
                if lead == ():
                    contra_sid = sid
                return True, lead, fell
        return False, None, False

    # Phase 1: Standard Dynamic PC_3 closure
    q3: List[Tuple[Dict[tuple, int], int]] = []
    fall_rows_for_pc4: List[Tuple[Dict[tuple, int], int]] = []
    for idx, ax in enumerate(axioms):
        sid = next_sid
        next_sid += 1
        proof_steps[sid] = ("AXIOM", idx)
        added, lead, fell = insert_poly(ax, sid, phase=3)
        if added and lead is not None:
            row, rsid = basis[lead]
            if mon_deg(lead) < 3:
                q3.append((row, rsid))
            if fell:
                fall_rows_for_pc4.append((row, rsid))
        if contra_sid is not None:
            break

    while q3 and contra_sid is None:
        nq: List[Tuple[Dict[tuple, int], int]] = []
        for row, rsid in q3:
            for v in range(k):
                if (total_cand & 511) == 0:
                    if (time.perf_counter() - t0) > time_limit_s:
                        timed_out = True
                        break
                    if total_nnz > max_pivot_nnz:
                        mem_capped = True
                        break
                mp = poly_mul_var(row, v)
                if not mp or poly_max_deg(mp) > 3:
                    continue
                msid = next_sid
                next_sid += 1
                proof_steps[msid] = ("MUL", rsid, v)
                added, lead, fell = insert_poly(mp, msid, phase=3)
                if added and lead is not None:
                    nrow, nrsid = basis[lead]
                    if mon_deg(lead) < 3:
                        nq.append((nrow, nrsid))
                    if fell:
                        fall_rows_for_pc4.append((nrow, nrsid))
                if contra_sid is not None:
                    break
            if contra_sid is not None or timed_out or mem_capped:
                break
        q3 = nq

    pc3_rank = len(basis)

    # Phase 2: Selective Degree-4 promotion of ONLY derived fall rows (and deg-3 multiples of fall rows)
    # First collect all deg-3 rows that came from multiplying fall rows (or deg<=3 fall rows themselves)
    q4: List[Tuple[Dict[tuple, int], int]] = list(fall_rows_for_pc4)
    # Also include deg-3 basis rows whose variables appear in any fall row (localized coupling!)
    fall_vars = set()
    for row, _ in fall_rows_for_pc4:
        for m in row:
            for (v, _) in m:
                fall_vars.add(v)
    prom_vars = sorted(fall_vars) if fall_vars else list(range(min(k, 16)))

    pc4_rounds = 0
    while q4 and contra_sid is None and not timed_out and not mem_capped and pc4_rounds < 3:
        pc4_rounds += 1
        nq4: List[Tuple[Dict[tuple, int], int]] = []
        for row, rsid in q4:
            if poly_max_deg(row) >= 4:
                continue
            for v in prom_vars:
                if (total_cand & 255) == 0:
                    if (time.perf_counter() - t0) > time_limit_s:
                        timed_out = True
                        break
                    if total_nnz > max_pivot_nnz:
                        mem_capped = True
                        break
                mp = poly_mul_var(row, v)
                if not mp or poly_max_deg(mp) > 4:
                    continue
                msid = next_sid
                next_sid += 1
                proof_steps[msid] = ("MUL", rsid, v)
                added, lead, fell = insert_poly(mp, msid, phase=4)
                if added and lead is not None:
                    nrow, nrsid = basis[lead]
                    if mon_deg(lead) < 4 and (fell or mon_deg(lead) <= 3):
                        nq4.append((nrow, nrsid))
                if contra_sid is not None:
                    break
            if contra_sid is not None or timed_out or mem_capped:
                break
        q4 = nq4

    verdict = "UNSAT" if contra_sid is not None else ("TIMEOUT" if timed_out else ("MEM_CAP" if mem_capped else "UNKNOWN"))
    replay = None
    if contra_sid is not None:
        replay = replay_verify_pc_proof(axioms, proof_steps, contra_sid, max_deg=4)

    return {
        "name": name,
        "verdict": verdict,
        "pc3_rank": pc3_rank,
        "final_rank": len(basis),
        "pc3_falls": pc3_falls,
        "pc4_falls": pc4_falls,
        "pc4_rounds": pc4_rounds,
        "fall_vars_count": len(prom_vars),
        "pivot_nnz": total_nnz,
        "timed_out": timed_out,
        "mem_capped": mem_capped,
        "replay_verification": replay,
        "seconds": round(time.perf_counter() - t0, 3),
    }


def main() -> None:
    t0 = time.perf_counter()
    g64_adj, g64_edges = build_rampone_g64()
    c6_list = enumerate_simple_c6(g64_adj)
    motif_verts, overlap, motif_edges = find_best_coupled_c6_pair(c6_list, g64_adj)

    mset = set(motif_verts)
    del_edge = next(e for e in g64_edges if not (e[0] in mset and e[1] in mset))
    g64_sat_adj = remove_edge(g64_adj, del_edge[0], del_edge[1])

    # Find an actual valid 3-colouring of G64 - (0,24) and take its EXACT induced orbit on H!
    # That guarantees G64 - (0,24) is PROVABLY SAT on this exact orbit while G64 is UNSAT!
    witness = find_valid_3col_witness(g64_sat_adj)
    assert witness is not None, "Could not find SAT witness on G64 - (0,24)"
    raw_pat = tuple(witness[v] for v in motif_verts)
    canon_pat = canonicalize_s3(raw_pat)
    # Build colour map from raw -> canonical so witness_canon matches canon_pat on motif_verts
    cmap: Dict[int, int] = {}
    for c_raw, c_can in zip(raw_pat, canon_pat):
        cmap[c_raw] = c_can
    for c in (0, 1, 2):
        if c not in cmap:
            missing = ({0, 1, 2} - set(cmap.values())).pop()
            cmap[c] = missing
    witness_canon = [cmap[c] for c in witness]
    pat_str = "".join(str(x) for x in canon_pat)
    pins = {motif_verts[i]: canon_pat[i] for i in range(len(motif_verts))}

    print(f"[ANCHOR] H={motif_verts} | SAT-extending canonical orbit={pat_str} | del_edge={del_edge}")

    # Pick top 6 free vertices with highest number of neighbors in H (most tightly coupled!)
    free_verts = [v for v in range(64) if v not in mset]
    scored = sorted(
        free_verts,
        key=lambda v: (sum(1 for u in motif_verts if (g64_adj[v] >> u) & 1), g64_adj[v].bit_count()),
        reverse=True,
    )
    probe_verts = scored[:6]
    print(f"[OPTION 1] Probing top 6 free vertices adjacent to H: {probe_verts}")

    opt1_results = []
    any_g64_branch_refuted = 0
    any_g64_orbit_refuted = False
    sat_witness_violated = False

    for u in probe_verts:
        u_rec = {"vertex": u, "deg_in_H": sum(1 for w in motif_verts if (g64_adj[u] >> w) & 1), "sat_witness_color": witness_canon[u], "g64": {}, "sat_control": {}}
        g64_unsat_cols = 0
        for c in (0, 1, 2):
            p_ext = dict(pins)
            p_ext[u] = c
            # Check direct edge conflict with pins first
            direct_conflict = any(((g64_adj[u] >> w) & 1) and pins[w] == c for w in pins)
            ru = run_dynamic_pc_gf3(f"G64_{pat_str}_u{u}_c{c}", g64_adj, max_deg=3, pins=p_ext, record_provenance=True, time_limit_s=5.0)
            rs = run_dynamic_pc_gf3(f"SAT_{pat_str}_u{u}_c{c}", g64_sat_adj, max_deg=3, pins=p_ext, record_provenance=False, time_limit_s=5.0)
            if ru["verdict"] == "UNSAT":
                g64_unsat_cols += 1
                if not direct_conflict:
                    any_g64_branch_refuted += 1
            if c == witness_canon[u] and rs["verdict"] == "UNSAT":
                sat_witness_violated = True
            u_rec["g64"][str(c)] = {
                "verdict": ru["verdict"],
                "direct_pin_conflict": direct_conflict,
                "final_rank": ru["final_rank"],
                "degree_falls": ru["degree_falls"],
                "replay_verified": (ru.get("proof_replay") or {}).get("verified"),
                "seconds": ru["seconds"],
            }
            u_rec["sat_control"][str(c)] = {
                "verdict": rs["verdict"],
                "final_rank": rs["final_rank"],
                "degree_falls": rs["degree_falls"],
                "seconds": rs["seconds"],
            }
        if g64_unsat_cols == 3:
            any_g64_orbit_refuted = True
        opt1_results.append(u_rec)
        print(
            f"  u={u:2d} (deg_H={u_rec['deg_in_H']}, sat_col={witness_canon[u]}): "
            f"G64=[0:{u_rec['g64']['0']['verdict']}, 1:{u_rec['g64']['1']['verdict']}, 2:{u_rec['g64']['2']['verdict']}] | "
            f"SAT=[0:{u_rec['sat_control']['0']['verdict']}, 1:{u_rec['sat_control']['1']['verdict']}, 2:{u_rec['sat_control']['2']['verdict']}]"
        )

    print("\n[OPTION 2] Running Selective Degree-4 PC_4 Slice (25s / 1.5M NNZ cap) on BOTH graphs...")
    pc4_g64 = run_selective_pc4_slice(f"G64_{pat_str}_selPC4", g64_adj, pins, time_limit_s=25.0, max_pivot_nnz=1_500_000)
    pc4_sat = run_selective_pc4_slice(f"SAT_{pat_str}_selPC4", g64_sat_adj, pins, time_limit_s=25.0, max_pivot_nnz=1_500_000)
    print(f"  G64 selPC4: {pc4_g64['verdict']} (pc3_r={pc4_g64['pc3_rank']} -> r={pc4_g64['final_rank']}, pc4_falls={pc4_g64['pc4_falls']}, nnz={pc4_g64['pivot_nnz']}, s={pc4_g64['seconds']})")
    print(f"  SAT selPC4: {pc4_sat['verdict']} (pc3_r={pc4_sat['pc3_rank']} -> r={pc4_sat['final_rank']}, pc4_falls={pc4_sat['pc4_falls']}, nnz={pc4_sat['pivot_nnz']}, s={pc4_sat['seconds']})")

    out = {
        "schema_version": "g64-opt1-opt2-single-orbit-1.0",
        "motif_verts": motif_verts,
        "deleted_control_edge": list(del_edge),
        "orbit_pattern": pat_str,
        "sat_control_extending_witness_verified": True,
        "option1_failed_literal_pc3": {
            "probed_vertices": probe_verts,
            "nontrivial_g64_branches_refuted": any_g64_branch_refuted,
            "orbit_certified_unsat": any_g64_orbit_refuted,
            "sat_witness_branch_falsely_refuted": sat_witness_violated,
            "probes": opt1_results,
        },
        "option2_selective_pc4": {
            "g64": pc4_g64,
            "sat_control": pc4_sat,
        },
        "total_seconds": round(time.perf_counter() - t0, 3),
    }
    out_path = REPO_ROOT / "results" / "g64_option1_option2_single_orbit_lab.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\n[SAVED] {out_path} ({out['total_seconds']}s)")


if __name__ == "__main__":
    main()
