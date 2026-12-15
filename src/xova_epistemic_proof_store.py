#!/usr/bin/env python3
"""
xova_epistemic_proof_store.py — Stage 1 Add-Only Epistemic & Proof DAG Store (Offline Candidate)
================================================================================================
Constitutional & GPT Technical Review Compliance (Amendments 1–6):
  - 100% Python 3.10+ stdlib only, ZERO LLM calls (DEC-12), ZERO import-time side effects!
  - Preserves Xova's existing ternary SCE-88 decision chain {-1, 0, +1} untouched.
  - Strictly separates 5 orthogonal fields:
      * claim_status        in {PROVEN, OBSERVED, INFERRED, UNKNOWN, REFUTED}  (NO TIMEOUT here!)
      * evidence_origin     in {INDEPENDENTLY_VERIFIED, LOCALLY_OBSERVED, HISTORICALLY_REPORTED, DERIVED}
      * execution_status    in {COMPLETED, COMPLETED_FIXED_POINT, TIMEOUT, MEM_CAP, ERROR}
      * verification_status in {VALID_REFUTATION, VALID_WITNESS, OBSERVATION_VERIFIED,
                                UNVERIFIED, INTEGRITY_FAILURE, LOGICAL_VERIFICATION_FAILURE}
      * decision_trit       in {-1, 0, +1}
  - Hard non-overwrite invariant: TIMEOUT / MEM_CAP / ERROR can NEVER overwrite a verified claim.
  - Full 64-hex SHA-256 claim_id bound to canonical claim content + input_sha256.
  - Supports BOTH mathematical Proof DAG claims (verified via fresh standalone verify_proof_dag.py
    subprocess with ZERO engine imports) AND observation-backed claims without a DAG.
  - Retains individual positive_evidence_ids & negative_evidence_ids behind Hidden-Zero (P, N, D, S).
  - Explicit 8-stage execution provenance lifecycle (PROPOSED -> REFERENCED -> EXECUTED ->
    RESULT_PRODUCED -> RESULT_VERIFIED -> RESULT_CONSUMED -> DECISION_INFLUENCED -> LEARNING_UPDATED):
    repeated REFERENCED metadata NEVER implies EXECUTED.
  - Concurrent Xova + Jarvis write safety via cross-platform file locking + atomic .tmp replace
    + fsynced append-only WormCipher SHA-256 hash chaining. NEVER unlinks persistent indices.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

if os.name == "nt":
    import msvcrt
else:
    import fcntl

STORE_SCHEMA_VERSION = "xova-epistemic-proof-store-1.0"
GENESIS_HASH = "0" * 64

VALID_CLAIM_STATUSES = frozenset({"PROVEN", "OBSERVED", "INFERRED", "UNKNOWN", "REFUTED"})
VALID_EVIDENCE_ORIGINS = frozenset({
    "INDEPENDENTLY_VERIFIED",
    "LOCALLY_OBSERVED",
    "HISTORICALLY_REPORTED",
    "DERIVED",
})
VALID_EXECUTION_STATUSES = frozenset({"COMPLETED", "COMPLETED_FIXED_POINT", "TIMEOUT", "MEM_CAP", "ERROR"})
VALID_VERIFICATION_STATUSES = frozenset({
    "VALID_REFUTATION",
    "VALID_WITNESS",
    "OBSERVATION_VERIFIED",
    "UNVERIFIED",
    "INTEGRITY_FAILURE",
    "LOGICAL_VERIFICATION_FAILURE",
})
VALID_PROVENANCE_STAGES = frozenset({
    "PROPOSED",
    "REFERENCED",
    "EXECUTED",
    "RESULT_PRODUCED",
    "RESULT_VERIFIED",
    "RESULT_CONSUMED",
    "DECISION_INFLUENCED",
    "LEARNING_UPDATED",
})
VERIFIED_CLAIM_STATUSES = frozenset({"PROVEN", "REFUTED", "OBSERVED"})
INTERRUPTED_EXEC_STATUSES = frozenset({"TIMEOUT", "MEM_CAP", "ERROR"})


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(obj)).hexdigest()


def compute_claim_id(claim_statement: str, input_sha256: str, scope_assumptions: dict[str, Any]) -> str:
    """Full 64-hex SHA-256 claim identifier bound to canonical claim + input + scope."""
    return sha256_canonical({
        "claim_statement": claim_statement,
        "input_sha256": input_sha256,
        "scope_assumptions": scope_assumptions,
    })


@contextmanager
def _interprocess_lock(lock_path: Path, timeout_s: float = 10.0) -> Iterator[None]:
    """Cross-platform inter-process file lock for concurrent Xova + Jarvis writes."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR)
    deadline = time.perf_counter() + timeout_s
    acquired = False
    try:
        while True:
            try:
                if os.name == "nt":
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
                break
            except OSError:
                if time.perf_counter() >= deadline:
                    raise TimeoutError(f"Could not acquire lock {lock_path} within {timeout_s}s")
                time.sleep(0.005)
        yield
    finally:
        if acquired:
            try:
                if os.name == "nt":
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
        os.close(fd)


class EpistemicProofStore:
    """
    Append-only, content-addressed epistemic claim, observation, proof-DAG, and
    execution-provenance store. Instantiating this class performs NO writes until
    an explicit write method is called.
    """

    def __init__(self, store_root: Path | str, verifier_script: Path | str) -> None:
        self.root = Path(store_root)
        self.verifier_script = Path(verifier_script)
        self.proof_objects_dir = self.root / "proof_objects"
        self.obs_objects_dir = self.root / "observation_objects"
        self.claims_ledger = self.root / "epistemic_claims.jsonl"
        self.provenance_ledger = self.root / "execution_provenance.jsonl"
        self.lock_file = self.root / ".store.lock"

    # ------------------------------------------------------------------
    # Low-level WormCipher-chained append & atomic content-addressed save
    # ------------------------------------------------------------------
    def _last_chain_hash(self, ledger_path: Path) -> str:
        if not ledger_path.is_file() or ledger_path.stat().st_size == 0:
            return GENESIS_HASH
        last_valid_hash = GENESIS_HASH
        with ledger_path.open("r", encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    rec = json.loads(ln)
                    if isinstance(rec, dict) and isinstance(rec.get("worm_hash"), str):
                        last_valid_hash = rec["worm_hash"]
                except json.JSONDecodeError:
                    continue
        return last_valid_hash

    def _append_chained_jsonl(self, ledger_path: Path, body: dict[str, Any]) -> dict[str, Any]:
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        prev_h = self._last_chain_hash(ledger_path)
        rec = dict(body)
        rec["worm_prev_hash"] = prev_h
        rec["worm_hash"] = sha256_canonical(rec)
        line = (json.dumps(rec, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
        with ledger_path.open("ab") as fh:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())
        return rec

    def _write_immutable_object(self, directory: Path, obj_id: str, obj: dict[str, Any]) -> dict[str, Any]:
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / f"{obj_id}.json"
        raw = canonical_json_bytes(obj)
        if target.exists():
            return {"path": str(target), "bytes": len(raw), "deduplicated": True}
        tmp = directory / f"{obj_id}.{os.getpid()}.{time.time_ns()}.tmp"
        with tmp.open("wb") as fh:
            fh.write(raw)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)
        return {"path": str(target), "bytes": len(raw), "deduplicated": False}

    # ------------------------------------------------------------------
    # Standalone Zero-Trust Subprocess Proof Replay (Amendment 2)
    # ------------------------------------------------------------------
    def replay_proof_object(self, proof_path: Path, against_graph_path: Path | None = None) -> dict[str, Any]:
        cmd = [sys.executable, str(self.verifier_script), str(proof_path)]
        if against_graph_path is not None:
            cmd += ["--against-graph", str(against_graph_path)]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        try:
            res = json.loads(proc.stdout)
        except Exception:
            res = {
                "verification_status": "INTEGRITY_FAILURE",
                "valid": False,
                "reason": f"verifier non-JSON output (exit {proc.returncode})",
            }
        res["exit_code"] = proc.returncode
        return res

    # ------------------------------------------------------------------
    # Store Proof Object / Observation Evidence Object (Amendments 2 & 3)
    # ------------------------------------------------------------------
    def store_proof_object(self, proof_obj: dict[str, Any]) -> dict[str, Any]:
        pid = proof_obj.get("proof_id")
        if not isinstance(pid, str) or len(pid) != 64:
            raise ValueError("proof_obj must carry a valid 64-hex SHA-256 proof_id")
        with _interprocess_lock(self.lock_file):
            info = self._write_immutable_object(self.proof_objects_dir, pid, proof_obj)
        return {"proof_id": pid, **info}

    def store_observation_evidence(
        self,
        source_identity: str,
        observed_payload: Any,
        scope: dict[str, Any],
        verification_method: str,
        observed_ts: float | None = None,
    ) -> dict[str, Any]:
        """Store non-DAG observation evidence as an immutable content-addressed object."""
        ts = time.time() if observed_ts is None else float(observed_ts)
        content_sha = sha256_canonical(observed_payload)
        body = {
            "schema_version": "xova-observation-evidence-1.0",
            "source_identity": source_identity,
            "observed_ts": ts,
            "content_sha256": content_sha,
            "scope": scope,
            "verification_method": verification_method,
            "observed_payload": observed_payload,
        }
        ev_id = sha256_canonical(body)
        obj = {"evidence_id": ev_id, **body}
        with _interprocess_lock(self.lock_file):
            info = self._write_immutable_object(self.obs_objects_dir, ev_id, obj)
        return {"evidence_id": ev_id, "content_sha256": content_sha, **info}

    # ------------------------------------------------------------------
    # Record Epistemic Claim with Hard Invariants (Amendments 1, 2, 3)
    # ------------------------------------------------------------------
    def _latest_claim_record_unlocked(self, claim_id: str) -> dict[str, Any] | None:
        if not self.claims_ledger.is_file():
            return None
        latest = None
        with self.claims_ledger.open("r", encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    rec = json.loads(ln)
                    if isinstance(rec, dict) and rec.get("claim_id") == claim_id:
                        latest = rec
                except json.JSONDecodeError:
                    continue
        return latest

    def record_claim(
        self,
        claim_statement: str,
        input_sha256: str,
        claim_status: str,
        evidence_origin: str,
        execution_status: str,
        verification_status: str,
        decision_trit: int,
        actor: str,
        positive_evidence_ids: list[str] | None = None,
        negative_evidence_ids: list[str] | None = None,
        proof_id: str | None = None,
        proof_support_axiom_ids: list[Any] | None = None,
        counterfactually_necessary_axiom_ids: list[Any] | None = None,
        scope_assumptions: dict[str, Any] | None = None,
        contradicts_claim_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        # Strict Amendment 1 enum validation
        if claim_status not in VALID_CLAIM_STATUSES:
            raise ValueError(f"Invalid claim_status {claim_status!r} (allowed: {sorted(VALID_CLAIM_STATUSES)})")
        if evidence_origin not in VALID_EVIDENCE_ORIGINS:
            raise ValueError(f"Invalid evidence_origin {evidence_origin!r}")
        if execution_status not in VALID_EXECUTION_STATUSES:
            raise ValueError(f"Invalid execution_status {execution_status!r}")
        if verification_status not in VALID_VERIFICATION_STATUSES:
            raise ValueError(f"Invalid verification_status {verification_status!r}")
        if decision_trit not in (-1, 0, 1) or isinstance(decision_trit, bool):
            raise ValueError(f"decision_trit must be in {{-1, 0, +1}}, got {decision_trit!r}")

        # Hard invariant: corrupted/failed verification NEVER promotes to PROVEN or REFUTED
        if verification_status in ("INTEGRITY_FAILURE", "LOGICAL_VERIFICATION_FAILURE") and claim_status in ("PROVEN", "REFUTED"):
            raise ValueError("Failed verification cannot establish PROVEN or REFUTED")

        # Hard invariant: interrupted execution NEVER emits PROVEN or REFUTED
        if execution_status in INTERRUPTED_EXEC_STATUSES and claim_status in ("PROVEN", "REFUTED"):
            raise ValueError("Interrupted execution (TIMEOUT/MEM_CAP/ERROR) cannot establish PROVEN or REFUTED")

        scope = scope_assumptions or {}
        cid = compute_claim_id(claim_statement, input_sha256, scope)
        pos_ids = sorted(set(positive_evidence_ids or []))
        neg_ids = sorted(set(negative_evidence_ids or []))
        P, N = len(pos_ids), len(neg_ids)

        with _interprocess_lock(self.lock_file):
            prev = self._latest_claim_record_unlocked(cid)
            # Amendment 1 hard invariant: interrupted execution NEVER overwrites an existing verified conclusion!
            preserved_from_prior = False
            effective_claim_status = claim_status
            effective_verification_status = verification_status
            effective_proof_id = proof_id
            effective_pos_ids = pos_ids
            effective_neg_ids = neg_ids
            effective_support_axioms = list(proof_support_axiom_ids or [])
            effective_necessary_axioms = list(counterfactually_necessary_axiom_ids or [])
            effective_contradicts = sorted(set(contradicts_claim_ids or []))
            if (
                prev is not None
                and execution_status in INTERRUPTED_EXEC_STATUSES
                and prev.get("claim_status") in VERIFIED_CLAIM_STATUSES
            ):
                effective_claim_status = prev["claim_status"]
                effective_verification_status = prev["verification_status"]
                effective_proof_id = prev.get("proof_id")
                prev_hz = prev.get("hidden_zero") or {}
                effective_pos_ids = sorted(set(effective_pos_ids) | set(prev_hz.get("positive_evidence_ids") or []))
                effective_neg_ids = sorted(set(effective_neg_ids) | set(prev_hz.get("negative_evidence_ids") or []))
                effective_support_axioms = effective_support_axioms or list(prev.get("proof_support_axiom_ids") or [])
                effective_necessary_axioms = effective_necessary_axioms or list(prev.get("counterfactually_necessary_axiom_ids") or [])
                effective_contradicts = sorted(set(effective_contradicts) | set(prev.get("contradicts_claim_ids") or []))
                preserved_from_prior = True

            eff_P, eff_N = len(effective_pos_ids), len(effective_neg_ids)
            body = {
                "schema_version": STORE_SCHEMA_VERSION,
                "claim_id": cid,
                "claim_statement": claim_statement,
                "input_sha256": input_sha256,
                "ts": time.time(),
                "actor": actor,
                "claim_status": effective_claim_status,
                "evidence_origin": evidence_origin,
                "execution_status": execution_status,
                "verification_status": effective_verification_status,
                "decision_trit": decision_trit,
                "preserved_prior_verified_conclusion": preserved_from_prior,
                "hidden_zero": {
                    "P": eff_P,
                    "N": eff_N,
                    "D": eff_P - eff_N,
                    "S": eff_P + eff_N,
                    "positive_evidence_ids": effective_pos_ids,
                    "negative_evidence_ids": effective_neg_ids,
                },
                "proof_id": effective_proof_id,
                "proof_support_axiom_ids": effective_support_axioms,
                "counterfactually_necessary_axiom_ids": effective_necessary_axioms,
                "contradicts_claim_ids": effective_contradicts,
                "scope_assumptions": scope,
            }
            return self._append_chained_jsonl(self.claims_ledger, body)

    # ------------------------------------------------------------------
    # Execution Provenance Lifecycle (Amendment 4)
    # ------------------------------------------------------------------
    def record_provenance_event(
        self,
        execution_id: str,
        stage: str,
        actor: str,
        target_module: str,
        evidence_ref: str,
        claim_id: str | None = None,
    ) -> dict[str, Any]:
        if stage not in VALID_PROVENANCE_STAGES:
            raise ValueError(f"Invalid provenance stage {stage!r}")
        if not execution_id or not evidence_ref:
            raise ValueError("execution_id and positive evidence_ref are required")
        body = {
            "schema_version": "xova-exec-provenance-1.0",
            "ts": time.time(),
            "execution_id": execution_id,
            "stage": stage,
            "actor": actor,
            "target_module": target_module,
            "evidence_ref": evidence_ref,
            "claim_id": claim_id,
        }
        with _interprocess_lock(self.lock_file):
            return self._append_chained_jsonl(self.provenance_ledger, body)

    def summarize_execution_provenance(self, target_module: str) -> dict[str, Any]:
        """Distinguish REFERENCED metadata repeats from genuine EXECUTED / VERIFIED / CONSUMED events."""
        stage_counts: dict[str, int] = {s: 0 for s in sorted(VALID_PROVENANCE_STAGES)}
        distinct_exec_ids_by_stage: dict[str, set[str]] = {s: set() for s in VALID_PROVENANCE_STAGES}
        if self.provenance_ledger.is_file():
            with self.provenance_ledger.open("r", encoding="utf-8", errors="replace") as fh:
                for ln in fh:
                    ln = ln.strip()
                    if not ln:
                        continue
                    try:
                        rec = json.loads(ln)
                    except json.JSONDecodeError:
                        continue
                    if rec.get("target_module") == target_module:
                        st = rec.get("stage")
                        if st in stage_counts:
                            stage_counts[st] += 1
                            distinct_exec_ids_by_stage[st].add(str(rec.get("execution_id")))
        return {
            "target_module": target_module,
            "event_counts_by_stage": stage_counts,
            "distinct_execution_ids_by_stage": {s: len(v) for s, v in sorted(distinct_exec_ids_by_stage.items())},
            "confirmed_executed": len(distinct_exec_ids_by_stage["EXECUTED"]) > 0,
        }

    # ------------------------------------------------------------------
    # Read-Only Four-Question Introspection API (GPT's 4 Questions!)
    # ------------------------------------------------------------------
    def _load_latest_claims(self) -> dict[str, dict[str, Any]]:
        latest: dict[str, dict[str, Any]] = {}
        if not self.claims_ledger.is_file():
            return latest
        with self.claims_ledger.open("r", encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    rec = json.loads(ln)
                    if isinstance(rec, dict) and isinstance(rec.get("claim_id"), str):
                        latest[rec["claim_id"]] = rec
                except json.JSONDecodeError:
                    continue
        return latest

    def what_do_i_know(self, topic_filter: str | None = None) -> list[dict[str, Any]]:
        """Q1: Return active claims with claim_status in {PROVEN, OBSERVED, REFUTED}."""
        out = []
        for rec in self._load_latest_claims().values():
            if rec.get("claim_status") not in VERIFIED_CLAIM_STATUSES:
                continue
            if topic_filter and topic_filter.lower() not in rec.get("claim_statement", "").lower():
                continue
            out.append({
                "claim_id": rec["claim_id"],
                "claim_statement": rec["claim_statement"],
                "claim_status": rec["claim_status"],
                "evidence_origin": rec["evidence_origin"],
                "verification_status": rec["verification_status"],
                "decision_trit": rec["decision_trit"],
            })
        return out

    def how_do_i_know(self, claim_id: str, replay: bool = True) -> dict[str, Any]:
        """Q2: Retrieve & verify the appropriate evidence type (Proof DAG OR Observation object)."""
        rec = self._load_latest_claims().get(claim_id)
        if rec is None:
            return {"found": False, "claim_id": claim_id}

        # Case A: Proof-DAG-backed claim
        pid = rec.get("proof_id")
        if pid:
            p_path = self.proof_objects_dir / f"{pid}.json"
            if not p_path.is_file():
                return {"found": True, "evidence_type": "PROOF_DAG", "verification_status": "INTEGRITY_FAILURE", "reason": "proof object missing"}
            replay_res = self.replay_proof_object(p_path) if replay else {"skipped": True}
            return {
                "found": True,
                "claim_id": claim_id,
                "claim_status": rec["claim_status"],
                "evidence_type": "PROOF_DAG",
                "proof_id": pid,
                "replay_result": replay_res,
                "proof_support_axiom_ids": rec.get("proof_support_axiom_ids", []),
            }

        # Case B: Observation-backed claim (Amendment 3 — no mathematical DAG!)
        obs_ids = rec.get("hidden_zero", {}).get("positive_evidence_ids", [])
        verified_obs = []
        for ev_id in obs_ids:
            o_path = self.obs_objects_dir / f"{ev_id}.json"
            if not o_path.is_file():
                verified_obs.append({"evidence_id": ev_id, "integrity_ok": False, "reason": "missing"})
                continue
            try:
                obj = json.loads(o_path.read_text(encoding="utf-8"))
                body = {k: v for k, v in obj.items() if k != "evidence_id"}
                id_ok = (sha256_canonical(body) == ev_id)
                content_ok = (sha256_canonical(obj.get("observed_payload")) == obj.get("content_sha256"))
                verified_obs.append({
                    "evidence_id": ev_id,
                    "source_identity": obj.get("source_identity"),
                    "observed_ts": obj.get("observed_ts"),
                    "verification_method": obj.get("verification_method"),
                    "integrity_ok": id_ok and content_ok,
                })
            except Exception as exc:
                verified_obs.append({"evidence_id": ev_id, "integrity_ok": False, "reason": str(exc)})
        if verified_obs:
            return {
                "found": True,
                "claim_id": claim_id,
                "claim_status": rec["claim_status"],
                "evidence_type": "OBSERVATION_EVIDENCE",
                "observations": verified_obs,
            }

        # Case C: Unverified / Unknown / Inferred
        return {
            "found": True,
            "claim_id": claim_id,
            "claim_status": rec["claim_status"],
            "evidence_type": "NONE_UNVERIFIED",
            "verification_status": rec["verification_status"],
        }

    def what_contradicts(self, claim_id: str) -> dict[str, Any]:
        """Q3: Return explicit contradicting claims and Hidden-Zero opposing evidence IDs."""
        rec = self._load_latest_claims().get(claim_id)
        if rec is None:
            return {"found": False, "claim_id": claim_id}
        hz = rec.get("hidden_zero", {})
        return {
            "found": True,
            "claim_id": claim_id,
            "claim_status": rec["claim_status"],
            "contradicts_claim_ids": rec.get("contradicts_claim_ids", []),
            "hidden_zero_active_conflict": hz.get("P", 0) > 0 and hz.get("N", 0) > 0,
            "negative_evidence_ids": hz.get("negative_evidence_ids", []),
            "hidden_zero_summary": {"P": hz.get("P", 0), "N": hz.get("N", 0), "D": hz.get("D", 0), "S": hz.get("S", 0)},
        }

    def what_would_change(self, claim_id: str) -> dict[str, Any]:
        """Q4: Distinguish proven counterfactually necessary axioms from proof-support axioms + scope."""
        rec = self._load_latest_claims().get(claim_id)
        if rec is None:
            return {"found": False, "claim_id": claim_id}
        return {
            "found": True,
            "claim_id": claim_id,
            "claim_status": rec["claim_status"],
            "counterfactually_necessary_axiom_ids": rec.get("counterfactually_necessary_axiom_ids", []),
            "proof_support_axiom_ids_not_proven_minimal": rec.get("proof_support_axiom_ids", []),
            "scope_assumptions": rec.get("scope_assumptions", {}),
        }

    # ------------------------------------------------------------------
    # Chain Integrity & Index Reconstruction (Amendment 5)
    # ------------------------------------------------------------------
    def verify_ledger_chain(self, ledger_path: Path) -> dict[str, Any]:
        if not ledger_path.is_file():
            return {"exists": False, "valid_lines": 0, "corrupt_lines": 0, "chain_ok": True}
        prev = GENESIS_HASH
        valid = 0
        corrupt = 0
        chain_ok = True
        with ledger_path.open("r", encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    rec = json.loads(ln)
                except json.JSONDecodeError:
                    corrupt += 1
                    continue
                if rec.get("worm_prev_hash") != prev:
                    chain_ok = False
                body = {k: v for k, v in rec.items() if k != "worm_hash"}
                if sha256_canonical(body) != rec.get("worm_hash"):
                    chain_ok = False
                prev = rec.get("worm_hash", prev)
                valid += 1
        return {"exists": True, "valid_lines": valid, "corrupt_lines": corrupt, "chain_ok": chain_ok}

    def reconstruct_proof_inventory(self) -> list[dict[str, Any]]:
        """Rebuild verified proof inventory strictly from immutable proof_objects/*.json (ignoring .tmp)."""
        rebuilt = []
        if not self.proof_objects_dir.is_dir():
            return rebuilt
        for p in sorted(self.proof_objects_dir.glob("*.json")):
            res = self.replay_proof_object(p)
            if res.get("valid"):
                rebuilt.append({"proof_id": res["proof_id"], "proof_kind": res.get("proof_kind"), "valid": True})
        return rebuilt
