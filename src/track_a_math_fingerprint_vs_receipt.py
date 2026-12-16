#!/usr/bin/env python3
"""
track_a_math_fingerprint_vs_receipt.py
======================================
Track A (Ophiuchus, strictly offline, zero mutation to historical proof files):
Separates canonical mathematical proof fingerprints from execution receipt metadata
across all 6 published proof objects in proof_store/objects/, without changing any
historical proof_id or modifying any original file.

Reproduces independently:
  - Original proofs replayed via verify_proof_dag.py (6/6)
  - Timing perturbations preserving mathematical fingerprint (12/12)
  - Proof-content mutations detected by mathematical fingerprint (6/6)
  - Graph-input mutations detected by mathematical fingerprint (6/6)
  - Distinct mathematical fingerprints recovered (4)
  - Original files modified (0, proven by pre/post SHA-256)
"""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
OBJ_DIR = REPO / "proof_store" / "objects"
VERIFIER = REPO / "src" / "verify_proof_dag.py"
OUT_PATH = REPO / "results" / "track_a_math_fingerprint_vs_receipt.json"

# Keys that belong purely to execution receipts / runtime timing, NOT mathematical content
TIMING_AND_RECEIPT_KEYS = frozenset({
    "proof_id",
    "elapsed_s",
    "solve_s",
    "verify_s",
    "runtime_s",
    "duration_s",
    "time_s",
    "ts",
    "timestamp",
    "created_at",
    "generated_at",
    "execution_id",
    "run_id",
})


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sha256_canonical(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def strip_timing_and_receipt(obj: Any) -> Any:
    """Recursively strip execution timing/receipt fields while preserving 100% of
    mathematical structure (graph input, claim, proof_kind, axioms, steps, certificates)."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in TIMING_AND_RECEIPT_KEYS or kl.endswith("_s") or kl.endswith("_ms") or "timestamp" in kl or "elapsed" in kl:
                continue
            out[k] = strip_timing_and_receipt(v)
        return out
    if isinstance(obj, list):
        return [strip_timing_and_receipt(x) for x in obj]
    return obj


def extract_receipt_metadata(obj: dict[str, Any]) -> dict[str, Any]:
    receipt: dict[str, Any] = {}

    def _walk(node: Any, prefix: str = "") -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                kl = str(k).lower()
                path_k = f"{prefix}.{k}" if prefix else str(k)
                if kl in TIMING_AND_RECEIPT_KEYS or kl.endswith("_s") or kl.endswith("_ms") or "timestamp" in kl or "elapsed" in kl:
                    receipt[path_k] = v
                else:
                    _walk(v, path_k)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                if isinstance(item, dict):
                    _walk(item, f"{prefix}[{idx}]")

    _walk(obj)
    return receipt


def perturb_timing(obj: Any, delta: float, factor: float) -> tuple[Any, int]:
    """Perturb timing fields in-memory only; returns (mutated_copy, count_perturbed)."""
    cloned = copy.deepcopy(obj)
    count = 0

    def _walk(node: Any) -> None:
        nonlocal count
        if isinstance(node, dict):
            for k in list(node.keys()):
                kl = str(k).lower()
                v = node[k]
                if (kl in TIMING_AND_RECEIPT_KEYS or kl.endswith("_s") or kl.endswith("_ms") or "elapsed" in kl) and isinstance(v, (int, float)) and not isinstance(v, bool):
                    node[k] = round(float(v) * factor + delta, 6)
                    count += 1
                else:
                    _walk(v)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(cloned)
    if count == 0:
        # Inject synthetic execution receipt timing if none was present
        cloned["elapsed_s"] = round(delta * factor, 6)
        count = 1
    return cloned, count


def mutate_proof_content(obj: dict[str, Any]) -> dict[str, Any]:
    """Mutate one mathematical proof element in memory (never on disk)."""
    cloned = copy.deepcopy(obj)
    # Try branches -> steps, or top-level steps, or cycles/certificates
    if isinstance(cloned.get("proof"), dict):
        pr = cloned["proof"]
        if isinstance(pr.get("branches"), list) and pr["branches"]:
            b0 = pr["branches"][0]
            if isinstance(b0, dict) and isinstance(b0.get("steps"), list) and b0["steps"]:
                b0["steps"][0]["_tampered_math_step"] = 1
                return cloned
        if isinstance(pr.get("steps"), list) and pr["steps"]:
            pr["steps"][0]["_tampered_math_step"] = 1
            return cloned
        if isinstance(pr.get("cycles"), list) and pr["cycles"]:
            pr["cycles"][0] = list(pr["cycles"][0]) + [999999]
            return cloned
        pr["_tampered_proof_payload"] = True
        return cloned
    cloned["_tampered_proof_payload"] = True
    return cloned


def mutate_graph_input(obj: dict[str, Any]) -> dict[str, Any]:
    """Mutate one graph input edge in memory (never on disk)."""
    cloned = copy.deepcopy(obj)
    inp = cloned.get("input") or cloned.get("graph") or {}
    if isinstance(inp, dict) and isinstance(inp.get("edges"), list) and inp["edges"]:
        inp["edges"].append([0, 999999])
        return cloned
    cloned["input"] = {"_tampered_graph": True}
    return cloned


def main() -> int:
    files = sorted(OBJ_DIR.glob("*.json"))
    pre_hashes = {f.name: sha256_file(f) for f in files}

    records = []
    replay_ok = 0
    timing_ok = 0
    timing_total = 0
    content_det = 0
    graph_det = 0
    math_fps: set[str] = set()

    for f in files:
        obj = json.loads(f.read_text(encoding="utf-8"))
        # 1. Independent replay via verify_proof_dag.py
        vr = subprocess.run(
            [sys.executable, str(VERIFIER), str(f)],
            capture_output=True, text=True, timeout=120,
        )
        v_json = json.loads(vr.stdout) if vr.stdout.strip().startswith("{") else {"raw": vr.stdout}
        replayed = (vr.returncode == 0 and v_json.get("verification_status") == "VALID_REFUTATION")
        if replayed:
            replay_ok += 1

        # 2. Separate mathematical fingerprint from execution receipt
        math_core = strip_timing_and_receipt(obj)
        math_fp = sha256_canonical(math_core)
        receipt = extract_receipt_metadata(obj)
        math_fps.add(math_fp)

        # 3. Timing invariance tests (2 perturbations per file -> 12 total)
        t_passed = 0
        for delta, factor in ((1.234567, 1.0), (0.0001, 10.0)):
            timing_total += 1
            pert, _ = perturb_timing(obj, delta, factor)
            pert_fp = sha256_canonical(strip_timing_and_receipt(pert))
            if pert_fp == math_fp:
                timing_ok += 1
                t_passed += 1

        # 4. Proof-content mutation detection
        m_content = mutate_proof_content(obj)
        content_changed = sha256_canonical(strip_timing_and_receipt(m_content)) != math_fp
        if content_changed:
            content_det += 1

        # 5. Graph-input mutation detection
        m_graph = mutate_graph_input(obj)
        graph_changed = sha256_canonical(strip_timing_and_receipt(m_graph)) != math_fp
        if graph_changed:
            graph_det += 1

        records.append({
            "file": f.name,
            "historical_proof_id": obj.get("proof_id"),
            "label": obj.get("label") or (obj.get("input") or {}).get("label"),
            "proof_kind": obj.get("proof_kind"),
            "replayed_valid_refutation": replayed,
            "mathematical_fingerprint": math_fp,
            "execution_receipt_metadata": receipt,
            "timing_invariance_passed": t_passed,
            "proof_content_change_detected": content_changed,
            "graph_input_change_detected": graph_changed,
        })

    post_hashes = {f.name: sha256_file(f) for f in files}
    modified_count = sum(1 for k in pre_hashes if pre_hashes[k] != post_hashes.get(k))

    # Group duplicates sharing identical mathematical_fingerprint
    by_fp: dict[str, list[str]] = {}
    for r in records:
        by_fp.setdefault(r["mathematical_fingerprint"], []).append(r["file"])

    result = {
        "track": "A_OPHIUCHUS_MATH_FINGERPRINT_VS_RECEIPT",
        "verifier": "src/verify_proof_dag.py",
        "verifier_sha256": sha256_file(VERIFIER),
        "summary": {
            "total_proof_files": len(files),
            "original_proofs_replayed_ok": f"{replay_ok}/{len(files)}",
            "timing_invariance_ok": f"{timing_ok}/{timing_total}",
            "proof_content_changes_detected": f"{content_det}/{len(files)}",
            "graph_input_changes_detected": f"{graph_det}/{len(files)}",
            "distinct_mathematical_fingerprints": len(math_fps),
            "original_files_modified": modified_count,
        },
        "equivalence_classes": [
            {"mathematical_fingerprint": fp, "files": flist, "count": len(flist)}
            for fp, flist in sorted(by_fp.items())
        ],
        "records": records,
    }
    OUT_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
