# UDLM Naming Charter (historical proposal)

> **Historical — a proposal that was never ratified.** It planned one naming pass before the 0.1 tag, then a
> freeze; that window closed with `udlm/1.0-rc1` (2026-11-04). It binds nothing. The glossary of record is
> [`GLOSSARY.md`](../../GLOSSARY.md); naming rules are in
> [`registry/naming-conventions.md`](../../registry/naming-conventions.md). Retired here from
> `docs/spec/principles/` by 12-04 sweep ruling 35. Its two open questions (Blueprint for the Pattern tier;
> the three senses of "consumer") are tracked as issues, not here.
>
> The proposal as written follows.

## Why now

Every individual term is justified, but the vocabulary is not a cohesive *system*: several axes overlap
(`family` / `nature` / `archetype`), and terms have churned (Blueprint → Template, Atomic/Composite →
derived `has_constituents` (ADR-027 addendum), Composite Service → Template). **Incremental** renaming is the churn that erodes adopter
trust. **One** deliberate pass is the cure. Pre-0.1 is the only cheap window — after the tag, terms are
cited, depended-on, and externally adopted, and renaming is breaking. So: settle it once here, publish the
map, and **freeze at 0.1**.

## The one lifecycle, at two scales

There is one shape. Don't invent parallel vocabulary for it.

`Pattern → Template → System` (ADR-033) is **two definitions and one instance**, and the two halves
of that sentence sit at different levels — which is why they do not line up one-for-one with the
four states.

| Assembly scale | Is | Carries states |
|---|---|---|
| **Pattern** | the reusable, design-time definition (type level) | no |
| **Template** | the resolved, orderable definition | no |
| **System** | the running instance | **yes** — Intent · Requested · Realized · Discovered |

A Pattern `refines` into a Template: a reference between definitions, one Pattern yielding many
Templates, and the chain may be arbitrarily deep. A Template is **realized** into a System, and that
arrow alone is `Intent → Requested → Realized` (ADR-030).

The parallel that does hold is one level up: **Pattern and Template are to a System what a
`resource_type` is to a record written against it.** The states live in the instance, never in the
definition. Reading the tiers as three states would forbid two things the model allows — a refinement
chain deeper than three, and one definition yielding many instances — because states are 1:1 and
ordered within a single record.

## The classification axes (proposed — collapse the overlap)

The core simplification: **`nature` is the one fundamental axis; `family` and `archetype` are a view and a
preset over it, not parallel classifications.** Today one field (`family`) and one derived view (`lifecycle_archetype`) draw the partition. This charter
proposed a third word, `nature`, to replace both.

```mermaid
flowchart TD
    NAT["nature — THE axis<br/>maintained-state · work-product · curated"]:::axis
    NAT --> AR["archetype — friendly presets over (nature + timeline + terminal)<br/>Resource · Credential · Inventory · Identity · Process · Knowledge"]:::preset
    ET["has_constituents — DERIVED shape<br/>(from constituents[]; not stored)"]:::orth
    RT["resource_type — the specific type (orthogonal, finest)<br/>Machine.VM · Automation.AnsiblePlaybook · …"]:::orth
    classDef axis fill:#dbeafe,stroke:#2563eb,color:#111
    classDef preset fill:#ede9fe,stroke:#7c3aed,color:#111
    classDef orth fill:#f3f4f6,stroke:#6b7280,color:#111
```

| Axis | Values | Answers | Proposal |
|---|---|---|---|
| **nature** | maintained-state / work-product / curated | what *kind* of lifecycle — reconciled? terminal? | **the axis**; reconcilability hangs off it |
| **archetype** | Resource · Credential · Inventory · Identity · Process · Knowledge | the friendly, queryable **preset** over (nature + timeline + terminal) | **a view of nature**, not a peer axis |
| **has_constituents** | derived (true iff `constituents[]`) | constituent **shape** — is it a composite? | **derived**, not stored (ADR-027 addendum); the stored `entity_type` shape is retired — `entity_type` survives only as the Knowledge/Access discriminator |
| **resource_type** | `Machine.VM`, … | the **specific** type | **keep** — orthogonal, finest |

**Update (2026-07-22) — the derive decision already did part of this.** The ADR-027 addendum retired *two* stored classifiers as derived views: `lifecycle_archetype` (now derived from `family`) and the entity_type **shape** (now the derived `has_constituents`). That is exactly this charter's move — collapse redundant tiers to derived views — applied and shipped, so `nature`-as-the-one-axis inherits a validated precedent.

**What this retires:** `family` (Resource / Process / Knowledge / Access) as a *separate* axis. The
state-vs-execution distinction it drew (ADR-027) *is* the nature distinction — Resource = maintained-state,
Process = work-product, Knowledge = curated. `family` was a third name for the partition `nature` already
draws. It may survive as a **derived view/alias** of nature (query convenience) rather than a stored field —
that's a ratification detail.

**The one decision that unlocks the axis** (task #55): is `work-product` a *full* nature, or a
maintained-state with a one-shot intent and a terminal condition? This is the same question as "does a
Process reconcile?" Settle it and the axis locks. *(`Access` / `Identity` folds in as a maintained-state
archetype — an identity is maintained, not one-shot.)*

## The tiers and the triad (unchanged — just naming them once)

- **Data · Policy · Provider** — the invariant decomposition. UDLM = Data (substrate); the control plane = Policy
  (implementation); Provider = mechanism (wraps tools, T8). Every decision decomposes across all three.
- **Pattern → Template → System** — two definitions and one instance (above). **Composite Service =
  Template** (ADR-034); **Blueprint** — do not use; the term is **Template**.

## Canonical glossary (proposed) + retired aliases

| Canonical | Means | Retired / folded names |
|---|---|---|
| **Template** | the orderable composite definition — every part names something a provider can realize | Blueprint · Composite Service (catalog item) |
| **System** | the realized instance of a Template | Composite Entity |
| **Pattern** | the reusable design — a composition whose parts are still open (they name capabilities, not realizable classes) | — |
| **nature** | the lifecycle-kind axis (maintained-state/work-product/curated) | *family* (folds in as a view) |
| **archetype** | friendly preset over nature | — |
| **has_constituents** (derived) | constituent shape (is it a composite?) | the stored `entity_type` shape · Atomic/Composite · single/multi — all retired (derived, ADR-027 addendum) |
| **edge_type** | the relationship-kind field | `kind` (for edges) |
| **Converge** | the single lifecycle act | realize/reconcile/rehydrate/teardown (colloquial shortcuts, not distinct acts) |
| **implementation** | a system that implements UDLM's interfaces (UDLM is *implementation-neutral*) — DCM and DAV are non-normative examples | *realization* (system sense) — retired 2026-07-28 (ADR-056). The lifecycle sense is unchanged: **realize** (verb), **Realized** (state), **two-phase realization** (act) all keep their names |
| **homelab** (profile) | the single-operator on-ramp — the relaxed end of the six-profile ladder (register row 017, which ruled the Homelab profile; the named profiles are in `design-priorities.md`) | `minimal` — retired 2026-07-23 ("fewer is better" ruling); `posture-minimal`/`core-minimal` group handles are a **different vocabulary** and keep their names |

*(Note a residual collision to resolve: "family" is also used for a **rule-ID prefix family** — an unrelated
sense. If `family` is retired as an entity axis, keep it only in the rule-ID sense, or rename that too.)*

## Batched renames still to land (pre-0.1)

These land together, then the freeze applies:

- **Composite Service → Template**, Composite Entity → System, `CMP-*` → `TPL-*` — ADR-034.
  Template because *composite* describes the structure while the tier IS a definition authored once
  and ordered many times, and reusability is what distinguishes it from a one-off request. The word
  also already means this in ARM, CloudFormation, Heat and TOSCA Service Template. Composite Service
  was considered and rejected as a second name for one function. Aligns with
  [#405](https://github.com/dcm-project/udlm/issues/405), which settles what `catalog_item` becomes.
- **`family` → `nature` reconciliation** — this charter (gated on the work-product decision above).
- *(already landed: Blueprint → Template · edge `kind` → `edge_type` · **the Atomic/Composite shape → derived `has_constituents`** (ADR-027 addendum; the `single`/`multi` rename was superseded and its branch deleted).)*

## Known term conventions to reconcile

Real-world usage of these words varies by group — the charter should map onto it, not ignore it.

- **`family` vs `kind` / `type`** (review feedback — *"why `family` and not `kind` or even `type`?"*). A fair
  poke, and it lands on a term this charter is already reconsidering. **Not `kind`** — it collides head-on with
  Kubernetes' object `kind` (`kind: Pod`); ADR-026 *retired* `kind` for exactly this reason (edges became
  `edge_type`), and since the control plane naturalizes **to** Kubernetes, reusing `kind` for our own top classification
  re-introduces the collision at the provider edge. **Not bare `type`** — `type` is deliberately noun-namespaced
  (`resource_type` / `entity_type` / `edge_type`, ADR-026's `<noun>_type` convention); bare `type` is ambiguous
  (*type of what?*) and overloads those fields. `family` names a **different tier** — the coarse
  `Resource / Process / Knowledge / Access` grouping. **Resolution:** the reviewer's instinct is right that
  `family` earns scrutiny — but the answer is not `kind` or `type`. It is **collapse `family` into `nature`** (the
  one classification axis, §"The classification axes"), with `family` surviving only as a derived view/alias.
- **"Blueprint."** *This group* uses "blueprint" ≈ a **reusable design** — i.e. our **Pattern**. vRealize /
  Aria and Azure use "blueprint" ≈ a **deployable definition** — i.e. our **Template**. The word spans *both*
  tiers, which is exactly why it is retired here: adopting it for either tier collides with the other group's
  meaning. **Open question for eng:** do we adopt **"Blueprint" for the Pattern tier** (rename `Pattern →
  Blueprint`, matching this group's usage), or keep `Pattern` and treat team-"blueprint" as an informal alias
  mapped in conversation? We *cannot* use "Blueprint" for the Template tier without re-colliding with the
  vRA/Azure sense.
- **"Validated Pattern"** (Red Hat) — a *deployable, tested* composite ≈ our **Template**, **not** our
  (abstract) Pattern. When citing it, map it to Template.
- **"Consumer" — three roles under one word.** The term is used for three things. (1) The **requester** — the party
  that submits a Request and owns the resulting entity in its Tenant (the "consumer side of the transaction",
  anchored on the formal **Tenant** + **Identity**). It is a role, not a type — it may be a person, an agent, or a
  peer control plane. (2) The **dependent** — a resource that requires/references another in the dependency graph (a
  VM "consuming" a Volume; a project "consuming" a library). (3) The **data-consumer** — a downstream tool ingesting
  *emitted* data at a boundary (a FinOps tool consuming FOCUS). Plus unrelated technical uses (`information-consumer`
  in the IP contract, `consumer_profile` in an implementation). **Open question for eng:** disambiguate into distinct terms —
  e.g. **requester** (submits intent, owns the entity), **dependent** (graph edge), **data-consumer** (boundary) —
  and reserve "consumer" for at most one; or keep "consumer" as the umbrella with the three always qualified.

These are the vocabulary the eng review reconciles alongside the `family`/`nature` collapse — the point of the
charter is to land on names that match how teams already speak, then freeze.

## Model & policy vocabulary landed 2026-07-22 (fold into the glossary)

The scoped-Class paradigm (ADR-038) and the policy-firewall (ADR-041) introduced canonical terms the freeze must cover — captured here so the pass is complete:

- **Base / Type / Provider Class** · **`SharedDataElement`** — the scoped resource-type meta-model (subsumes the retired `provider_extensions` and the Vendor.Type fork).
- **authority** (the addressing/routing namespace) · **references-context edge** (a classified, dereferenceable edge, ADR-054) · **`covers` / `applies_on` / `from_layers`** (layer→request injection scoping).
- **information firewall** / **guard** · **structural vs value policy** · **egress / ingress** mediation — the policy-flow vocabulary (ADR-041).
- **Knowledge classes** `SoftwareImage` / `SoftwareBillOfMaterials` / `SoftwarePackage` / `Vulnerability` — the SBOM/CVE knowledge domain.

Canonical as of their ADRs; adding the glossary rows is a mechanical follow-up.

## The freeze

**At the 0.1 tag the vocabulary is frozen.** After that, a new term or a rename is a **breaking change**
(VERSIONING) and requires a **charter amendment** (a Proposed ADR that updates this doc). This charter then
becomes the canonical glossary — the single place the vocabulary lives, so coherence is in a doc, not in
anyone's head.

## Alternatives considered

- **Keep `family` + `nature` + `archetype` as three axes** — rejected: three names for ~one partition is the
  incoherence this charter fixes (the same "two terms for one objective" smell as Composite Service).
- **Freeze the current terms as-is** — rejected: locks in the overlap permanently.
- **Keep renaming incrementally** — rejected: churn without a charter erodes adopter trust; one pass + freeze
  is the discipline.
