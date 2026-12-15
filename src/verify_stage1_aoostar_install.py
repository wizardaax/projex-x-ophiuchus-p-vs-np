#!/usr/bin/env python3
"""verify_stage1_aoostar_install.py — Post-install smoke verification of Stage 1 on AOOSTAR.
Loads the installed AOOSTAR modules directly via Samba, replays Grotzsch PC_3 inside an isolated
tempdir (zero live memory mutation), and checks live SCE-88 closure remains +1 CLOSED.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

AOOSTAR_PLUGINS = Path(r"\\192.168.0.89\xova_plugins")
AOOSTAR_BROKER = Path(r"\\192.168.0.89\xova_memory\context_broker.json")
GROTZ_PROOF_DIR = Path(r"D:\projex-x-ophiuchus-p-vs-np\proof_store\objects")


def main() -> None:
    store_path = AOOSTAR_PLUGINS / "xova_epistemic_proof_store.py"
    verifier_path = AOOSTAR_PLUGINS / "xova_proof_dag_verifier.py"
    assert store_path.is_file() and verifier_path.is_file(), "Installed AOOSTAR Stage 1 files missing!"

    spec = importlib.util.spec_from_file_location("xova_epistemic_proof_store", str(store_path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    grotz_obj = None
    for p in sorted(GROTZ_PROOF_DIR.glob("*.json")):
        o = json.loads(p.read_text(encoding="utf-8"))
        if o.get("canonical_input", {}).get("label") == "Grotzsch_n11":
            grotz_obj = o
            break
    assert grotz_obj is not None

    with tempfile.TemporaryDirectory() as td:
        store = mod.EpistemicProofStore(td, verifier_path)
        store.store_proof_object(grotz_obj)
        rec = store.record_claim(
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
            scope_assumptions={"field": "GF(3)", "max_deg": 3},
        )
        q2 = store.how_do_i_know(rec["claim_id"], replay=True)
        assert q2["replay_result"]["valid"] is True
        assert q2["replay_result"]["verification_status"] == "VALID_REFUTATION"

    broker = json.loads(AOOSTAR_BROKER.read_text(encoding="utf-8"))
    cl = broker.get("slots", {}).get("sce88.closure", {}).get("value", {})
    print(json.dumps({
        "aoostar_stage1_smoke_ok": True,
        "replayed_steps": q2["replay_result"]["total_dag_steps_replayed"],
        "verification_status": q2["replay_result"]["verification_status"],
        "live_sce88_closure": cl.get("closure"),
        "live_sce88_coherence": cl.get("coherence"),
    }, indent=2))
    assert cl.get("closure") is True, "Live SCE-88 closure is not True!"


if __name__ == "__main__":
    main()
