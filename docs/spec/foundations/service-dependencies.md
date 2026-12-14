# UDLM — Service Dependencies

**Related Documents:** [Entity Relationships](entity-relationships.md) | [Class Tiers](class-tiers.md) | [Resource/Service Entities](resource-service-entities.md)

> The three foundational abstractions — Data, Provider, and Policy — are defined in
> [foundations.md](foundations.md).
>
> The Data abstraction — dependency graph as embedded data structure

> **Scope:** This document covers dependency declaration, rehydration ordering, and failure handling. The underlying data structure is the Entity Relationship Graph defined in [Entity Relationships](entity-relationships.md).

---

## 1. Purpose

This document defines how service dependencies are declared, resolved, and managed within the control plane. Dependencies are a core data model concern — not an orchestration concern. The data structures defined here enable the control plane to know the complete resource footprint of any request before execution begins, which is essential for cost analysis, placement decisions, rehydration, and audit.

---

## 2. Why Dependencies Must Be Declared in Advance

Dependencies must be declared in the data model — not discovered at runtime by providers. This is a hard requirement driven by four core control-plane goals:

**Auditability** — the complete dependency graph must be known before execution. Every resource that will be created as part of fulfilling a request must be visible in the request's provenance chain from the start.

**Cost Analysis** — accurate cost estimation and cost-based placement require knowing the full resource footprint before provisioning. Hidden dependencies produce hidden costs that only become visible after the fact.

**Placement** — the Policy Engine cannot make optimal placement decisions without knowing all resources that will be created. A Web Server request that implicitly spawns a VM, IP address, and firewall rule has placement requirements that span multiple resource types.

**Idempotency and Consistency** — if dependencies are declared in the service definition, the same request always produces the same dependency graph. Provider-driven dependency discovery at runtime breaks idempotency — different provider implementations could produce different dependency graphs for the same logical request.

> **Scope of this prohibition:** This section forbids provider-driven discovery as **orchestration input** — i.e., as input that decides what to provision. It does NOT forbid providers from reporting what a *realized* resource actually depends on, after the fact, for drift detection, blast-radius analysis, and federation reconciliation. That post-implementation observation channel is defined in §3a and is recorded as a distinct edge nature in the Entity Relationship Graph so the two cannot be conflated.

---

## 3. Hybrid Dependency Declaration Model

The control plane uses a hybrid model for dependency declaration that operates at two levels:

### 3.1 Type-Level Dependencies (Resource Type Specification)

> The machine shape for a type-level dependency is the class's `relationships[]` template
> (`registry/class.schema.json`: `edge_type`, `target`, `cardinality` as `0..1 | 1..1 | 0..n | 1..n`,
> `enforcement`) — [entity-relationships](entity-relationships.md) §10.1. The blocks in §3 are
> illustrative.

Dependencies declared at the Resource Type Specification level are **portable and provider-agnostic**. They define what kinds of resources are needed — not which specific provider supplies them.

- Declared in the Resource Type Specification

- Apply to all Provider Catalog Items implementing that Resource Type

- Use Resource Type UUIDs — not provider_specific references

- Required for all implementations of the Resource Type

- Portable — the dependency can be fulfilled by any provider implementing the required Resource Type

**Example:**
```yaml
resource_type: Machine.VM
type_level_dependencies:
  - dependency_uuid: <uuid>
    required_resource_type_uuid: <uuid of IPAddress>
    required_resource_type_name: IPAddress
    strength: hard
    cardinality: one_to_one
    description: Every VM requires exactly one IP address
  - dependency_uuid: <uuid>
    required_resource_type_uuid: <uuid of FirewallRule>
    required_resource_type_name: FirewallRule
    strength: hard
    cardinality: one_to_many
    description: Every VM requires at least one firewall rule
```

### 3.2 Provider-Specific Dependencies (Provider Catalog Item)

Dependencies declared at the Provider Catalog Item level are **provider_specific additions** beyond the type-level dependencies. They must be marked as portability-breaking.

- Declared in the Provider Catalog Item registration
- Apply only to requests fulfilled by that specific provider
- Must be marked `portability_breaking: true`
- Visible to the Policy Engine for governance decisions
- Surfaced to consumers as portability warnings

**Example:**
```yaml
catalog_item: Machine.VM.Nutanix
provider_specific_dependencies:
  - dependency_uuid: <uuid>
    required_resource_type_uuid: <uuid of StoragePool>
    required_resource_type_name: StoragePool
    strength: hard
    portability_breaking: true
    description: Nutanix VMs require a Nutanix Storage Container
    portability_warning: This dependency locks this request to Nutanix providers
```

---

## 3a. Observed Dependencies (Provider-Reported)

Declared dependencies (§3) tell the substrate what *should* be true for a request to be fulfillable. Observed dependencies tell the substrate what *is* true for a realized resource right now, as reported by the provider hosting it. The two are distinct concerns with distinct rules.

### 3a.1 Definition

An **observed dependency** is an edge in the Entity Relationship Graph where:

- The dependent endpoint is a realized resource entity hosted by a Service Provider.

- The depended-upon endpoint is another entity (UDLM-known, or external by handle).

- The edge was contributed by the hosting Service Provider in response to a substrate query, not by a catalog/spec declaration.

Observed dependencies are recorded with provenance:

```yaml
observed_dependency_edge:
  edge_uuid: <uuid>
  edge_nature: observed                   # distinct from "declared"
  from_entity_uuid: <uuid>                # the realized resource
  to_entity_ref:
    entity_uuid: <uuid>                   # optional — present if the dependency
                                          # is itself a UDLM-known entity
    external_handle: "<provider-native handle>"   # required if not UDLM-known
  strength: hard | soft                   # provider's classification
  observation:
    reported_by_provider_uuid: <uuid>
    observed_at: <ISO 8601 timestamp>
    observation_method: api_query | passive_event | inferred_from_config
    confidence: high | medium | low
  ttl: <duration>                         # how long this observation remains
                                          # current before a re-query is required
```

### 3a.2 Provider Obligation

A Service Provider that declares `dependency_introspection.supported: true` in its capability extension (see [Provider Contract](../contracts/provider-contract.md) §8.1) MUST return the current observed dependency set for any entity it hosts when the substrate calls the dependency-introspection endpoint. Providers that do not declare the capability are exempt; the substrate records `dependency_introspection_unavailable` for affected entities and surfaces this as audit-relevant.

The substrate MAY call the endpoint on a schedule (drift watch), on a triggering event (pre-deregister, pre-federation-handoff, post-restoration), or on operator demand.

### 3a.3 Why Observed Dependencies Do Not Break Idempotency

Observed dependencies are **observational, not orchestrational**:

- They are not consulted by the Policy Engine for placement or cost decisions.

- They are not consulted by the Request Payload Processor during assembly.

- They are not consulted by rehydration to decide what to recreate.

- They flow only into post-implementation workflows: drift detection, blast-radius analysis, deregister-safety checks, and federation reconciliation.

Two different Service Providers hosting equivalent implementations of the same Request MAY legitimately report different observed dependency sets — that asymmetry is a useful signal, not a bug. The Request's idempotency is preserved by §3 because the *declared* graph (used as orchestration input) is identical in both cases.

### 3a.4 Drift Signal

The substrate compares observed dependencies against the declared graph attached to the Request's assembly provenance (placement.yaml; see §11b). The diff is the drift signal:

| Case | Meaning | Default substrate action |
|------|---------|--------------------------|
| Declared edge present, observed edge missing | Provider lost or never wired the dependency, or cannot introspect it | `dependency.drift_detected` event (warning); audit record |
| Declared edge absent, observed edge present | Resource has acquired an out-of-band dependency the catalog did not anticipate | `dependency.drift_detected` event (info); operator review |
| Both present, `strength` disagrees | Provider classifies the strength differently than the spec | `dependency.drift_detected` event (info) |
| Both present, agree | No drift | No event |

The substrate stores both edge natures side-by-side; the implementation decides whether drift triggers automated remediation, opens a review, or merely accrues to audit.

### 3a.5 UDLM System Policies

| Policy | Rule |
|--------|------|
| `OBS-001` | Observed-dependency edges MUST be recorded with `edge_nature: observed`. They MUST NOT overwrite or be silently merged with declared edges. The Entity Relationship Graph supports the two natures as peers. |
| `OBS-002` | Observed-dependency edges MUST carry `reported_by_provider_uuid`, `observed_at`, and `observation_method`. Edges missing any of these fields MUST be rejected at ingestion. |
| `OBS-003` | Observed dependencies MUST NOT be consulted by orchestration paths (placement, cost analysis, payload assembly, rehydration). Use is restricted to drift detection, blast-radius queries, deregister-safety checks, and federation reconciliation. |
| `OBS-004` | Service Providers that declare `dependency_introspection.supported: true` MUST respond to the dependency-introspection endpoint within the same SLA as their discovery endpoint. Providers that fail to introspect within SLA MUST be marked as `dependency_introspection_degraded` for the affected entities (no provider-level degradation). |
| `OBS-005` | Observation TTL is profile-governed (default: PT24H for standard/prod; PT4H for fsi/sovereign) — as the FALLBACK: a declared `expected_observation` on the entity envelope always wins over the profile TTL (ADR-048 — staleness judged against declared expectation; verdicts `current \| stale_expected \| stale_deviant` derived, never stored). Where nothing is declared, observations older than TTL MUST be treated as stale by drift queries and trigger re-introspection on next scheduled poll. |

---

## 4. Dependency Strength

Every declared dependency carries a `strength` — the same enum the state-record edge model uses
(`strength: hard|soft` on `depends_on` edges, data-model-core §4; degrade-don't-break is DEP-006).
Strength answers one question: does the dependent need the target to function, or would it like it?

| Strength | Description | Behavior |
|----------|-------------|----------|
| `hard` | The dependent needs it to function | The dependent waits for it and fails with it |
| `soft` | The dependent would like it | It is attempted; its failure or absence is recorded and never holds or fails the dependent |

Strength decides nothing else. Order comes from the edge type, and what a walk brings in comes from
the walk (§6.4).

**"Attempted" is defined.** When the dependent is dispatched, the control plane tries to start each
`soft` target. The outcome — success or failure — is recorded against the edge, and the walk and the
dependent's processing continue either way. A rebuild never includes a `soft` target: if the request
needs it, the relationship was mis-characterized and must be declared `hard`. The model does not
repair a mis-characterization at runtime (§12, open question 6).

**Conditional dependencies are a construction predicate, not a third strength.** A catalog item
declares them in `conditional_dependencies[]` with a `condition` block (§9); the Policy Engine
evaluates the condition against the request payload at graph construction. A satisfied condition
yields a normal edge with the declared `strength`; an unsatisfied one yields no edge. `conditional`
never appears on a built edge.

---

## 5. Dependency Cardinality

Every declared dependency must specify its cardinality:

| Cardinality | Description | Example |
|-------------|-------------|---------|
| `one_to_one` | Exactly one dependency resource required | One VM needs exactly one primary IP |
| `one_to_many` | One or more dependency resources required | One VM needs one or more firewall rules |
| `one_to_optional` | Zero or one dependency resource | One VM may optionally have a secondary IP |
| `one_to_range` | A specific numeric range required | One load balancer needs 2-6 backend VMs |

In a class template these are `relationships[].cardinality` values `1..1`, `1..n` and `0..1`; `one_to_range` has no schema spelling (the enum is `0..1 | 1..1 | 0..n | 1..n`).

---

## 6. Dependency Graph

When a request is processed, the Request Payload Processor constructs a **Dependency Graph** — a complete map of all resources that must be created to fulfill the request, including all transitive dependencies.

### 6.1 Dependency Graph Structure

```yaml
dependency_graph:
  graph_uuid: <uuid>
  root_request_uuid: <uuid of the originating request>
  tenant_uuid: <uuid of owning tenant>
  created_timestamp: <ISO 8601>
  nodes:
    - node_uuid: <uuid>
      resource_type_uuid: <uuid>
      resource_type_name: <Category.ResourceType>
      request_uuid: <uuid of the request for this node>
      entity_uuid: <uuid of realized entity — null until realized>
      lifecycle_state: <PENDING|REALIZED|FAILED>
      dependencies:
        - dependency_uuid: <uuid of dependency declaration>
          dependent_node_uuid: <uuid of node this depends on>
          strength: <hard|soft>           # conditional resolves at construction (§4) — never stored on a built edge
          status: <PENDING|SATISFIED|FAILED>
  edges:
    - from_node_uuid: <uuid>
      to_node_uuid: <uuid>
      dependency_uuid: <uuid>
      strength: <hard|soft>
```

### 6.2 Transitive Dependencies

The control plane resolves transitive dependencies — the full chain of dependencies, not just direct ones.

**Example — Web Server request:**
```
Web Server (requested)
  ├── VM (hard dependency of Web Server)
  │     ├── IP Address (hard dependency of VM)
  │     │     └── Network (hard dependency of IP Address)
  │     └── Firewall Rule (hard dependency of VM)
  │           └── IP Address (reference — already in graph)
  └── DNS Record (soft dependency of Web Server)
        └── IP Address (reference — already in graph)
```

The dependency graph contains each resource exactly once — circular references and duplicate nodes are detected and resolved. A resource that appears as a dependency of multiple nodes is represented as a single node with multiple incoming edges.

### 6.3 Dependency Graph and the Four States

The dependency graph is part of the request's data from the moment it is constructed:

- **Intent State** — consumer's request, no dependency graph yet

- **Requested State** — dependency graph constructed and attached, all nodes in PENDING state

- **Realized State** — nodes updated to REALIZED as providers fulfill each dependency

- **Discovered State** — dependency graph used to scope discovery — discover all nodes in the graph

### 6.4 Walks over the graph — needs and dependents

Every ordering question the graph answers is one of two walks, and both read only `edge_type` and
`strength` (entity-relationships §3). The registry `registry/edge-types.yaml` is the single source
for how each edge type is read; this table restates it (row 167):

| `edge_type` | needs walk (A → B: what must exist for A) | dependents walk (B → A: what B's absence reaches) | cascades | terminates |
|---|---|---|---|---|
| `depends_on` | followed when `hard` | followed when `hard` | no | no |
| `contained_by` | followed | **not followed** — containment propagates down, never up | yes: a container's teardown reaches its contents | no |
| `binds_to` | followed | followed | no | no |
| `references` | no | no | no | **yes**: pointing at something is not needing it |

A `soft` `depends_on` is not followed, so it never brings its target into a walk. When both ends are
already in the walk it orders them as any `depends_on` does, and the target's failure or absence
never holds or fails the dependent (§4, §8.1). An absent `strength` reads as `hard`. The **needs
walk** is what a build, a rehydration (§9) or a start runs:
the closure of what the root needs, ordered topologically, foundations first. A node's step is one
more than the highest step of anything it needs; step 0 needs nothing else in the closure; one step
can be realized in parallel (§8.1). The **dependents walk** is what a stop, power-off or decommission
runs: the same closure read backwards, leaves first. A cycle is DEP-002: its members get no step
and are reported, never silently ordered. A cycle with a `soft` edge in it can be ordered without
that edge, and a policy decides whether to ([graph-integrity](../../guides/graph-integrity.md)).

The dependents walk does not follow `contained_by` upward on purpose. A host contains its guests, so
walking `contains` from one guest would drag every unrelated sibling into its blast radius; measured
on a real estate that turned 76 affected resources into 151. Containment reaches *down* through
`cascades` instead: the host's teardown reaches each guest without any guest declaring more.

A resource's **location** is derived on the same graph, never stored (DRV-001). It is the nearest
`Location` reached by following `contained_by` upward: a VM, its host, its site. A `Location` is
its own location, and a resource no chain reaches has none. The layered topology contract
(location-topology-layers.md §3.3) owns what a Location is; this rule only says how a resource finds
its own.

### 6.5 Named walks — what an advisory reaches

The two walks of §6.4 answer ordering questions, and both stop at a `references` edge because
pointing at something is not needing it. Some questions are carried by exactly those edges. An
advisory names a package, a bill of materials lists the package and describes an image, and a
container runs the image. Every link is a reference and none orders anything, so neither ordering
walk gets from the advisory to the container.

A **named walk** is a path over specific declared relationships that answers one such question.
`registry/walks.yaml` is the single source for each walk's steps (row 173), and it changes nothing
about what the ordering walks follow. A step is one of three kinds:

| `via` | What the step follows | Stored |
|---|---|---|
| `relationship` | One relationship a class declares by name, read forward or in reverse | As an edge on the record that declares it |
| `field_reference` | A reference a class holds in a field, read in reverse | In the field |
| `join` | Two records that state the same value, or the same several values where one does not name the thing | Nowhere: the match is made when the answer is read (DRV-001) |
| `identifier_join` | A product a source names, by purl or CPE, and a record that states the same identifier. A name alone is never joined, and no version is compared (row 179) | Nowhere: the match is made when the answer is read (DRV-001) |

An edge an observer wrote names no relation: it carries its edge type and the natural key of its
target (RHY-007). A step is therefore recognized by three facts: the class of the record that holds
the edge, the edge type, and the class the target resolves to. A record of a Type counts as a record
of its Base. For that to be sound, a class in a walk never reaches one target class by two
relationships of the same edge type. `tests/check_walks.py` refuses a walk where one does, and proves
every class, relationship and field a step names against the classes. A `field_reference` is proven
against the class the reference points at, too. A class declares the target of every reference it
holds as `target` on the field's schema (common-elements §2.5). The gate refuses a field that declares
no target or points at a class the step does not read from.

**The affected walk** is the first named walk. It answers which running things carry what an
advisory names. This table restates the registry:

| Step | From | To | How it is read | The record reached is |
|---|---|---|---|---|
| `named_packages` | `Vulnerability` | `SoftwarePackage` | a product the advisory's `applicability` names by purl (type, namespace, name) or CPE (part, vendor, product) is the one the package states; no version is compared | evidence |
| `statements` | `Vulnerability` | `VexStatement` | `about`, in reverse | evidence |
| `packages` | `VexStatement` | `SoftwarePackage` | `concerns` | evidence |
| `documents` | `SoftwarePackage` | `SoftwareBillOfMaterials` | `contains`, in reverse | evidence |
| `images` | `SoftwareBillOfMaterials` | `SoftwareImage` | `describes` | evidence |
| `firmware_releases` | `SoftwareBillOfMaterials` | `FirmwareRelease` | `describes` | evidence |
| `devices` | `FirmwareRelease` | `NetworkSwitch`, `NetworkGateway`, `WirelessAccessPoint`, `Printer` | the release's `manufacturer`, `model` and `version` equal the `identity.manufacturer`, `identity.model` and `firmware_version` the device was observed stating | affected |
| `described_assets` | `SoftwareBillOfMaterials` | `Machine`, `KubernetesCluster`, `NetworkSwitch`, `NetworkGateway`, `BMC` | `describes` | affected |
| `containers` | `SoftwareImage` | `Container` | the image's `digest` equals the `image.digest` the container was observed running | affected |
| `workloads` | `Container` | `Workload` | `constituents[].container_ref`, in reverse | a service |

The records reached as *affected* are the **affected set**. An image is evidence and not an affected
thing: nothing is affected until something runs the image, and an image nothing runs is reported as
carried and not running. A firmware release is evidence the same way. A device is affected when it
states the release's maker, model and version. All three must be stated and equal, because two makers
reuse a version number and one maker ships a version to several models. The last step restates the affected set as the services people own and
adds nothing to it. A workload made of systemd units on a host is not reached from the host, because
nothing ties one of a host's packages to a unit; that workload is in the host's reach. A machine
that boots an image joins by the same match on the digest it states, and that step is added with
the field. A walk may be entered at any class a step reads from, so "what runs this image" starts at
`SoftwareImage`.

Three things are outside the walk on purpose, and an answer keeps each of them apart (DEP-020):

- **Reach.** What fixing an affected thing disturbs is the dependents walk of §6.4 and the blast
  radius of ADR-010 (everything that depends on it, plus the members of any fault domain it
  anchors), taken over the affected set. A database on a host that needs a kernel update is in the
  reach and is not in the affected set.
- **Deciding.** The walk reaches every package a source names, whatever its version, and every
  package a party has made a statement about, whatever the statement says. Whether a version is in
  a source's range is the policy fact `vulnerability.version_in_range` (`inside`, `outside` or
  `not_comparable`), computed when the answer is read. What that and each statement mean for a
  running thing is a policy's answer (knowledge-family.md §4.10, row 179). An answer names the source or statement behind every
  entry it removes or keeps.
- **What could not be judged.** Every record of a class the walk reaches as affected is a subject. A
  subject no current bill of materials reaches, directly or through an image or a firmware release it
  runs, is neither affected nor clear. The answer lists it by name with the reason: no bill of
  materials, a stale one, a container that states no digest, a device that states no firmware
  version, an edge whose target has no record. A bill of materials is
  current while it is not stale against its declared `expected_observation` (ADR-048) and its
  `document_digest` still matches its store (row 170). The answer also states the currency of what
  it read: the oldest observation it relied on, and when the advisory data was last refreshed.

---

## 7. Dependency Payload Passing

When a dependency resource is realized, its realized payload must be passed to the dependent resource's provider. This is how a provider knows the details of the resources it depends on — IP addresses, network configurations, security group IDs, etc.

### 7.1 The Payload Passing Mechanism

```
Dependency Resource realized
  │
  ▼
Realized State payload captured in Realized Store
  │
  ▼
Dependency node in graph updated: entity_uuid recorded, status → SATISFIED
  │
  ▼
Dependent resource's Requested State payload enriched with dependency data
  │  Recorded in field-level provenance — source_type: dependency_payload
  │  source_uuid: <uuid of realized dependency entity>
  ▼
Enriched payload dispatched to dependent resource's provider
```

### 7.2 Dependency Data in Request Payloads

When a dependency is satisfied, the dependent resource's Requested State payload is enriched with the dependency entity's UUID and relevant realized data:

```yaml
# illustrative: shape of the record, not schema-checked
# Original request payload for VM
vm_request:
  cpu_count: 8
  ram_gb: 32
  os: RHEL9

# After IP Address dependency is realized
vm_request:
  cpu_count: 8
  ram_gb: 32
  os: RHEL9
  dependencies:
    ip_address:
      entity_uuid: <uuid of realized IP Address entity>
      ip_address: 198.51.100.45
      network_uuid: <uuid of network entity>
      subnet: 198.51.100.0/24
      provenance:
        source_type: dependency_payload
        source_uuid: <uuid of IP Address realized entity>
        timestamp: <ISO 8601>
```

---

## 8. Dependency Resolution Order

The dependency graph determines resolution order. Resources with no unsatisfied hard dependencies can be dispatched immediately. Resources with unsatisfied hard dependencies wait until their dependencies are satisfied.

### 8.1 Resolution Rules

- A resource node can only be dispatched when all its `hard` dependencies are in SATISFIED state

- `soft` dependencies do not block dispatch — they are attempted (§4) but failure does not block

- `conditional` dependencies are evaluated by the Policy Engine before the graph is constructed — if conditions are not met, the conditional dependency node is not added to the graph

- Independent branches of the dependency graph can be resolved in parallel — the Orchestration component determines parallelism

- Circular dependencies are invalid — the Policy Engine rejects any dependency graph with circular references

### 8.2 Failure Handling

Dependency failure handling is **configurable per request or per policy**:

| Failure Mode | Behavior |
|-------------|---------|
| `fail_all` | Any hard dependency failure fails the entire request. All partially realized nodes are decommissioned. |
| `fail_dependent` | A hard dependency failure fails only the dependent resource and its dependents. Independent branches continue. |
| `retry` | Failed dependencies are retried before failing. |
| `partial_complete` | Request is marked partially complete; failed nodes await retry or manual resolution. |

The failure **mode** is a declared choice — set in the request payload or an applicable organizational policy (this enum is data). How an implementation *executes* a mode — retry counts, same-vs-alternative provider re-selection, node flagging, and compensation/rollback — is governed by **Recovery Policy** at runtime, not fixed by the data model.

---

## 9. Rehydration and the Dependency Graph

The dependency graph is the primary mechanism enabling **DC Rehydration** — the ability to reconstruct any resource and its dependencies from scratch.

### 9.1 Rehydration Process

Rehydration uses the **Intent State** of the original request — not the Realized State — to reconstruct the dependency graph. Intent-based replay is what makes either touch-trigger stance possible (ADR-045 §8). The estate's declared clause — §11a's `re_evaluate` flag is the existing mechanism — decides whether the replay adopts current policies and standards or proceeds under governing provenance. Adopt-current is the common default.

```
Rehydration initiated for a Tenant / Group / Entity
  │
  ▼
Intent State(s) retrieved from Intent Store
  │
  ▼
Dependency graphs reconstructed from Intent States
  │
  ▼
Graphs processed through current Policy Engine
  │  Current policies applied — may differ from original request
  │  Current placement policies applied
  │  Current sovereignty constraints applied
  ▼
New Requested State payloads generated
  │
  ▼
Resources realized in dependency order
  │
  ▼
New Realized States recorded
```

### 9.2 Intent Portability in Rehydration

Because rehydration uses Intent State rather than Realized State:

- Resources can be rehydrated to a different provider — as long as the provider supports the required Resource Types

- Current organizational standards and policies are applied when the estate's touch-trigger stance elects it (`re_evaluate: true`, §11a — the common default); a provenance-pinned replay (`re_evaluate: false`) is an equally legal, recorded outcome

- Provider-specific dependencies (portability-breaking) may prevent rehydration to a different provider — this is surfaced as a portability warning during rehydration planning

### 9.3 Rehydration Scope

Rehydration can be scoped to:

- A single Resource/Service Entity and its full dependency graph

- A Resource Group — all entities in the group and their dependency graphs

- A Tenant — all entities owned by the Tenant

- A full Data Center — all entities across all Tenants in a location

The dependency graph ensures that rehydration is always complete — no orphaned resources, no missing dependencies.

---

## 10. Dependency Declaration in Service Catalog Items

Service Catalog Items must declare their dependencies as part of their definition. A catalog item with undeclared dependencies is invalid and will be rejected by the Policy Engine.

```yaml
catalog_item:
  uuid: <uuid>
  name: Web Server Service
  resource_type_uuid: <uuid of Machine.VM>
  type_level_dependencies:
    - dependency_uuid: <uuid>
      required_resource_type_uuid: <uuid of Machine.VM>
      strength: hard
      cardinality: one_to_one
  provider_specific_dependencies: []
  conditional_dependencies:
    - dependency_uuid: <uuid>
      required_resource_type_uuid: <uuid of LoadBalancer>
      strength: hard                    # the edge's strength once the condition holds (§4)
      condition:
        field: high_availability
        operator: equals
        value: true
      description: Load balancer required when high_availability is true
```

---

## 11. System Policies for Dependencies

| Policy | Rule | Enforcement |
|--------|------|-------------|
| `DEP-001` | All dependencies must be declared before a catalog item is active | Enforced at catalog item registration |
| `DEP-002` | Circular dependencies are invalid | Enforced at dependency graph construction |
| `DEP-003` | Provider-specific dependencies must be marked portability-breaking | Enforced at provider catalog item registration |
| `DEP-004` | Dependency payloads must be passed to dependent providers in the control plane unified format | Enforced at dependency satisfaction |
| `DEP-005` | Every node in a dependency graph must have a UUID | Enforced at graph construction |
| `DEP-006` | **Dangling-reference semantics (degrade, don't break):** a reference whose target cannot be resolved renders the *referencing* entity nonoperational in the OPERATIONAL projection while remaining intact in the INTENDED projection. That holds until the target appears or the reference is repointed (adopts RFC 8345 leafref semantics). Never hard-fail at runtime; never silently tolerate. | The control plane runtime, at operational-state derivation. Authoring stores (git estates) instead validate-at-write and REJECT dangling references — the authoring gate is hard-fail by design. |
| `DEP-007` | **Two-phase decommission (tombstone):** an entity with inbound edges MUST NOT be hard-deleted. Transition to `lifecycle_state: Decommissioned` first (its UUID remains resolvable and is never reused — identifier-scheme §5); referencing entities then repoint or retire; hard removal only once no inbound edges remain. Edges to a `Decommissioned` entity are valid-but-flagged (the tombstone window). | Authoring validation (retire-first suggestion on removal) + control-plane decommission workflow. |
| `DEP-009` | **Walks read the registry:** any consumer that orders, scopes or tears down over the graph follows an edge only as `registry/edge-types.yaml` `walk` says (§6.4): `needs` and `dependents` per edge type, `soft` not followed (it orders only what the walk already holds), `references` terminates, `contained_by` cascades down and is not walked up. A consumer with its own table is a second model and drifts. | Authoring: the registry is the single source; consumers (control plane, estate tooling) cite it and read it. |
| `DEP-010` | **Location is derived:** a resource's location is the nearest `Location` over `contained_by` (§6.4), never a stored field on the resource. | Consumers derive at read time; a stored copy is DRV-001 drift. |
| `DEP-008` | **Constrained reference topology:** edge types carry structural constraints and violations are machine-reported with typed codes, never silently accepted (Kubernetes cross-namespace-ownerReference analog). Initial normative set: `connects_to` (common-elements §9) only between `device_class: physical` NetworkInterface instances; `lower_layer` and `parent_device` only between interfaces of the SAME containing device. Types may declare further constraints in `relationships[]`. | Authoring validation + control-plane graph construction. |
| `DEP-019` | **A named walk reads the registry:** a consumer that answers a scoping question over declared relationships, such as which running things carry what an advisory names, follows the steps `registry/walks.yaml` gives for that walk and nothing else (§6.5). A step names a relationship a class declares, a reference a class holds in a field, or a derived join. A consumer with its own table is a second model and drifts. | Authoring: `tests/check_walks.py` proves every step against the classes and refuses a walk in which an observed edge could be read as two relationships. Consumers cite the walk by name and read the registry. |
| `DEP-020` | **An answer says what it did not judge:** the answer to a named walk keeps the affected set apart from its reach (§6.4, ADR-010) and shows the statement behind every entry it removed. It lists every subject it could not judge, with the reason, and states the currency of what it read (§6.5). An absent record is never read as clear. | Consumers, at read time. A gate that acts on the answer refuses on stale knowledge (ADR-048); a display shows the verdict and never refuses. |

> **Division of responsibility (DEP-006..008):** the model defines the states and edges;
> *acting* on them — reconciliation, identity correlation, finalizer-style deletion gating,
> garbage collection — is control-plane-runtime responsibility (the Kubernetes lesson: integrity is a
> platform service, not a consumer obligation). The spec deliberately defines no controller.

---

## 11a. Dependency Graph Versioning (Q30)

Dependency graphs are versioned as properties of their parent catalog item — not as independent artifacts. When the dependency graph changes, the catalog item version increments following standard semver semantics:

| Change | Semver Impact | Reason |
|--------|--------------|--------|
| Dependency version constraint tightened | Revision bump | Compatible — narrower constraint |
| New optional dependency added | Minor bump | Compatible — additive |
| New required dependency added | **Major bump** | Breaking — consumers must update |
| Required dependency removed | **Major bump** | Breaking — consumers may depend on it |
| Dependency type changed | **Major bump** | Breaking — structural change |

**At request time:** The catalog item version determines the dependency graph. A consumer pinning to `catalog_item_version: "1.5.3"` gets exactly the dependency graph declared in that version.

**For existing implementations:** The dependency graph version is captured in the Requested State assembly provenance. Rehydration with `re_evaluate: false` replays from the Requested State. Rehydration with `re_evaluate: true` uses the current dependency graph for the selected version.

---

## 11b. Dependency Graph Storage (Q31)

The dependency graph is embedded in assembly provenance — not a separate entity.

| Level | What is stored | Where |
|-------|---------------|-------|
| Declared dependency graph | Part of Resource Type Specification | GitOps Layer/Policy Store |
| Resolved dependency graph | `placement.yaml` in Requested State | GitOps Requested Store |
| Realized dependency graph | Realized State events per dependency | Event Stream / Realized Store |

```yaml
# In placement.yaml — resolved dependency graph
dependency_resolution:
  - dependency_role: storage
    resource_type: Volume
    resolved_provider_uuid: <uuid>
    resolved_catalog_item_version: "1.2.0"
    reserved_entity_uuid: <uuid>
    reservation_hold_uuid: <uuid>
  - dependency_role: networking
    resource_type: IPAddress
    resolved_provider_uuid: <uuid>
    reserved_entity_uuid: <uuid>
```

The full dependency chain is always traceable from the Requested State record — no separate entity needed.

---

## 11c. Dependency Graph Depth

**There is no maximum dependency-graph depth in UDLM.** A depth ceiling is a governance choice —
how much composition an estate is willing to operate. The data model does not make governance
choices (rule 42; ADR-060: policies dictate, the substrate enables). An implementation that wants a
ceiling declares one as policy, over the depth the graph already exposes; UDLM's obligation is to
make the depth **computable**, which it is, from the declared edges.

**Cycle detection is different and stays.** A cycle is not deep, it is *unorderable* — ordering
derives from `depends_on`, and a cycle has no first step. That is a structural impossibility rather
than a threshold somebody picked, which is exactly the line between what the model refuses and what
policy decides.

---

## 11d. Composite Service Composition Visibility (Q34)

A Composite Service registration declares how its internal composition is exposed to the control plane. This determines whether sub-resources are control-plane entities subject to standard lifecycle management, or opaque to the control plane.

```yaml
# illustrative: shape of the record, not schema-checked
# the fields are the class's (registry/class.schema.json: composition_visibility, selective_visible)
composite_service_registration:
  composition_visibility: <opaque|transparent|selective>
  # opaque:      Consumer sees only top-level service entity
  #              Sub-resources not visible in the control plane
  # transparent: All sub-resources registered as control-plane entities
  #              Full dependency graph visible; drift detection on all
  # selective:   Provider declares which sub-resources are control-plane-visible
  selective_visible:            # if selective — the component_ids that surface
    - vm
    - lb
```

**Drift detection interaction:**

- `opaque` — drift detection only on what the composite service definition reports via realized payload; sub-resources are provider's responsibility

- `transparent` — drift detection on all sub-resources as full control-plane entities

- `selective` — drift detection on declared control-plane-visible sub-resources only

---

## 12. Open Questions

| # | Question | Impact | Status |
|---|----------|--------|--------|
| 1 | How are dependency graphs versioned — does a new version of a catalog item invalidate existing dependency graphs? | Versioning model | ✅ Resolved — versioned as part of catalog item; semver semantics; captured in assembly provenance (DEP-013) |
| 2 | Should the dependency graph be stored as a separate entity or embedded in the request payload? | Data model structure | ✅ Resolved — embedded in assembly provenance; declared in Resource Type Spec; resolved in placement.yaml (DEP-014) |
| 3 | How are cross-tenant dependencies handled? | Multi-tenancy | ✅ Resolved — governed by GRP-INV-002 + REL-011/012 and ERL-D01/D02/D03; see Entity Relationships doc |
| 4 | Should there be a maximum dependency graph depth? | Operational complexity | ✅ Resolved — **no**, not in UDLM. A depth ceiling is a governance choice and belongs to policy (§11c); the model makes depth computable and refuses only cycles, which are unorderable rather than merely deep. |
| 5 | How does the dependency graph interact with the composite service definition model? | Provider model | ✅ Resolved — composition_visibility (opaque/transparent/selective); transparent/selective registers sub-resources as control-plane entities (DEP-016) |
| 6 | Can the model help detect a mis-characterized relationship — a `soft` whose absence always fails its dependent, or a `hard` that never mattered? Should an attempt carry a sync/async qualifier, and should further relationship types contextualize strength? | Expressiveness | 🔴 Open — the operator fixes the declaration; the model never repairs it at runtime. Candidates: derive drift between declared strength and observed behavior (ADR-048 style); qualify how an attempt executes — never a third strength. |

---

## 13. System Policies — Dependency Gaps

| Policy | Rule |
|--------|------|
| `DEP-013` | Dependency graphs are versioned as properties of their parent catalog item. New required dependency or removed dependency is a major (breaking) version bump. The dependency graph version used in an implementation is captured in assembly provenance. |
| `DEP-014` | The declared dependency graph is embedded in the Resource Type Specification. The resolved dependency graph is embedded in the Requested State assembly provenance (placement.yaml). No separate dependency graph entity is required. |
| `DEP-015` | **Every requested record names its root request.** `root_request_uuid` is the record_uuid of the requested record at the root of the order. A root names itself. A record the control plane expanded from a declared dependency (DEP-014) or a composition names the root's. It is the record form of §6.1's `dependency_graph.root_request_uuid`. Causation, not structure: `parent_composite_uuid` (CMP-007) is the other axis. Required on requested records; refused on intent, realized and discovered. Register row 079. |
| `DEP-018` | **A request one provider makes to another names the request that caused it — provenance, never authority.** When a provider's need crosses a provider boundary (PRV-012), its request is a requested record of its own. It sits in the provider's tenant, under its authority, with its own `root_request_uuid`. It carries `caused_by_request`, the consumer's requested record. Never walked for authority. The consumer's sovereignty and zone constraints arrive as placement requirements, re-evaluated under current policy. The runtime link back is DEP-017 `blocked_on`. The fulfilling provider gets the request's execution slice and placement requirements only: not the consumer's tenant, entity, request or reason (data-roles.md §3). |
| `DEP-016` | composite service definitions declare composition_visibility as opaque, transparent, or selective. Transparent and selective modes register sub-resources as control-plane entities subject to standard lifecycle management and drift detection. Opaque mode delegates sub-resource management entirely to the provider. |
| `DEP-017` | **A member that has not realized says WHY, and what it is waiting on.** The fulfillment conditions are a **closed** family on `status.conditions[].type`. `blocked_transient` is waiting on something expected to clear; it converges when it can, gated by the convergence window. `blocked_permanent` cannot be satisfied; it is refused immediately, window-independent. `refused` is the root: this member itself cannot be satisfied. `dependency_cancelled` means a dependency was cancelled out from under it. Closed because these carry PROPAGATION semantics — a dependent inherits its dependency's status transitively (transient → waits, permanent → refused, cancelled → dependency_cancelled) — so a fifth spelling is not a new condition but an unactionable member of this one. **`blocked_on` is required on every inherited condition** and names the IMMEDIATE blocker; the root is found by walking the chain, never by copying it down (DRV-001). `refused` is exempt — it IS the root, so there is nothing upstream to point at. **Not a lifecycle state:** these are overlays on a `lifecycle_state` that never leaves its five values, exactly as recovery and health are (data-model-core §3). **Not a refusal by the model:** a member blocked on a value that arrives one step later is EARLY, not wrong — refusing it would fail a request that was always going to succeed. Whether and when a transient block becomes permanent is the execution pipeline's call, over the convergence window; what the model owes is somewhere to record what is being waited on, so that call rests on evidence rather than a stopwatch. |

---

## 13a. Related Concepts

- **Resource Type Specification** — declares type-level dependencies for a Resource Type

- **Provider Catalog Item** — declares provider_specific additional dependencies

- **Request Payload Processor** — constructs the dependency graph during assembly

- **Policy Engine** — evaluates conditional dependencies, enforces dependency policies, governs failure handling

- **Intent Portability** — rehydration uses Intent State to allow replay with different providers

- **Field-Level Provenance** — dependency payload data is recorded with source Entity UUID

- **Resource Grouping** — rehydration can be scoped to groups and tenants

---

## 14. Composite Service Compensation (reference)

Compensation is declared per constituent as part of the composite definition — not discovered at runtime.
The declaration shape (`required_for_delivery: required|partial|optional`, `compensation_on_failure`,
`compensation_order`, `partial_delivery_policy`) and its semantics have **one home**:
[template-composition-model](template-composition-model.md) §2.4/§2.4a — compensation runs in reverse dependency
order, highest `compensation_order` first, governed by Recovery Policy (CMP-005). Runtime execution and
compensation-failure handling: [operational-models](../lifecycle/operational-models.md) §6.

