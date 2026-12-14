# UDLM — Entity Relationships

**Related Documents:** [Context and Purpose](context-and-purpose.md) | [Class Tiers](class-tiers.md) | [Resource/Service Entities](resource-service-entities.md) | [Service Dependencies](service-dependencies.md) | [Resource Grouping](resource-grouping.md) | [Information Providers](../contracts/information-providers.md)

> **Maps to: Data + Policy.** Data: the edges on records. Policy: lifecycle policy and cross-tenant
> authorization. The three abstractions are defined in [foundations.md](foundations.md).

---

## 1. Purpose

One relationship model serves every case: two Resource/Service Entities, an entity and external
business data, entities at the service-definition level. There is no separate binding mechanism
for storage, no separate dependency-graph structure, no separate business-data association. The
authoritative edge model is [data-model-core §4](data-model-core.md); the relation vocabulary and
its rules (`REL-001..003`) are [common-elements §9](../../../registry/common-elements.md); the
machine shape is `dependencies[]` in `registry/state-record.schema.json` (the view carries the same block by reference). This document owns
what builds ON that model: the cross-tenant rules (`XTA-*`), the allocated- and shared-resource
operational models, relationship lifecycle policies, the declaration tiers, bundled expansion,
notification traversal, and the graph itself (`ERL-*`, `REL-005+`).

**Why relationships exist at all.** Relationships are not bookkeeping — they are what lets the control plane act on a system instead of a pile of independent resources. From the graph the control plane **auto-resolves dependencies** (a VM that `requires` a network triggers the network's provisioning) and **orders lifecycle operations** (build, suspend, destroy, and rehydrate in dependency order). It computes **blast radius** (what is affected if this entity changes state), and rolls up cost and ownership. Without the relationship the platform cannot sequence or reason about impact; the relationship is the price of that automation.

**Users should rarely hand-write relationships.** The common case is **inferred**, not authored. A class declares its standard relationships once as templates (§10.1); when a consumer requests it, the control plane derives the edges from them (§11). A consumer only writes an explicit relationship for the **exception** — a non-standard cross-link the catalog could not know about.

---

## 2. The Relationship Record

An edge is **declared one-sided and derived two-sided**: it lives on the declaring entity's
record as a `dependencies[]` entry (`registry/state-record.schema.json`), and the inverse
reading is **computed**, never stored. Every `edge_type` has a derivable inverse, so the graph
is navigable both ways without a second record (`GRAPH-001..004`,
`tests/check_graph_integrity.py`). There is no relationship object with its own uuid, no
`direction` field, and no inverse *type* — an old `required_by` is just the inbound reading of a
`depends_on`.

**Authored by handle, resolved by uuid** (AEP-124 — author by handle, resolve at reserve): at
authoring time the target may not be realized, so the edge names it by `target_handle`; the
substrate resolves `target_uuid` at reserve. The uuid never has to be known in advance.

```yaml
# schema: state-record.schema.json
# Authored — a VM's intent, by handle (no uuids yet). Two edge_types at work:
dependencies:
  - target_handle: "storage/primary"     # its boot disk
    edge_type: depends_on
    relation: disk                       # declared by Machine.VM (REL-001), which says the VM `needs` it

  - target_handle: "business-units/payments"
    edge_type: references                # informational (derived) — no lifecycle coupling
    relation: business_unit

  - target_handle: "observability/log-sink"  # where it ships logs
    edge_type: depends_on
    requirement: wants                   # differs from the class, so the record states it (DEP-021):
                                         # brought up with the VM, never holds or fails it (service-dependencies §4)

# Resolved — the same edges at reserve, uuids filled in:
dependencies:
  - target_uuid: "<storage uuid>"        # resolved from "storage/primary"
    edge_type: depends_on
    relation: disk                       # `needs`, read from the class; never stored on the record
```

The storage entity records nothing: its inbound `depends_on` reading is derived from the VM's
declaration when the graph is traversed.

### 2.1 Which record declares an edge

The edge type fixes the direction: `A depends_on B` says A needs B, `A contained_by B` says A is
inside B, and neither has a stored reverse (ERL-002). So an edge sits on the record the fact is
about, the **dependent**. To tell which record that is, ask in order and stop at the first yes:

| # | Question | If yes | Example |
|---|---|---|---|
| 1 | Is one inside the other, so that removing the outer one removes the inner one? | The inner one declares `contained_by` | A node pool declares its `cluster`. A volume declares its `pool`. |
| 2 | Does one stop working while the other is absent? | The one that stops declares `depends_on`, or `binds_to` when what it needs is one named output (§3) | A machine declares the volume its guest mounts (`mounts_volume`). |
| 3 | Does neither order the other? | The edge is `references`, declared on the record whose own fields carry the detail | A machine declares `mounts`, because its `mounts` entry names the share. |

The declaring record is the one that changes when the fact changes, so a shared record (a host, a
pool, a share) is not rewritten each time something starts or stops using it. A relationship's
description says which record declares it and why.

Three cases look like exceptions and are not:

- **A composite lists its constituents**, and a constituent carries no back-reference
  ([entity-types](entity-types.md) §2.2). The composite is the dependent.
- **Peers** declare no edge to each other. Each declares its edge to the parent they share, and that
  two members are peers is derived from that (§5).
- **A symmetric link**, `connects_to` (`registry/common-elements.md` §7a), is declared once from
  either end. Neither end is the dependent.

**Two true statements can point opposite ways, and one is stored.** A cluster needs its control-plane machines,
and a machine built for a cluster can be called part of it. The machine is not inside the cluster in
question 1's sense: it exists before the cluster and can outlive it. Question 2 decides, and the
cluster declares `depends_on`. Two ordering edges are a cycle
(ERL-003). An ordering edge one way and a `references` edge back are one fact stored twice
(ERL-002), and the ordering edge stays: the walks read it and stop at a reference
([service-dependencies](service-dependencies.md) §6.4). GRAPH-004 finds the classes that declare
toward each other ([graph-integrity](../../guides/graph-integrity.md)).

The reverse is read, never written. It has a name only where a named walk gives it one
([service-dependencies](service-dependencies.md) §6.5).

---

## 3. Edge Model — edge_type + relation

Every edge carries two tiers, one authoritative field each (data-model-core §4, common-elements §9):

- **`edge_type`** — closed, universal: `depends_on` (with a `requirement`: `needs`, `wants` or `uses`, service-dependencies §4), `contained_by`, `binds_to` (`target_field`), `references`. Ordering, traversal, and lifecycle projection consume ONLY `edge_type` + `requirement`. Aligned with OASIS TOSCA root relationship types and ECMA-424 CycloneDX `dependsOn`.
- **`relation`** — domain tier: a name DECLARED by the pinned class (`relationships[].name`), adopted from a standard where one names the concept (RFC 8343/8345, TOSCA). A relation **refines** its edge_type and never overrides the edge_type's ordering semantics (REL-003); a consumer that does not understand a relation falls back to edge_type behaviour — the dependency graph is always a strict projection of the data.

**The inverse is derived** (§2): one edge, declared on the dependent (§2.1); the inbound reading is computed at traversal. There is no separate inverse *type*.

`references` exists so `depends_on` is never overloaded to mean "just points at" — it carries **no** lifecycle coupling, which ordering edge_types must never imply. *Example:* a VM `references` its **Business Unit** / Cost Center / Product Owner so cost rollup, ownership, and reporting work — but destroying or suspending the Business Unit must **not** touch the VM. *Example (peer):* the members of a cluster (two database replicas, two firewall HA partners) declare no edge to each other; each declares its edge to the cluster they share, and that they are peers is derived (§5). A working relationship between them that can't be derived, such as replication, is one `depends_on` per agreement that the replica `wants`, pointing at the replica it was seeded from (service-dependencies §4.4).

---

## 4. Relationship Nature (a derived axis)

**Nature is derived from the edge model, not stored as a field** (data-model-core §4). It is a reading of `edge_type`: `constituent` = `contained_by` / `constituents[]` membership; `operational` = an ordering edge_type (`depends_on` / `binds_to`); `informational` = `references`. It is retained as a vocabulary because the cross-tenant, matrix, and lifecycle rules below are stated in terms of it — but it is computed from `edge_type`, never authored independently.

Nature describes the **structural character** of a relationship — what it means for the entities involved.

| Nature | Meaning | Lifecycle Policy | Example |
|--------|---------|-----------------|---------|
| `constituent` | The related entity is a required component of this entity's definition | Required — declared on relationship | VM requires its boot disk |
| `operational` | The related entity is needed for operation but is not part of the definition | Required — declared on relationship | Web server depends on load balancer |
| `informational` | The related entity provides context or reference only — no operational dependency | Not applicable | Resource references its Business Unit |

> **`informational` is a nature reading, not a stored duplicate of `references`.** Under the derived model (this section's opening; data-model-core §4) nature is **computed from `edge_type`, never authored**: an edge is informational exactly when it is a `references` edge — the one `edge_type` that carries **no lifecycle coupling** ("track this edge but never cascade lifecycle across it"). A peer or management *relation* is expressed as a declared `relation` name **refining** a `references` edge — lifecycle-inert by construction; a peer or management concept is always a declared `relation` refining an edge_type (§3).

---

## 5. Common Patterns in the Edge Model

With nature derived from `edge_type` (§4, data-model-core §4), each `edge_type` has exactly one nature reading, so invalid
combinations are not representable. The recurring patterns:

| Pattern | Expressed as | Nature (derived) | Lifecycle policy |
|---|---|---|---|
| Core constituent (VM ↔ its boot disk) | `constituents[]` / `contained_by` | `constituent` | required |
| Operational dependency (incl. cross-tenant allocation) | `edge_type: depends_on` + a `requirement` (`needs`, `wants`, `uses`) | `operational` | required |
| Business context (Business Unit, Cost Center, Owner) | `edge_type: references` | `informational` | none |
| Cluster members / HA partners | each member's edge to the parent they share (a cluster, an HA group, a pool); no edge joins members. That two members are peers is derived from the shared parent, never stored (DRV-001). Replication between them is one `wants` edge per agreement (service-dependencies §4.4) | per edge_type | per edge_type |
| Component management authority | a declared `relation` (e.g. `manages`) refining `depends_on` or `contained_by` | per edge_type | required |
| Physical place (a host in a rack, a rack in a site) | `edge_type: contained_by` + `relation: located_in` to a `Location`; a Location nests in its parent the same way | `constituent` | none: a place does not destroy what stands in it |
| Capacity carved from a pool (a volume in a pool, a pool in a cluster) | `edge_type: contained_by` + `relation: pool` on the volume; `relation: cluster` on the pool | `constituent` | required: the pool encapsulates the volume |

**Behavioral rules:**

- Any `constituent` or `operational` relationship **must** declare a lifecycle policy (ERL-004, REL-008)

- Constituent edges are the strongest coupling — cross-tenant is prohibited (`GRP-INV-002`)

- `depends_on` with derived `operational` nature is the **allocated resource cell** — where cross-tenant allocations are modeled (§7)

- `references` with derived `informational` nature is the **business context cell** — Business Unit, Cost Center, Person relationships live here

- **Place is derived, never stored.** A thing's place is the nearest `located_in` edge up its `contained_by` chain: a VM is where its host is, and the host is where its edge says. Precision is the Location's own nesting (a slot within a rack within a site), so a finer place needs no spec change. A thing with no `located_in` edge anywhere up its chain has no place; that is a finding, not a default, and nothing infers a place from power or network.

- **The same rule derives the cluster.** A volume's cluster is the nearest `StorageCluster` up its `contained_by` chain: the volume names its pool, the pool names its cluster. A volume with no pool names its cluster directly (`provisioned_by`). One that names both, and they disagree, is a finding. Containment is how the model encapsulates: what sits inside derives from what it sits in, and nothing is restated.

---

## 6. Cross-Tenant Relationships

### 6.1 The Governing Principle

The relationship **nature** determines whether a cross-tenant relationship is permitted:

| Nature | Cross-Tenant Permitted? | Governing Rule |
|--------|------------------------|---------------|
| `constituent` | ❌ Never | `GRP-INV-002` — a non-overridable structural invariant |
| `operational` | ✅ With explicit dual authorization | REL-011 — both Tenants must authorize |
| `informational` | ✅ With the owning Tenant's named grant | CTX-010; a policy may forbid it (REL-012) |

### 6.2 A Tenant that takes part in nothing

No cross-tenant relationship is open by default. Every cross-tenant edge names the owning Tenant's grant
(CTX-010), so a Tenant that grants nothing takes part in no cross-tenant relationship. Whether a Tenant may take
part at all, and in which natures, is a policy's decision (REL-012); no field on the Tenant carries it.

```yaml
# illustrative: the stances a policy may enforce for a Tenant
# deny_all:              no relationship of any nature crosses this Tenant's boundary
# explicit_only:         every crossing names its grant (CTX-010); the model's own default
# operational_permitted: operational crossings permitted; informational ones need a grant
```

### 6.2a What the refusal looks like

Closed-by-default settles *whether* an unauthorized crossing is permitted. It leaves open what
the submitter is handed when they attempt one — and that answer decides whether the boundary is
usable. Three failure modes are available to a naive implementation, and each is worse than the
refusal it replaces.

The first is **repair**: dropping the offending edge and realizing the rest. The graph now
validates, the request succeeds, and the consumer receives a resource whose dependency is
missing — a partial realization nobody asked for, discovered later as a runtime failure. The
whole intent is refused instead; a hard dependency is a required part of the declaration, and
removing a required part is a different request.

The second is **mistyping**: reporting the crossing as a schema error, an unresolvable
reference, or a bare authorization failure. All three are true in a sense and none routes the
submitter anywhere. The refusal is emitted as `authz.cross_tenant_unauthorized` and names the
mechanism that would make the reference legal — a `cross_tenant_authorization` grant from the
owning tenant, recorded as a `Grouping.Authorization` instance (universal-groups §13).

The third is **over-explaining**. A refusal that helpfully describes what the submitter tried to
reach — its type, its name, its state — has disclosed another tenant's inventory to prove they may
not see it. The refusal discloses existence-as-forbidden and nothing further, and it gives the same
answer whether or not the target exists. That way the error channel cannot be used to enumerate a
foreign estate one identifier at a time
([`docs/spec/contracts/error-model.md`](../contracts/error-model.md) §3.3 — the existence-disclosure
rule, which is where not-found and not-authorized are separated for the whole model).

`XTA-006` binds these three. `XTA-007` covers the record: a cross-tenant refusal concerns two
tenants, so the refusal record names both — today's denial records carry a single
`tenant_uuid`, which leaves the owning tenant unable to see that their resource was reached for.

### 6.3 Rules for Cross-Tenant Relationships

Three relationship rules govern this surface and are not restated here. `GRP-INV-002` (a
constituent relationship may not cross a tenant boundary) is defined in
[universal-groups](universal-groups.md) §2.3. `REL-011` (a cross-tenant operational relationship
needs authorization from the owning *and* the consuming Tenant) and `REL-012` (a policy decides
whether a Tenant takes part in cross-tenant relationships) are defined in §13.1.
The cross-tenant authorization rules below are defined here.

| Rule | Statement |
|--------|------|
| `XTA-001` | Cross-tenant information sharing is closed by default — explicit authorization required for all cross-tenant relationships of any nature (the authorization lifecycle is [universal-groups](universal-groups.md) §13) |
| `XTA-002` | Cross-tenant authorizations must specify who, what, when, and where |
| `XTA-003` | More specific authorizations take precedence: field_specific > resource_specific > tenant_global |
| `XTA-004` | All cross-tenant authorization decisions are policy-driven and control-plane-enforced |
| `XTA-005` | Sovereignty constraints declared by either Tenant must be honored by all cross-tenant relationships |
| `XTA-006` | An intent whose dependency targets an entity in another Tenant without an active `cross_tenant_authorization` is refused **whole** at request validation — never repaired by dropping the edge and realizing the remainder, and never partially accepted. The refusal is emitted as `authz.cross_tenant_unauthorized`, names the grant that would make the reference legal, and discloses nothing about the target beyond existence-as-forbidden. That means no attributes, no type, no state, and the same response whether or not the target exists (`docs/spec/contracts/error-model.md` §3.3) |
| `XTA-007` | The refusal record for a cross-tenant crossing names **both** Tenant identities and the attempted target identifier, alongside the refusing policy (`AUD-024` — a refusal record names every subject of the crossing it refused). A single-tenant denial record is insufficient: the owning Tenant is a party to the attempt and cannot audit what it cannot see |

---

## 7. Allocated Resources — Cross-Tenant Operational Model

### 7.1 Concept

An **Allocated Resource** is a pre-defined, discrete slice of a parent resource — provisioned by the owning Tenant and made available for consuming Tenants to claim. The allocated resource becomes a **first-class entity** in the consuming Tenant's scope with its own UUID, its own lifecycle, and its own governance — while maintaining a formal `depends_on` + `operational` relationship to the parent resource across the Tenant boundary.

This models real infrastructure practice: the network team pre-carves VLANs, the storage team pre-partitions pools, the platform team pre-defines availability zones. Consumers claim from what is available.

The relationship type is `depends_on` + `operational` — the allocated entity depends on the parent operationally but is not a constituent component of it. The allocation is the relationship; the entity itself is independently governed.

### 7.2 Parent Resource — Available Allocations

The owning Tenant offers allocations through the provider's **resource advertisement** (provider-contract §8.1a,
`registry/provider-registration.schema.json#/$defs/resource_advertisement`). Each offered slice is an
`inventory` entry; `capacity` says how much is free. Who may claim a slice is not a list on the parent: it is a
`Grouping.Authorization` the owning Tenant grants to each consuming Tenant (CTX-001). Active claims are not
stored on the parent either. Each claim is a `depends_on` edge (`relation: allocated_from`) from the allocated entity, and listing a
parent's claims is a query over those edges. It is a dependency, not containment, because the parent belongs
to another tenant and a containment edge never crosses a tenant (GRP-INV-002).

```yaml
# schema: provider-registration.schema.json#/$defs/resource_advertisement
category: realize_resources/Network
inventory:
  - resource_ref: vlan-range-100-199       # the slice the owning Tenant offers
    resource_type: VLAN
    selectable: true
capacity:
  - resource_ref: vlan-range-100-199
    dimensions: { bandwidth: { total: "10Gbps", free: "10Gbps" } }
```

### 7.3 Allocated Entity — In the Consuming Tenant

When a consuming Tenant claims an allocation, the control plane creates a first-class entity in the consuming
Tenant's scope. It is an ordinary record. Its fields are the slice it holds, and its edge to the parent states the
parent's tenant and names the grant that allows the claim (CTX-010):

```yaml
# schema: state-record.schema.json
record_type: realized_record
entity_uuid: <consuming Tenant's entity uuid>
tenant_uuid: <Tenant A uuid>                 # belongs to the consuming Tenant
resource_type: VLAN                          # the allocated class; ownership_model: allocation (ADR-027)
fields:
  vlan_range: "100-199"                      # the slice this Tenant holds
dependencies:
  - edge_type: depends_on
    relation: allocated_from
    target_uuid: <parent resource uuid>
    target_tenant_uuid: <Infrastructure Tenant uuid>     # stated, never looked up
    authorization_ref: <Grouping.Authorization uuid>     # the grant that allows this claim
```

What happens to the allocated entity when the parent changes state is a lifecycle policy (§8), not a field on
the entity.

### 7.4 Lifecycle Event Propagation

When the parent resource changes state, the control plane finds every `allocated_from` edge that names the parent, and
applies the lifecycle policy (§8) that governs each:

```
Parent resource enters MAINTENANCE
  │
  ▼
The control plane lists the edges that bind to the parent
  │
  For each allocated entity:
  │  Evaluate the lifecycle policy for this event
  │  → notify: send the lifecycle event to the consuming Tenant
  │  → suspend: transition the allocated entity to SUSPENDED
  │  → detach: end the relationship; the allocated entity becomes independent
  ▼
Each act is audited to both Tenants (CTX-007)
```

How the consuming Tenant is notified is the implementation's choice; that it is notified, and audited, is the
contract.

### 7.5 Claiming Flow

```
The owning Tenant's provider advertises the slice (§7.2), and the owning Tenant grants Tenant A a claim
  │
  ▼
Consuming Tenant A submits a claim request naming the parent and the grant
  ▼
Policy Engine evaluates:
  │  Does the named grant exist, come from the parent's Tenant to Tenant A, and cover the parent? (CTX-010)
  │  Is the slice still free in the advertised capacity?
  │  Does a policy permit Tenant A to take part in the crossing? (REL-012)
  ▼
The control plane creates:
  │  The allocated entity, owned by Tenant A
  │  A depends_on edge (allocated_from) on it that states the parent's Tenant and names the grant
  │  Provenance on the allocated entity; the act audited to both Tenants (CTX-007)
  ▼
The owning Tenant is notified of the new claim
```

---

## 8. Lifecycle Policies

**Lifecycle actions are policy, not entity fields.** No class, record or edge carries a `lifecycle_policy`. A
policy (`registry/policy.schema.json`) decides the action for a relationship event. Its configuration
(`registry/policy-configuration.schema.json`, policy-contract §9) holds the `domain`, which gives the
authority tier of §8.4: `resource_type` for a class default, `entity` for a consumer's choice, `system` for a
mandate. A policy fires on a relationship event when its configuration declares it in its lifecycle scope
(`lifecycle_scope.operations: [relationship_event]`, policy-contract §2.2).

Lifecycle policies declare what happens to an entity when its related entity changes state. They apply to `constituent` and `operational` relationships only — `informational` relationships have no lifecycle implications.

### 8.1 Policy Actions

| Action | Meaning |
|--------|---------|
| `destroy` | Destroy this entity when the related entity is destroyed |
| `retain` | Keep this entity when the related entity is destroyed — it becomes independent |
| `detach` | Detach this entity from the relationship — relationship terminated, entity retained |
| `notify` | Notify appropriate personas and trigger Policy Engine evaluation — no automatic action |
| `suspend` | Suspend this entity when the related entity is suspended |
| `cascade` | Cascade the change from the related entity to this entity |
| `ignore` | Take no action — the change to the related entity does not affect this entity |

### 8.2 Lifecycle Action Hierarchy — Save Overrides Destroy

When a shared resource has multiple active relationships and a lifecycle event triggers, each relationship may produce a different action recommendation. The control plane resolves conflicts using a deterministic hierarchy — **the most conservative action always wins**:

```
retain        ← most conservative — entity preserved unconditionally
  │
notify        ← inform and wait — human decision required
  │
suspend       ← temporarily inactive — reversible
  │
detach        ← relationship released — entity becomes independent
  │
cascade       ← propagate state change from related entity
  │
destroy       ← least conservative — entity terminated
```

**The save_overrides_destroy rule (REL-018):** If any active relationship recommends `retain`, the entity is retained regardless of what any other relationship recommends — including relationships with `override: immutable` lifecycle policies. `retain` is the save. It always beats `destroy`.

This rule applies automatically and silently when the hierarchy resolves cleanly (e.g., `retain` beats `destroy`). The resolution is recorded as an audit fact at severity `info`; no notification is required.

### 8.3 Lifecycle Conflict Detection

**Not all multi-recommendation scenarios are conflicts.** The hierarchy resolves most cases deterministically. A conflict worth surfacing occurs when:

1. **Adjacent hierarchy levels** — two relationships recommend actions that are one step apart (e.g., `notify` vs `suspend`) — the hierarchy resolves it but the ambiguity is worth surfacing
2. **An immutable lifecycle lock couldn't be honored** — a compliance-class Validation Policy set `on_related_destroy: destroy` with `immutable_ceiling: absolute` but `retain` from another relationship won per REL-018
3. **`notify` is the winning action** — inherently means human decision required; the notification should include the full conflict picture

**Conflict severity:**

| Scenario | Severity | Action |
|----------|---------|--------|
| `retain` beats `destroy` — non-adjacent levels | `info` | Logged only — working as designed |
| All relationships agree | None | No record needed |
| Adjacent levels (e.g., `notify` vs `suspend`) | `warning` | Notify entity owner and affected policy owners |
| `notify` is the winning action | `warning` | Notify owner — human decision required |
| Immutable lifecycle lock overridden by REL-018 | `critical` | Notify entity owner, policy owner, and platform admin |

**The record is an obligation, not a shape.** When a conflict is surfaced (REL-019), control-plane records
durably: the full recommendation set (per edge — the recommended action and the policy or lifecycle
declaration it came from). It also records the resolved action and the rule that resolved it, the
severity, and the notifications dispatched. All of it is citable from the affected entity's audit trail.
The record's shape is the control plane's implementation; the content above is the contract.

### 8.4 Lifecycle Policy Authority Hierarchy

Lifecycle policies follow the same three-tier authority model as override control:

```
Class default (lowest — portable default)
  │
  ▼
Provider Class default (provider preference)
  │
  ▼
Consumer declaration (at request time — within the class's bounds)
  │
  ▼
System Policy (non-overridable — sovereignty and compliance mandates)
```

**Example:** A System Policy might declare that all storage entities in a PCI-DSS scope must `retain` when their parent VM is destroyed — regardless of what the provider default or consumer declared.

---

## 9. Shared Resource Model — Same-Tenant

### 9.1 Concept

A **Shared Resource** is an entity within a single Tenant that has active relationships from multiple parent entities. Rather than being exclusively owned by one parent, it is referenced by N parents — each with its own lifecycle relationship.

This is the same-tenant counterpart to the cross-tenant Allocated Resource model. Both use reference counting to defer destructive actions. The sharing model applies within a Tenant; the allocation model applies across Tenant boundaries.

**Examples:** Shared NFS volume mounted by multiple VMs. Shared database cluster used by multiple application services. Shared VLAN used by multiple VMs. Shared TLS certificate used by multiple services.

### 9.2 Declaring that a class is shareable

A class declares whether its instances can be shared, with `ownership_model`. An instance of a class whose
`ownership_model` is not `shareable` takes one constituent or operational relationship; a `shareable` one takes
many. Sharing across Tenants is never
implied by `shareable`. It needs `publicly_stakeable` on the class (CTX-008) or a grant each edge names (CTX-010).

```yaml
# schema: class.schema.json
ownership_model: shareable        # whole_allocation | allocation | shareable (ADR-027)
publicly_stakeable: false         # true would let any Tenant stake it without a per-edge grant
```

What happens when the last relationship to a shared instance is released (destroy, retain, or notify and wait
for a decision) is a lifecycle policy (§8). The count of active relationships is the count of edges that name the
instance; it is not stored.

**A non-shareable class** means the Policy Engine rejects a second active constituent or operational relationship
to an instance. Boot disks, primary network interfaces and similar exclusively-owned resources are `whole_allocation`
or `allocation` by class (REL-017).

### 9.3 Reference Count Lifecycle

The **active relationship count is derived, never stored**: it is the number of active
`constituent`/`operational` edges targeting the entity, computed from the graph at each
lifecycle event (informational edges never count — REL-016). A stored counter would duplicate
the graph and drift. The lifecycle over the derived count:

- **Edge created** → the derived count rises
- **Edge released** (parent decommissioned, relationship detached) → the derived count falls
- **Informational relationships** → never counted (REL-016)
- **Count reaches `minimum_relationship_count`** → `on_last_relationship_released` fires

When a parent entity is destroyed and has a relationship to a shared resource:

```
Parent entity destroyed
  │
  ▼
The control plane collects action recommendations from all active relationships on shared resource
  │  Each relationship's lifecycle policy produces one recommendation
  │  Informational relationships excluded
  │
  ▼
Action resolution — save_overrides_destroy hierarchy (REL-018)
  │  Most conservative recommendation wins
  │  Lifecycle conflict record created if multiple recommendations differ
  │
  ▼
Execute winning action
  │  retain → shared resource unaffected
  │  notify → PENDING_DECISION state, notifications dispatched
  │  suspend → shared resource suspended
  │  detach → parent's relationship released, count decremented
  │  destroy → only if count reaches minimum_relationship_count (REL-015)
  │
  ▼
Deferred destruction record created (if action was deferred)
```

### 9.4 Deferred Destruction — the Obligation

When a destruction is deferred because active edges remain (REL-015), control-plane records durably: the
triggering request, the entity whose edge was being released, and the derived count before and after. It
also records the remaining blocking edges (declaring entity + edge_type + requirement) and the reason. All
of it is citable from the shared entity's audit trail. When the count later reaches the declared
`minimum_relationship_count` and destruction proceeds, the destruction audit record cites the deferral,
closing the loop. The record shapes are the control plane's implementation; this content is the contract.

### 9.5 Unified with the Allocated Resource Model

The same-tenant sharing model and the cross-tenant allocated resource model are the same concept at different scopes:

| Dimension | Same-Tenant Sharing | Cross-Tenant Allocation |
|-----------|--------------------|-----------------------|
| Scope | Within one Tenant | Across Tenant boundaries |
| Pre-definition | Not required: relationships declared at request time | Offered in the provider's resource advertisement; claimable under a grant |
| Reference tracking | count of edges naming the instance | edges binding to the parent, each naming its grant |
| Destruction deferral | Deferred until count reaches minimum | Deferred until last allocation released |
| Lifecycle events | lifecycle policy on last release (§8) | lifecycle policy on parent events (§8) |
| Governed by | REL-015 through REL-019 | REL-011, REL-014 |

---

## 10. Relationship Declarations — Where They Live

Relationships are declared at three levels, each building on the one before.

### 10.1 The class (templates)

A class declares the relationships its instances typically have, as **templates** in `relationships[]`
(`registry/class.schema.json`; the compiled flat spec carries the union down the class chain). A
template names an `edge_type`, a `target` class, and optionally a relation `name`, a `cardinality`, a
`target_field` for a binding, and the standard it was `adopted_from`.

Templates are advisory by default: `enforcement: example` is guidance and a placement hint that a
provider may satisfy or not, and an instance may carry edges no template lists (ADR-009 §4). A template
marked `enforcement: structural` is an invariant: its cardinality is enforced on instances (`REL-002`).
An instance edge's `relation`, when present, must be a `name` some template in the chain declares
(`REL-001`).

A relation may be declared for several targets: one template per target, all with the same `name`. They
are one relation with alternative targets, so the cardinality counts across them. `SoftwareBillOfMaterials`
declares `describes` six times, once per kind of subject, each `1..1` and structural: a record carries one
`describes` edge in all, never one per target (`REL-002`).

```yaml
# schema: class.schema.json
# Machine.VM (registry/classes/resource/compute/machine/vm.yaml)
relationships:
  - edge_type: depends_on
    target: IPAddress
    target_field: address
    cardinality: 0..n
  - edge_type: references
    target: Location
    name: placement
```

### 10.2 The Provider Class (offering-specific)

A Provider Class may add templates or redeclare an inherited one to tighten it (a narrower
cardinality, structural where the parent was an example). The nearest class wins, and the Liskov gate
refuses a redeclaration that loosens (`LSK-001`).

### 10.3 The request (instance edges)

The consumer, or the control plane on its behalf, writes the actual edges into the record's
`dependencies[]`, by handle, resolved to uuid at reserve (§2). Edges a class template implies are
derived (§11); a consumer writes an edge only for the exception the class could not know about.

What a consumer may declare is bounded by the class: a relationship template marked `enforcement: structural` is
binding on every instance (REL-002), and anything else is the consumer's exception. Lifecycle behaviour is policy
(§8), not a field on the edge.

### 10.4 External Data Relationships

A relationship to external data is an ordinary `references` edge. Its target is the entity that stands for the
external datum, written by the information provider that serves it (provider-contract §8.2). Which provider
serves it is a fact on the target, not on the edge. How that provider looks the datum up is its implementation.

```yaml
# schema: state-record.schema.json
dependencies:
  - edge_type: references
    target_uuid: <uuid of the Business.BusinessUnit entity>
    relation: business_unit
```

---

## 11. Bundled Declaration Expansion

When a consumer includes resource configuration as bundled fields (e.g., storage within a VM request), the Request Payload Processor expands these into first-class entities and relationship records.

### 11.1 Expansion Process

```
Consumer submits bundled VM request with storage fields
  │
  ▼
Request Payload Processor
  │  Reads expansion rules from the class
  │  For each expandable field:
  │    1. Creates a Resource/Service Entity stub (PENDING state)
  │       with its own UUID, Tenant membership, Resource Type
  │    2. Declares the dependency edge on the parent stub
  │       and the child stub
  │    3. Resolves the lifecycle policy for the new edge (§8)
  │    4. Adds the child entity stub to the relationship graph
  ▼
Policy Engine validates:
  │  The edges satisfy the class's structural templates
  │  No System Policy forbids the lifecycle the request implies
  ▼
The provider receives:
  │  Parent entity request payload
  │  Child entity stub UUIDs embedded in parent payload
  │  Provisions resources natively
  │  Returns realized payloads for all entities in the control plane unified format
  ▼
The control plane updates:
  │  Parent entity: PENDING → REALIZED
  │  Child entities: PENDING → REALIZED
  │  All relationship records: status → active
  │  Full provenance recorded on all entities and relationships
```

### 11.2 Expansion Rules on the Class

Which child entities a request produces is declared by the class's relationship templates: a template with
`enforcement: structural` names a child the instance always has. How a bundled request is expanded into those
entities, and in what order, is the implementation's obligation, not a field of the class. The lifecycle of each
child is policy (§8).

---

## 12. The Entity Relationship Graph

All relationships across all entities form a traversable **Entity Relationship Graph** — the complete map of how all entities in the control plane relate to each other.

### 12.1 Graph Properties

- Every node is a Resource/Service Entity (internal or external reference)

- Every edge is a typed dependency declared on exactly one entity

- The graph is traversable in both directions — the inverse reading of every edge is derived (GRAPH-003), never stored

- Every node exists exactly once — shared entities appear once with multiple relationship edges

- Cycles over the **ordering** edge_types (`depends_on`, `contained_by`) are invalid and must be rejected (the CYCLE gate). Non-ordering `references` cycles — including reflexive self-reference (the multi-cluster self-managed hub, `docs/examples/multi-cluster-hub-example.md`) — are legal and outside the ordering sort

### 12.2 Graph and the Four States

The relationship graph exists across all four states:

| State | Graph Role |
|-------|-----------|
| Intent State | Graph declared at request time — nodes are intent stubs |
| Requested State | Graph fully assembled — nodes are PENDING entity stubs with UUIDs |
| Realized State | Graph populated — nodes are REALIZED entities with full provenance |
| Discovered State | Graph used for comparison — discovered entities matched against realized graph |

### 12.3 Graph Applications

| Application | How the Graph is Used |
|-------------|----------------------|
| **Rehydration** | Full graph traversal from a root entity — all related entities identified and realized in dependency order |
| **Cost Rollup** | Graph traversal accumulates costs across all related constituent entities |
| **Drift Detection** | Discovered State graph compared against Realized State graph — structural and data differences identified |
| **Decommission** | Graph traversal determines decommission order — lifecycle policies applied at each edge |
| **Placement** | Pre-realization graph used to understand full resource footprint for placement decisions |
| **Place and residency** | The nearest `located_in` edge up the `contained_by` chain gives a thing its place; residency rules read that, at whatever precision the Location hierarchy carries (§5) |
| **Impact Analysis** | Graph traversal from any node identifies all entities affected by a change |

---

## 13. Relationship Integrity

### 13.1 Rules for Relationships

| Rule | Statement |
|--------|------|
| `ERL-001` | Every edge at rest identifies its target by uuid (`target_uuid`, resolved from `target_handle` at reserve — AEP-124) |
| `ERL-002` | An edge is declared on exactly one entity; its inverse reading is derived, never stored (GRAPH-003) |
| `ERL-003` | A cycle over the ordering edge_types (`depends_on`, `contained_by`) made only of edges the dependent `needs` is invalid and must be rejected. One with a `wants` or `uses` edge in it is `degraded` and a policy decides. Replication declared both ways between two replicas is such a cycle, and is a modeling error: one edge per agreement (service-dependencies §4.4) ([graph-integrity](../../guides/graph-integrity.md)). Non-ordering `references` cycles (including reflexive self-reference, e.g. the multi-cluster self-managed hub) are legal and outside the ordering sort |
| `ERL-004` | A constituent or operational relationship must be governed by a lifecycle policy (§8) somewhere in the authority chain before provider dispatch |
| `ERL-005` | A machine has at most one primary address. The walk runs from each IPAddress whose `role` is `primary`, through its `attaches_to` interface, to the machine that interface is `contained_by`; two such addresses reaching one machine are refused. The machine stores no copy of the address (DRV-001) |
| `REL-005` | An external relationship targets an entity served by a registered Information Provider (a provider declaring `serve_data`) |
| `REL-006` | `edge_type` must be from the closed set (`depends_on`, `contained_by`, `binds_to`, `references`); a named `relation` must be declared by the pinned class (REL-001/003) |
| `REL-007` | A consumer-declared edge must satisfy the class's structural relationship templates (REL-002); lifecycle behaviour is policy, not an edge field |
| `REL-008` | A constituent relationship lifecycle policy may not be set to `ignore` for `on_related_destroy` |
| `REL-009` | Lifecycle policy conflicts between policies are resolved by the standard Policy Engine authority hierarchy — no special case |
| `REL-011` | A cross-tenant operational relationship needs the owning Tenant's grant, named on the edge (CTX-010), and the consuming Tenant's policy must permit it |
| `REL-012` | A policy decides whether a Tenant takes part in cross-tenant relationships, and in which natures. A Tenant that grants nothing takes part in none, because every cross-tenant edge names the owning Tenant's grant (CTX-010) |
| `REL-014` | An allocated resource claim names a grant from the parent's Tenant (CTX-010) and binds to a slice the parent's provider advertises (§7.2) |
| `REL-015` | A destructive lifecycle action on a shared resource entity (`ownership_model: shareable`, [Ownership, Sharing, and Allocation](ownership-sharing-allocation.md)) is deferred until the count of active edges naming it reaches the minimum its lifecycle policy (§8) sets; with no policy, until it reaches zero |
| `REL-016` | Informational edges never contribute to the derived active-edge count on shared resource entities |
| `REL-017` | A class whose `ownership_model` is not `shareable` must reject any attempt to create more than one active constituent or operational relationship to an instance of that class |
| `REL-018` | When a lifecycle event produces multiple action recommendations on a shared resource, the most conservative action wins per the hierarchy: `retain > notify > suspend > detach > cascade > destroy` (save_overrides_destroy) |
| `REL-019` | When lifecycle action recommendations conflict, a `lifecycle_conflict_record` is created. Conflicts at `warning` or `critical` severity trigger notifications to the entity owner and affected policy owners |

### 13.2 Lifecycle Policy Conflict Resolution

Lifecycle policy fields on relationships are fields. They carry the same `override` metadata, the same provenance obligations, and resolve under the same Policy Engine authority hierarchy as any other field in the control plane. There is no special case — minimum variance applies.

**Authority chain for a relationship lifecycle policy field (lowest to highest):**

```
Class default
  → Provider Class default
    → Consumer declaration at request time
      → Transformation Policy (may set override: constrained)
        → Validation Policy (checks — no modification; compliance-class may set override: immutable)
            → Rules REL-008, REL-009 (non-overridable)
```

**Within the Policy Engine**, the priority schema governs conflicts between policies at the same tier. Highest numeric priority value within a tier runs first. The first policy to set `override: immutable` on a lifecycle policy field locks it — all subsequent policies in that execution find it locked and cannot modify it.

**Conflict detection at ingestion** applies to lifecycle policy declarations in policies exactly as it does to layer fields:

- Two policies both declare `on_related_destroy` for the same relationship type without priority differentiation → CONFLICT ERROR at ingestion — both owners notified

- One has higher priority value → Higher wins, documented in provenance

- Equal priority → CONFLICT ERROR

**`immutable_ceiling: absolute` applies here.** A sovereign compliance mandate that storage must always be retained when a VM is destroyed — `on_related_destroy: retain` with `immutable_ceiling: absolute` — cannot be overridden by any future policy regardless of priority.

**Example — a lifecycle decision locked by a compliance policy:**

```yaml
# illustrative: the locked value as assembly records it; the policy that locks it is a policy record with lifecycle_scope.operations: [relationship_event]
lifecycle_policy:
  on_related_destroy:
    value: retain
    metadata:
      override: immutable
      locked_by_policy_uuid: <uuid of Global Validation Policy>
      locked_at_level: global
      basis_for_value: "Compliance mandate — storage must outlive VM for audit retention"
      immutable_ceiling: absolute
    provenance:
      origin:
        source_type: policy
        source_uuid: <policy uuid>
        timestamp: <ISO 8601>
      modifications: []
```

### 13.2a Cross-Tenant Dependency Rules

| Rule | Statement |
|--------|------|
| `ERL-D01` | Cross-tenant constituent dependencies are prohibited — a dependency that would produce a constituent cross-tenant relationship is rejected at dependency graph construction time |
| `ERL-D02` | A cross-tenant operational dependency states its target's tenant and names the grant that allows it (CTX-010). A missing or mismatched grant returns `CROSS_TENANT_DEPENDENCY_UNAVAILABLE`. |
| `ERL-D03` | A class allows cross-tenant use without a per-edge grant only by declaring `publicly_stakeable` or `publicly_allocatable` (CTX-008). Otherwise every crossing needs a grant the edge names (CTX-010). |

### 13.3 Relationship Versioning and Deprecation

Relationships follow the universal versioning and deprecation model. A relationship version changes when its lifecycle policy or edge declaration changes. Terminated relationships are retained in provenance permanently.

---

## 14. Notification Traversal Rules

The entity relationship graph is the source of truth for notification audiences. This section defines how relationships govern notification traversal for the notification model ([subscription-lifecycle.md](../lifecycle/subscription-lifecycle.md)).

### 14.1 Stake Strength — Derived from the Edge

Notification audience resolution consumes a **stake strength** per edge, and it is derived from
the declaration — never a stored field:

| Edge declaration | Derived stake strength |
|---|---|
| `depends_on` the dependent `needs` (or `contained_by`/`binds_to`) | `required` |
| `depends_on` the dependent `wants` | `preferred` |
| `depends_on` the dependent `uses`, or `references` | `optional` |

Which events notify at which minimum stake, and how far traversal walks, are **platform-domain
policy configuration** (defaults below) — not type-spec fields and not per-edge data.

### 14.2 Stake Strength and Notification Threshold

Different event types use different minimum stake strengths for notification:

| Event Category | Minimum Stake Strength | Rationale |
|---------------|----------------------|-----------|
| `entity.decommissioning` | optional | All stakeholders should know |
| `entity.decommissioned` | optional | All stakeholders should know |
| `entity.state_changed` (to FAILED/DEGRADED) | required | Only required stakeholders are affected |
| `entity.state_changed` (to OPERATIONAL) | preferred | Recovery notification broader |
| `entity.ttl_expired` | required | Only required stakeholders need to act |
| `drift.detected` | — (owner only) | Drift is the owner's concern |
| `dependency.state_changed` | required | Only affects required dependents |

The minimum stake-strength threshold per event type is platform-domain policy configuration; the table above is the substrate default.

### 14.3 Notification Traversal and Graph Depth

**UDLM declares no traversal depth and no audience.** How far a notification travels, and who is
told about a security event, are governance choices. An estate may legitimately want the affected
tenant informed of a sovereignty violation immediately, or may want it contained to a security
function, and both are conformant. Depth per event type is declared by platform-domain policy
(`REL-022`); UDLM ships no default for it, because a default here has no provenance. It would apply
in every estate that ever used the model, with no record of who chose it (NDF-001).

**What UDLM does fix is the CONTENT, not the reach** (`REL-023`): a cross-tenant notification carries
only what the receiving tenant is authorized to see. That is an invariant rather than a threshold —
it does not vary with posture, and no estate may relax it. The line is the same one that governs
depth: the model bounds what may be *disclosed*; policy decides *how far* and *to whom*.

Walking the graph from a changed entity and dispatching the notifications — the traversal itself —
is implementation concern (foundations §5 lists notification routing as implementation machinery);
it consumes these declarations.

### 14.4 Notification Traversal Rules

| Rule | Statement |
|--------|------|
| `REL-022` | Notification traversal follows relationship edges from the changed entity. Traversal depth per event type is declared by platform-domain policy — **UDLM declares no default and fixes no depth for any event type**, including security events. How far a notice travels is a posture choice, and a shipped default would apply in every estate with no record of who chose it (NDF-001). Stake strength is derived from the edge declaration (§14.1), never stored. |
| `REL-023` | Notification traversal respects sovereignty boundaries. Cross-tenant notifications carry only content authorized for the receiving Tenant. |
| `REL-024` | The same actor reached via multiple relationship paths receives a single notification with all applicable audience_roles listed. |

---

## 15. Relationship Graph Depth

**There is no maximum relationship-graph depth in UDLM.** A traversal ceiling is a governance
choice, and the data model does not make governance choices (rule 42; ADR-060). An implementation
declares one as policy if it wants one. Cycle detection stays: a cycle makes traversal
non-terminating, which is a structural fact rather than a threshold.

**Note:** Relationship depth differs from dependency depth (service-dependencies §11c). Dependency depth counts the provisioning chain. Relationship depth counts the graph traversal distance between any two entities. A VM with 50 IP address relationships has depth 1, not 50. Neither is capped by the model; the distinction matters because a policy declaring a ceiling must say which one it means.

---

*Part of the UDLM specification. For contributions see [CONTRIBUTING.md](../../../CONTRIBUTING.md).*