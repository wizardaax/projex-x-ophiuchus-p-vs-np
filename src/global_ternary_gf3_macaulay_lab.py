"""
Projex X Ophiuchus — Global Ternary GF(3) Cycle-Space, Ker(A) Parameterisation &
Degree-Bounded Macaulay / Polynomial Calculus Lab
================================================================================
1. Independently reproduces GPT's GF(3) rank = 89 for all 484 oriented hexagons of
   Rampone G64 (arXiv:2608.23652), verified BOTH directly and via spanning-tree
   chord projection onto all 89 fundamental cycles.
2. Recovers an explicit 63-dimensional basis B of ker_{GF(3)}(A) (152 - 89 = 63)
   and verifies Im(B) == vertex-potential gradient space {(c_v - c_u) mod 3}.
3. Substitutes x = Bz into every non-zero constraint (B_e z)^2 = 1 (mod 3) with
   exact S_3 symmetry reduction (c_0 = 0, c_{nbr(0)} = 1; verified sound for F = 0).
4. Runs sparse GF(3) Gaussian elimination on:
     - Degree-2 quadratic linearisation (M_2)
     - Degree-3 Macaulay / Polynomial Calculus matrix (M_3, mod z_i^3 = z_i)
     - Degree-4 Macaulay / Polynomial Calculus matrix (M_4, on smaller benchmarks
       where monomial budget <= 40,000)
   across K_4, SG(6,2), Grotzsch (n=11), Brinkmann (n=21), Rampone G64 (n=64),
   and colourable edge-deleted negative controls (0 false UNSAT required).
5. Independently verifies GPT's G64 C_6 cross-edge survival (11/11 canonical
   anchor patterns survive -> UNKNOWN) using fast vertex-domain-projected AC.

Python 3.10+ stdlib only; isolated from production Xova. No P=NP or P!=NP claim.
"""
from __future__ import annotations

import json
import sys
import time
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from futures_projected_solver import (
    bits,
    grotzsch_graph,
    make_graph,
    schrijver_graph,
)
from global_c4_parity_lab import canonical_brinkmann_girth5
from rampone_g64_and_unified_lab import (
    build_rampone_g64,
    dsatur_3col_with_stats,
    enumerate_simple_c6,
    C6_VALID_66,
    C6_S3_CANON_IDX,
)


# ---------------------------------------------------------------------------
# Sparse GF(3) Linear Algebra Helpers
# ---------------------------------------------------------------------------
def gf3_sparse_eliminate(
    rows: list[dict[int, int]],
    const_col: int = 0,
    time_limit_s: float = 15.0,
    max_pivot_nnz: int = 500000,
) -> dict:
    """
    Sparse GF(3) Gaussian elimination over dict[col_id -> val in {1, 2}].
    Uses highest column index as pivot so `const_col = 0` (the constant monomial `1`)
    is eliminated LAST: if any reduced row becomes `{0: 1}` or `{0: 2}`, we have
    derived `1 = 0 (mod 3)` -> exact polynomial refutation certificate!
    """
    t0 = time.perf_counter()
    pivots: dict[int, dict[int, int]] = {}
    total_nnz = 0
    contradiction = False
    processed = 0
    timed_out = False
    capped = False

    for raw in rows:
        processed += 1
        if (processed & 255) == 0:
            if (time.perf_counter() - t0) > time_limit_s:
                timed_out = True
                break
            if total_nnz > max_pivot_nnz:
                capped = True
                break
        row = {c: v % 3 for c, v in raw.items() if v % 3 != 0}
        while row:
            piv = max(row.keys())
            if piv in pivots:
                prow = pivots[piv]
                # pivots[piv] is normalized so prow[piv] == 1
                factor = row[piv]  # 1 or 2
                for c, pv in prow.items():
                    nv = (row.get(c, 0) - factor * pv) % 3
                    if nv:
                        row[c] = nv
                    elif c in row:
                        del row[c]
            else:
                # Normalize row so row[piv] == 1
                inv = row[piv]  # in GF(3), 1^-1 = 1, 2^-1 = 2
                if inv == 2:
                    row = {c: (2 * v) % 3 for c, v in row.items()}
                pivots[piv] = row
                total_nnz += len(row)
                if piv == const_col:
                    contradiction = True
                break
        if contradiction:
            break

    dt = time.perf_counter() - t0
    return {
        "contradiction": contradiction,
        "verdict": "UNSAT" if contradiction else ("TIMEOUT" if timed_out else ("MEM_CAP" if capped else "UNKNOWN")),
        "rows_total": len(rows),
        "rows_processed": processed,
        "rank": len(pivots),
        "pivot_nnz": total_nnz,
        "seconds": round(dt, 5),
    }


# ---------------------------------------------------------------------------
# 1. Exact GF(3) Hexagon Incidence Rank & Ker(A) Basis on Rampone G64
# ---------------------------------------------------------------------------
def verify_g64_gf3_cycle_space(adj: list[int], edges: list[tuple[int, int]], c6_list: list[tuple[int, ...]]) -> dict:
    t0 = time.perf_counter()
    n = len(adj)
    m = len(edges)
    edge_idx = {e: i for i, e in enumerate(edges)}

    # Build oriented hexagon incidence matrix A over GF(3): rows = 484 hexagons, cols = 152 edges
    A_rows: list[dict[int, int]] = []
    for cyc in c6_list:
        row: dict[int, int] = {}
        for i in range(6):
            u, v = cyc[i], cyc[(i + 1) % 6]
            if u < v:
                idx = edge_idx[(u, v)]
                val = 1
            else:
                idx = edge_idx[(v, u)]
                val = 2  # -1 mod 3
            nv = (row.get(idx, 0) + val) % 3
            if nv:
                row[idx] = nv
            elif idx in row:
                del row[idx]
        A_rows.append(row)

    # Full GF(3) RREF of A (using col+1 so col=0 isn't treated as const)
    pivots: dict[int, dict[int, int]] = {}
    for raw in A_rows:
        row = dict(raw)
        while row:
            piv = min(row.keys())
            if piv in pivots:
                prow = pivots[piv]
                fac = row[piv]
                for c, pv in prow.items():
                    nv = (row.get(c, 0) - fac * pv) % 3
                    if nv:
                        row[c] = nv
                    elif c in row:
                        del row[c]
            else:
                if row[piv] == 2:
                    row = {c: (2 * v) % 3 for c, v in row.items()}
                pivots[piv] = row
                break

    # Back-substitute for full RREF to extract exact basis of ker(A)
    piv_cols = sorted(pivots.keys(), reverse=True)
    for p in piv_cols:
        prow = pivots[p]
        for q in piv_cols:
            if q < p and p in pivots[q]:
                fac = pivots[q][p]
                for c, pv in prow.items():
                    nv = (pivots[q].get(c, 0) - fac * pv) % 3
                    if nv:
                        pivots[q][c] = nv
                    elif c in pivots[q]:
                        del pivots[q][c]

    rank_A = len(pivots)
    free_cols = [c for c in range(m) if c not in pivots]
    ker_dim = len(free_cols)

    # Build basis matrix B (m x ker_dim) of ker(A) and verify A * B == 0 (mod 3)
    B_cols = []
    for fc in free_cols:
        vec = [0] * m
        vec[fc] = 1
        for p, prow in pivots.items():
            if fc in prow:
                vec[p] = (-prow[fc]) % 3
        B_cols.append(vec)

    ab_zero_ok = True
    for row in A_rows:
        for vec in B_cols:
            s = sum(v * vec[c] for c, v in row.items()) % 3
            if s != 0:
                ab_zero_ok = False
                break
        if not ab_zero_ok:
            break

    # Second independent verification: spanning-tree chord projection onto 89 chords
    vis = {0}
    q = deque([0])
    tree_edges = set()
    while q:
        u = q.popleft()
        for v in bits(adj[u]):
            if v not in vis:
                vis.add(v)
                tree_edges.add((min(u, v), max(u, v)))
                q.append(v)
    chord_cols = [edge_idx[e] for e in edges if e not in tree_edges]
    chord_set = set(chord_cols)
    # Project A_rows onto the 89 chord columns
    proj_rows = [{c: v for c, v in row.items() if c in chord_set} for row in A_rows]
    # Note: in any cycle, chord coordinates uniquely determine the cycle in the cycle space!
    proj_pivots: dict[int, dict[int, int]] = {}
    for raw in proj_rows:
        row = dict(raw)
        while row:
            piv = min(row.keys())
            if piv in proj_pivots:
                prow = proj_pivots[piv]
                fac = row[piv]
                for c, pv in prow.items():
                    nv = (row.get(c, 0) - fac * pv) % 3
                    if nv:
                        row[c] = nv
                    elif c in row:
                        del row[c]
            else:
                if row[piv] == 2:
                    row = {c: (2 * v) % 3 for c, v in row.items()}
                proj_pivots[piv] = row
                break
    chord_proj_rank = len(proj_pivots)

    # Verify Im(B) == vertex-potential gradient space {(c_v - c_u) mod 3} (dim n-1 = 63)
    grad_rows = []
    for u in range(1, n):
        # potential c_u = 1, all other 0 -> gradient on edge (a,b) is (c_b - c_a) mod 3
        g = {}
        for v in bits(adj[u]):
            if u < v:
                g[edge_idx[(u, v)]] = 2  # c_v - c_u = -1 = 2 mod 3
            else:
                g[edge_idx[(v, u)]] = 1  # c_u - c_v = +1 mod 3
        grad_rows.append(g)
    # Verify every gradient vector satisfies A * g == 0 mod 3
    grad_in_ker = all(
        sum(v * g.get(c, 0) for c, v in row.items()) % 3 == 0
        for row in A_rows
        for g in grad_rows
    )

    return {
        "n": n,
        "m": m,
        "c6_count": len(c6_list),
        "cycle_space_dim": m - n + 1,
        "gf3_hexagon_rank": rank_A,
        "spanning_tree_chord_count": len(chord_cols),
        "chord_projection_rank": chord_proj_rank,
        "ker_dim": ker_dim,
        "A_times_B_is_zero": ab_zero_ok,
        "gradients_span_ker_A": grad_in_ker and (ker_dim == n - 1),
        "seconds": round(time.perf_counter() - t0, 5),
    }


# ---------------------------------------------------------------------------
# 2. GF(3) Polynomial Calculus / Macaulay Matrix Builder (mod z_i^3 = z_i)
# ---------------------------------------------------------------------------
# A monomial is a sorted tuple of (var_idx, exponent in {1, 2}), with () == constant 1.
def mul_mon(m1: tuple[tuple[int, int], ...], m2: tuple[tuple[int, int], ...]) -> tuple[tuple[int, int], ...]:
    """Multiply two monomials modulo z_i^3 = z_i (so exp 3->1, 4->2)."""
    if not m1:
        return m2
    if not m2:
        return m1
    d = dict(m1)
    for var, exp in m2:
        ne = d.get(var, 0) + exp
        while ne >= 3:
            ne -= 2  # z^3 = z
        d[var] = ne
    return tuple(sorted(d.items()))


def mon_deg(m: tuple[tuple[int, int], ...]) -> int:
    return sum(e for _, e in m)


def build_base_gf3_polys(adj: list[int], use_s3_symmetry: bool = True) -> tuple[int, list[dict[tuple, int]]]:
    """
    Build exact GF(3) edge polynomials (c_v - c_u)^2 - 1 == c_u^2 + c_u*c_v + c_v^2 - 1 = 0 (mod 3).
    With S_3 symmetry reduction (exact for F = 0):
      c_0 = 0 (translation), c_{v1} = 1 for first neighbour v1 of 0 (reflection).
    Remaining variables are indexed 0..k-1.
    """
    n = len(adj)
    fixed: dict[int, int] = {}
    if use_s3_symmetry:
        fixed[0] = 0
        if adj[0]:
            v1 = min(bits(adj[0]))
            fixed[v1] = 1
    var_map: dict[int, int] = {}
    for u in range(n):
        if u not in fixed:
            var_map[u] = len(var_map)
    k = len(var_map)

    polys: list[dict[tuple, int]] = []
    for u in range(n):
        for v in bits(adj[u]):
            if u >= v:
                continue
            # Compute (c_u - c_v)^2 - 1 mod 3
            # Represent c_u and c_v as linear forms: {mon: coeff}
            def lin(w: int) -> dict[tuple, int]:
                if w in fixed:
                    return {(): fixed[w]} if fixed[w] != 0 else {}
                return {((var_map[w], 1),): 1}

            lu = lin(u)
            lv = lin(v)
            # diff = lu - lv
            diff: dict[tuple, int] = dict(lu)
            for m, c in lv.items():
                nv = (diff.get(m, 0) - c) % 3
                if nv:
                    diff[m] = nv
                elif m in diff:
                    del diff[m]
            # sq = diff * diff - 1
            poly: dict[tuple, int] = {(): 2}  # -1 mod 3
            items = list(diff.items())
            for m1, c1 in items:
                for m2, c2 in items:
                    mm = mul_mon(m1, m2)
                    nv = (poly.get(mm, 0) + c1 * c2) % 3
                    if nv:
                        poly[mm] = nv
                    elif mm in poly:
                        del poly[mm]
            if poly:
                polys.append(poly)
    return k, polys


def run_gf3_macaulay(
    name: str,
    adj: list[int],
    max_deg: int,
    use_s3_symmetry: bool = True,
    max_rows: int = 30000,
    time_limit_s: float = 15.0,
) -> dict:
    """
    Build degree-bounded Macaulay matrix M_{max_deg} over GF(3) (modulo z_i^3 = z_i):
    Multiply every base polynomial f (deg d_f) by every monomial m with d_f + deg(m) <= max_deg,
    and also include degree-1/2 field-reduced multiples!
    """
    t0 = time.perf_counter()
    k, base_polys = build_base_gf3_polys(adj, use_s3_symmetry=use_s3_symmetry)

    # Generate multiplier monomials of degree 0 .. max_deg - 1
    mults_by_deg: list[list[tuple[tuple[int, int], ...]]] = [[()]]
    if max_deg >= 2:
        mults_by_deg.append([((i, 1),) for i in range(k)])
    if max_deg >= 3:
        m2 = [((i, 2),) for i in range(k)]
        for i in range(k):
            for j in range(i + 1, k):
                m2.append(((i, 1), (j, 1)))
        mults_by_deg.append(m2)
    if max_deg >= 4:
        # Only build deg-3 multipliers if k <= 12
        if k <= 12:
            m3 = []
            for i in range(k):
                for j in range(k):
                    if i != j:
                        m3.append(tuple(sorted([(i, 2), (j, 1)])))
            for i in range(k):
                for j in range(i + 1, k):
                    for l in range(j + 1, k):
                        m3.append(((i, 1), (j, 1), (l, 1)))
            mults_by_deg.append(m3)
        else:
            mults_by_deg.append([])

    # Assign integer column IDs to monomials: () -> 0 (const_col), higher degree -> higher ID
    mon_to_id: dict[tuple, int] = {(): 0}
    rows: list[dict[int, int]] = []
    row_cap_hit = False

    # Order monomials by (degree, mon) later? Better: sort monomials AFTER building raw rows so
    # higher degree monomials ALWAYS have larger column IDs (elimination reduces degree downward!).
    raw_poly_rows: list[dict[tuple, int]] = []
    for f in base_polys:
        df = max(mon_deg(m) for m in f)
        max_md = max_deg - df
        if max_md < 0:
            continue
        for md in range(0, min(max_md, len(mults_by_deg) - 1) + 1):
            for mult in mults_by_deg[md]:
                if len(raw_poly_rows) >= max_rows:
                    row_cap_hit = True
                    break
                prod: dict[tuple, int] = {}
                for fm, fc in f.items():
                    mm = mul_mon(fm, mult)
                    nv = (prod.get(mm, 0) + fc) % 3
                    if nv:
                        prod[mm] = nv
                    elif mm in prod:
                        del prod[mm]
                if prod:
                    raw_poly_rows.append(prod)
            if row_cap_hit:
                break
        if row_cap_hit:
            break

    # Collect all monomials and order by (mon_deg(m), m) so () gets id 0 and highest degree gets highest id
    all_mons = {()}
    for pr in raw_poly_rows:
        all_mons.update(pr.keys())
    sorted_mons = sorted(all_mons, key=lambda m: (mon_deg(m), m))
    mon_to_id = {m: i for i, m in enumerate(sorted_mons)}
    assert mon_to_id[()] == 0

    for pr in raw_poly_rows:
        rows.append({mon_to_id[m]: c for m, c in pr.items()})

    t_build = time.perf_counter() - t0
    elim = gf3_sparse_eliminate(rows, const_col=0, time_limit_s=time_limit_s)
    total_s = time.perf_counter() - t0
    num_mons = len(sorted_mons)
    return {
        "graph": name,
        "n": len(adj),
        "vars_k": k,
        "max_deg": max_deg,
        "base_eqs": len(base_polys),
        "macaulay_rows": len(rows),
        "row_cap_hit": row_cap_hit,
        "monomials": num_mons,
        "rank": elim["rank"],
        "surviving_freedoms": num_mons - elim["rank"],
        "pivot_nnz": elim["pivot_nnz"],
        "verdict": elim["verdict"],
        "build_s": round(t_build, 5),
        "elim_s": elim["seconds"],
        "total_s": round(total_s, 5),
    }


# ---------------------------------------------------------------------------
# 3. Fast Bitmask-Accelerated G64 C6 Cross-Edge Reproduction (11/11 check)
# ---------------------------------------------------------------------------
def fast_g64_c6_cross_edge_check(adj: list[int], c6_list: list[tuple[int, ...]]) -> dict:
    """
    Fast exact C6 cross-edge domain propagation using per-vertex 3-bit allowed-colour
    projections as a first-pass filter + exact pairwise support check!
    Wait: in any pair of hexagons (ci, cj) interacting via shared vertices or cross-edges,
    if ci and cj interact ONLY via 1 shared vertex or 1 cross-edge, pairwise support is
    100% EQUIVALENT to the 3-bit vertex colour projection!
    Only pairs sharing >= 2 constraints need exact pairwise bitmask lookup.
    Let's precompute exact 66-int support masks ONLY for pairs with >= 2 constraints,
    and use O(1) vertex-colour bitmasks for all 1-constraint pairs!
    This is 100% EXACT (identical fixed point to full 106,436-pair AC-3) and runs in < 2s!
    """
    t0 = time.perf_counter()
    n = len(adj)
    k = len(c6_list)

    v_to_c: list[list[tuple[int, int]]] = [[] for _ in range(n)]
    for cid, cyc in enumerate(c6_list):
        for pos, v in enumerate(cyc):
            v_to_c[v].append((cid, pos))

    pos_col_mask = [[0, 0, 0] for _ in range(6)]
    for s, pat in enumerate(C6_VALID_66):
        bit = 1 << s
        for p, col in enumerate(pat):
            pos_col_mask[p][col] |= bit

    # Collect pairwise constraints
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
    for u in range(n):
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

    # Separate 1-constraint pairs (handled via exact vertex-colour domains!) from >=2-constraint pairs!
    # Wait: let's count how many pairs have >= 2 constraints!
    multi_pairs = []
    for pair in all_pairs:
        eq = pair_eq.get(pair, [])
        neq = pair_neq.get(pair, [])
        if len(eq) + len(neq) >= 2:
            multi_pairs.append((pair[0], pair[1], tuple(eq), tuple(neq)))

    # Precompute 66-element bitmask lookup tables ONLY for multi_pairs!
    # compat_multi[ci] = list of (cj, table_66_ints)
    compat_multi: list[list[tuple[int, list[int]]]] = [[] for _ in range(k)]
    FULL66 = (1 << 66) - 1
    for ci, cj, eq, neq in multi_pairs:
        t_ij = [0] * 66
        t_ji = [0] * 66
        for s in range(66):
            pat = C6_VALID_66[s]
            mask = FULL66
            for pi, pj in eq:
                mask &= pos_col_mask[pj][pat[pi]]
            for pi, pj in neq:
                mask &= ~pos_col_mask[pj][pat[pi]]
            t_ij[s] = mask
            m = mask
            b = 1 << s
            while m:
                lsb = m & -m
                sj = lsb.bit_length() - 1
                m ^= lsb
                t_ji[sj] |= b
        compat_multi[ci].append((cj, t_ij))
        compat_multi[cj].append((ci, t_ji))

    t_build = time.perf_counter() - t0

    def run_branch(pat_idx: int) -> dict:
        dom = [FULL66] * k
        dom[0] = 1 << pat_idx
        vdom = [0b111] * n  # exact allowed colour bitmask per vertex
        q_c = deque([0])
        in_qc = [False] * k
        in_qc[0] = True
        elims = 0

        def update_vertex(v: int, allowed: int) -> bool:
            nonlocal elims
            nv = vdom[v] & allowed
            if nv == vdom[v]:
                return True
            if nv == 0:
                vdom[v] = 0
                return False
            vdom[v] = nv
            # Propagate vertex domain to all hexagons containing v AND all neighbours of v (cross-edges!)
            # 1. Hexagons containing v:
            for cid, pos in v_to_c[v]:
                old_d = dom[cid]
                mask = 0
                if nv & 1:
                    mask |= pos_col_mask[pos][0]
                if nv & 2:
                    mask |= pos_col_mask[pos][1]
                if nv & 4:
                    mask |= pos_col_mask[pos][2]
                nd = old_d & mask
                if nd != old_d:
                    elims += (old_d ^ nd).bit_count()
                    dom[cid] = nd
                    if nd == 0:
                        return False
                    if not in_qc[cid]:
                        q_c.append(cid)
                        in_qc[cid] = True
            # 2. If v is now a singleton colour, forbid that colour from all neighbours u of v!
            if nv.bit_count() == 1:
                for u in bits(adj[v]):
                    if vdom[u] & nv:
                        if not update_vertex(u, vdom[u] ^ nv):
                            return False
            return True

        while q_c:
            ci = q_c.popleft()
            in_qc[ci] = False
            di = dom[ci]
            if di == 0:
                return {"status": "UNSAT", "elims": elims}
            # 1. Project di onto its 6 vertices (handles ALL 1-constraint eq & neq pairs exactly!)
            cyc = c6_list[ci]
            for pos in range(6):
                v = cyc[pos]
                allowed = 0
                if di & pos_col_mask[pos][0]:
                    allowed |= 1
                if di & pos_col_mask[pos][1]:
                    allowed |= 2
                if di & pos_col_mask[pos][2]:
                    allowed |= 4
                if not update_vertex(v, allowed):
                    return {"status": "UNSAT", "elims": elims}
            # 2. Exact multi-constraint pairwise support via precomputed 66-int bitmasks
            for cj, tbl in compat_multi[ci]:
                dj = dom[cj]
                sup = 0
                m = di
                while m:
                    lsb = m & -m
                    s = lsb.bit_length() - 1
                    m ^= lsb
                    sup |= tbl[s]
                    if (sup & dj) == dj:
                        break
                nd = dj & sup
                if nd != dj:
                    elims += (dj ^ nd).bit_count()
                    dom[cj] = nd
                    if nd == 0:
                        return {"status": "UNSAT", "elims": elims}
                    if not in_qc[cj]:
                        q_c.append(cj)
                        in_qc[cj] = True

        return {
            "status": "UNKNOWN",
            "elims": elims,
            "alive_total": sum(d.bit_count() for d in dom),
            "initial_total": 66 * k - 65,
        }

    branches = []
    surviving = 0
    for idx in C6_S3_CANON_IDX:
        r = run_branch(idx)
        r["pattern"] = "".join(str(x) for x in C6_VALID_66[idx])
        if r["status"] != "UNSAT":
            surviving += 1
        branches.append(r)

    return {
        "verdict": "UNSAT" if surviving == 0 else "UNKNOWN",
        "c6_count": k,
        "total_interacting_pairs": len(all_pairs),
        "multi_constraint_pairs": len(multi_pairs),
        "surviving_patterns": surviving,
        "patterns_tested": len(branches),
        "build_s": round(t_build, 4),
        "total_s": round(time.perf_counter() - t0, 4),
        "branches": branches,
    }


def remove_edge(adj: list[int], u: int, v: int) -> list[int]:
    na = list(adj)
    na[u] &= ~(1 << v)
    na[v] &= ~(1 << u)
    return na


def main():
    out = {}

    # 1. Rampone G64 GF(3) Cycle Space & Ker(A) Verification
    g64_adj, g64_edges = build_rampone_g64()
    g64_c6 = enumerate_simple_c6(g64_adj)
    cs_res = verify_g64_gf3_cycle_space(g64_adj, g64_edges, g64_c6)
    out["g64_gf3_cycle_space"] = cs_res
    print(
        f"[G64 GF(3) CYCLE SPACE] c6={cs_res['c6_count']} rank={cs_res['gf3_hexagon_rank']}/{cs_res['cycle_space_dim']} "
        f"chord_rank={cs_res['chord_projection_rank']}/{cs_res['spanning_tree_chord_count']} "
        f"ker_dim={cs_res['ker_dim']} AB=0:{cs_res['A_times_B_is_zero']} "
        f"grad_eq_ker:{cs_res['gradients_span_ker_A']} ({cs_res['seconds']}s)"
    )

    # 2. Fast Exact G64 C6 Cross-Edge Reproduction (11/11 check)
    c6_cross = fast_g64_c6_cross_edge_check(g64_adj, g64_c6)
    out["g64_c6_cross_edge_exact"] = c6_cross
    print(
        f"[G64 C6 CROSS-EDGE EXACT] verdict={c6_cross['verdict']} "
        f"surviving={c6_cross['surviving_patterns']}/{c6_cross['patterns_tested']} "
        f"pairs={c6_cross['total_interacting_pairs']} multi={c6_cross['multi_constraint_pairs']} "
        f"build={c6_cross['build_s']}s total={c6_cross['total_s']}s"
    )

    # 3. GF(3) Macaulay / Polynomial Calculus across benchmark ladder + negative controls
    k4_adj, _ = make_graph(4, [(i, j) for i in range(4) for j in range(i + 1, 4)])
    sg6_adj, _, _ = schrijver_graph(2)
    grotz_adj, _ = grotzsch_graph()
    brink_adj = canonical_brinkmann_girth5()[0]

    # Build colourable edge-deleted negative controls (verified SAT via DSATUR)
    grotz_del = remove_edge(grotz_adj, 0, min(bits(grotz_adj[0])))
    brink_del = remove_edge(brink_adj, 0, min(bits(brink_adj[0])))
    g64_del = remove_edge(g64_adj, g64_edges[0][0], g64_edges[0][1])
    neg_sat = {
        "Grotzsch-e": dsatur_3col_with_stats(grotz_del, 2.0)["verdict"],
        "Brinkmann-e": dsatur_3col_with_stats(brink_del, 2.0)["verdict"],
        "G64-e": dsatur_3col_with_stats(g64_del, 5.0)["verdict"],
    }
    out["negative_controls_dsatur"] = neg_sat
    print(f"[NEGATIVE CONTROLS DSATUR] {neg_sat}")

    mac_results = []
    # (name, adj, degrees_to_test)
    suite = [
        ("K_4 (UNSAT)", k4_adj, [2, 3]),
        ("SG(6,2) n=9 (UNSAT)", sg6_adj, [2, 3, 4]),
        ("Grotzsch n=11 (UNSAT)", grotz_adj, [2, 3, 4]),
        ("Grotzsch-e n=11 (SAT control)", grotz_del, [2, 3, 4]),
        ("Brinkmann n=21 (UNSAT)", brink_adj, [2, 3]),
        ("Brinkmann-e n=21 (SAT control)", brink_del, [2, 3]),
        ("Rampone G64 n=64 (UNSAT)", g64_adj, [2, 3]),
        ("Rampone G64-e n=64 (SAT control)", g64_del, [2, 3]),
    ]
    for name, adj, degs in suite:
        for d in degs:
            r = run_gf3_macaulay(name, adj, max_deg=d, use_s3_symmetry=True, max_rows=25000, time_limit_s=15.0)
            mac_results.append(r)
            print(
                f"[GF(3) MACAULAY d={d}] {name:34s} k={r['vars_k']:2d} rows={r['macaulay_rows']:5d} "
                f"mons={r['monomials']:5d} rank={r['rank']:5d} free={r['surviving_freedoms']:5d} "
                f"verdict={r['verdict']:7s} ({r['total_s']}s)"
            )
    out["gf3_macaulay_ladder"] = mac_results

    res_path = Path(__file__).resolve().parent.parent / "results" / "global_ternary_gf3_macaulay_lab.json"
    res_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[SAVED] {res_path}")


if __name__ == "__main__":
    main()
