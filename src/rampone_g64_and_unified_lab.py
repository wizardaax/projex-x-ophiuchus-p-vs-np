"""
Projex X Ophiuchus — Rampone G64 (arXiv:2608.23652) Verification, Combined Pipeline,
Sparse C6 Domain Propagation, Mixed-Prime Winding Analysis & P3-Only Hunt
====================================================================================
Provenance of G64:
  Paper: Glauco Rampone, "Improved bounds for the smallest 4-chromatic graph of girth six"
         arXiv:2608.23652 (24 August 2026)
  Source tarball: https://arxiv.org/src/2608.23652
    SHA-256(source.tar.gz)      = 76b80ec7de840e9d637686868276b16c37381b4caca8ef4eaea7e30a311e2d66
    SHA-256(anc/verify_G64.py)  = 3280827092808f66a0670f793540a5fe96f087990fd7b5c83c13e825a7223372
    SHA-256(anc/record64.json)  = 01894ccbd3bc1e442b807217147194085a9dbd345cfa589a3ae2df0b81e8bdb5
    SHA-256(anc/G64.g6)         = 08fba47932d51977ae3a9105a4decea4b7e5a3788b07115c6af2a0e4b79e0f79

Python 3.10+ stdlib only; isolated from production Xova. No P=NP or P!=NP claim.
"""
from __future__ import annotations

import json
import random
import sys
import time
from collections import Counter, deque
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from futures_projected_solver import (
    bits,
    independent_dsatur_3colour,
    make_graph,
    verify_3colouring,
)
from hidden_zero_prestructure_lab import p1_poly_closure_unsat
from p2_fixpoint_counterexample_hunt import p2_fixpoint
from p3_fixpoint_and_mycielski_hierarchy import p3_fixpoint
from global_c4_parity_lab import c4_gf2_parity_test, enumerate_simple_c4
from c5_pentagon_propagation_lab import (
    c5_anchored_test,
    enumerate_simple_c5,
    standard_csp_ac3_and_sac,
)


# ---------------------------------------------------------------------------
# 1. Exact Rampone G64 construction (copied verbatim from arXiv:2608.23652 anc/verify_G64.py)
# ---------------------------------------------------------------------------
RAMPONE_R = 8
RAMPONE_N = 64
RAMPONE_ORBITS = [
    (0, 15), (0, 24), (0, 49), (0, 60), (1, 5), (1, 22), (1, 38), (1, 42),
    (2, 10), (2, 32), (2, 45), (2, 52), (3, 17), (3, 32), (3, 42), (4, 8),
    (5, 1), (5, 41), (5, 42), (5, 57),
]
RAMPONE_COL4 = [
    0, 0, 0, 0, 0, 0, 2, 0, 3, 0, 0, 0, 3, 0, 3, 3, 2, 1, 0, 0, 2, 1, 0, 2,
    3, 2, 1, 2, 1, 1, 0, 3, 0, 1, 2, 2, 2, 1, 0, 2, 3, 1, 3, 2, 0, 3, 2, 3,
    2, 3, 1, 3, 1, 1, 2, 2, 3, 0, 3, 0, 3, 1, 2, 3,
]


def build_rampone_g64() -> tuple[list[int], list[tuple[int, int]]]:
    edges_set = set()
    for i, t in RAMPONE_ORBITS:
        for j in range(8):
            a = (i + RAMPONE_R * j) % RAMPONE_N
            b = (a + t) % RAMPONE_N
            assert a != b
            edges_set.add((min(a, b), max(a, b)))
    edges = sorted(edges_set)
    adj, _ = make_graph(RAMPONE_N, edges)
    return adj, edges


def count_triangles(adj: list[int]) -> int:
    n = len(adj)
    cnt = 0
    for u in range(n):
        for v in bits(adj[u]):
            if v > u:
                common = adj[u] & adj[v] & ~((1 << (v + 1)) - 1)
                cnt += common.bit_count()
    return cnt


def enumerate_simple_c6(adj: list[int], limit: int = 50000) -> list[tuple[int, int, int, int, int, int]]:
    """Enumerate all distinct simple 6-cycles canonically:
    v0 is min vertex, v1 < v5 are its two neighbours on the cycle.
    """
    n = len(adj)
    cycles = []
    for v0 in range(n):
        gt0 = ~((1 << (v0 + 1)) - 1)
        nbr0 = [v for v in bits(adj[v0] & gt0)]
        for i in range(len(nbr0)):
            v1 = nbr0[i]
            m2 = adj[v1] & gt0
            for v2 in bits(m2):
                m3 = adj[v2] & gt0 & ~(1 << v1)
                for v3 in bits(m3):
                    m4 = adj[v3] & gt0 & ~((1 << v1) | (1 << v2))
                    for v4 in bits(m4):
                        # v5 must be adjacent to v4 and v0, v5 > v1, and distinct from v2, v3
                        m5 = adj[v4] & adj[v0] & ~((1 << (v1 + 1)) - 1) & ~((1 << v2) | (1 << v3))
                        for v5 in bits(m5):
                            cycles.append((v0, v1, v2, v3, v4, v5))
                            if len(cycles) >= limit:
                                return cycles
    return cycles


def shortest_cycle_length(adj: list[int]) -> int:
    n = len(adj)
    best = n + 1
    for s in range(n):
        dist = [-1] * n
        parent = [-1] * n
        dist[s] = 0
        q = deque([s])
        while q:
            u = q.popleft()
            if dist[u] * 2 + 1 >= best:
                continue
            for v in bits(adj[u]):
                if dist[v] == -1:
                    dist[v] = dist[u] + 1
                    parent[v] = u
                    q.append(v)
                elif parent[u] != v:
                    best = min(best, dist[u] + dist[v] + 1)
    return best


def dsatur_3col_with_stats(adj: list[int], time_limit_s: float = 15.0) -> dict:
    """Independent MRV/DSATUR exact 3-colouring solver with node count and timeout."""
    t0 = time.perf_counter()
    n = len(adj)
    dom = [0b111] * n
    col = [-1] * n
    nodes = 0
    timed_out = False

    # Fix vertex 0 to colour 0 and one neighbour of 0 (if any) to colour 1 (S3 symmetry breaking)
    col[0] = 0
    dom[0] = 1
    for v in bits(adj[0]):
        dom[v] &= ~1
    start_assigned = 1
    if adj[0]:
        nbr0 = min(bits(adj[0]))
        col[nbr0] = 1
        dom[nbr0] = 2
        for v in bits(adj[nbr0]):
            dom[v] &= ~2
        start_assigned = 2

    def solve(assigned: int) -> bool:
        nonlocal nodes, timed_out
        if assigned == n:
            return True
        nodes += 1
        if (nodes & 4095) == 0 and (time.perf_counter() - t0) > time_limit_s:
            timed_out = True
            return False
        best_u = -1
        best_sz = 4
        best_deg = -1
        for u in range(n):
            if col[u] != -1:
                continue
            sz = dom[u].bit_count()
            if sz == 0:
                return False
            deg = adj[u].bit_count()
            if sz < best_sz or (sz == best_sz and deg > best_deg):
                best_u, best_sz, best_deg = u, sz, deg
                if sz == 1:
                    break
        u = best_u
        d = dom[u]
        for c in (0, 1, 2):
            bit = 1 << c
            if not (d & bit):
                continue
            col[u] = c
            changed = []
            ok = True
            for v in bits(adj[u]):
                if col[v] == -1 and (dom[v] & bit):
                    dom[v] ^= bit
                    changed.append(v)
                    if dom[v] == 0:
                        ok = False
                        break
            if ok and solve(assigned + 1):
                return True
            for v in changed:
                dom[v] |= bit
            col[u] = -1
            if timed_out:
                return False
        return False

    sat = solve(start_assigned)
    dt = time.perf_counter() - t0
    if timed_out:
        return {"verdict": "TIMEOUT", "nodes": nodes, "seconds": round(dt, 4)}
    return {
        "verdict": "SAT" if sat else "UNSAT",
        "nodes": nodes,
        "seconds": round(dt, 4),
        "valid_colouring": verify_3colouring(adj, col, 0) if sat else None,
    }


# ---------------------------------------------------------------------------
# 2. Sparse C6 Domain Propagation (no full Cartesian materialisation!)
# ---------------------------------------------------------------------------
C6_VALID_66 = [
    c for c in product((0, 1, 2), repeat=6)
    if all(c[i] != c[(i + 1) % 6] for i in range(6))
]
assert len(C6_VALID_66) == 66

# Canonical S_3 representatives of C_6 (fix c[0]=0, c[1]=1; 66 / 6 = 11 patterns)
C6_S3_CANON_11 = [c for c in C6_VALID_66 if c[0] == 0 and c[1] == 1]
assert len(C6_S3_CANON_11) == 11
C6_S3_CANON_IDX = [C6_VALID_66.index(c) for c in C6_S3_CANON_11]


def sparse_c6_anchored_test(
    adj: list[int],
    cycles: list[tuple[int, int, int, int, int, int]],
    include_cross_edges: bool = True,
    anchor_idx: int = 0,
    max_pairs: int = 120000,
    time_limit_s: float = 20.0,
) -> dict:
    """
    Memory-lean sparse C6 domain propagation using 66-bit Python integer domain masks.
    Avoids materialising full 66x66 dense matrices for non-interacting cycle pairs;
    only builds constraints for cycle pairs that share >= 1 vertex (or a cross-edge).
    Even leaner: stores ONLY the overlapping vertex/edge index pairs per pair (i, j),
    and evaluates support bitmasks on-the-fly OR caches compact 66-int masks up to max_pairs.
    """
    t0 = time.perf_counter()
    k = len(cycles)
    if k == 0:
        return {"verdict": "UNKNOWN", "reason": "no_c6", "c6_count": 0}

    # Build sparse interaction graph between C6 cycles
    # Map vertex -> list of (cycle_id, pos_in_cycle)
    v_to_c: list[list[tuple[int, int]]] = [[] for _ in range(len(adj))]
    for cid, cyc in enumerate(cycles):
        for pos, v in enumerate(cyc):
            v_to_c[v].append((cid, pos))

    # Precompute 66-bit masks: for each position p in 0..5 and colour col in 0..2,
    # POS_COL_MASK[p][col] has bit s set iff C6_VALID_66[s][p] == col
    pos_col_mask = [[0, 0, 0] for _ in range(6)]
    for s, pat in enumerate(C6_VALID_66):
        bit = 1 << s
        for p, col in enumerate(pat):
            pos_col_mask[p][col] |= bit

    # For each cycle pair (i, j) with i < j that shares vertices (or cross edges):
    # Store compactly: eq_constraints = [(pi, pj), ...], neq_constraints = [(pi, pj), ...]
    pair_eq: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for v, occs in enumerate(v_to_c):
        L = len(occs)
        for a in range(L):
            ci, pi = occs[a]
            for b in range(a + 1, L):
                cj, pj = occs[b]
                if ci < cj:
                    pair_eq.setdefault((ci, cj), []).append((pi, pj))
                elif cj < ci:
                    pair_eq.setdefault((cj, ci), []).append((pj, pi))

    pair_neq: dict[tuple[int, int], list[tuple[int, int]]] = {}
    if include_cross_edges:
        for u in range(len(adj)):
            for v in bits(adj[u]):
                if u >= v:
                    continue
                for ci, pi in v_to_c[u]:
                    for cj, pj in v_to_c[v]:
                        if ci == cj:
                            continue
                        if ci < cj:
                            pair_neq.setdefault((ci, cj), []).append((pi, pj))
                        else:
                            pair_neq.setdefault((cj, ci), []).append((pj, pi))

    all_pairs = set(pair_eq.keys()) | set(pair_neq.keys())
    t_struct = time.perf_counter() - t0
    if len(all_pairs) > max_pairs:
        return {
            "verdict": "RESOURCE_CAP",
            "c6_count": k,
            "interacting_pairs": len(all_pairs),
            "max_pairs": max_pairs,
            "struct_seconds": round(t_struct, 4),
        }

    # Build sparse adjacency list of constraints (stored ONLY as tiny constraint tuples, NOT 66x66 tables!)
    # For each directed arc (i -> j): store (j, eq_list, neq_list)
    nbrs: list[list[tuple[int, tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]]]] = [[] for _ in range(k)]
    for (ci, cj) in all_pairs:
        eq = tuple(pair_eq.get((ci, cj), ()))
        neq = tuple(pair_neq.get((ci, cj), ()))
        nbrs[ci].append((cj, eq, neq))
        eq_rev = tuple((pj, pi) for (pi, pj) in eq)
        neq_rev = tuple((pj, pi) for (pi, pj) in neq)
        nbrs[cj].append((ci, eq_rev, neq_rev))

    FULL66 = (1 << 66) - 1

    def check_branch(pat_idx: int) -> dict:
        dom = [FULL66] * k
        dom[anchor_idx] = 1 << pat_idx
        q = deque([anchor_idx])
        in_q = [False] * k
        in_q[anchor_idx] = True
        revisions = 0
        elims = 0
        while q:
            if (revisions & 511) == 0 and (time.perf_counter() - t0) > time_limit_s:
                return {"status": "TIMEOUT", "revisions": revisions, "elims": elims}
            ci = q.popleft()
            in_q[ci] = False
            di = dom[ci]
            if di == 0:
                return {"status": "UNSAT", "revisions": revisions, "elims": elims}
            # Precompute which colours are still alive at each pos of ci
            for cj, eq, neq in nbrs[ci]:
                revisions += 1
                dj = dom[cj]
                # Compute union of allowed states in cj supported by AT LEAST ONE state s in di
                # Fast exact bitmask: if single eq constraint, instant; otherwise iterate alive bits of di
                supported_j = 0
                m = di
                while m:
                    lsb = m & -m
                    s = lsb.bit_length() - 1
                    m ^= lsb
                    pat = C6_VALID_66[s]
                    mask_j = dj
                    for pi, pj in eq:
                        mask_j &= pos_col_mask[pj][pat[pi]]
                        if not mask_j:
                            break
                    if mask_j and neq:
                        for pi, pj in neq:
                            mask_j &= ~pos_col_mask[pj][pat[pi]]
                            if not mask_j:
                                break
                    supported_j |= mask_j
                    if supported_j == dj:
                        break
                if supported_j != dj:
                    elims += (dj ^ supported_j).bit_count()
                    dom[cj] = supported_j
                    if supported_j == 0:
                        return {"status": "UNSAT", "revisions": revisions, "elims": elims}
                    if not in_q[cj]:
                        q.append(cj)
                        in_q[cj] = True
        total_alive = sum(d.bit_count() for d in dom)
        return {
            "status": "UNKNOWN",
            "revisions": revisions,
            "elims": elims,
            "alive_total": total_alive,
            "initial_total": 66 * k - 65,
        }

    branch_results = []
    all_unsat = True
    any_timeout = False
    for idx in C6_S3_CANON_IDX:
        pat_str = "".join(str(x) for x in C6_VALID_66[idx])
        r = check_branch(idx)
        r["pattern"] = pat_str
        branch_results.append(r)
        if r["status"] == "TIMEOUT":
            any_timeout = True
            all_unsat = False
            break
        if r["status"] != "UNSAT":
            all_unsat = False
            # Stop early? No, test all 11 patterns unless timeout so we see full elimination stats!
    verdict = "TIMEOUT" if any_timeout else ("UNSAT" if all_unsat else "UNKNOWN")
    return {
        "verdict": verdict,
        "c6_count": k,
        "interacting_pairs": len(all_pairs),
        "anchor_cycle": list(cycles[anchor_idx]),
        "include_cross_edges": include_cross_edges,
        "struct_seconds": round(t_struct, 4),
        "total_seconds": round(time.perf_counter() - t0, 4),
        "branches": branch_results,
    }


# ---------------------------------------------------------------------------
# 3. Cycle Winding & Mixed-Prime Projection Analysis (L = 3, 4, 5, 6, 7)
# ---------------------------------------------------------------------------
def cycle_winding_table() -> list[dict]:
    rows = []
    for L in range(3, 9):
        valid = [c for c in product((0, 1, 2), repeat=L) if all(c[i] != c[(i + 1) % L] for i in range(L))]
        windings = Counter()
        gf2_parities = Counter()
        for c in valid:
            # increment in {+1, -1}
            incs = [1 if (c[(i + 1) % L] - c[i]) % 3 == 1 else -1 for i in range(L)]
            w = sum(incs)
            neg_parity = sum(1 for x in incs if x == -1) % 2
            windings[w] += 1
            gf2_parities[neg_parity] += 1
        rows.append({
            "L": L,
            "valid_3colourings": len(valid),
            "s3_canonical_patterns": len(valid) // 6,
            "allowed_windings": dict(sorted(windings.items())),
            "gf2_neg_parity_counts": dict(sorted(gf2_parities.items())),
            "gf2_parity_forced": len(gf2_parities) == 1,
        })
    return rows


# ---------------------------------------------------------------------------
# 4. Targeted P3-Only Witness Hunt (P3=UNSAT, C4=UNKNOWN, C5=UNKNOWN)
# ---------------------------------------------------------------------------
def targeted_p3_only_hunt() -> dict:
    """Test higher-density random UNSAT graphs (n=10..14, p=0.40..0.55) to see
    whether ANY witness exists where P3=UNSAT while BOTH C4=UNKNOWN and C5=UNKNOWN.
    """
    tested_unsat = 0
    c4_unsat = 0
    c4_miss_p3_unsat = 0
    witnesses = []
    for n, p in [(10, 0.52), (12, 0.45), (14, 0.39)]:
        for seed in range(250):
            rng = random.Random(77000 + n * 1000 + seed)
            adj = [0] * n
            for u in range(n):
                for v in range(u + 1, n):
                    if rng.random() < p:
                        adj[u] |= 1 << v
                        adj[v] |= 1 << u
            if dsatur_3col_with_stats(adj, time_limit_s=1.0)["verdict"] != "UNSAT":
                continue
            tested_unsat += 1
            c4 = c4_gf2_parity_test(adj, 0)
            if c4["verdict"] == "UNSAT":
                c4_unsat += 1
                continue
            p3_v = p3_fixpoint(adj, 0)["verdict"]
            if p3_v != "UNSAT":
                continue
            c4_miss_p3_unsat += 1
            c5 = c5_anchored_test(adj, include_cross_edges=True, F=0, verify_cert=False)
            if c5["verdict"] == "UNKNOWN":
                p2_v = p2_fixpoint(adj, 0)["verdict"]
                edges = [(u, v) for u in range(n) for v in range(u + 1, n) if (adj[u] >> v) & 1]
                witnesses.append({
                    "n": n,
                    "m": len(edges),
                    "seed": 77000 + n * 1000 + seed,
                    "edges": edges,
                    "c4_count": c4["c4_count"],
                    "c5_count": c5["storage"]["c5_count"],
                    "p2_verdict": p2_v,
                    "p3_verdict": p3_v,
                })
                if len(witnesses) >= 3:
                    return {
                        "tested_unsat": tested_unsat,
                        "c4_unsat": c4_unsat,
                        "c4_miss_p3_unsat": c4_miss_p3_unsat,
                        "p3_only_witnesses": witnesses,
                    }
    return {
        "tested_unsat": tested_unsat,
        "c4_unsat": c4_unsat,
        "c4_miss_p3_unsat": c4_miss_p3_unsat,
        "p3_only_witnesses": witnesses,
    }


def main():
    out = {}

    # 1. Build and independently verify Rampone G64
    adj, edges = build_rampone_g64()
    degs = Counter(adj[u].bit_count() for u in range(RAMPONE_N))
    # Connectivity
    vis = {0}
    q = deque([0])
    while q:
        u = q.popleft()
        for v in bits(adj[u]):
            if v not in vis:
                vis.add(v)
                q.append(v)
    # Aut v -> v+8 mod 64
    edge_set = set(edges) | {(b, a) for a, b in edges}
    aut8_ok = all(((a + 8) % 64, (b + 8) % 64) in edge_set for a, b in edges)
    # Girth & short cycles
    c3_cnt = count_triangles(adj)
    c4_list = enumerate_simple_c4(adj)
    c5_list = enumerate_simple_c5(adj)
    t_c6 = time.perf_counter()
    c6_list = enumerate_simple_c6(adj)
    dt_c6 = time.perf_counter() - t_c6
    girth = shortest_cycle_length(adj)
    # chi <= 4 check
    col4_ok = all(RAMPONE_COL4[a] != RAMPONE_COL4[b] for a, b in edges) and set(RAMPONE_COL4) == {0, 1, 2, 3}
    # chi >= 4 independent DSATUR check
    dsatur_res = dsatur_3col_with_stats(adj, time_limit_s=15.0)

    out["rampone_g64_verification"] = {
        "provenance": {
            "paper": "Glauco Rampone, Improved bounds for the smallest 4-chromatic graph of girth six (arXiv:2608.23652, 24 Aug 2026)",
            "source_tar_sha256": "76b80ec7de840e9d637686868276b16c37381b4caca8ef4eaea7e30a311e2d66",
            "verify_g64_py_sha256": "3280827092808f66a0670f793540a5fe96f087990fd7b5c83c13e825a7223372",
            "record64_json_sha256": "01894ccbd3bc1e442b807217147194085a9dbd345cfa589a3ae2df0b81e8bdb5",
            "g64_g6_sha256": "08fba47932d51977ae3a9105a4decea4b7e5a3788b07115c6af2a0e4b79e0f79",
        },
        "n": RAMPONE_N,
        "m": len(edges),
        "degree_distribution": dict(sorted(degs.items())),
        "connected": len(vis) == RAMPONE_N,
        "aut_shift8_verified": aut8_ok,
        "c3_count": c3_cnt,
        "c4_count": len(c4_list),
        "c5_count": len(c5_list),
        "c6_count": len(c6_list),
        "c6_enum_seconds": round(dt_c6, 4),
        "girth": girth,
        "chi_le_4_verified": col4_ok,
        "independent_dsatur_3col": dsatur_res,
    }
    print(
        f"[G64 VERIFY] n={RAMPONE_N} m={len(edges)} degs={dict(sorted(degs.items()))} "
        f"girth={girth} C3={c3_cnt} C4={len(c4_list)} C5={len(c5_list)} C6={len(c6_list)} ({dt_c6:.3f}s) "
        f"chi<=4:{col4_ok} DSATUR={dsatur_res}"
    )

    # 2. Run EXISTING COMBINED PIPELINE on Rampone G64 (F = 0)
    t_p1 = time.perf_counter()
    p1_unsat, p1_F, _ = p1_poly_closure_unsat(adj, 0)
    dt_p1 = time.perf_counter() - t_p1

    t_p2 = time.perf_counter()
    p2_res = p2_fixpoint(adj, 0)
    p2_v, p2_F = p2_res["verdict"], p2_res["cur_F"]
    dt_p2 = time.perf_counter() - t_p2

    t_p3 = time.perf_counter()
    p3_res = p3_fixpoint(adj, 0)
    p3_v, p3_F = p3_res["verdict"], p3_res["cur_F"]
    dt_p3 = time.perf_counter() - t_p3

    c4_res = c4_gf2_parity_test(adj, 0)
    c5_res = c5_anchored_test(adj, include_cross_edges=True, F=0, verify_cert=False)
    csp_res = standard_csp_ac3_and_sac(adj)

    out["rampone_g64_existing_pipeline"] = {
        "P1": {"verdict": "UNSAT" if p1_unsat else "UNKNOWN", "seconds": round(dt_p1, 5)},
        "P2_FIXPOINT": {"verdict": p2_v, "deduced_F_size": p2_F.bit_count(), "seconds": round(dt_p2, 5)},
        "P3_FIXPOINT": {"verdict": p3_v, "deduced_F_size": p3_F.bit_count(), "seconds": round(dt_p3, 5)},
        "C4_PARITY": {"verdict": c4_res["verdict"], "c4_count": c4_res["c4_count"], "seconds": c4_res["timing_s"]["total"]},
        "C5_PROPAGATION": {"verdict": c5_res["verdict"], "c5_count": c5_res["storage"]["c5_count"], "seconds": c5_res["timing_s"]["total"]},
        "VERTEX_AC3_SAC": csp_res,
    }
    print(
        f"[G64 PIPELINE] P1={'UNSAT' if p1_unsat else 'UNKNOWN'} ({dt_p1:.4f}s) | "
        f"P2={p2_v} ({dt_p2:.4f}s) | P3={p3_v} ({dt_p3:.4f}s) | "
        f"C4={c4_res['verdict']} | C5={c5_res['verdict']} | CSP={csp_res}"
    )

    # 3. Cycle Winding & Mixed-Prime Projection Table (L=3..8)
    wtab = cycle_winding_table()
    out["cycle_winding_projection_table"] = wtab
    for row in wtab:
        print(
            f"[WINDING L={row['L']}] valid={row['valid_3colourings']:4d} S3={row['s3_canonical_patterns']:3d} "
            f"windings={row['allowed_windings']} gf2_forced={row['gf2_parity_forced']}"
        )

    # 4. Sparse C6 Domain Propagation on Rampone G64 (with strict resource cap)
    c6_shared = sparse_c6_anchored_test(adj, c6_list, include_cross_edges=False, anchor_idx=0, max_pairs=150000, time_limit_s=20.0)
    out["rampone_g64_sparse_c6_shared"] = c6_shared
    print(
        f"[G64 SPARSE C6 shared] verdict={c6_shared['verdict']} c6={c6_shared['c6_count']} "
        f"pairs={c6_shared.get('interacting_pairs')} t={c6_shared.get('total_seconds', c6_shared.get('struct_seconds'))}s"
    )
    if c6_shared["verdict"] not in ("UNSAT", "RESOURCE_CAP"):
        c6_cross = sparse_c6_anchored_test(adj, c6_list, include_cross_edges=True, anchor_idx=0, max_pairs=150000, time_limit_s=12.0)
        out["rampone_g64_sparse_c6_cross"] = c6_cross
        print(
            f"[G64 SPARSE C6 cross ] verdict={c6_cross['verdict']} c6={c6_cross['c6_count']} "
            f"pairs={c6_cross.get('interacting_pairs')} t={c6_cross.get('total_seconds', c6_cross.get('struct_seconds'))}s"
        )

    # 5. Targeted P3-Only Witness Hunt
    p3_hunt = targeted_p3_only_hunt()
    out["targeted_p3_only_hunt"] = p3_hunt
    print(
        f"[P3-ONLY HUNT] tested_unsat={p3_hunt['tested_unsat']} c4_unsat={p3_hunt['c4_unsat']} "
        f"c4_miss_p3_unsat={p3_hunt['c4_miss_p3_unsat']} p3_only_witnesses={len(p3_hunt['p3_only_witnesses'])}"
    )

    res_path = Path(__file__).resolve().parent.parent / "results" / "rampone_g64_and_unified_lab.json"
    res_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[SAVED] {res_path}")


if __name__ == "__main__":
    main()
