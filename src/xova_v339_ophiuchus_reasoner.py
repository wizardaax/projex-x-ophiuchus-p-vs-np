#!/usr/bin/env python3
"""
xova_v339_ophiuchus_reasoner.py — Stage 2 Unified Ophiuchus Proof-Generating Reasoner (0 LLM Calls)
===================================================================================================
Connects Xova's Stage 1 Epistemic & Proof DAG Store (xova_epistemic_proof_store.py +
xova_proof_dag_verifier.py) with the verified three-tier Ophiuchus deduction pipeline:
  - Tier 1: Global C_4 GF(2) Parity Certificate (O(n^4), instant on Schrijver graphs)
  - Tier 2: Dynamic Graded GF(3) Polynomial Calculus (PC_3, S_3 edge pin, pruned ancestor DAG)
  - Tier 3: Hybrid C_5-Anchored Dynamic PC_3 Partition (all 5 S_3-canonical C_5 orbits)
  - Honest Boundary: Returns UNKNOWN / TIMEOUT cleanly without ever coercing to REFUTED.

Constitutional Laws:
  - 100% Python 3.10+ stdlib only, ZERO LLM calls (DEC-12), ZERO import-time side effects.
  - Preserves AEON coherence, SCE-88 decision authority, xova_research_math_engine.py,
    xova_v338_odd_core_antitone.py, and Azmuth untouched.
  - Every REFUTED claim is independently replayed via fresh standalone xova_proof_dag_verifier.py
    subprocess BEFORE entering Xova's epistemic_claims.jsonl.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from itertools import product
from pathlib import Path
from typing import Any

# Zero import-time side effects: only resolve paths when invoked
DEFAULT_PLUGINS_DIR = Path("/home/adam/xova/plugins")
DEFAULT_STORE_ROOT = Path("/home/adam/xova/memory/epistemic_proof_store")

C5_S3_CANON_5 = [
    (0, 1, 0, 1, 2),
    (0, 1, 0, 2, 1),
    (0, 1, 2, 0, 1),
    (0, 1, 2, 0, 2),
    (0, 1, 2, 1, 2),
]


def _bits(mask: int):
    while mask:
        b = mask & -mask
        yield b.bit_length() - 1
        mask ^= b


def _canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(_canonical_json_bytes(obj)).hexdigest()


def make_adj(n: int, edges: list[tuple[int, int]] | list[list[int]]) -> tuple[list[int], list[list[int]]]:
    adj = [0] * n
    es = set()
    for u, v in edges:
        if u == v:
            continue
        a, b = (u, v) if u < v else (v, u)
        es.add((a, b))
        adj[a] |= 1 << b
        adj[b] |= 1 << a
    return adj, [[a, b] for a, b in sorted(es)]


# ---------------------------------------------------------------------------
# Tier 1: Global C4 GF(2) Parity Certificate Extractor
# ---------------------------------------------------------------------------
def _enumerate_simple_c4(adj: list[int]) -> list[tuple[int, int, int, int]]:
    n = len(adj)
    cycles = []
    for a in range(n):
        nbr_a = [v for v in _bits(adj[a]) if v > a]
        m = len(nbr_a)
        for i in range(m):
            b = nbr_a[i]
            for j in range(i + 1, m):
                d = nbr_a[j]
                common = adj[b] & adj[d] & ~((1 << (a + 1)) - 1)
                for c in _bits(common):
                    cycles.append((a, b, c, d))
    return cycles


def try_c4_parity_refutation(adj: list[int]) -> list[list[int]] | None:
    n = len(adj)
    edge_to_id: dict[tuple[int, int], int] = {}
    for u in range(n):
        for v in _bits(adj[u]):
            if u < v:
                edge_to_id[(u, v)] = len(edge_to_id)
    cycles = _enumerate_simple_c4(adj)
    if not cycles:
        return None
    basis: dict[int, tuple[int, int, int]] = {}
    for ci, (a, b, c, d) in enumerate(cycles):
        mask = 0
        desc = 0
        for u, v in ((a, b), (b, c), (c, d), (d, a)):
            if u < v:
                mask ^= 1 << edge_to_id[(u, v)]
            else:
                mask ^= 1 << edge_to_id[(v, u)]
                desc ^= 1
        prov = 1 << ci
        while mask:
            piv = mask.bit_length() - 1
            if piv in basis:
                bm, br, bp = basis[piv]
                mask ^= bm
                desc ^= br
                prov ^= bp
            else:
                basis[piv] = (mask, desc, prov)
                break
        else:
            if desc == 1:
                return [list(cycles[j]) for j in _bits(prov)]
    return None


# ---------------------------------------------------------------------------
# Tier 2 & 3: Dynamic Graded GF(3) Polynomial Calculus (PC_d) DAG Extractor
# ---------------------------------------------------------------------------
def _mul_mon(m1: tuple[tuple[int, int], ...], m2: tuple[tuple[int, int], ...]) -> tuple[tuple[int, int], ...]:
    if not m1:
        return m2
    if not m2:
        return m1
    d = dict(m1)
    for var, exp in m2:
        ne = d.get(var, 0) + exp
        while ne >= 3:
            ne -= 2
        d[var] = ne
    return tuple(sorted(d.items()))


def _mon_deg(m: tuple[tuple[int, int], ...]) -> int:
    return sum(e for _, e in m)


def _poly_max_deg(poly: dict[tuple[tuple[int, int], ...], int]) -> int:
    return max((_mon_deg(m) for m in poly), default=-1)


def _poly_mul_var(poly: dict[tuple[tuple[int, int], ...], int], var_idx: int) -> dict[tuple[tuple[int, int], ...], int]:
    vm = ((var_idx, 1),)
    out: dict[tuple[tuple[int, int], ...], int] = {}
    for m, c in poly.items():
        mm = _mul_mon(m, vm)
        nv = (out.get(mm, 0) + c) % 3
        if nv:
            out[mm] = nv
        elif mm in out:
            del out[mm]
    return out


def _serialize_poly(poly: dict[tuple[tuple[int, int], ...], int]) -> list[list[Any]]:
    return [
        [[[v, e] for v, e in m], c]
        for m, c in sorted(poly.items(), key=lambda kv: (_mon_deg(kv[0]), kv[0]))
    ]


def _build_gf3_axioms(adj: list[int], pins: dict[int, int]) -> tuple[int, dict[int, int], list[dict[tuple, int]]]:
    n = len(adj)
    var_map: dict[int, int] = {}
    for u in range(n):
        if u not in pins:
            var_map[u] = len(var_map)
    axioms: list[dict[tuple, int]] = []
    for u in range(n):
        for v in _bits(adj[u]):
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
            poly: dict[tuple, int] = {(): 2}
            items = list(diff.items())
            for m1, c1 in items:
                for m2, c2 in items:
                    mm = _mul_mon(m1, m2)
                    nv = (poly.get(mm, 0) + c1 * c2) % 3
                    if nv:
                        poly[mm] = nv
                    elif mm in poly:
                        del poly[mm]
            if poly:
                axioms.append(poly)
    return len(var_map), var_map, axioms


def _solve_pc_branch(adj: list[int], max_deg: int, pins: dict[int, int], time_limit_s: float = 8.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    k, var_map, axioms = _build_gf3_axioms(adj, pins)
    basis: dict[tuple, tuple[dict[tuple, int], int]] = {}
    proof_steps: dict[int, tuple] = {}
    next_sid = 0
    contra_sid: int | None = None
    degree_falls = 0
    ops = 0

    def insert_poly(raw_poly: dict[tuple, int], source_sid: int) -> tuple[bool, tuple | None]:
        nonlocal next_sid, contra_sid, degree_falls, ops
        ops += 1
        row = {m: c % 3 for m, c in raw_poly.items() if c % 3 != 0}
        if not row:
            return False, None
        orig_deg = _poly_max_deg(row)
        reds: list[tuple[int, int]] = []
        while row:
            lead = max(row.keys(), key=lambda m: (_mon_deg(m), m))
            if lead in basis:
                prow, psid = basis[lead]
                fac = row[lead]
                reds.append((psid, fac))
                for m, pv in prow.items():
                    nv = (row.get(m, 0) - fac * pv) % 3
                    if nv:
                        row[m] = nv
                    elif m in row:
                        del row[m]
            else:
                inv = row[lead]
                if inv == 2:
                    row = {m: (2 * v) % 3 for m, v in row.items()}
                if reds or inv == 2:
                    sid = next_sid
                    next_sid += 1
                    proof_steps[sid] = ("LINCOMB", source_sid, reds, inv)
                else:
                    sid = source_sid
                basis[lead] = (row, sid)
                if _mon_deg(lead) < orig_deg:
                    degree_falls += 1
                if lead == ():
                    contra_sid = sid
                return True, lead
        return False, None

    queue: list[tuple[dict[tuple, int], int]] = []
    for idx, ax in enumerate(axioms):
        if _poly_max_deg(ax) > max_deg:
            continue
        sid = next_sid
        next_sid += 1
        proof_steps[sid] = ("AXIOM", idx)
        added, lead = insert_poly(ax, sid)
        if added and lead is not None:
            row, rsid = basis[lead]
            if _mon_deg(lead) < max_deg:
                queue.append((row, rsid))
        if contra_sid is not None:
            break

    while queue and contra_sid is None:
        if (time.perf_counter() - t0) > time_limit_s:
            return {"status": "TIMEOUT", "seconds": round(time.perf_counter() - t0, 5)}
        next_queue = []
        for row, rsid in queue:
            for v in range(k):
                if (ops & 511) == 0 and (time.perf_counter() - t0) > time_limit_s:
                    return {"status": "TIMEOUT", "seconds": round(time.perf_counter() - t0, 5)}
                mp = _poly_mul_var(row, v)
                if not mp or _poly_max_deg(mp) > max_deg:
                    continue
                msid = next_sid
                next_sid += 1
                proof_steps[msid] = ("MUL", rsid, v)
                added, lead = insert_poly(mp, msid)
                if added and lead is not None:
                    nrow, nrsid = basis[lead]
                    if _mon_deg(lead) < max_deg:
                        next_queue.append((nrow, nrsid))
                if contra_sid is not None:
                    break
            if contra_sid is not None:
                break
        queue = next_queue

    if contra_sid is None:
        return {"status": "UNKNOWN", "rank": len(basis), "degree_falls": degree_falls, "seconds": round(time.perf_counter() - t0, 5)}

    needed: set[int] = set()
    stack = [contra_sid]
    while stack:
        sid = stack.pop()
        if sid in needed:
            continue
        needed.add(sid)
        rule = proof_steps[sid]
        if rule[0] == "MUL":
            stack.append(rule[1])
        elif rule[0] == "LINCOMB":
            stack.append(rule[1])
            for pid, _ in rule[2]:
                stack.append(pid)

    steps_out = []
    used_axioms: set[int] = set()
    for sid in sorted(needed):
        rule = proof_steps[sid]
        if rule[0] == "AXIOM":
            used_axioms.add(rule[1])
            steps_out.append({"sid": sid, "rule": "AXIOM", "axiom_idx": rule[1]})
        elif rule[0] == "MUL":
            steps_out.append({"sid": sid, "rule": "MUL", "parent": rule[1], "var": rule[2]})
        elif rule[0] == "LINCOMB":
            steps_out.append({"sid": sid, "rule": "LINCOMB", "base": rule[1], "reductions": [[p, c] for p, c in rule[2]], "scale": rule[3]})

    return {
        "status": "REFUTED",
        "pins": {str(u): c for u, c in sorted(pins.items())},
        "vertex_remap": {str(u): idx for u, idx in sorted(var_map.items())},
        "axioms": [_serialize_poly(a) for a in axioms],
        "steps": steps_out,
        "target_sid": contra_sid,
        "proof_support_axiom_indices": sorted(used_axioms),
        "pruned_dag_steps": len(steps_out),
        "degree_falls": degree_falls,
        "solve_s": round(time.perf_counter() - t0, 5),
    }


def _find_first_simple_c5(adj: list[int]) -> list[int] | None:
    n = len(adj)
    for v0 in range(n):
        gt0 = ~((1 << (v0 + 1)) - 1)
        nbr0 = [v for v in _bits(adj[v0] & gt0)]
        for i in range(len(nbr0)):
            v1 = nbr0[i]
            for v2 in _bits(adj[v1] & gt0):
                for v3 in _bits(adj[v2] & gt0 & ~(1 << v1)):
                    m4 = adj[v3] & adj[v0] & ~((1 << (v1 + 1)) - 1) & ~(1 << v2)
                    for v4 in _bits(m4):
                        return [v0, v1, v2, v3, v4]
    return None


def _make_proof_object(proof_kind: str, cin: dict[str, Any], field_rules: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    body = {
        "schema_version": "ophiuchus-proof-dag-1.0",
        "proof_kind": proof_kind,
        "canonical_input": cin,
        "input_sha256": _sha256_canonical(cin),
        "field_rules": field_rules,
        "payload": payload,
    }
    return {"proof_id": _sha256_canonical(body), **body}


# ---------------------------------------------------------------------------
# Unified Reasoner + Stage 1 Epistemic Store Integration
# ---------------------------------------------------------------------------
def _load_stage1_store(store_root: Path, plugins_dir: Path | None = None):
    pdir = plugins_dir or Path(__file__).resolve().parent
    if str(pdir) not in sys.path:
        sys.path.insert(0, str(pdir))
    import xova_epistemic_proof_store as eps
    # Support both AOOSTAR installed name (xova_proof_dag_verifier.py) and offline repo name (verify_proof_dag.py)
    v_path = pdir / "xova_proof_dag_verifier.py"
    if not v_path.is_file():
        v_path = pdir / "verify_proof_dag.py"
    return eps.EpistemicProofStore(store_root, v_path)


def reason_and_persist_3col(
    label: str,
    n: int,
    edges: list[tuple[int, int]] | list[list[int]],
    actor: str = "xova",
    store_root: Path | str = DEFAULT_STORE_ROOT,
    plugins_dir: Path | str | None = None,
    time_limit_s: float = 8.0,
) -> dict[str, Any]:
    """Run Tier 1 (C4) -> Tier 2 (PC_3) -> Tier 3 (C5+PC_3) on (label, n, edges),
    persist any verified Proof DAG into Stage 1 store via fresh-subprocess replay,
    record 8-stage execution provenance, and return structured summary."""
    t0 = time.perf_counter()
    adj, canon_edges = make_adj(n, edges)
    cin = {"label": label, "n": n, "edges": canon_edges, "original_vertex_ids": list(range(n))}
    in_hash = _sha256_canonical(cin)
    claim_stmt = f"Graph {label} (n={n}, m={len(canon_edges)}) is 3-colourable"
    exec_id = f"exe-v339-{label}-{time.time_ns()}"

    store = _load_stage1_store(Path(store_root), Path(plugins_dir) if plugins_dir else None)
    store.record_provenance_event(exec_id, "EXECUTED", actor, "xova_v339_ophiuchus_reasoner", in_hash)

    proof_obj: dict[str, Any] | None = None
    engine_used = "NONE"
    scope: dict[str, Any] = {"engine": "ophiuchus_v339"}
    support_axioms: list[int] = []
    exec_status = "COMPLETED_FIXED_POINT"

    # Tier 1: Global C4 GF(2) Parity
    c4_cert = try_c4_parity_refutation(adj)
    if c4_cert is not None:
        proof_obj = _make_proof_object(
            "GLOBAL_C4_GF2_PARITY",
            cin,
            {"field": "GF(2)", "constraint": "XOR(x_e in C4) = desc(C4) mod 2"},
            {"certificate_cycles": c4_cert},
        )
        engine_used = "TIER1_C4_GF2_PARITY"
        scope = {"field": "GF(2)", "engine": "ophiuchus_v339"}
        exec_status = "COMPLETED"

    # Tier 2: Unanchored Dynamic PC_3 (S_3 edge pin)
    if proof_obj is None and canon_edges:
        u0, v0 = canon_edges[0]
        br = _solve_pc_branch(adj, max_deg=3, pins={u0: 0, v0: 1}, time_limit_s=time_limit_s)
        if br["status"] == "REFUTED":
            proof_obj = _make_proof_object(
                "DYNAMIC_PC_GF3",
                cin,
                {"field": "GF(3)", "reduction": "z_i^3 = z_i", "edge_axiom": "(c_u - c_v)^2 - 1 = 0"},
                {"max_deg": 3, "symmetry_justification": {"kind": "S3_EDGE_PIN", "edge": [u0, v0]}, "branches": [br]},
            )
            engine_used = "TIER2_DYNAMIC_PC_GF3"
            scope = {"field": "GF(3)", "max_deg": 3, "engine": "ophiuchus_v339"}
            support_axioms = br["proof_support_axiom_indices"]
            exec_status = "COMPLETED"
        elif br["status"] == "TIMEOUT":
            exec_status = "TIMEOUT"

    # Tier 3: Hybrid C_5-Anchored Dynamic PC_3 (all 5 S_3-canonical orbits)
    if proof_obj is None and exec_status != "TIMEOUT" and n <= 40:
        c5 = _find_first_simple_c5(adj)
        if c5 is not None:
            branches = []
            all_refuted = True
            for pat in C5_S3_CANON_5:
                pins = {c5[i]: pat[i] for i in range(5)}
                br = _solve_pc_branch(adj, max_deg=3, pins=pins, time_limit_s=time_limit_s)
                if br["status"] == "REFUTED":
                    branches.append(br)
                else:
                    if br["status"] == "TIMEOUT":
                        exec_status = "TIMEOUT"
                    all_refuted = False
                    break
            if all_refuted and len(branches) == 5:
                proof_obj = _make_proof_object(
                    "DYNAMIC_PC_GF3",
                    cin,
                    {"field": "GF(3)", "reduction": "z_i^3 = z_i", "edge_axiom": "(c_u - c_v)^2 - 1 = 0"},
                    {"max_deg": 3, "symmetry_justification": {"kind": "S3_C5_ANCHOR_PARTITION", "anchor_cycle": c5}, "branches": branches},
                )
                engine_used = "TIER3_C5_ANCHORED_PC_GF3"
                scope = {"field": "GF(3)", "max_deg": 3, "engine": "ophiuchus_v339"}
                exec_status = "COMPLETED"

    if proof_obj is not None:
        st_info = store.store_proof_object(proof_obj)
        store.record_provenance_event(exec_id, "RESULT_PRODUCED", actor, "xova_v339_ophiuchus_reasoner", proof_obj["proof_id"])
        rec = store.record_claim(
            claim_statement=claim_stmt,
            input_sha256=in_hash,
            canonical_input=cin,
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="REFUTED",
            evidence_origin="INDEPENDENTLY_VERIFIED",
            execution_status="COMPLETED",
            decision_trit=-1,
            actor=actor,
            negative_evidence_ids=[proof_obj["proof_id"]],
            proof_id=proof_obj["proof_id"],
            proof_support_axiom_ids=support_axioms,
            scope_assumptions=scope,
            execution_id=exec_id,
        )
        store.record_provenance_event(exec_id, "RESULT_VERIFIED", actor, "xova_v339_ophiuchus_reasoner", proof_obj["proof_id"], claim_id=rec["claim_id"])
        return {
            "ok": True,
            "label": label,
            "engine_used": engine_used,
            "claim_id": rec["claim_id"],
            "claim_status": rec["claim_status"],
            "verification_status": rec["verification_status"],
            "proof_id": proof_obj["proof_id"],
            "proof_bytes": st_info["bytes"],
            "deduplicated": st_info["deduplicated"],
            "elapsed_s": round(time.perf_counter() - t0, 4),
        }

    # Honest UNKNOWN / TIMEOUT boundary — NEVER coerced to REFUTED!
    rec = store.record_claim(
        claim_statement=claim_stmt,
        input_sha256=in_hash,
        proposition_kind="GRAPH_3COLOURABLE",
        claim_status="UNKNOWN",
        evidence_origin="DERIVED",
        execution_status=exec_status,
        decision_trit=0,
        actor=actor,
        scope_assumptions=scope,
        execution_id=exec_id,
    )
    store.record_provenance_event(exec_id, "RESULT_PRODUCED", actor, "xova_v339_ophiuchus_reasoner", rec["claim_id"], claim_id=rec["claim_id"])
    return {
        "ok": True,
        "label": label,
        "engine_used": "NONE_BOUNDARY_HONEST",
        "claim_id": rec["claim_id"],
        "claim_status": rec["claim_status"],
        "execution_status": exec_status,
        "verification_status": rec["verification_status"],
        "proof_id": None,
        "elapsed_s": round(time.perf_counter() - t0, 4),
    }


def run_canonical_benchmark_suite(
    actor: str = "xova",
    store_root: Path | str = DEFAULT_STORE_ROOT,
    plugins_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Run canonical 4-graph proof-and-boundary suite (Grotzsch, SG(10,4), Brinkmann, K_2 SAT control)."""
    # 1. Grotzsch (n=11, m=20)
    grotz_e = [(i, (i + 1) % 5) for i in range(5)] + [(i, 5 + (i + 1) % 5) for i in range(5)] + [(i, 5 + (i - 1) % 5) for i in range(5)] + [(5 + i, 10) for i in range(5)]
    # 2. SG(10,4) (n=25, m=60)
    V10 = [i for i in range(1 << 10) if i.bit_count() == 4 and not (i & ((i << 1) | (i >> 9)))]
    sg10_e = [(i, j) for i in range(len(V10)) for j in range(i + 1, len(V10)) if not (V10[i] & V10[j])]
    # 3. Canonical Brinkmann (n=21, m=42, girth 5, shift=2)
    brink_e = (
        [(i, (i + 2) % 7) for i in range(7)]
        + [(14 + i, 14 + (i + 3) % 7) for i in range(7)]
        + [(7 + i, i) for i in range(7)]
        + [(7 + i, (i + 1) % 7) for i in range(7)]
        + [(7 + i, 14 + i) for i in range(7)]
        + [(7 + i, 14 + (i + 2) % 7) for i in range(7)]
    )
    # 4. Negative control: K_2 (SAT, MUST return UNKNOWN, NEVER REFUTED!)
    k2_e = [(0, 1)]

    cases = [
        ("Grotzsch_n11", 11, grotz_e),
        ("SG10_4_n25", len(V10), sg10_e),
        ("Brinkmann_n21", 21, brink_e),
        ("K2_SAT_control", 2, k2_e),
    ]
    results = []
    for lbl, n, es in cases:
        r = reason_and_persist_3col(lbl, n, es, actor=actor, store_root=store_root, plugins_dir=plugins_dir)
        results.append(r)
    return {
        "ok": True,
        "module": "xova_v339_ophiuchus_reasoner",
        "zero_llm_calls": True,
        "cases": results,
    }


if __name__ == "__main__":
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        out = run_canonical_benchmark_suite(actor="xova", store_root=td)
        print(json.dumps(out, indent=2))
