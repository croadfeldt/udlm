# UDLM Core Tenets

The foundational tenets that govern everything else in UDLM — the meta-schema, the registry, the
cross-cutting requirements, and every Resource Type Specification. They derive from UDLM's three
abstractions (**Data / Provider / Policy**, `docs/spec/foundations/foundations.md`) and the Layers-vs-Policies
distinction (`docs/spec/foundations/layering-and-versioning.md` §1a), and they settle the recurring design
question: **where does logic live?**

## The north star — removal of toil through enablement

Above every tenet sits the project's north star (maintainer, enshrined 2026-07-25): **the
primary goal is removal of toil through enablement.** The model surfaces what changed and what it
touches, computed from structure and provenance rather than compiled by hand. The organization
decides its response through the policies it declares. The platform enables that response — automated,
approved, delayed, skipped, or a shape these documents never anticipated. Defaults
and best practices are provided and advisory; an organization that adds ceremony or complexity
beyond them is exercising exactly the control the platform exists to enable, and their chosen
complexity must cost **declaration, not labor**. Every design decision in this registry answers
to one measure: how much operational toil — the hand-maintained impact list, the tribal
runbook, the spreadsheet of what's stale — does it delete? The operational expression of this
star is the response matrix (`docs/design/operational-response-matrix.md`); its behavioral
counterpart is the review discipline: enable, don't judge.

## This is a boundary, not a guideline
These tenets draw a **domain responsibility boundary** — a service / contract seam between two distinct
roles:

| Domain | Owner | Responsibility |
|---|---|---|
| **Data** | UDLM | Custody of data through its lifecycle: identity, the four states, versioning, relationships, provenance, audit, sovereignty. *Hold, move, reference, version, audit.* |
| **Policy** | The control plane (the implementation) | Transformation, enrichment, derivation, decision, governance. *Compute, derive, evaluate, decide.* |

UDLM *defines* the contracts (Data, Provider, **and** Policy); **the control plane is where Policy is applied** — it
evaluates and enforces policy and performs all transformation and enrichment. UDLM never applies policy;
it carries the data that policy acts on, and records the decisions policy makes.

The seam between them is a **contract** (UDLM's existing Provider and Policy contracts). Crossing it is a
boundary violation: **logic embedded in data** is a breach *into* the Data domain; **data custody
implemented inside policy** is a breach *out of* it. Conformance can be checked at the boundary — a spec
that carries executable behavior, or a policy that becomes the system of record for lifecycle state, is
non-conformant. The tenets below define each side of that boundary.

## The nine tenets at a glance

All nine answer one question — *where does logic live?* — and the answer is always "not in the data
model." Read the row, then the section for the reasoning.

| Tenet | In one line | So what — for an author / implementer |
|---|---|---|
| **T1** custodian, not mutator | the model holds, moves, and versions data; it never transforms it | put transformation in your provider/policy, never in the spec |
| **T2** transformation and enrichment are Policy | a policy decides any enrich / convert / compute, run by the control plane; the data never does it | if a field must be *computed*, it's a policy input, not a spec default |
| **T3** deterministic & reproducible | no embedded expressions; re-validatable years later against the pinned contract | pin the type version; use declarative JSON Schema, never a runtime expression |
| **T4** flow is relationship | cross-entity data moves by typed reference, not by copying/transforming | wire a `target_field` edge; don't restate another entity's value |
| **T5** adopt by reference | bring standards in by referencing them; the owner stays authoritative | reference AEP / TOSCA / FOCUS — don't fork or absorb their text |
| **T6** pre-validated outcomes | validate and rehearse *before* the incident, not during | reserve + conformance prove it works before commit; no test-in-prod |
| **T7** reuse before coining | extend an existing mechanism before inventing a new one; every field earns its place | check for an existing edge / field / pattern before adding surface; a field needs a reader and an operation |
| **T8** orchestrate, don't reimplement | wrap existing tools as providers; don't rebuild them | Terraform / Ansible / Crossplane are providers you *drive*, not replace |
| **T9** never translate to native | the substrate stays neutral; the provider naturalizes, the model doesn't | the model never emits a provider's native spec — that's the provider's job |

---

## T1 — The data model is a lifecycle custodian, not a mutator
UDLM's role is to **maintain data through its lifecycle** — the four states (Intent → Requested →
Realized → Discovered), with identity, versioning, relationships, provenance, audit, and sovereignty.
It **holds, moves, references, versions, and audits** data; it **does not compute, derive, enrich, or
transform** it. A spec carries values and *declarative* constraints — never executable behavior. Nor does
the substrate **translate intent into a provider's native spec** — that is the provider's naturalization
boundary, kept out of the substrate for peer portability *and* because only the provider can own the
translation's ramifications (`docs/spec/foundations/context-and-purpose.md` §7.1; DCM ADR-023).

## T2 — Transformation and enrichment are Policy
A policy decides all logic that **derives, computes, modifies, or enriches** data. The implementation
(the control plane) evaluates and audits it; it is never embedded in the portable data.
*Layers are data; Policies are logic.* If you find yourself wanting an expression inside the data, you
want a Policy.

## T3 — The contract layer is deterministic and reproducible
Definition and validation MUST yield the **same result from the immutable record at any future time** —
the precondition for tamper-evident audit (`AUD-002`) and for sovereignty. Therefore the **portable
data model carries no embedded expression language**: determinism is *structural*, not policed. A single
impure expression anywhere would break it, so we don't carry the evaluator at all. Genuinely dynamic
runtime decisions (e.g. placement by live capacity) live in **Policy** and are recorded **as decisions
in the audit log** — they never alter the reproducible contract.

## T4 — Cross-entity data flow is relationship, not transformation
Including one entity's realized output in another is a **typed binding over a declared dependency-graph
edge** — governed, sovereignty-visible *movement* of data, not modification of it. Binding belongs to
the data model (the edge + typed `outputs`); a policy performs any *transform* of a bound value. This is why
data inclusion is safe: every cross-entity flow — including one that crosses a sovereignty boundary — is
an explicit, governable edge, not an opaque expression.

## T5 — Adopt external standards by reference, not absorption
When a credible external standard already models a domain's data — **FOCUS** for cost/usage, **OpenCost**
for Kubernetes allocation, **OSCAL** for compliance, **SCIM** for identity — UDLM **adopts** it. UDLM
carries the *identity* (the join key), a *version-pinned conformance reference*, and the *binding*, but
**never re-expresses the standard's schema** in the portable model. *Absorbing* (a parallel UDLM type)
or *embedding* (baking the fields into every entity) duplicates an external system's data and its
lifecycle — a **T1** breach and the "copy the data in" anti-pattern (`../contracts/information-providers.md`
§2). The disposition is decided by a test: **absorb only when no credible external standard exists AND
the data's lifecycle is genuinely UDLM's to custody; otherwise adopt.** Providers declare which standard
*versions* they support and consumers declare the version they require (both **data**); **a policy negotiates,
enforces, and translates between versions** (T2), and the negotiated effective version is
recorded as provenance. The full disposition, constructs, and the version-negotiation contract are in
`adopted-standards.md`. **This is an active review gate, not advice:** redefining a concept a credible
standard already solves — API versioning, auth/identity, DR objectives (RTO/RPO), health probes — is a
**review finding**. The default is "adopt by reference or justify why not" (`SPEC-DESIGN-REQUIREMENTS`
Design principles).

## T6 — Pre-validated outcomes, not testing during incidents
A declared resilience outcome (survive DR / move / rehydrate within an RTO/RPO) is only real if it is
**continuously validated**, not asserted. So **process validation is a lifecycle, not an event**: the
operational processes that satisfy an outcome (migration, failover, rehydration) are **rehearsed on a
cadence** — `simulated` (synthetic, schema-conformant, non-sensitive data, sovereignty-safe) or
`rehearsal` (real data to a reversible target). Each run produces **validation evidence** that backs the
claim, with **freshness** (a claim un-rehearsed within its cadence goes *stale*) and a **finding** on
failure. The consequence: **a real incident executes an already-validated path — it *validates the
outcome*, it does not *test an unknown*.** The cadence is driven by the workload's declared *criticality*
(data, consumer-set); whether to *gate* on stale validation (e.g. refuse to place a critical workload on
an unproven path) is for **a policy** to decide (the control plane runs it). The requirements, criticality, and evidence are **data**; the
rehearsal *mechanism* is the **provider**; **a policy** decides the gating. (UDLM ADR-003.) This is the third
validation layer — **valid spec** (CONFORMANCE) + **valid data** (valid-by-construction + provenance) +
**valid process** (this) — over the same evidence/freshness machinery, never a parallel one.

## T7 — Reach for an existing mechanism before coining a new one
Before introducing a new primitive — a "module", a new field family, a new envelope, a parallel type —
first try to **compose it from mechanisms the model already has**. The existing mechanisms are
classification tags, profiles (ADR-007), provider capability declaration (ADR-PROV-002), conformance
tiers, must-ignore-unknown, object references, and typed edges. Most "we need a new X" is an existing
mechanism under a new name, and a coined primitive is permanent surface — every peer must implement it
and every reader must learn it.
**This is an active review gate, not advice:** a PR that introduces a net-new mechanism must show, in its
*Why*, that no existing mechanism (or composition of them) covers the need. Otherwise the finding is
"reduce to existing". This is exactly how ADR-029 dropped a proposed "inventory module" in favor of a
`classification` tag + profile inclusion + capability declaration + an optional conformance tier. T5 is
this tenet aimed **outward** — don't re-express an external standard. T7 aims it **inward** — don't
multiply internal primitives. Occam's razor as a contract obligation.

**The rule, stated positively: extend before net-new — where feasible, possible, and mutually
beneficial, while balancing complexity.** The default is to *extend an existing concept* (add an
attribute, a nature, a scope, a tier) rather than add a parallel one. But it is a balance, not a
dogma. Extend when the existing concept genuinely covers the need and the extension keeps it
coherent. Go net-new when forcing the fit would *over-complicate* the existing concept or bend its
meaning. The test is total surface and clarity, not primitive count for its own sake. Worked
exemplar (2026-07-27): the intent-fulfillment model needed "peer atomicity" (all-or-none over
members that don't operationally depend on each other). The first instinct was a parallel `atomic`
flag. Asking *"do we already have something that expresses this?"* reduced it to a **nature on the
existing dependency edge** (request vs operational). Atomicity became a request-layer dependency,
not a new mechanism, and the whole best_effort/all_or_nothing axis dissolved. Extending the
dependency concept was feasible, mutually beneficial (it also gave hold-all activation for free), and
*lowered* complexity — exactly the balance this tenet asks for.

**A field earns its place.** A field is surface too, and the same test applies at the smallest
scale: every field needs a genuine use case and an operational benefit. Before adding one, and when
reviewing one, ask:

1. **What operation reads it, and what does it do with it?** No reader, no field.
2. **Is it already carried elsewhere?** The four state records, provenance, the audit record,
   version control, or another entity by reference (T4). A field that restates another will
   eventually disagree with it.
3. **Can it be derived instead of stored?** A stored derivable goes stale (T2).

A consumer's choice is a spec element (Machine.VM `run_state.desired_state`). A fact that follows
from others is computed, or surfaced as a condition. An entity's lifecycle is never a second field.
Worked case: a subscription's status enum restated the four states (pending was Requested, active
was Realized), and its remaining values were a desired-state choice or derivable from the term
dates, so it had no place of its own (#653). Maintainer directive 2026-10-22 (row 108); the
field-justification sweep applies it to every class and record schema (#664).

## T8 — Adopt tools by reference: orchestrate, don't reimplement
Where a mature tool already owns a **mechanism** — building, scanning, signing, deploying, orchestrating
CI/CD — the implementation (the control plane) **wraps it as a Provider** and **never reimplements it**. This is the
tool-level twin of T5 and T7: T5 keeps the data model from re-expressing an external *standard*'s schema;
T7 keeps it from coining a redundant *primitive*; T8 keeps the *implementation* from rebuilding a *mechanism*
a best-of-breed tool already provides. The **naturalization boundary** (DCM ADR-023) is the wrap point — a
Provider translates generic intent into the tool's native form and reports realized state back, so the tool
stays swappable and the substrate stays generic. **This is an active review gate, not advice:** a proposal
for the control plane to directly build / scan / sign / deploy must show that no existing tool can be wrapped
as a Provider. Otherwise the finding is "wrap it, don't build it". The control plane's value is the layer
no single tool owns: the **cross-tool intent** and the **estate / realized graph**. Litmus — *does a mature
tool own this mechanism?* → Provider-wrap it; *does anyone own the cross-tool intent + estate graph?* → no →
that's ours.


## T9 — The substrate never translates into a provider's native spec

UDLM data crosses the provider boundary in UDLM form; **naturalization into a provider's
native format happens at the provider edge, never in the substrate** (the control plane implementation
records this as DCM ADR-023). The substrate carries conformant data in and conformant data out —
it has no per-provider translation layer, so providers stay interchangeable and the data
model stays free of any provider's vocabulary. The narrative *why* is
[`docs/spec/foundations/context-and-purpose.md`](../foundations/context-and-purpose.md) §7.1.

---

**Consequence — what a UDLM spec contains and doesn't.**
- **Contains:** identity, versioning, the four-state shape, typed `spec` fields with *declarative*
  constraints (JSON Schema `if/then` · `dependentSchemas` · `enum` · bounds, plus declarative markers
  like `createOnly`), typed `outputs`, and typed relationship edges.
- **Does not contain:** embedded expression languages, transforms, computed values, or any executable
  behavior. Everything dynamic is a **Policy** evaluated by the control plane and written to the audit log.

See `cross-cutting-requirements.md` for the pillar requirements these tenets serve, and
`registry/SPEC-DESIGN-REQUIREMENTS.md` for the per-entity authoring rubric.
