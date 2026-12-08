# UC-07 · Dependency graph as first-class data — the stage

**What this settles:** the dependency graph is *modeled data* in UDLM, not something the control plane infers at runtime. Three of the four `edge_type`s order: `depends_on` (needs it to work), `contained_by` (is inside it) and `binds_to` (borrows one named output). `references` never orders. On top sits a **derived** fault-domain projection: co-reference to org-ratified fault-domain anchors ([ADR-010](../adr/ADR-010-dependency-graph-completion.md): exposure is derived from shared anchors, never authored). The control plane queries the graph for ordering and impact. A **lighter** flow: it **builds on [request-realization](request-realization.md)** and documents only what this case adds.

> **Use Case:** `cross-domain/udlm-dependency-graph-data-model`. **Persona:** platform-operator · **Profile:** standard.

**In one breath.** request-realization builds one resource. Real estates are graphs of them. This case says the edges between resources are first-class, queryable UDLM data: **parent/child containment** (`contained_by`) and **`depends_on` requirement**. **Shared-fault-domain exposure is derived** from co-reference to fault-domain anchors (ADR-010), never authored as an edge. Because the graph is data, the control plane *derives* safe ordering and blast radius from it; the ordering is not bolted on after the fact.

## What this adds over request-realization

- **Edges are typed data, not runtime guesses.** Three ordering `edge_type`s, each with defined meaning: containment (`contained_by`, parent/child), requirement (`depends_on`) and binding (`binds_to`, one borrowed output). Shared fault domain (co-located risk) is **derived** from co-reference to fault-domain anchors (ADR-010), not another authored edge.
- **The graph is queryable two ways.** For **convergence order** (topological over `depends_on` plus containment) and for **blast radius and redundancy** (what falls with this node, and what survives). A build reads the edges forward (the needs walk). Blast radius reads them backward (the dependents walk), which does not climb `contained_by`: a host's failure reaches its guests, a guest's does not reach its siblings (service-dependencies §6.4).
- **Ordering is derived, not decorated.** The control plane reads order and impact *from* the graph ([the fault-domain lens, SPEC-DESIGN §29 triad](request-realization.md#data--policy--provider-required-lens--spec-design-29)); nothing computes a separate ordering table or keeps a hand-maintained impact list.

## The flow — only what's different

```mermaid
flowchart TD
  R1["Resources (from request-realization)"] --> G["Graph edges (first-class UDLM data)"]
  G --> E1["parent/child<br/>containment"]
  G --> E2["depends_on<br/>requirement"]
  G -. derived .-> E3["shared-fault-domain exposure<br/>derived from co-reference (ADR-010)"]
  E1 --> Q["Query the graph"]
  E2 --> Q
  E3 --> Q
  Q --> O["Convergence order<br/>(topological)"]
  Q --> B["Blast-radius / redundancy<br/>(impact)"]
```

Each node is realized by request-realization; this UC is the edges between them.

## Success criteria (from the UC)

- The ordering edge types `contained_by`, `depends_on` and `binds_to` are declared, typed UDLM data with defined meaning.
- Shared-fault-domain exposure is derived from co-reference to fault-domain anchors, not declared as an edge.
- The graph answers a convergence-order query: a topological order over `depends_on` and containment.
- The graph answers a blast-radius query: the set of records that fall with a given node, and the set that survives.
- Blast radius of a missing or failed dependency is derivable from the declared graph alone, with no separate impact list.
- The control plane derives ordering and impact by reading the graph; no parallel dependency map exists.

## Data · Policy · Provider

- **Data:** the ordering `edge_type`s as first-class UDLM structure (edges carry endpoints and `edge_type`; the closed set lives in `registry/edge-types.yaml`); fault-domain anchors as referenced data (ADR-010).
- **Policy:** cross-domain constraint (`cross_domain_constraint`): ordering and impact policies query the graph rather than owning their own dependency map.
- **Provider:** contributes containment and fault-domain facts it knows (for example, which host a VM lands on).

## Who provides what, and when

The lifecycle answer — the personas, what a request contains, what data is added and **by whom**, why
**nobody sets placement**, and the worked VM-with-network-and-storage example — lives once in
[request-realization § Who provides what, and when](request-realization.md#who-provides-what-and-when).
It holds for every use case.

**This case's delta:** the driving persona is **`platform-operator`**. Everything that persona relies on —
layers, tenant binding, policies, provider capability — was declared by the others *before* this
request existed, exactly as the lifecycle answer describes.

## Pointers

- Base flow: [request-realization](request-realization.md). UC source: `cross-domain/udlm-dependency-graph-data-model`.
- Built on by cross-provider ordering (UC-08) and failure impact (UC-09).
