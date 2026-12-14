# UDLM Registry — Naming Conventions

How we name resource types, fields, outputs, files, and instances, so the registry stays consistent and
predictable. These conventions are normative for new definitions; existing entries are brought into line
as they are revised. Referenced by `SPEC-DESIGN-REQUIREMENTS.md` §5–6 (Identity & naming) and enforced in
part by the meta-schema patterns (`resource-type-spec.schema.json`).

Guiding rule: **name to an existing standard before inventing.** Where an industry standard already
names a thing, adopt its vocabulary by reference (`adopts[]`, see SPEC-DESIGN §22–23) and let our name
mirror the concept; only coin a UDLM name where no standard fits.

## 1. Class names — `Base[.Type[.Provider]]`

- **Shape:** one segment per tier (class-tiers.md `CLS-001`), every segment **PascalCase**:
  `Machine`, `Machine.VM`, `Machine.VM.OCPVirt`. `.` separates tiers and nothing else (`CLS-012`).
- **A Base name stands alone.** It is filed under usage groups (§2), so it never carries a group as
  a prefix: `StorageCluster`, never `Storage.StorageCluster`. Where a widely used standard spells the
  thing, that spelling wins (Redfish, Swordfish: `StoragePool`, `NetworkAdapter`).
- **Vendor and product names.** Never in a Base. At the Type tier only as a *dialect* the family
  spends its Type axis on (`CLS-004`: `KubernetesCluster.OpenShift`, `StorageCluster.Ceph`). At the
  Provider tier the name is the offering. A concrete technology that is merely how an instance is
  realized is the provider on the instance and an `adopts[]` entry, not a name.
- **Tiered namespace** (`docs/spec/governance/registry-governance.md` §2): Core classes are the
  vendor-neutral Bases and Types above; Verified-Community and Organization classes are Types or
  Provider Classes beneath a Core Base, never a parallel `Vendor.Type` namespace — the first
  segment is always a Base.
- **Singular nouns** for the thing itself (`MemoryModule`, not `MemoryModules`). Plurality lives in
  cardinality/relationships, not the name.
- **Acronyms:** keep well-known initialisms **uppercase** in a segment — `IPAddress`, `DNSZone`,
  `DHCPScope`, `BMC`, `UPS` (not `DnsZone`/`DhcpScope`).
- Enforced by the `resource_type` / `$id` patterns in the meta-schema and `tests/check_class_paths.py`.

## 2. Categories are usage groups

A category is a term of the usage-group taxonomy (`registry/taxonomies/usage-group.yaml`;
`docs/spec/foundations/class-tiers.md` §3). A class declares `filed_under: [...]` on
its Base — one or more terms, Unix hard-link semantics (`CLS-010`) — and lives on disk in one of
them (`CLS-013`). Adding a filing bumps nothing.

**Adding a category** is adding a term under the root: do it only when no existing term is a
reasonable home. A category is never a class: a grouping earns a Base only by the Base test
(`CLS-002`); `UPS` is a Base filed under `power` (ADR-075), `Hardware` is a group with no Base.

Resource vs Information: a **provisioned server is a Resource**; the **data it holds is Information**.
A directory *server* is a Resource class filed under `identity` and `services`; `Identity.Person`,
`Identity.ServiceAccount` and `IdentityGroup` are the Information data — don't conflate them.

## 2a. Provider capabilities and capability categories (ADR-PROV-002)

Three terms here are easy to collide; keep them distinct.

- **Provider capability** — what operation a provider exposes at the unified interface, as **(verb × domain)**:
  a closed-vocabulary verb (`realize_resources`, `serve_data`, `authenticate`, `federate`, `execute_workflows`)
  scoped to a **domain**: what the verb acts on, a Base or a broader area. Declared explicitly by the provider; organized by
  the governed **provider-capability taxonomy** (a `TaxonomyTerm` subtree under the `provider-capability` root,
  `registry/taxonomies/provider-capability.yaml`). This is **not** the Knowledge-family
  **`Capability [Knowledge]`** — that is the Knowledge family's *architecture-capability* sense ("what an architecture
  provides," `docs/spec/foundations/knowledge-family.md §4.1`), a **disjoint** `TaxonomyTerm` subtree under
  `architecture-capability`. One shared `TaxonomyTerm` **type**, two disjoint subtrees; parent chains never cross.
- **Capability category** — a **(verb × domain)** term in the provider-capability taxonomy (e.g.
  `realize_resources/Storage` = *storage-provisioning*). Its domain axis names what the verb acts on: a Base
  (`realize_resources/Machine`) or a broader area (`serve_data/Network`). The terms are listed in
  `registry/taxonomies/provider-capability.yaml`. **Non-exclusive**: a
  provider occupies every capability category its declared capabilities place it in (an IPAM appliance sits in
  both `realize_resources/Network` and `serve_data/Network`). Always write **"capability category"** — never bare
  "category," which means the §2 resource-type Category. Policy targets a capability category, a capability verb,
  or the data itself (`data_classification`/`data_role`) — replacing the old `provider type` match axis.
- **Not "role."** A provider's capability grouping is a **capability category**, never a "role" — `role`/`data_role`
  is the data-purpose axis (`execution | assembly | governance | audit | cost`, ADR-PROV-001).

## 3. Suite products = composites, not monolithic types

A product that bundles several capabilities is modeled as **realizing multiple types**, not one bespoke
type. Example: a directory product that bundles LDAP, Kerberos and DNS realizes `DirectoryService`
(RFC 4511/4512/4120) **+** `DNSZone` **+** a future `CertificateAuthority`. This keeps each type portable
and reusable and avoids a `<Product>.Everything` corner.

## 3a. Asset vs. allocation vs. instance — don't mint redundant types

Before adding a type, check whether the concept is already expressed by an existing mechanism:
- **An instance of a type** is an **entity** — stored as one record per lifecycle state (`registry/state-record.schema.json`, ruling 071) and read as an entity view (`registry/entity-view.schema.json`,
  `registry/examples/`) — `host-01` is an instance of `Machine.BareMetalHost`. Don't create a type to
  mean "an instance of X."
- **An allocation of a resource to a consumer** is the **Ownership/Allocation model**
  (`docs/spec/foundations/ownership-sharing-allocation.md`; `ownership_model`: `whole_allocation`,
  `allocation` or `shareable`) —
  not a new type. "Allocate a host to a tenant" = `whole_allocation` of `Machine.BareMetalHost`, not a
  separate `BareMetalInstance` type.
- **A new type** is warranted only for a genuinely distinct *kind of thing* with its own contract.

So `Machine.BareMetalHost` is the **asset**; "instance" and "allocation" are existing mechanisms over it.

## 3b. Alternative names (AKA / cross-walk for compatibility)

To translate to/from other ecosystems, a type carries its alternative names with provenance — the
`{alternative name, spec, spec version}` shape:
- **Names from a standard the type formally adopts** → set **`standard_name`** on that `adopts[]` entry
  (it already carries `standard` + `version` + `source` + `license`). E.g. `Machine.BareMetalHost`
  adopts Redfish (`standard_name: ComputerSystem`, v2024.4) and Metal3 (`standard_name: BareMetalHost`).
  This *is* the {name, standard, standard_version} cross-walk, co-located with provenance — no duplication.
- **Names NOT tied to an adopted standard** (vendor/colloquial AKAs) → the top-level **`aliases[]`**
  (`{name, standard?, standard_version?, note?}`), e.g. AWS "Dedicated Host", OpenStack "Ironic node".

(The Knowledge-family **`Alias`** entity is a different tool — *taxonomy-term* normalization
"avoid → use instead", `docs/spec/foundations/knowledge-family.md` §4.3 — not type cross-walks.)

## 4. Field, output, and enum names — casing (data model)

This section governs the **casing of the data model itself** (the keys in a resource definition). The
*runtime* concerns (how the API / event bus serialize it, Go/Python mapping, CloudEvents envelope,
broker routing) are the **control plane's**; the example implementation records them in **DCM ADR-018
(wire serialization and event conventions)**. The control plane follows the same casing for the reason
below, so there is no translation seam.

**Decision: `snake_case` keys.** UDLM is a **canonical data model meant to be consumed natively** by
every component (the "consume UDLM natively or it isn't universal" rule). Native consumption means the
model **is** the wire form — there is no separate "API casing" to translate to. The control plane's API is the consumer
with a hard external constraint: it conforms to **AEP** (`aep.dev`, the API-design standard this project
adopts in DR-AEP-001, enforced by the `aep-dev/aep-openapi-linter`), and AEP's prescribed fields
are snake_case (`page_size`, `*_time`). Native-universal consumption **+** AEP-bound API therefore jointly
force one casing — **snake_case** — across UDLM and the control plane. (camelCase would re-introduce the very
translation layer native consumption exists to eliminate.) snake_case is also native to UDLM's actual stack: Python (providers, tooling), SQL stores,
protobuf/gRPC, and AEP itself; fully supported via tags in Go; only K8s/CRDs prefer camelCase, reached by
an **export adapter** at that domain boundary (not native consumption).

- **Field & output keys → `snake_case`** (`memory_size`, `block_storage_class`, `resource_id`). Reuse the
  canonical `common-elements.md` shapes (Quantity, ComputeResources, Identity, lifecycle_state,
  cidr/ip_family, Reference, Condition) — SPEC-DESIGN §24.
- **Don't use `camelCase` or `PascalCase` keys** (would diverge from the canonical/AEP casing) or
  **`kebab-case` keys** (forces `data['a-b']` bracket access).
- **Enum values → `snake_case`**, the same as keys (`read_write_once`, `at_most_once`, `fleet_manager`).
  One casing for every word UDLM mints, key or value (maintainer ruling 2026-10-22, row 103). A value
  copied verbatim from an adopted standard keeps that standard's casing (`NoSchedule`, `balance-rr`,
  `http/protobuf`); the element marks it with `x-standard: "<standard>:<where>"`, naming a standard the
  class adopts. `tests/check_type_standard.py` G9 refuses any other non-snake value in a class.
  The record schemas follow the same rule (row 134). A value that is not a word UDLM made up says
  why it keeps its spelling: `x-standard` when it is copied from a standard the adoption register
  lists; `x-value-form: name` when the values are names (`Resource`, `Intent`, a class name);
  `x-value-form: notation` when they are a notation (`0..n`). Gate: `tests/check_schema_enum_casing.py`.
- **Quantities** carry an explicit unit via the `Quantity` pattern; timestamps are RFC 3339.
- **Outputs** are `snake_case` typed keys naming the capability, not the implementation
  (`block_storage_class`, `connection_string`) — the cross-entity binding surface (E2).
- **Initialisms** are lowercased within a snake key (`pod_cidr`, `api_url`, `internal_dns`, `vlan_id`),
  never split into letters. (The PascalCase *Type segment* keeps uppercase initialisms — §1 — that is the
  type **name**, not a field key.)
- **`state` has two meanings, fixed by the document it is on.** On a state record it is the lifecycle
  position: `Intent`, `Requested`, `Realized` or `Discovered`. On a definition (a class element, a
  decision record, a composition record) it is how far the definition has got through review:
  `proposed`/`canonical` on an element, `proposed` through `deprecated` on a record (row 134). `record_type`, or
  the class element it sits in, always says which. The field keeps its name (maintainer ruling
  2026-10-22, row 104): renaming the review meaning would touch every class element for no gain a
  reader cannot already get from the document type.

**Event-type identifiers** (UDLM event-catalog names, e.g. `resource.discovered`, `entity.realized`) use
lowercase **dot notation** so brokers can wildcard-route — distinct from payload property keys. The
routing mechanics live in the control plane (DCM ADR-018).

### Carve-outs — keep foreign / idiomatic casing
- **Adopted vocabulary is referenced, not minted as a live key.** The live field name is always the
  native (snake_case) form (`serial_number`); the adopted standard's source name — any casing — is
  recorded as a **metadata value**, not a key: `adopts[].standard_name` (`"SerialNumber"`, Redfish),
  a field-level `x-standard` pointer, or `aliases[]`. Foreign casing (camelCase/PascalCase) may appear
  **only** as a metadata value, an enum/string value, or inside an explicitly-opaque extension/raw blob
  (e.g. `x-…`, discovered-raw) — **never** as a typed resource key. This keeps the
  AEP-bound wire uniformly snake_case (SPEC-DESIGN §22–23, §23a).
- **SQL / store identifiers stay `snake_case`** (`discovered_records`, `intent_records`) — same casing as
  the model, so the projection is identity.

## 5. File names

A served spec under `registry/generated/` is named after its class: the class name, lowercased and
dot-joined, with each PascalCase segment rendered **kebab-case**. Word boundaries hyphenate
(`machine.bare-metal-host.json`), and an acronym run merges with the word it abuts (`ipaddress.json`,
`automation.ospatch.json`, never `ip-address` / `os-patch`). The transform is `_standard_filename()` in
`registry/tools/generate_class_specs.py` (self-tested). Authored classes live under
`classes/<family>/…` by ADR-061's hierarchy (a Base is a directory with `_base.yaml`; a Type or Provider
Class is a leaf file until it gains children). JSON is the canonical interchange form; YAML is the
authoring form (VERSIONING.md §Serialization).

## 6. Instance handles & IDs

**Reserved characters (URF).** `@`, `?`, and `#` are reserved by the reference/filter URL
grammar (`docs/spec/contracts/identifier-scheme.md` §9, `URF-003`) and are illegal in handles
and name segments — this formalizes the existing charset; no current handle uses them.

- Instance / graph node ids: lowercase **kebab-case**, short and stable (`ocp-control01`, `ups-rack`).
- Type UUIDs are UUIDv4, immutable for the type's life; handles are mutable/rebindable
  (SPEC-DESIGN §5, `docs/spec/contracts/identifier-scheme.md`).

## 7. The standards each infrastructure type adopts

The infrastructure types, the usage group each is filed under, and the standard each adopts by reference.

| Type | Usage group | Adopts (by reference) | Notes |
|---|---|---|---|
| `NetworkInterface` | hardware, network | Redfish `NetworkAdapter`/`NetworkPort` | NIC: mac, speed |
| `Machine.BareMetalHost` | compute | Redfish `ComputerSystem` + Metal3 `BareMetalHost` | the physical **asset** (raw resource, §28); rollup of the hardware components (§26). An *allocation* to a consumer is the ownership model, not a separate type (§3a); a running *instance* is a realized entity. |
| `StorageCluster` | storage | SNIA Swordfish `StorageSystem` + Rook `CephCluster` (provider) | vendor-neutral; provider on instance; protocol outputs |
| `NetworkGateway` | network | K8s Gateway API (concept) / general L3 routing | routing/NAT/firewall edge |
| `DNSZone` | network | RFC 1035 / 1034 | authoritative zone; external-dns `DNSEndpoint` as k8s-native ref |
| `DHCPScope` | network | RFC 2131 (+ 8415) / ISC Kea subnet | address scope/range + reservations |
| `DirectoryService` | identity, services | RFC 4511/4512 (LDAP) + RFC 4120 (Kerberos) | the directory server; FreeIPA realizes this + DNSZone |
| `PowerFeed` | power, facility | Redfish DCIM `Circuit`/`PowerDistribution` + NUT (UPS) | power source; the graph root of a site |

The binding adoption verdicts are each type's `adopts[]` and `standards-adoption-register.md`; the design
input behind this table is `resource-type-data-sources.md`.

Authoring follows the registry process (`docs/spec/governance/registry-governance.md` §3, `CONTRIBUTING.md`):
each type validates against the meta-schema (`tools/validate.py`), ships ≥1 worked example and records
`adopts[]` provenance + license. It enters the registry at `status: active` once its review is
accepted. `developing` and `proposed` are review stages, not `status` values (`VERSIONING.md`).

## Extension model — augment, don't fork

Grounded in RFC 8345's augmentation discipline and its documented failure mode (≥92 modules
augmenting the base with inconsistent patterns — the inconsistency itself broke multi-layer
composability). Normative rules:

1. **Never add vendor/org fields to a Core Base.** Vendor and organization specifics live at
   the extension surface only: a Type or Provider Class beneath the Core Base (§1 — never a parallel
   `Vendor.Type` namespace) (SPEC-DESIGN §17/§24).
2. **Extensions are additive against the base** — a Type or Provider Class layers new properties and
   non-topological references onto its parent; it does not redefine or remove the parent's
   semantics (the RFC 8345 "augmentations in a new module" pattern).
3. **A recurring need is a base revision, not N vendor forks.** When the same extension appears
   across ≥2 independent vendors/orgs, the remedy is a backward-compatible MINOR on the Base (the
   IETF response to augmentation fragmentation), promoted through registry governance §3.
4. **The formal `extends` mechanism** is **RESOLVED** — Provider-Class `SharedDataElement`s
   (ADR-038). A provider extends an instance **additively** at its Provider Class,
   never by modifying the closed base spec. **No-override is structural**: the base type-spec is
   `additionalProperties: false`, and an element may not shadow a base field. Any provider_specific
   data **computes a portability degradation** (`portability_breaking: true`, classification
   narrowed, the elements + bound provider recorded) that **MUST be surfaced to the consumer** —
   silent non-portability is prohibited. A new Type Class beneath the Base remains the path
   for a genuinely *new* kind of thing; a recurrence across ≥2 providers promotes to a base MINOR (rule 3). See
   `docs/research/minimal-custom-surface-and-graph-resilience.md` (why a minimal custom surface keeps the graph resilient).
