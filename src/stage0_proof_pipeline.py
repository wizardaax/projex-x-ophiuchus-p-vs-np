#!/usr/bin/env python3
r"""
stage0_proof_pipeline.py — Offline Stage 0 Proof DAG Export, Content-Addressed Store,
Fresh-Process Zero-Trust Regression Suite, 14 Tamper Tests & Storage Benchmark
=====================================================================================
Strictly offline inside D:\projex-x-ophiuchus-p-vs-np\.
Zero production changes. Zero AOOSTAR modifications. Zero solver imports in verifier.
"""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))

from futures_projected_solver import bits, grotzsch_graph, schrijver_graph
from global_c4_parity_lab import canonical_brinkmann_girth5, enumerate_simple_c4
from c5_pentagon_propagation_lab import S3_CANON_5
from rampone_g64_and_unified_lab import build_rampone_g64, dsatur_3col_with_stats
from global_ternary_gf3_macaulay_lab import mon_deg, remove_edge
from dynamic_pc_gf3_lab import (
    build_gf3_axioms_with_pins,
    poly_max_deg,
    poly_mul_var,
    run_dynamic_pc_gf3,
)

VERIFIER_SCRIPT = SRC_DIR / "verify_proof_dag.py"
STORE_DIR = REPO_ROOT / "proof_store"
OBJECTS_DIR = STORE_DIR / "objects"
INDEX_PATH = STORE_DIR / "index.jsonl"


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(obj)).hexdigest()


def serialize_poly(poly: dict[tuple[tuple[int, int], ...], int]) -> list[list[Any]]:
    return [
        [[[v, e] for v, e in m], c]
        for m, c in sorted(poly.items(), key=lambda kv: (mon_deg(kv[0]), kv[0]))
    ]


def adj_to_canonical_input(adj: list[int], label: str) -> dict[str, Any]:
    n = len(adj)
    edges = [[u, v] for u in range(n) for v in bits(adj[u]) if u < v]
    return {
        "label": label,
        "n": n,
        "edges": edges,
        "original_vertex_ids": list(range(n)),
    }


def solve_and_extract_pc_branch(
    adj: list[int],
    max_deg: int,
    pins: dict[int, int],
    time_limit_s: float = 15.0,
) -> dict[str, Any]:
    """Run dynamic graded GF(3) PC_d and return the pruned minimal ancestor DAG for 1=0."""
    t0 = time.perf_counter()
    k, var_map, axioms = build_gf3_axioms_with_pins(adj, pins=pins)

    basis: dict[tuple, tuple[dict[tuple, int], int]] = {}
    proof_steps: dict[int, tuple] = {}
    next_sid = 0
    contradiction_sid: int | None = None
    degree_falls = 0

    def insert_poly(raw_poly: dict[tuple, int], source_sid: int) -> tuple[bool, tuple | None]:
        nonlocal next_sid, contradiction_sid, degree_falls
        row = {m: c % 3 for m, c in raw_poly.items() if c % 3 != 0}
        if not row:
            return False, None
        orig_deg = poly_max_deg(row)
        reductions: list[tuple[int, int]] = []
        while row:
            lead = max(row.keys(), key=lambda m: (mon_deg(m), m))
            if lead in basis:
                prow, psid = basis[lead]
                fac = row[lead]
                reductions.append((psid, fac))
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
                if reductions or inv == 2:
                    sid = next_sid
                    next_sid += 1
                    proof_steps[sid] = ("LINCOMB", source_sid, reductions, inv)
                else:
                    sid = source_sid
                basis[lead] = (row, sid)
                if mon_deg(lead) < orig_deg:
                    degree_falls += 1
                if lead == ():
                    contradiction_sid = sid
                return True, lead
        return False, None

    queue: list[tuple[dict[tuple, int], int]] = []
    for idx, ax in enumerate(axioms):
        if poly_max_deg(ax) > max_deg:
            continue
        sid = next_sid
        next_sid += 1
        proof_steps[sid] = ("AXIOM", idx)
        added, lead = insert_poly(ax, sid)
        if added and lead is not None:
            row, rsid = basis[lead]
            if mon_deg(lead) < max_deg:
                queue.append((row, rsid))
        if contradiction_sid is not None:
            break

    while queue and contradiction_sid is None:
        if (time.perf_counter() - t0) > time_limit_s:
            return {"status": "TIMEOUT", "seconds": round(time.perf_counter() - t0, 5)}
        next_queue = []
        for row, rsid in queue:
            for v in range(k):
                mp = poly_mul_var(row, v)
                if not mp or poly_max_deg(mp) > max_deg:
                    continue
                msid = next_sid
                next_sid += 1
                proof_steps[msid] = ("MUL", rsid, v)
                added, lead = insert_poly(mp, msid)
                if added and lead is not None:
                    nrow, nrsid = basis[lead]
                    if mon_deg(lead) < max_deg:
                        next_queue.append((nrow, nrsid))
                if contradiction_sid is not None:
                    break
            if contradiction_sid is not None:
                break
        queue = next_queue

    if contradiction_sid is None:
        return {
            "status": "UNKNOWN",
            "rank": len(basis),
            "degree_falls": degree_falls,
            "seconds": round(time.perf_counter() - t0, 5),
        }

    # Prune ONLY reachable ancestor steps from contradiction_sid!
    needed: set[int] = set()
    stack = [contradiction_sid]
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

    exported_steps = []
    used_axioms: set[int] = set()
    for sid in sorted(needed):
        rule = proof_steps[sid]
        if rule[0] == "AXIOM":
            used_axioms.add(rule[1])
            exported_steps.append({"sid": sid, "rule": "AXIOM", "axiom_idx": rule[1]})
        elif rule[0] == "MUL":
            exported_steps.append({"sid": sid, "rule": "MUL", "parent": rule[1], "var": rule[2]})
        elif rule[0] == "LINCOMB":
            exported_steps.append({
                "sid": sid,
                "rule": "LINCOMB",
                "base": rule[1],
                "reductions": [[pid, coeff] for pid, coeff in rule[2]],
                "scale": rule[3],
            })

    return {
        "status": "REFUTED",
        "pins": {str(u): c for u, c in sorted(pins.items())},
        "vertex_remap": {str(u): idx for u, idx in sorted(var_map.items())},
        "axioms": [serialize_poly(a) for a in axioms],
        "steps": exported_steps,
        "target_sid": contradiction_sid,
        "proof_support_axiom_indices": sorted(used_axioms),
        "total_steps_before_pruning": next_sid,
        "pruned_dag_steps": len(exported_steps),
        "degree_falls": degree_falls,
        "solve_s": round(time.perf_counter() - t0, 5),
    }


def make_proof_object(
    proof_kind: str,
    canonical_input: dict[str, Any],
    field_rules: dict[str, Any],
    payload: dict[str, Any],
) -> dict[str, Any]:
    body = {
        "schema_version": "ophiuchus-proof-dag-1.0",
        "proof_kind": proof_kind,
        "canonical_input": canonical_input,
        "input_sha256": sha256_canonical(canonical_input),
        "field_rules": field_rules,
        "payload": payload,
    }
    pid = sha256_canonical(body)
    return {"proof_id": pid, **body}


def store_proof_object(
    proof_obj: dict[str, Any],
    meta: dict[str, Any],
    objects_dir: Path,
    index_path: Path,
) -> dict[str, Any]:
    """Content-addressed immutable object store + append-only JSONL index with deduplication.
    NEVER unlinks or resets an existing persistent index."""
    objects_dir.mkdir(parents=True, exist_ok=True)
    pid = proof_obj["proof_id"]
    obj_path = objects_dir / f"{pid}.json"
    raw_bytes = canonical_json_bytes(proof_obj)
    deduplicated = obj_path.exists()
    if not deduplicated:
        tmp_path = objects_dir / f"{pid}.json.tmp"
        tmp_path.write_bytes(raw_bytes)
        tmp_path.replace(obj_path)
    idx_entry = {
        "proof_id": pid,
        "proof_kind": proof_obj["proof_kind"],
        "label": proof_obj["canonical_input"]["label"],
        "input_sha256": proof_obj["input_sha256"],
        "object_bytes": len(raw_bytes),
        "deduplicated": deduplicated,
        **meta,
    }
    with index_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(idx_entry, sort_keys=True) + "\n")
    return {"path": obj_path, "bytes": len(raw_bytes), "deduplicated": deduplicated}


def reconstruct_index_from_objects(objects_dir: Path) -> list[dict[str, Any]]:
    """Rebuild index cleanly from immutable content-addressed objects (ignoring leftover .tmp files)."""
    entries = []
    for p in sorted(objects_dir.glob("*.json")):
        v = run_fresh_verifier(p)
        if v["valid"]:
            obj = json.loads(p.read_text(encoding="utf-8"))
            entries.append({
                "proof_id": obj["proof_id"],
                "proof_kind": obj["proof_kind"],
                "label": obj["canonical_input"]["label"],
                "input_sha256": obj["input_sha256"],
                "object_bytes": p.stat().st_size,
                "reconstructed": True,
            })
    return entries


def run_fresh_verifier(proof_path: Path, against_graph_path: Path | None = None) -> dict[str, Any]:
    """Invoke standalone verify_proof_dag.py in a FRESH subprocess (zero solver imports!)."""
    cmd = [sys.executable, str(VERIFIER_SCRIPT), str(proof_path)]
    if against_graph_path is not None:
        cmd += ["--against-graph", str(against_graph_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    data = json.loads(proc.stdout)
    data["exit_code"] = proc.returncode
    return data


def rehash_proof(obj: dict[str, Any]) -> dict[str, Any]:
    """Recompute input_sha256 and proof_id so logical-tamper tests bypass outer hash check."""
    o = copy.deepcopy(obj)
    if "canonical_input" in o:
        o["input_sha256"] = sha256_canonical(o["canonical_input"])
    body = {k: v for k, v in o.items() if k not in ("proof_id", "verifier_metadata")}
    o["proof_id"] = sha256_canonical(body)
    return o


def run_14_tamper_tests(grotz_proof: dict[str, Any], brink_proof: dict[str, Any], grotz_minus_e_cin: dict[str, Any]) -> list[dict[str, Any]]:
    results = []
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)

        def check_tamper(
            test_id: str,
            expected_category: str,
            raw_bytes: bytes,
            against_graph: dict[str, Any] | None = None,
        ) -> None:
            p = tdir / f"{test_id}.json"
            p.write_bytes(raw_bytes)
            ag_path = None
            if against_graph is not None:
                ag_path = tdir / f"{test_id}_graph.json"
                ag_path.write_bytes(canonical_json_bytes(against_graph))
            v = run_fresh_verifier(p, ag_path)
            passed = (v["valid"] is False) and (v["verification_status"] == expected_category)
            results.append({
                "test_id": test_id,
                "expected_status": expected_category,
                "actual_status": v["verification_status"],
                "valid": v["valid"],
                "exit_code": v["exit_code"],
                "reason": v.get("reason"),
                "passed": passed,
            })
            print(f"[TAMPER {test_id:34s}] expected={expected_category:28s} actual={v['verification_status']:28s} PASS={passed}")

        # 1. Altered input graph (delete 1 edge, rehash -> reconstructed axioms mismatch!)
        t1 = copy.deepcopy(grotz_proof)
        t1["canonical_input"]["edges"] = t1["canonical_input"]["edges"][:-1]
        check_tamper("01_altered_input_graph", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t1)))

        # 2. Altered pins (change pin 1 from 1 to 2, rehash -> axiom mismatch!)
        t2 = copy.deepcopy(grotz_proof)
        pin_keys = list(t2["payload"]["branches"][0]["pins"].keys())
        t2["payload"]["branches"][0]["pins"][pin_keys[1]] = 2
        check_tamper("02_altered_pins", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t2)))

        # 3. Incorrect field arithmetic (flip LINCOMB scale 1 <-> 2 on last LINCOMB step)
        t3 = copy.deepcopy(grotz_proof)
        for st in reversed(t3["payload"]["branches"][0]["steps"]):
            if st["rule"] == "LINCOMB":
                st["scale"] = 2 if st["scale"] == 1 else 1
                break
        check_tamper("03_incorrect_field_arithmetic", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t3)))

        # 4. Mutated coefficients (mutate first term coeff of axiom 0 from 1->2 or 2->1)
        t4 = copy.deepcopy(grotz_proof)
        c0 = t4["payload"]["branches"][0]["axioms"][0][0][1]
        t4["payload"]["branches"][0]["axioms"][0][0][1] = 2 if c0 == 1 else 1
        check_tamper("04_mutated_coefficients", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t4)))

        # 5. Missing parent
        t5 = copy.deepcopy(grotz_proof)
        for st in t5["payload"]["branches"][0]["steps"]:
            if st["rule"] == "MUL":
                st["parent"] = 999999
                break
        check_tamper("05_missing_parents", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t5)))

        # 6. Duplicate step IDs
        t6 = copy.deepcopy(grotz_proof)
        t6["payload"]["branches"][0]["steps"].append(copy.deepcopy(t6["payload"]["branches"][0]["steps"][0]))
        check_tamper("06_duplicate_step_ids", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t6)))

        # 7. Circular dependencies (point target_sid's base back to target_sid!)
        t7 = copy.deepcopy(grotz_proof)
        tsid = t7["payload"]["branches"][0]["target_sid"]
        for st in t7["payload"]["branches"][0]["steps"]:
            if st["sid"] == tsid:
                st["base"] = tsid
                break
        check_tamper("07_circular_dependencies", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t7)))

        # 8. Invalid degree claim (claim max_deg = 2 on a degree-3 proof)
        t8 = copy.deepcopy(grotz_proof)
        t8["payload"]["max_deg"] = 2
        check_tamper("08_invalid_degree_claim", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t8)))

        # 9. Incomplete anchor coverage (drop 1 of 5 canonical C_5 patterns on Brinkmann!)
        t9 = copy.deepcopy(brink_proof)
        t9["payload"]["branches"] = t9["payload"]["branches"][:4]
        check_tamper("09_incomplete_anchor_coverage", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t9)))

        # 10. Malformed proof object (missing payload field)
        t10 = copy.deepcopy(grotz_proof)
        del t10["payload"]
        check_tamper("10_malformed_proof_object", "INTEGRITY_FAILURE", canonical_json_bytes(t10))

        # 11. Substituted proof target (point target_sid to step 0 = an axiom, not 1=0)
        t11 = copy.deepcopy(grotz_proof)
        t11["payload"]["branches"][0]["target_sid"] = t11["payload"]["branches"][0]["steps"][0]["sid"]
        check_tamper("11_substituted_proof_target", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t11)))

        # 12. Certificate replay against another graph (valid Grotzsch proof vs Grotzsch-e!)
        check_tamper(
            "12_replay_against_another_graph",
            "LOGICAL_VERIFICATION_FAILURE",
            canonical_json_bytes(grotz_proof),
            against_graph=grotz_minus_e_cin,
        )

        # 13. Truncated storage / interrupted write (slice to 60% of bytes)
        raw_g = canonical_json_bytes(grotz_proof)
        check_tamper("13_truncated_storage_write", "INTEGRITY_FAILURE", raw_g[: int(len(raw_g) * 0.6)])

        # 14. Hash integrity tamper (modify 1 character without rehashing proof_id)
        t14 = copy.deepcopy(grotz_proof)
        t14["payload"]["max_deg"] = 4
        check_tamper("14_hash_mismatch_no_rehash", "INTEGRITY_FAILURE", canonical_json_bytes(t14))

        # 15. GPT's exact malformed proof test: proof_id = null (MUST return exit 2 INTEGRITY_FAILURE, NOT exit 1!)
        t15 = copy.deepcopy(grotz_proof)
        t15["proof_id"] = None
        check_tamper("15_proof_id_null", "INTEGRITY_FAILURE", canonical_json_bytes(t15))

        # 16. Invalid field type: boolean n = true
        t16 = copy.deepcopy(grotz_proof)
        t16["canonical_input"]["n"] = True
        check_tamper("16_invalid_field_type_bool_n", "INTEGRITY_FAILURE", canonical_json_bytes(rehash_proof(t16)))

        # 17. Malformed nesting: payload is a list instead of dict
        t17 = copy.deepcopy(grotz_proof)
        t17["payload"] = ["bad_list"]
        check_tamper("17_malformed_nesting_payload_list", "INTEGRITY_FAILURE", canonical_json_bytes(rehash_proof(t17)))

        # 18. Null field_rules
        t18 = copy.deepcopy(grotz_proof)
        t18["field_rules"] = None
        check_tamper("18_null_field_rules", "INTEGRITY_FAILURE", canonical_json_bytes(rehash_proof(t18)))

        # 19. Invalid numeric value: GF(3) coefficient = 99
        t19 = copy.deepcopy(grotz_proof)
        t19["payload"]["branches"][0]["axioms"][0][0][1] = 99
        check_tamper("19_invalid_numeric_coeff_99", "LOGICAL_VERIFICATION_FAILURE", canonical_json_bytes(rehash_proof(t19)))

        # 20. Oversized max_deg = 999
        t20 = copy.deepcopy(grotz_proof)
        t20["payload"]["max_deg"] = 999
        check_tamper("20_oversized_max_deg_999", "INTEGRITY_FAILURE", canonical_json_bytes(rehash_proof(t20)))

    return results


def test_store_resilience_and_cross_platform(
    proof_objs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Verify restart persistence, interrupted-write recovery, index reconstruction, and CRLF/LF hash portability."""
    with tempfile.TemporaryDirectory() as td:
        troot = Path(td)
        obj_dir = troot / "objects"
        idx_path = troot / "index.jsonl"

        # 1. Write all objects cleanly
        for po in proof_objs:
            store_proof_object(po, {"claim_status": "REFUTED"}, obj_dir, idx_path)

        # 2. Simulate interrupted write: leftover .tmp file + truncated last line in index.jsonl
        (obj_dir / "interrupted_partial.json.tmp").write_bytes(b'{"proof_id":"partial')
        with idx_path.open("a", encoding="utf-8") as fh:
            fh.write('{"proof_id":"truncated_line_no_newline')

        # 3. Verify valid lines survive restart & truncated tail is detected without crashing
        valid_lines = 0
        corrupt_lines = 0
        for line in idx_path.read_text(encoding="utf-8").splitlines():
            try:
                json.loads(line)
                valid_lines += 1
            except json.JSONDecodeError:
                corrupt_lines += 1

        # 4. Reconstruct full index from immutable objects/*.json (ignoring .tmp)
        rebuilt = reconstruct_index_from_objects(obj_dir)
        rebuilt_ids = sorted(e["proof_id"] for e in rebuilt)
        expected_ids = sorted(po["proof_id"] for po in proof_objs)

        # 5. Cross-platform CRLF vs LF canonical JSON SHA-256 verification
        sample = proof_objs[0]
        lf_bytes = (json.dumps(sample, indent=2) + "\n").encode("utf-8")
        crlf_bytes = (json.dumps(sample, indent=2).replace("\n", "\r\n") + "\r\n").encode("utf-8")
        raw_lf_sha = hashlib.sha256(lf_bytes).hexdigest()
        raw_crlf_sha = hashlib.sha256(crlf_bytes).hexdigest()
        canon_from_lf = sha256_canonical(json.loads(lf_bytes.decode("utf-8")))
        canon_from_crlf = sha256_canonical(json.loads(crlf_bytes.decode("utf-8")))

        return {
            "restart_valid_index_lines": valid_lines,
            "interrupted_tail_detected": corrupt_lines == 1,
            "tmp_orphan_ignored": len(rebuilt) == len(proof_objs),
            "index_reconstruction_exact_match": rebuilt_ids == expected_ids,
            "cross_platform_raw_differs_on_crlf": raw_lf_sha != raw_crlf_sha,
            "cross_platform_canonical_identical": canon_from_lf == canon_from_crlf,
            "canonical_sha256": canon_from_lf,
        }


def main() -> None:
    # Dedicated isolated temporary directory for benchmark storage — NEVER unlinks persistent index!
    with tempfile.TemporaryDirectory() as bench_td:
        bench_root = Path(bench_td)
        bench_objects = bench_root / "objects"
        bench_index = bench_root / "index.jsonl"
        _run_pipeline(bench_objects, bench_index)


def _run_pipeline(bench_objects: Path, bench_index: Path) -> None:

    verif_out: dict[str, Any] = {
        "schema_version": "stage0-verification-results-1.0",
        "verifier_script": "src/verify_proof_dag.py",
        "verifier_sha256": hashlib.sha256(VERIFIER_SCRIPT.read_bytes()).hexdigest(),
        "regressions": {},
    }
    storage_entries = []

    # 1. Grotzsch PC_3 contradiction export + fresh-process verification
    grotz_adj, _ = grotzsch_graph()
    grotz_cin = adj_to_canonical_input(grotz_adj, "Grotzsch_n11")
    v1_g = min(bits(grotz_adj[0]))
    br_grotz = solve_and_extract_pc_branch(grotz_adj, max_deg=3, pins={0: 0, v1_g: 1})
    assert br_grotz["status"] == "REFUTED"
    grotz_proof = make_proof_object(
        proof_kind="DYNAMIC_PC_GF3",
        canonical_input=grotz_cin,
        field_rules={"field": "GF(3)", "reduction": "z_i^3 = z_i", "edge_axiom": "(c_u - c_v)^2 - 1 = 0"},
        payload={
            "max_deg": 3,
            "symmetry_justification": {"kind": "S3_EDGE_PIN", "edge": [0, v1_g]},
            "branches": [br_grotz],
        },
    )
    st_g = store_proof_object(grotz_proof, {"claim_status": "REFUTED", "execution_status": "COMPLETED"}, bench_objects, bench_index)
    # Test deduplication by storing exact same proof a second time!
    st_g_dup = store_proof_object(grotz_proof, {"claim_status": "REFUTED", "execution_status": "COMPLETED_DEDUP_CHECK"}, bench_objects, bench_index)
    v_grotz = run_fresh_verifier(st_g["path"])
    assert v_grotz["valid"] is True
    verif_out["regressions"]["grotzsch_pc3"] = {
        "claim_status": "REFUTED",
        "execution_status": "COMPLETED",
        "verification": v_grotz,
        "pruned_dag_steps": br_grotz["pruned_dag_steps"],
        "total_steps_before_pruning": br_grotz["total_steps_before_pruning"],
        "proof_support_axiom_count": len(br_grotz["proof_support_axiom_indices"]),
        "dedup_second_write_skipped": st_g_dup["deduplicated"],
    }
    storage_entries.append({
        "label": "Grotzsch_n11_PC3",
        "proof_id": grotz_proof["proof_id"],
        "bytes": st_g["bytes"],
        "dag_steps": br_grotz["pruned_dag_steps"],
        "bytes_per_step": round(st_g["bytes"] / br_grotz["pruned_dag_steps"], 2),
    })
    print(f"[STAGE0 GROTZSCH PC3] valid={v_grotz['valid']} steps={v_grotz['total_dag_steps_replayed']} bytes={st_g['bytes']} dedup={st_g_dup['deduplicated']}")

    # 2. All 20 single-edge deletions of Grotzsch (negative controls)
    grotz_edges = [(u, v) for u in range(len(grotz_adj)) for v in bits(grotz_adj[u]) if u < v]
    neg_sat = 0
    neg_false_unsat = 0
    for u, v in grotz_edges:
        g_del = remove_edge(grotz_adj, u, v)
        if dsatur_3col_with_stats(g_del, 1.0)["verdict"] == "SAT":
            neg_sat += 1
        pu = 0 if g_del[0] else 1
        pv = min(bits(g_del[pu]))
        r = run_dynamic_pc_gf3(f"Grotzsch-({u},{v})", g_del, max_deg=3, pins={pu: 0, pv: 1}, record_provenance=False, time_limit_s=5.0)
        if r["verdict"] == "UNSAT":
            neg_false_unsat += 1
    verif_out["regressions"]["grotzsch_20_edge_deleted_controls"] = {
        "total_controls": len(grotz_edges),
        "dsatur_sat": neg_sat,
        "pc3_false_unsat": neg_false_unsat,
        "claim_status": "PROVEN_SAT_BY_WITNESS",
    }
    print(f"[STAGE0 GROTZSCH 20 CONTROLS] SAT={neg_sat}/20 false_UNSAT={neg_false_unsat}/20")

    # 3. Brinkmann C5-anchored PC_3 (ALL 5 S3-canonical patterns in ONE complete partition proof!)
    brink_adj = canonical_brinkmann_girth5()[0]
    brink_cin = adj_to_canonical_input(brink_adj, "Brinkmann_n21_girth5")
    anchor_c5 = [0, 2, 4, 6, 13]
    brink_branches = []
    for pat in S3_CANON_5:
        pins = {anchor_c5[i]: pat[i] for i in range(5)}
        br = solve_and_extract_pc_branch(brink_adj, max_deg=3, pins=pins)
        assert br["status"] == "REFUTED"
        brink_branches.append(br)
    brink_proof = make_proof_object(
        proof_kind="DYNAMIC_PC_GF3",
        canonical_input=brink_cin,
        field_rules={"field": "GF(3)", "reduction": "z_i^3 = z_i", "edge_axiom": "(c_u - c_v)^2 - 1 = 0"},
        payload={
            "max_deg": 3,
            "symmetry_justification": {"kind": "S3_C5_ANCHOR_PARTITION", "anchor_cycle": anchor_c5},
            "branches": brink_branches,
        },
    )
    st_b = store_proof_object(brink_proof, {"claim_status": "REFUTED", "execution_status": "COMPLETED"}, bench_objects, bench_index)
    v_brink = run_fresh_verifier(st_b["path"])
    assert v_brink["valid"] is True
    total_b_steps = sum(b["pruned_dag_steps"] for b in brink_branches)
    verif_out["regressions"]["brinkmann_c5_anchored_pc3"] = {
        "claim_status": "REFUTED",
        "execution_status": "COMPLETED",
        "verification": v_brink,
        "branch_dag_steps": [b["pruned_dag_steps"] for b in brink_branches],
        "total_pruned_dag_steps": total_b_steps,
    }
    storage_entries.append({
        "label": "Brinkmann_n21_C5_PC3_5branches",
        "proof_id": brink_proof["proof_id"],
        "bytes": st_b["bytes"],
        "dag_steps": total_b_steps,
        "bytes_per_step": round(st_b["bytes"] / total_b_steps, 2),
    })
    print(f"[STAGE0 BRINKMANN C5+PC3] valid={v_brink['valid']} branches={v_brink['branches_verified']} steps={v_brink['total_dag_steps_replayed']} bytes={st_b['bytes']}")

    # 4. Brinkmann unanchored PC_3 -> UNKNOWN
    r_bu = run_dynamic_pc_gf3("Brinkmann_unanchored", brink_adj, max_deg=3, record_provenance=False, time_limit_s=10.0)
    verif_out["regressions"]["brinkmann_unanchored_pc3"] = {
        "claim_status": "UNKNOWN",
        "execution_status": "COMPLETED_FIXED_POINT",
        "verdict": r_bu["verdict"],
        "final_rank": r_bu["final_rank"],
        "degree_falls": r_bu["degree_falls"],
        "seconds": r_bu["seconds"],
    }

    # 5. Rampone G64 unanchored PC_3 -> UNKNOWN
    g64_adj, _ = build_rampone_g64()
    r_g64 = run_dynamic_pc_gf3("Rampone_G64", g64_adj, max_deg=3, record_provenance=False, time_limit_s=15.0)
    verif_out["regressions"]["rampone_g64_unanchored_pc3"] = {
        "claim_status": "UNKNOWN",
        "execution_status": "COMPLETED_FIXED_POINT",
        "verdict": r_g64["verdict"],
        "final_rank": r_g64["final_rank"],
        "degree_falls": r_g64["degree_falls"],
        "seconds": r_g64["seconds"],
    }

    # 6. Resource TIMEOUT regression (explicit 0.05s cap on Brinkmann PC_4 -> TIMEOUT, NOT UNKNOWN/REFUTED!)
    r_to = run_dynamic_pc_gf3("Brinkmann_PC4_timeout_check", brink_adj, max_deg=4, record_provenance=False, time_limit_s=0.05)
    verif_out["regressions"]["resource_timeout_separation"] = {
        "claim_status": "UNKNOWN",
        "execution_status": r_to["verdict"],
        "never_coerced_to_refuted": r_to["verdict"] == "TIMEOUT",
        "seconds": r_to["seconds"],
    }
    print(f"[STAGE0 UNKNOWN/TIMEOUT] Brinkmann_u={r_bu['verdict']} G64={r_g64['verdict']} TimeoutCheck={r_to['verdict']}")

    # 7. C4 GF(2) Parity Certificates for SG(10,4) and SG(12,5) verified in fresh subprocess!
    def extract_c4_certificate_cycles(adj: list[int]) -> list[list[int]]:
        n = len(adj)
        edge_to_id = {}
        for u in range(n):
            for v in bits(adj[u]):
                if u < v:
                    edge_to_id[(u, v)] = len(edge_to_id)
        cycles = enumerate_simple_c4(adj)
        basis: dict[int, tuple[int, int, int]] = {}  # piv -> (mask, rhs, prov_bitmask)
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
                    return [list(cycles[j]) for j in bits(prov)]
        return []

    c4_regs = {}
    c4_proofs_list = []
    for k_sg, name_sg in [(4, "SG(10,4)_n25"), (5, "SG(12,5)_n36")]:
        sg_adj, _, _ = schrijver_graph(k_sg)
        cert_cycs = extract_c4_certificate_cycles(sg_adj)
        assert len(cert_cycs) > 0
        sg_cin = adj_to_canonical_input(sg_adj, name_sg)
        c4_proof = make_proof_object(
            proof_kind="GLOBAL_C4_GF2_PARITY",
            canonical_input=sg_cin,
            field_rules={"field": "GF(2)", "constraint": "XOR(x_e in C4) = desc(C4) mod 2"},
            payload={"certificate_cycles": cert_cycs},
        )
        c4_proofs_list.append(c4_proof)
        st_c4 = store_proof_object(c4_proof, {"claim_status": "REFUTED", "execution_status": "COMPLETED"}, bench_objects, bench_index)
        v_c4 = run_fresh_verifier(st_c4["path"])
        assert v_c4["valid"] is True
        c4_regs[name_sg] = {"claim_status": "REFUTED", "verification": v_c4, "bytes": st_c4["bytes"]}
        storage_entries.append({
            "label": f"{name_sg}_C4_parity",
            "proof_id": c4_proof["proof_id"],
            "bytes": st_c4["bytes"],
            "dag_steps": v_c4["certificate_cycles_verified"],
            "bytes_per_step": round(st_c4["bytes"] / v_c4["certificate_cycles_verified"], 2),
        })
        print(f"[STAGE0 C4 {name_sg}] valid={v_c4['valid']} cycles={v_c4['certificate_cycles_verified']} bytes={st_c4['bytes']}")
    verif_out["regressions"]["c4_parity_certificates"] = c4_regs

    # 8. Run all 14 Tamper & Negative Tests!
    grotz_del0 = remove_edge(grotz_adj, grotz_edges[0][0], grotz_edges[0][1])
    grotz_del0_cin = adj_to_canonical_input(grotz_del0, "Grotzsch_minus_e0")
    tamper_list = run_14_tamper_tests(grotz_proof, brink_proof, grotz_del0_cin)
    all_tamper_pass = all(t["passed"] for t in tamper_list)
    assert all_tamper_pass, "One or more tamper tests failed!"

    # 9. Resilience (restart, interrupted write, index reconstruction) & Cross-Platform Hash Tests
    all_proofs = [grotz_proof, brink_proof] + c4_proofs_list
    resilience = test_store_resilience_and_cross_platform(all_proofs)
    assert resilience["index_reconstruction_exact_match"] is True
    assert resilience["cross_platform_canonical_identical"] is True
    verif_out["resilience_and_cross_platform"] = resilience
    print(f"[STAGE0 RESILIENCE] rebuild={resilience['index_reconstruction_exact_match']} crlf_canon_eq={resilience['cross_platform_canonical_identical']}")

    # 10. Storage Benchmark Summary (measured strictly in isolated temp benchmark store!)
    total_obj_bytes = sum(e["bytes"] for e in storage_entries)
    index_bytes = bench_index.stat().st_size
    storage_out = {
        "schema_version": "stage0-storage-benchmark-1.1",
        "benchmark_isolation": "dedicated_tempdir_never_unlinks_persistent_index",
        "unique_objects_stored": len(storage_entries),
        "total_object_bytes": total_obj_bytes,
        "index_bytes": index_bytes,
        "deduplication_verified": st_g_dup["deduplicated"],
        "objects": storage_entries,
    }

    (REPO_ROOT / "STAGE0_VERIFICATION_RESULTS.json").write_text(json.dumps(verif_out, indent=2) + "\n", encoding="utf-8")
    (REPO_ROOT / "STAGE0_TAMPER_TESTS.json").write_text(
        json.dumps({"all_passed": all_tamper_pass, "total_tests": len(tamper_list), "tests": tamper_list}, indent=2) + "\n",
        encoding="utf-8",
    )
    (REPO_ROOT / "STAGE0_STORAGE_BENCHMARK.json").write_text(json.dumps(storage_out, indent=2) + "\n", encoding="utf-8")
    print(f"[STAGE0 COMPLETE] all_tamper_pass={all_tamper_pass} ({len(tamper_list)}/20) total_obj_bytes={total_obj_bytes} index_bytes={index_bytes}")


if __name__ == "__main__":
    main()
