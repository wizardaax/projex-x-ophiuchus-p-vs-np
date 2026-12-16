#!/usr/bin/env python3
"""
track_b_crossover_and_ac_analysis.py
====================================
Pure offline mathematical analysis (zero equation changes, zero invented coefficients):
  1. Documents exact provenance of 601 = T + 1 (fixed test horizon T=600 in Track B
     vs live dynamic T = max(all_actor_trials, n_trials) in xova_conflict_nogood_gate.py).
  2. Computes the exact opposing-behaviour crossover between UCB1 exploration radius
     R(S, T) = sqrt(2 * ln(T + 1) / S) and asymmetric reweighting sensitivity
     Delta(S, eps) = (1 + eps)*P - N = (eps / 2) * S at balanced zero D = P - N = 0:
       S*(T, eps) = (8 * ln(T + 1) / eps^2)^(1/3).
  3. Records the exact A vs C top-5 candidate table explaining why both positive A_flow
     values (+0.214227 vs +1.091420) returned the same Q1 document.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "results" / "track_b_crossover_and_ac_analysis.json"


def ucb_radius(S: int, T: int) -> float | None:
    if S <= 0:
        return None
    return math.sqrt(2.0 * math.log(T + 1.0) / float(S))


def live_weight_delta(S: int, eps: float) -> float:
    return (eps / 2.0) * float(S)


def crossover_S(T: int, eps: float) -> float:
    return (8.0 * math.log(T + 1.0) / (eps * eps)) ** (1.0 / 3.0)


def main() -> int:
    # 1. Exact reproduction of Track B balanced-zero rows at T=600, eps=0.01
    balanced_table = []
    for k in (0, 1, 3, 30, 40, 300):
        S = 2 * k
        r = ucb_radius(S, 600)
        d = live_weight_delta(S, 0.01)
        balanced_table.append({
            "P": k,
            "N": k,
            "D": 0,
            "S": S,
            "ucb_radius_T600": round(r, 6) if r is not None else None,
            "ucb_is_inf": (r is None),
            "asymmetric_delta_eps001": round(d, 6),
            "dominant_term": "EXPLORATION" if (r is None or r > d) else "ASYMMETRIC_SENSITIVITY",
        })

    # 2. Crossover S*(T, eps) across horizons T and perturbations eps
    crossovers = []
    for T in (60, 600, 6000):
        for eps in (0.01, 0.05, 0.10):
            s_star = crossover_S(T, eps)
            crossovers.append({
                "T": T,
                "T_plus_1": T + 1,
                "eps": eps,
                "S_crossover": round(s_star, 4),
                "k_crossover_each_side": round(s_star / 2.0, 4),
                "value_at_crossover": round(live_weight_delta(s_star, eps), 6),
            })

    # 3. Exact A vs C top-5 candidate table (read-only trace from live xova_find.py, paths logical)
    ac_trace = {
        "statement_A": "Two systems have identical observations today but different outcomes tomorrow.",
        "statement_C": "Two systems have different observations today but identical outcomes tomorrow.",
        "finding_1_net_cov_dominance": (
            "Zero Infinity and Persistence.docx is the ONLY candidate with net_cov=3 "
            "(matched_basis=['systems','identical','observations']); all other candidates have net_cov<=2. "
            "On Statement A, rank #2 (Adam Hive Hub v3) actually had higher A_flow (0.463255 > 0.214227) "
            "and higher sa_term (1.118396 > 1.115226), yet rank #1 still won because integer net_cov is "
            "the primary sort key in (net_cov, sa_term, prov_rank)."
        ),
        "finding_2_stopword_drop": (
            "The word 'different' was removed as a stopword from both A and C bases before V274 ran. "
            "The only remaining difference between A's basis and C's basis was swapping the order of "
            "'identical' and 'observations', which changed A_flow from +0.214227 to +1.091420 without "
            "representing the 'identical vs different' contrast itself."
        ),
        "finding_3_negative_clamp_not_cause": (
            "Both A (+0.214227) and C (+1.091420) had strictly positive A_flow, confirming that "
            "removing max(0.0, A_flow) alone cannot resolve the A vs C retrieval failure."
        ),
        "A_basis": ["two", "systems", "identical", "observations", "outcomes", "tomorrow"],
        "C_basis": ["two", "systems", "observations", "identical", "outcomes", "tomorrow"],
        "A_top5": [
            {"ref": "Zero Infinity and Persistence.docx", "net_cov": 3, "S_frob": 0.900999, "A_flow": 0.214227, "sa_term": 1.115226, "prov_rank": 2},
            {"ref": "Adam Hive Hub v3_251119_215749.pdf.ocr.txt", "net_cov": 2, "S_frob": 0.655141, "A_flow": 0.463255, "sa_term": 1.118396, "prov_rank": 2},
            {"ref": "memory_graph.json (ADAMS_2025_DERIVATION_METHODOLOGY.md)", "net_cov": 2, "S_frob": 0.558872, "A_flow": 0.395182, "sa_term": 0.954054, "prov_rank": 1},
            {"ref": "mesh_runner.py", "net_cov": 2, "S_frob": 0.513896, "A_flow": 0.36338, "sa_term": 0.877276, "prov_rank": 2},
            {"ref": "mesh_runner_linux.py", "net_cov": 2, "S_frob": 0.50298, "A_flow": 0.355661, "sa_term": 0.858641, "prov_rank": 2},
        ],
        "C_top5": [
            {"ref": "Zero Infinity and Persistence.docx", "net_cov": 3, "S_frob": 0.900999, "A_flow": 1.09142, "sa_term": 1.992419, "prov_rank": 2},
            {"ref": "Adam Hive Hub v3_251119_215749.pdf.ocr.txt", "net_cov": 2, "S_frob": 0.655141, "A_flow": 0.463255, "sa_term": 1.118396, "prov_rank": 2},
            {"ref": "memory_graph.json (ADAMS_2025_DERIVATION_METHODOLOGY.md)", "net_cov": 2, "S_frob": 0.558872, "A_flow": 0.395182, "sa_term": 0.954054, "prov_rank": 1},
            {"ref": "mesh_runner.py", "net_cov": 2, "S_frob": 0.513896, "A_flow": 0.36338, "sa_term": 0.877276, "prov_rank": 2},
            {"ref": "mesh_runner_linux.py", "net_cov": 2, "S_frob": 0.50298, "A_flow": 0.355661, "sa_term": 0.858641, "prov_rank": 2},
        ],
    }

    report = {
        "provenance_of_601": {
            "formula": "sqrt(2 * ln(T + 1) / S)",
            "value_601": "T + 1 where T = 600 was a fixed test constant (total_trials_across_actions=600) in Track B so all 5 rows shared the same horizon as the largest row (300,300) with S=600.",
            "live_production_T": "In live xova_conflict_nogood_gate.py, T is NOT fixed at 600; it is dynamically computed as max(all_actor_trials, n_trials) from hidden_zero_gate_telemetry.jsonl.",
        },
        "opposing_behaviour_balanced_zero": {
            "exploration_scaling": "R(S, T) = sqrt(2 * ln(T + 1) / S) ~ O(S^(-1/2)) (strictly decreasing with S)",
            "asymmetric_sensitivity_scaling": "Delta(S, eps) = (1 + eps)*P - N = (eps / 2) * S ~ O(S) (strictly increasing with S)",
            "exact_crossover_formula": "S*(T, eps) = (8 * ln(T + 1) / eps^2)^(1/3)",
            "T600_eps001_table": balanced_table,
            "crossover_grid": crossovers,
        },
        "v274_ac_selection_dependency": ac_trace,
    }
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "S_star_T600_eps001": round(crossover_S(600, 0.01), 4),
        "k_star_T600_eps001": round(crossover_S(600, 0.01) / 2.0, 4),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
