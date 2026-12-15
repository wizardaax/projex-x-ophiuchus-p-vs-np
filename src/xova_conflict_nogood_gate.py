#!/usr/bin/env python3
"""
xova_conflict_nogood_gate.py — Stage 3 Epoch-Scoped Conflict-Support Nogoods &
Hidden-Zero (P, N, D, S) Gate Telemetry (0 LLM Calls, Zero Import Side Effects)
===============================================================================
Constitutional & GPT Review Compliance:
  - 100% Python 3.10+ stdlib only, ZERO LLM calls (DEC-12), ZERO import-time side effects.
  - Preserves AEON coherence, SCE-88 decision authority, and Azmuth untouched.
  - Conflict nogoods are strictly SCOPED to `world_epoch_hash` so they block identical
    failing retries under unchanged state (REG-01 anti-spin) while automatically permitting
    retries the moment environment/broker/goal state changes (valid monotonicity).
  - Hidden-Zero (P, N, D=P-N, S=P+N) retains individual positive/negative evidence IDs so
    active conflict (P>0, N>0, D=0) is never confused with empty zero (P=0, N=0, D=0).
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

DEFAULT_NOGOOD_LOG = Path("/home/adam/xova/memory/epistemic_proof_store/conflict_nogoods.jsonl")
DEFAULT_HZ_LOG = Path("/home/adam/xova/memory/epistemic_proof_store/hidden_zero_gate_telemetry.jsonl")


def _sha16(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def _append_fsync(path: Path, rec: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = (json.dumps(rec, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
    with path.open("ab") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())


def record_failure_nogood(
    actor: str,
    tool_signature: list[str] | tuple[str, ...],
    world_epoch_hash: str,
    failure_reason: str,
    evidence_id: str,
    log_path: Path | str = DEFAULT_NOGOOD_LOG,
) -> dict[str, Any]:
    """Persist an epoch-scoped conflict-support nogood for a failed tool signature."""
    sig = sorted(set(str(t) for t in tool_signature if str(t).strip()))
    rec = {
        "schema_version": "xova-conflict-nogood-1.0",
        "ts": time.time(),
        "actor": actor,
        "world_epoch_hash": world_epoch_hash,
        "tool_signature": sig,
        "sig_hash": _sha16({"actor": actor, "sig": sig, "epoch": world_epoch_hash}),
        "failure_reason": str(failure_reason)[:240],
        "evidence_id": str(evidence_id),
    }
    _append_fsync(Path(log_path), rec)
    return rec


def check_epoch_nogood_blocked(
    actor: str,
    tool_signature: list[str] | tuple[str, ...],
    world_epoch_hash: str,
    log_path: Path | str = DEFAULT_NOGOOD_LOG,
) -> dict[str, Any]:
    """Return blocked=True iff a subset of `tool_signature` already failed under the
    EXACT same `world_epoch_hash` (antitone subsumption within matching epoch)."""
    p = Path(log_path)
    if not p.is_file():
        return {"blocked": False, "matching_nogood": None}
    cur_set = set(str(t) for t in tool_signature if str(t).strip())
    if not cur_set:
        return {"blocked": False, "matching_nogood": None}
    try:
        with p.open("r", encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    rec = json.loads(ln)
                except json.JSONDecodeError:
                    continue
                if rec.get("actor") != actor or rec.get("world_epoch_hash") != world_epoch_hash:
                    continue
                ng_set = set(rec.get("tool_signature") or [])
                if ng_set and ng_set.issubset(cur_set):
                    return {
                        "blocked": True,
                        "matching_nogood": rec.get("sig_hash"),
                        "failure_reason": rec.get("failure_reason"),
                        "evidence_id": rec.get("evidence_id"),
                    }
    except OSError:
        pass
    return {"blocked": False, "matching_nogood": None}


def record_hidden_zero_outcome(
    actor: str,
    action_key: str,
    outcome_trit: int,
    evidence_id: str,
    log_path: Path | str = DEFAULT_HZ_LOG,
) -> dict[str, Any]:
    """Record a positive (+1) or negative (-1) outcome with its individual evidence_id
    and return updated Hidden-Zero (P, N, D, S) summary for (actor, action_key)."""
    p = Path(log_path)
    pos_ids: set[str] = set()
    neg_ids: set[str] = set()
    if p.is_file():
        try:
            with p.open("r", encoding="utf-8", errors="replace") as fh:
                for ln in fh:
                    ln = ln.strip()
                    if not ln:
                        continue
                    try:
                        r = json.loads(ln)
                    except json.JSONDecodeError:
                        continue
                    if r.get("actor") == actor and r.get("action_key") == action_key:
                        if r.get("outcome_trit") == 1:
                            pos_ids.add(str(r.get("evidence_id")))
                        elif r.get("outcome_trit") == -1:
                            neg_ids.add(str(r.get("evidence_id")))
        except OSError:
            pass
    if outcome_trit == 1:
        pos_ids.add(str(evidence_id))
    elif outcome_trit == -1:
        neg_ids.add(str(evidence_id))
    P, N = len(pos_ids), len(neg_ids)
    rec = {
        "schema_version": "xova-hidden-zero-gate-1.0",
        "ts": time.time(),
        "actor": actor,
        "action_key": action_key,
        "outcome_trit": int(outcome_trit),
        "evidence_id": str(evidence_id),
        "P": P,
        "N": N,
        "D": P - N,
        "S": P + N,
        "active_conflict": (P > 0 and N > 0),
        "positive_evidence_ids": sorted(pos_ids)[-50:],
        "negative_evidence_ids": sorted(neg_ids)[-50:],
    }
    _append_fsync(p, rec)
    return rec


def self_test() -> dict[str, Any]:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        ng_log = Path(td) / "ng.jsonl"
        hz_log = Path(td) / "hz.jsonl"
        # 1. Epoch-scoped nogood blocks exact/superset repeat under same epoch, unblocks under new epoch
        record_failure_nogood("xova", ["run_plugin(broken_x)"], "epoch_A", "exit_1", "ev-01", ng_log)
        b_same = check_epoch_nogood_blocked("xova", ["run_plugin(broken_x)", "list_dir(x)"], "epoch_A", ng_log)
        b_new = check_epoch_nogood_blocked("xova", ["run_plugin(broken_x)"], "epoch_B", ng_log)
        assert b_same["blocked"] is True and b_new["blocked"] is False

        # 2. Hidden-Zero distinguishes active conflict (P=1,N=1,D=0,S=2) from empty zero
        r1 = record_hidden_zero_outcome("xova", "act_goal_1", 1, "ev-pos-1", hz_log)
        r2 = record_hidden_zero_outcome("xova", "act_goal_1", -1, "ev-neg-1", hz_log)
        assert r1["D"] == 1 and r1["active_conflict"] is False
        assert r2["P"] == 1 and r2["N"] == 1 and r2["D"] == 0 and r2["S"] == 2 and r2["active_conflict"] is True
    return {"ok": True, "module": "xova_conflict_nogood_gate", "zero_llm_calls": True}


if __name__ == "__main__":
    print(json.dumps(self_test(), indent=2))
