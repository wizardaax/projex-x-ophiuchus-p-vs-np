#!/usr/bin/env python3
"""xova_v338_odd_core_antitone.py — Projex X Ophiuchus (P vs NP) Bridge Plugin for Xova & Jarvis.

Connects the Dec 16, 2026 Projex X Ophiuchus graph 3-colourability results cleanly into
Xova's existing V271/V272 4-Atom Continuous Flow (ANNIHILATE / QUOTIENT / SPLIT / CONTRACT):
  - ATOM 3 (SPLIT):      odd_core(adj) — exact Tarjan non-bipartite biconnected block reduction
                         retaining all bridges between retained vertices.
  - ATOM 1 (ANNIHILATE): solve_3col_antitone(adj, F_init, perms) — dual bit-indexed antitone
                         conflict-support nogoods + bit-parallel backward subsumption + backjumping.
  - ATOM 4 (CONTRACT):   hankel_cut_rank(adj, L, R) — exact Myhill-Nerode / Hankel separator
                         rank analyzer across GF(2), GF(3), and Q (mod 1000003).

Constitutional Laws:
  - 100% Python 3.10+ stdlib only, 0 LLM calls (DEC-12), Azmuth untouched.
  - Neutral on P vs NP: never infers a polynomial bound from finite instances.
  - Every SAT result carries an independently verified 3-colouring witness; every UNSAT
    result verifies all learned odd-cycle cuts induce non-bipartite subgraphs.
"""
from __future__ import annotations

from collections import Counter, deque
import hashlib
import json
import math
from time import perf_counter
from typing import Any


def bits(mask: int):
    while mask:
        b = mask & -mask
        yield b.bit_length() - 1
        mask ^= b


def make_graph(n: int, edges) -> tuple[list[int], list[tuple[int, int]]]:
    adj = [0] * n
    edge_set = set()
    for u, v in edges:
        if u == v:
            continue
        a, b = (u, v) if u < v else (v, u)
        edge_set.add((a, b))
        adj[a] |= 1 << b
        adj[b] |= 1 << a
    return adj, sorted(edge_set)


def is_bipartite_subset(adj: list[int], S: int) -> bool:
    sides = [0, 0]
    while S:
        todo = S & -S
        sides[0] |= todo
        S ^= todo
        while todo:
            b = todo & -todo
            todo ^= b
            i = 1 if (sides[1] & b) else 0
            nbr = adj[b.bit_length() - 1]
            if nbr & sides[i]:
                return False
            fresh = S & nbr
            sides[1 - i] |= fresh
            S ^= fresh
            todo |= fresh
    return True


def odd_core(adj: list[int]) -> int:
    """ATOM 3 (SPLIT): Tarjan edge-stack union of all non-bipartite biconnected blocks.
    Preserves all edges between retained vertices, including bridges.
    """
    n = len(adj)
    depth = [0] * n
    low = [0] * n
    stack: list[tuple[int, int]] = []
    core = 0
    timer = 0

    def visit(u: int, parent: int) -> None:
        nonlocal core, timer
        timer += 1
        depth[u] = low[u] = timer
        for v in bits(adj[u]):
            if not depth[v]:
                stack.append((u, v))
                visit(v, u)
                if low[v] < low[u]:
                    low[u] = low[v]
                if low[v] >= depth[u]:
                    block = 0
                    while True:
                        a, b = stack.pop()
                        block |= (1 << a) | (1 << b)
                        if (a, b) == (u, v):
                            break
                    if not is_bipartite_subset(adj, block):
                        core |= block
            elif v != parent and depth[v] < depth[u]:
                stack.append((u, v))
                if depth[v] < low[u]:
                    low[u] = depth[v]

    for u in range(n):
        if not depth[u]:
            visit(u, -1)
    return core


def find_odd_cycle(adj: list[int], S: int) -> int:
    seen: dict[int, tuple[int, int]] = {}
    for s in bits(S):
        if s in seen:
            continue
        q = deque([s])
        seen[s] = (0, 1 << s)
        while q:
            a = q.popleft()
            d, p = seen[a]
            for b in bits(S & adj[a]):
                if b not in seen:
                    seen[b] = (1 - d, p | (1 << b))
                    q.append(b)
                elif seen[b][0] == d:
                    t = seen[b][1]
                    common = p & t
                    u = next(i for i in bits(common) if seen[i][1] == common)
                    return (p ^ t) | (1 << u)
    return 0


def reconstruct_3colouring(adj: list[int], I: int) -> list[int]:
    n = len(adj)
    col = [-1] * n
    for u in bits(I):
        col[u] = 0
    for s in range(n):
        if col[s] != -1:
            continue
        col[s] = 1
        q = deque([s])
        while q:
            u = q.popleft()
            for v in bits(adj[u]):
                if col[v] == -1:
                    col[v] = 3 - col[u]
                    q.append(v)
                elif col[v] == col[u]:
                    raise ValueError(f"Monochromatic edge ({u}, {v})")
    return col


def verify_3colouring(adj: list[int], col: list[int] | None, F_init: int = 0) -> bool:
    if col is None or len(col) != len(adj):
        return False
    for u, nbr in enumerate(adj):
        if col[u] not in (0, 1, 2):
            return False
        if ((F_init >> u) & 1) and col[u] == 0:
            return False
        for v in bits(nbr):
            if col[u] == col[v]:
                return False
    return True


def verify_automorphisms(adj: list[int], perms: list[list[int]]) -> bool:
    n = len(adj)
    for p in perms:
        if len(p) != n or len(set(p)) != n:
            return False
        for u in range(n):
            img_nbr = 0
            for v in bits(adj[u]):
                img_nbr |= 1 << p[v]
            if img_nbr != adj[p[u]]:
                return False
    return True


def solve_3col_antitone(
    adj: list[int],
    F_init: int = 0,
    perms: list[list[int]] | None = None,
) -> dict[str, Any]:
    """ATOM 1 (ANNIHILATE) + ATOM 3 (SPLIT): Dual bit-indexed antitone nogood 3-colouring solver.
    Zero artificial time or nogood caps by default (DEC-09).
    """
    t0 = perf_counter()
    n = len(adj)
    U = (1 << n) - 1
    core = odd_core(adj)
    use_orbits = bool(perms and len(perms) > 1)
    if use_orbits and not verify_automorphisms(adj, perms):
        raise ValueError("Supplied permutations are not graph automorphisms")
    t_pre = perf_counter() - t0

    index = [0] * n
    known: set[int] = set()
    cuts: list[int] = []

    ng_index = [0] * n
    nogoods: list[int] = []
    active_ng = 0
    active_count = 0
    subsumed_total = 0

    stats: Counter[str] = Counter()
    found_I: int | None = None

    t_s0 = perf_counter()

    def expand(I: int, F: int) -> tuple[bool, int]:
        nonlocal found_I, active_ng, active_count, subsumed_total
        stats["nodes"] += 1

        if active_ng:
            blocked = 0
            rem_v = core & ~F
            while rem_v:
                b = rem_v & -rem_v
                blocked |= ng_index[b.bit_length() - 1]
                if blocked == active_ng:
                    break
                rem_v ^= b
            else:
                hits = active_ng & ~blocked
                if hits:
                    stats["nogood_hits"] += 1
                    jid = (hits & -hits).bit_length() - 1
                    return False, nogoods[jid]

        best = U
        remaining = (1 << len(cuts)) - 1
        for i in bits(I):
            remaining &= ~index[i]
        allowed = U & ~(I | F)
        once = twice = 0
        for i in bits(allowed):
            t = index[i]
            twice |= once & t
            once |= t
        dead_cuts = remaining & ~once
        if dead_cuts:
            stats["reuse"] += 1
            cid = (dead_cuts & -dead_cuts).bit_length() - 1
            return False, cuts[cid] & F

        single = remaining & ~twice
        if single:
            cid = (single & -single).bit_length() - 1
            best_cut = cuts[cid]
            best = best_cut & ~F
        else:
            best_cut = 0
            for j in bits(remaining):
                c_mask = cuts[j]
                b = c_mask & ~F
                bc = b.bit_count()
                if bc < best.bit_count():
                    best = b
                    best_cut = c_mask
                    if bc == 2:
                        break

        if best == U:
            stats["queries"] += 1
            C = find_odd_cycle(adj, U ^ I)
            if not C:
                found_I = I
                return True, 0
            if C not in known:
                known.add(C)
                cid = len(cuts)
                for j in bits(C):
                    index[j] |= 1 << cid
                cuts.append(C)
            if use_orbits and perms:
                for p in perms:
                    img = 0
                    for j in bits(C):
                        img |= 1 << p[j]
                    if img not in known:
                        known.add(img)
                        cid = len(cuts)
                        for j in bits(img):
                            index[j] |= 1 << cid
                        cuts.append(img)
            best_cut = C
            best = C & ~F
            if not best:
                stats["dead"] += 1
                return False, C & F

        support = best_cut & F
        cur_F = F
        for i in bits(best):
            sat, child_sup = expand(I | (1 << i), cur_F | adj[i])
            if sat:
                return True, 0
            needed_from_cur = child_sup & ~adj[i]
            if (needed_from_cur & (1 << i)) == 0 and (child_sup & adj[i]) == 0:
                stats["backjumps"] += 1
                support |= needed_from_cur & F
                break
            support |= needed_from_cur & F
            cur_F |= 1 << i

        support &= F & core
        if support:
            if active_ng:
                sub = active_ng
                tmp = support
                while tmp and sub:
                    b = tmp & -tmp
                    sub &= ng_index[b.bit_length() - 1]
                    tmp ^= b
                if sub:
                    cnt_sub = sub.bit_count()
                    active_ng &= ~sub
                    active_count -= cnt_sub
                    subsumed_total += cnt_sub
            jid = len(nogoods)
            nogoods.append(support)
            jbit = 1 << jid
            for v in bits(support):
                ng_index[v] |= jbit
            active_ng |= jbit
            active_count += 1

        return False, support

    sat, _ = expand(0, F_init)
    t_search = perf_counter() - t_s0

    t_r0 = perf_counter()
    witness = reconstruct_3colouring(adj, found_I) if (sat and found_I is not None) else None
    t_rec = perf_counter() - t_r0

    t_v0 = perf_counter()
    verified = (
        verify_3colouring(adj, witness, F_init)
        if sat
        else all(not is_bipartite_subset(adj, C) for C in cuts)
    )
    t_ver = perf_counter() - t_v0
    if not verified:
        raise RuntimeError("xova_v338 verification failed")

    return {
        "sat": sat,
        "n": n,
        "core_size": core.bit_count(),
        "witness": witness,
        "verified": verified,
        "stats": dict(stats),
        "storage": {
            "cuts_learned": len(cuts),
            "nogoods_inserted": len(nogoods),
            "final_active_nogoods": active_count,
            "subsumed_nogoods": subsumed_total,
        },
        "timing_s": {
            "preprocess": round(t_pre, 6),
            "search": round(t_search, 6),
            "reconstruct": round(t_rec, 6),
            "verify": round(t_ver, 6),
        },
    }


def _rank_gf2(unique_rows: list[int]) -> int:
    basis: dict[int, int] = {}
    for r in unique_rows:
        x = r
        while x:
            msb = x.bit_length() - 1
            if msb in basis:
                x ^= basis[msb]
            else:
                basis[msb] = x
                break
    return len(basis)


def _rank_mod_p(unique_rows: list[int], ncols: int, p: int) -> int:
    mat = [[(r >> j) & 1 for j in range(ncols)] for r in unique_rows if r]
    rank = 0
    nrows = len(mat)
    for col in range(ncols):
        piv = -1
        for r in range(rank, nrows):
            if mat[r][col] % p != 0:
                piv = r
                break
        if piv == -1:
            continue
        mat[rank], mat[piv] = mat[piv], mat[rank]
        inv = pow(mat[rank][col] % p, -1, p)
        row_p = [(v * inv) % p for v in mat[rank]]
        mat[rank] = row_p
        for r in range(rank + 1, nrows):
            fac = mat[r][col] % p
            if fac:
                row_r = mat[r]
                for c in range(col, ncols):
                    row_r[c] = (row_r[c] - fac * row_p[c]) % p
        rank += 1
        if rank == nrows:
            break
    return rank


def hankel_cut_rank(adj: list[int], left_verts: list[int], right_verts: list[int]) -> dict[str, Any]:
    """ATOM 4 (CONTRACT) barrier analyzer: exact Myhill-Nerode states & GF(2)/GF(3)/Q Hankel ranks."""
    n = len(adj)
    core = odd_core(adj)
    all_v = (1 << n) - 1
    accepted = 0
    I = core
    while True:
        if all(not (adj[u] & I) for u in bits(I)) and is_bipartite_subset(adj, core ^ I):
            accepted |= 1 << (all_v ^ I)
        if I == 0:
            break
        I = (I - 1) & core
    v = accepted
    for i in range(n):
        step = 1 << i
        pat = ((1 << step) - 1) << step
        span = step << 1
        while span < (1 << n):
            pat |= pat << span
            span <<= 1
        v |= (v & pat) >> step

    nL, nR = len(left_verts), len(right_verts)
    maskL = [0] * (1 << nL)
    for idx in range(1, 1 << nL):
        lsb = idx & -idx
        maskL[idx] = maskL[idx ^ lsb] | (1 << left_verts[lsb.bit_length() - 1])
    maskR = [0] * (1 << nR)
    for idx in range(1, 1 << nR):
        lsb = idx & -idx
        maskR[idx] = maskR[idx ^ lsb] | (1 << right_verts[lsb.bit_length() - 1])

    unique_rows = set()
    for fL in maskL:
        row_bits = 0
        for j, fR in enumerate(maskR):
            if (v >> (fL | fR)) & 1:
                row_bits |= 1 << j
        unique_rows.add(row_bits)

    unique_nz = sorted(r for r in unique_rows if r)
    ncols = 1 << nR
    return {
        "n": n,
        "core_size": core.bit_count(),
        "distinct_future_states": len(unique_rows),
        "nonzero_states": len(unique_nz),
        "min_bits_exact": round(math.log2(len(unique_rows)), 4) if unique_rows else 0.0,
        "rank_GF2": _rank_gf2(unique_nz),
        "rank_GF3": _rank_mod_p(unique_nz, ncols, 3),
        "rank_Q": _rank_mod_p(unique_nz, ncols, 1000003),
    }


def self_test() -> dict[str, Any]:
    """Run exact positive, negative, bridge, and n=8 Hankel controls."""
    tri = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)]
    F_b = sum(1 << i for i in (1, 2, 4, 5))
    r_nob = solve_3col_antitone(make_graph(6, tri)[0], F_init=F_b)
    r_br = solve_3col_antitone(make_graph(6, tri + [(0, 3)])[0], F_init=F_b)
    assert r_nob["sat"] is True and r_br["sat"] is False

    # Schrijver SG(8, 3) (n=16, UNSAT) and SG(8, 3) - 1 edge (SAT)
    m, k = 8, 3
    V = [i for i in range(1 << m) if i.bit_count() == k and not (i & ((i << 1) | (i >> (m - 1))))]
    sg_edges = [(i, j) for i in range(len(V)) for j in range(i + 1, len(V)) if not (V[i] & V[j])]
    r_sg = solve_3col_antitone(make_graph(len(V), sg_edges)[0])
    r_sg_m1 = solve_3col_antitone(make_graph(len(V), sg_edges[:-1])[0])
    assert r_sg["sat"] is False and r_sg_m1["sat"] is True

    # n=8 linear-vs-Boolean Hankel separation witness (14 -> 12)
    e8 = [(0, 1), (0, 5), (0, 7), (1, 3), (1, 4), (1, 6), (2, 5), (2, 6), (3, 4), (3, 5), (5, 6), (5, 7)]
    h8 = hankel_cut_rank(make_graph(8, e8)[0], [0, 1, 2, 3], [4, 5, 6, 7])
    assert h8["nonzero_states"] == 14 and h8["rank_GF2"] == 12 and h8["rank_GF3"] == 12 and h8["rank_Q"] == 12

    report = {
        "module": "xova_v338_odd_core_antitone",
        "ok": True,
        "zero_llm_calls": True,
        "bridge_without_sat": r_nob["sat"],
        "bridge_with_sat": r_br["sat"],
        "sg8_3_unsat_nodes": r_sg["stats"]["nodes"],
        "sg8_3_minus1_sat_nodes": r_sg_m1["stats"]["nodes"],
        "n8_hankel_witness": h8,
    }
    report["sha256"] = hashlib.sha256(json.dumps(report, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    return report


if __name__ == "__main__":
    print(json.dumps(self_test(), indent=2))
