# Template assembly — Pattern → Template → System

**What this settles:** the assembly-scale telling — how a *reusable design* becomes an *orderable definition* becomes a *running system*. The decision and the *why* are **ADR-033 (Templates)**.

**Two definitions and one instance** — not three states. A Pattern and a Template are both
**definitions**; a System is the **instance**, and it is the only one of the three with state records
(one record per state, four-states §2.7; ADR-033). The four states live inside the System, exactly as they live inside a record
written against a `resource_type` and not inside the `resource_type` itself.

That distinction is load-bearing rather than pedantic, and the clearest evidence is depth: a broad
Pattern may refine into a narrower Pattern before it reaches a Template, and refinement chains are
walked, never flattened (DRV-001). **States could not have nested that way** — they are 1:1 and
ordered within one record. A three-tier mapping onto the state ladder would forbid a shape ADR-033
explicitly allows.

The three tiers:

- **Pattern** — the reusable, provider-neutral design ("how a 3-tier app is built"). Names shape and rules, not parts; **not orderable**. A definition, design-time, living in Knowledge as `Antipattern`'s positive twin.
- **Template** — that design **resolved** by policy/profile into a concrete, **orderable** definition. Still a definition. ≈ a **TOSCA Service Template** / **OAM Application**.
- **System** — the Template **realized**: real instances with the provider's specific output (IDs, addresses). The only tier with states.

*Which one a composition is stays **derived**, never declared: a composition naming a `Capability`
leaves the shape open and is a Pattern; one whose every constituent names something a provider can
realize is a Template (ADR-033, DRV-001).*

---

## 1 · The spine — two arrows, and only one of them is a lifecycle transition

The arrows are different in kind, and reading them as one pipeline is the error this section exists
to prevent. **Pattern → Template is `refines`** — a reference between two definitions, which is why
the Pattern *persists* and why the chain may be arbitrarily deep. **Template → System is
realization** — `Converge` (ADR-030), the arrow that does cross into the four states, because the
System is where they live.

```mermaid
flowchart LR
    PAT["Pattern<br/>reusable design<br/>definition"]:::p
    TMP["Template<br/>orderable definition<br/>definition"]:::t
    SYS["System<br/>running instance<br/>carries the four states"]:::s
    PAT -->|"refines · pin profile + providers<br/>(reference, not a state change)"| TMP
    TMP -->|"Converge<br/>(the four states live here)"| SYS
    classDef p fill:#f2e8ff,stroke:#7c3aed,color:#111
    classDef t fill:#e8f2ff,stroke:#2563eb,color:#111
    classDef s fill:#e8ffe8,stroke:#16a34a,color:#111
```

*Neither arrow is new. `Pattern → Template` is authoring — pick the design, resolve it under a
profile — the same act as writing a record against a `resource_type`, and no more a state transition
than that is. `Template → System` is [request-realization](request-realization.md) with "one
resource" replaced by "one assembly", and it is where the four states happen.*

---

## 2 · One design, many concrete definitions, many instances

The fan-out is why the tiers are distinct objects, not stages of one record — and it is the second
reason the state reading cannot hold. A **Pattern** is resolved once **per profile / provider set**
into a Template; a **Template** is converged once **per environment** into a System. States are 1:1
within a record; these arrows are one-to-many, exactly as one `resource_type` yields many requests
and one request yields many realized instances.

```mermaid
flowchart TD
    PAT["Pattern<br/>3-Tier Web App<br/>(web → app → data · HA in prod · TLS · backup)"]:::p
    PAT -->|codify · dev profile| T1["Template · homelab/dev<br/>libvirt VMs · single Postgres"]:::t
    PAT -->|codify · FSI profile| T2["Template · FSI/prod<br/>Kubernetes · HA Postgres · sovereign placement"]:::t
    T1 -->|Converge| S1["System · dev-3tier-01"]:::s
    T2 -->|Converge| S2["System · acme-prod-3tier-01"]:::s
    T2 -->|Converge| S3["System · beta-prod-3tier-02"]:::s
    classDef p fill:#f2e8ff,stroke:#7c3aed,color:#111
    classDef t fill:#e8f2ff,stroke:#2563eb,color:#111
    classDef s fill:#e8ffe8,stroke:#16a34a,color:#111
```

| Tier | In the example | Kind | What is pinned |
|---|---|---|---|
| **Pattern** | "3-Tier Web App" — tiers, dependencies, "data tier HA in prod", TLS, a backup process | definition — no states | nothing concrete — no product, size, or provider |
| **Template** | "FSI/prod" — Kubernetes, HA Postgres, sovereign placement, audit-heavy; params: hostname prefix, DB size, replica count | definition — no states | every blank has a real type + provider; **orderable** |
| **System** | "acme-prod-3tier-01" — three pods/VMs with UUIDs+IPs, a Postgres with a connection string, backup scheduled, cert issued | instance — carries all four states | the provider's actual output |

*Gut-check for any artifact: names no providers/sizes → **Pattern**; orderable, everything pinned → **Template**; one-of, with live IDs → **System**.*

---

## 3 · What a Template is made of — a Composite plus bound processes

A Template composes **consumables** (resources and processes are both consumables; ADR-030). Its resources are a **`Composite`** (structural constituents, `contained_by` — the shape is **derived** from `has_constituents`, never stored; ADR-027 addendum); its processes are **bound** (operational binding — the subscription `manages` model), **not** contained. Both a Composite's constituents and a Template's resources stay **same-family** (Resources) — cross-family combination (Resources + Processes) is what *binding* is for.

```mermaid
flowchart TD
    TMP["Template · FSI/prod"]:::t
    TMP --> COMP["Composite (resources)<br/>web VM · app VM · Postgres<br/>contained_by"]:::c
    TMP -.->|bound · not contained| PR1["Process · provision"]:::pr
    TMP -.->|bound| PR2["Process · nightly backup"]:::pr
    TMP -.->|bound| PR3["Process · monthly patch"]:::pr
    classDef t fill:#e8f2ff,stroke:#2563eb,color:#111
    classDef c fill:#eef6ff,stroke:#2563eb,color:#111
    classDef pr fill:#fff2e0,stroke:#d97706,color:#111
```

*A backup is not a **part** of the stack the way a VM is — it **operates on** it. Each bound activity fires on a **trigger** (lifecycle hook / schedule / event); **Day 0/1/2 is a lens over those triggers, not a field** ([lifecycle-convergence §5](lifecycle-convergence.md)). This is why a Template does not widen `Composite` to hold mixed-family constituents — binding stays binding.*

---

## 4 · Brownfield — a System with no Template

A running assembly that the control plane did not create is **Discovered** (observed reality, no intent). It joins the model the same way any observed thing does — by **adoption**: backport a candidate Template/Pattern from the discovered state, run Converge in dry-run, compare projected vs discovered, tweak to the faithfulness knob, then approve.

```mermaid
flowchart LR
    DISC["Discovered System<br/>(observed · no Template)"]:::d
    DISC -->|adopt · backport candidate| TMP["Template / Pattern<br/>(now with intent)"]:::t
    TMP -->|Converge| SYS["System<br/>(managed · Realized)"]:::s
    classDef d fill:#f6f6f6,stroke:#888,color:#111
    classDef t fill:#e8f2ff,stroke:#2563eb,color:#111
    classDef s fill:#e8ffe8,stroke:#16a34a,color:#111
```

*Same machinery as a single discovered resource ([lifecycle-convergence §1](lifecycle-convergence.md)) — greening the brownfield is just adoption at assembly scale. It is also the **derive** direction of the architecture-format on-ramp (ADR-033): capture a running System as a reusable Template/Pattern.*

---

## What UDLM decides, and what it hands to the control plane

- **UDLM (the stage):** the three tiers, the `contained_by` edge for the Composite, and the invariant that a System is a Template Realized: its intent plus the provider's output, nothing more or less. Bound processes attach through the subscription binding.
- **The implementation (the actors):** *how* a Pattern refines into a Template (profile + placement + enrichment — the resolution policy), and *how* a Template converges into a System (the provider mechanism). Both are implementation; a conformant peer may do either differently.

## Data · Policy · Provider
- **Data** — Pattern and Template are both definitions (Knowledge and a catalog definition respectively); a System is a realized composite + bound-activity records, and the only one of the three with state records.
- **Policy** — a policy resolves a Pattern into a Template; a policy that fires on a relationship event decides how a suspend or cancel reaches each constituent (entity-relationships §8).
- **Provider** — constituents are fulfilled by their ordinary providers; bound processes by process/automation providers; a *composable-infrastructure* provider may assemble constituents from pools (a capability, ADR-PROV-002 — not a tier).

## Where each piece is specified
| Piece | Home |
|---|---|
| The tiers + the decision (Blueprint→Template, standards anchors, interop on-ramp) | **ADR-033** |
| Intent / Requested / Realized, Converge, adoption | ADR-030 · [lifecycle-convergence](lifecycle-convergence.md) |
| The shared pipeline (assemble → place → enrich → reserve → converge) | [request-realization](request-realization.md) |
| Consumables, binding, relationship-event policies | `docs/spec/lifecycle/subscription-lifecycle.md`; ADR-006 |
| `Composite` (structural constituents) | ADR-027 |

## The whole story in one line

A **Pattern** (reusable design) `refines` into a **Template** (orderable definition) — a reference between two definitions, arbitrarily deep and one-to-many — and a Template is **Converged** into a **System** (running instance), which is the only tier carrying the four states. See ADR-033 for the decision and the *why*.
