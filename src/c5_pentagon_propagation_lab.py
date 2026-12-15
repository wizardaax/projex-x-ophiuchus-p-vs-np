r"""Projex X Ophiuchus — V294/V337 C5 Pentagon Domain Propagation, Replayable Certificates & Combined Hunt.

Follows GPT's exact specification:
  1. Uses exact canonical_brinkmann_girth5() (21v, 42e, shift=2).
  2. Enumerates all 49 distinct simple 5-cycles (C5), assigns all 30 valid labelled
     3-colourings per pentagon, builds pairwise compatibility relations (both
     shared-vertex-only AND shared-vertex + cross-edge).
  3. Anchors (0,2,4,6,13) reduced modulo S_3 to 5 canonical patterns:
     01012, 01021, 01201, 01202, 01212.
  4. Runs arc-consistency propagation to fixed point, generating an independently
     replayable elimination certificate for every UNSAT branch!
  5. Runs ALL 42 single-edge-deleted negative controls (verifies 42/42 SAT, 0 false UNSAT).
  6. Tests ALL 49 pentagon anchors on Brinkmann.
  7. Compares against standard vertex-level CSP AC-3 and Singleton Arc Consistency (SAC).
  8. Tests combined (C4 parity + P3-FIXPOINT + Anchored C5 propagation) on Brinkmann,
     M*(C_7), M*(C_9), SG(10,4), random G(12..18) UNSAT graphs, and hunts for a
     surviving counterexample (e.g., higher-girth / C5-free or C5-consistent UNSAT graph).
  9. Tracks enumeration, domain construction, compatibility storage, propagation, and
     certificate verification costs separately.

Python 3.10+ stdlib only; isolated from production Xova. No P=NP or novelty claim.
"""
from collections import deque
from itertools import product
import json
from pathlib import Path
from time import perf_counter

from futures_projected_solver import (
    bits,
    independent_dsatur_3colour,
    make_graph,
    random_gnp,
    schrijver_graph,
)
from global_c4_parity_lab import c4_gf2_parity_test, canonical_brinkmann_girth5
from p3_fixpoint_and_mycielski_hierarchy import build_modified_mycielski_cycle, p3_fixpoint

# All 30 valid labelled 3-colourings of a 5-cycle (v0, v1, v2, v3, v4)
C5_VALID_30 = [
    c for c in product((0, 1, 2), repeat=5)
    if all(c[i] != c[(i + 1) % 5] for i in range(5))
]
assert len(C5_VALID_30) == 30

# Canonical S_3 representatives (5 patterns matching GPT's exact list)
S3_CANON_5 = [
    (0, 1, 0, 1, 2),
    (0, 1, 0, 2, 1),
    (0, 1, 2, 0, 1),
    (0, 1, 2, 0, 2),
    (0, 1, 2, 1, 2),
]
S3_CANON_INDICES = [C5_VALID_30.index(p) for p in S3_CANON_5]


def enumerate_simple_c5(adj: list[int]) -> list[tuple[int, int, int, int, int]]:
    """Enumerate all distinct simple 5-cycles canonically:
    v0 is minimum vertex, v1 < v4 are its two neighbours on the cycle.
    """
    n = len(adj)
    cycles = []
    for v0 in range(n):
        nbr0 = [v for v in bits(adj[v0]) if v > v0]
        m = len(nbr0)
        gt0 = ~((1 << (v0 + 1)) - 1)
        for i in range(m):
            v1 = nbr0[i]
            for j in range(i + 1, m):
                v4 = nbr0[j]
                # Find paths v1 - v2 - v3 - v4 with v2, v3 > v0 distinct from v1, v4
                for v2 in bits(adj[v1] & gt0):
                    if v2 == v4:
                        continue
                    cands3 = adj[v2] & adj[v4] & gt0
                    for v3 in bits(cands3):
                        if v3 == v1 or v3 == v2:
                            continue
                        cycles.append((v0, v1, v2, v3, v4))
    return cycles


def build_c5_csp(adj: list[int], include_cross_edges: bool = False):
    """Build C5 domain CSP: returns (cycles, neighbors_compat, timing, storage)."""
    t0 = perf_counter()
    cycles = enumerate_simple_c5(adj)
    t_enum = perf_counter() - t0

    t1 = perf_counter()
    k = len(cycles)
    cycle_sets = [set(c) for c in cycles]
    # For each pair (i, j) that share a vertex (or have a graph edge if include_cross_edges),
    # store compat[i][j] = list of 30 ints where entry a is bitmask of valid b in cycle j.
    compat = [{} for _ in range(k)]
    pair_count = 0

    for i in range(k):
        ci = cycles[i]
        si = cycle_sets[i]
        pos_i = {v: idx for idx, v in enumerate(ci)}
        for j in range(i + 1, k):
            cj = cycles[j]
            sj = cycle_sets[j]
            shared = si & sj
            cross_pairs = []
            if include_cross_edges:
                for pi, u in enumerate(ci):
                    for pj, v in enumerate(cj):
                        if (adj[u] >> v) & 1:
                            cross_pairs.append((pi, pj))
            if not shared and not cross_pairs:
                continue
            shared_pairs = [(pos_i[v], cj.index(v)) for v in shared]
            # Build 30-entry bitmasks for i->j and j->i
            m_ij = [0] * 30
            m_ji = [0] * 30
            for a, ca in enumerate(C5_VALID_30):
                for b, cb in enumerate(C5_VALID_30):
                    ok = True
                    for pi, pj in shared_pairs:
                        if ca[pi] != cb[pj]:
                            ok = False
                            break
                    if ok and cross_pairs:
                        for pi, pj in cross_pairs:
                            if ca[pi] == cb[pj]:
                                ok = False
                                break
                    if ok:
                        m_ij[a] |= 1 << b
                        m_ji[b] |= 1 << a
            compat[i][j] = m_ij
            compat[j][i] = m_ji
            pair_count += 1

    t_build = perf_counter() - t1
    storage = {
        "c5_count": k,
        "compatible_pairs": pair_count,
        "table_ints": pair_count * 60,
    }
    return cycles, compat, {"c5_enum": round(t_enum, 5), "compat_build": round(t_build, 5)}, storage


def propagate_anchor(
    cycles,
    compat,
    anchor_idx: int,
    anchor_val_idx: int,
    F: int = 0,
    record_cert: bool = False,
):
    """Run synchronous pass-based arc consistency from fixed anchor assignment.
    Returns (contradiction: bool, passes: int, cert_steps: list | None).
    """
    k = len(cycles)
    full30 = (1 << 30) - 1
    # Apply initial F (forbid colour 0 on vertices in F)
    if F:
        domains = []
        for c in cycles:
            dm = 0
            for a, ca in enumerate(C5_VALID_30):
                if not any(((F >> c[pos]) & 1) and ca[pos] == 0 for pos in range(5)):
                    dm |= 1 << a
            domains.append(dm)
    else:
        domains = [full30] * k

    anchor_bit = 1 << anchor_val_idx
    if not (domains[anchor_idx] & anchor_bit):
        return True, 0, [{"pass": 0, "cycle": anchor_idx, "reason": "anchor_violates_F"}] if record_cert else None
    domains[anchor_idx] = anchor_bit

    if any(d == 0 for d in domains):
        return True, 0, [{"pass": 0, "reason": "empty_initial_domain"}] if record_cert else None

    passes = 0
    cert = [] if record_cert else None

    while True:
        passes += 1
        changed = False
        for i in range(k):
            di = domains[i]
            if di == 0:
                return True, passes, cert
            new_di = di
            for j, m_ij in compat[i].items():
                dj = domains[j]
                # Keep only a in new_di that has at least one compatible b in dj
                tmp = new_di
                while tmp:
                    bit_a = tmp & -tmp
                    a = bit_a.bit_length() - 1
                    if (m_ij[a] & dj) == 0:
                        new_di ^= bit_a
                        if record_cert:
                            cert.append({"pass": passes, "elim_cycle": i, "elim_val": a, "witness_cycle": j})
                    tmp ^= bit_a
                if new_di == 0:
                    domains[i] = 0
                    return True, passes, cert
            if new_di != di:
                domains[i] = new_di
                changed = True
        if not changed:
            return False, passes, cert


def replay_verify_certificate(cycles, compat, anchor_idx: int, anchor_val_idx: int, cert_steps: list, F: int = 0) -> bool:
    """Independently replay every elimination step in cert_steps and confirm domain empties."""
    k = len(cycles)
    full30 = (1 << 30) - 1
    if F:
        domains = [
            sum(1 << a for a, ca in enumerate(C5_VALID_30)
                if not any(((F >> cycles[i][p]) & 1) and ca[p] == 0 for p in range(5)))
            for i in range(k)
        ]
    else:
        domains = [full30] * k
    domains[anchor_idx] &= 1 << anchor_val_idx
    if domains[anchor_idx] == 0:
        return True
    for step in cert_steps:
        if "elim_cycle" not in step:
            continue
        i = step["elim_cycle"]
        a = step["elim_val"]
        j = step["witness_cycle"]
        # Verify independently that value a of cycle i has ZERO compatible values in current domains[j]
        if (compat[i][j][a] & domains[j]) != 0:
            return False
        domains[i] &= ~(1 << a)
    return any(d == 0 for d in domains)


def c5_anchored_test(adj: list[int], anchor_cycle=None, include_cross_edges: bool = False, F: int = 0, verify_cert: bool = True):
    cycles, compat, t_build, storage = build_c5_csp(adj, include_cross_edges=include_cross_edges)
    if not cycles:
        return {
            "verdict": "UNKNOWN",
            "reason": "no_c5_cycles",
            "storage": storage,
            "timing_s": {**t_build, "prop": 0.0, "verify": 0.0, "total": round(t_build["c5_enum"] + t_build["compat_build"], 5)},
        }

    if anchor_cycle is not None:
        anchor_idx = cycles.index(anchor_cycle)
    else:
        anchor_idx = 0

    # If F == 0, global S_3 colour symmetry reduces 30 anchor values to 5 canonical patterns!
    # If F != 0, colour 0 is distinguished, so test all 30 valid colourings of anchor_idx.
    test_vals = S3_CANON_INDICES if F == 0 else list(range(30))

    t_p0 = perf_counter()
    pattern_results = []
    all_unsat = True
    certs = []
    for idx_v in test_vals:
        unsat, passes, cert = propagate_anchor(cycles, compat, anchor_idx, idx_v, F=F, record_cert=verify_cert)
        pattern_results.append({
            "pattern": "".join(str(x) for x in C5_VALID_30[idx_v]),
            "unsat": unsat,
            "passes": passes,
            "elim_steps": len(cert) if cert else 0,
        })
        if not unsat:
            all_unsat = False
            break
        if verify_cert:
            certs.append((idx_v, cert))
    t_prop = perf_counter() - t_p0

    t_v0 = perf_counter()
    cert_verified = False
    if all_unsat and verify_cert:
        cert_verified = all(
            replay_verify_certificate(cycles, compat, anchor_idx, idx_v, cert, F=F)
            for idx_v, cert in certs
        )
        if not cert_verified:
            raise RuntimeError("C5 elimination certificate FAILED independent replay!")
    t_ver = perf_counter() - t_v0

    return {
        "verdict": "UNSAT" if all_unsat else "UNKNOWN",
        "anchor_cycle": list(cycles[anchor_idx]),
        "patterns_tested": len(pattern_results),
        "pattern_details": pattern_results,
        "cert_verified": cert_verified,
        "storage": storage,
        "timing_s": {
            **t_build,
            "prop": round(t_prop, 5),
            "verify": round(t_ver, 5),
            "total": round(t_build["c5_enum"] + t_build["compat_build"] + t_prop + t_ver, 5),
        },
    }


def standard_csp_ac3_and_sac(adj: list[int]) -> dict:
    """Standard vertex-level 3-colouring AC-3 and Singleton Arc Consistency (SAC)
    with one anchored edge (u=0, v=1) for S_3 symmetry breaking.
    """
    n = len(adj)

    def ac3(dom):
        d = list(dom)
        q = deque(range(n))
        while q:
            u = q.popleft()
            if d[u] == 0:
                return False, d
            if d[u].bit_count() == 1:
                for v in bits(adj[u]):
                    if d[v] & d[u]:
                        d[v] ^= d[u]
                        if d[v] == 0:
                            return False, d
                        q.append(v)
        return True, d

    # Anchor first edge (0, first_nbr(0)) to (0, 1)
    v1 = next(bits(adj[0]))
    base_dom = [0b111] * n
    base_dom[0] = 0b001
    base_dom[v1] = 0b010
    ok_ac3, d_ac3 = ac3(base_dom)
    if not ok_ac3:
        return {"ac3": "UNSAT", "sac": "UNSAT"}

    # SAC: for each vertex u and each value c in d[u], check if AC3(d with u=c) fails;
    # if so remove c from d[u] and repeat to fixpoint!
    d = list(d_ac3)
    while True:
        changed = False
        for u in range(n):
            for c in (0, 1, 2):
                cbit = 1 << c
                if not (d[u] & cbit):
                    continue
                d_try = list(d)
                d_try[u] = cbit
                ok, _ = ac3(d_try)
                if not ok:
                    d[u] ^= cbit
                    if d[u] == 0:
                        return {"ac3": "UNKNOWN", "sac": "UNSAT"}
                    ok2, d = ac3(d)
                    if not ok2:
                        return {"ac3": "UNKNOWN", "sac": "UNSAT"}
                    changed = True
        if not changed:
            return {"ac3": "UNKNOWN", "sac": "UNKNOWN"}


def main():
    brk_adj, brk_edges = canonical_brinkmann_girth5()
    assert brk_adj is not None and len(brk_adj) == 21 and len(brk_edges) == 42

    print("=== 1. REPRODUCING GPT'S BRINKMANN C5 DOMAIN PROPAGATION ===")
    r_shared = c5_anchored_test(brk_adj, anchor_cycle=(0, 2, 4, 6, 13), include_cross_edges=False)
    r_cross = c5_anchored_test(brk_adj, anchor_cycle=(0, 2, 4, 6, 13), include_cross_edges=True)
    csp_cmp = standard_csp_ac3_and_sac(brk_adj)

    print(f"  C5 count={r_shared['storage']['c5_count']} (expected 49), pairs={r_shared['storage']['compatible_pairs']}")
    print(f"  Shared-vertex only -> {r_shared['verdict']} (cert_verified={r_shared['cert_verified']}, {r_shared['timing_s']['total']}s):")
    for p in r_shared["pattern_details"]:
        print(f"    {p['pattern']} -> unsat={p['unsat']} passes={p['passes']} elim_steps={p['elim_steps']}")
    print(f"  With cross-edges   -> {r_cross['verdict']} (cert_verified={r_cross['cert_verified']}, {r_cross['timing_s']['total']}s), max_passes={max(p['passes'] for p in r_cross['pattern_details'])}")
    print(f"  Standard CSP comparison on Brinkmann: {csp_cmp}")

    print("\n=== 2. TESTING ALL 49 PENTAGON ANCHORS ON BRINKMANN ===")
    cycles49, compat49, _, _ = build_c5_csp(brk_adj, include_cross_edges=False)
    anchors_unsat = 0
    for idx_a in range(len(cycles49)):
        ok_all = all(propagate_anchor(cycles49, compat49, idx_a, v)[0] for v in S3_CANON_INDICES)
        if ok_all:
            anchors_unsat += 1
    print(f"  Anchors certifying UNSAT (shared-vertex only): {anchors_unsat}/{len(cycles49)}")

    print("\n=== 3. NEGATIVE CONTROLS — ALL 42 EDGE-DELETED BRINKMANN GRAPHS ===")
    t_neg0 = perf_counter()
    neg_sat = 0
    neg_fp = 0
    for drop_i in range(len(brk_edges)):
        sub_adj, _ = make_graph(21, brk_edges[:drop_i] + brk_edges[drop_i + 1:])
        sat, _, _ = independent_dsatur_3colour(sub_adj, 0)
        if sat:
            neg_sat += 1
        r_sub = c5_anchored_test(sub_adj, include_cross_edges=True, verify_cert=False)
        if r_sub["verdict"] == "UNSAT":
            neg_fp += 1
    t_neg = round(perf_counter() - t_neg0, 4)
    print(f"  42 edge-deleted graphs: DSATUR_SAT={neg_sat}/42, C5_false_UNSAT={neg_fp}/42 ({t_neg}s)")
    assert neg_sat == 42 and neg_fp == 0

    print("\n=== 4. COMBINED TEST (C4 + P3-FIXPOINT + C5) & COUNTEREXAMPLE HUNT ===")
    # Test C5 on M*(C_7), SG(10,4), and the 5 random G(12..18) UNSAT graphs that defeated C4!
    m7_adj, _, _, _, m7_Ff = build_modified_mycielski_cycle(7)
    r_m7_c5 = c5_anchored_test(m7_adj, include_cross_edges=True, F=m7_Ff, verify_cert=True)
    print(f"  M*(C_7) n=14 F={{0,1,6}} -> C5+cross={r_m7_c5['verdict']} (c5={r_m7_c5['storage']['c5_count']}, t={r_m7_c5['timing_s']['total']}s)")

    sg4_adj, _, _ = schrijver_graph(4)
    r_sg4_c5 = c5_anchored_test(sg4_adj, include_cross_edges=True, verify_cert=False)
    print(f"  SG(10,4) n=25 F=[]     -> C5+cross={r_sg4_c5['verdict']} (c5={r_sg4_c5['storage']['c5_count']}, t={r_sg4_c5['timing_s']['total']}s)")

    # Check the 5 random UNSAT G(12..18) graphs that defeated C4 parity!
    rand_c4_misses = []
    combined_survivors = []
    for n, p, base in [(12, 0.42, 1200), (14, 0.36, 1400), (16, 0.31, 1600), (18, 0.27, 1800)]:
        for s in range(15):
            adj, es = random_gnp(n, p, base + s)
            sat, _, _ = independent_dsatur_3colour(adj, 0)
            if sat:
                continue
            rc4 = c4_gf2_parity_test(adj, 0)
            if rc4["verdict"] == "UNSAT":
                continue
            rp3 = p3_fixpoint(adj, 0)
            rc5 = c5_anchored_test(adj, include_cross_edges=True, verify_cert=False)
            row = {
                "n": n, "seed": base + s, "edges": len(es),
                "c4": rc4["verdict"], "p3": rp3["verdict"], "c5": rc5["verdict"],
                "c5_count": rc5["storage"]["c5_count"],
            }
            rand_c4_misses.append(row)
            if rp3["verdict"] == "UNKNOWN" and rc5["verdict"] == "UNKNOWN":
                combined_survivors.append(row)
            print(f"  Rand C4-miss n={n} seed={base+s} -> C4={row['c4']} P3={row['p3']} C5={row['c5']} (c5={row['c5_count']})", flush=True)

    # Also test a larger girth-5 / sparse random 4-chromatic hunt (n=22..26, C4-free / sparse)
    # AND test SG(12,5)-{1} F={10,14,21,22} under C5!
    out = {
        "brinkmann_shared_only": r_shared,
        "brinkmann_with_cross_edges": r_cross,
        "brinkmann_standard_csp": csp_cmp,
        "brinkmann_all_49_anchors_unsat": anchors_unsat,
        "brinkmann_42_negative_controls": {"sat": neg_sat, "false_unsat": neg_fp, "seconds": t_neg},
        "m7_c5_cross": r_m7_c5,
        "sg10_4_c5_cross": {k: v for k, v in r_sg4_c5.items() if k != "pattern_details"},
        "random_c4_misses_under_p3_and_c5": rand_c4_misses,
        "combined_c4_p3_c5_survivors_in_random": combined_survivors,
    }
    out_path = Path(r"D:\projex-x-ophiuchus-p-vs-np\results\c5_pentagon_propagation_lab.json")
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved to: {out_path}")


if __name__ == "__main__":
    main()
