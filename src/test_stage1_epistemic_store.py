#!/usr/bin/env python3
"""
test_stage1_epistemic_store.py — Comprehensive 10-Test Offline Verification Suite for Stage 1 (v1.2)
====================================================================================================
Includes ALL 7 original tests (T01–T07) PLUS all 3 GPT adversarial challenge tests:
  T08 — Cross-claim proof substitution (valid Grotzsch proof attached to 2-vertex K_2 -> REJECTED!)
  T09 — Unsupported PROVEN / REFUTED / OBSERVED promotion (fabricated proof_id, missing proof,
        wrong polarity, mismatched scope, caller verification flag ignored -> ALL REJECTED!)
  T10 — Interrupted decision clobbering (TIMEOUT, MEM_CAP, ERROR with reversed decision_trit=+1,
        evidence_origin=DERIVED, proof_support_axiom_ids=[2] -> verified snapshot 100% IMMUTABLE,
        interrupted attempts logged separately in execution_attempts.jsonl!)

ZERO production changes. ZERO AOOSTAR writes. Outputs STAGE1_OFFLINE_TEST_RESULTS.json.
"""
from __future__ import annotations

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

from xova_epistemic_proof_store import (
    EpistemicProofStore,
    sha256_canonical,
)

VERIFIER_SCRIPT = SRC_DIR / "verify_proof_dag.py"
PROOF_OBJECTS_DIR = REPO_ROOT / "proof_store" / "objects"


def run_concurrent_worker(store_root: str, actor: str, count: int) -> None:
    store = EpistemicProofStore(store_root, VERIFIER_SCRIPT)
    for i in range(count):
        ev = store.store_observation_evidence(
            source_identity=f"{actor}_sensor_{i}",
            observed_payload={"actor": actor, "seq": i, "ok": True},
            scope={"env": "concurrent_test"},
            verification_method="direct_read",
        )
        rec = store.record_claim(
            claim_statement=f"Concurrent observation {actor} #{i}",
            input_sha256=ev["content_sha256"],
            claim_status="OBSERVED",
            evidence_origin="LOCALLY_OBSERVED",
            execution_status="COMPLETED",
            decision_trit=1,
            actor=actor,
            positive_evidence_ids=[ev["evidence_id"]],
            scope_assumptions={"env": "concurrent_test"},
        )
        store.record_provenance_event(
            execution_id=f"exe-{actor}-{i}",
            stage="EXECUTED",
            actor=actor,
            target_module="concurrent_worker",
            evidence_ref=ev["evidence_id"],
            claim_id=rec["claim_id"],
        )


def expect_raises_value_error(fn) -> bool:
    try:
        fn()
        return False
    except ValueError:
        return True


def main() -> None:
    if len(sys.argv) == 5 and sys.argv[1] == "--worker":
        run_concurrent_worker(sys.argv[2], sys.argv[3], int(sys.argv[4]))
        return

    t0 = time.perf_counter()
    results: dict[str, Any] = {"schema_version": "stage1-offline-test-results-1.2", "tests": {}}

    with tempfile.TemporaryDirectory() as td:
        troot = Path(td)

        # T01: Zero import-time side effects
        empty_dir = troot / "import_check"
        empty_dir.mkdir()
        proc_imp = subprocess.run(
            [sys.executable, str(SRC_DIR / "xova_epistemic_proof_store.py")],
            cwd=str(empty_dir),
            capture_output=True,
            text=True,
            timeout=10,
        )
        t1_ok = (proc_imp.returncode == 0 and len(list(empty_dir.iterdir())) == 0)
        results["tests"]["01_zero_import_side_effects"] = {"passed": t1_ok}
        print(f"[T01 ZERO IMPORT SIDE EFFECTS] PASS={t1_ok}")

        store_dir = troot / "stage1_store"
        store = EpistemicProofStore(store_dir, VERIFIER_SCRIPT)

        # Load real Grotzsch PC_3 proof object from Stage 0 proof_store
        grotz_obj = None
        for p in sorted(PROOF_OBJECTS_DIR.glob("*.json")):
            obj = json.loads(p.read_text(encoding="utf-8"))
            if obj.get("canonical_input", {}).get("label") == "Grotzsch_n11":
                grotz_obj = obj
                break
        assert grotz_obj is not None
        store.store_proof_object(grotz_obj)
        st_dup = store.store_proof_object(grotz_obj)

        # T02: Epistemic separation (TIMEOUT rejected in claim_status) & deduplication
        timeout_rejected = expect_raises_value_error(lambda: store.record_claim(
            claim_statement="Bad timeout claim",
            input_sha256="a" * 64,
            claim_status="TIMEOUT",
            evidence_origin="DERIVED",
            execution_status="TIMEOUT",
            decision_trit=0,
            actor="xova",
        ))
        rec_verified = store.record_claim(
            claim_statement="Grotzsch graph (n=11) is 3-colourable",
            input_sha256=grotz_obj["input_sha256"],
            canonical_input=grotz_obj["canonical_input"],
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="REFUTED",
            evidence_origin="INDEPENDENTLY_VERIFIED",
            execution_status="COMPLETED",
            decision_trit=-1,
            actor="xova",
            negative_evidence_ids=[grotz_obj["proof_id"]],
            proof_id=grotz_obj["proof_id"],
            proof_support_axiom_ids=[1],
            counterfactually_necessary_axiom_ids=list(range(20)),
            scope_assumptions={"field": "GF(3)", "max_deg": 3},
        )
        t2_ok = (
            timeout_rejected
            and st_dup["deduplicated"] is True
            and rec_verified["verification_status"] == "VALID_REFUTATION"
        )
        results["tests"]["02_epistemic_separation_and_dedup"] = {"passed": t2_ok}
        print(f"[T02 EPISTEMIC SEPARATION & DEDUP] PASS={t2_ok}")

        # T03: Four questions & fresh-subprocess zero-trust proof replay
        q1 = store.what_do_i_know("Grotzsch")
        q2 = store.how_do_i_know(rec_verified["claim_id"], replay=True)
        q3 = store.what_contradicts(rec_verified["claim_id"])
        q4 = store.what_would_change(rec_verified["claim_id"])
        t3_ok = (
            len(q1) == 1
            and q2["evidence_type"] == "PROOF_DAG"
            and q2["replay_result"]["valid"] is True
            and len(q3["negative_evidence_ids"]) == 1
            and len(q4["counterfactually_necessary_axiom_ids"]) == 20
        )
        results["tests"]["03_four_questions_proof_dag_replay"] = {"passed": t3_ok}
        print(f"[T03 FOUR QUESTIONS & ZERO-TRUST PROOF REPLAY] PASS={t3_ok}")

        # T04: Observation-backed non-DAG claim + Hidden-Zero active conflict
        obs_pos = store.store_observation_evidence("aoostar_closure", {"closure": True}, {"host": "aoostar"}, "direct_json_read")
        obs_neg = store.store_observation_evidence("stale_alert", {"stale": "ue5"}, {"host": "aoostar"}, "age_check")
        rec_obs = store.record_claim(
            claim_statement="SCE-88 closure active with optional stale alert",
            input_sha256=obs_pos["content_sha256"],
            claim_status="OBSERVED",
            evidence_origin="LOCALLY_OBSERVED",
            execution_status="COMPLETED",
            decision_trit=1,
            actor="xova",
            positive_evidence_ids=[obs_pos["evidence_id"]],
            negative_evidence_ids=[obs_neg["evidence_id"]],
            scope_assumptions={"host": "aoostar"},
        )
        q2_obs = store.how_do_i_know(rec_obs["claim_id"], replay=True)
        q3_obs = store.what_contradicts(rec_obs["claim_id"])
        t4_ok = (
            q2_obs["evidence_type"] == "OBSERVATION_EVIDENCE"
            and q2_obs["observations"][0]["integrity_ok"] is True
            and q3_obs["hidden_zero_active_conflict"] is True
            and q3_obs["hidden_zero_summary"] == {"P": 1, "N": 1, "D": 0, "S": 2}
        )
        results["tests"]["04_observation_evidence_and_hidden_zero"] = {"passed": t4_ok}
        print(f"[T04 OBSERVATION EVIDENCE & HIDDEN-ZERO] PASS={t4_ok}")

        # T05: 430 repeated REFERENCED metadata != EXECUTED
        for i in range(430):
            store.record_provenance_event("cached-001", "REFERENCED", "xova" if i % 2 == 0 else "jarvis", "v337_holonomy", "hash_1")
        p_before = store.summarize_execution_provenance("v337_holonomy")
        store.record_provenance_event("exe-real-001", "EXECUTED", "xova", "v337_holonomy", "stdout_hash")
        p_after = store.summarize_execution_provenance("v337_holonomy")
        t5_ok = (p_before["confirmed_executed"] is False and p_after["confirmed_executed"] is True)
        results["tests"]["05_430_referenced_never_implies_executed"] = {"passed": t5_ok}
        print(f"[T05 430 REFERENCED != EXECUTED] PASS={t5_ok}")

        # T06: Concurrent Xova + Jarvis 2-subprocess write stress test
        conc_dir = troot / "concurrent_store"
        p_x = subprocess.Popen([sys.executable, str(Path(__file__)), "--worker", str(conc_dir), "xova", "20"])
        p_j = subprocess.Popen([sys.executable, str(Path(__file__)), "--worker", str(conc_dir), "jarvis", "20"])
        rc_x, rc_j = p_x.wait(timeout=30), p_j.wait(timeout=30)
        c_store = EpistemicProofStore(conc_dir, VERIFIER_SCRIPT)
        ch_c = c_store.verify_ledger_chain(c_store.claims_ledger)
        ch_p = c_store.verify_ledger_chain(c_store.provenance_ledger)
        t6_ok = (rc_x == 0 and rc_j == 0 and ch_c["valid_lines"] == 40 and ch_c["chain_ok"] and ch_p["valid_lines"] == 40 and ch_p["chain_ok"])
        results["tests"]["06_concurrent_xova_jarvis_writers"] = {"passed": t6_ok}
        print(f"[T06 CONCURRENT XOVA+JARVIS 40 WRITES] PASS={t6_ok}")

        # T07: Interrupted write (.tmp + truncated tail), restart & reconstruction
        (store.proof_objects_dir / "partial_crash.json.tmp").write_bytes(b'{"proof_id": "half')
        with store.claims_ledger.open("ab") as fh:
            fh.write(b'{"claim_id": "truncated_crash_line')
        restarted = EpistemicProofStore(store_dir, VERIFIER_SCRIPT)
        ch_crash = restarted.verify_ledger_chain(restarted.claims_ledger)
        rebuilt = restarted.reconstruct_proof_inventory()
        t7_ok = (ch_crash["corrupt_lines"] == 1 and ch_crash["chain_ok"] and len(rebuilt) == 1)
        results["tests"]["07_interrupted_write_restart_reconstruction"] = {"passed": t7_ok}
        print(f"[T07 INTERRUPTED WRITE, RESTART & RECONSTRUCTION] PASS={t7_ok}")

        # ------------------------------------------------------------------
        # T08 (GPT CHALLENGE): Cross-Claim Proof Substitution (Grotzsch proof -> K_2!)
        # ------------------------------------------------------------------
        clean_store = EpistemicProofStore(troot / "challenge_store", VERIFIER_SCRIPT)
        clean_store.store_proof_object(grotz_obj)
        k2_input = {"label": "K2_trivial", "n": 2, "edges": [[0, 1]], "original_vertex_ids": [0, 1]}
        k2_hash = sha256_canonical(k2_input)
        t8_with_graph = expect_raises_value_error(lambda: clean_store.record_claim(
            claim_statement="K2 (n=2, edges=[[0,1]]) is 3-colourable",
            input_sha256=k2_hash,
            canonical_input=k2_input,
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="REFUTED",
            evidence_origin="INDEPENDENTLY_VERIFIED",
            execution_status="COMPLETED",
            verification_status="VALID_REFUTATION",
            decision_trit=-1,
            actor="xova",
            proof_id=grotz_obj["proof_id"],
        ))
        t8_hash_only = expect_raises_value_error(lambda: clean_store.record_claim(
            claim_statement="K2 (n=2, edges=[[0,1]]) is 3-colourable",
            input_sha256=k2_hash,
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="REFUTED",
            evidence_origin="INDEPENDENTLY_VERIFIED",
            execution_status="COMPLETED",
            verification_status="VALID_REFUTATION",
            decision_trit=-1,
            actor="xova",
            proof_id=grotz_obj["proof_id"],
        ))
        t8_ok = t8_with_graph and t8_hash_only and len(clean_store.what_do_i_know("K2")) == 0
        results["tests"]["08_cross_claim_proof_substitution_rejected"] = {
            "passed": t8_ok,
            "rejected_with_against_graph": t8_with_graph,
            "rejected_on_input_hash_mismatch": t8_hash_only,
        }
        print(f"[T08 CROSS-CLAIM PROOF SUBSTITUTION REJECTED] PASS={t8_ok}")

        # ------------------------------------------------------------------
        # T09 (GPT CHALLENGE): Unsupported PROVEN / REFUTED / OBSERVED promotion rejected
        # ------------------------------------------------------------------
        t9_unverified_proven = expect_raises_value_error(lambda: clean_store.record_claim(
            claim_statement="Unsupported proven claim",
            input_sha256="b" * 64,
            claim_status="PROVEN",
            evidence_origin="DERIVED",
            execution_status="COMPLETED",
            verification_status="UNVERIFIED",
            decision_trit=1,
            actor="xova",
            proof_id=None,
        ))
        t9_wrong_polarity = expect_raises_value_error(lambda: clean_store.record_claim(
            claim_statement="Grotzsch is 3-colourable (wrong polarity PROVEN using refutation!)",
            input_sha256=grotz_obj["input_sha256"],
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="PROVEN",
            evidence_origin="INDEPENDENTLY_VERIFIED",
            execution_status="COMPLETED",
            decision_trit=1,
            actor="xova",
            proof_id=grotz_obj["proof_id"],
        ))
        t9_fabricated_pid = expect_raises_value_error(lambda: clean_store.record_claim(
            claim_statement="Fabricated proof ID",
            input_sha256=grotz_obj["input_sha256"],
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="REFUTED",
            evidence_origin="INDEPENDENTLY_VERIFIED",
            execution_status="COMPLETED",
            decision_trit=-1,
            actor="xova",
            proof_id="f" * 64,
        ))
        t9_scope_mismatch = expect_raises_value_error(lambda: clean_store.record_claim(
            claim_statement="Scope mismatch (GF(2) claimed on GF(3) proof)",
            input_sha256=grotz_obj["input_sha256"],
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="REFUTED",
            evidence_origin="INDEPENDENTLY_VERIFIED",
            execution_status="COMPLETED",
            decision_trit=-1,
            actor="xova",
            proof_id=grotz_obj["proof_id"],
            scope_assumptions={"field": "GF(2)"},
        ))
        t9_unsupported_observed = expect_raises_value_error(lambda: clean_store.record_claim(
            claim_statement="Unsupported OBSERVED with no evidence",
            input_sha256="c" * 64,
            claim_status="OBSERVED",
            evidence_origin="LOCALLY_OBSERVED",
            execution_status="COMPLETED",
            decision_trit=1,
            actor="xova",
            positive_evidence_ids=[],
        ))
        t9_ok = all([t9_unverified_proven, t9_wrong_polarity, t9_fabricated_pid, t9_scope_mismatch, t9_unsupported_observed])
        results["tests"]["09_unsupported_promotion_all_rejected"] = {
            "passed": t9_ok,
            "unverified_proven_rejected": t9_unverified_proven,
            "wrong_polarity_rejected": t9_wrong_polarity,
            "fabricated_proof_id_rejected": t9_fabricated_pid,
            "scope_mismatch_rejected": t9_scope_mismatch,
            "unsupported_observed_rejected": t9_unsupported_observed,
        }
        print(f"[T09 UNSUPPORTED PROMOTION ALL 5 VARIANTS REJECTED] PASS={t9_ok}")

        # ------------------------------------------------------------------
        # T10 (GPT CHALLENGE): Interrupted Decision Clobbering (TIMEOUT, MEM_CAP, ERROR)
        # ------------------------------------------------------------------
        orig = clean_store.record_claim(
            claim_statement="Grotzsch graph (n=11) is 3-colourable",
            input_sha256=grotz_obj["input_sha256"],
            canonical_input=grotz_obj["canonical_input"],
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="REFUTED",
            evidence_origin="INDEPENDENTLY_VERIFIED",
            execution_status="COMPLETED",
            decision_trit=-1,
            actor="xova",
            negative_evidence_ids=[grotz_obj["proof_id"]],
            proof_id=grotz_obj["proof_id"],
            proof_support_axiom_ids=[1],
            scope_assumptions={"field": "GF(3)", "max_deg": 3},
        )
        # Attempt TIMEOUT, MEM_CAP, ERROR with reversed decision_trit=+1, DERIVED, axioms=[2]!
        for exec_st in ("TIMEOUT", "MEM_CAP", "ERROR"):
            after = clean_store.record_claim(
                claim_statement="Grotzsch graph (n=11) is 3-colourable",
                input_sha256=grotz_obj["input_sha256"],
                proposition_kind="GRAPH_3COLOURABLE",
                claim_status="UNKNOWN",
                evidence_origin="DERIVED",
                execution_status=exec_st,
                decision_trit=+1,
                actor="jarvis",
                proof_support_axiom_ids=[2],
                scope_assumptions={"field": "GF(3)", "max_deg": 3},
                execution_id=f"exe-{exec_st.lower()}-001",
            )
            assert after["claim_status"] == "REFUTED"
            assert after["decision_trit"] == -1
            assert after["evidence_origin"] == "INDEPENDENTLY_VERIFIED"
            assert after["proof_support_axiom_ids"] == [1]

        # Re-read from disk to confirm stored snapshot is 100% untouched & 3 separate attempts logged!
        re_read = clean_store._load_latest_claims()[orig["claim_id"]]
        attempts_chain = clean_store.verify_ledger_chain(clean_store.attempts_ledger)
        t10_ok = (
            re_read["claim_status"] == "REFUTED"
            and re_read["decision_trit"] == -1
            and re_read["evidence_origin"] == "INDEPENDENTLY_VERIFIED"
            and re_read["proof_support_axiom_ids"] == [1]
            and attempts_chain["valid_lines"] == 3
            and attempts_chain["chain_ok"] is True
        )
        results["tests"]["10_interrupted_decision_clobbering_prevented"] = {
            "passed": t10_ok,
            "stored_claim_status": re_read["claim_status"],
            "stored_decision_trit": re_read["decision_trit"],
            "stored_evidence_origin": re_read["evidence_origin"],
            "stored_proof_support_axioms": re_read["proof_support_axiom_ids"],
            "separate_attempts_logged": attempts_chain["valid_lines"],
            "attempts_chain_ok": attempts_chain["chain_ok"],
        }
        print(f"[T10 INTERRUPTED DECISION CLOBBERING PREVENTED (TIMEOUT/MEM_CAP/ERROR)] PASS={t10_ok}")

    all_passed = all(v["passed"] for v in results["tests"].values())
    results["all_passed"] = all_passed
    results["total_tests"] = len(results["tests"])
    results["elapsed_s"] = round(time.perf_counter() - t0, 4)

    out_path = REPO_ROOT / "STAGE1_OFFLINE_TEST_RESULTS.json"
    out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"[STAGE 1 OFFLINE SUITE v1.2] all_passed={all_passed} ({results['total_tests']}/10) elapsed={results['elapsed_s']}s")
    assert all_passed, "Stage 1 offline test suite failed!"


if __name__ == "__main__":
    main()
