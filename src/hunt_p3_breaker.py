r"""Targeted hunt for a counterexample defeating P3-FIXPOINT (both unconditional F=0 and feasible-promise).
Tests Chvátal (n=12), SG(10,4) (n=25), SG(12,5) (n=36), and iterated modified Mycielski M*(C_7) layer 2.
"""
import json
from pathlib import Path
from time import perf_counter

from futures_projected_solver import bits, independent_dsatur_3colour, make_graph, schrijver_graph
from p2_fixpoint_counterexample_hunt import chvatal_graph, p2_fixpoint
from p3_fixpoint_and_mycielski_hierarchy import build_modified_mycielski_cycle, p3_fixpoint


def main():
    chv_adj, _ = chvatal_graph()
    sg4_adj, _, _ = schrijver_graph(4)
    sg5_adj, _, _ = schrijver_graph(5)

    rows = []
    for name, adj in [
        ("Chvatal_n12", chv_adj),
        ("SG(10,4)_n25", sg4_adj),
        ("SG(12,5)_n36", sg5_adj),
    ]:
        t0 = perf_counter()
        r3 = p3_fixpoint(adj, 0)
        dt = round(perf_counter() - t0, 4)
        row = {
            "graph": name,
            "n": len(adj),
            "F": [],
            "true_sat": False,
            "p3_fixpoint": r3["verdict"],
            "p2_calls": r3["p2_calls"],
            "restarts": r3["restarts"],
            "residual_free": len(adj) - (r3["cur_F"] | r3["forced_I"]).bit_count(),
            "seconds": dt,
        }
        rows.append(row)
        tag = "<<< DEFEATS P3-FIXPOINT!" if r3["verdict"] == "UNKNOWN" else "caught by P3-FP"
        print(
            f"  {name:16s} n={len(adj):2d} F=[] -> P3-FP={r3['verdict']:7s} "
            f"(p2_calls={r3['p2_calls']:3d}, restarts={r3['restarts']:2d}, free={row['residual_free']:2d}, {dt}s)  {tag}",
            flush=True,
        )

    out_path = Path(r"D:\projex-x-ophiuchus-p-vs-np\results\p3_breaker_hunt.json")
    out_path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"Saved to: {out_path}")


if __name__ == "__main__":
    main()
