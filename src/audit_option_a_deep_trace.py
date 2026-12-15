#!/usr/bin/env python3
r"""
audit_option_a_deep_trace.py — Strictly Read-Only Option A Deep Alignment, V322 Check,
V337 End-to-End Execution Audit & Existing Verifier Inspection
======================================================================================
1. Fixes version-detection regex to use numeric boundaries (?<![A-Za-z0-9])v(29[3-9]|3[0-2]\d|33[0-7])(?![0-9])
   separating AST function names, constants, dispatch keys, and docstrings/comments.
2. Reinvestigates V322 across xova_research_math_engine.py and all 990 plugins.
3. Extracts exact mathematical profiles (name, line range, docstring, args, called helpers)
   for embedded V302–V311, V316, V322 (if any), and V336–V337 inside xova_research_math_engine.py.
4. Forensically audits the 430 `v337` mentions in sce88_decision_chain.jsonl:
   separates total mentions, distinct event/step IDs, distinct timestamps, distinct field keys,
   distinct value hashes (detecting cached/repeated metadata vs fresh evaluations!).
5. Traces how agent_evolve.py, xova_converse.py, and sce88_88station_telemetry.py invoke
   xova_research_math_engine.py (static AST call-site extraction, strictly read-only!).

ZERO production modifications; ZERO plugins executed; ZERO private operational text published.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
AOOSTAR_PLUGINS = Path(r"\\192.168.0.89\xova_plugins")
AOOSTAR_MEMORY = Path(r"\\192.168.0.89\xova_memory")
RME_PATH = AOOSTAR_PLUGINS / "xova_research_math_engine.py"
AEST = timezone(timedelta(hours=10))

# Corrected numeric-boundary regex (catches _v316_, v322_foo, V337, etc.!)
V_NUM_RE = re.compile(r"(?<![A-Za-z0-9])v(29[3-9]|3[0-2]\d|33[0-7])(?![0-9])", re.I)


def audit_rme_versions_and_profiles() -> dict[str, Any]:
    txt = RME_PATH.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(txt, filename=RME_PATH.name)

    by_category: dict[str, dict[str, list[str]]] = {
        "ast_functions": defaultdict(list),
        "ast_constants": defaultdict(list),
        "dispatch_or_string_keys": defaultdict(list),
        "comments_or_docstrings": defaultdict(list),
    }

    # 1. AST functions and constants
    func_profiles: list[dict[str, Any]] = []
    target_versions = set(range(302, 312)) | {316, 322, 336, 337}

    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            vers = sorted(set(int(m.group(1)) for m in V_NUM_RE.finditer(node.name)))
            for v in vers:
                by_category["ast_functions"][f"V{v}"].append(f"{node.name}@L{node.lineno}")
            # Also check docstring/body for version numbers
            doc = (ast.get_docstring(node) or "").strip()
            for m in V_NUM_RE.finditer(doc):
                by_category["comments_or_docstrings"][f"V{m.group(1)}"].append(f"doc:{node.name}@L{node.lineno}")
            # Extract detailed profile for V302..V311, V316, V322, V336, V337
            doc_vers = set(int(m.group(1)) for m in V_NUM_RE.finditer(doc))
            matched = sorted((set(vers) | doc_vers) & target_versions)
            if matched or node.name in ("verify_3sat_unsat_cert", "verify_f3_unsat_cert", "verify_3sat_assignment", "verify_f3_sat"):
                # Collect direct function calls inside this function
                calls = set()
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        if isinstance(sub.func, ast.Name):
                            calls.add(sub.func.id)
                        elif isinstance(sub.func, ast.Attribute):
                            calls.add(sub.func.attr)
                func_profiles.append({
                    "name": node.name,
                    "versions": [f"V{v}" for v in matched],
                    "start_line": node.lineno,
                    "end_line": node.end_lineno,
                    "args": [a.arg for a in node.args.args],
                    "docstring_first_2_lines": " | ".join(doc.splitlines()[:2])[:260],
                    "calls_sample": sorted(c for c in calls if not c.startswith("__"))[:20],
                })
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name):
                    for m in V_NUM_RE.finditer(tgt.id):
                        by_category["ast_constants"][f"V{m.group(1)}"].append(f"{tgt.id}@L{node.lineno}")

    # 2. String literal dispatch/result keys inside AST
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            s = node.value
            if len(s) <= 120:
                for m in V_NUM_RE.finditer(s):
                    key_list = by_category["dispatch_or_string_keys"][f"V{m.group(1)}"]
                    if len(key_list) < 6 and s not in key_list:
                        key_list.append(s)

    # 3. Full raw-text numeric-boundary version coverage inside RME
    all_rme_vers = sorted(set(int(m.group(1)) for m in V_NUM_RE.finditer(txt)))
    missing_from_rme = [f"V{v}" for v in range(293, 338) if v not in all_rme_vers]

    # 4. Specifically search ALL 990 plugins for any V322 numeric-boundary hit!
    v322_re = re.compile(r"(?<![A-Za-z0-9])v322(?![0-9])", re.I)
    v322_hits = []
    for p in sorted(AOOSTAR_PLUGINS.glob("*.py")):
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        cnt = len(v322_re.findall(t))
        if cnt:
            v322_hits.append({"file": p.name, "count": cnt})

    return {
        "rme_versions_found_count": len(all_rme_vers),
        "rme_versions_total_range": 45,
        "rme_coverage_pct": round(100.0 * len(all_rme_vers) / 45.0, 2),
        "rme_versions_found": [f"V{v}" for v in all_rme_vers],
        "rme_versions_missing": missing_from_rme,
        "v322_across_all_990_plugins": v322_hits,
        "ast_function_versions_count": len(by_category["ast_functions"]),
        "by_category_counts": {k: len(v) for k, v in by_category.items()},
        "v316_functions": by_category["ast_functions"].get("V316", []),
        "v337_functions": by_category["ast_functions"].get("V337", []),
        "v337_string_keys": by_category["dispatch_or_string_keys"].get("V337", []),
        "selected_function_profiles": func_profiles,
    }


def trace_rme_call_sites() -> dict[str, Any]:
    """Read-only AST extraction of exact call sites in agent_evolve.py, xova_converse.py,
    and sce88_88station_telemetry.py referencing xova_research_math_engine or v337."""
    targets = ["agent_evolve.py", "xova_converse.py", "sce88_88station_telemetry.py", "xova_worker_math_gate.py", "xova_pursue.py"]
    out = {}
    for fname in targets:
        fp = AOOSTAR_PLUGINS / fname
        if not fp.is_file():
            out[fname] = {"exists": False}
            continue
        lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
        hits = []
        for idx, ln in enumerate(lines, 1):
            if any(k in ln.lower() for k in ("xova_research_math_engine", "v337", "holonomy", "research_evolution_ledger", "p_vs_np_math")):
                hits.append({"lineno": idx, "code": ln.strip()[:160]})
        out[fname] = {"exists": True, "line_count": len(lines), "matching_lines": hits[:30]}
    return out


def forensic_audit_v337_in_decision_chain() -> dict[str, Any]:
    """Dissect the 430 `v337` mentions in sce88_decision_chain.jsonl:
    separate total mentions, matching lines, distinct step/event IDs, distinct timestamps,
    key paths where `v337` appears, and unique value hashes (cached metadata vs fresh runs!)."""
    fp = AOOSTAR_MEMORY / "sce88_decision_chain.jsonl"
    if not fp.is_file():
        return {"exists": False}
    sz = fp.stat().st_size
    read_len = min(sz, 3_000_000)
    with fp.open("rb") as fh:
        fh.seek(max(0, sz - read_len))
        raw = fh.read()
    lines = raw.decode("utf-8", errors="replace").splitlines()
    if sz > read_len and len(lines) > 1:
        lines = lines[1:]

    total_lines = len(lines)
    matching_lines = 0
    total_raw_mentions = 0
    distinct_steps = set()
    distinct_timestamps = set()
    distinct_actors = Counter()
    distinct_trits = Counter()
    key_paths = Counter()
    unique_v337_value_hashes = set()
    ts_min = None
    ts_max = None

    def walk_find_v337(obj: Any, path: str = "") -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                np = f"{path}.{k}" if path else str(k)
                if "v337" in str(k).lower():
                    key_paths[np] += 1
                    unique_v337_value_hashes.add(hashlib.sha256(json.dumps(v, sort_keys=True).encode("utf-8")).hexdigest()[:16])
                walk_find_v337(v, np)
        elif isinstance(obj, list):
            for it in obj:
                walk_find_v337(it, f"{path}[]")
        elif isinstance(obj, str):
            if "v337" in obj.lower():
                key_paths[f"{path}(str)"] += 1
                unique_v337_value_hashes.add(hashlib.sha256(obj.encode("utf-8")).hexdigest()[:16])

    for ln in lines:
        cnt = len(re.findall(r"v337", ln, re.I))
        if not cnt:
            continue
        matching_lines += 1
        total_raw_mentions += cnt
        try:
            rec = json.loads(ln)
        except Exception:
            continue
        if isinstance(rec, dict):
            step = rec.get("step") or rec.get("chain_step") or rec.get("seq")
            if step is not None:
                distinct_steps.add(step)
            ts = rec.get("ts")
            if isinstance(ts, (int, float)):
                distinct_timestamps.add(round(float(ts), 3))
                ts_min = float(ts) if ts_min is None else min(ts_min, float(ts))
                ts_max = float(ts) if ts_max is None else max(ts_max, float(ts))
            if "actor" in rec:
                distinct_actors[str(rec["actor"])] += 1
            for tk in ("trit", "decision_trit", "verdict", "health"):
                if tk in rec:
                    distinct_trits[f"{tk}={rec[tk]}"] += 1
            walk_find_v337(rec)

    return {
        "ledger": "sce88_decision_chain.jsonl",
        "total_bytes": sz,
        "bytes_inspected": len(raw),
        "total_lines_inspected": total_lines,
        "lines_containing_v337": matching_lines,
        "total_raw_v337_mentions": total_raw_mentions,
        "distinct_step_ids": len(distinct_steps),
        "distinct_timestamps": len(distinct_timestamps),
        "time_span_aest": (
            f"{datetime.fromtimestamp(ts_min, AEST).strftime('%Y-%m-%d %H:%M:%S AEST')} -> "
            f"{datetime.fromtimestamp(ts_max, AEST).strftime('%Y-%m-%d %H:%M:%S AEST')}"
            if ts_min is not None and ts_max is not None
            else None
        ),
        "actors": dict(distinct_actors),
        "decision_trits": dict(distinct_trits),
        "json_key_paths_containing_v337": dict(key_paths.most_common(15)),
        "unique_v337_value_hashes_count": len(unique_v337_value_hashes),
        "interpretation": (
            "REPEATED_CACHED_METADATA_OR_KEY_REFERENCE"
            if len(unique_v337_value_hashes) <= 3 and matching_lines > 10
            else "MULTIPLE_DISTINCT_EVALUATIONS_OR_PAYLOADS"
        ),
    }


def main() -> None:
    t0 = time.perf_counter()
    rme = audit_rme_versions_and_profiles()
    calls = trace_rme_call_sites()
    v337_forensic = forensic_audit_v337_in_decision_chain()

    print(f"[COVERAGE] {rme['rme_versions_found_count']}/45 ({rme['rme_coverage_pct']}%) missing={rme['rme_versions_missing']}")
    print(f"[V322 ALL 990 PLUGINS] {rme['v322_across_all_990_plugins']}")
    print(f"[V316 FUNCS] {rme['v316_functions']}")
    print(f"[V337 FUNCS] {rme['v337_functions']}")
    print(
        f"[V337 FORENSIC] lines={v337_forensic.get('lines_containing_v337')}/{v337_forensic.get('total_lines_inspected')} "
        f"raw_mentions={v337_forensic.get('total_raw_v337_mentions')} distinct_steps={v337_forensic.get('distinct_step_ids')} "
        f"unique_val_hashes={v337_forensic.get('unique_v337_value_hashes_count')} interp={v337_forensic.get('interpretation')}"
    )
    print(f"[V337 KEY PATHS] {v337_forensic.get('json_key_paths_containing_v337')}")
    for fn, info in calls.items():
        if info.get("matching_lines"):
            print(f"[CALL SITE] {fn}: {len(info['matching_lines'])} matching lines")

    out = {
        "schema_version": "xova-option-a-alignment-and-v337-trace-1.0",
        "generated_at_aest": time.strftime("%Y-%m-%d %H:%M AEST"),
        "mode": "READ_ONLY_CORRECTED_REGEX_AND_FORENSIC_TRACE",
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "rme_corrected_coverage": rme,
        "call_sites": calls,
        "v337_decision_chain_forensics": v337_forensic,
    }
    (REPO_ROOT / "XOVA_OPTION_A_ALIGNMENT_AND_V337_TRACE.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("[SAVED] XOVA_OPTION_A_ALIGNMENT_AND_V337_TRACE.json")


if __name__ == "__main__":
    main()
