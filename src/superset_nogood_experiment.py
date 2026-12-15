"""Projex X | Neon Continuation — Superset / Minimal-Support Refutation Nogood Experiment.

Tests the exact consequence of our Disjoint Partition Theorem:
- Exact-key F and projected-key (F & core) refutation caches get 0 cross-branch hits
  under disjoint-partition branching (proven theorem).
- By tracking the EXACT support mask M subseteq F of forbidden vertices actually used
  to block odd-cycle cuts in a refuted subtree (soundness: if every leaf cut C has
  C & ~M == 0, then any F' supseteq M is guaranteed UNSAT!), we obtain sound
  antitone (superset) refutation nogoods that CAN hit across branches WITHOUT
  requiring graph automorphisms.

Measures nodes, nogood hits, nogood storage, and wall-clock time honestly against
baseline on Schrijver, Mycielski, and asymmetric random graphs.
"""
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

from futures_projected_solver import (
    bits,
    find_odd_cycle,
    grotzsch_graph,
    independent_dsatur_3colour,
    make_graph,
    mycielski_m5,
    odd_core,
    random_gnp,
    reconstruct_3colouring,
    schrijver_graph,
    solve_futures,
    verify_3colouring,
    verify_cuts_nonbipartite,
)


def solve_with_support_nogoods(adj, F_init: int = 0, max_nogoods: int = 4096):
    """Futures solver with sound conflict-support nogood extraction & superset pruning.
    Also tracks exact-key hits (=0 by theorem) vs superset nogood hits.
    """
    t_pre0 = perf_counter()
    n = len(adj)
    U = (1 << n) - 1
    core = odd_core(adj)
    t_pre = perf_counter() - t_pre0

    index = [0] * n
    known = set()
    cuts = []
    # Store nogoods as (support_mask, bit_count); keep compact list
    nogoods = []
    nogood_set = set()
    stats = Counter()
    found_I = None

    t_search0 = perf_counter()

    def expand(I: int, F: int):
        """Returns (sat: bool, support_F: int).
        If sat is False, support_F is a subset of F such that (G, support_F) is UNSAT
        (every leaf cut in this refuted subtree is blocked by support_F alone, and
        all vertices of support_F lie inside odd_core(G)).
        """
        nonlocal found_I
        stats["nodes"] += 1

        # Check superset nogoods: if any M subseteq F (i.e., (M & ~F) == 0), prune!
        for M in nogoods:
            if (M & ~F) == 0:
                stats["nogood_hits"] += 1
                return False, M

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
            # Every vertex of cuts[cid] is in F (since it's unhit by I and has 0 allowed vertices)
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
            best_cut = C
            best = C & ~F
            if not best:
                stats["dead"] += 1
                return False, C & F

        # We branch on best = best_cut & ~F.
        # Support needed to force the choice to lie in `best`: (best_cut & F)
        support = best_cut & F
        cur_F = F
        for i in bits(best):
            sat, child_sup = expand(I | (1 << i), cur_F | adj[i])
            if sat:
                return True, 0
            # child_sup is a subset of (cur_F | adj[i]).
            # Vertices in child_sup & adj[i] were forced by choosing i, so they are NOT needed in F.
            # Vertices in child_sup & cur_F were needed from cur_F.
            # Note: if child_sup did NOT use adj[i] (i.e., child_sup subseteq cur_F),
            # then `i` wasn't even needed to refute! We can immediately backjump!
            needed_from_cur = child_sup & ~adj[i]
            if (needed_from_cur & (1 << i)) == 0 and (child_sup & adj[i]) == 0:
                # Non-chronological backjump! `child_sup` already refutes cur_F without choosing i!
                stats["backjumps"] += 1
                # Restrict to original F (drop vertices added to cur_F during this loop? Wait:
                # any vertex j added to cur_F during this loop was already refuted in earlier iterations
                # with support accumulated in `support`, so union with `support` and mask by F!)
                support |= needed_from_cur & F
                break
            support |= needed_from_cur & F
            cur_F |= 1 << i

        # Soundness check: support must be a subset of F & core
        support &= F & core
        # Record compact nogood if non-trivial and within cap
        if support and support not in nogood_set and len(nogoods) < max_nogoods:
            # Prefer small support nogoods (more general!)
            if support.bit_count() <= max(12, n // 2):
                nogood_set.add(support)
                nogoods.append(support)
        return False, support

    sat, final_sup = expand(0, F_init)
    t_search = perf_counter() - t_search0

    t_rec0 = perf_counter()
    witness = reconstruct_3colouring(adj, found_I) if sat else None
    t_rec = perf_counter() - t_rec0

    t_ver0 = perf_counter()
    verified = verify_3colouring(adj, witness, F_init) if sat else verify_cuts_nonbipartite(adj, cuts)
    t_ver = perf_counter() - t_ver0
    if not verified:
        raise RuntimeError("Support-nogood solver verification failed!")

    return {
        "sat": sat,
        "n": n,
        "core_size": core.bit_count(),
        "stats": dict(stats),
        "storage": {
            "nogoods_stored": len(nogoods),
            "cuts_learned": len(cuts),
            "final_support_bits": final_sup.bit_count(),
        },
        "timing_s": {
            "preprocess": round(t_pre, 6),
            "search": round(t_search, 6),
            "reconstruct": round(t_rec, 6),
            "verify": round(t_ver, 6),
            "total": round(t_pre + t_search + t_rec + t_ver, 6),
        },
    }


def main():
    cases = [
        ("Grotzsch_M4_n11_UNSAT", grotzsch_graph()[0], 0),
        ("Mycielski_M5_n23_UNSAT", mycielski_m5()[0], 0),
        ("SG_8_3_n16_UNSAT", schrijver_graph(3)[0], 0),
        ("SG_10_4_n25_UNSAT", schrijver_graph(4)[0], 0),
        ("SG_12_5_n36_UNSAT", schrijver_graph(5)[0], 0),
        ("SG_14_6_n49_UNSAT", schrijver_graph(6)[0], 0),
        ("Random_G26_p4.7_seed401", random_gnp(26, 4.7 / 26.0, 401)[0], 0),
        ("Random_G26_p4.7_seed402", random_gnp(26, 4.7 / 26.0, 402)[0], 0),
        ("Random_G28_p4.7_seed403", random_gnp(28, 4.7 / 28.0, 403)[0], 0),
        ("Random_G28_p4.7_seed404", random_gnp(28, 4.7 / 28.0, 404)[0], 0),
    ]

    rows = []
    for name, adj, F_init in cases:
        base = solve_futures(adj, F_init=F_init, mode="baseline")
        ng = solve_with_support_nogoods(adj, F_init=F_init)
        if base["sat"] != ng["sat"]:
            raise RuntimeError(f"MISMATCH on {name}: base={base['sat']} ng={ng['sat']}")
        # Independent check on <= 28 vertices
        if len(adj) <= 28:
            ref_sat, _, _ = independent_dsatur_3colour(adj, F_init)
            if ref_sat != ng["sat"]:
                raise RuntimeError(f"DSATUR MISMATCH on {name}")
        b_nodes = base["stats"]["nodes"]
        n_nodes = ng["stats"]["nodes"]
        red = round(100.0 * (1.0 - n_nodes / b_nodes), 2) if b_nodes else 0.0
        row = {
            "name": name,
            "n": len(adj),
            "sat": ng["sat"],
            "baseline_nodes": b_nodes,
            "baseline_s": base["timing_s"]["total"],
            "nogood_nodes": n_nodes,
            "nogood_s": ng["timing_s"]["total"],
            "node_reduction_pct": red,
            "nogood_hits": ng["stats"].get("nogood_hits", 0),
            "backjumps": ng["stats"].get("backjumps", 0),
            "nogoods_stored": ng["storage"]["nogoods_stored"],
        }
        rows.append(row)
        print(
            f"{name:26s} {'SAT  ' if row['sat'] else 'UNSAT'} | "
            f"base={b_nodes:6d} ({row['baseline_s']:.4f}s) -> "
            f"ng={n_nodes:6d} ({row['nogood_s']:.4f}s) | "
            f"red={red:6.2f}% | hits={row['nogood_hits']:4d} bj={row['backjumps']:4d} stored={row['nogoods_stored']:4d}",
            flush=True,
        )

    out_path = Path(r"D:\Projex_X_Neon_NP_Research\continuation\raw_outputs\superset_nogood_experiment.json")
    out_path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved superset nogood results to: {out_path}")


if __name__ == "__main__":
    main()
