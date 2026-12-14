# UDLM — Ingestion Model

**Related Documents:** [Context and Purpose](../foundations/context-and-purpose.md) | [Four States](../foundations/four-states.md) | [Resource/Service Entities](../foundations/resource-service-entities.md) | [Entity Relationships](../foundations/entity-relationships.md) | [Resource Grouping](../foundations/resource-grouping.md)

> The three foundational abstractions — Data, Provider, and Policy — are defined in
> [foundations.md](../foundations/foundations.md). This document applies two of them.
> Data: ingestion state artifacts. Provider: discovery provider invocation.

---

## 1. Purpose

The UDLM Ingestion Model is the **unified substrate contract for bringing entities that exist outside lifecycle control into governance**. It applies to multiple distinct sources:

- **Brownfield Discovery** — entities discovered by a Service Provider that already exist in the infrastructure but are unknown to the implementation
- **Manual Import** — entities imported from external systems (CMDBs, spreadsheets, legacy records) during onboarding
- **Legacy Import** — entities migrated from a prior incompatible system

All sources follow the same pattern: ingest, enrich, and promote. The same data structures, the same governance policies, the same audit trail, and the same transitional holding mechanism apply regardless of source.

**The three-step pattern:**

```
1. INGEST   — bring the entity into the substrate with whatever identity and metadata is available
2. ENRICH   — associate business data, ownership, Tenant assignment, and relationships
3. PROMOTE  — transition from holding state to full lifecycle ownership
```

---

## 2. Design Principles

**Unified model — minimum variance.** All ingestion sources are the same fundamental operation. One model, one audit record structure, one set of governance policies.

**Non-blocking.** Entities that cannot be immediately assigned a Tenant do not block migration or discovery. They land in the `__transitional__` Tenant and are resolved progressively. Migration does not require every entity to be assigned before any entity can proceed.

**Provenance transparency.** Ingested entities are honest about their provenance depth. The audit record of an ingestion (`migration` or `discovery`) signals that the chain has limited depth. The admitting seal carries the confidence level (§5).

**Promotion gates governance.** An entity in a holding state cannot be the parent of a new allocated resource claim, cannot be used as a hard dependency by new requests, and cannot receive new operational relationships until promoted. Informational relationships are permitted — entities can be referenced during enrichment.

**Audit completeness.** Every admitting write is sealed, and the seal carries the ingestion evidence (§5). Every Tenant assignment, enrichment action, and promotion event is recorded with actor, timestamp, and reason.

---

## 3. Ingestion Conditions

Brownfield ingestion is the `adoption` operation (policy-contract §2.2): a policy decides whether the
observation counts and who owns it, a provider claims it, and a candidate intent is run dry, approved
and converged. `INGESTED`, `ENRICHING` and `PROMOTED` are condition types on the entity's
`status.conditions` that track that progress. They are never values of `lifecycle_state`
(data-model-core §3: it is the only lifecycle enum).

```text
INGESTED
  │  Entity exists in the substrate. Minimal metadata. Tenant may be __transitional__.
  │  Action: enrich — add business data, assign relationships, assign real Tenant
  ▼
ENRICHING
  │  Tenant assigned. Metadata being completed. Relationships being established.
  │  Action: complete enrichment, satisfy governance requirements
  ▼
PROMOTED
  │  All required fields present. Governance satisfied. Adoption approved.
  ▼
lifecycle_state: Realized  (the standard lifecycle from here; the ingestion conditions clear)
```

### 3.1 What each condition allows

| Condition | Tenant | New Requests Can Use? | Parent for Allocations? | New Relationships? |
|-------|--------|----------------------|------------------------|-------------------|
| `INGESTED` | `__transitional__` or assigned | No | No | Informational only |
| `ENRICHING` | Assigned | No | No | Informational only |
| `PROMOTED` | Assigned | Yes | Yes | All types |
| none (`Realized`) | Assigned | Yes | Yes | All types |

### 3.2 Promotion Requirements

Before an entity can be promoted, the following must be satisfied:

- Assigned to a real Tenant (not `__transitional__`)
- All `universal` fields on the Resource Type Specification are populated
- All `constituent` relationships declared on the Resource Type Specification are resolved
- At least one actor has reviewed and authorized the promotion
- `ingestion_record.enrichment_status` is `complete`

---

## 4. The `__transitional__` Tenant

The `__transitional__` Tenant is a substrate-required system artifact — a system-managed holding area for entities that have been ingested but not yet assigned to a real Tenant. Any UDLM-conformant implementation MUST provide this Tenant.

```yaml
# illustrative: shape of the record, not schema-checked
tenant:
  uuid: <system-assigned — stable across deployments>
  handle: "__transitional__"
  type: system_managed
  purpose: ingestion_holding
  governance:
    max_residency_days: 90          # configurable per deployment
    on_max_residency: escalate      # escalate | block | alert
    escalation_endpoint: <notification endpoint — platform admin>
  # cross-tenant participation is a policy's decision (REL-012)
  status: active
```

**Substrate-required properties:**
- Cannot be deleted
- Cannot be renamed
- Cannot be used for new resource provisioning — only ingestion assignment
- Entities in `__transitional__` are fully auditable and visible
- Governance policy enforces maximum residency and escalation

---

## 5. Ingestion Evidence — Carried on the ADR-059 Provenance Surface

How an entity entered the substrate is provenance, and provenance has one home: the ADR-059
dual-record surface. An ingestion is a write, so it is **sealed** — the L2 OpenLineage seal for
the admitting write carries the ingestion evidence in its facets. The admission rule supplies the
pathway (`pathway_ref` = the discovery run for brownfield, the request for imports). There is no
separate ingestion record kind.

The seal for an admitting write MUST carry, per source:

- **Always:** the `ingestion_source` (`legacy_import | brownfield_discovery | manual_import`),
  the admitted entity uuid, the tenant assignment (`assigned_tenant_uuid` or `__transitional__`),
  the `assignment_method` (`auto | manual | transitional`) with its human-readable
  `assignment_signal`, the assigning actor, and the `ingestion_confidence`
  (`high | medium | low` — low always lands `__transitional__`)
- **Legacy import:** the original identifier (name, IP, hostname, or prior-system uuid) and the
  key legacy fields snapshotted at migration time
- **Brownfield discovery:** the seeding Discovered-state reference and the discovering
  provider — already what the discovery-run anchor carries
- **Manual import:** the source system name and its reference identifier

Enrichment after admission (tenant assignment, relationship additions, field enrichment,
promotion) is not a status ledger on a record — each enrichment is itself a sealed write,
and the enrichment history **is** the seal sequence.

---

## 6. Auto-Assignment Signals (Substrate Contract)

When an entity is ingested, the implementation attempts auto-assignment to a real Tenant using the following signal taxonomy (closed substrate vocabulary):

| Signal | Token | Confidence | Description |
|--------|-------|-----------|-------------|
| Explicit ownership metadata | `explicit_tenant_tag` | High | Business unit, cost center, or team tag on the resource maps unambiguously to a Tenant |
| Resource group membership | `resource_group` | High | Resource belongs to a group that maps to a known Tenant |
| Request history | `request_history` | High | Legacy record identifies the requesting team, which maps to a Tenant |
| Network / location context | `network_context` | Medium | Resource's location, VLAN, or network segment maps to a Tenant by convention |
| Naming convention | `naming_convention` | Medium | Resource name matches a known Tenant naming pattern |
| Provider context | `provider_context` | Medium | Resource was provisioned by a known provider associated with a Tenant |
| No signal found | `default_tenant` | Low | No auto-assignment possible — entity goes to `__transitional__` |

Multiple signals can be combined. If signals conflict, the higher-confidence signal wins and the conflict is recorded in the admitting seal with `ingestion_confidence: medium` regardless of individual signal strengths.

The **priority order** in which signals are evaluated is an implementation configuration choice (declared in a platform-domain layer), but the substrate requires:
- `explicit_tenant_tag` MUST always have highest priority when present.
- `default_tenant` MUST always have lowest priority.
- Middle signals MAY be reordered per implementation or deployment.

---

## 7. Brownfield Ingestion

### 7.1 Overview

Brownfield ingestion brings infrastructure that already exists in the real world — but is unknown to the substrate — under lifecycle management. The source is the **Discovered State**: a Service Provider interrogates existing infrastructure and creates Discovered State records for everything it finds.

This is the "greening the brownfield" use case — taking an unmanaged estate and progressively bringing it under governance without requiring a big-bang cutover.

### 7.2 Brownfield Flow

```
Service Provider performs discovery scan
  │  Interrogates existing infrastructure
  │  Creates Discovered State records for all found entities
  │
  ▼  The implementation identifies "unmanaged" discovered entities
  │  Discovered State records with no matching Realized State = unmanaged
  │  These are brownfield candidates
  │
  ▼  Ingestion initiation
  │  Platform admin or automated policy initiates ingestion
  │  The implementation creates entity stubs with:
  │    - New UUID (implementation-assigned)
  │    - ingestion_source: brownfield_discovery
  │    - Condition: INGESTED
  │    - Tenant: __transitional__ (pending enrichment)
  │    - an admitting seal that cites the Discovered-state reference (§5)
  │
  ▼  Enrichment
  │  Business data associated (owner, cost center, purpose)
  │  Tenant assigned based on auto-assignment signals
  │  Relationships established to other entities
  │  Missing fields populated from discovery data
  │
  ▼  Promotion
  │  Review and authorization by responsible actor
  │  Condition: ENRICHING → PROMOTED (adoption approved, policy-contract §2.2)
  │  The implementation assumes lifecycle ownership:
  │    - Discovered State record becomes the initial Realized State
  │    - The ingestion conditions clear; lifecycle_state is Realized
  │    - Drift detection active from this point forward
  │
  ▼  Realized
     The implementation now manages the full lifecycle of this previously unmanaged entity
```

### 7.3 Discovered → Realized Promotion Contract

When a brownfield entity is promoted, its Discovered State record is promoted to become the
initial Realized State — the moment the implementation assumes lifecycle authority. Promotion
is a state transition, so its record is the entity's **receipt** (ADR-059: states + pin +
integrity — the initial Realized snapshot seeded from discovery, `source.kind: discovery` on its
provenance entry). Its evidence is the promotion's **seal**, which MUST cite: the
seeding Discovered-state reference, the admitting ingestion seal, the promoting actor, and the
promotion instant. No separate promotion record kind exists.

From this point, the standard drift detection cycle runs: future discoveries are compared against the Realized State and any deviations are flagged as drift.

---

## 8. Relationship to the Four States

Ingestion interacts with the Four States model as follows:

| Ingestion Source | States Involved | Flow |
|-----------------|----------------|------|
| Legacy import | Intent → Requested → (no Realized yet) | Legacy records treated as incomplete Requested State; migration creates minimal Realized State |
| Brownfield Discovery | Discovered → Realized | Discovered State is promoted to Realized State at promotion |
| Manual Import | None initially | Entity stub created; no prior state records; Realized State created at promotion from import data |

In all cases: once an entity is marked `PROMOTED`, it has a Realized State record and full Four States tracking begins.

---

## 9. Rules — Full List

| Rule | Statement |
|------|-----------|
| `ING-001` | Every entity ingested must be assigned to exactly one Tenant — either a real Tenant or `__transitional__` — before it is eligible for new requests. |
| `ING-002` | Entities with an `INGESTED` or `ENRICHING` condition may not be the parent resource for a new allocated resource claim. |
| `ING-003` | The `__transitional__` Tenant is system-managed — cannot be deleted, renamed, or used for new resource provisioning. |
| `ING-004` | Every ingested entity must carry an `ingestion_record` in its provenance chain. |
| `ING-005` | Entities in `__transitional__` beyond `max_residency_days` must trigger the configured escalation action. |
| `ING-006` | A brownfield entity may not be marked `PROMOTED` without explicit actor authorization. |
| `ING-007` | At promotion, the Discovered State record must be promoted to Realized State — this is the moment the implementation assumes lifecycle ownership. |
| `ING-012` | Ingestion signal priority order is declared in a platform domain layer and configurable per deployment. `explicit_tenant_tag` always has highest priority. `default_tenant` always has lowest priority. Middle signals are reorderable. |
| `ING-013` | Bulk entity promotion is supported with profile-governed maximum batch sizes and approval requirements. Preview required before confirmation. Rollback window applies. Single `BULK_PROMOTE` audit record with full member list. |
| `ING-014` | Maximum ingestion sources per entity is profile-governed. Exceeding the maximum triggers `warn` or `reject` per policy. |
| `ING-015` | Ingested entities may be associated with Resource Type Specifications and promoted to Service Catalog items. Drift detection operates bidirectionally between the ingested entity and its associated catalog item. |
| `ING-016` | A composition record is **never offered**. It carries no `supports` and no catalog projection; it MAY be realized by the tenant that owns it and MUST NOT be presented to another tenant. Offering something to others is a claim requiring a version, a narrowing check against a parent, and a named owner — which is what a class carries and a composition record does not. |
| `ING-017` | Promotion is an act of **ownership**, and it is a round trip. A composition record reaches `canonical` only when a class has been minted from it, the record names that class (`promoted_to`), and the class names the record it came from (`promoted_from`). A record claiming acceptance without naming what it became records an outcome nobody can verify. |
| `ING-018` | A composition record **survives its promotion**. The class does not consume it. Re-ingestion of the same source (`provenance.source_ref`) MUST resolve to the existing record rather than creating a second one — otherwise every re-import of an unchanged diagram appears as a brand-new composition. |
| `ING-019` | A composition synthesized from an external artifact carries `provenance.origin: discovered_derived`, never `declared` — the same rule brownfield entity ingestion already applies. Inferred content is never silently presented as human-declared, however clean the mapping was. |
| `ING-020` | The promotion decision that cannot be derived is **which values are choices**. An ingested composition states fixed values; a class must declare what may VARY (`supports`). Nothing computes that split — it is the judgement the review exists to make, and the reason promotion is a governed process rather than a conversion. |

---

## 10. Related Concepts

- **`__transitional__` Tenant** — system-managed holding Tenant for unassigned ingested entities
- **Ingestion evidence** — carried on the seal of the admitting write (§5). There is no separate ingestion record kind.
- **Four States** — Discovered State is the entry point for brownfield ingestion; Realized State is the output of promotion
- **Brownfield** — existing infrastructure not yet under lifecycle management
- **Drift Detection** — begins for brownfield entities at the moment of promotion
- **Greening the Brownfield** — the progressive process of bringing unmanaged infrastructure under lifecycle control

---

*UDLM substrate document. Implementation-specific ingestion engine implementation, Information Provider polling/webhook integration mechanics, enrichment policy enforcement code, auto-assignment execution, and ingestion scheduling live in the consuming implementation's documentation.*
