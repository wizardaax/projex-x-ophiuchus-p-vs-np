r"""Projex X Ophiuchus — Hidden-Zero Pre-Structure & Polynomial Lookahead Lab.

Directly tests GPT's central question on the n=8 witness and harder graph families:
  "Can we calculate which possibilities will become impossible before expanding the
   search tree, while keeping the calculation polynomial in size?"

1. Exact Hidden-Zero Detection:
   For any feasible state (G, F) and vertex v not in F:
     - v is a TRUE HIDDEN ZERO (forced colour-0 backbone vertex) of (G, F) iff
       (G, F) is 3-colourable (count > 0) AND (G, F | {v}) is UNSAT (count == 0).
   Reproduces GPT's exact n=8 pair (State A: 8 colourings survive after 1 op vs
   State B: 0 colourings survive after 1 op).

2. Polynomial Pre-Structure Predictors (sound: 0 false positives, measured recall):
   - P0 (O(m)): Odd-cycle unit check — checks if G[V \ (F | {v})] is already forced
     impossible because G - (allowed) contains an odd cycle? Specifically, an odd cycle
     lies wholly inside F | {v} (so G[F | {v}] is non-bipartite!).
     Wait: ANY odd cycle wholly inside F' = F | {v} means NO vertex of that odd cycle
     can take colour 0 -> IMPOSSIBLE! Checking is_bipartite(G[F']) is O(n + m) EXACT!
   - P1 (O(n*(n+m))): Iterative polynomial closure of P0!
     If G[F | {v}] is non-bipartite, then v MUST take colour 0 -> force v in I and
     add N(v) to F (F <- F | N(v))! Repeat to fixpoint (polynomial O(n^2 (n+m)) worst case!).
     Then probe (F | {u}) with P1 closure!
   - Measure: What fraction of ALL true hidden zeros does polynomial P0 and P1 catch?
     And WHERE are the exact counterexamples (true hidden zeros invisible to P0 and P1)?

3. Cost & Neutrality:
   Measures exact recall, false-negative counterexamples, and wall-clock time.
   Does NOT assume P=NP or P!=NP. Python 3.10+ stdlib only.
"""
from itertools import product
import json
from pathlib import Path
from time import perf_counter

from futures_projected_solver import (
    bits,
    is_bipartite_subset,
    make_graph,
    odd_core,
    petersen_graph,
    grotzsch_graph,
    schrijver_graph,
    bridged_triangle_chain,
)
from rank_and_counterexample_lab import exact_feasible_mask_table


def count_3colourings_exact(adj: list[int], F: int) -> int:
    """Exact 3-colouring counter for small n <= 12 (independent brute-force oracle)."""
    n = len(adj)
    edges = [(u, v) for u in range(n) for v in bits(adj[u]) if u < v]
    total = 0
    for col in product((0, 1, 2), repeat=n):
        if any(((F >> u) & 1) and col[u] == 0 for u in range(n)):
            continue
        if all(col[u] != col[v] for u, v in edges):
            total += 1
    return total


def p0_local_unsat(adj: list[int], F: int) -> bool:
    """O(n + m) exact polynomial sufficient condition for UNSAT:
    If G[F] is non-bipartite, then there is an odd cycle whose vertices are ALL
    forbidden from colour 0 -> impossible to 3-colour!
    """
    return not is_bipartite_subset(adj, F)


def p1_poly_closure_unsat(adj: list[int], F: int) -> tuple[bool, int, int]:
    """Polynomial O(n^2 (n+m)) hidden-zero closure:
    Repeatedly find any vertex v not in F such that G[F | {v}] is non-bipartite.
    Such v MUST take colour 0 (forced backbone!), so all its neighbours N(v) MUST
    be forbidden from colour 0 (F <- F | N(v)).
    If at any point G[F] becomes non-bipartite (or two forced vertices are adjacent),
    return UNSAT=True!
    Returns (unsat: bool, final_F: int, forced_I: int).
    """
    n = len(adj)
    cur_F = F
    forced_I = 0
    if not is_bipartite_subset(adj, cur_F):
        return True, cur_F, forced_I
    changed = True
    while changed:
        changed = False
        for v in range(n):
            vbit = 1 << v
            if (cur_F & vbit) or (forced_I & vbit):
                continue
            if not is_bipartite_subset(adj, cur_F | vbit):
                # v is provably forced to colour 0!
                if adj[v] & forced_I:
                    return True, cur_F, forced_I
                forced_I |= vbit
                new_F = cur_F | adj[v]
                if new_F != cur_F:
                    cur_F = new_F
                    if not is_bipartite_subset(adj, cur_F):
                        return True, cur_F, forced_I
                    changed = True
    return False, cur_F, forced_I


def p2_poly_2step_probe_unsat(adj: list[int], F: int) -> bool:
    """Polynomial O(n^3 (n+m)) 2-step lookahead:
    Run P1 closure; then for every remaining free vertex v, check if BOTH
    (v takes colour 0 -> P1(F | N(v)) is UNSAT) AND (v avoids colour 0 -> P1(F | {v}) is UNSAT).
    """
    unsat, cur_F, forced_I = p1_poly_closure_unsat(adj, F)
    if unsat:
        return True
    n = len(adj)
    for v in range(n):
        vbit = 1 << v
        if (cur_F & vbit) or (forced_I & vbit):
            continue
        u0, _, _ = p1_poly_closure_unsat(adj, cur_F | adj[v])
        if not u0:
            continue
        u1, _, _ = p1_poly_closure_unsat(adj, cur_F | vbit)
        if u1:
            return True
    return False


def analyze_hidden_zeros_on_graph(name: str, adj: list[int], sample_all: bool = True):
    t0 = perf_counter()
    n = len(adj)
    feas, core = exact_feasible_mask_table(adj)
    total_pairs = 0
    true_hidden_zeros = 0
    p0_caught = 0
    p1_caught = 0
    p2_caught = 0
    false_positives = 0
    blind_spot_example = None
    gpt_like_pair = None

    # Scan all feasible F (for n <= 11, 2^n <= 2048 is instant!)
    for F in range(1 << n):
        if not ((feas >> F) & 1):
            continue
        for v in range(n):
            if (F >> v) & 1:
                continue
            total_pairs += 1
            F_next = F | (1 << v)
            true_unsat = not bool((feas >> F_next) & 1)

            c0 = p0_local_unsat(adj, F_next)
            c1, _, _ = p1_poly_closure_unsat(adj, F_next)
            c2 = p2_poly_2step_probe_unsat(adj, F_next) if not c1 else True

            if (c0 or c1 or c2) and not true_unsat:
                false_positives += 1

            if true_unsat:
                true_hidden_zeros += 1
                if c0:
                    p0_caught += 1
                if c1:
                    p1_caught += 1
                if c2:
                    p2_caught += 1
                if not c2 and blind_spot_example is None:
                    blind_spot_example = {
                        "F_bits": list(bits(F)),
                        "added_v": v,
                        "F_next_bits": list(bits(F_next)),
                        "p0": c0,
                        "p1": c1,
                        "p2": c2,
                        "true_unsat": True,
                    }

    # On n=8 witness, also find an exact GPT-like (A, B) pair with identical before-feasibility
    # where A leaves 8 valid colourings after adding v and B leaves 0!
    if n == 8:
        for F_a in range(1 << n):
            if not ((feas >> F_a) & 1):
                continue
            for v in range(n):
                if (F_a >> v) & 1:
                    continue
                if not ((feas >> (F_a | (1 << v))) & 1):
                    continue
                cnt_a_after = count_3colourings_exact(adj, F_a | (1 << v))
                if cnt_a_after == 8:
                    # Find a feasible F_b with same |F_b| where adding v kills all colourings
                    for F_b in range(1 << n):
                        if F_b == F_a or F_b.bit_count() != F_a.bit_count():
                            continue
                        if ((F_b >> v) & 1) or not ((feas >> F_b) & 1):
                            continue
                        if not ((feas >> (F_b | (1 << v))) & 1):
                            gpt_like_pair = {
                                "added_v": v,
                                "state_A_F": list(bits(F_a)),
                                "state_A_before_count": count_3colourings_exact(adj, F_a),
                                "state_A_after_count": cnt_a_after,
                                "state_B_F": list(bits(F_b)),
                                "state_B_before_count": count_3colourings_exact(adj, F_b),
                                "state_B_after_count": 0,
                                "p0_catches_B_after": p0_local_unsat(adj, F_b | (1 << v)),
                                "p1_catches_B_after": p1_poly_closure_unsat(adj, F_b | (1 << v))[0],
                            }
                            break
                if gpt_like_pair:
                    break
            if gpt_like_pair:
                break

    elapsed = round(perf_counter() - t0, 4)
    return {
        "name": name,
        "n": n,
        "core_size": core.bit_count(),
        "total_feasible_F_v_pairs": total_pairs,
        "true_hidden_zeros": true_hidden_zeros,
        "false_positives": false_positives,
        "p0_caught": p0_caught,
        "p0_recall_pct": round(100.0 * p0_caught / true_hidden_zeros, 2) if true_hidden_zeros else 100.0,
        "p1_caught": p1_caught,
        "p1_recall_pct": round(100.0 * p1_caught / true_hidden_zeros, 2) if true_hidden_zeros else 100.0,
        "p2_caught": p2_caught,
        "p2_recall_pct": round(100.0 * p2_caught / true_hidden_zeros, 2) if true_hidden_zeros else 100.0,
        "blind_spots_remaining_after_p2": true_hidden_zeros - p2_caught,
        "blind_spot_example": blind_spot_example,
        "gpt_like_pair": gpt_like_pair,
        "seconds": elapsed,
    }


def main():
    e8 = [(0, 1), (0, 5), (0, 7), (1, 3), (1, 4), (1, 6), (2, 5), (2, 6), (3, 4), (3, 5), (5, 6), (5, 7)]
    _, gr_edges = grotzsch_graph()
    sg2_adj, sg2_edges, _ = schrijver_graph(2)
    tri2_adj, _ = make_graph(6, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (0, 3)])

    fixtures = [
        ("Bridge_2tri_n6", tri2_adj),
        ("N8_Hankel_Witness_n8", make_graph(8, e8)[0]),
        ("SG_6_2_minus1edge_n9", make_graph(len(sg2_adj), sg2_edges[:-1])[0]),
        ("Petersen_n10", petersen_graph()[0]),
        ("Grotzsch_minus1edge_n11", make_graph(11, gr_edges[:-1])[0]),
    ]

    rows = []
    for name, adj in fixtures:
        r = analyze_hidden_zeros_on_graph(name, adj)
        assert r["false_positives"] == 0, f"Soundness violation on {name}!"
        rows.append(r)
        print(
            f"{name:26s} n={r['n']:2d} | true_HZ={r['true_hidden_zeros']:5d} | "
            f"P0={r['p0_recall_pct']:6.2f}% | P1={r['p1_recall_pct']:6.2f}% | "
            f"P2={r['p2_recall_pct']:6.2f}% | blind_after_P2={r['blind_spots_remaining_after_p2']:4d} | "
            f"FP={r['false_positives']} t={r['seconds']:.4f}s",
            flush=True,
        )
        if r["gpt_like_pair"]:
            print("  GPT-like (A vs B) exact pair:", json.dumps(r["gpt_like_pair"]))
        if r["blind_spot_example"]:
            print("  Blind spot (invisible to P0/P1/P2!):", json.dumps(r["blind_spot_example"]))

    out_path = Path(r"D:\projex-x-ophiuchus-p-vs-np\results\hidden_zero_prestructure_lab.json")
    out_path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved to: {out_path}")


if __name__ == "__main__":
    main()
