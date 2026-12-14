# UDLM — Data Layers and the Assembly Process

**What this settles.** The normative contract for how a request payload is assembled from
layers: the merge rules, the provenance obligation, record identity and status (§4b), and the
`LAY` rules an implementer must satisfy. Worked examples, the assembly
diagram at scale, and the resolved-questions log live in the non-normative
[Layering Annex](layering-and-versioning-annex.md), which adds no requirements.

**In one breath.** A **layer** is a reusable, independently-owned set of field values —
platform defaults, org standards, service config, the consumer's request. At request time UDLM
**merges the layers in a fixed authority order** (lowest first), and each layer may bound what
its descendants set (`limits`; `narrow_only` for a layer that may only tighten, `LAY-005`). The merged result — with **per-field provenance** (`LAY-008`) recording which layer
set each value — becomes the **Requested state** (§12). **Policies apply *over* the merged
result; they are not layers** (§1b). This is how many small, reusable definitions compose into
one complete, provider-ready, fully-attributed payload without anyone hand-writing the whole
thing.

**Background — read first** (skip if you have it). [four-states.md](four-states.md): Requested is
the assembled, pre-realization record the merge produces. Next, [foundations.md](foundations.md):
the Data·Provider·Policy triad this document's mechanism sits inside (this is the Data abstraction).
Last, [policy-contract.md](../contracts/policy-contract.md): what the policies applied over the
merge may do.

→ **§1a** shows the whole mechanism on one field (the fastest way in); **§6** is the
step-by-step assembly (its diagram is in the annex).

Sections 7, 11 and 13 and the resolved-questions log (§14) are in the annex. The section numbers
are kept so that existing citations hold.

---

## 1a. At a glance — one field, end to end

Before the full contract, here is the whole mechanism on a single field. A VM request resolves `backup_retention_days` by merging the ordered layers, lowest authority first; each layer may set the value and bound what its descendants may set (`LAY-005`: `limits`, and `narrow_only` for a layer that may only tighten). The final value carries provenance — which layer set it (`LAY-008`).

| # | Layer (rising authority) | Owner | Contributes | Value after |
|---|---|---|---|---|
| 1 | Base | platform | `backup_retention_days: 7` (no limit) | `7` |
| 2 | Core | platform / standards | raises the floor — `limits`: min `30` | `30` |
| 3 | Intermediate / Customization | org / tenant | (no change) | `30` |
| 4 | Service | service provider | (no change) | `30` |
| 5 | Request | consumer | requests `90` — within the constraint → **wins** | `90` |
| ⟂ | Policy (applied over the merged result) | policy owners | compliance validation passes | `90` — **provenance: Request; constrained by Core** |

Two edges the same rules produce:

- Consumer requests `10` → **rejected** at assembly Step 3: below the floor of `30` the Core layer's `limits` set (`LAY-005`).

- Under a profile whose compliance-class Validation Policy sets `disk_encryption: true` at runtime, a consumer `false` is **overridden**, not merged — compliance-class policy overrides everything, including consumer input (§3.6, `LAY-005`).

**The precedence chain, and the rule that governs each step:**

| Precedence (low → high) | Layer type | Owner | Governing rule |
|---|---|---|---|
| 1 | Base | platform | §3.1 |
| 2 | Core | platform / standards | §3.2 |
| 3 | Intermediate / Customization | org / tenant | §3.3 |
| 4 | Service | service provider | §3.4 · `LAY-002` (versioning) · `LAY-003` (where it applies) |
| 5 | Request | consumer | §3.5 — consumer values override all data layers; skips per `LAY-001` |
| over all | Policy layers | policy owners | §3.6 — compliance-class Validation overrides everything, incl. consumer (`LAY-005`) |

A layer's bound on its descendants is `LAY-005`; provenance is always reconstructable per `LAY-008`. Everything below is the formal contract for this table — skim by heading and return for the specific layer or rule you need.

---

## 1b. Layers vs Policies — The Clear Distinction

Layers and policies are the two mechanisms of assembly, and they never trade jobs.

### Layers Are Data

A layer answers **"what values should these fields have?"** — passive, declarative, merged in
priority order, first. (The full definition is §2.)

**What belongs in a layer:**

- Infrastructure defaults (DNS servers, NTP servers, MTU values)

- Organizational context (data center location, rack assignment, environment tier)

- Service-specific configuration defaults (VM sizing defaults, storage class preferences)

- Compliance metadata (data classification labels, retention tags, jurisdiction markers)

- Provider-specific configuration (provider default settings, tooling parameters)

- Business context (cost center defaults, environment labels, team tags)

### Policies Are Logic

A policy answers **"given this data, is it valid? what should change? should this proceed?"**
— executable logic (OPA Rego, control-plane native rules, external calls) that reads the assembled
result, validates, transforms, injects derived values, and gates. Policies come after layers.

**What belongs in a policy:**

- Validation rules ("this field must be present and within these bounds")

- Compliance enforcement ("all resources must have a classification label")

- Derived value injection ("inject cost center from OIDC claims")

- Placement constraints ("must be in EU sovereignty zone")

- Approval gates ("resources above X size require manager approval")

- Security enforcement ("encryption must be enabled — if not, enable it or reject")

### The Flow Is Strictly Unidirectional

```mermaid
flowchart TD
    A["Steps 1-4: LAYERS assembled → merged payload produced<br/>• Layers contribute field values<br/>• Higher priority layers override lower priority<br/>• Immutable fields locked at this stage"]
    B["Steps 5-9: POLICIES execute → payload evaluated and acted upon<br/>• Policies read assembled payload<br/>• Transformation: modify/inject derived fields<br/>• Validation: verify correctness<br/>• Validation Policy (compliance-class): approve or reject"]
    C["Provider-ready payload dispatched"]
    A --> B --> C
```

Policies cannot set static configuration — that is a layer's job. A policy that finds itself repeatedly injecting the same static value into every request should be refactored: that value belongs in a layer.

Layers cannot enforce rules — that is a policy's job. A layer that contains conditional logic or rule evaluation is being misused — that logic belongs in a policy.

**The provider-required-input case** (the rule applied): inputs a provider requires but intent does
not carry are resolved by a **post-placement transformation policy** reading governed data. That
data is a tenant or platform layer, or a governed mapping keyed by provider and resource type. The
layer holds the values; the policy selects for the chosen provider and injects into the provider's
Provider-Class `SharedDataElement` (ADR-038). One generic policy scales by data, not by rules. A
missing mapping **gates prescriptively** at reserve with a named reason. A coverage check at
provider registration asserts every provider-required field has a fill path — the gap surfaces at
config time, never on a user's request. There is no self-selecting-data primitive.

### The Decision Rule for Practitioners

> "Is this a **value** that should appear in the payload? → **Layer**  
> Is this a **rule** about whether the payload is correct? → **Policy**  
> Is this a **value derived by evaluating** the payload? → **Policy** (Transformation type)"

---

## 2. What is a Layer?

A Layer is a **declarative, immutable, versioned unit of data** that contributes some or all of its fields to a merged payload. Layers do not execute — they declare. The assembly process is what merges them.

Every layer:

- Has a **UUID** that uniquely identifies it

- Has a **version** following the universal Major.Minor.Revision scheme

- Is **immutable once published** — changes produce a new version

- Names the layers it extends (`extends`) and the record it replaces (`supersedes`)

- Has an **origination timestamp**, held on the audit record of its submission (§4b.1), not on the layer

- Can be **deprecated** following the universal deprecation model

- Contributes **provenance metadata** for every field it sets — any field set by a layer records that layer's UUID as its source

Layers are stored in Git following GitOps practices. They are the configuration source of truth — not the assembled payload.

---
## 2a. Layer Contributors

Every layer type has a declared contributor type. The contributor determines what review is required before the layer becomes active in assembly. See [Federated Contribution Model](../governance/federated-contribution-model.md) Section 3 for the full contributor permission table.

| Layer Type | Contributor | Domain | Review |
|-----------|-------------|--------|--------|
| Base Layer | Platform Admin | system | auto |
| Core Layer | Platform Admin | platform | auto |
| Intermediate / Customization Layer | Platform Admin, Consumer/Tenant | platform, tenant | per profile |
| Service Layer | Platform Admin, Service Provider | resource_type | set by the profile |
| Request Layer | Consumer/Tenant | tenant | none (a direct declaration; no PR review) |
| Policy Layer | All contributor types | per contributor role | per profile + contributor type |

The Request Layer is the only layer type that does not require a PR review — it is a consumer's direct field declarations on a specific request. All other layers flow through the GitOps PR model.

> **Machine-validatable schema:** `registry/layer.schema.json` (data-model-core §2 [D8.4]); `registry/tools/validate.py` dispatches `record_type: layer`.
## 3. Layer Types

UDLM defines seven layer types (`registry/layer.schema.json` `layer_type`): six assembly positions, each with a distinct purpose, scope, ownership model and position in the precedence chain, and reference data (§3.7), which other layers reference rather than merge.

### 3.1 Base Layer

**Purpose:** The foundation entity for a resource. Defines the minimum required fields and their default values for a given resource context. Everything starts with a Base Layer.

**Scope:** Can be type-agnostic (a universal base) or type-scoped (a base specific to a Resource Type). A Base Layer that is type-scoped must declare its Resource Type.

**Ownership:** the control-plane platform or platform implementor.

**Characteristics:**

- Every layer chain must begin with a Base Layer

- Base Layers contain only universal fields — no provider_specific data

- A Base Layer for a typed resource must conform to the Resource Type Specification's universal field requirements

- Multiple Base Layers can exist for the same context — the applicable one is selected based on the request context

**Examples:**
- CIS Benchmark base configuration
- Baseline OS configuration
- DMZ network base configuration

---

### 3.2 Core Layers

**Purpose:** Provide data that is applicable across any resource type. Core Layers carry organizational, infrastructure, and contextual data that is not specific to any one service.

**Scope:** Type-agnostic by default. Core Layers apply to all resource types unless explicitly scoped. This is the primary distinction from Service Layers.

**Ownership:** the control-plane platform, infrastructure teams, or platform implementors.

**Characteristics:**

- Applied to every request regardless of resource type

- Cannot contain service-specific or provider_specific data

- Carry location, organizational, and infrastructure context

- Stored in the Core Layer Store

- Cached in the Service Layer Cache at deployment time

**Examples:**
- Data Center layer (DC1, DC2)
- Zone layer (Zone 1, Zone 2)
- Rack layer
- Geographic region layer
- Environment layer (production, staging, development)

> **Location Topology:** Location layers are one application of the Reference Data
> Layer pattern (§3.7). How location layers compose, assemble and are governed — with the
> specific levels left to the implementation — is specified in
> [Layered Topology Contract](location-topology-layers.md).

---

### 3.3 Intermediate / Customization Layers

**Purpose:** Provide organizational or contextual overrides and customizations that sit between the base standards and the service-specific configuration. These layers encode the organizational hierarchy and deployment context.

**Scope:** Can be type-agnostic or type-scoped. Scope is declared per layer.

**Ownership:** Organizational teams, domain owners, platform implementors.

**Characteristics:**

- Stack between Core Layers and Service Layers in the precedence chain

- Encode organizational structure (business unit, enclave, logical unit)

- Allow organizational customization without modifying base standards

- The Git repo hierarchy typically mirrors the intermediate layer hierarchy

**Examples:**
- Ship layer (in Navy context: specific vessel configuration)
- Enclave layer (isolated network segment configuration)
- Business unit layer
- DMZ customization layer
- Production web tier layer

---

### 3.4 Service Layers

**Purpose:** Provide service-specific data required to build a complete request payload for a specific Resource Type. Service Layers are the bridge between general organizational context and provider-ready configuration.

**Scope:** **Must be type-scoped.** A Service Layer without a declared Resource Type scope is invalid. The scope inheritance behavior is configurable per Service Layer declaration.

**Type scope declaration:** `resource_type` names the one type the layer is scoped to; `covers`
(a URF filter, §3.8) targets more than one type, for example a Base and every class beneath it.
When both are present they must agree.

**Ownership:** Service Providers or service domain teams. Stored in Service Layer SCM (source control management). Registered with the control plane as part of Service Provider registration.

**Characteristics:**

- Only applied when the request resource type matches the layer's declared type scope

- Carry service-specific configuration, defaults, and constraints

- Must not contain provider_specific data unless marked as portability-breaking

- Cached in the Service Layer Cache at Service Provider registration time

**Examples:**

- VM sizing layer (small, medium, large configurations for `Machine.VM`)

- Web server configuration layer for `Machine.VM`

- Network port configuration layer for `NetworkInterface`

- CL Web Service Data Layer for `Machine.VM` (exact scope)

- General compute placement layer for `Machine.VM` and descendants

---

### 3.5 Request Layer

**Purpose:** Carries the consumer's declared intent. The Request Layer is what the consumer provides — the fields they explicitly specify for their resource request.

**Scope:** Scoped to the Resource Type the consumer is requesting.

**Ownership:** Consumer (via Web UI or Consumer API).

**Characteristics:**

- Created at the time the consumer submits a request

- Contains only what the consumer explicitly declares — it does not need to be complete

- The gap between what the consumer declares and what the provider needs is filled by the lower layers in the chain

- Has higher precedence than all data layers below it — consumer-declared values override layer defaults

- Is the direct source of the **Intent State** — the Request Layer as submitted by the consumer is stored in the Intent Store before any processing occurs

- After assembly and policy processing, the enriched payload becomes the **Requested State**

**Examples:**
- Consumer requests a VM with `cpu.count: 8`, `memory.size: 32Gi`, `guest_os.type: linux-server-9`
- Consumer requests a firewall rule with source/target network and port

---

### 3.6 Policy Layers

**Purpose:** Policy Layers are not data layers in the traditional sense — they do not add fields to the merge chain. Instead, they operate on the assembled payload after the data layers have been merged. They are the governance layer of the assembly process.

**Scope:** Scoped by policy type and domain. Core Policies apply to all requests. Service Policies apply to specific Resource Types. Organizational and domain policies apply to specific organizational scopes.

**Ownership:** Policy creators, security teams, compliance teams, organizational domain owners.

**Policy Layer Types and Their Behavior:**

| Policy Type | Behavior | Precedence Effect |
|-------------|----------|-------------------|
| **Validation** | Checks data against rules. Does not modify data. Returns pass/fail. If fail, request is rejected. | No precedence — pass/fail only |
| **Transformation** | Enriches or modifies data in the payload. Adds missing fields, applies standards, fills gaps. | Adds to or modifies the assembled payload — recorded in provenance |
| **Validation Policy (compliance-class)** | Highest authority. Can override any field regardless of what was declared in lower layers or the Request Layer. Can halt execution entirely. Used for sovereignty constraints, security mandates, and hard compliance rules. | Overrides everything — including consumer input |

**Characteristics:**

- Policies operate only on the policy definition, core data, and the data in the request payload

- Policy outcomes are deterministic — same input always produces same output for a given policy version

- All policy modifications are recorded in field-level provenance with policy UUID, operation type, and reason

- Policies are versioned using the universal versioning scheme

- Policies are maintained via GitOps practices

---

### 3.7 Reference Data Layers

**All of the control plane's data — including Resource Type Specifications — is built on the same
layer model.** A Resource Type Specification is itself a data layer artifact. It is versioned, owned
by a declared Resource Type Authority, stored in GitOps, subject to the standard lifecycle, and
subject to the same domain-based access control as all other layers. The only distinction is that
Resource Type Specifications live in the Resource Type Registry (which is itself a specialized layer
store) rather than the Core Layer Store.

This unified model means:

- The same governance tooling manages resource type definitions, reference data, and
  service configuration

- The same record states (`active` → `deprecated` → `retired`, §4b.2) apply to all three

- The same ownership declarations, the same GitOps workflow, the same authority tiers

- Provider extension layers (`layer_type: service`, contributed by a provider) extend resource types for a specific
  catalog item without modifying the Resource Type Specification itself — they are
  injected during payload assembly only when that catalog item is selected

> **Vocabulary terms.** A curated vocabulary value (`network_tier`, `storage_tier`, `release_channel`)
> has its own record kind, `record_type: vocabulary_term` (`registry/vocabulary-term.schema.json`,
> ADR-058). A reference-data layer (`layer_type: reference_data`) is the shape for governed datasets
> such as a network zone or an OS image; `registry/tools/validate.py` resolves data references against
> both.

**Purpose:** Provide governed, versioned sets of allowed values for use as field
constraints in Resource Type Specifications and Provider Catalog Items. Reference Data
Layers are the source of truth for any enumerated choice a consumer makes when
requesting a resource.

**Scope:** Declared per layer type. A Reference Data Layer of type `os_image` is only
valid as a constraint source for fields that reference `reference_data_type: os_image`. Reference
Data Layers are not injected into the assembled request payload in the same way as other
layers — they are resolved at catalog render time to produce the `allowed_values` list
for a field constraint.

**Ownership:** The team or authority responsible for governing that category of data.

| `reference_data_type` | Owning Authority | What it governs |
|------------|-----------------|-----------------|
| `location.*` | Data Center Operations | Where resources can be placed |
| `os_image` | Platform Security / OS Team | Approved OS images and versions |
| `vm_size` | Platform Team | Approved VM size profiles |
| `network_zone` | Network Operations | Available network zones and their properties |
| `environment` | Platform Governance | Deployment environments and their policy sets |
| `storage_class` | Storage Operations | Available storage tiers |
| `gpu_profile` | Platform Team | Approved GPU configurations |

**Characteristics:**

- Same record states as all other layers: `active → deprecated → retired` (§4b.2)

- Same governance: GitOps workflow, owned by declared authority, approved by designated tier

- Same versioning: `Major.Minor.Revision` — breaking changes require a major bump

- Same security: domain-based access control, same policy enforcement

- **Not merged into the request payload directly** — they are resolved at catalog render time
  to produce the field constraint `allowed_values` list

- **Their structured data IS injected** when a consumer selects a value: selecting a
  location layer injects all location context; selecting an OS image layer injects
  image UUID, SHA, version, and EOL date into the payload

**Adding a new allowed value** for any layer-referenced field means adding a new Reference Data
Layer instance of the appropriate type. No changes to the Resource Type Specification, the catalog
item, or any policy. Catalog items reference the layer type by **named head**, so the new value
becomes available to every referencing catalog item when its named-head resolution next runs. This
is the same dual-anchor model (pin or named head) the class documents use (DCM ADR-012 dual anchor /
ADR-054 references-context).

**Retiring an allowed value** means retiring the Reference Data Layer instance.
Existing resources that used that value are unaffected. Future requests cannot
select it.

**Example — OS Image layer:**

```yaml
# illustrative: layer shape; the layer schema is layer.schema.json
layer:
  record_type: layer
  uuid: <uuid>
  handle: "platform/os-images/rhel-9-4-approved"
  version: "1.0.0"
  status: { state: active }

  layer_type: reference_data
  reference_data_type: os_image
  domain: platform

  fields:
    image_name: "RHEL 9.4"
    image_uuid: "img-rhel-9-4-20260315"
    image_sha256: "a1b2c3d4..."
    os_family: rhel
    major_version: 9
    minor_version: 4
    release_date: "2026-03-15"
    eol_date: "2032-05-31"
    approved_for_classifications: [public, internal, confidential, restricted]
    cis_benchmark_version: "CIS RHEL 9 Benchmark v1.0"
    fips_compliant: true
```

**Example — VM Size layer:**

```yaml
# illustrative: layer shape; the layer schema is layer.schema.json
layer:
  record_type: layer
  uuid: <uuid>
  handle: "platform/vm-sizes/medium-general-purpose"
  version: "2.1.0"
  status: { state: active }

  layer_type: reference_data
  reference_data_type: vm_size
  domain: platform
  covers: estate?resource_type==Machine.VM   # applies across providers for Machine.VM

  fields:
    size_name: "Medium — General Purpose"
    size_code: "gp-medium"
    display_name: "Medium (8 CPU / 32 GB)"
    cpu_count: 8
    memory: { size: 32Gi }
    storage_gb: 80
    network_bandwidth_gbps: 10
    approved_for_workloads: [web, application, database, batch]
    cost_tier: standard
```

---

### 3.8 Two-sided scoping — which layers reach which requests (ADR-054)

Gathering a layer into a request is a **two-sided** decision — a *publish ⋈ subscribe* match, not a
one-way pull. Each side declares its half as **data** on the layer record; the control plane's assembly engine
computes the match (the acting side).

- **Target (the layer publishes):** `covers` — ONE URF filter (identifier-scheme §9;
  e.g. `estate?resource_type==Machine.*` or `estate?labels.concern==payments`) naming which
  resources the layer *may* inject into. Then
  `applies_on` — the convergence scenario(s) it injects during, named by ADR-030's vocabulary
  (`realize` · `reconcile` · `reconfigure` · `rehydrate` · `decommission`; absent = every scenario).

- **Source (the request/policy layer subscribes):** `from_layers` — an **optional override**, a URF
  filter selecting which layers feed *this* request; and `skip` — the governed negative form, the
  same grammar.

**`covers` does not replace `resource_type` — it generalizes it.** A type-scoped layer already names
its target in `resource_type` (§4.1), so `resource_type: X` **is** `covers:
"estate?resource_type==X.*"` and its `covers` is derived and omitted. Declare `covers` explicitly
only for targeting *broader* than one type — many categories, attribute predicates,
authority-qualified. When both are present they must agree (`covers` matches the layer's own type —
`validate.py check_layer`); you never restate one in the other.

**Tenant isolation is the default, not a re-declaration.** Absent `from_layers`, assembly is
tenant-scoped from the existing ownership fields: a request draws its own tenant's layers
(`tenant_uuid`) plus platform/system-domain layers (`domain`), and **never** another tenant's. So a
tenant-A request excludes a tenant-B layer whose `covers` would match, with no `from_layers` needed.
`from_layers`/`skip` are for selecting an *explicit subset* beyond that default.

**Injection is the intersection.** A layer `L` injects into a request `R` iff `R.target`
matches `L.covers` (or `L.resource_type`) **and** `R.operation ∈ L.applies_on` **and** `L`
matches `R.from_layers` (default: `R`'s tenant + platform) **and** `L` is not matched by
`R.skip`. `covers` says
*who may*; `from_layers` says *who does*. Because injection lands data into the assembled spec it is an
**ingress crossing**: the policy information firewall's admission applies (`PROJ-006`, ADR-041).
Authoritative: [ADR-054](../../adr/ADR-054-references-context-and-field-projection.md).

---

## 3a. Provenance Model Configuration

### 3a.1 The Three Provenance Models

Field-level provenance tracks which layer set each field, which policy modified it, and the full change history. UDLM defines three configurable models; an organization chooses by its scale, compliance requirements, and operational preferences. The active Profile provides a recommended default via its activated Policy Group.

**Model A — Full Inline**
All provenance stored explicitly on every entity record. Every field carries its complete provenance inline: source layer, modifying policies, previous values, timestamps, actor chain.

| Aspect | Detail |
|--------|--------|
| Storage cost | Very high — scales with entities × fields × changes |
| Query simplicity | Highest — all provenance in one record, no traversal |
| Write performance | Lowest — every field change requires provenance write |
| Audit clarity | Highest — regulators see everything in one record |
| Tooling required | Minimal |
| Best for | Small deployments; regulated estates (regulatory clarity) |

**Model B — Deduplicated (Content-Addressed) ← RECOMMENDED**
Classical content-addressed deduplication applied to provenance. The layer chain is the deduplication key — every entity sharing the same configuration references the same chain rather than storing a copy. Only fields deviating from the chain store unique delta records.

```
Full provenance = layer chain content (deduplicated, shared) + entity deltas (unique per entity)
```

**Why lossless:** Layer chains are immutable. A reference to `layer-chain-abc123` always resolves to exactly the same data — no cache invalidation, no drift. This is what makes the deduplication lossless for audit. The reference always reconstructs the original.

**Storage reduction:** 95-99% for standardized deployments (many entities, few unique chains). 36 layer definitions serving 40,000 VMs produces 36 chain references, not 8 million field provenance entries.

| Aspect | Detail |
|--------|--------|
| Storage cost | Low — scales with unique configurations, not entity count |
| Query simplicity | Medium — chain traversal required for layer-set fields |
| Write performance | Highest — only deltas write; chain-matching fields are free |
| Audit clarity | Complete — full reconstruction always possible |
| Tooling required | Moderate — chain traversal tooling |
| Best for | Standard and prod deployments; large-scale environments |

**Analogous to:** Git content-addressed objects, Docker image layers, ZFS block deduplication — all content-addressed, deduplicated, lossless.

**Model C — Tiered Archive**
Hot/warm/cold storage tiers with decreasing detail. Recent provenance at full detail and fast access; older provenance compressed to change events; oldest compressed to hash anchors only (tamper-evidence without full reconstruction).

| Aspect | Detail |
|--------|--------|
| Storage cost | Medium — time-dependent, degrades gracefully |
| Query simplicity | Medium — cross-tier joins for long time ranges |
| Write performance | Medium |
| Audit clarity | Full detail in hot tier; change events in warm; anchors in cold |
| Tooling required | Moderate — tier promotion jobs, consistency checks |
| Best for | Large deployments with long retention requirements |

**Models B and C are orthogonal** — combine them for maximum efficiency: deduplicate at the entity level (Model B) AND tier the storage of chains and deltas (Model C). This is the highest-efficiency option for very large-scale deployments with long retention requirements.

### 3a.2 Configurable Provenance Model

The provenance model is declared in control-plane deployment configuration and activated via a Policy Group:

```yaml
# illustrative: no registry schema carries this shape yet
provenance_config:
  model: <full_inline|layer_chain_ref|tiered|layer_chain_ref_tiered>

  # Model A — Full Inline
  full_inline:
    include_previous_values: true
    include_actor_chain: true
    include_policy_rationale: true

  # Model B — Deduplicated (Content-Addressed)
  layer_chain_ref:
    store_layer_derivable: false      # do not store fields matching chain default
    delta_detail_level: <full|summary>
    history_document_retention: P7Y
    chain_store_retention: P7Y       # chains retained while any entity references them

  # Model C — Tiered Archive
  tiered:
    hot_tier_duration: P30D          # full detail, fast access
    warm_tier_duration: P365D        # change events only
    cold_tier_duration: P10Y         # hash anchors only
    warm_tier_detail: <change_events_with_values|change_events_only>

  # Model B + C — Deduplicated + Tiered (maximum efficiency)
  layer_chain_ref_tiered:
    chain_store_hot: P365D           # chains fast for 1 year
    chain_store_warm: P7Y            # chains slower for 7 years
    delta_store_hot: P90D            # deltas fast for 90 days
    delta_store_warm: P7Y            # deltas slower for 7 years
```

### 3a.3 Profile-Appropriate Provenance Policy Groups

The control plane ships four provenance Policy Groups. A profile names which group is active (`provenance.group`); UDLM sets none. Organizations override by swapping the active group. What each standard posture requires is stated by the UDLM Profile Set, not here (row 140: UDLM ships the profile mechanism, not the postures).

| Group Handle | Model | Concern Type |
|-------------|-------|-------------|
| `system/group/provenance-full-inline` | A — Full Inline | implementation_posture |
| `system/group/provenance-deduplicated` | B — Deduplicated | implementation_posture |
| `system/group/provenance-tiered-archive` | C — Tiered | implementation_posture |
| `system/group/provenance-deduplicated-tiered` | B+C — Combined | implementation_posture |

**To change provenance model:**
```yaml
# illustrative: no registry schema carries this shape yet
# Override profile default — swap the active provenance group
tenant_config:
  policy_group_overrides:
    replace:
      - from: system/group/provenance-full-inline
        to: system/group/provenance-deduplicated
        reason: "Deploying at scale — switching to deduplicated model"
```

### 3a.4 The Audit Completeness Guarantee

Regardless of provenance model, full provenance must always be reconstructable:

```
LAY-008  Regardless of provenance model, full provenance must always be
         reconstructable for any entity from the combination of: entity
         record, layer chain store, and Audit Store. The provenance model
         governs where data is stored and how it is accessed — not whether
         it is available.
```

For Model B: chain reference + entity deltas → full provenance (lossless, immutable source)
For Model C: hot tier (full) OR warm tier (events) + cold tier (anchors prove integrity)
For Model A: entity record alone is sufficient

### 3a.5 Rules — provenance and limits

| Rule | Statement |
|--------|------|
| `LAY-007` | Field-level provenance model is configurable: full_inline, layer_chain_ref (deduplicated), tiered, or layer_chain_ref_tiered. A profile names the active Policy Group (`provenance.group`); UDLM sets none. Organizations override by replacing the active provenance group. Model B (layer_chain_ref) is the recommended model. |
| `LAY-008` | Regardless of provenance model, full provenance must always be reconstructable from the combination of entity record, layer chain store, and Audit Store. The provenance model governs storage location and access pattern — not data availability. |
| `LAY-009` | **A layer may declare `limits`** — an envelope, keyed by field, that its descendants must stay inside. Clauses use the shared constraint grammar (`common-elements.schema.json#/$defs/constraint_clause`), so containment is the same decidable question the class tier asks of `supports`. **Absent limits mean unbounded, never empty** (NDF-001): a layer constrains only what it names. Where a layer `extends` several parents, every applicable ancestor envelope binds at once — **limits INTERSECT while values OVERRIDE**, so extending one more parent can only tighten. A bound has no override: declining the layer via `skip` is the audited route, and it is visible as a skip, where accepting a layer and ignoring what it said would be visible as nothing. UDLM carries the envelope as data; a `validation` policy enforces it, because a layer holds an estate's configuration and what is permitted there is the estate's call. Assembly computes which envelopes applied and where a value fell, and publishes that as facts of the pass — `limits.violations`, `limits.binding_layers`, `limits.skipped_layers` (`registry/taxonomies/policy-fact.yaml`, evaluation-context). A policy reads those; the worked example is `registry/examples/example-policy-layer-limit.yaml`. An envelope is preferred to a bare 'tighten only' direction because a direction can be judged only against whatever happened to merge beneath it, leaving a layer's legality unanswerable without assembling everything under it. |
| `LAY-010` | **An assembly denial must be attributable.** Where a layer's `limits` refuse a request, the assembly capability MUST surface the following in the refusal. The **layer** that bound it (uuid + handle + version) and its **owner** (`tenant_uuid` and `contributor`). The **field path** and the **value** that was rejected. The **binding clause** — the specific clause, including its `reason` where declared. Where several ancestors bound the field, **each** contributing layer rather than only the tightest. Refusal code `validation.layer_limit_exceeded`. This is not a nicety: extension chains here are deep and multi-parent by design, so at any real depth an unattributed *"value not permitted"* is unactionable. The reader cannot tell which of a dozen ancestors objected, who owns it, or what to ask for. Provenance (`LAY-008`) answers *which layer set a value*; this is the matching obligation for *which layer forbade one*. The refusal names paths, rule identities and the submitted value; the **audit** record of it follows the value-exclusion discipline in `error-model.md` §6a. |

---

## 4. Layer Identity — Domain, Handle, and Priority

Every layer has a formal identity model with three components that together make it uniquely identifiable, locatable, and orderable within the control plane.

### 4.1 Layer Domain

The **Layer Domain** is the precedence ladder layers share with policies
(`common-elements.schema.json#/$defs/policy_domain`; `registry/layer.schema.json` `domain`). It
declares ownership, storage location, and authorization scope.

| Domain | Meaning | Authorization | Can lock a value for |
|--------|---------|--------------|-------------|
| `system` | Built-in layers that ship with the control plane | Maintainers only | platform, tenant, resource_type, entity |
| `platform` | Platform team layers — apply across all Tenants | Platform team | tenant, resource_type, entity |
| `tenant` | Tenant-specific layers — scoped to one Tenant | Tenant Admin | resource_type, entity within the Tenant |
| `resource_type` | Layers scoped to one resource type (`resource_type` declared) | Type owner | entity |
| `entity` | Layers scoped to one entity — the narrowest | Entity owner | Nothing: no domain is below entity |

Two rules order domains, and both hold at once. The specific domain wins for a value: an `entity`
layer's value beats a `tenant` layer's. A higher domain locks a value with its `limits`
(`LAY-005`), and then nothing below it changes that value; that is how a `system` or sovereignty
mandate holds. The service and request positions are not domains: they are the layer's
`layer_type` and `precedence_class` (§3), and a consumer's request layer always has the lowest
authority.

**Provider extension layers** are service layers (`layer_type: service`) contributed by Service
Providers as part of their offering registration. They add provider_specific fields to the
assembled payload for their offering only. They cannot override platform or tenant layers.
They carry the same portability implications as a Provider Class element — any request using
them is non-portable and must be explicitly marked. See [class-tiers.md §5.1](class-tiers.md) for
the offer on the Provider Class. A `tenant` layer cannot change a value a `platform` layer locked.
This is enforced at ingestion — the conflict detection pipeline checks domain authority before allowing a merge.

**Domain mirrors policy authority:** policies and layers use the same two rules (policy-contract §4): the specific domain wins for a value, and a higher domain can lock one. The same mental model applies to both.

### 4.2 Layer Groups — grouping with record kind: layer_grouping

Just as Policy Groups organize policies into cohesive concern-based collections, **Layer Groups** organize layers. A Layer Group is a plain `Grouping` whose members are layers ([universal-groups](universal-groups.md) §2.2) — a versioned, audited, GitOps-managed collection of related layers.

Layer Groups enable:

- **Discovery** — "show me all layers related to PCI compliance"

- **Composition** — include a group in a profile rather than listing individual layers

- **Governance** — activate or deactivate a concern's worth of layers in one operation

```yaml
# illustrative: grouping shape, not schema-checked
# A Layer Group — a plain Grouping whose members are layers
grouping:
  uuid: <uuid>
  handle: "platform/layer-groups/pci-network-standards"
  version: "1.0.0"
  status: active
  resource_type: Grouping
  concern_tags: [pci-dss, networking, standards]
  members:
    - member_uuid: <layer-uuid>
      member_type: layer
      member_role: network_segmentation_defaults
    - member_uuid: <layer-uuid>
      member_type: layer
      member_role: firewall_baseline
    - member_uuid: <layer-uuid>
      member_type: layer
      member_role: tls_minimum_version
```

### 4.3 The full layer structure

A layer is a record defined by `registry/layer.schema.json`. Its fields fall into six groups.

| Group | Fields | What they say |
|---|---|---|
| Identity | `record_type`, `uuid`, `handle`, `name`, `description`, `conforms_to`, `version`, `supersedes`, `status` | What this layer is, which version, and whether it is in force (§4b). A layer version is immutable: a change is a new record that names its predecessor in `supersedes`. |
| Ownership | `tenant_uuid`, `domain`, `contributor` | Which tenant owns it, which policy domain it sits in, and who may author it with what review. |
| Position | `layer_type`, `precedence_class`, `precedence_order`, `reference_data_type`, `resource_type` | Where it sits in assembly (§3): its class, its order within the class, the dataset it governs if it is reference data, and the type it is scoped to. |
| Targeting | `covers`, `applies_on`, `from_layers`, `skip` | Which resources it may inject into (a URF filter), during which convergence scenarios, and, on a request, which layers feed it (ADR-054). |
| Data | `fields` | The values it contributes. Each value records this layer's uuid as its provenance source. |
| Bounds | `extends`, `limits`, `narrow_only` | The layers it extends, the envelope its descendants must stay inside, and whether it may only tighten. |

`metadata` carries display data and notes.

A layer that sets platform DNS for every VM and container, and stops anything below it from
changing the search domain:

```yaml
# schema: layer.schema.json
record_type: layer
uuid: 3b6f0c2e-8a41-4d7e-9b25-6c1e0f4a7d93
handle: platform/core/default-dns-config
conforms_to: udlm/1.0
name: Default DNS configuration
description: Platform DNS resolvers and search domain for VMs and containers.
version: 1.2.0
supersedes:
  - 9d1e4a7c-2f68-4b03-a5c9-7e0b3d8f1a26
tenant_uuid: 75ccf4ff-3e8d-4963-bc51-459ae1014cb7
status:
  state: active
layer_type: core
precedence_class: core
domain: platform
covers: estate?resource_type=in=(Machine.VM,Container)
applies_on: [realize, reconfigure]
contributor:
  contributor_type: platform_admin
  review: dual_approval
fields:
  dns_servers: [192.0.2.53, 192.0.2.54]
  dns_search_domain: corp.example.com
limits:
  dns_search_domain:
    - values: [corp.example.com]
      reason: The corporate domain cannot be customized (SECURITY-2024-034).
metadata:
  display_name: Default DNS
```

**Fields that are not in the schema, and what carries the job instead:**

| Not a field | What carries it |
|---|---|
| `priority` (value, label, category) | `precedence_class` and `precedence_order` |
| `concern_tags`, `compatibility` (resource types, providers, profiles) | `covers`, one URF filter over the resources the layer may inject into |
| `activation_condition` | `covers` and `applies_on`; a condition on request data is for a policy to decide |
| per-field `metadata.override` (`allow`, `constrained`, `immutable`), `locked_by_policy_uuid` | `limits` on the fields descendants may not leave, and `narrow_only` |
| per-field `basis_for_value`, `provenance_note` | `limits[].reason`, and `metadata.notes` |
| `usage` (description, applies or excludes when) | `description`, `covers`, `skip` |
| `usage.conflicts_with` | Detected at ingestion (§4c); not carried |
| `scm_location` | Version control; not carried |

### 4.4 Layer Handle

The **Layer Handle** is the human-readable, stable identifier for a layer within the control plane.

**Convention:** `{scope}/{concern_or_type}/{name}`. The grammar is identifier-scheme §2.2
(`[namespace/]name`); the segments are a convention, not a schema.

**Examples:**
```
platform/core/cis-benchmark-linux
platform/core/security-cpu-limits
tenant/service/payments-vm-standards
system/base/universal-defaults
platform/service/kubevirt-vm-defaults
platform/service/cloudnativepg-database-config
```

**Git path from handle:**
```
{layer_store_root}/{domain}/{concern_or_type}/{name}/v{Major}.{Minor}.{Revision}.yaml

# Example:
layers/platform/core/security-cpu-limits/v1.2.0.yaml
layers/tenant/{tenant-uuid}/service/payments-vm-standards/v1.0.0.yaml
```

### 4.5 Precedence order

Two fields order layers deterministically (`registry/layer.schema.json`). `precedence_class`
(`base | core | intermediate | service | request | policy`) is the position in the assembly chain,
lowest authority first; it usually equals `layer_type`. `precedence_order` is an optional integer
that orders layers **within** one class; higher wins. Ties break by class, then by declared chain
order.

```
core / 900    beats    core / 800     (same class, higher order)
service / 100 beats    core / 900     (class first, then order)
```

**Reference bands (advisory — not enforced by the control plane):**

| Suggested `precedence_order` | Category | Rationale |
|-----------------|----------|-----------|
| `900–999` | Compliance | Regulatory mandates — highest authority |
| `800–899` | Security | Security standards |
| `700–799` | Sovereignty | Data residency constraints |
| `600–699` | Operations | SRE and operational standards |
| `500–599` | Platform | Platform-level defaults |
| `400–499` | Service | Service-specific configuration |
| `300–399` | Organization | Organizational defaults |
| `200–299` | Site | Location-specific overrides |
| `100–199` | Custom | Implementor-defined — lowest standard band |

Higher number = higher precedence within a class. Organizations adopt, adapt, or ignore these bands — the control plane resolves conflicts purely by numeric comparison.

---

## 4b. Record identity and accountability

Every governed record — a layer, a policy, a class, a profile, a provider registration — says what it
is, which version it is, whether it is in force, and who answers for it. There is no
`artifact_metadata` block: each job has its own home in the record envelope, the audit record or
version control, and the schemas enforce them.

### 4b.1 Where each job lives

| Job | Not a record field | Where it lives |
|---|---|---|
| Identity | `uuid`, `handle` | The record's own top-level `uuid` and `handle` (ADR-051: the uuid is frozen identity). |
| Version | `version` | The record's top-level `version`, under the publish law (`registry/VERSIONING.md`). |
| In force or not | `status`, `status_detail` (deprecated, retired) | The record's top-level `status`. On a layer, a policy or a policy configuration it is an object: `state` (`active`, `deprecated`, `retired`) with `deprecation_date`, `sunset_date`, `replacement_uuid`, `deprecation_reason` and `migration_guidance`. On a policy or a policy configuration `state` may also be `proposed`. On a class it is `status` plus a `deprecation` block. |
| Drafting and review | `status: developing`, `shadow_execution` | On a layer or a class, not a record state: `developing` and `proposed` are stages of the change before it merges (§4b.2). A policy or a policy configuration is stored as `proposed` and runs in shadow mode (§4b.3). |
| Who did what | `created_by`, `created_at`, `created_via`, `modifications` | The audit record of each submission (`audit-record.schema.json`). |
| What changed | `change_summary`, `pr_reference`, `version_before`/`version_after` | Version control history. A record carries no history of itself: a mutable record bumps its version, an immutable one is superseded by a new record. |
| Who may author it | `contributed_by` | The `contributor` block (`contributor_type`, `review`) on records a contributor authors; the individual actor and reviewers are on the submission's audit record (federated-contribution-model §9). |
| Which tenant owns it | `owned_by` (a tenant) | `tenant_uuid`. |
| Display | display name, notes | `metadata` (`display_name`, `description`, `notes`). |
| Accountable owner and contact | `owned_by` (a team or person), `notification_endpoint` | No schema field yet. Naming an accountable owner and reaching them is a control-plane obligation (§4b.4) until it is modelled (#632). |

Field-level lineage — who set each value of an entity — is a separate job: `provenance` on the state
records (four-states §2.7).

### 4b.2 Record status and the authoring pipeline

A layer or a class in the store is in exactly one of three states:

| State | Meaning | Applied? |
|---|---|---|
| `active` | Live and governing. | Yes |
| `deprecated` | Being phased out; a replacement is named. Works, with a warning. | Yes |
| `retired` | End of life. Kept for history; cannot be selected. | No |

**Transitions:** `active` → `deprecated` (a replacement and sunset date are declared) → `retired`
(the sunset date passes, or an administrator retires it). `retired` is terminal.

A policy and a policy configuration have a fourth stored state, `proposed` (policy-contract §6). A
`proposed` policy configuration runs in shadow mode on real traffic: its output is logged and never
applied (POL-004). A `proposed` policy is provisional logic that only a `proposed` configuration
may pin (POL-015).

Before a layer or a class is in the store, its change passes through two pipeline stages. They are
stages of the change, never values of the record's `status`:

| Stage | Meaning |
|---|---|
| `developing` | Drafted on a branch. Used only by development pipelines. |
| `proposed` | Under review: the CI pipeline validates it (§4c) and reviewers approve it. |

Merging makes the layer or class `active`. A change that is abandoned never becomes a record. Where
other documents say a layer or class contribution "enters proposed status", they mean this stage.

### 4b.3 Shadow execution for policies under review

A policy configuration whose `status.state` is `proposed` runs in **shadow mode** against real request traffic:

- Executes alongside active policies on every relevant request

- Output is captured in a `proposed_evaluation_record` — what it would have done

- Output is **never applied** to the actual request

- Shadow output feeds the Validation Dashboard for reviewer analysis

- Policy authors can see aggregate impact before activation

Per real request evaluated, the control plane captures durably: the shadow policy identity (uuid +
version), the request and tenant, whether the policy would have applied, and the full would-have
output (rejection + reason, patches, warnings). That output is never applied to the request; it
feeds the Validation Dashboard. The capture's shape is the control plane's implementation; this
content is the contract.

### 4b.4 Owner contact and notifications (no schema field yet)

Someone must answer for each record and hear about events that affect it. The control plane owes
these notifications; the model has no field yet for the accountable owner or their contact, so how
an implementation records them is its own until #632 models it.

| Event | Who is notified |
|-------|----------------|
| Layer conflict detected at ingestion | Owner of the new layer and owner of the conflicting layer |
| Layer deprecated | Owners of every record that references the deprecated layer |
| Provider deregistered | Owners of every catalog item backed by that provider |
| Policy violation | Owner of the entity that violated the policy |
| Drift detected | Owner of the entity that drifted |
| Shadow run of a policy under review shows high or critical impact | Policy owner and the reviewers |
| Record approaching its sunset date | Record owner |

An owner can be named by identity — an `Identity` or `IdentityGroup` uuid resolved through a
registered information provider — or, with no identity provider (bootstrapping, air-gapped), by a
display name and contact address recorded as given.

---

## 4c. Conflict Detection at Ingestion

Conflict detection runs at layer ingestion time — not at request assembly time. This ensures all layers in the control plane are conflict-free before they are ever used.

### 4c.1 Ingestion CI Pipeline

When a layer is committed to the Layer Store (Git branch created or updated):

```mermaid
flowchart TD
    G["Layer committed to Git branch"]
    CI["CI Pipeline fires automatically"]
    S1["1. Schema validation<br/>Is the layer well-formed per the layer schema?<br/>Does it carry its identity, version and status?<br/>Is the version correctly incremented?"]
    S2["2. Handle validation<br/>Is the handle unique in the control plane?<br/>Does the handle match the Git path?<br/>Does the domain match the submitting actor's authorization?"]
    S3["3. Scope validation<br/>If type-scoped: do declared resource types exist in the registry?<br/>Is the layer type consistent with the domain?"]
    S4["4. Precedence validation<br/>Is precedence_order an integer?<br/>Does it sit in the advisory band for its class and domain?<br/>(Warning only if band/domain mismatch — not a block)"]
    S5["5. Conflict detection<br/>For each field in this layer:<br/>Find all active layers of the same type and overlapping scope<br/>Check if any declare the same field"]
    S6["6. Deprecation reference validation<br/>If status: deprecated — does replacement UUID exist?"]
    S7["7. Result<br/>All checks pass → PR approved for merge<br/>Any check fails → PR blocked, detailed error comment posted"]

    G --> CI --> S1 --> S2 --> S3 --> S4 --> S5

    S5 -->|If conflict found| C1["Does the new layer declare a higher precedence_order?<br/>→ Allowed, documented"]
    S5 -->|If conflict found| C2["Does the existing layer declare a higher precedence_order?<br/>→ Allowed, documented"]
    S5 -->|If conflict found| C3["Neither declares precedence_order?<br/>→ CONFLICT ERROR — PR blocked"]
    S5 -->|If conflict found| C4["Both declare equal precedence_order?<br/>→ CONFLICT ERROR — PR blocked"]
    S5 -->|If conflict found| C5["Sets a value a higher domain locked?<br/>→ CONFLICT ERROR — PR blocked"]
    S5 -.->|Conflict notification| CN["Posted as PR comment with: conflicting layer UUID, handle, owner<br/>Both layer owners notified (§4b.4)"]

    S5 --> S6 --> S7
```

### 4c.2 Conflict Resolution Rules

| Situation | Resolution | Action |
|-----------|-----------|--------|
| New layer and existing layer conflict, no `precedence_order` on either | CONFLICT ERROR | PR blocked. Both owners notified. One must declare `precedence_order` or remove the conflicting field. |
| New layer has higher `precedence_order` than existing | Allowed — new layer wins | Documented in provenance. Warning posted if domain authority is unusual. |
| Existing layer has higher `precedence_order` | Allowed — existing layer wins | New layer is a lower-precedence alternative. Documented. |
| Both layers have equal `precedence_order` | CONFLICT ERROR | PR blocked. The order must be differentiated. |
| New layer from a lower domain sets a value a higher domain locked | CONFLICT ERROR | Domain authority violation. A tenant layer cannot change a value a platform layer locked. |
| Precedence band suggests domain mismatch | WARNING | PR comment posted, not blocked. Merge allowed but reviewers are notified. |

### 4c.3 Pre-Validation of All Layers

Because conflict detection runs at ingestion, all layers resident in the control plane are pre-validated:

- No two active layers of the same type and scope conflict without explicit precedence resolution

- The assembly process never encounters an ambiguous merge — all conflicts are resolved at definition time

- If a conflict is discovered after the fact (e.g., a newly activated layer conflicts with one that was already active when the new layer was ingested), the newer layer's ingestion pipeline should have caught this. A background validation job runs periodically to detect any edge cases.

---

## 4d. Complete Layer Definition Structure

> The complete layer structure, with an example that validates against the layer schema, is §4.3.
> The shipped example layers in `registry/examples/` are each validated in CI.

---

## 5. Precedence and Merge Rules

When layers are merged to produce the assembled payload, fields from higher-precedence layers override fields from lower-precedence layers. The precedence order from lowest to highest is:

```
1. Base Layer                    (lowest precedence — foundation defaults)
2. Core Layers                   (organizational and infrastructure context)
3. Intermediate/Customization    (organizational hierarchy overrides)
4. Service Layers                (service-specific configuration)
5. Request Layer                 (consumer intent — overrides all data layers)
6. Transformation Policies       (enrichment — adds or modifies fields)
7. Validation Policies           (pass/fail — no field modification)
8. Validation Policies (compliance-class)  (highest authority — overrides everything)
```

### 5.1 Override Behavior

- A higher-precedence layer that declares a field **overrides** the value from all lower-precedence layers

- A higher-precedence layer that does **not** declare a field leaves the lower-precedence value intact

- Fields not declared at any layer level are absent from the payload — providers must declare all required fields as being covered by at least one layer in the chain

- Compliance-class Validation Policies can override **any** field including consumer-declared Request Layer values — this is the mechanism for enforcing sovereignty constraints, security mandates, and hard compliance rules

### 5.2 Additive vs. Override Fields

Some fields are **scalar** (a single value — one layer wins) and some are **additive** (a list or set — layers contribute to a collection). Which behavior applies is a property of the field. No schema field declares it yet.

```yaml
# illustrative: `merge_behavior` has no schema field
field_name:
  type: <string|integer|boolean|enum|uuid|object|list>
  merge_behavior: <override|additive>
  # override: higher precedence layer's value replaces lower precedence value
  # additive: all layers contribute their values to a merged collection
```

### 5.3 Conflict Resolution

When two layers at the same precedence level declare conflicting values for the same field:

- The conflict is recorded and surfaced as a validation error

- The request is not processed until the conflict is resolved

- Conflict resolution is never silent — it is always recorded in provenance

---

## 5a. Field Override Control

> **What the schemas carry today.** This section describes the override-control obligation in
> full; only part of it has a schema surface. A field that descendants may not change, or may
> change only within a set, is a layer's `limits` (with `narrow_only` for a layer that may only
> tighten) — §4.3. A value an authorized actor overrode is recorded in provenance with source kind
> `override`. A time-bounded exception to a soft policy is a policy of `policy_type: override`, with a
> narrowed `scope` and a mandatory `expires_at` (policy-contract §18). The per-field `override`
> levels, the actor `override_matrix`, `trusted_grants`, `constraint_schema` and the lock references
> (`locked_by_policy_uuid`, `immutable_ceiling`, `locked_at_level`) have no schema field; the blocks
> below show the obligation, not a record shape (#632).

Field override control is the mechanism by which the control plane governs **who can change what, under what conditions**, across the layer precedence chain — a graduated model that is **simple by default and powerful when needed**.

**Design Principle:** A field with no override declaration is fully overridable by anyone. Restrictions are always opt-in. The model has three levels — you use only the level you need. Levels 1 and 2 cover the vast majority of real-world cases. Level 3 exists for fields that genuinely require nuanced, actor-specific governance.

---

### 5a.1 Two Categories of Override Rule

**Category 1 — Structural Rules (Request Payload Processor — non-overridable)**

Enforced by the Request Payload Processor as the control plane System behavior. Not configurable. Always applied:

- A layer entity is immutable once versioned — no override can modify a published version

- A child layer cannot remove a field declared in a parent layer — it can only override the value

- The layer precedence order is fixed — Base → Core → Intermediate → Service → Request → Policy

- Circular layer references are rejected unconditionally

- A Service Layer without a declared type scope is rejected unconditionally

**Category 2 — Business Rules (Policy Engine — configurable)**

Enforced by the Policy Engine using the Validation Policy/Transformation mechanism. Override control metadata is set exclusively by the Policy Engine and carried in the payload as part of field-level provenance. Data layers and the Request Payload Processor never set override control.

---

### 5a.2 Where Override Control is Declared

Override control can be declared at two static levels and applied dynamically at runtime:

**Level A — Resource Type Specification (portable, sets the ceiling)**
Declares the default override behavior for a field across all implementations of that Resource Type. These defaults travel with the type definition and apply to all providers and catalog items that implement the type. This sets the maximum permissiveness ceiling — lower levels can only restrict further.

**Level B — Catalog Item (offering-specific, can only restrict)**
Declares additional restrictions for a specific curated offering beyond the Resource Type defaults. A "PCI Production VM" catalog item can lock `encryption_standard` to a single value even if the VM Resource Type allows a broader enum. Cannot expand beyond what the Resource Type permits.

**Level C — Policy Engine (runtime, within static bounds)**
Applies override control at request processing time based on current organizational policies. Can only restrict within the bounds established by the Catalog Item (or Resource Type if no Catalog Item restriction exists). Higher-authority policy levels (Global) can grant expansion to trusted actors within their authority scope.

**Inheritance Rule:** Override control can only be made more restrictive as it flows down the declaration hierarchy — Resource Type → Catalog Item → Runtime Policy. The sole exception is explicit trusted grants made by higher-authority actors (see §5a.5 and §5a.7).

---

### 5a.3 Level 1 — No Declaration (Default)

No override control declaration on a field means it is fully overridable by any actor. This is the default for all fields. Zero configuration required.

```yaml
# illustrative: override control has no schema field yet (#632)
# Level 1 — fully overridable, no declaration needed
cpu_count:
  value: 4
```

This covers the majority of fields in most implementations.

---

### 5a.4 Level 2 — Simple Declaration

A single `override` property covers the most common governance needs without requiring a full matrix. Sufficient for most governed fields.

```yaml
# illustrative: override control has no schema field yet (#632)
# Level 2a — nobody can change this
sovereignty_zone:
  value: us-east
  override: immutable

# Level 2b — anyone can change but only within these values
encryption_standard:
  value: AES-256
  override: constrained
  constraint_schema:
    enum: [AES-256, AES-128]

# Level 2c — explicit allow (same as default, but self-documenting)
display_name:
  value: my-vm
  override: allow
```

| Value | Meaning | Enforcement |
|-------|---------|-------------|
| `allow` | Default. Any actor may override. | Structural rules |
| `constrained` | Any actor may override within `constraint_schema` | Policy Engine — Validation |
| `immutable` | No actor may override at any level | Policy Engine — compliance-class Validation Policy |

---

### 5a.5 Level 3 — Matrix Declaration

Full actor-level control for fields that require nuanced governance. Used only when Level 2 is insufficient.

```yaml
# illustrative: override control has no schema field yet (#632)
billing_tag:
  value: engineering
  override_matrix:
    default: allow
    # Default permission for any actor not explicitly listed
    # Options: allow | constrained | deny

    inheritance: restrict_only
    # Catalog Items and lower-level declarations can only restrict
    # Higher-authority actors can grant expansion via trusted_grants

    actors:
      - actor: policy.global
        permission: allow
        can_expand: true
        # Global policies can always override and can grant expansion
        # to lower actors via trusted_grants

      - actor: policy.tenant
        permission: allow
        can_expand: true
        # Tenant policies can override and grant within global ceiling

      - actor: policy.user
        permission: deny
        can_expand: false
        # User policies cannot override and cannot grant to others

      - actor: consumer_request
        permission: constrained
        constraint_schema:
          pattern: "^[a-z0-9-]+$"
        can_expand: false
        # Consumers can override within pattern, cannot grant expansion

      - actor: process_resource
        permission: deny
        can_expand: false
        # Automation denied by default — grant via trusted_grants

      - actor: provider
        permission: deny
        can_expand: false
        # Providers cannot modify this field

      - actor: sre_override
        permission: allow
        can_expand: false
        # SREs have operational authority but cannot grant to others

      - actor: admin_override
        permission: allow
        can_expand: true
        # Admins can override and grant within their scope level

    trusted_grants:
      # Explicit expansion grants from higher-authority actors
      # Used when an actor needs more permission than their default
      - granted_to_uuid: <uuid of specific automation pipeline>
        actor_type: process_resource
        permission: allow
        granted_by_policy_uuid: <uuid of policy granting this>
        reason: Patching automation trusted to update billing_tag
        expires: <ISO 8601 timestamp — optional>

    constraint_schema:
      pattern: "^[a-z0-9-]+$"
      # Applied to all actors with permission: constrained
```

---

### 5a.6 Actor Registry

The actor list is extensible. The control plane ships with built-in actors. Organizations register custom actors following the same model. Custom actors default to `deny` until explicitly granted permissions.

**Built-in actors:**

| Actor | Default Scope | Can Expand | Notes |
|-------|--------------|------------|-------|
| `policy.global` | All tenants | ✅ | Highest authority — can grant to any actor |
| `policy.tenant` | Single tenant | ✅ | Within global ceiling |
| `policy.user` | Single user | ❌ | Can only restrict |
| `consumer_request` | Request submitter | ❌ | Can only restrict |
| `process_resource` | Automation execution | ❌ by default | Requires trusted grant |
| `provider` | Service Provider | ❌ | Can only restrict |
| `sre_override` | SRE team | ❌ | Operational authority, cannot grant |
| `admin_override` | The control plane Admin | ✅ | Within their scope level |

**Custom actor registration:**

```yaml
# illustrative: override control has no schema field yet (#632)
custom_actor:
  uuid: <uuid>
  name: <actor name>
  description: <description>
  registered_by_tenant_uuid: <uuid — or null for global>
  default_permission: deny
  # Custom actors always default to deny until explicitly granted
  can_expand: false
  # Custom actors cannot expand by default — requires explicit grant
  version: <Major.Minor.Revision>
  status: <active|deprecated|retired>
  provenance:
    <standard provenance metadata>
```

Custom actors follow the universal versioning and deprecation model. A custom actor registered at Tenant scope cannot be granted Global-level authority.

---

### 5a.7 Expansion Rules

Actor expansion follows a strict hierarchy:

- **`policy.global`** and **`admin_override`** at global scope — can grant expansion to any actor for any field, including fields declared `immutable` at lower levels

- **`policy.tenant`** and **`admin_override`** at tenant scope — can grant expansion within their tenant, cannot expand beyond what Global permits

- **`policy.user`**, **`consumer_request`**, **`provider`** — can never grant expansion regardless of what they receive

- **`sre_override`** — can never grant expansion but can be granted expansion by Tenant or Global

- **`process_resource`** — denied by default, can be granted expansion by Tenant or Global via `trusted_grants`

- **Custom actors** — denied by default, can be granted expansion by the level that registered them or higher

**Trusted grants expire** — if an `expires` timestamp is set, the grant is automatically revoked at that time. Expired grants are retained in provenance for audit purposes but are no longer applied.

---

### 5a.8 Override Control in the Assembly Process

Override control is applied during Step 5 (Policy Processing) of the assembly process:

```mermaid
flowchart TD
    M["Layer Merge complete (Steps 1-4)<br/>Fields have values — all fields default to Level 1 (allow)<br/>Static override declarations from Resource Type and Catalog Item are loaded"]
    T["Transformation Policies<br/>May set override: constrained or override_matrix on fields<br/>May set baseline_value and basis_for_value metadata<br/>Records policy UUID, level, and reason in field provenance"]
    V["Validation Policies<br/>Verify existing override declarations are not violated<br/>Verify actor permissions against current override_matrix<br/>Pass/fail — no modification to override control"]
    CV["Compliance-class Validation Policies<br/>May set override: immutable on fields<br/>May override field values before locking<br/>May issue trusted_grants to specific actors<br/>Records policy UUID, level, lock type, and reason in provenance"]
    R["Requested State<br/>All governed fields carry full override control metadata<br/>Provenance chain complete — every lock and grant is traceable"]
    M --> T --> V --> CV --> R
```

---

### 5a.9 Override Control and Rehydration

During rehydration, the estate's declared **touch-trigger stance** decides which policy revisions the replay evaluates under (ADR-045 §8: adopt-on-touch, offer-on-touch, or provenance-until-explicit — a policy clause declared once, never improvised per touch). Rehydration is a touch like any other, and the platform surfaces the provenance-distance rather than imposing a stance. Under the common **adopt-current default**, the Intent State is replayed through the **current** Policy Engine: override control declared in current policies is applied fresh. A field that was `allow` in the original request may be `immutable` if a new compliance-class Validation Policy was added since.

The original consumer intent is preserved unchanged in the Intent Store. The new realized state reflects current governance. Both are auditable and traceable.

A `pinned` policy-version rehydration (the Historical mode, four-states §5.3) deliberately replays historical policies — the provenance-until-explicit stance, a legal, recorded outcome of the estate's declared touch-trigger clause, not a platform exception. The RHY-001 substrate floor holds under every stance: tenancy, sovereignty, and cross-tenant authorizations always evaluate current (`docs/spec/foundations/four-states.md` §5.3).

---

### 5a.10 Override Control Metadata — Full Structure

The complete field metadata structure carrying override control in the payload:

```yaml
# illustrative: override control has no schema field yet (#632)
field_name:
  value: <current value>
  metadata:
    # Simple declaration (Level 2) — set by Policy Engine at runtime
    override: <allow|constrained|immutable>
    # OR matrix declaration (Level 3) — set by Policy Engine at runtime
    override_matrix:
      <full matrix structure per Section 5a.5>

    # Always present regardless of level
    basis_for_value: <human-readable — why this value was set>
    baseline_value: <the original default before any override>
    locked_by_policy_uuid: <uuid of policy that set this>
    locked_at_level: <global|tenant|user>
    constraint_schema: <JSON Schema — if constrained>

  provenance:
    origin:
      value: <original value>
      source_type: <layer type or source>
      source_uuid: <uuid>
      timestamp: <ISO 8601>
    modifications:
      - sequence: 1
        previous_value: <value before>
        modified_value: <value after>
        source_uuid: <uuid of modifying entity>
        operation_type: <enrichment|transformation|validation|gating|override|lock|grant>
        actor: <actor type that performed this operation>
        timestamp: <ISO 8601>
        reason: <human-readable>
```

---

### 5a.11 Global Policy Self-Override — The Immutable Ceiling Model

**Q51 resolved:** When a Global compliance-class Validation Policy sets `override: immutable` on a field, can a higher-priority Global policy still override it?

**The answer emerges from execution order.** Policies execute highest-priority-first (highest numeric value first within a tier). The first policy to set `override: immutable` on a field locks it. All subsequent policies — including other Global policies with lower priority values — find the field locked and cannot modify it. In normal request processing, **default `immutable` is effectively absolute** — not through a special rule, but through execution order.

**The `immutable_ceiling` declaration** is a forward-looking protection for fields that must remain locked even if a higher-priority policy is **added to the system later**:

```yaml
# illustrative: override control has no schema field yet (#632)
# Default immutable — protected by execution order during this request
# The highest-priority Global compliance-class Validation Policy to run first locks it
# No subsequent policy in this execution can change it
sovereignty_zone:
  value: eu-west
  override: immutable
  # Safe in practice — execution order guarantees the first-runner wins
  # Does NOT protect against a new higher-priority policy being added tomorrow

# Absolute immutable — explicit forward-looking protection
# Protected even if a new higher-priority policy is added to the system
classification_level:
  value: RESTRICTED
  override: immutable
  immutable_ceiling: absolute
  # Cannot be overridden by ANY policy, ever
  # If a policy attempts to override this, it receives a hard rejection
  # The attempted override is logged in audit with full provenance
  # Use for: sovereignty zones, data classification, hard compliance mandates
```

**The formal rule:**

| Declaration | Protected During Execution? | Protected Against Future Policies? | Use Case |
|-------------|----------------------------|-------------------------------------|---------|
| `override: immutable` (default) | ✅ Yes — execution order | ❌ No | Most governed fields |
| `override: immutable` + `immutable_ceiling: absolute` | ✅ Yes | ✅ Yes — hard rejection | True non-negotiables |

**`immutable_ceiling: absolute` is the nuclear option.** Use it sparingly — only for fields where the governance requirement is genuinely non-negotiable regardless of any future organizational policy change. Sovereignty zone on a sovereign deployment. Data classification on a restricted system. Encryption standard under a regulatory mandate with no variance permitted.

**Audit behavior:** When a policy attempts to override a field with `immutable_ceiling: absolute`, the attempt is rejected silently from the requesting policy's perspective (the field simply doesn't change). It is nonetheless fully logged in the Audit Store with the policy UUID, the attempted value, the rejection reason, and the UUID of the policy that set the ceiling.

---

## 6. The Assembly Process — Steps 1–9

The Request Payload Processor assembles the final payload by executing the following **nine steps** in order. Each step is recorded in the payload's provenance chain.

### Step 1 — Intent Capture
The consumer's Request Layer is received and stored as the **Intent State** in the Intent Store. No modification occurs at this step. The Intent State is the immutable record of what the consumer asked for.

### Step 2 — Layer Resolution
The Request Payload Processor determines which layers apply to this request:

- Identifies the Resource Type from the Request Layer

- Retrieves the applicable Base Layer for the request context

- Retrieves all applicable Core Layers (type-agnostic — all apply)

- Retrieves applicable Intermediate/Customization Layers based on organizational context

- Retrieves applicable Service Layers whose declared type scope matches the request Resource Type

- Orders all retrieved layers according to the precedence chain

### Step 3 — Layer Merge
Layers are merged in precedence order (lowest to highest). For each field:

- The value from the highest-precedence layer that declares it is used

- The source layer UUID and layer type are recorded in the field's provenance metadata

- Additive fields accumulate values from all layers that declare them

### Step 4 — Request Layer Application
The consumer's Request Layer is applied last in the data layer merge. Consumer-declared values override all data layer values. Each override is recorded in provenance.

### Step 5 — Pre-Placement Policy Processing
Policies matching the `request.layers_assembled` payload type are evaluated against the merged payload before any provider is known. Validation Policy (including compliance-class), Transformation, and Governance Matrix policies may all fire at this stage — evaluated by the Policy Engine in domain precedence order:

1. **Transformation Policies** — enrich and modify the payload. May set `override: constrained` on fields. Each transformation records the policy UUID, operation type, reason, and any override control declarations in provenance.
2. **Validation Policies** — check the payload against rules. Pass/fail only — no field modification. Failures reject the request.
3. **Compliance-class Validation Policies** — apply hard overrides and blocks. May set `override: immutable`. All overrides recorded in provenance.

Pre-placement policies produce **placement constraints** — declarative requirements a provider must satisfy (sovereignty zone, hardware class, conformance level, etc.). These constraints are carried forward as inputs to placement.

### Step 6 — Placement

Placement takes the policy-processed payload and the **placement constraints** from Step 5 and selects a provider that satisfies them. The selection *protocol* — candidate iteration, atomic capacity **reserve/hold with TTL**, per-candidate policy re-evaluation, exhaustion handling, and the reserve-query **wire contract** with providers — is implementation concern (see control-plane operational model and the provider contract). What the data model retains from this step is two records:

- **Policy-gap record** — when a field is absent and *no* policy declares `required_context` for it, an `implicit_approval` record is written (field, `provider_uuid`, reason, `recorded_at`, `resolution_expected: realized_payload`). This is the same road-not-taken provenance discipline UDLM applies elsewhere: the fact that a field went un-evaluated is recorded, not silently dropped.

- **Metadata completeness** — metadata a provider cannot supply at placement is completed later via the **realized payload** (primary) or **discovery** (fallback); the realized entity carries `enrichment_status: pending | partial | complete`. Same pattern as the ingestion model.

### Step 7 — Post-Placement Policy Processing
Policies with `placement_phase: post` (or `both`) execute after placement has confirmed a provider selection. These policies have full access to the `placement` block of the payload including the provider selection, hold confirmation, and all returned metadata.

1. **Transformation Policies** — provider-aware enrichment. Inject zone-specific configuration, provider_specific defaults, topology-derived values that are only knowable after provider selection.
2. **Validation Policies** — post-placement checks. Verify the selected provider meets requirements that couldn't be expressed as pre-placement constraints.
3. **Compliance-class Validation Policies** — post-placement hard overrides. May inject mandatory fields triggered by the specific provider selected (e.g., additional data handling requirements for a provider in a specific jurisdiction).

**Policy `placement_phase` values:**
```yaml
# illustrative: no registry schema carries this shape yet
policy:
  placement_phase: <pre | loop | post | both>
  # pre:  steps 5 — before provider known (default)
  # loop: step 6 — inside placement loop, evaluates reserve query response
  # post: step 7 — after placement confirmed, provider known
  # both: pre and post (not loop)
```

**Policy `required_context` for missing metadata:**
```yaml
# illustrative: no registry schema carries this shape yet
policy:
  placement_phase: loop
  required_context:
    - field: placement.provider_metadata.sovereignty_certifications
      if_absent: gate
      if_absent_reason: >
        Cannot evaluate sovereignty compliance without provider
        certification data. Blocking request. Provider must register
        this metadata to participate in sovereignty-scoped requests.
    - field: placement.provider_metadata.patch_level
      if_absent: warn
      if_absent_reason: >
        Patch level not available. Proceeding with warning.
        Provider notified to register patch metadata.
```

### Step 8 — Requested State Storage
The fully assembled, policy-processed, placement-confirmed payload is stored as the **Requested State** in the Requested Store. The Requested State includes:

- All assembled resource fields with full provenance chain

- Complete `placement` block: selected provider, hold UUID, all reserve query responses per iteration, all policy evaluations per iteration, placement constraints applied, alternatives considered

- All `policy_gap_record` entries for implicit approvals

- `enrichment_status` reflecting metadata completeness at dispatch time

### Step 9 — Provider Dispatch
The Requested State payload is dispatched to the selected Service Provider via the API Gateway. The resource hold placed during the Placement Loop is confirmed by dispatch. The provider uses the hold reference to fulfill the request against the reserved resources.

The end-to-end diagram of these steps (placement loop, policy phases) is in the
[Layering Annex](layering-and-versioning-annex.md).

---

## 8. Layer Scope and Type Enforcement

### 8.1 Core Layer Scope Enforcement
Core Layers are type-agnostic by default. They are applied to every request regardless of Resource Type. A Core Layer that contains service-specific or provider_specific data is invalid and must be rejected.

### 8.2 Service Layer Scope Enforcement
Service Layers must declare a Resource Type scope. The Request Payload Processor enforces this during Layer Resolution:

- A Service Layer whose `resource_type` (or `covers` filter, §3.8) does not match the request Resource Type is excluded from the merge

- A Service Layer scoped by `resource_type` matches that one type; one scoped by `covers` matches every type its filter names, for example a Base and every class beneath it

- A Service Layer with neither `resource_type` nor `covers` is invalid and must be rejected

### 8.3 Unanticipated Data Interaction Prevention
The type scoping rules for Service Layers are the primary mechanism for preventing unanticipated data interactions — one of the core data model objectives. Because Service Layers can only contribute to requests of their declared type, data from one service domain cannot inadvertently affect requests in another service domain.

---

## 9. Layer Versioning

All layers follow the universal versioning scheme (`registry/VERSIONING.md`): **Major.Minor.Revision**

| Component | Trigger |
|-----------|---------|
| **Major** | Breaking changes — removing fields, changing field types, changing a field from optional to required |
| **Minor** | Additive changes — adding new optional fields, adding new contextual data |
| **Revision** | Data/configuration changes — updating field values, updating descriptions, updating metadata |

**Immutability:** Once a layer version is published it cannot be modified. Any change produces a new version. Previous versions remain accessible and can be referenced by existing realized entities.

**Parent Chain Versioning:** A layer's parent chain references specific versions of parent layers. Updating a parent layer does not automatically update child layers — child layers must be explicitly updated to reference the new parent version, producing a new version of the child layer.

---

## 10. Layer status

A layer in the store has one of the three record states of §4b.2. For layers specifically:

| State | Layer behaviour |
|-------|---------------|
| `active` | Applied in assembly. Can be included in new layer chains. |
| `deprecated` | Being phased out. Existing chains using it keep working; new chains should use the replacement. A deprecation warning is recorded in assembly provenance. The layer's `status` names the replacement, the reason, migration guidance and the sunset date. |
| `retired` | Cannot be included in new layer chains. Realized entities that referenced it keep the reference for audit, but it cannot be used for new requests. |

A layer change under review is not yet a layer: assembly never loads it. For a policy layer, a
`proposed` policy configuration is shadow-run (§4b.3).

---

## 12. Relationship to the Four States

| Layer | State Relationship |
|-------|-------------------|
| Request Layer (as submitted) | Directly captured as **Intent State** — stored in Intent Store before any processing |
| Assembled payload (post-merge, pre-policy) | Intermediate — not a named state, internal to assembly process |
| Assembled payload (post-policy) | Becomes **Requested State** — stored in Requested Store |
| Provider execution result | Becomes **Realized State** — stored in Realized Store |
| Discovery interrogation result | Becomes **Discovered State** — stored in Discovered Store |

The layer chain of a Realized Entity is always traceable — given a Realized State record, the complete layer chain that produced it can be reconstructed, providing full audit capability back to the original Base Layer.

---

## 13a. Override Control and Constraint Visibility Gaps

### 13a.1 Override Preference Enforcement (Q50)

Layer fields declare override intent using three values. The Request Payload Processor enforces this during assembly Step 3 (Layer Merge) — no separate compliance-class Validation Policy required.

```yaml
# illustrative: per-field override control has no schema field yet (#632); a layer's `limits` carries the bound
fields:
  dns_servers:
    value: [192.0.2.53, 192.0.2.54]
    metadata:
      override: allow          # lower layers and consumers may change this

  encryption_at_rest:
    value: true
    metadata:
      override: immutable      # no lower-domain layer or consumer may change this
      lock_reason: "CISO mandate SEC-2024-047 — encryption always required"

  cpu_count:
    value: 4
    metadata:
      override: constrained    # may change within declared bounds
      constraint:
        type: range
        min: 1
        max: 32
        step: 1
      constraint_reason: "Platform capacity planning bounds"
```

**Authority rule:** a layer's `limits` lock a value against every domain below the one that declared them (§4.1). A `platform` lock cannot be changed by a `tenant`, `resource_type` or `entity` layer, or by a request. Without a lock, the more specific domain wins.

**Compliance-class Validation Policy escalation:** A compliance-class Validation Policy at a higher authority level may additionally lock a field that no layer's `limits` bound — this is the compliance escape hatch for mandates the layer author did not anticipate.

**Enforcement point:** Step 3 (Layer Merge) — if a lower-priority layer or consumer request sets a field outside a higher layer's `limits`, assembly halts with a clear error identifying the conflicting layer and the locking layer.

### 13a.2 Constraint Schema Visibility (Q52)

Constrained fields expose their constraint schema to consumers in the Service Catalog UI and Consumer API at a policy-governed disclosure level.

```yaml
# illustrative: no registry schema carries this shape yet
constraint_visibility:
  level: <full|summary|hidden>
  # full:    Show constraint type, bounds, constraint_reason, suggested values
  # summary: Show bounds only — no reason, no suggestions
  # hidden:  Field appears free-form; constraint silently enforced at submission
```

**Profile setting.** A profile sets the level (`constraint.visibility`); UDLM sets none. `full` helps developers most. `summary` suits an estate whose constraint reasons may be sensitive. `hidden` suits one where the constraint details themselves are operationally sensitive. What each standard posture requires is stated by the UDLM Profile Set, not here (row 140: UDLM ships the profile mechanism, not the postures).

**UI rendering (full mode):**
```text
VM Size — CPU Count
  Enter a value between 1 and 32 (whole numbers)
  Suggested: 2, 4, 8, 16
  Reason: Platform capacity planning bounds
```

**API endpoint:** `GET /api/v1/catalog/items/{id}/schema` returns field schemas at the declared visibility level for the authenticated consumer's Tenant profile.

A policy may override the profile default per field or resource type:
```yaml
# illustrative: not schema-checked; `constraint_visibility` has no schema field
policy:
  policy_type: transformation
  rule: >
    If resource_type == Machine.VM
    AND field.name == cpu_count
    THEN set: constraint_visibility.level = full
```

### 13a.3 Rules — override control

| Rule | Statement |
|--------|------|
| `LAY-005` | A layer bounds its descendants with `limits`, an envelope keyed by field (LAY-009); `narrow_only` marks a layer that may only tighten. The Request Payload Processor enforces both during assembly Step 3. A bound holds against lower-authority domains only; a higher-domain layer may always override. Compliance-class Validation Policies may additionally lock a field at runtime. |
| `LAY-006` | Constraint schemas on constrained fields are visible to consumers in the Service Catalog UI and Consumer API at a policy-governed disclosure level: full (constraint, bounds, reason, suggestions), summary (bounds only), or hidden (enforced but not displayed). Profile sets the default. Policy may override per field or resource type. |

## 13b. Rules — layers

| Rule | Statement |
|--------|------|
| `LAY-001` | A request layer may decline layers with `skip`, and every skip states its reason in `skip_reason`. The control plane refuses a skip without a reason, and records the skip and its reason in the audit record. Compliance-class Validation Policies may declare specific layers non-skippable. Skipped layers produce no fields in the assembled payload. |
| `LAY-002` | Service Layers are independently versioned artifacts. Service Providers declare layer compatibility using semver constraints. Service Layer Cache entries carry the layer version and are invalidated when the registered version changes. |
| `LAY-003` | A layer applies where `covers` and `applies_on` say it does; both are declared, and the resolution records which layers were considered and which applied. There is no `activation_condition`: a condition on request data is a policy decision, and the policy engine owns its own comparison language (ADR-065; #392). |
| `LAY-004` | Each service dependency executes its own independent layer chain during assembly. Dependencies inherit the parent's resolved placement and identity fields as declared by the Resource Type Specification. Dependencies do not inherit parent consumer declarations, resource-type-specific layers, or provider_specific layers. Layer exclusions may be declared per-dependency. |

---

## 14. Open Questions

> The resolved open-questions log has moved to the non-normative
> [Layering Annex](layering-and-versioning-annex.md) (“Open Questions”). All entries
> are resolved; their outcomes are stated normatively in the `LAY` rules.

---

## 15. Related Concepts

- **Request Payload Processor** — control-plane component that executes the assembly process; enforces structural layer rules

- **Policy Engine** — executes Policy Layers (Validation Policy, Transformation) during the assembly process; the sole authority for setting field override control

- **Field Override Control** — the mechanism governing who can change what field, under what conditions, at what policy level

- **Override Preference** — per-field metadata declaring `allow`, `constrained`, or `immutable`, set by a policy (§5a; no schema field yet, #632). A layer's own bound is `limits`

- **Service Layer Cache** — caches Service Layer data at Service Provider registration time for efficient retrieval during assembly

- **Core Layer Store** — stores all Core Layer definitions

- **Intent State** — the Request Layer as submitted, before assembly

- **Requested State** — the fully assembled, policy-processed payload

- **Field-Level Provenance** — every field in the assembled payload records which layer set it and which policy modified it

- **Resource Type Hierarchy** — defines the type scope that Service Layers must declare and that the assembly process enforces

- **GitOps** — all layers are stored in Git, versioned and immutable

---

*Part of the UDLM specification. For contributions see [CONTRIBUTING.md](../../../CONTRIBUTING.md).*
