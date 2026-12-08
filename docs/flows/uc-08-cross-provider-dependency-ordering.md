# UC-08 · Cross-provider dependency ordering — the stage

**What this settles:** a `depends_on` edge is honored *across provider boundaries*. A VM is realized only after the host bridge, bond or pool it needs is realized by *its* owning provider, and teardown runs in reverse. A **lighter** flow: it **builds on [request-realization](request-realization.md)** and documents only what this case adds.

> **Use Case:** `compute/cross-provider-dependency-ordering`. **Persona:** platform-operator · **Profile:** standard.

**In one breath.** request-realization builds one resource; UC-07 made the `depends_on` edges data. This case makes the control plane *converge in topological order* over those edges even when the prerequisite lives in another provider. The VM depends on a host bridge owned by a network or host provider: the VM waits until the bridge is Realized, then builds; teardown reverses. A `hard` prerequisite that is not realized yet **holds** the dependent: it carries the `blocked_transient` condition and names the bridge in `blocked_on` (DEP-017); it never silently skips. A `soft` one still orders the two and never holds the dependent (service-dependencies §4).

## What this adds over request-realization

- **Ordering spans providers.** The `depends_on` prerequisite (a host bridge) is realized by a *different* provider than the dependent VM; the control plane sequences across that boundary.
- **Topological convergence, reverse teardown.** Prerequisites first, dependents after; on teardown, dependents first, prerequisites last.
- **Block, never skip.** An unrealized `hard` dependency holds the dependent in place under the `blocked_transient` condition: the base flow's reserve-before-build extended to "prerequisite realized before build".

## The flow — only what's different

```mermaid
flowchart TD
  V["VM intent<br/>depends_on: host bridge"] --> C{"Is the bridge Realized?"}
  C -- "no" --> W["Block — wait<br/>(do not skip, do not build)"]
  W --> C
  C -- "yes" --> RR["request-realization for the VM<br/>(reserve → commit)"]
  RR --> D["Realized VM"]
  D -. "teardown runs in reverse:<br/>VM first, then the bridge" .-> V
```

Each node's own build is request-realization; this UC is the *ordering* between them.

## Success criteria (from the UC)

- A VM declares `depends_on` edges to resources owned by other providers, each carrying the prerequisite's identity.
- The control plane converges in topological order across providers: the prerequisite is realized by its owning provider before the dependent is dispatched.
- Teardown runs in reverse order: dependents first, prerequisites last.
- A hard prerequisite that is not yet realized holds the dependent under the `blocked_transient` condition; the dependent is not skipped and not built.
- Each provider implements only its own resource; the ordering between them belongs to the control plane, not to either provider.

## Data · Policy · Provider

- **Data:** `depends_on` edges (from UC-07) pointing at resources in other providers; each carries the prerequisite's identity.
- **Policy:** cross-domain constraint (`cross_domain_constraint`): convergence order is derived from the graph, not per provider.
- **Provider:** multiple eligible; each owns its own resource's implementation, and the control plane owns the ordering between them.

## Who provides what, and when

The lifecycle answer — the personas, what a request contains, what data is added and **by whom**, why
**nobody sets placement**, and the worked VM-with-network-and-storage example — lives once in
[request-realization § Who provides what, and when](request-realization.md#who-provides-what-and-when).
It holds for every use case.

**This case's delta:** the driving persona is **`platform-operator`**. Everything that persona relies on —
layers, tenant binding, policies, provider capability — was declared by the others *before* this
request existed, exactly as the lifecycle answer describes.

## Pointers

- Base flow: [request-realization](request-realization.md). UC source: `compute/cross-provider-dependency-ordering`.
- Edges come from the graph model: [UC-07](uc-07-udlm-dependency-graph-data-model.md). The blocking/impact case is [UC-09](uc-09-dependency-failure-impact.md).
