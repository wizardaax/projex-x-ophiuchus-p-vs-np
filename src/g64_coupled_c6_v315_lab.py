#!/usr/bin/env python3
"""
g64_coupled_c6_v315_lab.py — Coupled-Hexagon (C_6 U C_6') + Dynamic PC_3 Lab on Rampone G64
===========================================================================================
Tests Xova's V315 additive sign-exposure hypothesis on Rampone's 64-vertex girth-6
4-chromatic graph G64 (arXiv:2608.23652):

1. Finds the tightest coupled hexagon pairs (C_6 U C_6') in G64 (sharing 3, 2, or 1 edges,
   i.e., 8-, 9-, or 10-vertex induced subgraphs).
2. Enumerates the COMPLETE S_3-canonical 3-colouring orbit partition of the induced subgraph
   H = G64[V(C_6) U V(C_6')] (100% sound & complete partition — no valid colouring omitted).
3. Runs Dynamic Graded GF(3) Polynomial Calculus (PC_3) on EVERY canonical orbit of H
   for BOTH:
     - UNSAT Rampone G64
     - SAT edge-deleted negative control G64 - e (e outside H, DSATUR-verified SAT)
4. Reports:
   - Exact number of orbits refuted vs surviving UNKNOWN on G64 and G64 - e
   - Exact rank, degree falls, closure rounds, runtime per orbit
   - Whether coupled C_6 U C_6' + PC_3 refutes ANY or ALL orbits of G64 (zero false UNSAT
     on G64 - e), or whether residual UNKNOWN orbits survive.

Strictly offline; zero production changes; zero P=NP claims.
"""
from __future__ import annotations

import itertools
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
from global_ternary_gf3_macaulay_lab import remove_edge
from dynamic_pc_gf3_lab import run_dynamic_pc_gf3


def canonicalize_s3(coloring: Tuple[int, ...]) -> Tuple[int, ...]:
    """Canonicalize a 3-colouring tuple under S_3 colour permutations (first seen = 0,1,2)."""
    mapping: Dict[int, int] = {}
    nxt = 0
    out = []
    for c in coloring:
        if c not in mapping:
            mapping[c] = nxt
            nxt += 1
        out.append(mapping[c])
    return tuple(out)


def enumerate_s3_orbits_induced(adj: List[Set[int]], verts: List[int]) -> List[Tuple[int, ...]]:
    """Exact complete enumeration of S_3-canonical proper 3-colourings of G[verts]."""
    k = len(verts)
    pos = {v: i for i, v in enumerate(verts)}
    local_adj = [[] for _ in range(k)]
    for i, u in enumerate(verts):
        for j in range(i):
            if (adj[u] >> verts[j]) & 1:
                local_adj[i].append(j)

    orbits: Set[Tuple[int, ...]] = set()
    col = [-1] * k

    def dfs(idx: int, used_max: int) -> None:
        if idx == k:
            orbits.add(tuple(col))
            return
        # Symmetry breaking on-the-fly: colour at idx can be 0..min(2, used_max + 1)
        limit = min(2, used_max + 1)
        for c in range(limit + 1):
            bad = False
            for nb in local_adj[idx]:
                if col[nb] == c:
                    bad = True
                    break
            if not bad:
                col[idx] = c
                dfs(idx + 1, max(used_max, c))
                col[idx] = -1

    dfs(0, -1)
    return sorted(orbits)


def find_best_coupled_c6_pair(c6_list: List[Tuple[int, ...]], adj: List[Set[int]]) -> Tuple[List[int], int, int]:
    """Find a coupled pair of hexagons (C6_a, C6_b) maximizing vertex overlap (smallest union)."""
    best_union: List[int] = []
    best_overlap = -1
    best_edges = -1
    c6_sets = [set(c) for c in c6_list]
    n_c6 = len(c6_list)
    for i in range(n_c6):
        si = c6_sets[i]
        for j in range(i + 1, n_c6):
            ov = len(si & c6_sets[j])
            if ov >= 3 and ov >= best_overlap:
                u = sorted(si | c6_sets[j])
                umask = 0
                for v in u:
                    umask |= (1 << v)
                ecnt = sum((adj[v] & umask).bit_count() for v in u) // 2
                if ov > best_overlap or (ov == best_overlap and ecnt > best_edges):
                    best_overlap = ov
                    best_edges = ecnt
                    best_union = u
    return best_union, best_overlap, best_edges


def main() -> None:
    t0 = time.perf_counter()
    g64_adj, g64_edges = build_rampone_g64()
    c6_list = enumerate_simple_c6(g64_adj)
    motif_verts, overlap, motif_edges = find_best_coupled_c6_pair(c6_list, g64_adj)
    orbits = enumerate_s3_orbits_induced(g64_adj, motif_verts)

    print(
        f"[COUPLED C6 MOTIF] |V(H)|={len(motif_verts)}, overlap={overlap}, "
        f"|E(H)|={motif_edges}, S3-canonical orbits={len(orbits)}"
    )
    print(f"  verts={motif_verts}")

    # Pick a non-motif edge to delete for our SAT negative control
    mset = set(motif_verts)
    del_edge = next(e for e in g64_edges if not (e[0] in mset and e[1] in mset))
    g64_sat_adj = remove_edge(g64_adj, del_edge[0], del_edge[1])
    sat_check = dsatur_3col_with_stats(g64_sat_adj, time_limit_s=5.0)
    assert sat_check["verdict"] == "SAT"
    print(f"[SAT CONTROL] Deleted {del_edge} -> DSATUR={sat_check['verdict']} ({sat_check['seconds']}s)")

    # Run Dynamic PC_3 on EVERY S_3-canonical orbit of the coupled motif
    unsat_rows = []
    sat_rows = []
    u_refuted = 0
    s_refuted = 0
    t_loop = time.perf_counter()

    for idx, pat in enumerate(orbits):
        pat_str = "".join(str(x) for x in pat)
        pins = {motif_verts[i]: pat[i] for i in range(len(motif_verts))}
        ru = run_dynamic_pc_gf3(f"G64_H_{pat_str}", g64_adj, max_deg=3, pins=pins, record_provenance=False, time_limit_s=6.0)
        rs = run_dynamic_pc_gf3(f"G64e_H_{pat_str}", g64_sat_adj, max_deg=3, pins=pins, record_provenance=False, time_limit_s=6.0)
        if ru["verdict"] == "UNSAT":
            u_refuted += 1
        if rs["verdict"] == "UNSAT":
            s_refuted += 1
        unsat_rows.append({
            "orbit_idx": idx,
            "pattern": pat_str,
            "verdict": ru["verdict"],
            "final_rank": ru["final_rank"],
            "degree_falls": ru["degree_falls"],
            "closure_rounds": ru["closure_rounds"],
            "seconds": ru["seconds"],
        })
        sat_rows.append({
            "orbit_idx": idx,
            "pattern": pat_str,
            "verdict": rs["verdict"],
            "final_rank": rs["final_rank"],
            "degree_falls": rs["degree_falls"],
            "closure_rounds": rs["closure_rounds"],
            "seconds": rs["seconds"],
        })
        if idx < 10 or ru["verdict"] == "UNSAT" or rs["verdict"] == "UNSAT":
            print(
                f"  [{idx+1:2d}/{len(orbits)} {pat_str}] G64={ru['verdict']:7s} (r={ru['final_rank']:5d}, f={ru['degree_falls']:2d}) | "
                f"G64-e={rs['verdict']:7s} (r={rs['final_rank']:5d}, f={rs['degree_falls']:2d}) "
                f"delta={ru['final_rank'] - rs['final_rank']:+d}"
            )

    # Note: on SAT G64-e, an individual orbit CAN legitimately be UNSAT if no colouring of G64-e
    # extends that specific orbit! Global false UNSAT only occurs if ALL orbits return UNSAT.
    g64_global = "UNSAT" if u_refuted == len(orbits) else "UNKNOWN"
    sat_global = "UNSAT" if s_refuted == len(orbits) else "UNKNOWN"
    deltas = [u["final_rank"] - s["final_rank"] for u, s in zip(unsat_rows, sat_rows)]

    print("")
    print(f"[SUMMARY] Coupled C6+C6' (|V|={len(motif_verts)}, {len(orbits)} orbits) + Dynamic PC_3:")
    print(f"  G64 (UNSAT):   {u_refuted}/{len(orbits)} orbits refuted -> GLOBAL={g64_global}")
    print(f"  G64-e (SAT):   {s_refuted}/{len(orbits)} orbits refuted -> GLOBAL={sat_global} (false_global_unsat={sat_global == 'UNSAT'})")
    print(f"  Rank gap G64 - (G64-e): min={min(deltas):+d}, max={max(deltas):+d}, positive_on={sum(1 for d in deltas if d > 0)}/{len(deltas)}")
    print(f"  Elapsed: {time.perf_counter() - t0:.2f}s (loop {time.perf_counter() - t_loop:.2f}s)")

    out = {
        "schema_version": "g64-coupled-c6-v315-1.0",
        "motif_verts": motif_verts,
        "motif_overlap": overlap,
        "motif_edges": motif_edges,
        "orbit_count": len(orbits),
        "deleted_control_edge": list(del_edge),
        "control_dsatur": sat_check,
        "g64_orbits_refuted": u_refuted,
        "g64_global_verdict": g64_global,
        "sat_control_orbits_refuted": s_refuted,
        "sat_control_global_verdict": sat_global,
        "false_global_unsat": (sat_global == "UNSAT"),
        "rank_gap_min": min(deltas),
        "rank_gap_max": max(deltas),
        "rank_gap_positive_count": sum(1 for d in deltas if d > 0),
        "g64_orbits": unsat_rows,
        "sat_control_orbits": sat_rows,
        "total_seconds": round(time.perf_counter() - t0, 3),
    }
    out_path = REPO_ROOT / "results" / "g64_coupled_c6_v315_lab.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[SAVED] {out_path}")


if __name__ == "__main__":
    main()
