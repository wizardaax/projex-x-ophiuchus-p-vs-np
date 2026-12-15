#!/usr/bin/env python3
"""
test_stage1_epistemic_store.py — Comprehensive 12-Test Offline Verification Suite for Stage 1 (v1.3)
====================================================================================================
Includes ALL T01–T10 PLUS GPT's two new evidence-semantic challenge suites:
  T11 — Completed UNKNOWN & INFERRED knowledge preservation (monotonic verified knowledge,
        conflicting genuinely verified evidence preserves BOTH without silent overwrite,
        explicit invalidation works ONLY with sanctioned reason + evidence_ref).
  T12 — Observation relevance & domain firewall:
        * Genuine temp=22 sensor attached to Grotzsch 3-colourability -> REJECTED
        * Correct observation, wrong subject -> REJECTED
        * Correct observation, wrong predicate -> REJECTED
        * Correct observation, wrong environment/scope -> REJECTED
        * Unclassified observation stored cleanly, cannot promote OBSERVED -> REJECTED
        * Genuine mathematical proof attached to unrelated proposition_kind -> REJECTED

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
            measurement={"actor": actor, "seq": i, "ok": True},
            scope={"env": "concurrent_test"},
            verification_method="direct_read",
            observation_type="SYSTEM_TELEMETRY",
            subject_id=f"{actor}_node_{i}",
            predicate="heartbeat_ok",
        )
        rec = store.record_claim(
            claim_statement=f"Concurrent observation {actor} #{i}",
            input_sha256=ev["content_sha256"],
            proposition_kind="SYSTEM_OBSERVATION",
            claim_subject_id=f"{actor}_node_{i}",
            claim_predicate="heartbeat_ok",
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
    results: dict[str, Any] = {"schema_version": "stage1-offline-test-results-1.3", "tests": {}}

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

        grotz_obj = None
        for p in sorted(PROOF_OBJECTS_DIR.glob("*.json")):
            obj = json.loads(p.read_text(encoding="utf-8"))
            if obj.get("canonical_input", {}).get("label") == "Grotzsch_n11":
                grotz_obj = obj
                break
        assert grotz_obj is not None
        store.store_proof_object(grotz_obj)
        st_dup = store.store_proof_object(grotz_obj)

        # T02: Epistemic separation & deduplication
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
        t2_ok = timeout_rejected and st_dup["deduplicated"] and rec_verified["verification_status"] == "VALID_REFUTATION"
        results["tests"]["02_epistemic_separation_and_dedup"] = {"passed": t2_ok}
        print(f"[T02 EPISTEMIC SEPARATION & DEDUP] PASS={t2_ok}")

        # T03: Four questions & fresh-subprocess zero-trust proof replay
        q1 = store.what_do_i_know("Grotzsch")
        q2 = store.how_do_i_know(rec_verified["claim_id"], replay=True)
        q3 = store.what_contradicts(rec_verified["claim_id"])
        q4 = store.what_would_change(rec_verified["claim_id"])
        t3_ok = len(q1) == 1 and q2["replay_result"]["valid"] and len(q3["negative_evidence_ids"]) == 1 and len(q4["counterfactually_necessary_axiom_ids"]) == 20
        results["tests"]["03_four_questions_proof_dag_replay"] = {"passed": t3_ok}
        print(f"[T03 FOUR QUESTIONS & ZERO-TRUST PROOF REPLAY] PASS={t3_ok}")

        # T04: Structured observation-backed claim + Hidden-Zero active conflict
        obs_pos = store.store_observation_evidence(
            source_identity="aoostar_closure_sensor",
            measurement={"closure": True},
            scope={"host": "aoostar"},
            verification_method="direct_json_read",
            observation_type="SYSTEM_TELEMETRY",
            subject_id="sce88_closure",
            predicate="closure_active",
        )
        obs_neg = store.store_observation_evidence(
            source_identity="aoostar_stale_watcher",
            measurement={"closure": False, "stale": "ue5"},
            scope={"host": "aoostar"},
            verification_method="age_check",
            observation_type="SYSTEM_TELEMETRY",
            subject_id="sce88_closure",
            predicate="closure_active",
        )
        rec_obs = store.record_claim(
            claim_statement="SCE-88 closure is active on aoostar",
            input_sha256=obs_pos["content_sha256"],
            proposition_kind="SYSTEM_OBSERVATION",
            claim_subject_id="sce88_closure",
            claim_predicate="closure_active",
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
            and all(o["integrity_ok"] for o in q2_obs["observations"])
            and q3_obs["hidden_zero_active_conflict"] is True
            and q3_obs["hidden_zero_summary"] == {"P": 1, "N": 1, "D": 0, "S": 2}
        )
        results["tests"]["04_structured_observation_and_hidden_zero"] = {"passed": t4_ok}
        print(f"[T04 STRUCTURED OBSERVATION & HIDDEN-ZERO] PASS={t4_ok}")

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

        # T08: Cross-Claim Proof Substitution
        cs = EpistemicProofStore(troot / "challenge_store", VERIFIER_SCRIPT)
        cs.store_proof_object(grotz_obj)
        k2_input = {"label": "K2_trivial", "n": 2, "edges": [[0, 1]], "original_vertex_ids": [0, 1]}
        k2_hash = sha256_canonical(k2_input)
        t8_ok = expect_raises_value_error(lambda: cs.record_claim(
            claim_statement="K2 is 3-colourable",
            input_sha256=k2_hash,
            canonical_input=k2_input,
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="REFUTED",
            evidence_origin="INDEPENDENTLY_VERIFIED",
            execution_status="COMPLETED",
            decision_trit=-1,
            actor="xova",
            proof_id=grotz_obj["proof_id"],
        )) and len(cs.what_do_i_know("K2")) == 0
        results["tests"]["08_cross_claim_proof_substitution_rejected"] = {"passed": t8_ok}
        print(f"[T08 CROSS-CLAIM PROOF SUBSTITUTION REJECTED] PASS={t8_ok}")

        # T09: Unsupported PROVEN / REFUTED / OBSERVED promotion rejected
        t9_ok = all([
            expect_raises_value_error(lambda: cs.record_claim("Unsupported proven", "b" * 64, "PROVEN", "DERIVED", "COMPLETED", 1, "xova")),
            expect_raises_value_error(lambda: cs.record_claim("Wrong polarity", grotz_obj["input_sha256"], "PROVEN", "INDEPENDENTLY_VERIFIED", "COMPLETED", 1, "xova", proposition_kind="GRAPH_3COLOURABLE", proof_id=grotz_obj["proof_id"])),
            expect_raises_value_error(lambda: cs.record_claim("Fabricated pid", grotz_obj["input_sha256"], "REFUTED", "INDEPENDENTLY_VERIFIED", "COMPLETED", -1, "xova", proposition_kind="GRAPH_3COLOURABLE", proof_id="f" * 64)),
            expect_raises_value_error(lambda: cs.record_claim("Scope mismatch", grotz_obj["input_sha256"], "REFUTED", "INDEPENDENTLY_VERIFIED", "COMPLETED", -1, "xova", proposition_kind="GRAPH_3COLOURABLE", proof_id=grotz_obj["proof_id"], scope_assumptions={"field": "GF(2)"})),
            expect_raises_value_error(lambda: cs.record_claim("Empty observed", "c" * 64, "OBSERVED", "LOCALLY_OBSERVED", "COMPLETED", 1, "xova", proposition_kind="SENSOR_OBSERVATION", positive_evidence_ids=[])),
        ])
        results["tests"]["09_unsupported_promotion_all_rejected"] = {"passed": t9_ok}
        print(f"[T09 UNSUPPORTED PROMOTION ALL 5 REJECTED] PASS={t9_ok}")

        # T10: Interrupted decision clobbering prevented (TIMEOUT, MEM_CAP, ERROR)
        orig = cs.record_claim(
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
        for exec_st in ("TIMEOUT", "MEM_CAP", "ERROR"):
            cs.record_claim(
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
            )
        re10 = cs._load_latest_claims()[orig["claim_id"]]
        t10_ok = (re10["claim_status"] == "REFUTED" and re10["decision_trit"] == -1 and re10["evidence_origin"] == "INDEPENDENTLY_VERIFIED" and re10["proof_support_axiom_ids"] == [1])
        results["tests"]["10_interrupted_decision_clobbering_prevented"] = {"passed": t10_ok}
        print(f"[T10 INTERRUPTED DECISION CLOBBERING PREVENTED] PASS={t10_ok}")

        # ------------------------------------------------------------------
        # T11 (GPT CHALLENGE): Completed UNKNOWN & INFERRED after verified conclusion
        #                      + conflicting genuinely verified evidence + explicit invalidation
        # ------------------------------------------------------------------
        after_unknown = cs.record_claim(
            claim_statement="Grotzsch graph (n=11) is 3-colourable",
            input_sha256=grotz_obj["input_sha256"],
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="UNKNOWN",
            evidence_origin="DERIVED",
            execution_status="COMPLETED_FIXED_POINT",
            decision_trit=0,
            actor="jarvis",
            proof_id=None,
            scope_assumptions={"field": "GF(3)", "max_deg": 3},
        )
        after_inferred = cs.record_claim(
            claim_statement="Grotzsch graph (n=11) is 3-colourable",
            input_sha256=grotz_obj["input_sha256"],
            proposition_kind="GRAPH_3COLOURABLE",
            claim_status="INFERRED",
            evidence_origin="DERIVED",
            execution_status="COMPLETED",
            decision_trit=0,
            actor="jarvis",
            proof_id=None,
            scope_assumptions={"field": "GF(3)", "max_deg": 3},
        )
        known_after = cs.what_do_i_know("Grotzsch")
        # Conflicting genuinely verified observation evidence preserves BOTH historical IDs!
        ev_a = cs.store_observation_evidence("sensor_A", {"temp": 22}, {"host": "sim"}, "direct", "SENSOR_READING", "room_1", "temp_c")
        ev_b = cs.store_observation_evidence("sensor_B", {"temp": 35}, {"host": "sim"}, "direct", "SENSOR_READING", "room_1", "temp_c")
        c_a = cs.record_claim("Room 1 temp is 22C", ev_a["content_sha256"], "OBSERVED", "LOCALLY_OBSERVED", "COMPLETED", 1, "xova", proposition_kind="SENSOR_OBSERVATION", claim_subject_id="room_1", claim_predicate="temp_c", positive_evidence_ids=[ev_a["evidence_id"]], scope_assumptions={"host": "sim"})
        c_ab = cs.record_claim("Room 1 temp is 22C", ev_a["content_sha256"], "OBSERVED", "LOCALLY_OBSERVED", "COMPLETED", 0, "jarvis", proposition_kind="SENSOR_OBSERVATION", claim_subject_id="room_1", claim_predicate="temp_c", negative_evidence_ids=[ev_b["evidence_id"]], scope_assumptions={"host": "sim"})
        hz_ab = cs.what_contradicts(c_a["claim_id"])
        # Explicit invalidation removes from what_do_i_know() cleanly while keeping history!
        cs.invalidate_claim(c_a["claim_id"], "VERIFIED_COUNTEREVIDENCE", ev_b["evidence_id"], "xova")
        t11_ok = (
            after_unknown["claim_status"] == "REFUTED"
            and after_unknown["preserved_prior_verified_conclusion"] is True
            and after_inferred["claim_status"] == "REFUTED"
            and after_inferred["preserved_prior_verified_conclusion"] is True
            and len(known_after) == 1
            and hz_ab["hidden_zero_active_conflict"] is True
            and hz_ab["hidden_zero_summary"] == {"P": 1, "N": 1, "D": 0, "S": 2}
            and len(cs.what_do_i_know("Room 1")) == 0
        )
        results["tests"]["11_completed_unknown_inferred_and_conflict_persistence"] = {
            "passed": t11_ok,
            "unknown_preserved_refuted": after_unknown["claim_status"] == "REFUTED",
            "inferred_preserved_refuted": after_inferred["claim_status"] == "REFUTED",
            "conflicting_evidence_both_retained": hz_ab["hidden_zero_summary"] == {"P": 1, "N": 1, "D": 0, "S": 2},
            "explicit_invalidation_worked": len(cs.what_do_i_know("Room 1")) == 0,
        }
        print(f"[T11 COMPLETED UNKNOWN/INFERRED PRESERVATION & CONFLICT RETENTION] PASS={t11_ok}")

        # ------------------------------------------------------------------
        # T12 (GPT CHALLENGE): Observation Relevance & Domain Firewall (6 sub-cases!)
        # ------------------------------------------------------------------
        temp_obs = cs.store_observation_evidence("temperature", {"temp": 22}, {"host": "sim"}, "sensor_read", "SENSOR_READING", "sim_thermometer", "temperature_c")
        unclass_obs = cs.store_observation_evidence("raw_log", {"raw": "hello"}, {"host": "sim"}, "raw_read", "UNCLASSIFIED")

        t12_temp_on_grotzsch = expect_raises_value_error(lambda: cs.record_claim(
            "Grotzsch is 3-colourable", grotz_obj["input_sha256"], "OBSERVED", "LOCALLY_OBSERVED", "COMPLETED", 1, "xova",
            proposition_kind="GRAPH_3COLOURABLE", claim_subject_id="sim_thermometer", claim_predicate="temperature_c",
            positive_evidence_ids=[temp_obs["evidence_id"]], scope_assumptions={"host": "sim"},
        ))
        t12_wrong_subject = expect_raises_value_error(lambda: cs.record_claim(
            "CPU temp is 22C", temp_obs["content_sha256"], "OBSERVED", "LOCALLY_OBSERVED", "COMPLETED", 1, "xova",
            proposition_kind="SENSOR_OBSERVATION", claim_subject_id="cpu_package", claim_predicate="temperature_c",
            positive_evidence_ids=[temp_obs["evidence_id"]], scope_assumptions={"host": "sim"},
        ))
        t12_wrong_predicate = expect_raises_value_error(lambda: cs.record_claim(
            "Sim humidity is 22%", temp_obs["content_sha256"], "OBSERVED", "LOCALLY_OBSERVED", "COMPLETED", 1, "xova",
            proposition_kind="SENSOR_OBSERVATION", claim_subject_id="sim_thermometer", claim_predicate="humidity_pct",
            positive_evidence_ids=[temp_obs["evidence_id"]], scope_assumptions={"host": "sim"},
        ))
        t12_wrong_env = expect_raises_value_error(lambda: cs.record_claim(
            "Prod temp is 22C", temp_obs["content_sha256"], "OBSERVED", "LOCALLY_OBSERVED", "COMPLETED", 1, "xova",
            proposition_kind="SENSOR_OBSERVATION", claim_subject_id="sim_thermometer", claim_predicate="temperature_c",
            positive_evidence_ids=[temp_obs["evidence_id"]], scope_assumptions={"host": "aoostar_prod"},
        ))
        t12_unclassified_blocked = expect_raises_value_error(lambda: cs.record_claim(
            "Unclassified observation claim", unclass_obs["content_sha256"], "OBSERVED", "LOCALLY_OBSERVED", "COMPLETED", 1, "xova",
            proposition_kind="SENSOR_OBSERVATION", claim_subject_id="raw", claim_predicate="log",
            positive_evidence_ids=[unclass_obs["evidence_id"]], scope_assumptions={"host": "sim"},
        ))
        t12_proof_unrelated_prop = expect_raises_value_error(lambda: cs.record_claim(
            "Room temperature is not 22C", grotz_obj["input_sha256"], "REFUTED", "INDEPENDENTLY_VERIFIED", "COMPLETED", -1, "xova",
            proposition_kind="SENSOR_OBSERVATION", proof_id=grotz_obj["proof_id"],
        ))
        t12_ok = all([
            t12_temp_on_grotzsch,
            t12_wrong_subject,
            t12_wrong_predicate,
            t12_wrong_env,
            t12_unclassified_blocked,
            t12_proof_unrelated_prop,
        ])
        results["tests"]["12_observation_relevance_and_domain_firewall"] = {
            "passed": t12_ok,
            "temp_on_grotzsch_rejected": t12_temp_on_grotzsch,
            "wrong_subject_rejected": t12_wrong_subject,
            "wrong_predicate_rejected": t12_wrong_predicate,
            "wrong_environment_rejected": t12_wrong_env,
            "unclassified_promotion_rejected": t12_unclassified_blocked,
            "proof_on_unrelated_proposition_rejected": t12_proof_unrelated_prop,
        }
        print(f"[T12 OBSERVATION RELEVANCE & DOMAIN FIREWALL (6/6)] PASS={t12_ok}")

    all_passed = all(v["passed"] for v in results["tests"].values())
    results["all_passed"] = all_passed
    results["total_tests"] = len(results["tests"])
    results["elapsed_s"] = round(time.perf_counter() - t0, 4)

    out_path = REPO_ROOT / "STAGE1_OFFLINE_TEST_RESULTS.json"
    out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"[STAGE 1 OFFLINE SUITE v1.3] all_passed={all_passed} ({results['total_tests']}/12) elapsed={results['elapsed_s']}s")
    assert all_passed, "Stage 1 offline test suite failed!"


if __name__ == "__main__":
    main()
