# UDLM — The Four States

**Related Documents:** [Context and Purpose](context-and-purpose.md) | [Entity Relationships](entity-relationships.md) | [data stores](../contracts/storage-providers.md) | [Audit, Provenance, and Observability](../contracts/audit-provenance-observability.md)

> The three foundational abstractions — Data, Provider, and Policy — are defined in
> [foundations.md](foundations.md).
>
> The Data abstraction — four lifecycle stages and their storage models

---

## In one breath (start here)

An entity's life is tracked as **four parallel records — not four sequential stages.** Each answers a
different question, and they coexist:

- **Intent** — *what the consumer asked for* (immutable, the raw declaration).

- **Requested** — *what was approved and dispatched* to a provider (assembled + policy-processed + provider chosen).

- **Realized** — *what the provider actually built* (provider-confirmed, with the real IPs/IDs it added).

- **Discovered** — *what is observed to exist right now* (ground truth, refreshed each discovery cycle).

All four share **one Entity UUID** (§3), so the whole story links. **Drift** is simply *Realized and Discovered
disagreeing* (§6). An entity may enter **intent-first** (declare → build) or **discovered-first** (a racked
server inventoried, then adopted) — same UUID either way.

```mermaid
flowchart LR
  C([Consumer]) -->|declares| I[Intent<br/><i>what was asked</i>]
  I -->|assemble · policy · pick provider| R[Requested<br/><i>what was approved</i>]
  R -->|validate-and-reserve → commit| Z[Realized<br/><i>what was built</i>]
  PR([Provider / infra]) -.->|discovery cycle| D[Discovered<br/><i>what exists now</i>]
  Z -. compare .-> D
  D -->|disagree ⇒| DR{{Drift}}
  BF([Brownfield asset]) -.->|discovered-first, then adopt| D
  classDef s fill:#dbeafe,stroke:#2563eb,color:#111
  class I,R,Z,D s
```

The rest of this document is the detailed contract for each record; §2.6 traces one concrete entity through all four.

---

## 1. Purpose

The four states are the foundational model for how UDLM tracks the complete lifecycle of any resource or service. Every entity exists in one or more of these states simultaneously. The states are not sequential stages — they are parallel, independently maintained records that together provide a complete, auditable picture of what was requested, what was approved, what was built, and what actually exists.

The four states answer four distinct questions:

| State | Question Answered | Data Domain |
|-------|------------------|-------------|
| **Intent State** | What did the consumer ask for? | Commit Log (intent) — append-only, immutable |
| **Requested State** | What was approved and dispatched to the provider? | State Store (requested) — append-only, immutable |
| **Realized State** | What did the provider actually build? | State Store (realized) — versioned snapshots, `is_current` flag |
| **Discovered State** | What is observed actually existing right now? | Discovered stream — ephemeral, refreshed per discovery run |

> **Store note:** Stores are defined by CONTRACT, not technology ([data-model-core](data-model-core.md) §6, ruling D1). The four states bind to conforming stores per profile and sovereignty/tenancy policy — a single PostgreSQL-compatible database at `standard`/`prod` (the reference implementation), git as a conforming carrier at `homelab`, and per-tenant/zone store instances, WORM audit tiers, or accredited substitutes at `fsi`/`sovereign`. The concrete storage mechanics are implementation architecture (see control-plane architecture documentation).

---

## 2. State Definitions

### 2.1 Intent State

The **Intent State** is the immutable record of a consumer's original declaration. It is captured at the moment a request is submitted — before any layer assembly, before any policy evaluation, before any provider selection.

**Characteristics:**

- Immutable once created — the consumer's original intent is never modified

- Stored in a profile-bound Commit Log per the [D1] contract — append-only, versioned, tenant-isolated; git is the conforming carrier at `homelab` and the PR-based ingress at `standard`/`prod`

- Fully versioned — every revision of an intent is traceable

- The entity UUID is assigned at Intent State creation — it follows the entity through all subsequent states

**When created:** Every request submission, every rehydration operation, every drift remediation authorization

**Content:** The consumer's raw declaration in UDLM format — what they want, not what will be built

### 2.2 Requested State

The **Requested State** is the fully assembled, policy-processed, provider-ready payload. It is produced from the Intent State by request assembly — after layer assembly, after all policy evaluation, after provider selection.

**Characteristics:**

- Immutable once created — a new Requested State is created for each request cycle

- Stored in a profile-bound State Store per the [D1] contract — committed, versioned

- Contains the complete assembled payload with full field-level provenance

- Contains the results of all policy evaluations — which policies ran, what they did, what they locked

- Contains provider selection — which provider will realize this request

- Is the authoritative record of what was instructed to be built

**When created:** After Intent State approval, after successful policy processing

**Content:** The complete assembled payload in UDLM format, with full provenance chain, policy evaluation results, provider selection, and override control metadata

### 2.3 Realized State

The **Realized State** is the provider-confirmed record of what was actually built. It is the denaturalized result of the provider's execution, translated back to UDLM format.

**Characteristics:**

- Write-once complete snapshots — each Realized State record is a full entity state, never modified after writing

- Every Realized State record is traceable to exactly one Requested State record — no exceptions

- Contains provider_specific details not in the Requested State — assigned IPs, generated passwords, actual storage sizes, provider-internal IDs

- Is the authoritative record of what actually exists

- Drift is detected by comparing the most recent Realized State snapshot against Discovered State

- Carries a supersession chain — each snapshot knows which snapshot it superseded and which superseded it

**Three write sources (all require a corresponding Requested State record):**

| Source | Requested State record type | Example |
|--------|---------------------------|---------|
| Initial implementation | `initial_implementation` | Consumer provisions a new VM |
| Consumer update request | `consumer_update` | Consumer patches an editable field |
| Provider update notification | `provider_update` | Provider reports an authorized state change (auto-healing, maintenance) |

**What does NOT write to the Realized store:**

- Drift detection — drift only compares, never writes

- Discovery cycles — discovery writes to the Discovered stream only

- Unsanctioned provider changes — these are drift events until evaluated and explicitly approved

**When created:** When a provider confirms implementation of any authorized request (initial, consumer update, or approved provider update notification)

**Content:** Complete entity state snapshot in UDLM format, with provider-added fields, full field-level provenance including provider attribution, and supersession chain references

### 2.3a Implementation is two-phase — validate-and-reserve, then commit

The transition from Requested State to Realized State is **not a single dispatch** — it is **two-phase:
validate-and-reserve, then commit** ([ADR-011](../../adr/ADR-011-validate-and-reserve.md)). What the data
model fixes is **the guarantee and the artifacts, not the procedure**: nothing is built until the whole
request is validated and reserved. *How* an implementation gets there is control-plane runtime (below).

**The contract (data model):**

- **A reservation is a first-class, TTL'd artifact.** A reserve validates the request against a provider's
  capacity/identity/policy and **holds** the result. It yields a **`reservation_hold_uuid`** plus the
  provider's **computed realize-time facts** (a reserved placement's port, a reserved address). Both are
  recorded in the Requested-state resolution (`reservation_hold_uuid` in `placement.yaml`,
  `docs/spec/foundations/service-dependencies.md` §11), so the whole reserved graph is **auditable before commit**. A
  reserve **builds nothing** and writes **no** Realized State.

- **Reserved facts feed dependents.** A dependency whose criteria derive from a parent's realize-time state
  (`fulfillment: provider`, DCM ADR-009) is satisfiable from the parent's *reserved* facts — nothing is built
  to resolve the graph.

- **Commit is all-or-nothing at a barrier.** Nothing commits until **every** reservation in the effective
  graph is held-and-valid **and** all applicable policy (placement, governance-matrix, cycle, quota) is
  green against the **fully reserved** graph. Commit is the only phase that mutates infrastructure and
  writes Realized State (§2.3).

- **Release is a hold-drop, not a teardown.** Any held reservation not committed is released — on
  validation failure, cancellation, or hold-TTL expiry — and because reserve built nothing, there is no
  orphaned resource to compensate.

- **No sixth lifecycle state.** `lifecycle_state` stays on its five canonical values; an active hold is a
  `RESERVATION_HELD` **`status.conditions`** overlay (§2.5), not a state.

**The mechanism (implementation / the control plane).** *How* an implementation reaches a consistent
set of holds is implementation architecture, specified by ADR-011 /
[ADR-006](../../adr/ADR-006-convergence-control-model.md) and control-plane docs, not by this data
model. That covers the reserve→recompute-dependents **reconciliation loop**, its multi-round
negotiation and iteration to a fixed point, the re-entrant convergence it runs inside, and its
terminal conditions (`RESERVE_QUERY_ALL_EXHAUSTED`, `RESERVATION_RECONCILE_STALEMATE`). A peer that
upholds the guarantee and the artifacts above conforms, however it converges. Policies that opt into
that loop (`reconciliation.participates`, policy-contract §7.6) re-evaluate as reserved facts land;
others evaluate once at the commit barrier.

### 2.4 Discovered State

The **Discovered State** is what is observed actually existing through active discovery — polling providers, querying infrastructure APIs, interrogating resources. It is the ground truth of what physically exists, independent of what the model believes exists.

**Characteristics:**

- Append-only snapshot stream — each discovery cycle produces a new snapshot

- Ephemeral — recent history retained, older snapshots archived or discarded

- High-frequency and machine-generated — not appropriate for human review

- Consumed by drift detection (comparing against Realized State) — one of the two roles of the dual-role model below

- May contain resources that were never provisioned — brownfield resources discovered for ingestion

**When created:** On every discovery cycle, on demand for specific entities

**Content:** Raw discovered resource state in UDLM format, with discovery metadata (timestamp, discovery method, provider interrogated)

**Raw / unallocated resources (discovered-first entry).** A resource MAY exist with **only** its Discovered State populated and **no Intent** — a freshly racked server, a spare drive, any brownfield asset that physically exists but has not been allocated. This is the **discovered-first** lifecycle entry, the peer of intent-first (declare → realize): the estate ingests the raw resource purely for **inventory and tracking**, with Discovered records and no Intent (that is what unallocated means). The resource is later **adopted** — an Intent is attached (allocation / brownfield ingestion), moving it into the managed lifecycle — and adoption **preserves the Entity UUID** (§3), so all inventory history accrues to the same entity. Adoption is its own lifecycle operation, `adoption` (policy-contract §2.2). A policy decides whether the observation counts and who owns it, and a provider claims it (DCM ADR-017). The intent is fitted by a dry run and approved before anything is acted on (ADR-030).

**Discovered has a dual role (DCM ADR-017 Decision A, #222).** Discovered is (1) the **ephemeral per-cycle snapshot stream** consumed by drift detection, *and* (2) a **durable, per-UUID entity inventory** — the source of truth for *what exists*. That inventory includes discovered-but-**unclaimed** resources (no provider attached). These are one domain, not two stores: the durable inventory record is the latest reconciled observation per entity; the snapshot stream is its history. The durable-inventory role is exempt from snapshot-stream retention ceilings; the reconciled inventory record persists until claim or retirement ([data-model-core](data-model-core.md) §3). **Unclaimed = inventoried, not managed** (queryable, excluded from lifecycle operations). A provider claim/adoption moves the entity Discovered → Realized preserving its UUID. A long-lived unclaimed resource is surfaced as visible inventory debt — its age is the signal; claiming or retiring it is the estate's decision (advisory best practice, never an imperative). Multiple discovery sources correlate to ONE entity via `correlation_ids` (entity-view.schema.json; every discovery source MUST emit them). See [SPEC-DESIGN-REQUIREMENTS](../../../registry/SPEC-DESIGN-REQUIREMENTS.md) §28 and `registry/common-elements.md` §6.

**A sweep sees edges as well as fields (RHY-007).** A probe on a host sees which domains run on it;
a probe in a guest sees the WWN of the disk passed through to it. An LLDP walk sees which switch
port a NIC is cabled to. These are observations of the same standing as a discovered field, and they
ride the discovered record as `dependencies` — with one difference in shape that is the whole rule.
An observed edge names its target by the **natural key the probe read** (`target_key`: a
`correlation_ids` scheme and value — a libvirt domain UUID, a WWN, a MAC, a chassis id). A compound
key such as a switch port uses a scheme that names the compound. **A key that is unique only within
a scope carries the scope in its value**, rooted at the isolation domain the probe observed it in.
Two VLAN 100s or two 198.51.100.0/24s coexist on purpose exactly when they sit in different domains
(row 118). So a segment is `segment_id: <observer>/<domain>/<id>`: the observing device's own key,
then the bridge domain, VRF, bridge or overlay, then the tag or VNI. An observer-rooted key is an
**observation, never an identity**: a VLAN trunked across three switches is seen as three keys, one
per chassis, and nothing in them says they are one broadcast domain. Working that out from LLDP
neighbours and trunk tag lists is the fabric controller's knowledge, and it breaks under tag
translation, QinQ or a deliberate duplicate, so UDLM never infers that two observer keys name the
same VLAN (row 119). A VLAN record's identity is its owning provider's own identifier, `provider_id`
(a fabric controller's network id); the record lists the observer keys that resolve to it. A fabric
with no provider reporting its VLANs has no authoritative VLAN identity, and an observed edge stays
key-only until a provider-backed record claims its key, which is a valid state, not a
failure. A bridge or overlay a host owns is keyed at the host, because there the host is the
provider. A subnet is `subnet_prefix: <segment>#<cidr>`, with `gateway_mac`, the MAC that answers
the gateway address, as a second key that separates a masqueraded test copy from the original. A
record MAY carry several keys; resolution matches on what it has and refuses a tie as `ambiguous`
rather than merging on a guess, the same refusal a reference gets (URF-004). Resolving that key to
an entity is the control plane's act, not the sweep's: `target_uuid` is present once the key has
matched an entity and absent until then. An unresolved observed edge is a true observation the sweep
writes anyway. It is the signal that something exists which no record yet names (the durable
inventory role above), reported by the estate gate, never refused. Resolution is not disclosure:
`target_uuid` is written only where the resolved entity is visible to the record's tenant — the same
tenant, or another tenant under a grant the edge names (`CTX-010`). A key that resolves across a tenant boundary
with no grant leaves the edge key-only and raises a finding (ADR-060) for the platform, because a
UUID in a tenant's record tells that tenant the entity exists. This is why a provider never supplies
a UUID for an observed edge: it would need the estate's key→entity index, which is exactly the
cross-tenant knowledge it must not hold. A provider names UUIDs only where the control plane issued
them to it. That happens as the executor of a request (the resolved edges in its dispatch slice,
echoed on the realized record). It also happens as the owner of a composition whose constituents the
control plane expanded on its behalf, in the parent's tenant and under the parent's authority
(`template-composition-model.md` §5.1). A dependency a provider needs in order to realize is
declared on the type (`DEP-014`) and resolved before dispatch. A provider may also **originate a
request of its own** when realizing calls for another provider's offering (a VM provider whose pool
is full requests raw storage). It requests substrate *it* owns, in its own tenant and under its own
authority. The link to the consumer's request is cause, never authority — `caused_by_request`, not
`root_request_uuid` (`PRV-012`, `DEP-018`; register row 080). The UUIDs it then knows are, again,
ones the control plane issued to it as the requester. And it carries **no declared semantics**: no
`requirement`, `relation`, `bound_field` or `target_field` — a probe sees that a disk is in a host, not
what the host is allowed to do without it. Those belong to the requested record (placement) and the
realized record (the provider), and the two lists are what drift compares (§6): a requested
`contained_by` one host and an observed `contained_by` another is a placement that moved. An edge a
probe cannot key-match is an inference, not an observation, and enters the estate as intent — by
claiming — never on a discovered record.

### 2.5 Recovery Conditions — a `status.conditions` overlay, NOT lifecycle states

**Recovery and health are `status.conditions`, not lifecycle states** ([data-model-core](data-model-core.md) §3): `lifecycle_state` never leaves its five canonical values (`Intent → Requested → Realized ↔ Discovered` + `Decommissioned`). When the normal provisioning lifecycle encounters timeouts, cancellation failures, or partial realization on an Resource, the situation is expressed as a **condition type** on the entity's `status.conditions` (entity-view.schema.json `status`) — an overlay on whatever lifecycle state the entity is in. Conditions are governed by Recovery Policies.

| Condition type | Meaning | Entry Trigger |
|----------------|---------|--------------|
| `TIMEOUT_PENDING` | Dispatch timeout fired; cancellation sent to provider | `DISPATCH_TIMEOUT` recovery trigger |
| `LATE_REALIZATION_PENDING` | Provider responded after timeout; NOTIFY_AND_WAIT active | `LATE_RESPONSE_RECEIVED` recovery trigger |
| `INDETERMINATE_REALIZATION` | State ambiguous; drift detection resolving | `DRIFT_RECONCILE` recovery action |
| `COMPENSATION_IN_PROGRESS` | Compound service rollback underway | `PARTIAL_REALIZATION` trigger |
| `COMPENSATION_FAILED` | Rollback itself failed; orphaned resources possible | Compensation step failure |

The complete recovery-condition machine and Recovery Policy model — how an implementation drives these conditions — is implementation concern; see control-plane operational model. They never extend the lifecycle enum.

---

## 2.6 A worked example — one VM through the four states

To make the records concrete, here is a single `Machine.VM` (entity UUID `…a1b2`) as it moves
through the lifecycle. Each state is a **separate, immutable record**; the shared UUID links them. Field
values are illustrative — the normative shapes are the resource-type spec + `registry/state-record.schema.json` (§2.7); `entity-view.schema.json` is the merged read model.

| State | The record (illustrative) | Who wrote it |
|-------|---------------------------|--------------|
| **Intent** | `{entity_uuid: …a1b2, resource_type: Machine.VM, cpu: 4, memory: 16GiB, network: "app-tier"}` — the consumer's raw ask, nothing added. | consumer (PR / API ingress) |
| **Requested** | the Intent, **assembled**: org-default image + tags layered in, policy results recorded (sovereignty zone resolved, quota green), **provider selected** (`kubevirt-prod`), and a `reservation_hold_uuid` from validate-and-reserve. **Nothing is built yet.** | assembly + policy (the control plane) |
| **Realized** | provider-confirmed **after commit** — everything above **plus the provider's facts**: `ip: 198.51.100.20`, `vm_id: kv-9f3c`, actual disk `20GiB`. A write-once snapshot, traceable to exactly one Requested record. | provider → denaturalized to UDLM |
| **Discovered** | a later discovery cycle observes the VM running at `198.51.100.20`, correlated to `…a1b2` via `correlation_ids`. It **matches** Realized → **no drift**. | discovery |

**The point the example makes:**

- Each state is a *different question about the same entity*, held as its own record — not one object mutated in place.

- The transition Requested → Realized is where **two-phase reserve/commit** (§2.3a) sits: the `reservation_hold_uuid` proves the whole graph was reservable *before* anything was built.

- If a later discovery saw `ip: 203.0.113.9` while Realized still said `198.51.100.20`, that mismatch **is drift** (§6) — Discovered never overwrites Realized; it only compares.

- Had this VM been a pre-existing server instead, it would enter **Discovered-first** (§2.4) with Discovered records only, then gain an Intent on adoption — same UUID, story running the other direction.

## 2.7 The record of each state

Each state is its own record. That is what §2.1–2.4 have said from the start, and it is now the
schema too: `registry/state-record.schema.json` (ruling 071) defines one closed record shape with
four kinds — `intent_record`, `requested_record`, `realized_record`, `discovered_record` — dispatched
on `record_type`. Four different parties write four different records; nobody writes another's,
and nobody edits one.

**What every record carries — the envelope.**

| Field | Plain meaning |
|---|---|
| `entity_uuid` | the thing the record is about; assigned at intent, never changes; what every edge points at (§3) |
| `record_uuid` | this record; time-ordered (RFC 9562 v7), so a state's stream sorts by identity |
| `state`, `record_type` | which of the four this is (`Realized`; `realized_record`), said twice so a reader and a dispatcher agree |
| `generation` | which request cycle it belongs to |
| `supersedes` | the record it replaced in the same state's stream — the supersession chain §2.3 asks for |
| `tenant_uuid`, `resource_type`, `type_version`, `type_ref` | who owns the entity and what class it is, pinned |
| `at`, `time_source` | when, and by which clock |
| `integrity` | the record's own tamper-evidence link (ADR-059), per record |
| `intent_ref` / `requested_ref`, with `intent_ref_head` / `requested_ref_head` | the record this one was built from — requested names its intent, realized names its requested — by identity, and by bytes when that record is sealed. The map from intent to realized runs along these references, never along the chain (`audit-provenance-observability.md` §2.5, TRN-001..003) |

**What each kind carries — the body.**

| Kind | Carries | Written by |
|---|---|---|
| intent | the fields as written; who wrote each one | the consumer |
| requested | the root request it was expanded for (`root_request_uuid`, DEP-015 — a root names itself) and, on a request one provider made to another, the consumer's request that caused it (`caused_by_request`, DEP-018 — provenance, never authority); the fields after assembly and policy; the layers applied and the contributions left unapplied (`assembly`); the policies evaluated and what each decided (`policies`); the fulfillment status when a request is refused or blocked; the intent it came from (`intent_ref`); the edges placement resolved | the control plane |
| realized | the fields as built; the outputs other things bind to; which provider instance built it (`provider`, a reference, not a string); health; placement; the natural keys discovery recognizes it by; the requested record it realizes (`requested_ref`) | the provider |
| discovered | what a sweep saw — fields, outputs, and the edges it observed, each named by the natural key the probe read (RHY-007) — and which keys matched it to the entity | discovery |

**Four consequences.** A realized record stands alone: a load balancer, a rebuild, an inventory
reads it and nothing else. Drift is a comparison — the latest discovered record against the latest
realized one (§6) — not a field on a record. And the merged "entity as it flows through the four
states" shape (`entity-view.schema.json`) is a **read model** assembled from the four records
for a dashboard or a person; it is never written. Where the merged schema kept an `ownership`
block to referee several writers on one document, the per-state records need none: one author
each.

And the map between the states is checkable: every field that differs between a record and the
record it references is attributed in that record's `provenance`, or the gate fails. An unknown
change cannot enter the chain of records (TRN-001; `audit-provenance-observability.md` §2.5).

Worked example: `registry/examples/example-vm-app01-{intent,requested,realized}-record.yaml`, one
VM as three records sharing one `entity_uuid`. Enforced: `RHY-006` — a folded record fails CI.

---

## 3. The Entity UUID — Universal Linking Key

Every entity has a single UUID assigned at Intent State creation. This UUID is the universal key linking the entity across all four states and all stores:

```
Commit Log (intent):     records keyed by entity_uuid
State Store (requested):  records keyed by entity_uuid
State Store (realized):   snapshot stream keyed by entity_uuid
Discovered stream:        snapshot stream keyed by entity_uuid (matched via provider labels)
Audit Store:              all provenance events indexed by entity_uuid
```

Given an entity UUID, the complete history of that entity can be reconstructed across its entire lifecycle — from the consumer's original intent through every state transition to the current discovered state.

---

## 4. The Data Domain Model

All four states are distinct data domains, each with specific immutability rules and access patterns. These immutability contracts are part of the data model; any conforming store binding MUST satisfy them (the concrete enforcement mechanism is implementation architecture — see control-plane architecture documentation for the reference PostgreSQL implementation).

| Domain | Immutability contract |
|--------|----------------------|
| **Intent** | Append-only — a new intent creates a new record; previous intents are never modified. Tenant-isolated. |
| **Requested** | Append-only — each policy evaluation produces a new version with full provenance. Tenant-isolated. |
| **Realized** | Versioned snapshots — each state change creates a new record; exactly one is current per entity. Tenant-isolated. |
| **Discovered** | Ephemeral snapshot stream — each discovery run produces fresh snapshots; grouped per discovery run. Tenant-isolated. |

**Audit records** are stored as leaves of an **RFC 9162 (Certificate Transparency v2.0) Merkle tree** — per-leaf signatures, signed tree heads, O(log n) inclusion and consistency proofs (ruling D2; see [universal-audit](../contracts/universal-audit.md) `AUD-006`) — append-only with per-entity chain sequence numbers. The Merkle audit model is the data-model audit contract; its storage binding is implementation architecture.

**The Realized snapshot model — snapshots, not deltas.** The Realized domain uses a **snapshot model**: each record is a complete entity state, not a delta. This makes rehydration a direct lookup rather than an event replay, and makes point-in-time queries ("what was the state on March 15?") direct lookups. The authoritative snapshot shape is the realized record in [`state-record.schema.json`](../../../registry/state-record.schema.json) (§2.7): `entity_uuid`, `record_uuid`, `requested_ref` — mandatory, never nullable — `generation` and `supersedes` for versioning, complete `fields`, `outputs`, and the realizing `provider`. [`entity-view.schema.json`](../../../registry/entity-view.schema.json) is the merged read model; it is never written.

---

## 5. Rehydration

Rehydration is using a previously stored state record as the starting point for a new request — for DR, cloning, environment refresh, or replacing a failed resource. It is **not** a shortcut around governance. The estate's declared touch-trigger stance (ADR-045 §8 — adopt-on-touch, offer-on-touch, or provenance-until-explicit, declared once as a policy clause) decides which policy revisions govern the replay, with adopt-current the common default. RHY-001's floor (§5.3 — tenancy, sovereignty, cross-tenant authorization always current) applies under every stance.

**Rehydration adds almost nothing to the data model.** It is an *operation over data UDLM already carries* — replay a stored **Intent / Requested / Realized** record through the **dependency graph** (which supplies the correct order). The entity's identity is preserved on a **restore in place** and re-established on a **rebuild** (§5.2). UDLM contributes only the three irreducible things below; *how* an implementation runs the replay — placement re-evaluation, policy-version pinning, leases, concurrency, the tenancy-conflict pause — is implementation concern (see control-plane operational model, `docs/flows/uc-10-dynamic-rehydration.md`).

### 5.1 Sources — the three stored states

A rehydration starts from any of the three stored states; this is not new structure, just the four-state model read backwards:

| Source | What is replayed | Typical use |
|--------|------------------|-------------|
| **Intent** | the raw declaration, through current layers | upgrade to current standards, environment refresh |
| **Requested** | the assembled, policy-processed payload | reproduce close to the approved spec |
| **Realized** | the provider-confirmed state (provider_specific fields stripped) | exact DR / clone / replace a failed resource |

### 5.2 Preserved identity + lineage

Identity behaves in one of two ways, by scenario — mirroring the rehydration **modes** (§5.3):

- **Restore in place** (the *Faithful* mode — the same resource returns on its provider). The entity **UUID is preserved**; only the **provider-side identifier** changes (recorded on the record in `provider_entity_id_history`, `REHYDRATE` audit action). Every external reference (CMDB, cost attribution, audit, relationships, dependency declarations) is by UUID, so preserving it keeps them valid.

- **Rebuild from intent** (the *Provider-Portable* mode — the original is gone, e.g. its provider is offline, so the workload is re-realized elsewhere). The replacement is a **new entity with a new UUID**; dependents are re-pointed to it as the dependency graph replays.

In both cases lineage rides the general provenance model: `rehydration` is a provenance `source.kind`, and the new Intent carries `rebuilt_from` (`source_record_uuid`, and `source_store` when it is elsewhere) for the record it was rehydrated from. So a rebuild's new UUID stays traceable to what it replaced. **The data model needs no separate rehydration-history structure**: it is reconstructable from provenance plus the `REHYDRATE` audit trail.

### 5.3 The two invariants

Everything genuinely data-model about rehydration reduces to two rules:

| Rule | Statement |
|--------|------|
| `RHY-001` | Tenancy, sovereignty, and cross-tenant authorizations always use **current** policies during rehydration — they cannot be pinned to a historical version (only resource-configuration policy may be pinned). |
| `RHY-005` | On a **restore in place** (Faithful mode) the entity **UUID is preserved** and only the provider-side identifier changes (recorded in `provider_entity_id_history`). A **rebuild** (Provider-Portable mode — the original is gone) is a **new entity with a new UUID**, kept traceable to its source by lineage (§5.2). Rehydration is transactional either way — a failed target leaves the pre-rehydration state intact. |
| `RHY-006` | **One record per state — never a folded record.** An entity's four states are stored as four separate records (`registry/state-record.schema.json`), each written once by one party and superseded, never edited. A document carrying a `states` block is the **entity view** — a read model assembled on demand (`registry/entity-view.schema.json`) — and MUST NOT be authored, stored, or validated as a record; the only authored view is the worked example `registry/examples/orders-db.json`. `drift` and `ownership` are never stored on any record. Gate: `tests/check_state_records_only.py` (SRO-001/002/003). |
| `RHY-007` | **An observed edge is a discovered fact and rides the discovered record.** A `discovered_record` MAY carry `dependencies` for edges a sweep saw. Each names its target by the key the probe read (`target_key`: a `correlation_ids` scheme + value; a compound key uses a scheme that names it). The control plane resolves the key: `target_uuid` is present once resolved and absent until then; an unresolved edge is written and reported by the estate gate, never refused. `target_uuid` is written only where the record's tenant may see the target (same tenant, or a grant the edge names, `CTX-010`); otherwise the edge stays key-only and the resolution is a finding (ADR-060). A provider never supplies a UUID for an observed edge; it knows only UUIDs the control plane issued to it (its dispatch slice, a composition expanded for it — `template-composition-model.md` §5.1 — or a request of its own, `PRV-012`/`DEP-018`). `requirement`, `relation`, `bound_field` and `target_field` are refused on a discovered record; `target_key` is refused on intent, requested and realized records. Drift compares the requested/realized list with the observed one (§6). An edge no probe can key-match is intent, entered by claiming. Schema: `registry/state-record.schema.json` (discovered `allOf`); view: `entity_view.py` folds `dependencies` realized → requested → discovered. |
| `RHY-009` | **A MAC address used as a natural key is compared in canonical form: lowercase, with colons.** A `correlation_ids` or `target_key` value with scheme `mac` or `gateway_mac` may be written in any spelling of a MAC: `52:54:00:AB:12:34`, `52-54-00-ab-12-34` or `525400ab1234`. Matching merges two observations only when their keys are equal, so a reader puts each key in canonical form (`52:54:00:ab:12:34`, `registry/tools/natural_key.py`) before it compares; otherwise one machine would become two entities. A value that is no MAC is refused. A provider's own outputs (`mac_addresses`) keep the spelling it read, in any form `common-elements.schema.json#/$defs/mac_address` accepts. Rows 191 and 205: upstream released the key with no spelling rule, so requiring the canonical spelling waits for the next major. |

*The rest is implementation/policy, not data model, and lives in control-plane operational model. The placement × policy-version **"modes"** (Faithful / Provider-Portable / Historical) are operational request flags; **`min_auth_level`** rehydration constraints are an authorization policy. The pipeline, leases, TTL, concurrency, and PENDING_REVIEW pause are runtime.*

---

## 6. Drift Detection

Drift is the difference between what the model believes exists (Realized State) and what actually exists (Discovered State). The drift-detection **runtime** — the comparison cycle, the drift-response actions (the closed action vocabulary is defined once in `docs/spec/foundations/resource-service-entities.md` §3), and their evaluation — is implementation concern (see control-plane operational model). The **drift record shape and severity model** are data model:

A drift record carries `entity_uuid`, `drifted_fields: [{field_path, realized_value, discovered_value}]`, `discovery_timestamp`, and `drift_severity`.

### 6.1 Drift Severity Classification

Drift severity uses the canonical enum **`minor | significant | critical`** ([data-model-core](data-model-core.md) §7, ruling D6) — every drift-severity grading anywhere in the spec resolves to one of these three values. Severity is the highest tier that applies across three independent tiers:

**Tier 1 — Field criticality (declared in the Resource Type Specification):**

```yaml
resource_type_spec:
  fields:
    display_name:      { drift_criticality: minor }        # non-functional change
    cpu_count:         { drift_criticality: significant }
    memory.size:         { drift_criticality: significant }
    security_group_ids: { drift_criticality: critical }    # security-relevant change
    firewall_rules:    { drift_criticality: critical }
```

**Tier 2 — Profile/layer magnitude thresholds:** a `drift_severity_thresholds` layer may upgrade severity by percentage-change or changed-item-count (e.g. >50% change upgrades `significant` → `critical`).

**Tier 3 — Provider and consumer injection:** providers may *suggest* severity in update notifications (raise only); consumers may *override* sensitivity on specific entities (raise or lower, profile-permitting).

**Resolution rule:** the highest severity across all three tiers wins. Provider injection can raise but not lower the Tier 1/2 result; consumer injection can raise or lower (entity owner controls their own resource's sensitivity). For **multi-field drift**, the overall severity is the highest among all drifted fields. **Unsanctioned changes** are always elevated one level above the resolved result.

### 6.2 Unsanctioned Changes

An **unsanctioned change** is a change made directly to a resource without a corresponding request — any Discovered State field value that differs from Realized State with no Requested State record explaining it. It is a data-model category (a discovered delta with no request provenance); how an implementation detects and responds to it is operational.

---

## 7. Open Questions

| # | Question | Impact | Status |
|---|----------|--------|--------|
| 1 | Should the entity UUID be preserved or regenerated on rehydration? | Entity identity | ✅ Resolved — by scenario: a **restore in place** preserves the UUID (provider-side ID changes, recorded in `provider_entity_id_history` + the REHYDRATE audit trail); a **rebuild** (original gone) is a new entity with a new UUID, kept traceable by lineage; transactional either way (RHY-005, §5.2) |
| 2 | Should the Discovered stream retain full history or only a configurable window? | Retention | ✅ Resolved — snapshot-stream retention is profile-governed (operational); the durable per-UUID inventory record is exempt and persists until claim/retirement |

---

## 8. Related Concepts

- **data store** — the formal provider type for all stores

- **Entity UUID** — the universal linking key across all four states

- **Rehydration** — using a prior state record as the starting point for a new request (data-model aspects here; runtime in control-plane operational model)

- **Provider-Portable Rehydration** — rehydration with provider selection re-evaluated

- **Drift Detection** — comparing Realized State against Discovered State

- **Unsanctioned Change** — a discovered resource modification with no corresponding request

---

*Part of the UDLM specification. For contributions see [CONTRIBUTING.md](../../../CONTRIBUTING.md).*
