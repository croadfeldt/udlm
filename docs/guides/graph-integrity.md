# Graph integrity — acyclicity and the dependency-cycle diagnostic

**What this settles:** the ordering graph the estate forms has one hard invariant: no cycle made
only of `needs` edges (`contained_by` and `binds_to` are always `needs`). A cycle with a `wants` or
`uses` edge in it is allowed, is reported as `degraded`, and a policy decides what to do
(service-dependencies §4, register row 199). A violation is **first-class, exposed data**, not a
buried resolver error. This defines the invariant, the `DependencyCycle` diagnostic UDLM exposes, and
how a policy responds to it. The control plane computes it (DCM, the example implementation, in its
dependency-resolution architecture); UDLM owns the invariant. This guide describes the diagnostic's shape;
no schema carries it yet, and the `graph.*` policy facts (`registry/taxonomies/policy-fact.yaml`) are what a
policy reads today.

## The invariant

Every typed dependency edge (`depends_on`, `contained_by`, `binds_to` — the ordering kinds, aligned to
TOSCA `DependsOn`/`HostedOn`/`BindsTo`) contributes to one directed graph over the estate. That graph
**must have no all-`needs` cycle**: an ordered shutdown/startup, an impact/blast-radius traversal, and an implementation
plan all require a topological order, which exists **iff** the graph is a DAG. A cycle means no such
order exists — the estate cannot be safely sequenced. A `wants` or `uses` edge in the cycle is the place to
break it. The absence of an all-`needs` cycle is therefore a modeled invariant of
the estate, not an implementation detail of any one consumer.

This is not new graph theory — we adopt the standard result (a finite digraph is topologically
orderable iff it has no directed cycle) and TOSCA's DAG assumption for topology templates. UDLM adds
only the *exposed shape* of a violation.

## Declared once, navigable both ways (the derived inverse)

A relationship edge is declared on **one** endpoint: the dependent
([entity-relationships](../spec/foundations/entity-relationships.md) §2.1 says how to tell which
record that is). A pool declares
`contained_by BareMetalHost`; the host does **not** carry a reciprocal `contains Pool`. This is
deliberate: storing both directions would duplicate the same fact in two places and let them drift,
which the single-source discipline forbids. The reverse direction is **derived, never stored** — the
same move as derived shape, nature, and portability.

Every `edge_type` has a defined inverse, registered once in
[`registry/edge-types.yaml`](../../registry/edge-types.yaml): `depends_on ⟷ required_by`,
`references ⟷ referenced_by`, `contained_by ⟷ contains`, `binds_to ⟷ bound_by`. The dependency graph
is the union of all declared edges, and it is navigable in **both** directions by inverting them: to
answer "what does this host contain?", invert the pools' `contained_by`. So a relationship that appears
"missing" on the far endpoint is not missing — it is derived. Declare once; traverse either way.

`tests/check_graph_integrity.py` keeps the derivation sound, so a one-sided *declaration* is never a
one-sided *graph*:

- **`GRAPH-001`** — the edge-type registry matches the `edge_type` enum in
  `registry/common-elements.schema.json` (the inverse map cannot drift from the allowed edge types).
- **`GRAPH-002`** — every edge `target` resolves to a real resource type or Class; a dangling target is
  refused, because the derived inverse would otherwise land on nothing.
- **`GRAPH-003`** — every declared edge has a derivable inverse. The gate builds the two-sided adjacency
  (declared + derived) and can emit it with `--emit` as a dependency-graph JSON file, on demand and never
  committed, for a consumer or the estate-explorer that wants the materialized bidirectional graph. Delete the
  file afterwards. While it sits in `registry/generated/`, the generator check (GEN-003) and
  `validate.py` fail on it.
- **`GRAPH-004`** — two classes that each declare a relationship toward the other have been judged by
  a person. Such a pair states either two facts or one fact from both ends, and a program cannot tell
  which: the edge types and names can differ while the fact is one.
  [`registry/two-way-relationships.yaml`](../../registry/two-way-relationships.yaml) lists every pair
  with a verdict and a reason. The gate refuses a pair that is not listed, a listing the classes no
  longer match, and a listing whose pair is gone. A pair judged `same_fact` is debt: one end is to be
  removed. `--require-no-same-fact` refuses any that remain.

The gate reads the edges from the classes in `registry/classes/`, where they are authored, and refuses
a run that reads none.

## The exposed data: `DependencyCycle`

When the invariant is violated, each distinct cycle is exposed as a `DependencyCycle` diagnostic — the
same first-class, referenceable shape as any other finding the platform acts on:

| field | meaning |
|---|---|
| `members[]` | the resources caught in the cycle (uuids/handles) |
| `edge_chain[]` | the actual closing path, `a → b → … → a` — the offending edges, not just the set |
| `severity` | derived from the cycle's own edges (below) |
| `contributing_mechanisms[]` | which insertion mechanisms (authored / discovered / derived / provider / policy) contributed the edges — a cycle's *provenance* |
| `detector` | which detector/graph produced it (authored graph vs the effective graph with derived edges) |

**Severity is a property of the cycle, derived from the edges' requirement** — it is not a fixed error level:

- **`blocking`** — every edge in the cycle is `needs`. No safe order exists; the estate cannot realize
  or sequence. This is the deny-by-default case.
- **`degraded`** — at least one edge in the cycle is `wants` or `uses`. The cycle is *breakable*:
  dropping that edge yields a valid order, at the cost of that (non-load-bearing) dependency. Orderable, but
  flagged so the relaxation is a recorded decision, not a silent one.

Provenance matters as much as membership. An *authored ⇄ authored* cycle is an estate-authoring
mistake. An *authored ⇄ discovered* cycle is an intent-vs-reality conflict (what was declared disagrees
with what a probe observed). An *… ⇄ policy-injected* cycle means a broad rule closed a loop on a
specific resource. Same cycle shape, very different remediation — so the mechanism tags travel with it.

## A policy decides the response (Data · Policy · Provider)

- **Data (this spec).** UDLM carries the invariant and the `graph.*` facts; the `DependencyCycle` shape has
  no schema yet. It does **not**
  compute cycles — a cycle is derived state, never stored on the resources themselves.
- **Provider (DCM resolution).** Computes cycles from the effective graph on every resolution and emits
  the diagnostics (DCM: dependency-resolution — cycle detection is a core, always-run step).
- **Policy (DCM policy engine).** `DependencyCycle` findings are **policy inputs**. A `Policy` record
  matches on the graph-integrity attributes below and decides the response — deny admission, quarantine
  the members, warn, or auto-relax a `wants` or `uses` edge with a recorded resolution. The response is *authored*,
  so an operator sets how strict an estate is, rather than the engine hard-coding it.

Policy facts a `match.facts` list may name (`registry/taxonomies/policy-fact.yaml`): `graph.has_cycle` (bool), `graph.cycle_severity`
(`blocking` | `degraded`), `graph.cycle_members` (set membership — "any cycle touching this resource"),
and `graph.cycle_mechanisms` (e.g. deny only cycles that a discovered or policy-injected edge closed).

Example policy intents this enables (authored as records, not code):
- *default-deny blocking cycles* — `graph.cycle_severity eq blocking` → deny implementation.
- *warn on degraded* — `graph.cycle_severity eq degraded` → advisory finding, allow.
- *quarantine an intent/reality conflict* — `graph.cycle_mechanisms in [discovered]` → hold the members
  for review.

## Consumers

The invariant is what every graph consumer already relies on — ordered shutdown/startup, topology
rendering, blast-radius. Exposing its violation as severity-ranked, provenance-tagged, policy-governed
data turns "the estate won't order" from an opaque dead end into an actionable signal. Two reference
implementations exist today. The estate CI's **CYCLE-001** gate fails the build on any ordering cycle
and prints the chain. It does not read the edge requirement yet, so it treats a degraded cycle as
blocking. The estate-explorer reports cycles in its `/api/order` `cycles[]` output.
