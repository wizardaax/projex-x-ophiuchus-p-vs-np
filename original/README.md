# Projex X | Neon handover | Odd-cycle reduction

Standalone experiment for graph three-colouring, 16 December 2026.
From the unpacked directory, run python odd_core.py. Compare the printed JSON with results.json. Python 3.10+ and its standard library suffice. No access to Xova is needed.

## Question

F marks vertices forbidden to use the first colour. Is there a valid three-colouring respecting F? In Projex_X_futures.py the branch invariant is that all neighbours of the already selected independent set I are in F. Thus any valid first colour class avoiding F can be extended to include I by recolouring I. This experiment works directly with F.

## Safe reduction

Compute biconnected blocks. Let C be the union of the vertices in blocks that are not bipartite. Use the induced graph G[C] and key F & C. Keep every edge between retained vertices, including bridges.

Proof. Every odd cycle lies wholly in a non-bipartite block. Restriction of any valid colouring solves the induced instance. Conversely, take the first-colour class J of any valid induced solution. It is independent in G and avoids F. Every odd cycle in G lies inside C and meets J, since the other two colours cannot colour an odd cycle. Hence G minus J is bipartite. Colour it afresh with colours 1 and 2. The resulting full colouring respects F. Some earlier assignments of colours 1 and 2 may change. This proof does not cover restrictions on those other colours.

For fixed G, equal projected keys stay equal after identical additions to F because intersection with C distributes over union. This certifies feasibility for these continuations. It does not preserve counts, path histories or arbitrary future graph edits. Recompute C if the graph changes.

## Where the shortcut fails

Two disjoint triangles 012 and 345 with F={1,2,4,5} force 0 and 3 to take the first colour. A single bridge 03 makes that impossible even though the bridge belongs to no cycle. Do not factor the two triangles independently without retaining the interaction.

## Test limits and next task

The reference truth table is intentionally restricted to n=1 through 6. Its bitset oracle represents every three-colour assignment and rejects monochromatic edges directly. The second algorithm enumerates independent subsets on C and tests bipartiteness. The projected key count is a count of possible table entries, not measured runtime or memory. Worst case C is the entire graph. Even the family of triangles linked by bridges shows this. The routine uses recursion and exhaustive enumeration and is intended for small controls.

Neon task: independently rerun the untouched tests first. In a separate copy of the earlier futures solver, keep the original F for branching and project only completed refutation cache keys. For symmetry reduction use only automorphisms preserving the graph. Benchmark positive and negative instances, including the bridge fixture and graphs whose core is the full graph. Verify positive witnesses and compare against an independent solver. Report construction, search and verification costs separately. Do not infer a worst-case polynomial bound from finite results.
