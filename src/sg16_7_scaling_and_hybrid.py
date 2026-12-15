"""Projex X | Neon Continuation — Hybrid Bit-Indexed Antitone Nogoods + Verified Aut(G) & SG(16,7) Scaling.

Tests combining:
  - Dual bit-indexed antitone nogood engine (conflict-support + backward subsumption + backjumping)
  - Verified dihedral Aut(G) orbit expansion of discovered odd-cycle cuts (zero heuristic hashes)
on SG(10,4) n=25, SG(12,5) n=36, SG(14,6) n=49, and SG(16,7) n=64 (with an honest 20s wall-clock
measurement probe so we measure real node rate & memory without hanging).

Isolated from production Xova; Python 3.10+ stdlib only.
"""
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

from futures_projected_solver import (
    bits,
    find_odd_cycle,
    odd_core,
    reconstruct_3colouring,
    schrijver_graph,
    verify_3colouring,
    verify_automorphisms,
    verify_cuts_nonbipartite,
)


def solve_hybrid_bitng(adj, F_init: int = 0, perms=None, max_active_nogoods: int = 16384, time_limit_s: float = 25.0):
    t_pre0 = perf_counter()
    n = len(adj)
    U = (1 << n) - 1
    core = odd_core(adj)
    use_orbits = perms is not None and len(perms) > 1
    if use_orbits and not verify_automorphisms(adj, perms):
        raise ValueError("Supplied permutations are NOT valid automorphisms of G!")
    t_pre = perf_counter() - t_pre0

    index = [0] * n
    known = set()
    cuts = []

    ng_index = [0] * n
    nogoods = []
    active_ng = 0
    active_count = 0
    peak_active = 0
    subsumed_total = 0

    stats = Counter()
    found_I = None
    timed_out = False

    t_search0 = perf_counter()
    deadline = t_search0 + time_limit_s

    def expand(I: int, F: int):
        nonlocal found_I, active_ng, active_count, peak_active, subsumed_total, timed_out
        stats["nodes"] += 1
        if (stats["nodes"] & 1023) == 0 and perf_counter() >= deadline:
            timed_out = True
            return False, 0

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
            if use_orbits:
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
            if timed_out:
                return False, 0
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
        if support and active_count < max_active_nogoods:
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

    sat, _ = expand(0, F_init)
    t_search = perf_counter() - t_search0

    t_ver0 = perf_counter()
    if timed_out:
        verified = verify_cuts_nonbipartite(adj, cuts)
        verdict = "TIMEOUT_INCOMPLETE"
    elif sat:
        w = reconstruct_3colouring(adj, found_I)
        verified = verify_3colouring(adj, w, F_init)
        verdict = "SAT"
    else:
        verified = verify_cuts_nonbipartite(adj, cuts)
        verdict = "UNSAT"
    t_ver = perf_counter() - t_ver0
    if not verified:
        raise RuntimeError("Verification failed!")

    return {
        "n": n,
        "core_size": core.bit_count(),
        "use_orbits": use_orbits,
        "verdict": verdict,
        "stats": dict(stats),
        "storage": {
            "cuts_learned": len(cuts),
            "total_nogoods_inserted": len(nogoods),
            "final_active_nogoods": active_count,
            "peak_active_nogoods": peak_active,
            "subsumed_nogoods": subsumed_total,
        },
        "timing_s": {
            "preprocess": round(t_pre, 6),
            "search": round(t_search, 6),
            "verify": round(t_ver, 6),
            "total": round(t_pre + t_search + t_ver, 6),
        },
    }


def main():
    rows = []
    for k in (4, 5, 6, 7):
        adj, _, perms = schrijver_graph(k)
        limit = 20.0 if k == 7 else 30.0
        for label, use_p in [("bitNG_no_aut", None), ("bitNG_plus_orbit_cuts", perms)]:
            r = solve_hybrid_bitng(adj, perms=use_p, time_limit_s=limit)
            r["graph"] = f"SG({2*k+2},{k})"
            r["variant"] = label
            rows.append(r)
            print(
                f"SG({2*k+2:2d},{k}) n={r['n']:2d} {label:22s} | {r['verdict']:18s} | "
                f"nodes={r['stats'].get('nodes',0):7d} hits={r['stats'].get('nogood_hits',0):6d} "
                f"bj={r['stats'].get('backjumps',0):5d} cuts={r['storage']['cuts_learned']:5d} "
                f"activeNG={r['storage']['final_active_nogoods']:5d} t={r['timing_s']['total']:.4f}s",
                flush=True,
            )

    out_path = Path(r"D:\Projex_X_Neon_NP_Research\continuation\raw_outputs\sg16_7_scaling_and_hybrid.json")
    out_path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved scaling & hybrid results to: {out_path}")


if __name__ == "__main__":
    main()
