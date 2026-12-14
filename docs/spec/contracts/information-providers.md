# UDLM — Information Providers

**Related Documents:** [Class Tiers](../foundations/class-tiers.md) | [Resource/Service Entities](../foundations/resource-service-entities.md) | [Entity Relationships](../foundations/entity-relationships.md)

> The three foundational abstractions — Data, Provider, and Policy — are defined in
> [foundations.md](../foundations/foundations.md). This document details one of them:
> the Provider abstraction — the Information Provider capability extension.

---

## 1. Purpose

An **Information Provider** is a registered control-plane provider that serves as the authoritative source for a specific category of data that the control plane needs to reference but does not own. It exposes external data to the control plane through a standard interface, enabling the control plane to look up, verify, and relate external records without caching or owning them.

In the unified provider model ([provider-contract.md](provider-contract.md) §8), an "Information Provider" is a provider that declares the **`serve_data`** capability — fixed provider *types* are superseded by capability declarations, and "Information Provider" is the convenience label for a provider that declares it. A provider MAY declare `serve_data` alongside others (e.g. an IPAM that both serves data and realizes resources). This document details the `serve_data` capability; it follows the same registration, health check, trust, and contract model as any provider — adapted where applicable to the lookup-only nature of information retrieval.

---

## 2. Why Information Providers Exist

The control plane manages the lifecycle of resources it provisions. But resources exist in a broader organizational context — they are owned by business units, attributed to cost centers, associated with product owners, governed by regulatory scopes. This contextual data lives in authoritative external systems (HR systems, finance systems, CMDBs, ITSM tools) that the control plane does not and should not own.

Without a formal model for referencing external data, organizations face two bad choices:
- **Copy the data into the control plane** — creating duplication, staleness, and an ownership conflict with the authoritative system

- **Ignore the data** — losing business context, cost attribution, and compliance traceability

Information Providers solve this by giving the control plane a standard, stable, governed interface to external data without requiring ownership transfer.

---

## 3. The `serve_data` Capability in the Provider Ecosystem

All providers implement one unified base contract and declare **capabilities** rather than belonging to a fixed type. The capability vocabulary — `realize_resources`, `serve_data`, `authenticate`, `federate`, `execute_workflows` — is defined in [provider-contract.md](provider-contract.md); legacy type names remain as convenience labels for common capability profiles. The `serve_data` capability contrasts with the others by data direction and ownership:

| Capability (legacy label) | Purpose | Data Direction | Implementation Owns Result? |
|--------------|---------|---------------|-----------------|
| **`realize_resources`** (Service Provider) | Executes work, realizes resources | implementation → provider → implementation | Yes — the implementation owns the realized entity |
| **`serve_data`** (Information Provider) | Serves authoritative external data | implementation → provider (lookup only) | No — the external system is authoritative |
| **composite service definition** | Composes multiple providers | implementation → each constituent's provider → implementation | Yes — the implementation owns the composite result |

---

## 4. Information Provider Contract

Information Providers follow the same provider contract model as Service Providers where applicable. The contract dimensions are:

### 4.1 Registration Contract
Same model as Service Providers. Information Providers register with the control plane declaring their endpoint, the information types they implement, their lookup capabilities, and their extended schema.

### 4.2 Health Check Contract
Same model as Service Providers. Information Providers expose a `/health` endpoint. The control plane polls it on the declared interval, and the health states and responses of [provider-contract.md](provider-contract.md) §3 apply. An Information Provider whose status reaches `DEGRADED` or `UNAVAILABLE` is excluded from lookups — relationships referencing it are flagged for on-demand verification fallback.

### 4.3 Trust Contract
Same model as Service Providers. Information Providers must be registered, validated, and certified before the control plane will accept their data. The chain of trust applies to data returned by Information Providers — provenance records the provider UUID for every field sourced from an Information Provider.

### 4.4 Capacity Contract
Adapted for lookup capacity rather than resource provisioning capacity. Information Providers declare and report their query capacity — requests per second, rate limits, availability windows.

```yaml
# illustrative: provider-registration.schema.json is closed and has no capacity field yet (#634); the serve_data profile carries max_queries_per_second
capacity_registration:
  provider_uuid: <uuid>
  registration_timestamp: <ISO 8601>
  capacity_by_information_type:
    - information_type_uuid: <uuid>
      queries_per_second: 1000
      rate_limit_window: 60s
      availability: 99.9%
```

### 4.5 Lifecycle Event Contract
Same model as Service Providers. Information Providers have a contractual obligation to notify the control plane when records they have provided references for change status. The control plane receives the notification and updates the external entity reference record accordingly.

**Reportable event types for Information Providers:**

| Event Type | Description | Control-plane response |
|------------|-------------|--------------|
| `RECORD_DEACTIVATED` | A referenced record has been deactivated | Update reference status, Policy Engine evaluation |
| `RECORD_MERGED` | Two records merged — UUID may change | Update external_uuid in reference record |
| `RECORD_SPLIT` | One record split into multiple | Policy Engine evaluation — which new record applies? |
| `UUID_CHANGED` | Record UUID changed in external system | Update external_uuid, re-verify all references |
| `DATA_UPDATED` | Standard field values changed | Update last_verified, notify relationships |
| `PROVIDER_DEGRADED` | Provider is degraded but operational | The control plane flags affected references for on-demand verification |

### 4.6 Naturalization/Denaturalization Contract
Information Providers translate their native data format (HR system JSON, finance system XML, LDAP records, REST APIs) into the control plane unified data model format. The translation is the provider's responsibility — the control plane always receives data in control-plane format.

---

## 5. Standard vs Extended Data

### 5.1 Standard Data (control-plane-defined)

Fields that are part of the control-plane-specified schema for an information type. The control plane core uses these fields for lookups, relationship matching, policy evaluation, and display. They are portable across all implementations of that information type.

The control plane only relies on standard data for operational decisions. Extended data is carried in the payload but is not used for control-plane core operations.

### 5.2 Extended Data (organization-defined)

Additional fields organizations add to enrich the standard schema for their specific needs. Declared in the provider's extended schema registration. The control plane carries extended data in the payload for downstream consumers — policy engines, cost analysis tools, reporting — that know how to use them.

```yaml
# illustrative: no registry schema carries this shape yet
# Standard + Extended data example — Business.BusinessUnit
business_unit_record:
  # Standard fields — the control plane defined, used for lookups
  uuid: "bu-uuid-001"
  name: "Payments Platform"
  code: "BU-PAY"
  parent_uuid: "bu-uuid-root"
  organization_uuid: "org-uuid-001"
  status: active

  # Extended fields — organization defined
  extensions:
    profit_center_code: "PC-4421"
    regulatory_jurisdiction: "EU"
    trading_desk_id: "TD-007"
    risk_tier: 1
    internal_charge_code: "IC-PAY-001"
```

---

## 6. Lookup Key Model

The control plane looks up external records using a stable primary key — always the external UUID where available — with a fallback chain for systems that don't support UUID-based lookup.

### 6.1 External Entity Reference Structure

```yaml
# illustrative: the record that stands for an external datum (entity-relationships §10.4); no registry schema governs it
external_entity_reference:
  uuid: <control-plane-generated uuid — stable internal anchor>
  # the control plane UUID is what gets stored in relationship declarations
  # If the external system changes its UUID, only this record changes
  # All relationships pointing to this uuid remain valid

  external_uuid: <stable uuid from the external system>
  information_provider_uuid: <uuid of registered Information Provider>
  information_type_uuid: <uuid of information type in the registry>
  information_type_name: Business.BusinessUnit

  lookup_method:
    primary_key: external_uuid
    # Always attempted first
    fallback_keys:
      - field: code
        value: "BU-PAY"
      - field: name
        value: "Payments Platform"
    # Fallback keys tried in order if primary_key lookup fails

  # Non-authoritative display cache — for UI convenience only
  display_name: "Payments Platform"
  display_name_authoritative: false

  verification:
    last_verified: <ISO 8601>
    last_verified_method: <scheduled|on_demand|provider_push>
    verification_status: <verified|stale|unverifiable|deactivated>
    next_scheduled_verification: <ISO 8601>

  status:
    state: <active|stale|unverifiable|deactivated>

  provenance:
    <standard provenance metadata>
```

### 6.2 Why the control plane UUID Wraps External UUID

The control-plane-generated UUID is the stable internal anchor. This means:
- All relationship declarations inside the control plane reference the control-plane UUID

- If the external system changes its UUID (migration, system upgrade), only the `external_entity_reference` record needs updating

- All relationships pointing to the control plane UUID remain valid without modification

- The provenance chain tracks the change via the `UUID_CHANGED` lifecycle event

---

## 7. Three-Mode Verification Model

The control plane uses a trust-but-verify approach to external entity references. The external system is trusted as authoritative for the data — the control plane does not validate content. But the control plane verifies that references remain valid — the UUID still exists and the record is still active.

### 7.1 Mode 1 — Scheduled Verification (control-plane-initiated)

The control plane calls the Information Provider's `/verify/{uuid}` endpoint on a configurable schedule for all registered external entity references. Default frequency: configurable — suggested minimum twice daily. Updates `last_verified` and `verification_status`.

### 7.2 Mode 2 — Provider Push (Information Provider obligation)

The Information Provider notifies the control plane when a referenced record changes status. This is a contractual obligation — same model as Service Provider lifecycle events. The control plane receives the notification, updates the external entity reference, and the Policy Engine evaluates the appropriate response.

### 7.3 Mode 3 — On-Demand Verification (fallback)

When a relationship involving an external entity reference is accessed during request processing, policy evaluation, or drift detection, the control plane can verify the reference in real time before relying on it. Used when:
- `last_verified` is beyond the acceptable staleness window
- The operation requires high confidence
- Scheduled verification returned `stale` or `unverifiable`

### 7.4 Verification Fallback Chain

```
External entity reference accessed
  │
  ▼
Is verification_status: verified AND last_verified within window?
  │ Yes → proceed with reference
  │ No ↓
  ▼
Mode 3 — on-demand verify via Information Provider /verify/{uuid}
  │ Success → update last_verified, verification_status: verified, proceed
  │ Failure ↓
  ▼
Policy Engine evaluates:
  Options (configurable per information type and organizational policy):
    block_request   — reject request until reference is verified
    warn_and_proceed — proceed with warning recorded in provenance
    use_display_only — use display_name only, no operational reliance
    escalate        — notify appropriate personas for human resolution
```

---

## 8. Information Type Registry

Information types are ordinary classes in the registry, named `Base[.Type]` like any other (naming-conventions §1). Same versioning, same deprecation model, same governance.

### 8.1 Standard Information Type Categories

| Category | Description | Examples |
|----------|-------------|---------|
| `Business.*` | Business organizational data | BusinessUnit, CostCenter, ProductOwner |
| `Identity.*` | Identity and access data | Person, ServiceAccount; a group is the separate Base `IdentityGroup` |
| `Compliance.*` | Regulatory and compliance data | RegulatoryScope, AuditFramework |
| `Operations.*` | Operational reference data | Runbook, SLA, SupportContract |

### 8.2 Example Information Types

These show the shape. `Identity.Person` is a registered class; the `Business.*`, `Compliance.*` and `Operations.*` types are not in the registry yet.

```yaml
# illustrative: the shape of an information type; no Business.* class is registered
# Business.BusinessUnit
information_type:
  uuid: <uuid>
  name: Business.BusinessUnit
  category: Business
  version: 1.0.0
  standard_fields:
    - name: uuid
      type: string
      required: true
      lookup_supported: true
    - name: name
      type: string
      required: true
      lookup_supported: true
    - name: code
      type: string
      required: false
      lookup_supported: true
    - name: parent_uuid
      type: string
      required: false
      lookup_supported: false
    - name: organization_uuid
      type: string
      required: true
      lookup_supported: false
    - name: status
      type: enum
      values: [active, inactive]
      required: true
      lookup_supported: false
  extended_fields_permitted: true
  status: active

# Business.CostCenter
information_type:
  uuid: <uuid>
  name: Business.CostCenter
  standard_fields:
    - name: uuid
      lookup_supported: true
    - name: name
      lookup_supported: true
    - name: code
      lookup_supported: true
    - name: owner_uuid
      lookup_supported: false
    - name: budget_period
      lookup_supported: false
    - name: status
      lookup_supported: false
```

For a registered class, read the class: `registry/classes/access/identity/identity/person.yaml`.

### 8.3 Custom Information Types

Organizations register custom information types following the same model:

```yaml
# illustrative: no registry schema carries this shape yet
custom_information_type:
  uuid: <uuid>
  name: <Base.Type>
  # Must use a non-reserved category prefix or register a new one
  category: <existing category or new custom category>
  version: <Major.Minor.Revision>
  registered_by_tenant_uuid: <uuid — or null for global>
  standard_fields:
    <list of standard fields>
  extended_fields_permitted: <true|false>
  status: <active|deprecated|retired>
```

---

## 9. Information Provider Registration

```yaml
# illustrative: every provider registers with provider-registration.schema.json (provider-contract §2), which is closed; most fields below are not in it yet (#634)
information_provider_registration:
  uuid: <uuid>
  name: <provider name>
  display_name: <human-readable name>
  version: <Major.Minor.Revision>

  implements:
    - information_type_uuid: <uuid>
      information_type_name: Business.BusinessUnit
      information_type_version: <version>
      lookup_methods_supported: [primary_key, code]
      extended_fields_supported: true
      extended_schema:
        <JSON Schema for extended fields this provider exposes>

  endpoint: <base URL of the Information Provider API>

  capacity:
    queries_per_second: <integer>
    rate_limit_window: <duration>
    update_frequency: <how often provider pushes updates>

  sovereignty_constraints:
    <same model as Service Providers>

  attestation:
    # attestation EVIDENCE — same model as provider-contract.md §2. Trust is NOT self-declared:
    # trust_posture is control-plane-assigned in the registration verdict, not stated here (DCM ADR-022).
    <same evidence model as Service Providers>

  health_check:
    endpoint: /health
    poll_interval_seconds: <integer>

  status:
    state: <active|deprecated|retired>
    deprecation_date: <if applicable>
    sunset_date: <if applicable>
    replacement_uuid: <if deprecated>
    deprecation_reason: <if deprecated>
    migration_guidance: <if deprecated>

  provenance:
    <standard provenance metadata>
```

---

## 10. Mandatory Information Provider API Endpoints

All Information Providers must implement these endpoints as part of their provider contract. The registration schema carries only the `serve_data` profile's `query_endpoint` and optional `write_back_endpoint` (provider-contract §8.2); the paths below are not in it yet (#634).

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Provider health check — same as Service Provider |
| `GET` | `/lookup/{uuid}` | Returns standard + extended data for a record by external UUID |
| `GET` | `/verify/{uuid}` | Lightweight — confirms UUID exists and is active |
| `POST` | `/search` | Finds records matching standard field criteria (fallback lookup) |
| `POST` | `/notify` | The control plane calls this to acknowledge receipt of provider push events |

---

## 11. Internally Owned Business Data

When an organization decides to manage business context data in the control plane rather than reference an external system, they define it as a control plane Resource Type in the `Business.*` or custom category. Internally owned business data follows the **standard resource entity model** exactly:

- Has a UUID

- Has a Resource Type (`Business.BusinessUnit`, `Business.CostCenter`, etc.)

- Has provenance

- Has versioning

- Has relationships to other entities

- Follows the universal lifecycle (active → deprecated → retired)

- Can be grouped under Tenants and Resource Groups

The relationship model is identical whether the related entity is internal or external: the consuming entity holds an ordinary `references` edge to it (entity-relationships §10.4). Which provider serves the target is a fact on the target record above, not on the edge.

So an organization can start with an external Information Provider reference and later own the data internally. The edges stay exactly as they are; only the target record changes.

---

## 12. Resolved Questions

| # | Question | Impact | Status |
|---|----------|--------|--------|
| 1 | How are conflicting provider push events handled — two Information Providers claim authority for the same record? | Data integrity | ✅ Resolved — authority_level (six values in one order, assigned by a platform or system layer); conflict_resolution strategies; ingestion-time conflict detection; conflict records; see [information-providers-advanced.md](information-providers-advanced.md) §3 (INF-001) |
| 2 | Should Information Providers support write-back — the control plane updating external records via the provider? | Scope expansion | ✅ Resolved — optional declared capability; policy-triggered write-back; audit records produced; credentials via credential management service; write-back execution is implementation-specific ([information-providers-advanced.md](information-providers-advanced.md) §1) |
| 3 | How is the extended schema versioned — if a provider adds or removes extended fields, how are existing references affected? | Versioning | ✅ Resolved — semver semantics on extended schema; field removal/type change = major; new optional field = minor; migration plan required for major bumps; see [information-providers-advanced.md](information-providers-advanced.md) §4 (INF-003) |
| 4 | Should the control plane maintain a registry of well-known Information Providers (HR systems, finance systems) to simplify onboarding? | Adoption | ✅ Resolved — three-tier Information Provider Registry (Core/Community/Organization); same governance model as Resource Type Registry; separate registries; see [information-providers-advanced.md](information-providers-advanced.md) §5 (INF-004) |
| 5 | How does the verification model interact with air-gapped environments where Information Providers may be unreachable? | Sovereignty | ✅ Resolved — three air-gap modes: pre-verified signed bundle, internal mTLS, periodic online re-verification with cached tokens; profile-governed cache expiry (prod/fsi/sovereign=suspend on expiry); air-gapped verification orchestration is implementation-specific ([information-providers-advanced.md](information-providers-advanced.md) §1) |

---

## 13. Related Concepts

- **External Entity Reference** — the stable pointer record the control plane uses to reference external data

- **Entity Relationships** — the universal relationship model that uses Information Provider references

- **Service Provider** — the label for a provider that declares `realize_resources`

- **Resource Type Registry** — the unified registry containing both Resource Types and Information Types

- **Trust Contract** — the provider trust model every provider shares

- **Naturalization/Denaturalization** — translation between external native format and the control plane unified format

---

*Part of the UDLM specification. For contributions see [CONTRIBUTING.md](../../../CONTRIBUTING.md).*
