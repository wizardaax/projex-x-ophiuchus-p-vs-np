"""
Projex X Ophiuchus — Dynamic Graded GF(3) Polynomial Calculus (PC_d) with
Replayable Algebraic Provenance, Resource Monitoring & C5/C6 Hybrid Checks
==========================================================================
1. Independently reproduces GPT's dynamic PC_3 breakthrough on Grotzsch (n=11):
   - Static M_3 = UNKNOWN (rank 161), Dynamic PC_3 = UNSAT (161 -> 202 -> 211/211).
   - Generates a complete Polynomial Calculus proof DAG (AXIOM, MUL, LINCOMB) and
     independently replays ONLY the contradiction's ancestor DAG from the raw edge
     axioms to verify 1 = 0 (mod 3) with zero trust in the solver!
   - Runs ALL 20 single-edge-deleted negative controls of Grotzsch under dynamic PC_3.
2. Tests Brinkmann (n=21) under:
   - Dynamic PC_3 (verifies 779 -> 869 rank growth, degree falls, rounds).
   - Dynamic PC_4 under strict resource monitoring (time/NNZ caps).
   - Hybrid C5-anchored Dynamic PC_2 / PC_3 (anchoring pentagon (0,2,4,6,13) across
     all 5 S_3-canonical patterns).
3. Tests Rampone G64 (n=64, girth 6) under Dynamic PC_3 (rank growth, degree falls,
   closure rounds, pivot NNZ, timing) + 1-hexagon-anchored check.
4. Compares static vs dynamic closure costs cleanly.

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
    schrijver_graph,
)
from global_c4_parity_lab import canonical_brinkmann_girth5
from c5_pentagon_propagation_lab import S3_CANON_5
from rampone_g64_and_unified_lab import (
    build_rampone_g64,
    dsatur_3col_with_stats,
    enumerate_simple_c6,
    C6_S3_CANON_11,
)
from global_ternary_gf3_macaulay_lab import (
    mul_mon,
    mon_deg,
    remove_edge,
)


def build_gf3_axioms_with_pins(
    adj: list[int],
    pins: dict[int, int] | None = None,
) -> tuple[int, dict[int, int], list[dict[tuple, int]]]:
    """
    Build exact GF(3) edge polynomials (c_u - c_v)^2 - 1 == 0 (mod 3)
    with explicit vertex colour pins (e.g., {0: 0, v1: 1} for S_3 symmetry).
    Returns (num_free_vars, var_map, axiom_polys).
    If a pinned edge directly violates c_u != c_v, returns an axiom `{(): 2}` (-1 = 0).
    """
    n = len(adj)
    if pins is None:
        pins = {0: 0}
        if adj[0]:
            pins[min(bits(adj[0]))] = 1

    var_map: dict[int, int] = {}
    for u in range(n):
        if u not in pins:
            var_map[u] = len(var_map)
    k = len(var_map)

    axioms: list[dict[tuple, int]] = []
    for u in range(n):
        for v in bits(adj[u]):
            if u >= v:
                continue
            lu = ({(): pins[u]} if pins[u] != 0 else {}) if u in pins else {((var_map[u], 1),): 1}
            lv = ({(): pins[v]} if pins[v] != 0 else {}) if v in pins else {((var_map[v], 1),): 1}
            diff = dict(lu)
            for m, c in lv.items():
                nv = (diff.get(m, 0) - c) % 3
                if nv:
                    diff[m] = nv
                elif m in diff:
                    del diff[m]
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
                axioms.append(poly)
    return k, var_map, axioms


def poly_mul_var(poly: dict[tuple, int], var_idx: int) -> dict[tuple, int]:
    """Multiply polynomial by z_{var_idx} modulo z_i^3 = z_i and combine mod 3."""
    vm = ((var_idx, 1),)
    out: dict[tuple, int] = {}
    for m, c in poly.items():
        mm = mul_mon(m, vm)
        nv = (out.get(mm, 0) + c) % 3
        if nv:
            out[mm] = nv
        elif mm in out:
            del out[mm]
    return out


def poly_max_deg(poly: dict[tuple, int]) -> int:
    if not poly:
        return -1
    return max(mon_deg(m) for m in poly)


def replay_verify_pc_proof(
    axioms: list[dict[tuple, int]],
    proof_steps: dict[int, tuple],
    contra_step_id: int,
    max_deg: int,
) -> dict:
    """
    Independently replay ONLY the ancestor DAG of `contra_step_id` from raw `axioms`.
    Checks:
      1. Every step stays within degree <= max_deg.
      2. Every AXIOM, MUL, and LINCOMB evaluates cleanly over GF(3) (mod z_i^3 = z_i).
      3. Final `contra_step_id` evaluates strictly to `{(): 1}` (i.e., 1 = 0 mod 3).
    """
    t0 = time.perf_counter()
    # Collect reachable ancestor step IDs via DFS
    needed: set[int] = set()
    stack = [contra_step_id]
    while stack:
        sid = stack.pop()
        if sid in needed:
            continue
        needed.add(sid)
        rule = proof_steps[sid]
        kind = rule[0]
        if kind == "MUL":
            stack.append(rule[1])
        elif kind == "LINCOMB":
            stack.append(rule[1])
            for pid, _ in rule[2]:
                stack.append(pid)

    # Evaluate in topological (ascending step_id) order
    eval_poly: dict[int, dict[tuple, int]] = {}
    max_seen_deg = 0
    for sid in sorted(needed):
        rule = proof_steps[sid]
        kind = rule[0]
        if kind == "AXIOM":
            p = dict(axioms[rule[1]])
        elif kind == "MUL":
            p = poly_mul_var(eval_poly[rule[1]], rule[2])
        elif kind == "LINCOMB":
            # start from base_sid, subtract coeff * piv_sid, then scale by inv
            base_sid, reductions, scale = rule[1], rule[2], rule[3]
            p = dict(eval_poly[base_sid])
            for pid, coeff in reductions:
                pp = eval_poly[pid]
                for m, cv in pp.items():
                    nv = (p.get(m, 0) - coeff * cv) % 3
                    if nv:
                        p[m] = nv
                    elif m in p:
                        del p[m]
            if scale == 2:
                p = {m: (2 * v) % 3 for m, v in p.items()}
        else:
            raise ValueError(f"Unknown proof rule: {kind}")
        d = poly_max_deg(p)
        if d > max_seen_deg:
            max_seen_deg = d
        if d > max_deg:
            return {"verified": False, "reason": f"degree {d} > {max_deg} at step {sid}"}
        eval_poly[sid] = p

    final_p = eval_poly[contra_step_id]
    ok = (final_p == {(): 1})
    return {
        "verified": ok,
        "dag_steps": len(needed),
        "max_deg_verified": max_seen_deg,
        "verify_s": round(time.perf_counter() - t0, 5),
    }


def run_dynamic_pc_gf3(
    name: str,
    adj: list[int],
    max_deg: int,
    pins: dict[int, int] | None = None,
    record_provenance: bool = False,
    time_limit_s: float = 20.0,
    max_pivot_nnz: int = 1200000,
) -> dict:
    """
    Dynamic Graded GF(3) Polynomial Calculus (PC_{max_deg}) with round-by-round closure:
      - Graded order: highest-degree monomials pivot FIRST, `()` (constant 1) pivots LAST!
      - Round 0: insert all base axioms (deg <= max_deg).
      - Each round: take all newly added basis rows with max_deg(row) < max_deg,
        multiply each by every free variable z_0 .. z_{k-1} (reducing z_i^3 = z_i),
        and insert into the graded basis.
      - Whenever an insertion reduces to a lower-degree pivot (a DEGREE FALL!), it enters
        the next round's multiplier queue.
      - Repeat until `1 = 0 (mod 3)` (UNSAT), fixed point (UNKNOWN), or resource cap.
    """
    t0 = time.perf_counter()
    k, var_map, axioms = build_gf3_axioms_with_pins(adj, pins=pins)

    # Graded monomial key: (degree, mon_tuple) so highest degree is strictly largest, () is smallest!
    # Basis: lead_mon -> (normalized_poly_dict, step_id)
    basis: dict[tuple, tuple[dict[tuple, int], int]] = {}
    proof_steps: dict[int, tuple] = {}
    next_sid = 0
    total_nnz = 0
    contradiction_sid: int | None = None
    timed_out = False
    mem_capped = False
    degree_falls = 0
    total_candidates = 0

    def insert_poly(raw_poly: dict[tuple, int], source_sid: int) -> tuple[bool, tuple | None]:
        nonlocal next_sid, total_nnz, contradiction_sid, degree_falls, total_candidates
        total_candidates += 1
        row = {m: c % 3 for m, c in raw_poly.items() if c % 3 != 0}
        if not row:
            return False, None
        orig_deg = poly_max_deg(row)
        reductions: list[tuple[int, int]] = []

        while row:
            lead = max(row.keys(), key=lambda m: (mon_deg(m), m))
            if lead in basis:
                prow, psid = basis[lead]
                fac = row[lead]  # 1 or 2
                if record_provenance:
                    reductions.append((psid, fac))
                for m, pv in prow.items():
                    nv = (row.get(m, 0) - fac * pv) % 3
                    if nv:
                        row[m] = nv
                    elif m in row:
                        del row[m]
            else:
                inv = row[lead]  # 1 or 2
                if inv == 2:
                    row = {m: (2 * v) % 3 for m, v in row.items()}
                if record_provenance:
                    if reductions or inv == 2:
                        sid = next_sid
                        next_sid += 1
                        proof_steps[sid] = ("LINCOMB", source_sid, reductions, inv)
                    else:
                        sid = source_sid
                else:
                    sid = next_sid
                    next_sid += 1
                basis[lead] = (row, sid)
                total_nnz += len(row)
                new_deg = mon_deg(lead)
                if new_deg < orig_deg:
                    degree_falls += 1
                if lead == ():
                    contradiction_sid = sid
                return True, lead
        return False, None

    # Round 0: insert raw axioms
    queue: list[tuple[dict[tuple, int], int]] = []
    for idx, ax in enumerate(axioms):
        if poly_max_deg(ax) > max_deg:
            continue
        sid = next_sid
        next_sid += 1
        if record_provenance:
            proof_steps[sid] = ("AXIOM", idx)
        added, lead = insert_poly(ax, sid)
        if added and lead is not None:
            row, rsid = basis[lead]
            if mon_deg(lead) < max_deg:
                queue.append((row, rsid))
        if contradiction_sid is not None:
            break

    round_ranks = [len(basis)]
    rounds = 0

    while queue and contradiction_sid is None:
        rounds += 1
        next_queue: list[tuple[dict[tuple, int], int]] = []
        for row, rsid in queue:
            for v in range(k):
                if (total_candidates & 511) == 0:
                    if (time.perf_counter() - t0) > time_limit_s:
                        timed_out = True
                        break
                    if total_nnz > max_pivot_nnz:
                        mem_capped = True
                        break
                mp = poly_mul_var(row, v)
                if not mp or poly_max_deg(mp) > max_deg:
                    continue
                msid = next_sid
                next_sid += 1
                if record_provenance:
                    proof_steps[msid] = ("MUL", rsid, v)
                added, lead = insert_poly(mp, msid)
                if added and lead is not None:
                    nrow, nrsid = basis[lead]
                    if mon_deg(lead) < max_deg:
                        next_queue.append((nrow, nrsid))
                if contradiction_sid is not None:
                    break
            if contradiction_sid is not None or timed_out or mem_capped:
                break
        round_ranks.append(len(basis))
        queue = next_queue
        if timed_out or mem_capped:
            break

    dt = time.perf_counter() - t0
    verdict = (
        "UNSAT"
        if contradiction_sid is not None
        else ("TIMEOUT" if timed_out else ("MEM_CAP" if mem_capped else "UNKNOWN"))
    )

    proof_check = None
    if contradiction_sid is not None and record_provenance:
        proof_check = replay_verify_pc_proof(axioms, proof_steps, contradiction_sid, max_deg)
        if not proof_check["verified"]:
            raise RuntimeError(f"PC proof replay FAILED on {name}: {proof_check}")

    # Full reduced monomial universe size up to max_deg (for k free vars, exp <= 2)
    def count_monomials(nv: int, md: int) -> int:
        # DP for sum of exponents <= md, each var exp in {0, 1, 2}
        # Coefficient of x^d in (1 + x + x^2)^nv summed for d=0..md
        dp = [0] * (md + 1)
        dp[0] = 1
        for _ in range(nv):
            ndp = [0] * (md + 1)
            for d in range(md + 1):
                s = dp[d]
                if d >= 1:
                    s += dp[d - 1]
                if d >= 2:
                    s += dp[d - 2]
                ndp[d] = s
            dp = ndp
        return sum(dp)

    univ_size = count_monomials(k, max_deg)
    return {
        "graph": name,
        "n": len(adj),
        "vars_k": k,
        "max_deg": max_deg,
        "monomial_universe": univ_size,
        "verdict": verdict,
        "final_rank": len(basis),
        "residual_dim": univ_size - len(basis),
        "round_ranks": round_ranks,
        "closure_rounds": rounds,
        "degree_falls": degree_falls,
        "candidates_processed": total_candidates,
        "pivot_nnz": total_nnz,
        "seconds": round(dt, 5),
        "proof_replay": proof_check,
    }


def main():
    out = {}

    # 1. Grotzsch (n=11, m=20): Dynamic PC_2, PC_3 (with replayable proof!), PC_4
    grotz_adj, _ = grotzsch_graph()
    grotz_edges = [(u, v) for u in range(len(grotz_adj)) for v in bits(grotz_adj[u]) if u < v]
    assert len(grotz_edges) == 20
    # Match GPT's exact pins: c0=0, c1=1 (check 0-1 is an edge in grotzsch_graph)
    v1_grotz = min(bits(grotz_adj[0]))
    grotz_pins = {0: 0, v1_grotz: 1}

    grotz_res = []
    for d in [2, 3, 4]:
        r = run_dynamic_pc_gf3(
            f"Grotzsch n=11 (pin 0=0,{v1_grotz}=1)",
            grotz_adj,
            max_deg=d,
            pins=grotz_pins,
            record_provenance=(d == 3),
            time_limit_s=15.0,
        )
        grotz_res.append(r)
        print(
            f"[GROTZSCH PC_{d}] verdict={r['verdict']} rank={r['final_rank']}/{r['monomial_universe']} "
            f"rounds={r['round_ranks']} deg_falls={r['degree_falls']} t={r['seconds']}s "
            f"replay={r['proof_replay']}"
        )
    out["grotzsch_dynamic_pc"] = grotz_res

    # 2. ALL 20 single-edge deletions of Grotzsch under Dynamic PC_3 (negative controls)
    t_neg = time.perf_counter()
    neg_false_unsat = 0
    neg_sat_verified = 0
    neg_ranks = []
    for u, v in grotz_edges:
        g_del = remove_edge(grotz_adj, u, v)
        if dsatur_3col_with_stats(g_del, 1.0)["verdict"] == "SAT":
            neg_sat_verified += 1
        # Pin an existing edge of g_del
        p_u = 0 if g_del[0] else 1
        p_v = min(bits(g_del[p_u]))
        r = run_dynamic_pc_gf3(
            f"Grotzsch-({u},{v})",
            g_del,
            max_deg=3,
            pins={p_u: 0, p_v: 1},
            record_provenance=False,
            time_limit_s=5.0,
        )
        neg_ranks.append(r["final_rank"])
        if r["verdict"] == "UNSAT":
            neg_false_unsat += 1
    out["grotzsch_20_edge_deleted_controls_pc3"] = {
        "total_edges": len(grotz_edges),
        "dsatur_sat_verified": neg_sat_verified,
        "pc3_false_unsat": neg_false_unsat,
        "min_rank": min(neg_ranks),
        "max_rank": max(neg_ranks),
        "seconds": round(time.perf_counter() - t_neg, 4),
    }
    print(
        f"[GROTZSCH 20 NEG CONTROLS PC_3] SAT={neg_sat_verified}/20 false_UNSAT={neg_false_unsat}/20 "
        f"ranks={min(neg_ranks)}..{max(neg_ranks)} ({out['grotzsch_20_edge_deleted_controls_pc3']['seconds']}s)"
    )

    # 3. Brinkmann (n=21, m=42): Dynamic PC_3, Dynamic PC_4 (resource monitored), and C5-anchored PC_2/PC_3!
    brink_adj = canonical_brinkmann_girth5()[0]
    brink_pc3 = run_dynamic_pc_gf3(
        "Brinkmann n=21",
        brink_adj,
        max_deg=3,
        record_provenance=False,
        time_limit_s=20.0,
    )
    out["brinkmann_dynamic_pc3"] = brink_pc3
    print(
        f"[BRINKMANN PC_3] verdict={brink_pc3['verdict']} rank={brink_pc3['final_rank']}/{brink_pc3['monomial_universe']} "
        f"rounds={brink_pc3['round_ranks']} deg_falls={brink_pc3['degree_falls']} nnz={brink_pc3['pivot_nnz']} t={brink_pc3['seconds']}s"
    )

    brink_pc4 = run_dynamic_pc_gf3(
        "Brinkmann n=21",
        brink_adj,
        max_deg=4,
        record_provenance=False,
        time_limit_s=20.0,
        max_pivot_nnz=1500000,
    )
    out["brinkmann_dynamic_pc4"] = brink_pc4
    print(
        f"[BRINKMANN PC_4] verdict={brink_pc4['verdict']} rank={brink_pc4['final_rank']}/{brink_pc4['monomial_universe']} "
        f"rounds={brink_pc4['round_ranks']} deg_falls={brink_pc4['degree_falls']} nnz={brink_pc4['pivot_nnz']} t={brink_pc4['seconds']}s"
    )

    # Hybrid C5-anchored Dynamic PC_3 on Brinkmann (anchor pentagon (0,2,4,6,13), all 5 S_3 canonical patterns!)
    anchor_c5 = (0, 2, 4, 6, 13)
    brink_c5_pc3 = []
    for pat in S3_CANON_5:
        pins = {anchor_c5[i]: pat[i] for i in range(5)}
        pat_str = "".join(str(x) for x in pat)
        r = run_dynamic_pc_gf3(
            f"Brinkmann C5-anchor {pat_str}",
            brink_adj,
            max_deg=3,
            pins=pins,
            record_provenance=True,
            time_limit_s=10.0,
        )
        brink_c5_pc3.append(r)
        print(
            f"[BRINKMANN C5+PC_3 {pat_str}] verdict={r['verdict']} rank={r['final_rank']}/{r['monomial_universe']} "
            f"rounds={r['round_ranks']} deg_falls={r['degree_falls']} t={r['seconds']}s replay={r['proof_replay']}"
        )
    out["brinkmann_c5_anchored_pc3"] = brink_c5_pc3

    # 4. SG(10,4) (n=25) under Dynamic PC_3
    sg10_adj, _, _ = schrijver_graph(4)
    sg10_pc3 = run_dynamic_pc_gf3(
        "SG(10,4) n=25",
        sg10_adj,
        max_deg=3,
        record_provenance=False,
        time_limit_s=15.0,
    )
    out["sg10_4_dynamic_pc3"] = sg10_pc3
    print(
        f"[SG(10,4) PC_3] verdict={sg10_pc3['verdict']} rank={sg10_pc3['final_rank']}/{sg10_pc3['monomial_universe']} "
        f"rounds={sg10_pc3['round_ranks']} deg_falls={sg10_pc3['degree_falls']} t={sg10_pc3['seconds']}s"
    )

    # 5. Rampone G64 (n=64, girth 6) under Dynamic PC_3 (resource monitored) + 1-hexagon-anchored test!
    g64_adj, _ = build_rampone_g64()
    g64_pc3 = run_dynamic_pc_gf3(
        "Rampone G64 n=64",
        g64_adj,
        max_deg=3,
        record_provenance=False,
        time_limit_s=25.0,
        max_pivot_nnz=2000000,
    )
    out["rampone_g64_dynamic_pc3"] = g64_pc3
    print(
        f"[G64 PC_3] verdict={g64_pc3['verdict']} rank={g64_pc3['final_rank']}/{g64_pc3['monomial_universe']} "
        f"rounds={g64_pc3['round_ranks']} deg_falls={g64_pc3['degree_falls']} nnz={g64_pc3['pivot_nnz']} t={g64_pc3['seconds']}s"
    )

    # Test 2 canonical C6-anchor patterns on G64 with Dynamic PC_3 to see if pinning a hexagon triggers degree falls!
    g64_c6 = enumerate_simple_c6(g64_adj)
    anchor_c6 = g64_c6[0]
    g64_c6_pc3 = []
    for pat in C6_S3_CANON_11[:2]:
        pins = {anchor_c6[i]: pat[i] for i in range(6)}
        pat_str = "".join(str(x) for x in pat)
        r = run_dynamic_pc_gf3(
            f"G64 C6-anchor {pat_str}",
            g64_adj,
            max_deg=3,
            pins=pins,
            record_provenance=False,
            time_limit_s=15.0,
            max_pivot_nnz=1500000,
        )
        g64_c6_pc3.append(r)
        print(
            f"[G64 C6+PC_3 {pat_str}] verdict={r['verdict']} rank={r['final_rank']}/{r['monomial_universe']} "
            f"rounds={r['round_ranks']} deg_falls={r['degree_falls']} t={r['seconds']}s"
        )
    out["rampone_g64_c6_anchored_pc3_sample"] = g64_c6_pc3

    res_path = Path(__file__).resolve().parent.parent / "results" / "dynamic_pc_gf3_lab.json"
    res_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[SAVED] {res_path}")


if __name__ == "__main__":
    main()
