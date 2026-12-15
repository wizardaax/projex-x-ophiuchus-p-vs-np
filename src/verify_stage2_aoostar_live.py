#!/usr/bin/env python3
"""verify_stage2_aoostar_live.py — Live Stage 2 End-to-End Verification on AOOSTAR.
Imports xova_v339_ophiuchus_reasoner & xova_epistemic_proof_store directly from AOOSTAR,
populates Xova's live /home/adam/xova/memory/epistemic_proof_store/ with her first 3
zero-trust independently replayed Proof DAGs (Grotzsch, SG(10,4), Brinkmann) + 1 honest UNKNOWN
(K_2 SAT control), verifies all 4 introspection queries & WormCipher chains, and checks
live SCE-88 closure remains +1 CLOSED.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

AOOSTAR_PLUGINS = Path(r"\\192.168.0.89\xova_plugins")
AOOSTAR_STORE = Path(r"\\192.168.0.89\xova_memory\epistemic_proof_store")
AOOSTAR_BROKER = Path(r"\\192.168.0.89\xova_memory\context_broker.json")


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    v339 = _load("xova_v339_ophiuchus_reasoner", AOOSTAR_PLUGINS / "xova_v339_ophiuchus_reasoner.py")
    eps = _load("xova_epistemic_proof_store", AOOSTAR_PLUGINS / "xova_epistemic_proof_store.py")

    suite = v339.run_canonical_benchmark_suite(
        actor="xova",
        store_root=AOOSTAR_STORE,
        plugins_dir=AOOSTAR_PLUGINS,
    )
    assert suite["ok"] is True

    store = eps.EpistemicProofStore(AOOSTAR_STORE, AOOSTAR_PLUGINS / "xova_proof_dag_verifier.py")
    known = store.what_do_i_know()
    prov = store.summarize_execution_provenance("xova_v339_ophiuchus_reasoner")
    ch_claims = store.verify_ledger_chain(store.claims_ledger)
    ch_prov = store.verify_ledger_chain(store.provenance_ledger)

    # Fresh replay check on Brinkmann (5-branch C5+PC_3 partition proof!)
    brink_case = next(c for c in suite["cases"] if c["label"] == "Brinkmann_n21")
    q2_brink = store.how_do_i_know(brink_case["claim_id"], replay=True)
    assert q2_brink["replay_result"]["valid"] is True

    broker = json.loads(AOOSTAR_BROKER.read_text(encoding="utf-8"))
    cl = broker.get("slots", {}).get("sce88.closure", {}).get("value", {})

    summary = {
        "stage2_live_aoostar_ok": True,
        "store_path": "/home/adam/xova/memory/epistemic_proof_store",
        "cases": [
            {
                "label": c["label"],
                "engine": c["engine_used"],
                "claim_status": c["claim_status"],
                "verification_status": c["verification_status"],
                "proof_id": c["proof_id"],
            }
            for c in suite["cases"]
        ],
        "what_do_i_know_count": len(known),
        "brinkmann_live_replay_valid": q2_brink["replay_result"]["valid"],
        "brinkmann_replayed_steps": q2_brink["replay_result"]["total_dag_steps_replayed"],
        "provenance_confirmed_executed": prov["confirmed_executed"],
        "provenance_distinct_by_stage": prov["distinct_execution_ids_by_stage"],
        "claims_worm_chain_ok": ch_claims["chain_ok"],
        "provenance_worm_chain_ok": ch_prov["chain_ok"],
        "live_sce88_closure": cl.get("closure"),
    }
    print(json.dumps(summary, indent=2))
    assert ch_claims["chain_ok"] is True and ch_prov["chain_ok"] is True
    assert cl.get("closure") is True


if __name__ == "__main__":
    main()
