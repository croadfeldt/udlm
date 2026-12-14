# UDLM — Resource Grouping

> **Related:** See [Universal Group Model](universal-groups.md) for the canonical group model. The constructs here (Tenants, Resource Groups) map 1:1 to the grouping kinds in that model.
> **Machine-validatable schema:** Tenants, Resource Groups and cross-tenant authorizations are
> instances of the `Grouping` classes (`Grouping`, `Grouping.Tenant`, `Grouping.Authorization` —
> `registry/classes/access/authorization/grouping/`), stored as state records
> (`registry/state-record.schema.json`). Profiles validate against `registry/profile.schema.json`.

**Related Documents:** [Context and Purpose](context-and-purpose.md) | [Resource/Service Entities](resource-service-entities.md) | [Service Dependencies](service-dependencies.md)

> The three foundational abstractions — Data, Provider, and Policy — are defined in
> [foundations.md](foundations.md).
>
> The Data abstraction — grouping typed extensions (Tenant, Resource Group, Cross-Tenant Auth)

---

## 1. Purpose

This document defines how Resource/Service Entities are organized into groups within the control plane. Grouping provides the ownership, organizational context, cost attribution, policy scope, and rehydration targeting that makes the control plane operationally meaningful at scale.

Two concepts are defined here:
1. **Tenant** — the mandatory, first-class ownership boundary for all Resource/Service Entities
2. **Resource Groups** — flexible, composable grouping entities that provide additional organizational context

---

## 2. Tenant

### 2.1 Definition

A **Tenant** is the primary ownership and isolation boundary for Resource/Service Entities in the control plane. Every Resource/Service Entity — including Processes — must belong to exactly one Tenant at any point in time.

Tenant membership is the answer to the question: **who owns this resource?**

### 2.2 The tenant rules

Mandatory Tenant membership is a rule no policy can override:

| Rule | Statement | Enforcement |
|--------|------|-------------|
| `TEN-001` | Every Resource/Service Entity must belong to exactly one Tenant | Enforced at Entity creation — no Tenant = request rejected |
| `TEN-002` | Tenant membership cannot be empty — a Tenant must exist before resources can be created in it | Enforced at request processing |
| `TEN-003` | *(pointer — not a separate rule)* An entity is never without a Tenant: that is `TEN-001`, the single definition of the one-tenant rule | Per TEN-001, at all lifecycle states |

### 2.3 What Tenant Provides

The Tenant boundary enables the following control-plane capabilities for all resources it owns:

| Capability | Description |
|------------|-------------|
| **Ownership** | Unambiguous answer to "who owns this resource" — always answerable, always auditable |
| **Isolation** | Resources in one Tenant are isolated from resources in another — hard tenancy enforcement |
| **Cost Attribution** | All resource costs roll up to the owning Tenant |
| **Policy Scope** | Tenant-level policies apply to all resources in the Tenant |
| **Drift Detection Scope** | Drift detection can be scoped to a Tenant |
| **Rehydration Scope** | A full Tenant can be targeted for rehydration |
| **Audit Scope** | All activity within a Tenant is auditable as a unit |
| **Sovereignty Boundary** | Sovereignty constraints can be applied at the Tenant level |

### 2.4 Tenant Entity Definition

A Tenant is a `Grouping.Tenant` record. Its elements are the class's own (universal-groups §2.1); this
is the class's spec example:

```yaml
# illustrative: the Grouping.Tenant spec example (registry/classes/access/authorization/grouping/tenant.yaml)
resource_type: Grouping.Tenant
fields:
  membership_criterion: estate?tenant_uuid=={self}   # members are the records that state this tenant
  obligations:
    isolation: physical
  subject_bindings:
    - provider_ref: estate/providers/directory
      expression: cn=payments,cn=groups,dc=cexample,dc=example
```

Ownership, sovereignty constraints and tenant-level policies are not elements of the class. They are
not in the model yet.

### 2.5 Tenant and Resource Consumption

A resource belongs to exactly one Tenant — its **owner**. However, a resource can be **consumed** by multiple Tenants via control plane Service Catalog. Ownership and consumption are distinct:

- **Ownership** (Tenant membership) — who is responsible for the lifecycle, cost, and compliance of this resource
- **Consumption** — who uses or depends on this resource as a service

Cross-tenant consumption is an edge from the consuming entity to the shared one. The edge states the owner's tenant and names the grant that allows it; a type declared publicly stakeable or allocatable needs no grant (CTX-001, CTX-008, CTX-010). It is never Tenant membership. A shared DNS service owned by a Platform Tenant can be consumed by any number of application Tenants. The DNS Entity belongs to the Platform Tenant. Each consuming entity's use is one such edge.

---

## 3. Resource Groups

### 3.1 Definition

A **Resource Group** is a flexible, composable grouping entity that provides organizational context, operational scope, and policy targeting beyond what Tenant membership provides.

Resource Groups function like **structured tags** — a resource accumulates group memberships that describe its context from multiple dimensions simultaneously. A VM could simultaneously belong to:
- `Deployment: WebApp-v2` (what deployment it is part of)
- `BusinessUnit: Payments` (which business unit owns the workload)
- `RegulatoryScope: PCI-DSS` (which compliance regime applies)
- `CostCenter: CC-4421` (where costs are attributed)

Each group membership is a different dimension of context — not a hierarchy within a single dimension.

### 3.2 What a Resource Group is

A Resource Group is a plain `Grouping` (universal-groups §2.2). Its kind is its `resource_type`;
`group_subclass` (cost_center, business_unit, ...) is an open, advisory label with no system
behavior, and it is not a class element yet (GRP-011). Its members are whatever its
`membership_criterion` selects; it has no member list (row 063: membership is derived from a stored
criterion). This is the `Grouping` class's spec example:

```yaml
# illustrative: the Grouping spec example (registry/classes/access/authorization/grouping/_base.yaml)
resource_type: Grouping
fields:
  membership_criterion: estate?uuid=in=(7e3a1c44-2b9d-4e8a-9f12-0a6b5c4d3e21)
  obligations:
    isolation: none
```

**Not in the model yet:** exclusivity, a cap on memberships, the entity types a group admits and
nesting depth. §3.4 and §3.5 describe what they would do.

### 3.4 Multi-Group Membership

A Resource/Service Entity can belong to multiple Resource Groups across all classes. This multi-dimensional membership is what gives groups their tag-like flexibility.

**Membership constraints are configurable per group definition:**

- A group can declare `exclusive: true` — meaning a resource can only belong to one group of that type at a time

- Example: A `RegulatoryScope` group might declare `exclusive: true` — a resource cannot be in both EU-GDPR and US-FISMA regulatory scopes simultaneously

- Example: A `Deployment` group might declare `exclusive: false` — a resource could participate in multiple deployments

**Policy-governed membership:**
Organizational policies can further restrict multi-group membership. For example, a sovereignty policy could declare that resources in a PCI-DSS scope cannot be in the same group as resources in a non-PCI scope.

### 3.5 Nesting

A Resource Group that admits nesting (not in the model yet, §3.2) can contain other Resource Groups as members in addition to individual Resource/Service Entities.

**Example nesting structure:**
```
Tenant: Payments Platform
  │
  └── Resource Group: Deployment — WebApp-v2         (nesting: true)
        ├── Resource Group: Service — Frontend        (nesting: true)
        │     ├── Entity: Web Server VM 1
        │     ├── Entity: Web Server VM 2
        │     └── Entity: Load Balancer
        └── Resource Group: Service — Backend         (nesting: true)
              ├── Entity: App Server VM 1
              ├── Entity: App Server VM 2
              └── Entity: Database
```

**Nesting rules:**

- Circular nesting is invalid — a group cannot contain itself directly or transitively

- Nesting depth is declared per group — `max_depth: unlimited` allows arbitrary depth

- A child group inherits policy scope from parent groups — policies applied to a parent group propagate to all child groups and their members

- Cost rollup propagates up the nesting hierarchy

---

## 4. Rules for resource grouping

| Rule | Statement | Enforcement |
|--------|------|-------------|
| `GRP-001` | *(pointer — not a separate rule)* The one-tenant rule is `TEN-001` (§2.2), its single definition | Per TEN-001 |
| `GRP-002` | A Resource/Service Entity cannot be removed from its Tenant without being transferred to another Tenant | Enforced at all lifecycle states |
| `GRP-003` | *(pointer — not a separate rule)* Circular nesting is governed by `GRP-INV-005` ([Universal Group Model](universal-groups.md) §2.3), the single definition of the circular-membership invariant | Enforced at group membership modification (per GRP-INV-005) |
| `GRP-004` | *Retired.* It required custom group types to register an interface; a group's kind is its `resource_type`, and `group_subclass` is advisory (GRP-011) | — |
| `GRP-005` | Exclusive membership groups must reject membership requests that violate exclusivity | Enforced at group membership addition |

---

## 5. Grouping and Control-Plane Capabilities

Resource Groups enable the following control-plane capabilities at the group scope:

| Capability | Tenant | Resource Group |
|------------|--------|---------------|
| Cost Attribution | ✅ Primary | ✅ Rollup within group |
| Policy Scope | ✅ | ✅ |
| Drift Detection Scope | ✅ | ✅ |
| Rehydration Scope | ✅ Full Tenant | ✅ Group and dependencies |
| Audit Scope | ✅ | ✅ |
| Placement Constraints | ✅ | ✅ |
| Sovereignty Boundary | ✅ | ✅ |

---

## 6. Processes and Grouping

Processes follow the same grouping rules as Resources:

- Must belong to exactly one Tenant — non-overridable

- Can optionally belong to Resource Groups

- Typically grouped under the same Deployment or Service group as the resources they operate on

- Tenant membership ensures cost attribution for execution resources

- Group membership enables operational scoping — "show me all automation jobs that ran against this Deployment"

---

## 7. Custom Resource Group Registration — retired

There is no registration of custom group types. A group's kind is its `resource_type`, and a
label such as `CostCenter` is an advisory `group_subclass` (GRP-011). GRP-004 is retired.

---

## 8. Open Questions

| # | Question | Impact | Status |
|---|----------|--------|--------|
| 1 | Should there be a control plane-maintained registry of well-known custom group types to encourage standardization? | Interoperability | ✅ Resolved — group_subclass open and advisory; community subclass catalog as non-authoritative reference; no validation or enforcement; see [universal-groups](universal-groups.md) (GRP-011) |
| 2 | How does group membership interact with sovereignty — can a group span sovereignty boundaries? | Sovereignty model | ✅ Resolved — class-specific: tenant_boundary never cross-sovereignty (structural); resource_grouping permitted+policy restriction; policy_collection always permitted; see [universal-groups](universal-groups.md) (GRP-012) |
| 3 | When a Tenant is decommissioned, what happens to its resources and group memberships? | Lifecycle management | ✅ Resolved — four-phase staged decommission: pre-validation → resource decommission → membership cleanup → audit archival; child groups must be resolved first; audit records never destroyed. Tenant **payload** data is erased by **crypto-shredding** (destroying the per-tenant key material — the top-rung `store_per_tenant_zone` / BYOK companion) or **exported on request** (GDPR Art. 17 erasure / Art. 20 portability), squaring data-subject rights with the immutable audit ledger; see [universal-groups](universal-groups.md) (GRP-013) and `docs/research/tenancy-model-prior-art.md` |
| 4 | Should Resource Groups support time-bounded membership — a resource belongs to a group for a defined period? | Operational flexibility | Withdrawn — a grouping has no member records to expire; GRP-014 is retired ([universal-groups](universal-groups.md) §9a.4) |
| 5 | How are group-level policies inherited by nested child groups — is inheritance opt-in or opt-out? | Policy model | ✅ Resolved — kind-specific and profile-governed; tenant_boundary: `opt_out` or `opt_in`, set by the profile; federation always opt_in; see [universal-groups](universal-groups.md) (GRP-015) |

---

## 9. Related Concepts

- **Tenant** — primary ownership boundary, mandatory for all entities

- **Resource/Service Entity** — the thing being grouped

- **Policy Engine** — enforces grouping system policies and evaluates group-level organizational policies

- **Cost Analysis** — rolls up costs through group hierarchies

- **Drift Detection** — can be scoped to a group

- **Rehydration** — can target a group as the unit of reconstruction

- **Field-Level Provenance** — group membership changes are recorded in entity provenance

---

## 10. Cross-Tenant Authorization (reference)

A cross-tenant authorization is a `Grouping.Authorization` record. Its **one home** is
[universal-groups](universal-groups.md) §13 — the wire shape (the `Grouping.Authorization` fields
`granted_by`, `granted_to`, `authorized_operations`, `valid_from`, `expires_at`, `ends_when`,
`platform_managed`), lifecycle (creation §13.3, revocation/expiry §13.4 with the
PT72H per-profile resolution deadline), and the `CTX-*` rules. Nothing here redefines it.

