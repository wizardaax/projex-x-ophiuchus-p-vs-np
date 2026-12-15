"""Projex X | Neon Continuation — Bit-Indexed Antitone Nogood Solver (Dual Binary-Indexed Constraints).

Replaces the O(|nogoods|) linear scan in superset_nogood_experiment.py with a pure
bit-parallel antitone subsumption index (exact dual of Projex_X_futures.py's cut index):
  - ng_index[v]: bitmask of nogood IDs j containing vertex v.
  - Superset check (exists M_j subseteq F?):
      blocked = 0
      for v in bits(core & ~F):
          blocked |= ng_index[v]
          if blocked == active_ng: break
      hits = active_ng & ~blocked
  - Backward subsumption on insert of M:
      subsumed = active_ng
      for v in bits(M): subsumed &= ng_index[v]
      active_ng &= ~subsumed

Benchmarks baseline vs bit-indexed conflict-support nogoods on:
  - Grötzsch M_4 (n=11), Mycielski M_5 (n=23)
  - Schrijver SG(8,3) n=16, SG(10,4) n=25, SG(12,5) n=36, SG(14,6) n=49
  - Edge-critical positive controls SG(14,6)-e (n=49)
  - Asymmetric random G(26..30, 4.7/n) controls (|Aut(G)| = 1)
  - Optional SG(16,7) n=64 (with honest wall-clock budget measurement)

Measures preprocess, search, reconstruct, verify, storage, and node counts separately.
Isolated from production Xova; Python 3.10+ stdlib only.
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


def solve_bit_indexed_nogoods(adj, F_init: int = 0, max_active_nogoods: int = 8192):
    t_pre0 = perf_counter()
    n = len(adj)
    U = (1 << n) - 1
    core = odd_core(adj)
    t_pre = perf_counter() - t_pre0

    # Cut index (exact same binary-indexed representation as Projex_X_futures.py)
    index = [0] * n
    known = set()
    cuts = []

    # Dual bit-parallel antitone nogood index
    ng_index = [0] * n
    nogoods = []
    active_ng = 0
    active_count = 0
    peak_active = 0
    subsumed_total = 0

    stats = Counter()
    found_I = None

    t_search0 = perf_counter()

    def expand(I: int, F: int):
        nonlocal found_I, active_ng, active_count, peak_active, subsumed_total
        stats["nodes"] += 1

        # 1. O(|core \ F|) early-exit bit-parallel superset check: exists M_j subseteq F?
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

        # 2. Binary-indexed odd-cycle cut propagation (identical to Projex_X_futures.py)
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
            best_cut = C
            best = C & ~F
            if not best:
                stats["dead"] += 1
                return False, C & F

        # 3. Disjoint-partition branching with conflict-support tracking & backjumping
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

        # 4. Insert compact support nogood with bit-parallel backward subsumption
        if support and active_count < max_active_nogoods:
            # Backward subsumption: drop any existing active nogood M_old supseteq support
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
            if active_count > peak_active:
                peak_active = active_count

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
        raise RuntimeError("Bit-indexed nogood solver verification FAILED!")

    return {
        "sat": sat,
        "n": n,
        "core_size": core.bit_count(),
        "stats": dict(stats),
        "storage": {
            "total_nogoods_inserted": len(nogoods),
            "final_active_nogoods": active_count,
            "peak_active_nogoods": peak_active,
            "subsumed_nogoods": subsumed_total,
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
    sg6_adj, sg6_edges, _ = schrijver_graph(6)
    sg6_m1_adj, _ = make_graph(len(sg6_adj), sg6_edges[:-1])

    cases = [
        ("Grotzsch_M4_n11_UNSAT", grotzsch_graph()[0], 0),
        ("Mycielski_M5_n23_UNSAT", mycielski_m5()[0], 0),
        ("SG_8_3_n16_UNSAT", schrijver_graph(3)[0], 0),
        ("SG_10_4_n25_UNSAT", schrijver_graph(4)[0], 0),
        ("SG_12_5_n36_UNSAT", schrijver_graph(5)[0], 0),
        ("SG_14_6_n49_UNSAT", sg6_adj, 0),
        ("SG_14_6_minus1edge_SAT", sg6_m1_adj, 0),
        ("Random_G28_p4.7_seed403", random_gnp(28, 4.7 / 28.0, 403)[0], 0),
        ("Random_G30_p4.7_seed501", random_gnp(30, 4.7 / 30.0, 501)[0], 0),
        ("Random_G30_p4.7_seed502", random_gnp(30, 4.7 / 30.0, 502)[0], 0),
        ("Random_G30_p4.7_seed503", random_gnp(30, 4.7 / 30.0, 503)[0], 0),
    ]

    rows = []
    for name, adj, F_init in cases:
        base = solve_futures(adj, F_init=F_init, mode="baseline")
        bi = solve_bit_indexed_nogoods(adj, F_init=F_init)
        if base["sat"] != bi["sat"]:
            raise RuntimeError(f"MISMATCH on {name}")
        if len(adj) <= 30:
            ref_sat, _, _ = independent_dsatur_3colour(adj, F_init)
            if ref_sat != bi["sat"]:
                raise RuntimeError(f"DSATUR MISMATCH on {name}")
        b_nodes = base["stats"]["nodes"]
        n_nodes = bi["stats"]["nodes"]
        b_t = base["timing_s"]["total"]
        n_t = bi["timing_s"]["total"]
        speedup = round(b_t / n_t, 3) if n_t > 0 else 0.0
        node_red = round(100.0 * (1.0 - n_nodes / b_nodes), 2) if b_nodes else 0.0
        row = {
            "name": name,
            "n": len(adj),
            "sat": bi["sat"],
            "baseline_nodes": b_nodes,
            "baseline_s": b_t,
            "bit_indexed_nodes": n_nodes,
            "bit_indexed_s": n_t,
            "node_reduction_pct": node_red,
            "wall_speedup_x": speedup,
            "nogood_hits": bi["stats"].get("nogood_hits", 0),
            "backjumps": bi["stats"].get("backjumps", 0),
            "storage": bi["storage"],
            "timing_s": bi["timing_s"],
        }
        rows.append(row)
        print(
            f"{name:26s} {'SAT  ' if row['sat'] else 'UNSAT'} | "
            f"base={b_nodes:6d} ({b_t:.4f}s) -> bitNG={n_nodes:6d} ({n_t:.4f}s) | "
            f"node_red={node_red:6.2f}% speedup={speedup:5.2f}x | "
            f"hits={row['nogood_hits']:4d} bj={row['backjumps']:4d} "
            f"active={bi['storage']['final_active_nogoods']:4d} sub={bi['storage']['subsumed_nogoods']:4d}",
            flush=True,
        )

    out_path = Path(r"D:\Projex_X_Neon_NP_Research\continuation\raw_outputs\bit_indexed_nogood_benchmark.json")
    out_path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved bit-indexed nogood results to: {out_path}")


if __name__ == "__main__":
    main()
