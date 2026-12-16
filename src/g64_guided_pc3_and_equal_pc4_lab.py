#!/usr/bin/env python3
"""
g64_guided_pc3_and_equal_pc4_lab.py — Guided PC_3 Timeout Resolution + Equal-Product Genuine PC_4
=================================================================================================
Follow-up to commit 4764380 on Rampone G64 vs SAT control G64 - (0,24) (orbit 01100220 on
coupled theta(3,3,3) double-hexagon H = [0,2,15,27,34,44,49,54]):

PART A — Guided PC_3 Timeout Resolution (25s cap):
  Re-runs the two 5s-timeout branches from 4764380:
    1) u=5, c=2
    2) u=13, c=1
  on BOTH G64 and G64 - (0,24) with a 25.0s cap and full Proof DAG replay if UNSAT is reached.

PART B — Genuine Degree-4 PC_4 with Equal Product Budget (Apples-to-Apples):
  Fixes 4764380's Option 2 bug (which only promoted deg<=2 fall rows and stayed in deg<=3).
  Here we:
    1) Run full Dynamic PC_3 to fixed point on BOTH graphs.
    2) Seed GENUINE cubic (deg==3) basis rows touching the guided variables (u=5, u=13, and
       PC_3 degree-fall variables).
    3) Multiply cubic rows by guided variables to produce GENUINE degree-4 candidates
       (poly_max_deg == 4), enforcing the EXACT SAME fixed product budget (N = 15,000 on
       base orbit 01100220, and N = 10,000 on guided branch u=5:c=2) on BOTH G64 and
       G64 - (0,24) so rank growth and degree-4 falls are strictly comparable.
    4) If 1 = 0 (mod 3) is derived, immediately replay-verify the full algebraic Proof DAG.

Strictly offline; zero production changes; zero P=NP claims.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from rampone_g64_and_unified_lab import build_rampone_g64, enumerate_simple_c6
from global_ternary_gf3_macaulay_lab import mon_deg, remove_edge
from dynamic_pc_gf3_lab import (
    build_gf3_axioms_with_pins,
    poly_max_deg,
    poly_mul_var,
    replay_verify_pc_proof,
    run_dynamic_pc_gf3,
)
from g64_coupled_c6_v315_lab import canonicalize_s3, find_best_coupled_c6_pair
from g64_option1_option2_single_orbit_lab import find_valid_3col_witness


def run_equal_budget_genuine_pc4(
    name: str,
    adj: List[int],
    pins: Dict[int, int],
    guided_graph_verts: List[int],
    exact_deg4_product_budget: int = 15_000,
    pc3_time_limit_s: float = 25.0,
    total_time_limit_s: float = 45.0,
    max_pivot_nnz: int = 2_000_000,
) -> Dict[str, object]:
    """
    Phase 1: Full Dynamic PC_3 closure.
    Phase 2: Genuine degree-4 promotion from deg==3 basis rows touching guided/fall variables,
             executing up to exact_deg4_product_budget genuine degree-4 products.
    """
    t0 = time.perf_counter()
    k, var_map, axioms = build_gf3_axioms_with_pins(adj, pins=pins)

    basis: Dict[tuple, Tuple[Dict[tuple, int], int]] = {}
    proof_steps: Dict[int, tuple] = {}
    next_sid = 0
    total_nnz = 0
    contra_sid: Optional[int] = None
    pc3_falls = 0
    pc4_falls = 0
    pc4_fall_to_le2 = 0
    pc4_deg4_pivots = 0
    pc4_le3_pivots = 0
    pc3_cand = 0
    pc4_deg4_candidates = 0
    pc3_timed_out = False
    pc4_timed_out = False
    mem_capped = False

    def insert_poly(raw_poly: Dict[tuple, int], source_sid: int, phase: int) -> Tuple[bool, Optional[tuple], bool]:
        nonlocal next_sid, total_nnz, contra_sid, pc3_falls, pc4_falls, pc4_fall_to_le2
        nonlocal pc4_deg4_pivots, pc4_le3_pivots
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
                ldeg = mon_deg(lead)
                fell = ldeg < orig_deg
                if phase == 3:
                    if fell:
                        pc3_falls += 1
                else:
                    if ldeg == 4:
                        pc4_deg4_pivots += 1
                    else:
                        pc4_le3_pivots += 1
                    if fell:
                        pc4_falls += 1
                        if ldeg <= 2:
                            pc4_fall_to_le2 += 1
                if lead == ():
                    contra_sid = sid
                return True, lead, fell
        return False, None, False

    # Phase 1: Full Dynamic PC_3
    q3: List[Tuple[Dict[tuple, int], int]] = []
    fall_vars: Set[int] = set()
    for idx, ax in enumerate(axioms):
        sid = next_sid
        next_sid += 1
        proof_steps[sid] = ("AXIOM", idx)
        pc3_cand += 1
        added, lead, fell = insert_poly(ax, sid, phase=3)
        if added and lead is not None:
            row, rsid = basis[lead]
            if mon_deg(lead) < 3:
                q3.append((row, rsid))
            if fell:
                for m in row:
                    for (v, _) in m:
                        fall_vars.add(v)
        if contra_sid is not None:
            break

    while q3 and contra_sid is None and not pc3_timed_out and not mem_capped:
        nq: List[Tuple[Dict[tuple, int], int]] = []
        for row, rsid in q3:
            for v in range(k):
                pc3_cand += 1
                if (pc3_cand & 511) == 0:
                    if (time.perf_counter() - t0) > pc3_time_limit_s:
                        pc3_timed_out = True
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
                        for m in nrow:
                            for (vv, _) in m:
                                fall_vars.add(vv)
                if contra_sid is not None:
                    break
            if contra_sid is not None or pc3_timed_out or mem_capped:
                break
        q3 = nq

    pc3_rank = len(basis)
    pc3_seconds = round(time.perf_counter() - t0, 3)

    # Phase 2: Genuine Degree-4 seeding from deg==3 basis rows touching guided_vars
    guided_var_ids: List[int] = sorted(
        {var_map[gv] for gv in guided_graph_verts if gv in var_map} | fall_vars
    )
    guided_set = set(guided_var_ids)

    # Collect cubic (deg == 3) basis rows whose lead monomial touches guided_set,
    # sorted canonically by lead so both graphs traverse comparable cubic seeds.
    cubic_seeds: List[Tuple[tuple, Dict[tuple, int], int]] = []
    for lead, (row, rsid) in basis.items():
        if mon_deg(lead) == 3:
            lead_vars = {v for (v, _) in lead}
            if not guided_set or (lead_vars & guided_set):
                cubic_seeds.append((lead, row, rsid))
    cubic_seeds.sort(key=lambda item: item[0])

    # Multiply cubic seeds by guided_var_ids (and if needed, remaining vars in order)
    # until EXACTLY exact_deg4_product_budget genuine deg-4 products have been tested
    # (or UNSAT / timeout / mem_cap is reached).
    mul_var_order = list(guided_var_ids) + [v for v in range(k) if v not in guided_set]

    if contra_sid is None and not mem_capped:
        for _lead, row, rsid in cubic_seeds:
            if pc4_deg4_candidates >= exact_deg4_product_budget or contra_sid is not None or pc4_timed_out or mem_capped:
                break
            for v in mul_var_order:
                if pc4_deg4_candidates >= exact_deg4_product_budget:
                    break
                if (pc4_deg4_candidates & 255) == 0:
                    if (time.perf_counter() - t0) > total_time_limit_s:
                        pc4_timed_out = True
                        break
                    if total_nnz > max_pivot_nnz:
                        mem_capped = True
                        break
                mp = poly_mul_var(row, v)
                if not mp or poly_max_deg(mp) != 4:
                    continue
                pc4_deg4_candidates += 1
                msid = next_sid
                next_sid += 1
                proof_steps[msid] = ("MUL", rsid, v)
                insert_poly(mp, msid, phase=4)
                if contra_sid is not None:
                    break

    if contra_sid is not None:
        verdict = "UNSAT"
    elif pc4_timed_out or pc3_timed_out:
        verdict = "TIMEOUT"
    elif mem_capped:
        verdict = "MEM_CAP"
    else:
        verdict = "UNKNOWN_BUDGET_REACHED" if pc4_deg4_candidates == exact_deg4_product_budget else "UNKNOWN"

    replay = None
    if contra_sid is not None:
        replay = replay_verify_pc_proof(axioms, proof_steps, contra_sid, max_deg=4)

    return {
        "name": name,
        "verdict": verdict,
        "free_vars": k,
        "pc3_rank": pc3_rank,
        "pc3_falls": pc3_falls,
        "pc3_seconds": pc3_seconds,
        "pc3_timed_out": pc3_timed_out,
        "guided_vars_count": len(guided_var_ids),
        "cubic_seeds_available": len(cubic_seeds),
        "deg4_product_budget": exact_deg4_product_budget,
        "deg4_candidates_processed": pc4_deg4_candidates,
        "deg4_pivots_added": pc4_deg4_pivots,
        "le3_pivots_from_deg4": pc4_le3_pivots,
        "pc4_falls": pc4_falls,
        "pc4_fall_to_le2": pc4_fall_to_le2,
        "final_rank": len(basis),
        "rank_gain_in_pc4": len(basis) - pc3_rank,
        "pivot_nnz": total_nnz,
        "pc4_timed_out": pc4_timed_out,
        "mem_capped": mem_capped,
        "replay_verification": replay,
        "total_seconds": round(time.perf_counter() - t0, 3),
    }


def main() -> None:
    t0 = time.perf_counter()
    g64_adj, g64_edges = build_rampone_g64()
    c6_list = enumerate_simple_c6(g64_adj)
    motif_verts, _overlap, _motif_edges = find_best_coupled_c6_pair(c6_list, g64_adj)

    mset = set(motif_verts)
    del_edge = next(e for e in g64_edges if not (e[0] in mset and e[1] in mset))
    g64_sat_adj = remove_edge(g64_adj, del_edge[0], del_edge[1])

    witness = find_valid_3col_witness(g64_sat_adj)
    assert witness is not None, "Could not find SAT witness on G64 - (0,24)"
    raw_pat = tuple(witness[v] for v in motif_verts)
    canon_pat = canonicalize_s3(raw_pat)
    cmap: Dict[int, int] = {}
    for c_raw, c_can in zip(raw_pat, canon_pat):
        cmap[c_raw] = c_can
    for c in (0, 1, 2):
        if c not in cmap:
            cmap[c] = ({0, 1, 2} - set(cmap.values())).pop()
    witness_canon = [cmap[c] for c in witness]
    pat_str = "".join(str(x) for x in canon_pat)
    pins = {motif_verts[i]: canon_pat[i] for i in range(len(motif_verts))}

    print(f"[ANCHOR] H={motif_verts} | orbit={pat_str} | del_edge={del_edge}")

    # PART A: Resolve the two 5s timeout branches from 4764380 with 25s cap
    print("\n=== PART A: Guided PC_3 Timeout Resolution (25s cap) ===")
    part_a_branches = [(5, 2), (13, 1)]
    part_a_results = []
    for u, c in part_a_branches:
        p_ext = dict(pins)
        p_ext[u] = c
        ru = run_dynamic_pc_gf3(
            f"G64_{pat_str}_u{u}_c{c}_25s",
            g64_adj,
            max_deg=3,
            pins=p_ext,
            record_provenance=True,
            time_limit_s=25.0,
        )
        rs = run_dynamic_pc_gf3(
            f"SAT_{pat_str}_u{u}_c{c}_25s",
            g64_sat_adj,
            max_deg=3,
            pins=p_ext,
            record_provenance=False,
            time_limit_s=25.0,
        )
        rec = {
            "vertex": u,
            "color": c,
            "sat_witness_color": witness_canon[u],
            "g64": {
                "verdict": ru["verdict"],
                "final_rank": ru["final_rank"],
                "degree_falls": ru["degree_falls"],
                "closure_rounds": ru["closure_rounds"],
                "replay_verified": (ru.get("proof_replay") or {}).get("verified"),
                "seconds": ru["seconds"],
            },
            "sat_control": {
                "verdict": rs["verdict"],
                "final_rank": rs["final_rank"],
                "degree_falls": rs["degree_falls"],
                "closure_rounds": rs["closure_rounds"],
                "seconds": rs["seconds"],
            },
        }
        part_a_results.append(rec)
        print(
            f"  u={u:2d} c={c} (sat_col={witness_canon[u]}): "
            f"G64={rec['g64']['verdict']} (r={rec['g64']['final_rank']}, falls={rec['g64']['degree_falls']}, {rec['g64']['seconds']}s, replay={rec['g64']['replay_verified']}) | "
            f"SAT={rec['sat_control']['verdict']} (r={rec['sat_control']['final_rank']}, falls={rec['sat_control']['degree_falls']}, {rec['sat_control']['seconds']}s)"
        )

    # PART B1: Equal-product genuine degree-4 PC_4 on base orbit 01100220 (budget = 15,000 deg-4 products)
    print("\n=== PART B1: Equal-Product Genuine PC_4 on Base Orbit 01100220 (15,000 deg-4 products each) ===")
    guided_verts = [5, 13]
    b1_g64 = run_equal_budget_genuine_pc4(
        f"G64_{pat_str}_eqPC4_15k", g64_adj, pins, guided_verts, exact_deg4_product_budget=15_000
    )
    b1_sat = run_equal_budget_genuine_pc4(
        f"SAT_{pat_str}_eqPC4_15k", g64_sat_adj, pins, guided_verts, exact_deg4_product_budget=15_000
    )
    for tag, r in (("G64", b1_g64), ("SAT", b1_sat)):
        print(
            f"  {tag}: {r['verdict']} | pc3_r={r['pc3_rank']} -> r={r['final_rank']} (+{r['rank_gain_in_pc4']}) | "
            f"deg4_cand={r['deg4_candidates_processed']} deg4_piv={r['deg4_pivots_added']} le3_piv={r['le3_pivots_from_deg4']} "
            f"pc4_falls={r['pc4_falls']} (<=2:{r['pc4_fall_to_le2']}) | nnz={r['pivot_nnz']} | {r['total_seconds']}s"
        )

    # PART B2: Equal-product genuine degree-4 PC_4 on guided branch u=5, c=2 (budget = 10,000 deg-4 products)
    print("\n=== PART B2: Equal-Product Genuine PC_4 on Guided Branch u=5:c=2 (10,000 deg-4 products each) ===")
    pins_u5 = dict(pins)
    pins_u5[5] = 2
    b2_g64 = run_equal_budget_genuine_pc4(
        f"G64_{pat_str}_u5c2_eqPC4_10k", g64_adj, pins_u5, [13], exact_deg4_product_budget=10_000
    )
    b2_sat = run_equal_budget_genuine_pc4(
        f"SAT_{pat_str}_u5c2_eqPC4_10k", g64_sat_adj, pins_u5, [13], exact_deg4_product_budget=10_000
    )
    for tag, r in (("G64", b2_g64), ("SAT", b2_sat)):
        print(
            f"  {tag}: {r['verdict']} | pc3_r={r['pc3_rank']} -> r={r['final_rank']} (+{r['rank_gain_in_pc4']}) | "
            f"deg4_cand={r['deg4_candidates_processed']} deg4_piv={r['deg4_pivots_added']} le3_piv={r['le3_pivots_from_deg4']} "
            f"pc4_falls={r['pc4_falls']} (<=2:{r['pc4_fall_to_le2']}) | nnz={r['pivot_nnz']} | {r['total_seconds']}s"
        )

    out = {
        "schema_version": "g64-guided-pc3-equal-pc4-1.0",
        "motif_verts": motif_verts,
        "deleted_control_edge": list(del_edge),
        "orbit_pattern": pat_str,
        "part_a_pc3_timeout_resolution_25s": part_a_results,
        "part_b1_base_orbit_equal_pc4_15k": {
            "g64": b1_g64,
            "sat_control": b1_sat,
            "equal_candidates_verified": (
                b1_g64["deg4_candidates_processed"] == b1_sat["deg4_candidates_processed"]
            ),
        },
        "part_b2_guided_u5c2_equal_pc4_10k": {
            "g64": b2_g64,
            "sat_control": b2_sat,
            "equal_candidates_verified": (
                b2_g64["deg4_candidates_processed"] == b2_sat["deg4_candidates_processed"]
            ),
        },
        "total_seconds": round(time.perf_counter() - t0, 3),
    }
    out_path = REPO_ROOT / "results" / "g64_guided_pc3_and_equal_pc4_lab.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\n[SAVED] {out_path} ({out['total_seconds']}s)")


if __name__ == "__main__":
    main()
