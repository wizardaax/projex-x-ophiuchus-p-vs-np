#!/usr/bin/env python3
"""
xova_epistemic_proof_store.py — Stage 1 Add-Only Epistemic & Proof DAG Store (v1.3, Offline Candidate)
======================================================================================================
Separates all four epistemic properties cleanly:
  1. Authenticity (content-addressed SHA-256 object integrity)
  2. Relevance    (structured observation subject/predicate/scope + mathematical domain firewall — T12)
  3. Validity     (standalone zero-trust verify_proof_dag.py replay + canonical input/scope/polarity — T08/T09)
  4. Persistence  (immutable verified snapshots: TIMEOUT/MEM_CAP/ERROR/UNKNOWN/INFERRED NEVER erase an
                   established verified conclusion; logged separately in execution_attempts.jsonl — T10/T11)

Constitutional & Architectural Boundaries:
  - 100% Python 3.10+ stdlib only, ZERO LLM calls (DEC-12), ZERO import-time side effects!
  - AEON remains Xova's coherence engine; Ophiuchus handles formal deduction & proof verification;
    SCE-88 retains decision authority (epistemic storage alone NEVER modifies live decisions).
  - Concurrent Xova + Jarvis write safety via cross-platform file locking + atomic .tmp replace
    + fsynced WormCipher SHA-256 hash chains. NEVER unlinks persistent ledgers.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

if os.name == "nt":
    import msvcrt
else:
    import fcntl

STORE_SCHEMA_VERSION = "xova-epistemic-proof-store-1.3"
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
INCONCLUSIVE_CLAIM_STATUSES = frozenset({"UNKNOWN", "INFERRED"})

VALID_OBSERVATION_TYPES = frozenset({"SENSOR_READING", "SYSTEM_TELEMETRY", "DIRECT_FILE_CHECK", "UNCLASSIFIED"})
MATHEMATICAL_PROPOSITION_KINDS = frozenset({"GRAPH_3COLOURABLE", "SAT_CNF", "F3_LINEAR_SYSTEM"})
EMPIRICAL_PROPOSITION_KINDS = frozenset({"SENSOR_OBSERVATION", "SYSTEM_OBSERVATION"})

REFUTATION_PROOF_KINDS = {
    "GRAPH_3COLOURABLE": frozenset({"DYNAMIC_PC_GF3", "GLOBAL_C4_GF2_PARITY"}),
}
VALID_INVALIDATION_REASONS = frozenset({
    "VERIFIED_COUNTEREVIDENCE",
    "ASSUMPTIONS_CHANGED",
    "PRIOR_EVIDENCE_VERIFICATION_FAILED",
})


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(obj)).hexdigest()


def compute_claim_id(
    claim_statement: str,
    input_sha256: str,
    scope_assumptions: dict[str, Any],
    proposition_kind: str = "GENERAL",
) -> str:
    return sha256_canonical({
        "claim_statement": claim_statement,
        "input_sha256": input_sha256,
        "scope_assumptions": scope_assumptions,
        "proposition_kind": proposition_kind,
    })


@contextmanager
def _interprocess_lock(lock_path: Path, timeout_s: float = 10.0) -> Iterator[None]:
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
    """Append-only, content-addressed epistemic claim, observation, proof-DAG,
    execution-attempt, and provenance store. Zero side effects on init or import."""

    def __init__(self, store_root: Path | str, verifier_script: Path | str) -> None:
        self.root = Path(store_root)
        self.verifier_script = Path(verifier_script)
        self.proof_objects_dir = self.root / "proof_objects"
        self.obs_objects_dir = self.root / "observation_objects"
        self.claims_ledger = self.root / "epistemic_claims.jsonl"
        self.attempts_ledger = self.root / "execution_attempts.jsonl"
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
    # Standalone Zero-Trust Proof Replay & Structured Observation Checks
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

    def _verify_observation_object(self, ev_id: str) -> tuple[bool, dict[str, Any]]:
        """Authenticity check ONLY (does NOT establish relevance — checked separately in T12!)."""
        o_path = self.obs_objects_dir / f"{ev_id}.json"
        if not o_path.is_file():
            return False, {"evidence_id": ev_id, "integrity_ok": False, "reason": "observation object missing"}
        try:
            obj = json.loads(o_path.read_text(encoding="utf-8"))
            body = {k: v for k, v in obj.items() if k != "evidence_id"}
            id_ok = (sha256_canonical(body) == ev_id)
            content_ok = (sha256_canonical(obj.get("measurement")) == obj.get("content_sha256"))
            ok = id_ok and content_ok
            return ok, {
                "evidence_id": ev_id,
                "observation_type": obj.get("observation_type"),
                "subject_id": obj.get("subject_id"),
                "predicate": obj.get("predicate"),
                "source_identity": obj.get("source_identity"),
                "observed_ts": obj.get("observed_ts"),
                "verification_method": obj.get("verification_method"),
                "scope": obj.get("scope"),
                "integrity_ok": ok,
            }
        except Exception as exc:
            return False, {"evidence_id": ev_id, "integrity_ok": False, "reason": str(exc)}

    def _verify_observation_relevance(
        self,
        obs_info: dict[str, Any],
        proposition_kind: str,
        claim_subject_id: str | None,
        claim_predicate: str | None,
        scope_assumptions: dict[str, Any],
    ) -> None:
        """T12 Relevance Gate: strictly separates object authenticity from evidential relevance."""
        if proposition_kind in MATHEMATICAL_PROPOSITION_KINDS:
            raise ValueError(
                f"OBSERVATION_RELEVANCE_FAILURE: mathematical proposition {proposition_kind!r} "
                "cannot be verified by empirical sensor/system observations"
            )
        if proposition_kind not in EMPIRICAL_PROPOSITION_KINDS:
            raise ValueError(
                f"OBSERVATION_RELEVANCE_FAILURE: OBSERVED claims require empirical proposition_kind "
                f"in {sorted(EMPIRICAL_PROPOSITION_KINDS)}, got {proposition_kind!r}"
            )
        if obs_info.get("observation_type") == "UNCLASSIFIED":
            raise ValueError(
                "OBSERVATION_RELEVANCE_FAILURE: UNCLASSIFIED observation can be stored for logging "
                "but cannot promote a claim to OBSERVED"
            )
        if not claim_subject_id or obs_info.get("subject_id") != claim_subject_id:
            raise ValueError(
                f"OBSERVATION_RELEVANCE_FAILURE: subject mismatch "
                f"(obs={obs_info.get('subject_id')!r} != claim={claim_subject_id!r})"
            )
        if not claim_predicate or obs_info.get("predicate") != claim_predicate:
            raise ValueError(
                f"OBSERVATION_RELEVANCE_FAILURE: predicate mismatch "
                f"(obs={obs_info.get('predicate')!r} != claim={claim_predicate!r})"
            )
        obs_scope = obs_info.get("scope") or {}
        if obs_scope != scope_assumptions:
            raise ValueError(
                f"OBSERVATION_RELEVANCE_FAILURE: environment/scope mismatch "
                f"(obs={obs_scope!r} != claim={scope_assumptions!r})"
            )

    def _verify_proof_binding_for_claim(
        self,
        proof_id: str | None,
        expected_input_sha256: str,
        canonical_input: dict[str, Any] | None,
        proposition_kind: str,
        requested_claim_status: str,
        scope_assumptions: dict[str, Any],
    ) -> dict[str, Any]:
        """T08 + T09 + T12 Mathematical Proof Binding Gate."""
        if not isinstance(proof_id, str) or len(proof_id) != 64 or any(c not in "0123456789abcdef" for c in proof_id):
            raise ValueError("PROVEN/REFUTED requires a valid 64-hex SHA-256 proof_id")
        p_path = self.proof_objects_dir / f"{proof_id}.json"
        if not p_path.is_file():
            raise ValueError(f"Proof object {proof_id} does not exist in proof_objects store")

        if requested_claim_status == "PROVEN":
            raise ValueError("PROVEN requires an independently verified witness/positive proof; refutation proofs cannot promote PROVEN")

        if proposition_kind not in REFUTATION_PROOF_KINDS:
            raise ValueError(f"PROPOSITION_MISMATCH: {proposition_kind!r} is not a supported refutable formal proposition")

        ag_path: Path | None = None
        tmp_ag: Path | None = None
        try:
            if canonical_input is not None:
                if sha256_canonical(canonical_input) != expected_input_sha256:
                    raise ValueError("Supplied canonical_input SHA-256 does not match input_sha256")
                with tempfile.NamedTemporaryFile("wb", suffix=".json", delete=False) as tf:
                    tf.write(canonical_json_bytes(canonical_input))
                    tmp_ag = Path(tf.name)
                ag_path = tmp_ag
            replay_res = self.replay_proof_object(p_path, against_graph_path=ag_path)
        finally:
            if tmp_ag is not None and tmp_ag.exists():
                tmp_ag.unlink()

        if not replay_res.get("valid") or replay_res.get("verification_status") != "VALID_REFUTATION":
            raise ValueError(f"Independent proof replay failed: {replay_res.get('verification_status')} ({replay_res.get('reason')})")

        if replay_res.get("input_sha256") != expected_input_sha256:
            raise ValueError(
                f"CROSS_CLAIM_PROOF_SUBSTITUTION: proof input {replay_res.get('input_sha256', '')[:16]} "
                f"!= claim input {expected_input_sha256[:16]}"
            )

        p_obj = json.loads(p_path.read_text(encoding="utf-8"))
        p_kind = p_obj.get("proof_kind")
        if p_kind not in REFUTATION_PROOF_KINDS[proposition_kind]:
            raise ValueError(f"Proof kind {p_kind!r} does not establish REFUTED for {proposition_kind!r}")
        if "field" in scope_assumptions and scope_assumptions["field"] != p_obj.get("field_rules", {}).get("field"):
            raise ValueError(f"Scope field mismatch: {scope_assumptions['field']!r}")
        if "max_deg" in scope_assumptions and p_kind == "DYNAMIC_PC_GF3":
            if scope_assumptions["max_deg"] != p_obj.get("payload", {}).get("max_deg"):
                raise ValueError("Scope max_deg mismatch with proof object")

        return replay_res

    # ------------------------------------------------------------------
    # Store Proof Object / Structured Observation Object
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
        measurement: Any,
        scope: dict[str, Any],
        verification_method: str,
        observation_type: str = "UNCLASSIFIED",
        subject_id: str | None = None,
        predicate: str | None = None,
        observed_ts: float | None = None,
    ) -> dict[str, Any]:
        """Store structured (or UNCLASSIFIED) observation evidence as an immutable object."""
        if observation_type not in VALID_OBSERVATION_TYPES:
            raise ValueError(f"Invalid observation_type {observation_type!r}")
        if observation_type != "UNCLASSIFIED" and (not subject_id or not predicate):
            raise ValueError("Classified observations require non-empty subject_id and predicate")
        ts = time.time() if observed_ts is None else float(observed_ts)
        content_sha = sha256_canonical(measurement)
        body = {
            "schema_version": "xova-observation-evidence-1.3",
            "observation_type": observation_type,
            "subject_id": subject_id,
            "predicate": predicate,
            "source_identity": source_identity,
            "observed_ts": ts,
            "content_sha256": content_sha,
            "scope": scope,
            "verification_method": verification_method,
            "measurement": measurement,
        }
        ev_id = sha256_canonical(body)
        obj = {"evidence_id": ev_id, **body}
        with _interprocess_lock(self.lock_file):
            info = self._write_immutable_object(self.obs_objects_dir, ev_id, obj)
        return {"evidence_id": ev_id, "content_sha256": content_sha, **info}

    # ------------------------------------------------------------------
    # Record Epistemic Claim (T08 + T09 + T10 + T11 + T12 Hardened!)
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
        decision_trit: int,
        actor: str,
        verification_status: str = "UNVERIFIED",  # IGNORED for promotion!
        proposition_kind: str = "GENERAL",
        claim_subject_id: str | None = None,
        claim_predicate: str | None = None,
        canonical_input: dict[str, Any] | None = None,
        positive_evidence_ids: list[str] | None = None,
        negative_evidence_ids: list[str] | None = None,
        proof_id: str | None = None,
        proof_support_axiom_ids: list[Any] | None = None,
        counterfactually_necessary_axiom_ids: list[Any] | None = None,
        scope_assumptions: dict[str, Any] | None = None,
        contradicts_claim_ids: list[str] | None = None,
        execution_id: str | None = None,
    ) -> dict[str, Any]:
        # 1. Strict enum validation
        if claim_status not in VALID_CLAIM_STATUSES:
            raise ValueError(f"Invalid claim_status {claim_status!r}")
        if evidence_origin not in VALID_EVIDENCE_ORIGINS:
            raise ValueError(f"Invalid evidence_origin {evidence_origin!r}")
        if execution_status not in VALID_EXECUTION_STATUSES:
            raise ValueError(f"Invalid execution_status {execution_status!r}")
        if verification_status not in VALID_VERIFICATION_STATUSES:
            raise ValueError(f"Invalid verification_status {verification_status!r}")
        if decision_trit not in (-1, 0, 1) or isinstance(decision_trit, bool):
            raise ValueError(f"decision_trit must be in {{-1, 0, +1}}, got {decision_trit!r}")

        scope = scope_assumptions or {}
        cid = compute_claim_id(claim_statement, input_sha256, scope, proposition_kind=proposition_kind)
        pos_ids = sorted(set(positive_evidence_ids or []))
        neg_ids = sorted(set(negative_evidence_ids or []))

        # 2. T10 & T11 Protection: interrupted execution OR inconclusive (UNKNOWN/INFERRED) update
        #    MUST NEVER overwrite an existing verified snapshot!
        is_interrupted = execution_status in INTERRUPTED_EXEC_STATUSES
        is_inconclusive = claim_status in INCONCLUSIVE_CLAIM_STATUSES
        if is_interrupted and claim_status in ("PROVEN", "REFUTED"):
            raise ValueError("Interrupted execution (TIMEOUT/MEM_CAP/ERROR) cannot establish PROVEN or REFUTED")

        if is_interrupted or is_inconclusive:
            with _interprocess_lock(self.lock_file):
                prev = self._latest_claim_record_unlocked(cid)
                has_verified_prior = (
                    prev is not None
                    and prev.get("claim_status") in VERIFIED_CLAIM_STATUSES
                    and not prev.get("invalidated", False)
                )
                attempt_body = {
                    "schema_version": "xova-exec-attempt-1.3",
                    "ts": time.time(),
                    "claim_id": cid,
                    "execution_id": execution_id or f"exe-attempt-{time.time_ns()}",
                    "actor": actor,
                    "execution_status": execution_status,
                    "attempted_claim_status": claim_status,
                    "attempted_decision_trit": decision_trit,
                    "attempted_evidence_origin": evidence_origin,
                    "prior_verified_snapshot_preserved": has_verified_prior,
                }
                attempt_rec = self._append_chained_jsonl(self.attempts_ledger, attempt_body)
                if has_verified_prior:
                    # Verified snapshot in epistemic_claims.jsonl stays 100% IMMUTABLE!
                    return {
                        **prev,
                        "last_attempt_id": attempt_rec["execution_id"],
                        "last_attempt_execution_status": execution_status,
                        "last_attempt_claim_status": claim_status,
                        "preserved_prior_verified_conclusion": True,
                    }
                # No verified prior exists -> record UNKNOWN/INFERRED cleanly in claims_ledger
                eff_status = "UNKNOWN" if is_interrupted else claim_status
                body = {
                    "schema_version": STORE_SCHEMA_VERSION,
                    "claim_id": cid,
                    "claim_statement": claim_statement,
                    "proposition_kind": proposition_kind,
                    "claim_subject_id": claim_subject_id,
                    "claim_predicate": claim_predicate,
                    "input_sha256": input_sha256,
                    "ts": time.time(),
                    "actor": actor,
                    "claim_status": eff_status,
                    "evidence_origin": evidence_origin,
                    "execution_status": execution_status,
                    "verification_status": "UNVERIFIED",
                    "decision_trit": 0 if is_interrupted else decision_trit,
                    "invalidated": False,
                    "hidden_zero": {
                        "P": 0, "N": 0, "D": 0, "S": 0,
                        "positive_evidence_ids": [], "negative_evidence_ids": [],
                    },
                    "proof_id": None,
                    "proof_support_axiom_ids": [],
                    "counterfactually_necessary_axiom_ids": [],
                    "contradicts_claim_ids": [],
                    "scope_assumptions": scope,
                }
                return self._append_chained_jsonl(self.claims_ledger, body)

        # 3. Zero-trust verification & relevance gates BEFORE promotion (T08 + T09 + T12!)
        if claim_status in ("PROVEN", "REFUTED"):
            replay_res = self._verify_proof_binding_for_claim(
                proof_id=proof_id,
                expected_input_sha256=input_sha256,
                canonical_input=canonical_input,
                proposition_kind=proposition_kind,
                requested_claim_status=claim_status,
                scope_assumptions=scope,
            )
            computed_verif_status = replay_res["verification_status"]
        elif claim_status == "OBSERVED":
            if not pos_ids and not neg_ids:
                raise ValueError("OBSERVED requires at least one authentic, relevant observation evidence ID")
            for ev_id in pos_ids:
                ok, info = self._verify_observation_object(ev_id)
                if not ok:
                    raise ValueError(f"OBSERVED positive evidence {ev_id} failed authenticity: {info.get('reason')}")
                self._verify_observation_relevance(info, proposition_kind, claim_subject_id, claim_predicate, scope)
            for ev_id in neg_ids:
                ok, info = self._verify_observation_object(ev_id)
                if not ok:
                    raise ValueError(f"OBSERVED negative evidence {ev_id} failed authenticity: {info.get('reason')}")
                self._verify_observation_relevance(info, proposition_kind, claim_subject_id, claim_predicate, scope)
            computed_verif_status = "OBSERVATION_VERIFIED"
        else:
            computed_verif_status = "UNVERIFIED"

        # 4. Append verified claim — preserving any prior verified evidence IDs (never silently overwrite history!)
        with _interprocess_lock(self.lock_file):
            prev = self._latest_claim_record_unlocked(cid)
            merged_pos = set(pos_ids)
            merged_neg = set(neg_ids)
            if prev is not None and prev.get("claim_status") in VERIFIED_CLAIM_STATUSES and not prev.get("invalidated", False):
                prev_hz = prev.get("hidden_zero") or {}
                merged_pos |= set(prev_hz.get("positive_evidence_ids") or [])
                merged_neg |= set(prev_hz.get("negative_evidence_ids") or [])
            final_pos = sorted(merged_pos)
            final_neg = sorted(merged_neg)
            P, N = len(final_pos), len(final_neg)

            body = {
                "schema_version": STORE_SCHEMA_VERSION,
                "claim_id": cid,
                "claim_statement": claim_statement,
                "proposition_kind": proposition_kind,
                "claim_subject_id": claim_subject_id,
                "claim_predicate": claim_predicate,
                "input_sha256": input_sha256,
                "ts": time.time(),
                "actor": actor,
                "claim_status": claim_status,
                "evidence_origin": evidence_origin,
                "execution_status": execution_status,
                "verification_status": computed_verif_status,
                "decision_trit": decision_trit,
                "invalidated": False,
                "hidden_zero": {
                    "P": P,
                    "N": N,
                    "D": P - N,
                    "S": P + N,
                    "positive_evidence_ids": final_pos,
                    "negative_evidence_ids": final_neg,
                },
                "proof_id": proof_id if claim_status in ("PROVEN", "REFUTED") else None,
                "proof_support_axiom_ids": list(proof_support_axiom_ids or []) if claim_status in ("PROVEN", "REFUTED") else [],
                "counterfactually_necessary_axiom_ids": list(counterfactually_necessary_axiom_ids or []) if claim_status in ("PROVEN", "REFUTED") else [],
                "contradicts_claim_ids": sorted(set(contradicts_claim_ids or [])),
                "scope_assumptions": scope,
            }
            return self._append_chained_jsonl(self.claims_ledger, body)

    def invalidate_claim(self, claim_id: str, reason: str, evidence_ref: str, actor: str) -> dict[str, Any]:
        """Explicitly invalidate a prior verified claim ONLY with a sanctioned reason & evidence_ref."""
        if reason not in VALID_INVALIDATION_REASONS:
            raise ValueError(f"Invalid invalidation reason {reason!r}")
        if not evidence_ref:
            raise ValueError("Explicit invalidation requires positive evidence_ref")
        with _interprocess_lock(self.lock_file):
            prev = self._latest_claim_record_unlocked(claim_id)
            if prev is None:
                raise ValueError(f"Claim {claim_id} not found")
            body = {
                **{k: v for k, v in prev.items() if k not in ("worm_prev_hash", "worm_hash")},
                "ts": time.time(),
                "actor": actor,
                "claim_status": "UNKNOWN",
                "verification_status": "UNVERIFIED",
                "invalidated": True,
                "invalidation_reason": reason,
                "invalidation_evidence_ref": evidence_ref,
            }
            return self._append_chained_jsonl(self.claims_ledger, body)

    # ------------------------------------------------------------------
    # Execution Provenance Lifecycle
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
    # Read-Only Four-Question Introspection API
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
        out = []
        for rec in self._load_latest_claims().values():
            if rec.get("invalidated", False):
                continue
            if rec.get("claim_status") not in VERIFIED_CLAIM_STATUSES:
                continue
            if rec.get("verification_status") not in ("VALID_REFUTATION", "VALID_WITNESS", "OBSERVATION_VERIFIED"):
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
        rec = self._load_latest_claims().get(claim_id)
        if rec is None:
            return {"found": False, "claim_id": claim_id}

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

        hz = rec.get("hidden_zero", {})
        obs_ids = sorted(set(hz.get("positive_evidence_ids", [])) | set(hz.get("negative_evidence_ids", [])))
        if obs_ids:
            verified_obs = [self._verify_observation_object(ev_id)[1] for ev_id in obs_ids]
            return {
                "found": True,
                "claim_id": claim_id,
                "claim_status": rec["claim_status"],
                "evidence_type": "OBSERVATION_EVIDENCE",
                "observations": verified_obs,
            }

        return {
            "found": True,
            "claim_id": claim_id,
            "claim_status": rec["claim_status"],
            "evidence_type": "NONE_UNVERIFIED",
            "verification_status": rec["verification_status"],
        }

    def what_contradicts(self, claim_id: str) -> dict[str, Any]:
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
    # Chain Integrity & Index Reconstruction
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
        rebuilt = []
        if not self.proof_objects_dir.is_dir():
            return rebuilt
        for p in sorted(self.proof_objects_dir.glob("*.json")):
            res = self.replay_proof_object(p)
            if res.get("valid"):
                rebuilt.append({"proof_id": res["proof_id"], "proof_kind": res.get("proof_kind"), "valid": True})
        return rebuilt
