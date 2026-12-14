# UDLM — Universal Group Model

> **Machine-validatable schema:** a grouping is an instance of a `Grouping` class (`Grouping`,
> `Grouping.Tenant`, `Grouping.Authorization` — `registry/classes/access/authorization/grouping/`),
> stored as state records (`registry/state-record.schema.json`); `registry/tools/validate.py`
> dispatches on `record_type`. Profiles validate against `registry/profile.schema.json`.

**Related Documents:** [Context and Purpose](context-and-purpose.md) | [Resource Grouping](resource-grouping.md) | [Entity Relationships](entity-relationships.md)

> The three foundational abstractions — Data, Provider, and Policy — are defined in
> [foundations.md](foundations.md).
>
> The Data abstraction — grouping as universal grouping artifact

---

## 1. Purpose

The **Universal Group Model** expresses every grouping need — tenancy, resource groups, policy groups and profiles, layer domains, activation scopes, cross-tenant authorization — as a single `grouping` entity distinguished by its `resource_type`. One mental model. One API. One registry. The same UUID, versioning, lifecycle, policy targeting, and audit trail apply to every group regardless of its class, and a natural organizational structure ("everything related to Payments") is one construct, not eight.

**The model:**

- Every grouping construct is one `Grouping` record; per-class APIs are class-filtered views of the one group store

- Structural invariants are per-class (one Tenant per resource, no constituent cross-tenant, etc.)

- Policy enforcement is governed by the active Profile, not per-group configuration

- `tenant_boundary` groups carry the hard-tenancy isolation guarantees

---

## 2. The grouping Entity

### 2.1 Universal Structure

A grouping is a state record (`registry/state-record.schema.json`) of one of the `Grouping` classes
(`registry/classes/access/authorization/grouping/`). The record envelope carries identity: `uuid`,
`handle`, `tenant_uuid`, `resource_type`, `status` and `metadata` (`display_name`, `description`).
The classes add these elements, and only these:

```yaml
# illustrative: the Grouping classes' elements, shown on a tenant (the Grouping.Tenant spec example)
resource_type: Grouping.Tenant              # the kind of grouping (§2.2)
fields:
  membership_criterion: estate?tenant_uuid=={self}   # which members belong: a stored URF filter;
                                                     # the member set is derived, never listed (row 063)
  obligations:                              # optional on Grouping; required on Grouping.Tenant
    isolation: physical                     # none | logical | physical
  subject_bindings:                         # optional: who the grouping is for, as opaque
    - provider_ref: estate/providers/directory      # provider-evaluated expressions
      expression: cn=payments,cn=groups,dc=cexample,dc=example
  parent_group_uuid: <uuid>                 # Grouping.Tenant only: the parent tenant; absent = root
```

A grouping has no member list. Its members are whatever its criterion selects each time it is asked
(§3.5), so the set cannot drift from the records it describes.

**Not in the model yet.** Earlier drafts of this page showed more. None of these is a field of any
class today; each line says what it would do.

- `group_subclass` — an open, advisory label such as `cost_center` (GRP-011); no system behavior.
- `concern_tags` — free tags for discovery.
- `member_types_permitted` — which kinds of record may be members.
- `exclusivity` — whether a member may sit in one or many groups of a kind, and a cap per group.
- `enforcement_model` — advisory, enforced or mandatory; for a tenant the profile sets it.
- `cross_boundary` — whether a group may span tenants or sovereignty zones.
- `lifecycle_coupling` — what destroying the group, or a member, does (GRP-007 states the default).
- `extends` / `includes_groups` — inherit or pull in another group's definition.
- `child_groups` — the children of a tenant; derived from each child's `parent_group_uuid`, so it is
  never stored.

### 2.2 Group Classes

**What kind a grouping is, is its `resource_type`.** Kinds that add something are type classes under
the `Grouping` base; kinds that add nothing are that base, instantiated. No separate discriminator is
stored, because the type name already answers the question (DRV-001).

| Kind | Is | member_types_permitted | exclusivity.per_member | enforcement_model |
|---|---|---|---|---|
| tenant | **`Grouping.Tenant`** | resource_entity, group | one (structural lock) | profile-governed |
| cross-tenant authorization | **`Grouping.Authorization`** | resource_entity | many | enforced |
| resource grouping | plain `Grouping` | resource_entity | many | advisory |
| policy collection | plain `Grouping` | policy | many | enforced |
| policy profile | plain `Grouping` | group (policy collections only) | many | enforced |
| layer grouping | plain `Grouping` | layer | many | enforced |
| provider grouping | plain `Grouping` | provider | many | advisory |
| federation | **parked** — see §3.6 | group (tenants) | many | advisory |
| composite | **retired** — it is a Template, see §3.5 | — | — | — |

A kind earns a type class only if it **adds** something. Tenant adds nesting and a required isolation
obligation; Authorization adds who granted, who received, what may be done, and until when. The five
plain groupings differ from each other in nothing but the three settings above, which is why they are
one class and not five.

> **Open — the three settings have no home in the model.** `member_types_permitted`,
> `exclusivity.per_member`, and `enforcement_model` are declared in this table and nowhere a machine
> can read them. Two candidates, neither obviously right: type-spec-level fields (the
> `ownership_model` precedent), or elements each type class narrows to a constant — which would put
> fully derivable data on every instance. Tracked; not settled in passing.

**Reading the rest of this document.** `tenant_boundary` is used throughout — including in the
structural invariants below — as the descriptive name for the kind now carried by `Grouping.Tenant`.
It names a kind, not how an instance declares itself. The `grouping:` wrapper in the
illustrative YAML likewise names a shape rather than a schema.


The `cross_tenant_authorization` class is the formal grant by which one Tenant authorizes
another to reference, allocate from, or stake its resources (§13). Its members are the authorized
resource entities; a resource may appear in many authorizations (`per_member: many`), and the
class is `enforced` — CTX-001 gates cross-tenant relationships on an active authorization.

### 2.3 Structural Invariants — Non-Overridable

Regardless of `enforcement_model`, grouping kind, or active profile, the following structural invariants always hold:

| Invariant | Applies To | Rule |
|-----------|-----------|------|
| `GRP-INV-001` | `tenant_boundary` | A resource_entity may belong to exactly one active tenant_boundary group |
| `GRP-INV-002` | `tenant_boundary` | Constituent relationships may not cross tenant_boundary group boundaries |
| `GRP-INV-003` | `tenant_boundary` | Destroying a parent tenant_boundary group requires explicit resolution of all child groups first — no silent cascade |
| `GRP-INV-004` | `tenant_boundary` | A resource in a child tenant_boundary group belongs to the child — never the parent |
| `GRP-INV-005` | All | Circular group membership is invalid |
| `GRP-INV-006` | All | A group cannot be a member of itself |

---

## 3. Group Class Reference

### 3.1 tenant — `Grouping.Tenant`

**Purpose:** Ownership boundary, isolation enforcement, cost attribution, audit scope, sovereignty boundary

```yaml
# illustrative: the Grouping.Tenant elements (§2.1); the settings in the §2.2 table are not in the model yet
resource_type: Grouping.Tenant
fields:
  membership_criterion: estate?tenant_uuid=={self}   # a tenant's members state its uuid
  obligations:
    isolation: physical
  parent_group_uuid: <uuid>                          # absent = root tenant
```

**Profile-governed enforcement:**
- `homelab` profile → `enforcement_model: advisory` (tenancy optional)
- `dev` profile → `enforcement_model: enforced` (tenancy recommended)
- `standard` and above → `enforcement_model: mandatory` (tenancy required)

### 3.2 resource grouping — a plain `Grouping`

**Purpose:** Flexible composable grouping of resource entities — structured tagging

```yaml
# illustrative: a plain Grouping; group_subclass (cost_center, project, ...) is not in the model yet (§2.1)
resource_type: Grouping
fields:
  membership_criterion: estate?labels.cost_center==cc-4421   # any URF filter, for an advisory group
```

### 3.3 policy collection — a plain `Grouping`

**Purpose:** Cohesive collection of policies addressing a single concern

```yaml
# illustrative: a plain Grouping whose criterion selects policies; the policy source (local or an
# External Policy Evaluator) is not in the model yet (§2.1)
resource_type: Grouping
fields:
  membership_criterion: estate?record_type==policy;labels.concern==pci-dss
```

### 3.4 policy profile — a plain `Grouping`

**Purpose:** Complete control-plane configuration for a use case, composed of policy_collection groups

```yaml
# illustrative: shape of the record, not schema-checked
grouping:
  record_type: profile
  member_types_permitted: [group]   # only policy_collection groups
  extends: <parent profile uuid>    # inherits all parent's groups
  enforcement_model: enforced
```

### 3.5 composite — retired

**A composite group is a Template.** A set of parts, each with a declared role, ordered as one unit
and meant to be reused — that is what a Template is, and it is modelled as one. Building it here as
well would model one concept twice in two documents.

The tell was structural rather than a matter of taste: a composite group specifies a **stored member
list with a role per member** (`member_role: compute`). A grouping does not have a member list — its
membership is worked out from a rule every time it is asked, so that it can never drift from reality.
There is nowhere to hang a per-member role, and adding one would undo the property derived membership
exists for. A Template *declares* its parts; a grouping *derives* its members. Only one of those was
ever going to fit.

Note this does not touch the derived `has_constituents` **shape** — a different use of the word
"composite", and unaffected.

### 3.6 federation — parked

> **Not buildable as specified.** Like the retired composite above, a federation declares a **stored
> member list with a role per member** (`member_role: shared_governance`), and a grouping derives its
> members from a rule instead. Unlike composite, a federation is *not* obviously a Template — a set of
> independent tenants sharing governance is a real and different idea — so this needs a decision
> rather than a deletion.
>
> Three ways out: the role is derived from the member's own data; the roles are dropped and a
> federation is a plain grouping of tenants; or it keeps a member list and is something other than a
> grouping. Until one is chosen, the description below records the intent and not a buildable shape.
> §5 (Federated Tenants) rests on this section and is parked with it.


**New concept:** A group of tenant_boundary groups that share governance, visibility, and resources while maintaining complete independence.

```yaml
# illustrative: shape of the record, not schema-checked
grouping:
  resource_type: Grouping   # federation, parked
  name: "Global FSI Federation"
  member_types_permitted: [group]   # tenant_boundary groups only
  enforcement_model: advisory       # federation cannot override member Tenant isolation
  # members with roles: the open question above; a grouping has no member list

  federation_config:
    shared_policy_inheritance: <opt_in|opt_out>
    # opt_in:  member Tenants must explicitly adopt shared policies
    # opt_out: shared policies apply to all members unless explicitly excluded
    cross_member_visibility: <none|audit_only|full>
    consolidated_reporting: true
```

---

## 4. Nested Tenants

### 4.1 Concept

A **Nested Tenant** is a `tenant_boundary` group that is a member of a parent `tenant_boundary` group. The child Tenant maintains complete isolation — its resources belong to it, not the parent. The parent Tenant has governance overlay, cost rollup authority, and audit aggregation across all children.

```
corporate_tenant (tenant_boundary)
  │  child_groups:
  ├── business_unit_a_tenant (tenant_boundary)
  │     └── resources, policies, layers owned by BU-A
  └── business_unit_b_tenant (tenant_boundary)
        └── resources, policies, layers owned by BU-B
```

### 4.2 Structural Invariants for Nested Tenants

- A resource belongs to the **leaf** tenant_boundary group — never the parent (GRP-INV-004)

- Parent Tenant has **governance overlay** — not ownership

- Parent Tenant destruction requires all child Tenants to be resolved first (GRP-INV-003)

- Constituent relationships cannot cross any tenant_boundary boundary — including parent-child (GRP-INV-002)

### 4.3 Policy Inheritance Direction

Policy inheritance from parent to child Tenant is profile-governed:

| Profile | Default | Meaning |
|---------|---------|---------|
| `homelab`, `dev` | `opt_in` | Child Tenants must explicitly adopt parent policies |
| `standard`, `prod` | `opt_out` | Parent policies cascade to children unless child excludes |
| `fsi`, `sovereign` | `opt_in` | Nothing crosses without consent |

```yaml
nested_tenant_config:
  parent_group_uuid: <corporate-tenant-uuid>
  policy_inheritance: opt_out   # governed by active Profile
  parent_policy_exclusions:
    - policy_uuid: <uuid>   # explicitly excluded from cascading to this child
  cost_rollup_to_parent: true
  audit_visible_to_parent: true
  sovereign_boundary: independent   # child sovereignty independent of parent
```

### 4.4 Nested Tenant Use Cases

- **Enterprise structure:** Corporate → Business Unit → Team Tenants

- **Multi-region deployment:** Global Tenant → Regional Tenants → Zone Tenants

- **Multi-tier compliance:** Organization Tenant → PCI-scope Tenant → Payment-processing Tenant

- **Partner/customer isolation:** Platform Tenant → Customer A Tenant → Customer B Tenant

---

## 5. Federated Tenants

> **Parked with §3.6.** Everything below describes the intent of a federation, not a shape the model
> can currently carry — a federation's per-member roles need a member list, and a grouping derives its
> members from a rule.

### 5.1 Concept

A **Federated Tenant** structure is a `federation` group containing multiple independent `tenant_boundary` groups. Member Tenants maintain complete independence — the federation provides shared governance, consolidated visibility, and mutual cross-tenant authorization within the federation scope.

### 5.2 Federation Capabilities

- **Shared policy application:** `policy_collection` groups included in the federation apply to all member Tenants (per `shared_policy_inheritance` setting)

- **Cross-member visibility:** federation members can declare mutual `cross_tenant_authorization` scoped to federation membership — without requiring separate bilateral authorizations

- **Consolidated reporting:** cost, audit, and observability queries scoped to the federation group return aggregated results across all member Tenants

- **Federation-level governance:** policies targeting the federation group apply to all member Tenants

### 5.3 Federation vs Nesting

| Dimension | Nested Tenants | Federated Tenants |
|-----------|---------------|-----------------|
| Relationship | Parent-child hierarchy | Peer membership |
| Governance direction | Top-down from parent | Shared among peers |
| Independence | Child subordinate to parent | Members fully independent |
| Cost rollup | Mandatory to parent | Configurable |
| Use case | Enterprise hierarchy | Multi-organization collaboration |

---

## 6. Group Registry and API

### 6.1 Universal Registry

All groups are stored in a single **Group Registry** — a lifecycle store bound by contract, not technology ([data-model-core](data-model-core.md) §6 [D1]; git is the conforming homelab-profile carrier). The registry is queryable by any combination of fields.

### 6.2 Class-Filtered API Views

The universal registry exposes class-filtered views for convenience (illustrative endpoints; the
kind is the record's `resource_type`, §2.2):

| Endpoint | Equivalent filter |
|----------|----------------|
| `GET /tenants` | `resource_type=Grouping.Tenant` |
| `GET /resource-groups` | `resource_type=Grouping`, members are resource entities |
| `GET /policy-groups` | `resource_type=Grouping`, members are policies |
| `GET /policy-profiles` | `record_type=profile` |
| `GET /federations` | parked (§3.6) |

The plain-`Grouping` kinds are told apart by the three settings of §2.2, which have no machine home yet.

---

## 8. Rules

The structural invariants `GRP-INV-001`..`GRP-INV-006` are **defined once in §2.3** (every
GRP-* id has exactly one definition; [Resource Grouping](resource-grouping.md)'s GRP-003 is a
pointer to `GRP-INV-005` here). The
rules below add behavior on top of those invariants:

| Rule | Statement |
|--------|------|
| `GRP-007` | A grouping's `on_group_destroy` default is `detach`: destroying a group releases memberships and does not destroy members |
| `GRP-008` | *Retired.* It governed policy on a composite group, and the composite group is retired (§3.5) |
| `GRP-009` | Federation groups cannot override member Tenant isolation boundaries |
| `GRP-010` | Nested Tenant policy inheritance direction is governed by the active Profile — not per-group configuration |

---

## 9. Open Questions

| # | Question | Impact | Status |
|---|----------|--------|--------|
| 1 | Should composite group policy targeting emit a linting warning when no member_type_filter is declared? | Operational safety | Withdrawn — the composite group is retired (§3.5) |
| 2 | Should there be a maximum nesting depth for tenant_boundary groups? | Operational governance | ✅ Resolved — No. UDLM sets no nesting limit; an estate declares one as a policy, enforced at group creation time. Deep nesting complicates policy inheritance and the audit graph. |
| 3 | How does group membership interact with the Search Index? | Performance | ✅ Resolved — Group membership is indexed in the Search Index as a field on each entity record (member_of_groups: [uuid, ...]). The Search Index supports querying by group_uuid. Group membership changes trigger an incremental index update (not full rebuild). Staleness follows the standard Search Index model. |
| 4 | Should time-bounded memberships (expires_at) trigger notifications before expiry? | Consumer experience | Withdrawn — time-bounded membership is retired (§9a.4) |

---

## 9a. Grouping and Relationship Gap Resolutions

### 9a.1 Community Subclass Catalog (Q35)

The grouping vocabulary is closed — system behavior is tied to declared classes only. `group_subclass` is open and advisory. The control plane maintains a community subclass catalog as a non-authoritative reference shipped with the well-known Information Provider Registry:

```yaml
# Community subclass catalog (advisory — not enforced, not validated)
common_group_subclasses:
  resource_grouping:
    - subclass: cost_center
      description: "Financial cost attribution grouping"
    - subclass: business_unit
      description: "Organizational business unit"
    - subclass: project
      description: "Project-scoped resource collection"
    - subclass: environment
      description: "Environment grouping (prod/staging/dev)"
    - subclass: application
      description: "Application component grouping"
  policy_collection:
    - subclass: compliance_framework
      description: "Policies implementing a compliance framework"
    - subclass: technology_baseline
      description: "Technology-specific policy baseline"
```

Organizations freely declare subclasses not in the catalog — there is no validation or enforcement on subclass values.

### 9a.2 Group Sovereignty Interaction (Q36)

Sovereignty interaction is kind-specific:

| Kind | Cross-Sovereignty | Notes |
|-------------|-----------------|-------|
| `tenant_boundary` | **Never** | Structural — not configurable |
| `resource_grouping` | Permitted by default | Policy may restrict for classified resources |
| `policy_collection` | Always permitted | Policies have no sovereignty — governance artifacts |
| `layer_grouping` | Always permitted | Layers have no sovereignty |
| `federation` | Parked (§3.6) | Not buildable as specified |

```yaml
# illustrative: not the policy schema
# Policy restricting cross-sovereignty resource group membership
policy:
  type: validation
  enforcement_class: compliance
  rule: >
    If group.resource_type == Grouping
    AND member.classification_level IN [confidential, restricted]
    AND member.sovereignty_zone != group.primary_sovereignty_zone
    THEN gate: "Classified resources cannot join cross-sovereignty resource groups"
```

### 9a.3 Tenant Decommission Lifecycle (Q37)

Tenant decommission is the highest-stakes lifecycle operation in the control plane. It requires mandatory pre-decommission validation and follows a staged sequence.

**Phase 1 — Pre-decommission validation (blocking):**

- All resources in decommissionable state (not PROVISIONING or active incidents)

- Cross-tenant operational relationships accounted for (consuming Tenants notified)

- Allocated resources claimed by other Tenants addressed (returned or migrated)

- Active rehydration leases released

- Compliance holds reviewed (HIPAA/PCI records may need archival)

- Child tenant_boundary groups resolved first (GRP-INV-003)

**Phase 2 — Resource decommission (per lifecycle policy):**
```
For each resource in the Tenant:
  cascade → decommission resource (default for tenant_boundary)
  retain  → resource enters ORPHANED state (operator must rehome or destroy)
  notify  → alert owner; resource enters PENDING_DECOMMISSION
```

**Phase 3 — Group membership cleanup:**
- Remove Tenant from all group memberships
- Empty federation groups enter EMPTY state
- Orphaned child groups must have been resolved in Phase 1

**Phase 4 — Audit record archival:**
All audit records enter `all_retired` retention_status. They are **never destroyed** as part of Tenant decommission. Post-lifecycle retention clock starts per governing policy.

### 9a.4 Time-Bounded Group Membership (Q38) — retired

A grouping has no member records, so a membership cannot carry its own `valid_from`, `expires_at` or
`on_expiry`. Time-bounded membership and its rule, GRP-014, are retired. A grant that must end is a
`Grouping.Authorization`, which states its own `expires_at` (§13.2, CTX-009).

### 9a.5 Group Policy Inheritance — Nested Groups (Q39)

Policy inheritance for nested groups is kind-specific and profile-governed:

| Kind | Default | Profile Override |
|-------------|---------|----------------|
| `tenant_boundary` | None in UDLM | A profile sets `opt_out` (parent cascades unless child excludes) or `opt_in` (`groups.tenant_boundary_inheritance`) |
| `resource_grouping` | Not applicable | Resource groups are tags — policies target them, not inherit through them |
| `policy_collection` | Not applicable | Policy collections use `extends` for inheritance |
| `federation` | `opt_in` | Peer consent always required — not configurable |

```yaml
# illustrative: shape of the record, not schema-checked
# Nested group policy inheritance declaration
grouping:
  resource_type: Grouping
  parent_group_uuid: <corporate-tenant-uuid>
  policy_inheritance: opt_out     # governed by active Profile
  parent_policy_exclusions:
    - policy_uuid: <uuid>         # explicitly excluded from cascading to this child
```

---

## 10. Further rules for grouping

| Rule | Statement |
|--------|------|
| `GRP-011` | The set of grouping kinds is closed — system behavior is tied to declared classes only. group_subclass is open and advisory. The control plane maintains a community subclass catalog as a non-authoritative reference. No validation or enforcement on subclass values. |
| `GRP-012` | Sovereignty interaction is kind-specific. Groups of kind tenant_boundary never span sovereignty boundaries (structural). Groups of kind resource_grouping may span sovereignty boundaries by default — policy may restrict for classified resources. Groups of kind policy_collection and layer_grouping are always permitted cross-sovereignty. |
| `GRP-013` | Tenant decommission requires pre-decommission validation (resource state, cross-tenant relationships, compliance holds, child group resolution). Resources follow declared lifecycle policy. Child tenant_boundary groups must be resolved before parent decommission. Audit records enter post-lifecycle retention — never destroyed as part of Tenant decommission. |
| `GRP-014` | *Retired.* It governed time-bounded membership, which needs member records a grouping does not have (§9a.4) |
| `GRP-015` | Group policy inheritance is kind-specific and profile-governed. tenant_boundary: `opt_out` or `opt_in`, set by the active profile; UDLM sets none. federation: always opt_in — peer consent required. resource_grouping and policy_collection: not applicable. |

## 11. Related Concepts

- **[resource-grouping.md](resource-grouping.md)** — original resource grouping model, now implemented via `resource_type: Grouping`

- **Policy Organization** (now the policy-contract / policy-groups model) — Policy Groups and Profiles, now implemented via the policy collection kind (a plain `Grouping`) and `record_type: profile`

- **[entity-relationships.md](entity-relationships.md)** — cross-tenant authorized relationships between groups

- **[universal-audit.md](../contracts/universal-audit.md)** — all group changes produce audit records

- **[ingestion-model.md](../lifecycle/ingestion-model.md)** — migration of existing constructs to universal groups

---

## 13. Cross-Tenant Authorization Lifecycle

### 13.1 What Cross-Tenant Authorizations Are

A `cross_tenant_authorization` is a `Grouping.Authorization` record. It is the formal mechanism by which one Tenant grants another Tenant permission to reference, allocate from, or stake a resource that belongs to the granting Tenant.

Without a cross-tenant authorization, entities in different Tenants cannot form relationships. The authorization is the bridge that enables cross-Tenant resource sharing while maintaining isolation.

### 13.2 Authorization Lifecycle

```yaml
# illustrative: the fields are the Grouping.Authorization class's
# (registry/classes/access/authorization/grouping/authorization.yaml); the worked
# record is registry/examples/example-cross-tenant-authorization.yaml
cross_tenant_authorization:
  entity_uuid: <uuid>
  resource_type: Grouping.Authorization
  handle: "platform/grant/vlan-100-to-appteam"
  tenant_uuid: <networkops-tenant-uuid>       # the grant lives in the granting tenant

  fields:
    membership_criterion: estate?uuid=in=(<vlan-100-uuid>)   # the authorized resources (URF)
    granted_by: <networkops-tenant-uuid>
    granted_to: <appteam-tenant-uuid>
    authorized_operations: [stake, read]

    # Ending criteria (CTX-009). expires_at is required: no grant is open-ended by omission.
    valid_from: <ISO 8601>
    expires_at: <ISO 8601>
    ends_when:                      # optional; threshold and scores are stated, never defaulted
      threshold: 1                  # ends when the held scores reach this; 1 = any one
      criteria:
        - kind: bound               # the grant serves one request, order or system
          to: <system-uuid>
          score: 1
        - kind: uses                # at most this many relationships formed under it
          max: 20
          score: 1
        - kind: bound               # a negative score is an exception: keeps the grant
          to: <system-uuid>         # alive while the system it serves is still realized
          score: -100

    platform_managed: false         # true when a platform admin created it (CTX-004)
  # who created it, and when, is the submission's audit record (layering-and-versioning §4b.1)
```

### 13.3 Who Creates Cross-Tenant Authorizations

| Creator | Scenario | How it is recorded |
|---------|---------|-------------------|
| Granting Tenant Admin | Standard: NetworkOps authorizes AppTeam to use VLAN-100 | `platform_managed` is `false` or absent |
| Platform Admin | Emergency or platform-managed shared infrastructure | `platform_managed: true` (CTX-004) |
| Pre-authorization policy | Policy automatically authorizes based on conditions | No field names the policy. Who created the grant is in the submission's audit record (§13.2) |

### 13.4 Revocation and Its Consequences

When a cross-tenant authorization is revoked:

```
Authorization revoked (by granting Tenant admin, platform admin, or expiry)
  │
  ▼ All active allocations and stakes under this authorization are identified
  │
  ▼ For each active allocation / stake:
  │   Entity enters PENDING_REVIEW state
  │   pending_review_record created:
  │     trigger: cross_tenant_auth.revoked
  │     resolution_options: [re_authorize, release, migrate, escalate]
  │
  ▼ Notifications sent:
  │   Granting Tenant Admin
  │   Receiving Tenant Admin
  │   Each affected resource owner
  │   Platform Admin (if platform_managed authorization)
  │
  ▼ Resolution deadline: PT72H (configurable per profile)
  │
  └── On deadline: on_deadline_exceeded recovery policy fires
```

### 13.5 Rules for cross-tenant authorization

| Rule | Statement |
|--------|------|
| `CTX-001` | A cross-tenant relationship requires an active cross-tenant authorization, or a resource type that declares itself publicly_stakeable / publicly_allocatable in its Resource Type Spec. The edge names which (CTX-010). |
| `CTX-002` | Cross-tenant authorization revocation places all active dependent entities in PENDING_REVIEW. Revocation does not immediately release allocations. |
| `CTX-003` | Cross-tenant authorization expiry is treated identically to explicit revocation. |
| `CTX-004` | Platform Admin may create cross-tenant authorizations on behalf of any Tenant. All platform-managed authorizations carry a platform_managed flag and are visible in the platform admin audit log. |
| `CTX-005` | The **required-grant set** for a request or catalog offering is a **preview**, listed from its edge graph before admission so a Tenant learns which grants to ask for. It authorizes nothing: the grant behind an edge is the one the edge names (CTX-010). |
| `CTX-006` | **Structural release.** The existence of a cross-tenant edge, its relation and nature, its target's owning authority and resource type, and the grant's status are releasable to the requesting Tenant. The target's spec, configuration, and realized outputs are NOT. A tenant boundary governs what a subject may *do*, not what a subject may *know*; a profile may narrow what is released but may not withhold the existence of a required grant. |
| `CTX-007` | A cross-tenant act is audited to **both** the granting and the receiving Tenant. A `platform_managed` authorization (CTX-004) is visible to the Tenant on whose behalf it was created, not only to the platform administrator — a grant made in a Tenant's name is auditable by that Tenant. |
| `CTX-009` | A grant ends by criteria it states, never by omission. `expires_at` is required. `ends_when` may add criteria (`bound`, `uses`, `quota`, `time`), each with a score, and a threshold: the grant ends when the scores of the criteria that hold reach the threshold. A negative score is an exception that keeps the grant alive. The list order breaks ties. Use counts are derived from the relationships formed under the grant, not stored. Ending follows CTX-002. There is no auto-renew: a renewal is a new grant. (#406) |
| `CTX-008` | A resource type declaring `publicly_stakeable` / `publicly_allocatable` satisfies CTX-001 as a **standing declaration**. The required-grant set reports it as *satisfied by standing declaration* rather than omitting it, so the relationship stays visible. The declaration waives the per-grant authorization, never the boundary: ownership, revocation, and decommission behave exactly as for a granted stake. |
| `CTX-010` | **A cross-tenant edge states its target's tenant and names its grant.** It carries `target_tenant_uuid` and an `authorization_ref` to the `Grouping.Authorization` that allows it, unless the target's type is a standing declaration (CTX-008). The gate verifies each statement: the tenant matches the target, and the grant exists, was granted by the target's tenant to the holder, and scopes the target. Nothing is inferred; a grant that merely fits is refused. Gate: `tests/check_grant_derivation.py`. |

**Conformance targets (ADR-066; the discipline is #419).** The list below names, for four of the rules above, the class of product each binds
and whether this repository can check it. A rule this repository cannot check is not
thereby unenforced — it is evidenced by a peer implementation, and saying so is the point.

- **CTX-005** — target **control-plane**. Not checkable here: the derivation is provable (a reference
  implementation over the edge graph, the #321 split), but the refusal *timing* is runtime. The record
  to diff against is `Grouping.Authorization`; the diff itself runs in the control plane.
- **CTX-006** — target **control-plane**. Not checkable here: a release decision taken at query and
  enforcement time (ADR-041 egress, structural surface).
- **CTX-007** — target **control-plane**. Not checkable here: an audit-routing behavior.
- **CTX-008** — target **udlm-artifact** *and* control-plane. The declaration's coherence **is** checked
  here — `publicly_stakeable` requires `ownership_model: shareable`, `publicly_allocatable` requires a
  pool (`registry/tools/validate.py` `check_ownership_declaration`, landed with OWN-007/OWN-008). Its
  *effect* on the required-grant set is control-plane.

This is the first rule family authored under the conformance-target discipline; the other rule
families are backfilled separately rather than retrofitted here.

---

*Part of the UDLM specification. For contributions see [CONTRIBUTING.md](../../../CONTRIBUTING.md).*
