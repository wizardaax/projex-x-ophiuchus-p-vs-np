r"""Quick check of C5 domain propagation on M*(C_9), SG(12,5), and SG(12,5)-{1} (GPT's 35v P3 breaker)."""
import json
from pathlib import Path
from futures_projected_solver import make_graph, schrijver_graph
from p3_fixpoint_and_mycielski_hierarchy import build_modified_mycielski_cycle
from c5_pentagon_propagation_lab import c5_anchored_test, enumerate_simple_c5

rows = []

# 1. M*(C_9) (n=18, F={0,1,8})
m9_adj, _, _, _, m9_Ff = build_modified_mycielski_cycle(9)
r_m9 = c5_anchored_test(m9_adj, include_cross_edges=True, F=m9_Ff, verify_cert=False)
rows.append({"graph": "M*(C_9)_n18_F018", "c5_count": r_m9["storage"]["c5_count"], "c5_verdict": r_m9["verdict"], "t": r_m9["timing_s"]["total"]})

# 2. SG(12,5) (n=36, F=[])
sg5_adj, _, _ = schrijver_graph(5)
r_sg5 = c5_anchored_test(sg5_adj, include_cross_edges=True, F=0, verify_cert=False)
rows.append({"graph": "SG(12,5)_n36_F0", "c5_count": r_sg5["storage"]["c5_count"], "c5_verdict": r_sg5["verdict"], "t": r_sg5["timing_s"]["total"]})

# 3. GPT's 35v P3 breaker: SG(12,5)-{1}, F={10,14,21,22}
V = [i for i in range(1 << 12) if i.bit_count() == 5 and not (i & ((i << 1) | (i >> 11)))]
orig = [i for i in range(36) if i != 1]
l2d = {lbl: d for d, lbl in enumerate(orig)}
edges35 = [(i, j) for i in range(35) for j in range(i + 1, 35) if not (V[orig[i]] & V[orig[j]])]
adj35, _ = make_graph(35, edges35)
F35 = sum(1 << l2d[x] for x in (10, 14, 21, 22))
r_35 = c5_anchored_test(adj35, include_cross_edges=True, F=F35, verify_cert=False)
rows.append({"graph": "SG(12,5)-{1}_n35_F10_14_21_22", "c5_count": r_35["storage"]["c5_count"], "c5_verdict": r_35["verdict"], "t": r_35["timing_s"]["total"]})

for r in rows:
    print(f"  {r['graph']:30s} c5={r['c5_count']:4d} -> C5+cross={r['c5_verdict']:7s} ({r['t']}s)")

Path(r"D:\projex-x-ophiuchus-p-vs-np\results\c5_extended_checks.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
