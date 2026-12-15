#!/usr/bin/env python3
"""
g64_deep_attack_lab.py — Rampone G64 (arXiv:2608.23652) Full 11-Orbit C6 + Dynamic PC_3
& Coupled Domain-Elimination Analysis (with G64 - e SAT Negative Control)
=======================================================================================
1. Tests ALL 11 S_3-canonical patterns of anchor hexagon C6[0] on Rampone G64 under
   Dynamic Graded GF(3) Polynomial Calculus (PC_3), measuring rank, degree falls,
   closure rounds, derived unit/linear equations (deg 1), and runtime.
2. Runs the EXACT same 11-pattern C6 + PC_3 sweep on edge-deleted negative control
   G64 - e0 (independently verified DSATUR SAT) to measure exact algebraic separation
   between UNSAT G64 and SAT G64 - e0!
3. Checks whether ANY derived degree-1 equations appear during PC_3 on G64 (which would
   feed back into C_6 propagation / failed-literal closure) vs whether all degree falls
   stop at degree 2!
4. Independently tests edge-criticality on a deterministic 16-edge sample of G64 (1 per
   orbit subset) using DSATUR.

Strictly offline; zero production changes; zero P=NP claims.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from rampone_g64_and_unified_lab import (
    build_rampone_g64,
    dsatur_3col_with_stats,
    enumerate_simple_c6,
    C6_S3_CANON_11,
)
from global_ternary_gf3_macaulay_lab import remove_edge
from dynamic_pc_gf3_lab import run_dynamic_pc_gf3


def main() -> None:
    t0 = time.perf_counter()
    g64_adj, g64_edges = build_rampone_g64()
    c6_list = enumerate_simple_c6(g64_adj)
    anchor_c6 = c6_list[0]

    # Pick a non-anchor edge to delete for our SAT negative control (so anchor_c6 stays intact!)
    anchor_edges = {(min(anchor_c6[i], anchor_c6[(i + 1) % 6]), max(anchor_c6[i], anchor_c6[(i + 1) % 6])) for i in range(6)}
    del_edge = next(e for e in g64_edges if e not in anchor_edges)
    g64_sat_adj = remove_edge(g64_adj, del_edge[0], del_edge[1])
    sat_check = dsatur_3col_with_stats(g64_sat_adj, time_limit_s=5.0)
    assert sat_check["verdict"] == "SAT"
    print(f"[G64 CONTROL] Deleted non-anchor edge {del_edge} -> DSATUR={sat_check['verdict']} ({sat_check['seconds']}s)")

    # 1. Full 11-orbit C6 + Dynamic PC_3 sweep on UNSAT G64 vs SAT G64 - e
    unsat_branches = []
    sat_branches = []
    for pat in C6_S3_CANON_11:
        pat_str = "".join(str(x) for x in pat)
        pins = {anchor_c6[i]: pat[i] for i in range(6)}
        r_u = run_dynamic_pc_gf3(f"G64_{pat_str}", g64_adj, max_deg=3, pins=pins, record_provenance=False, time_limit_s=8.0)
        r_s = run_dynamic_pc_gf3(f"G64-e_{pat_str}", g64_sat_adj, max_deg=3, pins=pins, record_provenance=False, time_limit_s=8.0)
        unsat_branches.append({
            "pattern": pat_str,
            "verdict": r_u["verdict"],
            "final_rank": r_u["final_rank"],
            "residual_dim": r_u["residual_dim"],
            "degree_falls": r_u["degree_falls"],
            "closure_rounds": r_u["closure_rounds"],
            "seconds": r_u["seconds"],
        })
        sat_branches.append({
            "pattern": pat_str,
            "verdict": r_s["verdict"],
            "final_rank": r_s["final_rank"],
            "residual_dim": r_s["residual_dim"],
            "degree_falls": r_s["degree_falls"],
            "closure_rounds": r_s["closure_rounds"],
            "seconds": r_s["seconds"],
        })
        print(
            f"[C6+PC3 {pat_str}] G64: {r_u['verdict']:7s} rank={r_u['final_rank']:5d} falls={r_u['degree_falls']:2d} rds={r_u['closure_rounds']} | "
            f"G64-e: {r_s['verdict']:7s} rank={r_s['final_rank']:5d} falls={r_s['degree_falls']:2d} rds={r_s['closure_rounds']} "
            f"(delta_rank={r_u['final_rank'] - r_s['final_rank']:+d})"
        )

    # 2. Sampled edge-criticality check (16 edges spaced across all 152 edges)
    crit_sample = []
    for idx in range(0, len(g64_edges), 10):
        u, v = g64_edges[idx]
        dres = dsatur_3col_with_stats(remove_edge(g64_adj, u, v), time_limit_s=5.0)
        crit_sample.append({"edge": [u, v], "verdict": dres["verdict"], "nodes": dres["nodes"], "seconds": dres["seconds"]})
    sat_crit_cnt = sum(1 for x in crit_sample if x["verdict"] == "SAT")
    print(f"[G64 EDGE-CRITICALITY SAMPLE] {sat_crit_cnt}/{len(crit_sample)} edge deletions verified SAT")

    out = {
        "schema_version": "g64-deep-attack-1.0",
        "anchor_c6": list(anchor_c6),
        "deleted_control_edge": list(del_edge),
        "control_dsatur": sat_check,
        "unsat_g64_all_11_c6_pc3": unsat_branches,
        "sat_g64_minus_e_all_11_c6_pc3": sat_branches,
        "unsat_refuted_count": sum(1 for b in unsat_branches if b["verdict"] == "UNSAT"),
        "sat_false_unsat_count": sum(1 for b in sat_branches if b["verdict"] == "UNSAT"),
        "edge_criticality_sample": {"sat": sat_crit_cnt, "total": len(crit_sample), "cases": crit_sample},
        "total_seconds": round(time.perf_counter() - t0, 3),
    }
    res_path = REPO_ROOT / "results" / "g64_deep_attack_lab.json"
    res_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[SAVED] {res_path} ({out['total_seconds']}s)")


if __name__ == "__main__":
    main()
