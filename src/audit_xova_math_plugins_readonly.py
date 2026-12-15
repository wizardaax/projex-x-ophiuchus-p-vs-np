#!/usr/bin/env python3
r"""
audit_xova_math_plugins_readonly.py — Strictly Read-Only AST & Connectivity Audit
=================================================================================
Inspects EVERY existing xova_v262..xova_v292 mathematical plugin and
xova_v338_odd_core_antitone.py on AOOSTAR (\\192.168.0.89\xova_plugins) using
Python's `ast` module and read-only text scans across all 990 plugins and recent
ledger tails. NEVER executes any production plugin; NEVER modifies any file on AOOSTAR.
Also searches authorised local Nitro archives for V293–V337 implementations.
Writes SANITISED deliverables (zero private operational logs) to the Ophiuchus repo:
  - XOVA_MATHEMATICAL_INVENTORY.json
  - XOVA_MATHEMATICAL_DEPENDENCIES.json
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
AOOSTAR_PLUGINS = Path(r"\\192.168.0.89\xova_plugins")
AOOSTAR_MEMORY = Path(r"\\192.168.0.89\xova_memory")

VERSION_RE = re.compile(r"xova_v(\d+)_", re.I)


def sha256_raw_and_lf(path: Path) -> tuple[str, str, int]:
    raw = path.read_bytes()
    raw_h = hashlib.sha256(raw).hexdigest()
    lf = raw.replace(b"\r\n", b"\n")
    lf_h = hashlib.sha256(lf).hexdigest()
    return raw_h, lf_h, len(raw)


def inspect_plugin_ast(path: Path) -> dict[str, Any]:
    raw_h, lf_h, size_b = sha256_raw_and_lf(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    m = VERSION_RE.search(path.name)
    ver = f"V{m.group(1)}" if m else "UNKNOWN"

    parse_ok = False
    docstring = ""
    imports: list[str] = []
    functions: list[str] = []
    classes: list[str] = []
    has_main_guard = False
    try:
        tree = ast.parse(text, filename=path.name)
        parse_ok = True
        docstring = (ast.get_docstring(tree) or "").strip()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for al in node.names:
                    imports.append(al.name)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                imports.append(mod)
            elif isinstance(node, ast.FunctionDef):
                if node.col_offset == 0:
                    functions.append(node.name)
            elif isinstance(node, ast.ClassDef):
                if node.col_offset == 0:
                    classes.append(node.name)
            elif isinstance(node, ast.If):
                seg = ast.get_source_segment(text, node.test) or ""
                if "__name__" in seg and "__main__" in seg:
                    has_main_guard = True
    except SyntaxError:
        parse_ok = False

    first_line_purpose = docstring.splitlines()[0][:180] if docstring else ""
    has_test_fn = any("test" in fn.lower() or "verify" in fn.lower() or "audit" in fn.lower() for fn in functions)
    mentions_broker = "context_broker" in text
    mentions_sce88 = "sce88" in text.lower()
    mentions_memory = "/home/adam/xova/memory" in text or "xova_memory" in text
    mentions_worm = "worm_cipher" in text.lower() or "wormcipher" in text.lower()
    mentions_llm = any(k in text.lower() for k in ("ollama", "gpt-oss", "openai", "anthropic"))

    # Extract concise mathematical clues (equations/fields/structures) from docstring/comments
    eq_clues = []
    for kw in ("GF(2)", "GF(3)", "F_2", "F_3", "0.328", "Lucas", "RFF", "Hankel", "Tarjan", "odd_core",
               "antitone", "Eisenstein", "Cayley", "torsion", "contragradient", "quotient", "annihilate",
               "tensor", "cycle", "holonomy", "sum-product", "symmetry", "ternary", "phi"):
        if kw.lower() in text.lower():
            eq_clues.append(kw)

    return {
        "filename": path.name,
        "module_name": path.stem,
        "version": ver,
        "bytes": size_b,
        "raw_bytes_sha256": raw_h,
        "lf_normalized_sha256": lf_h,
        "ast_parseable": parse_ok,
        "purpose_summary": first_line_purpose,
        "top_level_functions": functions[:25],
        "top_level_classes": classes[:10],
        "imports": sorted(set(i for i in imports if i)),
        "mathematical_keywords": eq_clues,
        "has_main_guard": has_main_guard,
        "has_self_test_or_verify_fn": has_test_fn,
        "references_broker": mentions_broker,
        "references_sce88": mentions_sce88,
        "references_persistent_memory": mentions_memory,
        "references_worm_cipher": mentions_worm,
        "mentions_llm_terms": mentions_llm,
    }


def scan_all_plugins_for_references(target_stems: list[str]) -> dict[str, dict[str, list[str]]]:
    """Read-only scan of ALL .py files in xova_plugins for static imports, dynamic loading,
    subprocess/run_plugin calls, and registry mentions of each target module."""
    refs: dict[str, dict[str, list[str]]] = {
        s: {"static_imports": [], "dynamic_or_string_refs": [], "subprocess_or_registry": []}
        for s in target_stems
    }
    stem_set = set(target_stems)
    # Build single combined regex for fast O(1)-pass scan across all 990 plugins!
    pat = re.compile(r"\b(" + "|".join(re.escape(s) for s in target_stems) + r")\b")
    glob_dynamic_files: list[str] = []

    all_py = sorted(AOOSTAR_PLUGINS.glob("*.py"))
    for p in all_py:
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # Also detect generic dynamic discovery patterns for xova_v2* / xova_v3*
        if re.search(r"xova_v2\d|xova_v3\d|glob.*xova_v", txt):
            if p.stem not in stem_set:
                glob_dynamic_files.append(p.name)
        matches = set(pat.findall(txt))
        if not matches:
            continue
        for stem in matches:
            if p.stem == stem:
                continue  # skip self-reference
            if re.search(rf"(?:^|\n)\s*(?:import\s+{re.escape(stem)}|from\s+{re.escape(stem)}\s+import)", txt):
                refs[stem]["static_imports"].append(p.name)
            if re.search(rf"(?:importlib|__import__|run_plugin|subprocess|Popen|exec_module|spec_from_file).*{re.escape(stem)}|{re.escape(stem)}\.py", txt):
                refs[stem]["subprocess_or_registry"].append(p.name)
            else:
                refs[stem]["dynamic_or_string_refs"].append(p.name)

    return {"per_plugin": refs, "total_plugins_scanned": len(all_py), "generic_v2_v3_scanners": sorted(set(glob_dynamic_files))[:30]}


def scan_live_memory_tails_sanitised(target_stems: list[str]) -> dict[str, dict[str, int]]:
    """Read-only tail scan of recent live memory ledgers for invocation counts ONLY (zero private content)."""
    pat = re.compile(r"\b(" + "|".join(re.escape(s) for s in target_stems) + r")\b")
    ledger_files = [
        "autonomous_work_ledger.jsonl",
        "sce88_outcome_learning.jsonl",
        "worker_math_gate_outcomes.jsonl",
        "verb_router.jsonl",
        "action_trace.jsonl",
    ]
    counts: dict[str, dict[str, int]] = {s: {} for s in target_stems}
    for lf in ledger_files:
        fp = AOOSTAR_MEMORY / lf
        if not fp.is_file():
            continue
        try:
            with fp.open("rb") as fh:
                fh.seek(0, 2)
                sz = fh.tell()
                # Read last 2 MB of each ledger (fast, read-only)
                fh.seek(max(0, sz - 2_000_000))
                chunk = fh.read().decode("utf-8", errors="replace")
            for m in pat.findall(chunk):
                counts[m][lf] = counts[m].get(lf, 0) + 1
        except OSError:
            continue
    return counts


def search_authorised_archives_for_v293_v337() -> dict[str, Any]:
    """Read-only filename search across authorised local Nitro archives for V293–V337."""
    search_roots = [
        Path(r"D:\Projex_X1_X2_Research_Archive"),
        Path(r"D:\.claude\projects\C--Users-adz-7\memory"),
        Path(r"C:\Users\adz_7\Documents\Codex"),
        Path(r"D:\claude-harness"),
    ]
    v_pat = re.compile(r"(?:^|[_\-\s])v(29[3-9]|3[0-2]\d|33[0-7])(?:[^0-9]|$)", re.I)
    hits = []
    scanned_roots = []
    for root in search_roots:
        if not root.exists():
            continue
        scanned_roots.append(str(root))
        try:
            for p in root.rglob("*"):
                if p.is_file() and v_pat.search(p.name):
                    hits.append({
                        "filename": p.name,
                        "parent_dir_label": root.name,
                        "bytes": p.stat().st_size,
                    })
        except OSError:
            continue
    return {"searched_roots_count": len(scanned_roots), "filename_hits": hits[:100]}


def classify_plugin(info: dict[str, Any], ref_info: dict[str, list[str]], mem_hits: dict[str, int]) -> list[str]:
    tags = ["PRESENT"]
    if info["ast_parseable"]:
        tags.append("IMPORTABLE")
    if info["has_self_test_or_verify_fn"] or info["has_main_guard"]:
        tags.append("TESTED")
    has_static = bool(ref_info["static_imports"])
    has_dyn = bool(ref_info["subprocess_or_registry"] or ref_info["dynamic_or_string_refs"])
    if has_static or has_dyn:
        tags.append("REGISTERED")
    total_mem = sum(mem_hits.values())
    if total_mem > 0:
        tags.append("INVOKED")
        if mem_hits.get("autonomous_work_ledger.jsonl", 0) > 0 or mem_hits.get("worker_math_gate_outcomes.jsonl", 0) > 0:
            tags.append("DECISION_INFLUENCING")
        if mem_hits.get("sce88_outcome_learning.jsonl", 0) > 0:
            tags.append("LEARNING_INFLUENCING")
    if not has_static and not has_dyn and total_mem == 0:
        tags.append("DISCONNECTED")
    return tags


def main() -> None:
    t0 = time.perf_counter()
    # Collect all xova_v262..xova_v292 + xova_v338 .py files on live AOOSTAR
    target_files = sorted(
        p for p in AOOSTAR_PLUGINS.glob("xova_v*.py")
        if (m := VERSION_RE.search(p.name)) and (262 <= int(m.group(1)) <= 292 or int(m.group(1)) == 338)
    )
    print(f"[AUDIT] Found {len(target_files)} target math plugins (V262..V292 + V338)")

    stems = [p.stem for p in target_files]
    ref_scan = scan_all_plugins_for_references(stems)
    mem_scan = scan_live_memory_tails_sanitised(stems)
    archive_scan = search_authorised_archives_for_v293_v337()

    inventory = []
    dep_edges = []
    tag_summary: dict[str, int] = defaultdict(int)

    for p in target_files:
        info = inspect_plugin_ast(p)
        r_info = ref_scan["per_plugin"][p.stem]
        m_info = mem_scan[p.stem]
        tags = classify_plugin(info, r_info, m_info)
        for t in tags:
            tag_summary[t] += 1

        # Inter-plugin dependencies (which other xova_v* or core xova_* plugins does this plugin import?)
        local_deps = [imp for imp in info["imports"] if imp.startswith(("xova_", "sce88", "snell", "rff", "lucas", "aeon", "worm"))]
        for d in local_deps:
            dep_edges.append({"from": p.stem, "to": d, "kind": "static_import"})
        for caller in r_info["static_imports"]:
            dep_edges.append({"from": Path(caller).stem, "to": p.stem, "kind": "static_caller"})
        for caller in r_info["subprocess_or_registry"]:
            dep_edges.append({"from": Path(caller).stem, "to": p.stem, "kind": "dynamic_or_subprocess_caller"})

        entry = {
            **info,
            "static_import_callers": sorted(r_info["static_imports"]),
            "dynamic_or_subprocess_callers": sorted(r_info["subprocess_or_registry"]),
            "string_mention_files": sorted(r_info["dynamic_or_string_refs"]),
            "recent_ledger_tail_hits": m_info,
            "connectivity_tags": tags,
        }
        inventory.append(entry)
        print(
            f"  {info['version']:4s} {p.name:54s} tags={','.join(tags)} "
            f"callers={len(r_info['static_imports'])}/{len(r_info['subprocess_or_registry'])}/{len(r_info['dynamic_or_string_refs'])} "
            f"ledger_hits={sum(m_info.values())}"
        )

    inv_out = {
        "schema_version": "xova-math-inventory-1.0",
        "generated_at_aest": time.strftime("%Y-%m-%d %H:%M AEST"),
        "mode": "READ_ONLY_STATIC_AST_AND_TAIL_SCAN_ZERO_EXECUTION",
        "total_plugins_scanned_on_host": ref_scan["total_plugins_scanned"],
        "target_math_plugins_audited": len(inventory),
        "tag_counts": dict(sorted(tag_summary.items())),
        "generic_v2_v3_scanners_found": ref_scan["generic_v2_v3_scanners"],
        "v293_v337_authorised_archive_search": archive_scan,
        "audit_seconds": round(time.perf_counter() - t0, 3),
        "plugins": inventory,
    }
    dep_out = {
        "schema_version": "xova-math-dependencies-1.0",
        "nodes": [{"id": e["module_name"], "version": e["version"], "tags": e["connectivity_tags"]} for e in inventory],
        "edges": dep_edges,
    }

    (REPO_ROOT / "XOVA_MATHEMATICAL_INVENTORY.json").write_text(json.dumps(inv_out, indent=2) + "\n", encoding="utf-8")
    (REPO_ROOT / "XOVA_MATHEMATICAL_DEPENDENCIES.json").write_text(json.dumps(dep_out, indent=2) + "\n", encoding="utf-8")
    print(f"[AUDIT DONE] tags={dict(sorted(tag_summary.items()))} archive_v293_v337_hits={len(archive_scan['filename_hits'])} ({inv_out['audit_seconds']}s)")


if __name__ == "__main__":
    main()
