#!/usr/bin/env python3
r"""
audit_research_engine_and_embedded_math.py — Strictly Read-Only Embedded Math & Engine Audit
============================================================================================
1. Inspects xova_research_math_engine.py and xova_v271_adam_methodology_flow.py via AST.
2. Scans ALL .py files in \\192.168.0.89\xova_plugins for embedded V293–V337 implementations,
   exact GPT search terms, callers of xova_research_math_engine, and generic plugin loaders.
3. Explicitly audits each live ledger's existence, readability, total_bytes, bytes_inspected,
   and timestamp range (never silently skipping unreadable files), counting sanitised matches.
4. Writes SANITISED deliverables (zero private operational text):
     - XOVA_EMBEDDED_MATH_INVENTORY.json
     - XOVA_MATH_EXECUTION_EVIDENCE.json
NEVER executes any production plugin; NEVER modifies any file on AOOSTAR.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import time
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
AOOSTAR_PLUGINS = Path(r"\\192.168.0.89\xova_plugins")
AOOSTAR_MEMORY = Path(r"\\192.168.0.89\xova_memory")
AEST = timezone(timedelta(hours=10))

SEARCH_TERMS = [
    "sce88_cycle_trace_holonomy",
    "v337_cycle_trace_holonomy_and_k4_boundary_verified",
    "centralizer",
    "stabilizer",
    "holonomy",
    "contragradient",
    "mixed_prime",
    "twisted_transfer",
    "recursive_response",
    "projective_grammar",
    "semantic_composition",
    "weighted_completion",
    "moving_core",
    "delta_state",
    "ADAMS_2025_DERIVATION_METHODOLOGY",
]
V293_337_RE = re.compile(r"\bv(29[3-9]|3[0-2]\d|33[0-7])\b", re.I)
V_FULL_RE = re.compile(r"\bv(29[3-9]|3[0-2]\d|33[0-7])[a-z0-9_]*\b", re.I)


def sha256_raw_and_lf(path: Path) -> tuple[str, str, int]:
    raw = path.read_bytes()
    return (
        hashlib.sha256(raw).hexdigest(),
        hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest(),
        len(raw),
    )


def inspect_module_deep(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"filename": path.name, "exists": False}
    raw_h, lf_h, sz = sha256_raw_and_lf(path)
    txt = path.read_text(encoding="utf-8", errors="replace")
    lines = txt.splitlines()
    parse_ok = False
    funcs = []
    classes = []
    imports = []
    constants = []
    docstring = ""
    try:
        tree = ast.parse(txt, filename=path.name)
        parse_ok = True
        docstring = (ast.get_docstring(tree) or "").strip()
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                funcs.append({"name": node.name, "lineno": node.lineno, "args": [a.arg for a in node.args.args]})
            elif isinstance(node, ast.ClassDef):
                methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
                classes.append({"name": node.name, "lineno": node.lineno, "methods": methods[:20]})
            elif isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and tgt.id.isupper():
                        constants.append({"name": tgt.id, "lineno": node.lineno})
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(al.name for al in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
    except SyntaxError:
        parse_ok = False

    v_hits = sorted(set(m.group(0).lower() for m in V_FULL_RE.finditer(txt)))
    term_hits = {t: len(re.findall(re.escape(t), txt, re.I)) for t in SEARCH_TERMS if re.search(re.escape(t), txt, re.I)}
    return {
        "filename": path.name,
        "exists": True,
        "bytes": sz,
        "line_count": len(lines),
        "raw_bytes_sha256": raw_h,
        "lf_normalized_sha256": lf_h,
        "syntax_status": "SYNTAX_VALID" if parse_ok else "SYNTAX_ERROR",
        "docstring_preview": "\n".join(docstring.splitlines()[:12]),
        "top_level_function_count": len(funcs),
        "top_level_functions": funcs,
        "top_level_classes": classes,
        "top_level_constants": constants[:40],
        "imports": sorted(set(imports)),
        "v293_v337_identifiers_found": v_hits[:80],
        "v293_v337_unique_versions": sorted(set(f"V{m.group(1)}" for m in V293_337_RE.finditer(txt))),
        "search_term_hit_counts": term_hits,
    }


def scan_all_plugins_for_embedded_math() -> dict[str, Any]:
    all_py = sorted(AOOSTAR_PLUGINS.glob("*.py"))
    term_re_map = {t: re.compile(re.escape(t), re.I) for t in SEARCH_TERMS}
    term_files: dict[str, list[dict[str, Any]]] = defaultdict(list)
    v_version_files: dict[str, list[str]] = defaultdict(list)
    rme_callers: list[dict[str, Any]] = []
    v271_callers: list[str] = []
    generic_loaders: list[dict[str, Any]] = []

    for p in all_py:
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "xova_research_math_engine" in txt and p.name != "xova_research_math_engine.py":
            is_imp = bool(re.search(r"(?:^|\n)\s*(?:import|from)\s+xova_research_math_engine\b", txt))
            rme_callers.append({"file": p.name, "static_import": is_imp})
        if "xova_v271_adam_methodology_flow" in txt and p.name != "xova_v271_adam_methodology_flow.py":
            v271_callers.append(p.name)

        # Search exact GPT terms
        for t, cre in term_re_map.items():
            cnt = len(cre.findall(txt))
            if cnt:
                term_files[t].append({"file": p.name, "count": cnt})

        # Search V293..V337 version markers
        vers = set(f"V{m.group(1)}" for m in V293_337_RE.finditer(txt))
        for v in vers:
            v_version_files[v].append(p.name)

        # Generic plugin loaders / dispatchers
        if p.name in (
            "xova_continuous_worker.py",
            "xova_worker_math_gate.py",
            "xova_pursue.py",
            "xova_math_bridge.py",
            "verb_router.py",
            "agent_runtime_linux.py",
            "agent_evolve.py",
            "sce88_collective_cognition.py",
        ):
            has_imp = "importlib" in txt or "__import__" in txt
            has_sub = "subprocess" in txt
            has_rp = "run_plugin" in txt
            generic_loaders.append({
                "file": p.name,
                "uses_importlib_or_dyn_import": has_imp,
                "uses_subprocess": has_sub,
                "references_run_plugin": has_rp,
                "references_xova_research_math_engine": "xova_research_math_engine" in txt,
            })

    return {
        "total_py_plugins_scanned": len(all_py),
        "xova_research_math_engine_callers": rme_callers,
        "v271_callers": sorted(v271_callers),
        "search_term_matches": {t: sorted(v, key=lambda x: -x["count"])[:20] for t, v in sorted(term_files.items())},
        "v293_to_v337_source_mentions": {v: sorted(fs)[:15] for v, fs in sorted(v_version_files.items())},
        "core_dispatcher_loader_summary": generic_loaders,
    }


def audit_ledgers_explicitly() -> list[dict[str, Any]]:
    """Explicitly report each ledger's existence, readability, total_bytes, bytes_inspected,
    available time range, and sanitised math execution hit counts (never silently skipping!)."""
    ledgers = [
        "autonomous_work_ledger.jsonl",
        "sce88_outcome_learning.jsonl",
        "worker_math_gate_outcomes.jsonl",
        "verb_router.jsonl",
        "action_trace.jsonl",
        "sce88_decision_chain.jsonl",
        "xova_pursue_memory.jsonl",
        "xova_pursue_spine.jsonl",
        "sce88_collective_cognition.jsonl",
    ]
    probe_terms = [
        "xova_research_math_engine",
        "xova_v271",
        "xova_v338",
        "holonomy",
        "v337",
        "v336",
        "contragradient",
        "moving_core",
        "mixed_prime",
        "p_vs_np_math",
    ]
    probe_res = {t: re.compile(re.escape(t), re.I) for t in probe_terms}
    out = []

    for lf in ledgers:
        fp = AOOSTAR_MEMORY / lf
        rec: dict[str, Any] = {
            "ledger": lf,
            "exists": fp.is_file(),
            "readable": False,
            "total_bytes": 0,
            "bytes_inspected": 0,
            "first_ts_inspected_aest": None,
            "last_ts_inspected_aest": None,
            "lines_inspected": 0,
            "sanitised_term_hits": {},
        }
        if not fp.is_file():
            out.append(rec)
            continue
        try:
            sz = fp.stat().st_size
            rec["total_bytes"] = sz
            read_len = min(sz, 3_000_000)  # last 3 MB
            with fp.open("rb") as fh:
                fh.seek(max(0, sz - read_len))
                raw = fh.read()
            rec["readable"] = True
            rec["bytes_inspected"] = len(raw)
            txt = raw.decode("utf-8", errors="replace")
            lines = txt.splitlines()
            if sz > read_len and len(lines) > 1:
                lines = lines[1:]  # drop partial first line
            rec["lines_inspected"] = len(lines)

            # Extract min/max timestamp from inspected JSONL lines
            ts_vals = []
            for ln in (lines[:25] + lines[-25:]):
                try:
                    d = json.loads(ln)
                    if isinstance(d, dict) and isinstance(d.get("ts"), (int, float)):
                        ts_vals.append(float(d["ts"]))
                except Exception:
                    continue
            if ts_vals:
                rec["first_ts_inspected_aest"] = datetime.fromtimestamp(min(ts_vals), AEST).strftime("%Y-%m-%d %H:%M:%S AEST")
                rec["last_ts_inspected_aest"] = datetime.fromtimestamp(max(ts_vals), AEST).strftime("%Y-%m-%d %H:%M:%S AEST")

            hits = {}
            for t, cre in probe_res.items():
                c = len(cre.findall(txt))
                if c:
                    hits[t] = c
            rec["sanitised_term_hits"] = hits
        except OSError as exc:
            rec["read_error"] = str(exc)
        out.append(rec)
    return out


def main() -> None:
    t0 = time.perf_counter()
    rme_info = inspect_module_deep(AOOSTAR_PLUGINS / "xova_research_math_engine.py")
    v271_info = inspect_module_deep(AOOSTAR_PLUGINS / "xova_v271_adam_methodology_flow.py")
    print(
        f"[RME] exists={rme_info.get('exists')} bytes={rme_info.get('bytes')} lines={rme_info.get('line_count')} "
        f"funcs={rme_info.get('top_level_function_count')} v293_337={len(rme_info.get('v293_v337_unique_versions', []))}"
    )
    print(
        f"[V271] exists={v271_info.get('exists')} bytes={v271_info.get('bytes')} lines={v271_info.get('line_count')} "
        f"funcs={v271_info.get('top_level_function_count')}"
    )

    scan = scan_all_plugins_for_embedded_math()
    print(f"[SCAN] plugins={scan['total_py_plugins_scanned']} rme_callers={len(scan['xova_research_math_engine_callers'])} v271_callers={len(scan['v271_callers'])}")
    print(f"[SCAN] v293_337 versions mentioned across all 990 plugins: {sorted(scan['v293_to_v337_source_mentions'].keys())}")
    print(f"[SCAN] search terms with hits: { {k: sum(x['count'] for x in v) for k, v in scan['search_term_matches'].items()} }")

    ledgers = audit_ledgers_explicitly()
    for l in ledgers:
        print(
            f"[LEDGER] {l['ledger']:34s} exists={l['exists']} read={l['readable']} "
            f"bytes={l['bytes_inspected']}/{l['total_bytes']} hits={l['sanitised_term_hits']}"
        )

    embedded_out = {
        "schema_version": "xova-embedded-math-inventory-1.0",
        "generated_at_aest": time.strftime("%Y-%m-%d %H:%M AEST"),
        "mode": "READ_ONLY_STATIC_AST_ZERO_EXECUTION",
        "taxonomy_note": "SYNTAX_VALID = ast.parse ok; TEST_AVAILABLE = test/verify fn present; REFERENCED = static/string ref; UNCONFIRMED = no execution evidence.",
        "audit_seconds": round(time.perf_counter() - t0, 3),
        "xova_research_math_engine": rme_info,
        "xova_v271_adam_methodology_flow": v271_info,
        "all_plugins_embedded_scan": scan,
    }
    exec_out = {
        "schema_version": "xova-math-execution-evidence-1.0",
        "generated_at_aest": time.strftime("%Y-%m-%d %H:%M AEST"),
        "mode": "READ_ONLY_LEDGER_TAIL_AUDIT_EXPLICIT_AVAILABILITY",
        "ledgers": ledgers,
    }

    (REPO_ROOT / "XOVA_EMBEDDED_MATH_INVENTORY.json").write_text(json.dumps(embedded_out, indent=2) + "\n", encoding="utf-8")
    (REPO_ROOT / "XOVA_MATH_EXECUTION_EVIDENCE.json").write_text(json.dumps(exec_out, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] Saved XOVA_EMBEDDED_MATH_INVENTORY.json & XOVA_MATH_EXECUTION_EVIDENCE.json ({embedded_out['audit_seconds']}s)")


if __name__ == "__main__":
    main()
