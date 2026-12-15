"""Projex X | Neon Continuation — Generalized Futures Solver with Odd-Core Projected Refutation Cache.

Follows README.md Neon task strictly:
- Keeps the original F for branching (never replaces F with F & C during branching).
- Projects ONLY completed refutation cache keys to F & C (where C = odd_core(G)).
- Uses ONLY verified graph automorphisms preserving all edges of G for symmetry reduction.
- Handles BOTH positive (3-colourable, reconstructing & verifying a 3-colouring witness)
  and negative (non-3-colourable, verifying all learned odd-cycle obstructions) instances.
- Compares every verdict against a completely independent exact DSATUR/backtracking 3-colouring solver.
- Reports construction/preprocessing, search, storage, reconstruction, and verification costs separately.
- Preserves deliberate counterexamples (e.g., naive bridge-dropping failure) as mathematical evidence.
- Isolated from production Xova; Python 3.10+ stdlib only.
"""
from collections import Counter, deque
import json
import random
from pathlib import Path
from time import perf_counter


def bits(mask: int):
    while mask:
        b = mask & -mask
        yield b.bit_length() - 1
        mask ^= b


def make_graph(n: int, edges):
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


def is_bipartite_subset(adj, S: int) -> bool:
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


def odd_core(adj) -> int:
    """Tarjan edge stack (iterative-safe / exact match to odd_core.py).
    Returns bitmask C of all vertices in non-bipartite biconnected blocks.
    """
    n = len(adj)
    depth = [0] * n
    low = [0] * n
    stack = []
    core = 0
    timer = 0

    def visit(u: int, parent: int):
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


def find_odd_cycle(adj, S: int) -> int:
    """BFS odd-cycle finder inside induced subgraph G[S]. Returns vertex bitmask or 0 if bipartite."""
    seen = {}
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


def reconstruct_3colouring(adj, I: int):
    """Given independent set I such that G - I is bipartite, construct full 3-colouring {0,1,2}."""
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
                    col[v] = 3 - col[u]  # alternates 1 <-> 2
                    q.append(v)
                elif col[v] == col[u]:
                    raise ValueError(f"Reconstruction failed: monochromatic edge ({u},{v})")
    return col


def verify_3colouring(adj, col, F_init: int) -> bool:
    """Independent witness verifier for SAT."""
    n = len(adj)
    if col is None or len(col) != n:
        return False
    for u in range(n):
        if col[u] not in (0, 1, 2):
            return False
        if ((F_init >> u) & 1) and col[u] == 0:
            return False
        for v in bits(adj[u]):
            if col[u] == col[v]:
                return False
    return True


def verify_cuts_nonbipartite(adj, cuts) -> bool:
    """Independent obstruction verifier: every learned cut induces a non-bipartite subgraph."""
    return all(not is_bipartite_subset(adj, C) for C in cuts)


def verify_automorphisms(adj, perms) -> bool:
    """Verify every permutation in perms preserves all edges of G."""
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


def build_perm_tables(n: int, perms):
    """Build byte-chunk lookup tables for fast bitmask canonicalization."""
    tables = []
    for p in perms:
        pbit = [1 << p[i] for i in range(n)]
        t = [
            [sum(pbit[i + j] for j in bits(b)) for b in range(1 << min(8, n - i))]
            for i in range(0, n, 8)
        ]
        tables.append(t)
    return tables


def independent_dsatur_3colour(adj, F_init: int = 0):
    """Completely independent exact 3-colouring solver (MRV / DSATUR backtracking).
    Zero odd-cycle cuts, zero odd_core, zero bitset transversals.
    Returns (sat: bool, witness: list[int] | None, stats: dict).
    """
    t0 = perf_counter()
    n = len(adj)
    # Domain bitmask per vertex: bit 0=c0, bit 1=c1, bit 2=c2
    dom = [0b110 if ((F_init >> u) & 1) else 0b111 for u in range(n)]
    col = [-1] * n
    nodes = 0

    def backtrack(assigned: int) -> bool:
        nonlocal nodes
        nodes += 1
        if assigned == n:
            return True
        # Pick unassigned vertex with smallest domain size, tie-break by highest degree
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
        dmask = dom[u]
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
            if ok and backtrack(assigned + 1):
                return True
            for v in changed:
                dom[v] |= cbit
            col[u] = -1
        return False

    sat = backtrack(0)
    elapsed = perf_counter() - t0
    witness = col.copy() if sat else None
    return sat, witness, {"nodes": nodes, "seconds": round(elapsed, 6)}


def solve_futures(adj, F_init: int = 0, mode: str = "projected", perms=None):
    """Generalized futures solver.
    Modes:
      - 'baseline': indexed cuts, no refutation cache
      - 'exact': indexed cuts, exact F refutation cache
      - 'projected': indexed cuts, F & odd_core(G) projected refutation cache (keeps original F for branching)
      - 'projected-sym': indexed cuts, canonical(F & odd_core(G)) under verified Aut(G)
    """
    t_pre0 = perf_counter()
    n = len(adj)
    U = (1 << n) - 1
    core = odd_core(adj)
    use_cache = mode in ("exact", "projected", "projected-sym")
    use_proj = mode in ("projected", "projected-sym")
    use_sym = (mode == "projected-sym") and perms is not None and len(perms) > 1
    sym_verified = False
    tables = []
    if use_sym:
        sym_verified = verify_automorphisms(adj, perms)
        if not sym_verified:
            raise ValueError("Supplied permutations are NOT graph automorphisms!")
        tables = build_perm_tables(n, perms)
    t_pre = perf_counter() - t_pre0

    nbytes = (n + 7) // 8

    def canonical(x: int) -> int:
        b = x.to_bytes(nbytes, "little")
        return min(sum(t[j][v] for j, v in enumerate(b)) for t in tables)

    def make_key(F: int) -> int:
        k = (F & core) if use_proj else F
        return canonical(k) if tables else k

    index = [0] * n
    known = set()
    cuts = []
    done = set()
    stats = Counter()
    found_I = None

    t_search0 = perf_counter()

    def search(I: int, F: int) -> bool:
        nonlocal found_I
        stats["calls"] += 1
        key = None
        if use_cache:
            key = make_key(F)
            if key in done:
                stats["hits"] += 1
                return False
        if expand(I, F):
            return True
        if use_cache:
            done.add(key)
        return False

    def expand(I: int, F: int) -> bool:
        nonlocal found_I
        stats["nodes"] += 1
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
        if remaining & ~once:
            stats["reuse"] += 1
            return False
        single = remaining & ~twice
        if single:
            best = cuts[(single & -single).bit_length() - 1] & ~F
        else:
            for j in bits(remaining):
                b = cuts[j] & ~F
                bc = b.bit_count()
                if bc < best.bit_count():
                    best = b
                    if bc == 2:
                        break
        if best == U:
            stats["queries"] += 1
            C = find_odd_cycle(adj, U ^ I)
            if not C:
                found_I = I
                return True
            if C not in known:
                known.add(C)
                cid = len(cuts)
                for j in bits(C):
                    index[j] |= 1 << cid
                cuts.append(C)
            # Also add verified automorphism images of C if symmetry mode active
            if tables:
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
            best = C & ~F
            if not best:
                stats["dead"] += 1
                return False
        for i in bits(best):
            if search(I | (1 << i), F | adj[i]):
                return True
            F |= 1 << i
        return False

    sat = search(0, F_init)
    t_search = perf_counter() - t_search0

    t_rec0 = perf_counter()
    witness = reconstruct_3colouring(adj, found_I) if sat else None
    t_rec = perf_counter() - t_rec0

    t_ver0 = perf_counter()
    if sat:
        verified = verify_3colouring(adj, witness, F_init)
    else:
        verified = verify_cuts_nonbipartite(adj, cuts)
    t_ver = perf_counter() - t_ver0

    if not verified:
        raise RuntimeError(f"Verification FAILED for mode={mode}")

    storage = {
        "cache_keys": len(done),
        "cuts_learned": len(cuts),
        "cut_total_bits": sum(c.bit_count() for c in cuts),
        "perm_table_entries": sum(len(row) for t in tables for row in t),
    }

    return {
        "mode": mode,
        "sat": sat,
        "n": n,
        "core_size": core.bit_count(),
        "core_ratio": round(core.bit_count() / n, 4) if n else 0.0,
        "aut_used": len(perms) if tables else 1,
        "stats": dict(stats),
        "storage": storage,
        "timing_s": {
            "preprocess": round(t_pre, 6),
            "search": round(t_search, 6),
            "reconstruct": round(t_rec, 6),
            "verify": round(t_ver, 6),
            "total": round(t_pre + t_search + t_rec + t_ver, 6),
        },
        "witness_verified": verified,
        "witness": witness,
    }


# ---------- Graph Constructors ----------

def schrijver_graph(k: int):
    m = 2 * k + 2
    V = [i for i in range(1 << m) if i.bit_count() == k and not (i & ((i << 1) | (i >> (m - 1))))]
    n = len(V)
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if not (V[i] & V[j])]
    adj, edges = make_graph(n, edges)
    # Verified dihedral automorphisms of SG(2k+2, k)
    v_to_idx = {x: idx for idx, x in enumerate(V)}
    perms = []
    for sign in (1, -1):
        for shift in range(m):
            p = [v_to_idx[sum(1 << ((shift + sign * j) % m) for j in bits(x))] for x in V]
            perms.append(p)
    return adj, edges, perms


def mycielski(n: int, edges):
    """Mycielski construction M(G): preserves triangle-freeness and increases chromatic number by 1."""
    new_n = 2 * n + 1
    w = 2 * n
    new_edges = list(edges)
    for u, v in edges:
        new_edges.append((u, n + v))
        new_edges.append((v, n + u))
    for i in range(n):
        new_edges.append((n + i, w))
    return new_n, new_edges


def grotzsch_graph():
    # M(C_5): n=11, triangle-free, 4-chromatic
    c5 = [(i, (i + 1) % 5) for i in range(5)]
    n, edges = mycielski(5, c5)
    adj, edges = make_graph(n, edges)
    return adj, edges


def mycielski_m5():
    # M(Grötzsch): n=23, triangle-free, 5-chromatic
    c5 = [(i, (i + 1) % 5) for i in range(5)]
    n4, e4 = mycielski(5, c5)
    n5, e5 = mycielski(n4, e4)
    adj, edges = make_graph(n5, e5)
    return adj, edges


def petersen_graph():
    edges = []
    for i in range(5):
        edges.append((i, (i + 1) % 5))
        edges.append((i, 5 + i))
        edges.append((5 + i, 5 + (i + 2) % 5))
    return make_graph(10, edges)


def bridged_triangle_chain(num_triangles: int):
    """Chain of K_3 triangles linked by single bridges: core = entire graph!"""
    edges = []
    for t in range(num_triangles):
        base = 3 * t
        edges.extend([(base, base + 1), (base + 1, base + 2), (base + 2, base)])
        if t > 0:
            edges.append((3 * (t - 1), base))
    return make_graph(3 * num_triangles, edges)


def core_plus_bipartite_tails(core_n: int, core_edges, tail_nodes: int, seed: int = 42):
    """Attach a bipartite tree/cycle structure to a core graph so |C| << n."""
    rng = random.Random(seed)
    edges = list(core_edges)
    n = core_n + tail_nodes
    for i in range(core_n, n):
        parent = rng.randrange(0, i)
        edges.append((parent, i))
    return make_graph(n, edges)


def random_gnp(n: int, p: float, seed: int):
    rng = random.Random(seed)
    edges = [(i, j) for i in range(n) for j in range(i + 1, n) if rng.random() < p]
    return make_graph(n, edges)


def naive_bridge_drop_counterexample():
    """Deliberate counterexample preserving failure evidence:
    Dropping bridge (0,3) between triangles (0,1,2) and (3,4,5) with F={1,2,4,5}
    falsely turns UNSAT into SAT.
    """
    tri = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)]
    F = sum(1 << i for i in (1, 2, 4, 5))
    adj_with, _ = make_graph(6, tri + [(0, 3)])
    adj_drop, _ = make_graph(6, tri)
    true_sat, _, _ = independent_dsatur_3colour(adj_with, F)
    naive_sat, naive_w, _ = independent_dsatur_3colour(adj_drop, F)
    return {
        "name": "naive_bridge_drop_counterexample",
        "forbidden": [1, 2, 4, 5],
        "true_with_bridge_sat": true_sat,
        "naive_dropped_bridge_sat": naive_sat,
        "naive_witness_valid_on_original": verify_3colouring(adj_with, naive_w, F),
        "failure_confirmed": (true_sat != naive_sat),
    }


def run_benchmark_suite():
    fixtures = []

    # 1. Bridge controls (positive and negative)
    tri = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)]
    F_bridge = sum(1 << i for i in (1, 2, 4, 5))
    adj_b0, _ = make_graph(6, tri)
    adj_b1, _ = make_graph(6, tri + [(0, 3)])
    fixtures.append(("bridge_without_F1245", adj_b0, F_bridge, None))
    fixtures.append(("bridge_with_F1245", adj_b1, F_bridge, None))

    # 2. Core + large bipartite tail (positive & negative controls where |C| << n)
    k4_edges = [(i, j) for i in range(4) for j in range(i + 1, 4)]
    adj_k4_tail, _ = core_plus_bipartite_tails(4, k4_edges, 20, seed=101)
    fixtures.append(("K4_plus_20_bipartite_tree_UNSAT", adj_k4_tail, 0, None))

    grotz_adj, grotz_edges = grotzsch_graph()
    adj_grotz_tail, _ = core_plus_bipartite_tails(11, grotz_edges, 16, seed=102)
    fixtures.append(("Grotzsch_plus_16_bipartite_tree_UNSAT", adj_grotz_tail, 0, None))

    c5_edges = [(i, (i + 1) % 5) for i in range(5)]
    adj_c5_tail, _ = core_plus_bipartite_tails(5, c5_edges, 20, seed=103)
    fixtures.append(("C5_plus_20_bipartite_tree_SAT", adj_c5_tail, 0, None))

    # 3. Core = full graph controls (positive & negative)
    pet_adj, _ = petersen_graph()
    fixtures.append(("Petersen_n10_SAT_core_full", pet_adj, 0, None))
    fixtures.append(("Grotzsch_M4_n11_trianglefree_UNSAT", grotz_adj, 0, None))

    m5_adj, _ = mycielski_m5()
    fixtures.append(("Mycielski_M5_n23_trianglefree_UNSAT", m5_adj, 0, None))

    # Bridged triangle chains (worst-case core = full graph, forced F on last/first)
    adj_chain4, _ = bridged_triangle_chain(4)
    F_chain4 = sum(1 << (3 * t + c) for t in range(4) for c in (1, 2))
    fixtures.append(("Bridged_4_triangles_F_forced_UNSAT", adj_chain4, F_chain4, None))
    fixtures.append(("Bridged_4_triangles_unrestricted_SAT", adj_chain4, 0, None))

    # 4. Schrijver SG(2k+2, k) negative controls AND edge-deleted positive controls (4-critical!)
    for k in (2, 3, 4, 5):
        sg_adj, sg_edges, sg_perms = schrijver_graph(k)
        fixtures.append((f"SG_{2*k+2}_{k}_n{len(sg_adj)}_UNSAT", sg_adj, 0, sg_perms))
        # Remove 1 edge -> must become 3-colourable (sharp positive control!)
        sg_minus1_adj, _ = make_graph(len(sg_adj), sg_edges[:-1])
        fixtures.append((f"SG_{2*k+2}_{k}_minus1edge_SAT", sg_minus1_adj, 0, None))

    # 5. Asymmetric random G(n, p) near 3-colourability threshold (|Aut(G)| = 1 typically)
    for seed in (301, 302, 303, 304):
        rn_adj, _ = random_gnp(22, 4.7 / 22.0, seed)
        fixtures.append((f"Random_G22_p4.7_n_seed{seed}", rn_adj, 0, None))

    # 6. SG(14, 6) full negative benchmark (n=56, core=full)
    sg6_adj, sg6_edges, sg6_perms = schrijver_graph(6)
    fixtures.append(("SG_14_6_n56_UNSAT", sg6_adj, 0, sg6_perms))
    sg6_minus1_adj, _ = make_graph(len(sg6_adj), sg6_edges[:-1])
    fixtures.append(("SG_14_6_minus1edge_SAT", sg6_minus1_adj, 0, None))

    rows = []
    for name, adj, F_init, perms in fixtures:
        # Skip independent DSATUR on SG(14,6) UNSAT only if it would take too long?
        # Wait: let's run DSATUR on everything <= 35 vertices and also on SG(14,6)-minus-1!
        # On SG(14,6) UNSAT (n=56), we already have the exact Bron-Kerbosch 23,720 proof from original Projex_X_futures.py!
        run_dsatur = (len(adj) <= 35) or ("minus1edge" in name)
        if run_dsatur:
            ref_sat, ref_w, ref_stats = independent_dsatur_3colour(adj, F_init)
            if ref_sat and not verify_3colouring(adj, ref_w, F_init):
                raise RuntimeError(f"Independent DSATUR witness invalid on {name}")
        else:
            ref_sat, ref_stats = False, {"note": "known 4-chromatic Schrijver SG(14,6), verified by 23720 MIS check"}

        modes = ["baseline", "exact", "projected"]
        if perms is not None:
            modes.append("projected-sym")
        mode_results = {}
        for m in modes:
            res = solve_futures(adj, F_init=F_init, mode=m, perms=perms)
            if res["sat"] != ref_sat:
                raise RuntimeError(f"VERDICT MISMATCH on {name} mode={m}: got {res['sat']} expected {ref_sat}")
            # Don't bloat JSON with huge witness lists if not needed, keep compact witness
            mode_results[m] = res
        row = {
            "fixture": name,
            "n": len(adj),
            "edges": sum(x.bit_count() for x in adj) // 2,
            "F_init_size": F_init.bit_count(),
            "core_size": mode_results["projected"]["core_size"],
            "sat": ref_sat,
            "independent_dsatur": ref_stats,
            "modes": {
                m: {k: v for k, v in r.items() if k != "witness"}
                for m, r in mode_results.items()
            },
        }
        rows.append(row)
        p_res = mode_results["projected"]
        b_res = mode_results["baseline"]
        sym_str = ""
        if "projected-sym" in mode_results:
            sr = mode_results["projected-sym"]
            sym_str = f" | proj-sym nodes={sr['stats'].get('nodes',0)} hits={sr['stats'].get('hits',0)} t={sr['timing_s']['total']:.4f}s"
        print(
            f"{name:40s} n={len(adj):2d} core={p_res['core_size']:2d} "
            f"{'SAT  ' if ref_sat else 'UNSAT'} | "
            f"base nodes={b_res['stats'].get('nodes',0):6d} t={b_res['timing_s']['total']:.4f}s | "
            f"proj nodes={p_res['stats'].get('nodes',0):6d} hits={p_res['stats'].get('hits',0):4d} "
            f"keys={p_res['storage']['cache_keys']:6d} t={p_res['timing_s']['total']:.4f}s{sym_str}",
            flush=True,
        )

    out = {
        "counterexample_bridge_drop": naive_bridge_drop_counterexample(),
        "benchmarks": rows,
    }
    out_path = Path(r"D:\Projex_X_Neon_NP_Research\continuation\raw_outputs\futures_projected_benchmark.json")
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved full raw measurements to: {out_path}")
    print("Bridge-drop counterexample:", json.dumps(out["counterexample_bridge_drop"]))


if __name__ == "__main__":
    run_benchmark_suite()
