#!/usr/bin/env python3
"""
verify_proof_dag.py — Standalone, Zero-Trust Proof DAG & Certificate Verifier (Stage 0)
========================================================================================
CRITICAL CONSTITUTIONAL INVARIANTS:
  - Imports ZERO solver modules (100% Python 3.10+ stdlib only).
  - NEVER trusts solver-provided axioms blindly: reconstructs every axiom from scratch
    directly from the canonical graph `(n, edges)` and `pins`, and verifies symmetry
    justification / anchor partition completeness independently.
  - Strictly distinguishes:
      * INTEGRITY_FAILURE            (truncated JSON, malformed schema, SHA-256 mismatch)
      * LOGICAL_VERIFICATION_FAILURE (wrong arithmetic, bad axiom, missing parent, duplicate
                                      step ID, cycle, degree > max_deg, incomplete anchor
                                      partition, non-contradiction target, wrong graph)
      * VALID_REFUTATION             (100% independently replayed contradiction -> 1=0 or 0=1)
  - A corrupted proof is INVALID. It NEVER establishes SAT or the opposite claim.

Usage (fresh process):
  python src/verify_proof_dag.py <proof_object.json> [--against-graph <graph.json>]
Exit code 0 = VALID_REFUTATION; Exit code 2 = INTEGRITY_FAILURE; Exit code 3 = LOGICAL_VERIFICATION_FAILURE.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from itertools import product
from pathlib import Path
from time import perf_counter
from typing import Any

VERIFIER_VERSION = "stage0-verify-proof-dag-1.1.0"
MAX_FILE_BYTES = 50_000_000  # 50 MB safety ceiling against oversized malformed inputs
MAX_DAG_STEPS = 500_000


def _is_strict_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _is_hex_sha256(x: Any) -> bool:
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(obj)).hexdigest()


def self_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def fail_result(
    category: str,
    reason: str,
    t0: float,
    proof_id: str | None = None,
) -> dict[str, Any]:
    return {
        "verification_status": category,  # INTEGRITY_FAILURE or LOGICAL_VERIFICATION_FAILURE
        "valid": False,
        "reason": reason,
        "proof_id": proof_id,
        "verifier_version": VERIFIER_VERSION,
        "verifier_sha256": self_sha256(),
        "verify_s": round(perf_counter() - t0, 6),
    }


# ---------------------------------------------------------------------------
# Independent GF(3) Polynomial Arithmetic (mod z_i^3 = z_i)
# ---------------------------------------------------------------------------
def mul_mon(m1: tuple[tuple[int, int], ...], m2: tuple[tuple[int, int], ...]) -> tuple[tuple[int, int], ...]:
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


def mon_deg(m: tuple[tuple[int, int], ...]) -> int:
    return sum(e for _, e in m)


def poly_max_deg(poly: dict[tuple[tuple[int, int], ...], int]) -> int:
    return max((mon_deg(m) for m in poly), default=-1)


def poly_mul_var(poly: dict[tuple[tuple[int, int], ...], int], var_idx: int) -> dict[tuple[tuple[int, int], ...], int]:
    vm = ((var_idx, 1),)
    out: dict[tuple[tuple[int, int], ...], int] = {}
    for m, c in poly.items():
        mm = mul_mon(m, vm)
        nv = (out.get(mm, 0) + c) % 3
        if nv:
            out[mm] = nv
        elif mm in out:
            del out[mm]
    return out


def deserialize_poly(raw_terms: list[list[Any]]) -> dict[tuple[tuple[int, int], ...], int]:
    """Convert JSON [[[[var, exp], ...], coeff], ...] -> dict[mon_tuple, coeff mod 3]."""
    out: dict[tuple[tuple[int, int], ...], int] = {}
    for term in raw_terms:
        if not isinstance(term, list) or len(term) != 2:
            raise ValueError("malformed polynomial term")
        mon_raw, coeff = term
        if not isinstance(coeff, int) or coeff not in (1, 2):
            raise ValueError(f"invalid GF(3) coefficient {coeff!r}")
        mon = tuple((int(v), int(e)) for v, e in mon_raw)
        if any(e not in (1, 2) for _, e in mon):
            raise ValueError(f"invalid monomial exponent in {mon!r}")
        if list(mon) != sorted(mon):
            raise ValueError(f"unsorted monomial {mon!r}")
        if mon in out:
            raise ValueError(f"duplicate monomial {mon!r}")
        out[mon] = coeff
    return out


def reconstruct_gf3_edge_axioms(
    n: int,
    edges: list[list[int]],
    pins: dict[int, int],
    vertex_remap: dict[int, int],
) -> list[dict[tuple[tuple[int, int], ...], int]]:
    """Reconstruct exact GF(3) edge polynomials (c_u - c_v)^2 - 1 (mod 3) from scratch."""
    # Verify vertex_remap is a bijection from non-pinned vertices to 0..k-1
    unpinned = sorted(v for v in range(n) if v not in pins)
    if set(vertex_remap.keys()) != set(unpinned) or set(vertex_remap.values()) != set(range(len(unpinned))):
        raise ValueError("vertex_remap is not a valid bijection on unpinned vertices")
    for v, col in pins.items():
        if not (0 <= v < n) or col not in (0, 1, 2):
            raise ValueError(f"invalid pin ({v}: {col})")

    axioms: list[dict[tuple[tuple[int, int], ...], int]] = []
    for edge in edges:
        u, v = edge[0], edge[1]
        lu = ({(): pins[u]} if pins[u] != 0 else {}) if u in pins else {((vertex_remap[u], 1),): 1}
        lv = ({(): pins[v]} if pins[v] != 0 else {}) if v in pins else {((vertex_remap[v], 1),): 1}
        diff = dict(lu)
        for m, c in lv.items():
            nv = (diff.get(m, 0) - c) % 3
            if nv:
                diff[m] = nv
            elif m in diff:
                del diff[m]
        poly: dict[tuple[tuple[int, int], ...], int] = {(): 2}  # -1 mod 3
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
    return axioms


# ---------------------------------------------------------------------------
# Symmetry & Anchor Partition Completeness Verifiers
# ---------------------------------------------------------------------------
def verify_symmetry_justification(
    n: int,
    edge_set: set[tuple[int, int]],
    sym: dict[str, Any],
    branches: list[dict[str, Any]],
) -> tuple[bool, str]:
    kind = sym.get("kind")
    if kind == "NONE":
        if len(branches) != 1 or branches[0].get("pins"):
            return False, "symmetry NONE requires 1 branch with empty pins"
        return True, "ok"

    if kind == "S3_EDGE_PIN":
        if len(branches) != 1:
            return False, "S3_EDGE_PIN requires exactly 1 branch"
        pins = {int(k): int(v) for k, v in branches[0]["pins"].items()}
        if len(pins) != 2:
            return False, "S3_EDGE_PIN requires exactly 2 pinned vertices"
        vs = list(pins.keys())
        a, b = min(vs[0], vs[1]), max(vs[0], vs[1])
        if (a, b) not in edge_set:
            return False, f"S3_EDGE_PIN vertices ({a},{b}) are not an edge in G"
        if pins[vs[0]] == pins[vs[1]]:
            return False, "S3_EDGE_PIN pinned vertices must have distinct colours"
        return True, "ok"

    if kind == "S3_C5_ANCHOR_PARTITION":
        cyc = sym.get("anchor_cycle")
        if not isinstance(cyc, list) or len(cyc) != 5 or len(set(cyc)) != 5:
            return False, "S3_C5_ANCHOR_PARTITION requires 5 distinct cycle vertices"
        for i in range(5):
            u, v = cyc[i], cyc[(i + 1) % 5]
            if (min(u, v), max(u, v)) not in edge_set:
                return False, f"anchor_cycle edge ({u},{v}) not in graph G"
        # Check EVERY one of the 30 valid 3-colourings of C_5 is covered by at least one branch modulo S_3!
        valid_30 = [
            c for c in product((0, 1, 2), repeat=5)
            if all(c[i] != c[(i + 1) % 5] for i in range(5))
        ]
        # Canonicalize a 5-tuple up to S_3 colour permutation (first colour -> 0, first new -> 1, third -> 2)
        def canon_s3(tup: tuple[int, ...]) -> tuple[int, ...]:
            mp: dict[int, int] = {}
            out = []
            for x in tup:
                if x not in mp:
                    mp[x] = len(mp)
                out.append(mp[x])
            return tuple(out)

        required_orbits = {canon_s3(c) for c in valid_30}
        covered_orbits = set()
        for br in branches:
            pins = {int(k): int(v) for k, v in br["pins"].items()}
            if set(pins.keys()) != set(cyc):
                return False, "branch pins do not match anchor_cycle vertices"
            tup = tuple(pins[v] for v in cyc)
            if any(tup[i] == tup[(i + 1) % 5] for i in range(5)):
                return False, f"branch pin {tup} is not a proper 3-colouring of anchor_cycle"
            covered_orbits.add(canon_s3(tup))
        if covered_orbits != required_orbits:
            missing = sorted(required_orbits - covered_orbits)
            return False, f"INCOMPLETE_ANCHOR_PARTITION: missing {len(missing)} S3 orbits {missing}"
        return True, "ok"

    return False, f"unsupported symmetry justification kind: {kind!r}"


# ---------------------------------------------------------------------------
# Single-Branch Dynamic PC_d DAG Verifier
# ---------------------------------------------------------------------------
def verify_pc_branch(
    n: int,
    edges: list[list[int]],
    max_deg: int,
    branch: dict[str, Any],
) -> tuple[bool, str, int]:
    pins = {int(k): int(v) for k, v in branch["pins"].items()}
    vremap = {int(k): int(v) for k, v in branch["vertex_remap"].items()}
    k_vars = len(vremap)

    # 1. Independently reconstruct axioms from canonical graph + pins
    try:
        reconstructed_axioms = reconstruct_gf3_edge_axioms(n, edges, pins, vremap)
    except ValueError as exc:
        return False, f"axiom reconstruction failed: {exc}", 0

    # 2. If solver also stored axioms, verify exact match with our reconstructed axioms!
    if "axioms" in branch:
        stored_raw = branch["axioms"]
        if len(stored_raw) != len(reconstructed_axioms):
            return False, f"axiom count mismatch: stored {len(stored_raw)} vs reconstructed {len(reconstructed_axioms)}", 0
        for idx, raw_p in enumerate(stored_raw):
            try:
                sp = deserialize_poly(raw_p)
            except ValueError as exc:
                return False, f"malformed stored axiom {idx}: {exc}", 0
            if sp != reconstructed_axioms[idx]:
                return False, f"stored axiom {idx} does not match reconstructed graph axiom", 0

    # 3. Validate steps: no duplicate IDs, no missing parents, no cycles (DAG check!)
    steps_raw = branch.get("steps")
    target_sid = branch.get("target_sid")
    if not isinstance(steps_raw, list) or not steps_raw or not isinstance(target_sid, int):
        return False, "missing steps or target_sid", 0

    step_by_id: dict[int, dict[str, Any]] = {}
    for st in steps_raw:
        if not isinstance(st, dict) or "sid" not in st or "rule" not in st:
            return False, "malformed step entry", 0
        sid = st["sid"]
        if not isinstance(sid, int):
            return False, f"non-int sid {sid!r}", 0
        if sid in step_by_id:
            return False, f"DUPLICATE_STEP_ID: {sid}", 0
        step_by_id[sid] = st

    if target_sid not in step_by_id:
        return False, f"target_sid {target_sid} not present in steps", 0

    # Cycle detection + topological order via 3-colour DFS from target_sid
    state: dict[int, int] = {}  # 1 = visiting, 2 = visited
    topo: list[int] = []

    def dfs(sid: int) -> str | None:
        st_val = state.get(sid, 0)
        if st_val == 1:
            return f"CIRCULAR_DEPENDENCY involving step {sid}"
        if st_val == 2:
            return None
        if sid not in step_by_id:
            return f"MISSING_PARENT: step {sid}"
        state[sid] = 1
        st = step_by_id[sid]
        rule = st["rule"]
        if rule == "AXIOM":
            pass
        elif rule == "MUL":
            err = dfs(st.get("parent"))
            if err:
                return err
        elif rule == "LINCOMB":
            err = dfs(st.get("base"))
            if err:
                return err
            reds = st.get("reductions")
            if not isinstance(reds, list):
                return f"malformed reductions at step {sid}"
            for item in reds:
                if not isinstance(item, list) or len(item) != 2:
                    return f"malformed reduction pair at step {sid}"
                err = dfs(item[0])
                if err:
                    return err
        else:
            return f"unknown rule {rule!r} at step {sid}"
        state[sid] = 2
        topo.append(sid)
        return None

    dag_err = dfs(target_sid)
    if dag_err:
        return False, dag_err, 0

    # 4. Replay every step in topological order over GF(3) (mod z_i^3 = z_i)
    eval_poly: dict[int, dict[tuple[tuple[int, int], ...], int]] = {}
    for sid in topo:
        st = step_by_id[sid]
        rule = st["rule"]
        if rule == "AXIOM":
            ax_idx = st.get("axiom_idx")
            if not isinstance(ax_idx, int) or not (0 <= ax_idx < len(reconstructed_axioms)):
                return False, f"invalid axiom_idx {ax_idx!r} at step {sid}", 0
            p = dict(reconstructed_axioms[ax_idx])
        elif rule == "MUL":
            var_idx = st.get("var")
            if not isinstance(var_idx, int) or not (0 <= var_idx < k_vars):
                return False, f"invalid MUL var {var_idx!r} at step {sid}", 0
            p = poly_mul_var(eval_poly[st["parent"]], var_idx)
        elif rule == "LINCOMB":
            scale = st.get("scale")
            if scale not in (1, 2):
                return False, f"invalid GF(3) scale {scale!r} at step {sid}", 0
            p = dict(eval_poly[st["base"]])
            for pid, coeff in st["reductions"]:
                if coeff not in (1, 2):
                    return False, f"invalid GF(3) reduction coeff {coeff!r} at step {sid}", 0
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
            return False, f"unknown rule {rule!r}", 0

        d = poly_max_deg(p)
        if d > max_deg:
            return False, f"DEGREE_EXCEEDED: step {sid} has degree {d} > max_deg {max_deg}", 0

        # If solver recorded expected_poly on step, verify exact arithmetic match!
        if "expected_poly" in st:
            try:
                exp_p = deserialize_poly(st["expected_poly"])
            except ValueError as exc:
                return False, f"malformed expected_poly at step {sid}: {exc}", 0
            if p != exp_p:
                return False, f"ARITHMETIC_MISMATCH at step {sid}", 0

        eval_poly[sid] = p

    final_p = eval_poly[target_sid]
    if final_p != {(): 1}:
        return False, f"TARGET_NOT_CONTRADICTION: target_sid {target_sid} evaluated to {len(final_p)} terms (not 1=0)", 0
    return True, "ok", len(topo)


# ---------------------------------------------------------------------------
# Global C4 GF(2) Parity Certificate Verifier
# ---------------------------------------------------------------------------
def verify_c4_parity_certificate(
    n: int,
    edge_set: set[tuple[int, int]],
    cert: dict[str, Any],
) -> tuple[bool, str, int]:
    cycles = cert.get("certificate_cycles")
    if not isinstance(cycles, list) or not cycles:
        return False, "missing certificate_cycles", 0
    edge_parity: dict[tuple[int, int], int] = {}
    total_desc = 0
    for idx, cyc in enumerate(cycles):
        if not isinstance(cyc, list) or len(cyc) != 4 or len(set(cyc)) != 4:
            return False, f"invalid 4-cycle at index {idx}", 0
        for i in range(4):
            u, v = cyc[i], cyc[(i + 1) % 4]
            if not (0 <= u < n and 0 <= v < n):
                return False, f"vertex out of range in cycle {idx}", 0
            e = (min(u, v), max(u, v))
            if e not in edge_set:
                return False, f"edge {e} in cycle {idx} does not exist in G", 0
            edge_parity[e] = edge_parity.get(e, 0) ^ 1
            if u > v:
                total_desc ^= 1
    non_even = [e for e, p in edge_parity.items() if p != 0]
    if non_even:
        return False, f"C4 certificate edges did not cancel mod 2: {len(non_even)} odd edges", 0
    if total_desc != 1:
        return False, f"C4 certificate total descending parity is {total_desc} (expected 1 for 0=1 mod 2)", 0
    return True, "ok", len(cycles)


# ---------------------------------------------------------------------------
# Top-Level Proof Object Verifier
# ---------------------------------------------------------------------------
def verify_proof_file(proof_path: Path, against_graph_path: Path | None = None) -> dict[str, Any]:
    t0 = perf_counter()
    try:
        return _verify_proof_file_inner(proof_path, against_graph_path, t0)
    except Exception as exc:
        return fail_result("INTEGRITY_FAILURE", f"unhandled malformed-object error ({type(exc).__name__}): {exc}", t0)


def _verify_proof_file_inner(proof_path: Path, against_graph_path: Path | None, t0: float) -> dict[str, Any]:
    try:
        st_size = proof_path.stat().st_size
    except OSError as exc:
        return fail_result("INTEGRITY_FAILURE", f"cannot stat proof file: {exc}", t0)
    if st_size > MAX_FILE_BYTES:
        return fail_result("INTEGRITY_FAILURE", f"OVERSIZED_INPUT: {st_size} bytes > {MAX_FILE_BYTES}", t0)
    try:
        raw_text = proof_path.read_text(encoding="utf-8")
        obj = json.loads(raw_text)
    except Exception as exc:
        return fail_result("INTEGRITY_FAILURE", f"JSON parse/read failure (truncated or corrupted): {exc}", t0)

    if not isinstance(obj, dict):
        return fail_result("INTEGRITY_FAILURE", "proof object is not a JSON dict", t0)

    required = [
        "schema_version", "proof_id", "proof_kind", "canonical_input",
        "input_sha256", "field_rules", "payload",
    ]
    for fld in required:
        if fld not in obj:
            return fail_result("INTEGRITY_FAILURE", f"missing required field {fld!r}", t0, obj.get("proof_id") if isinstance(obj.get("proof_id"), str) else None)

    pid_raw = obj["proof_id"]
    if not _is_hex_sha256(pid_raw):
        return fail_result("INTEGRITY_FAILURE", f"invalid proof_id type/format: {type(pid_raw).__name__}", t0, None)
    if not isinstance(obj["schema_version"], str) or not isinstance(obj["proof_kind"], str):
        return fail_result("INTEGRITY_FAILURE", "schema_version and proof_kind must be strings", t0, pid_raw)
    if not _is_hex_sha256(obj["input_sha256"]):
        return fail_result("INTEGRITY_FAILURE", f"invalid input_sha256 type/format: {type(obj['input_sha256']).__name__}", t0, pid_raw)
    if not isinstance(obj["field_rules"], dict) or not isinstance(obj["payload"], dict):
        return fail_result("INTEGRITY_FAILURE", "field_rules and payload must be JSON objects", t0, pid_raw)

    # 1. Verify content-addressed proof_id SHA-256 (hash of object excluding proof_id & non-core metadata)
    body_for_hash = {k: v for k, v in obj.items() if k not in ("proof_id", "verifier_metadata")}
    expected_pid = sha256_canonical(body_for_hash)
    if pid_raw != expected_pid:
        return fail_result(
            "INTEGRITY_FAILURE",
            f"proof_id SHA-256 mismatch: declared {pid_raw[:16]} != actual {expected_pid[:16]}",
            t0,
            pid_raw,
        )

    # 2. Verify canonical_input SHA-256
    cin = obj["canonical_input"]
    if not isinstance(cin, dict) or "n" not in cin or "edges" not in cin:
        return fail_result("INTEGRITY_FAILURE", "malformed canonical_input", t0, pid_raw)
    actual_in_hash = sha256_canonical(cin)
    if obj["input_sha256"] != actual_in_hash:
        return fail_result(
            "INTEGRITY_FAILURE",
            f"input_sha256 mismatch: declared {obj['input_sha256'][:16]} != actual {actual_in_hash[:16]}",
            t0,
            pid_raw,
        )

    # 3. Optional replay against an external target graph (catches cross-graph certificate substitution!)
    if against_graph_path is not None:
        try:
            ext_g = json.loads(against_graph_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return fail_result("INTEGRITY_FAILURE", f"failed reading --against-graph: {exc}", t0, pid_raw)
        ext_hash = sha256_canonical(ext_g)
        if ext_hash != actual_in_hash:
            return fail_result(
                "LOGICAL_VERIFICATION_FAILURE",
                f"GRAPH_MISMATCH: proof is for input {actual_in_hash[:16]}, not target graph {ext_hash[:16]}",
                t0,
                pid_raw,
            )

    n = cin["n"]
    edges = cin["edges"]
    if not _is_strict_int(n) or n <= 0 or n > 100000 or not isinstance(edges, list):
        return fail_result("INTEGRITY_FAILURE", "invalid graph n/edges", t0, pid_raw)
    edge_set = set()
    for e in edges:
        if not isinstance(e, list) or len(e) != 2 or not (_is_strict_int(e[0]) and _is_strict_int(e[1])) or not (0 <= e[0] < e[1] < n):
            return fail_result("INTEGRITY_FAILURE", f"non-canonical edge {e!r}", t0, pid_raw)
        edge_set.add((e[0], e[1]))

    kind = obj["proof_kind"]
    payload = obj["payload"]

    if kind == "DYNAMIC_PC_GF3":
        if obj["field_rules"].get("field") != "GF(3)" or obj["field_rules"].get("reduction") != "z_i^3 = z_i":
            return fail_result("LOGICAL_VERIFICATION_FAILURE", "unsupported field_rules for DYNAMIC_PC_GF3", t0, pid_raw)
        max_deg = payload.get("max_deg")
        sym = payload.get("symmetry_justification")
        branches = payload.get("branches")
        if not _is_strict_int(max_deg) or max_deg < 1 or max_deg > 32 or not isinstance(sym, dict) or not isinstance(branches, list) or not branches:
            return fail_result("INTEGRITY_FAILURE", "malformed DYNAMIC_PC_GF3 payload", t0, pid_raw)
        for b_idx, br in enumerate(branches):
            if not isinstance(br, dict) or not isinstance(br.get("pins"), dict) or not isinstance(br.get("vertex_remap"), dict):
                return fail_result("INTEGRITY_FAILURE", f"malformed branch {b_idx} structure", t0, pid_raw)
            if isinstance(br.get("steps"), list) and len(br["steps"]) > MAX_DAG_STEPS:
                return fail_result("INTEGRITY_FAILURE", f"branch {b_idx} exceeds MAX_DAG_STEPS", t0, pid_raw)

        sym_ok, sym_msg = verify_symmetry_justification(n, edge_set, sym, branches)
        if not sym_ok:
            return fail_result("LOGICAL_VERIFICATION_FAILURE", sym_msg, t0, obj["proof_id"])

        total_steps = 0
        for b_idx, br in enumerate(branches):
            ok, msg, steps_cnt = verify_pc_branch(n, edges, max_deg, br)
            if not ok:
                return fail_result("LOGICAL_VERIFICATION_FAILURE", f"branch {b_idx}: {msg}", t0, obj["proof_id"])
            total_steps += steps_cnt

        return {
            "verification_status": "VALID_REFUTATION",
            "valid": True,
            "proof_kind": kind,
            "proof_id": obj["proof_id"],
            "input_sha256": actual_in_hash,
            "branches_verified": len(branches),
            "total_dag_steps_replayed": total_steps,
            "max_deg": max_deg,
            "verifier_version": VERIFIER_VERSION,
            "verifier_sha256": self_sha256(),
            "verify_s": round(perf_counter() - t0, 6),
        }

    if kind == "GLOBAL_C4_GF2_PARITY":
        if obj["field_rules"].get("field") != "GF(2)":
            return fail_result("LOGICAL_VERIFICATION_FAILURE", "unsupported field_rules for GLOBAL_C4_GF2_PARITY", t0, obj["proof_id"])
        ok, msg, cyc_cnt = verify_c4_parity_certificate(n, edge_set, payload)
        if not ok:
            return fail_result("LOGICAL_VERIFICATION_FAILURE", msg, t0, obj["proof_id"])
        return {
            "verification_status": "VALID_REFUTATION",
            "valid": True,
            "proof_kind": kind,
            "proof_id": obj["proof_id"],
            "input_sha256": actual_in_hash,
            "certificate_cycles_verified": cyc_cnt,
            "verifier_version": VERIFIER_VERSION,
            "verifier_sha256": self_sha256(),
            "verify_s": round(perf_counter() - t0, 6),
        }

    return fail_result("LOGICAL_VERIFICATION_FAILURE", f"unknown proof_kind {kind!r}", t0, obj["proof_id"])


def main() -> int:
    ap = argparse.ArgumentParser(description="Zero-trust standalone Proof DAG verifier (Stage 0)")
    ap.add_argument("proof_file", type=Path)
    ap.add_argument("--against-graph", type=Path, default=None)
    args = ap.parse_args()
    res = verify_proof_file(args.proof_file, args.against_graph)
    print(json.dumps(res, indent=2))
    if res["valid"]:
        return 0
    return 2 if res["verification_status"] == "INTEGRITY_FAILURE" else 3


if __name__ == "__main__":
    sys.exit(main())
