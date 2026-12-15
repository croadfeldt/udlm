# UDLM Common Elements — canonical shared shapes & the consistency sweep

**Status:** Normative for §8 (timestamps and notes) and §9 (the relation rules REL-001 to REL-004). The
rest is the prose companion to `common-elements.schema.json`, referenced by SPEC-DESIGN-REQUIREMENTS §24–25.
**Purpose:** Recurring concepts (CPU/memory, capacity, CIDR, references, quantities, time, status) get
**one** canonical shape, reused across resource types so element names/units/structure stay consistent.
A type that needs a shared concept references the canonical shape here rather than inventing its own.

## 1. Conventions (the rules, restated)

- **Field names:** `snake_case` (canonical data model + AEP-conformant; `guest_os`, `cluster_ref`, `ip_address`, `api_url`) — naming-conventions.md §4.
- **Class names:** `Base[.Type[.Provider]]`, vendor-neutral (SPEC-DESIGN-REQUIREMENTS §6; naming-conventions.md §1).
- **Quantities:** an explicit unit in the value, never a bare number whose unit is implied by the field
  name (so memory is `"16GB"`, not `memoryGib: 16`). One `Quantity` pattern, registry-wide.
- **Time:** RFC 3339 / ISO 8601 strings.
- **Enums:** the canonical token set (below) — no per-type synonyms.

## 2. Canonical common elements

> **Machine source:** these shapes are defined as JSON-Schema `$defs` in
> [`registry/common-elements.schema.json`](common-elements.schema.json) — the normative, referenceable
> version. A type `$ref`s a shape (`common-elements.schema.json#/$defs/<Name>`) rather than reinventing
> it; this section is the prose companion (the §3 normalization plan's step 1 is now done).

### 2.1 `Quantity`
A magnitude + explicit unit as one string. Pattern `^[0-9]+(\.[0-9]+)?(m|[KMGTPE]i?B?)?$` — the
Kubernetes `resource.Quantity` form: decimal SI (`K/M/G/T/P/E`), binary (`Ki/Mi/Gi/Ti/Pi/Ei`), optional
trailing `B` (`MB`/`GiB`), or milli (`m`). Covers every existing type's memory/storage/capacity usage.
Use for memory, storage, bandwidth, power (`"650W"`), etc.

### 2.2 `ComputeResources`  *(the keystone; how each class declares it is in §3)*
```json
{ "instance_size": "medium",          // OR provider-neutral size class (see below)
  "cpu":    { "count": 8 },
  "memory": { "size": "32GB" } }      // Quantity
```
`KubernetesNodePool` uses it by `$ref` (`node_resources`); `Machine` and `Database` state the same
shape inline (§3). `vcpu`/`cores`/`memory_gib` are **non-canonical synonyms** — normalize to
`cpu.count` + `memory.size`.

**`instance_size` — sizing by class (shared vocabulary, provider-mapped).** Any resource type that sizes
compute MAY carry an `instance_size` string — a **provider-neutral size class** (e.g. `small|medium|large|xlarge`,
an ordinal scale) — *in place of, or alongside,* explicit `cpu`/`memory`. Two halves, and the split is the
point:
- **UDLM owns the conformity.** `instance_size` is a **shared, comparable vocabulary**: `medium` must mean
  something *comparable* across adjacent compatible providers — the classes are ordinally ordered (a portable
  "roughly this big"), so consumer intent is portable and a workload can move between compatible providers
  without re-sizing. This is UDLM providing *conformity between providers*, not a free string.
- **The provider owns the concrete mapping.** *How* `medium` resolves to cores/RAM, or to a `db.r5.large`, is
  the **provider's** to define at naturalization (DCM ADR-023) — UDLM does not fix the resource math.

So UDLM carries the comparable *shape* (the class vocabulary + its ordering); the provider fills the concrete
*definition*. This lets a type ship sized-by-class (the common shape for managed databases, VMs, node pools)
portably, without UDLM prescribing a fixed resource math.

### 2.3 `StorageCapacity` / disk
```json
{ "size": "200GB", "storage_class": "ceph-rbd" }   // size is a Quantity
```

### 2.4 Network
- `cidr`: a CIDR string (`"192.0.2.0/24"`).
- `disk` (`common-elements.schema.json#/$defs/disk`): one disk as portable intent — `name`, `size`, optional `storage_tier` and `role`. Declared once; Machine `disks` and KubernetesNodePool `node_disks` are lists of it (rows 112, 117).
- `ip_family`: enum `{ ipv4, ipv6 }`, the one family of an address, pool, subnet or DHCP scope. `ip_families`: enum `{ ipv4, ipv6, dual }`, for a thing that may carry both, such as a gateway (row 102).
- `ip_address` (`common-elements.schema.json#/$defs/ip_address`): one IPv4 or IPv6 address as a string.
- `mac_address` (`common-elements.schema.json#/$defs/mac_address`): one 48-bit MAC address as a string: six colon-separated pairs or twelve bare hex digits, in any case. Hyphens and dots are refused. A provider reports the form it read. Comparison and natural keys use the canonical form, lowercase with colons (RHY-009).

### 2.5 `Reference`
A typed cross-entity pointer to another **resource**, written as a **URF reference**
(`docs/spec/contracts/identifier-scheme.md` §9): `[//authority/]path[@pin]`, resolving to exactly
one target — more than one match refuses `ambiguous` rather than narrowing silently.

Authored by handle (`cexample/orders-db`; the **AEP-124 resource association** pattern, see the
standards register), resolved to the uuid form (`uuid/<v4>`) at reserve. Both ends are the same
grammar, and resolution tolerates a not-yet-existing target: the resource stays `Requested` until it
resolves (claim-before-define). The uuid is the target's frozen **identity** (ADR-051); a consumer needing
revision exactness pins with `@version` or `@sha256:<hex>` — ADR-051's grammar, carried verbatim as
the URL's pin axis. A federated target carries its authority (`//state.mn/estate/…`, ADR-038 §10),
and a type constraint rides as a query term (`?resource_type==Machine.VM`).

The class a `Reference` points at is declared where the reference is held, not only in prose: a schema
node that carries the `Reference` `$ref` states the target as `target` — a class or family name
(`Machine` covers `Machine.VM`). The declaration is data, so a gate can prove a walk step that follows
the reference against the class it names (service-dependencies §6.5).

```yaml
definition_ref: cexample/automation/nightly-backup-playbook      # authored by handle
targets:
  - cexample/orders-db?resource_type==Database              # with a type constraint
  - cexample/hosts/host-01@1.2.0                                   # version-pinned
resolved_ref:  uuid/4c1f8e2a-9b3d-4a67-8c2e-d51f097b3a44@sha256:…   # after reserve
```

Distinct from a `data_reference` (`registry/data-reference.schema.json`), which points at immutable
reference-data.

### 2.6 `Condition` (status)  *(adopt OSAC/K8s vocabulary)*
```json
{ "type": "Ready", "status": "True|False|Unknown",
  "last_transition_time": "<rfc3339>", "reason": "...", "message": "..." }
```
`status[].conditions[]` is the canonical realized/discovered signal across all types
(see `registry/resource-type-data-sources.md` §3 — adopt the OSAC envelope).

### 2.7 `Timestamp`
RFC 3339 string. A state record's own instant is `at`; a condition carries `last_transition_time`.

## 3. Consistency sweep — current registry

How the classes express the shared compute shape today:

| Class | compute sizing | naming notes |
|---|---|---|
| `Machine` (and `Machine.VM`, `Machine.BareMetalHost`) | `cpu.count` + `memory.size` (Quantity) + `disks[]` | the canonical names, declared as elements |
| `KubernetesNodePool` | `node_resources` — `$defs/ComputeResources` per pool record (the cluster carries no pools — ruling 072) | uses the shared shape by `$ref` |
| `Database` | `resources` — an object in the shared compute shape, declared inline | the canonical names, not a `$ref` |
| `IPAddress` | — | `ip_family`, the canonical name |

**Findings:** compute sizing uses the canonical names everywhere; `Machine` and `Database` declare the
shape inline rather than by `$ref`. Outputs are consistently `snake_case` (`ip_address`/`api_url`/
`console_url`/`connection_string`).

**Normalization plan (additive, MINOR bumps; no breaking renames until a MAJOR):**
1. Define `ComputeResources` + `Quantity` + `ip_family` here (this doc) and as `$defs` the type specs `$ref`. **Quantity is done** (row 097): `common-elements.schema.json#/$defs/quantity` for every size and `#/$defs/cpu_quantity` for every CPU request; no class declares a size pattern of its own, except an offer that narrows one (Template.Application.AcmeThreeTier). **UUIDs are done** (row 098): every uuid field `$ref`s `#/$defs/uuid_v4` or `#/$defs/uuid_v7`, by the version rule in identifier-scheme §2.1.
2. New types use the canonical shapes from day one.
3. A class that declares a shared shape inline moves to the `$ref` at its next MINOR.

## 4. New types — apply the sweep up front

The infrastructure types in `resource-type-data-sources.md` MUST use these canonical elements:
`Machine.BareMetalHost` discovered inventory → `ComputeResources` + `Quantity` (RAM) + `StorageCapacity`
(disks); `StorageCluster` capacity → `Quantity`; `AddressService`/`NetworkGateway` → `cidr`/`ip_family`;
every type's status → `Condition[]`. Vendor-exclusive elements (BMC-specific extensions, vendor SNMP MIBs)
stay out of the portable spec (SPEC-DESIGN-REQUIREMENTS §17) and live only in the extension surface.

## 5. Component granularity — data element *and* entity (both)

A physical component — a RAM DIMM, a disk, a NIC, a GPU, a CPU — can be modeled two ways, and UDLM
supports **both at once** (SPEC-DESIGN-REQUIREMENTS §26):

- **Data element (always present).** The containing resource carries the **rollup** (`memory.size:
  "64GB"`, `cpu.count: 16`) and MAY carry a structured inline inventory (`memory.modules[]`, `disks[]`).
  A consumer that only needs totals reads these; the **portable contract never requires** the component
  breakout.
- **First-class entity (optional).** A component Base `contained_by` the parent, filed under the
  `hardware` usage group (row 084): `NetworkInterface` and `BMC`, which the control plane configures,
  and the inventory Bases `Processor`, `GPU` and `StorageDevice`, which are observe-only
  (SPEC-DESIGN-REQUIREMENTS §38). Memory has no component Base; its capacity is a rollup attribute of the
  host. Whether component entities exist is governed by **`composition_visibility`**
  (`opaque|transparent|selective`, `docs/spec/foundations/service-dependencies.md` §11d): `opaque` →
  rollup only; `transparent` → every component an entity; `selective` → the org picks which.

**The relationship (the keystone):** where a component *is* an entity, it is `contained_by` the
parent and reconciles against the parent's rollup. A host's `nics[]` rollup and its `NetworkInterface`
entities describe the same interfaces; its `cpu` rollup and its `Processor` records describe the same
sockets. A mismatch is **drift**, surfaced with provenance, never silently reconciled away. This is the
same `transparent` composition that registers sub-resources as control-plane entities
(service-dependencies §11d), applied below the device boundary. The rollup is never re-derived from the
parts: it is the parent's own attribute (`memory.size: "64GB"`, `cpu.count: 16`), and the parts, where
modeled, are what it is checked against.

**Why the rollup is always present** — it lets a homelab and an enterprise alike declare a host with
just its aggregate capacity, which is all placement needs. The rollup matches the adopted standards:
Redfish exposes `ComputerSystem.MemorySummary.TotalSystemMemoryGiB` and Metal3
`status.hardware.ramMebibytes`.

### 5a. Identity — distinguishing instances of the same type (SPEC-DESIGN-REQUIREMENTS §27)

Two identical 32 GB DIMMs, eight same-model drives — all the same type, size, often the same use. To
keep them individually addressable, every component (whether a component entity or an inline
`modules[]`/`disks[]` element) carries the canonical **`Identity`** block, defined once as
`common-elements.schema.json#/$defs/identity` (row 102). A class `$ref`s it and declares its own extra
discriminators beside it, such as `wwn` on a drive or `mac_address` on an interface:

```yaml
Identity:
  location:      "P1-DIMMA1"        # physical position WITHIN the parent — unique there, stable across
                                    # reboots (DIMM slot, drive bay "Bay 7", PCIe slot). Primary key.
  serial_number:  "S3F2NX0M..."      # globally unique hardware serial — survives a move to another parent
  asset_tag:     "RF-DIMM-0042"     # OPTIONAL org-assigned asset tag
  manufacturer:  "<vendor>"         # who made it
  model:         "M393A4K40DB3-CWE" # type identity (part number) — equal across identical units
  role:          "system"           # OPTIONAL semantic usage — distinguishes same-model by PURPOSE
                                    # (drive: boot|data|ceph-osd|cache; memory: system|persistent)
```

`wwn` is not part of the block: a class that needs it, such as `StorageDevice`, declares it beside the `$ref`.

**Discriminator precedence:** `location` (always unique within a parent) → `serial_number`/`wwn`
(globally unique, identity-follows-the-part) → `role`/`usage` (semantic). The component **entity's own
UUID** is its UDLM identity; the `Identity` block is what **binds that UUID to one physical instance** and
survives reseat (same serial, new slot) or repurpose (same serial, new role). This makes both "**same
type, different unit**" (two 32 GB DIMMs → distinct `location`/`serial_number`) and "**same use,
different serial**" (two `ceph-osd` drives → same `role`, distinct `serial_number`/`wwn`) first-class.
Adopts Redfish (`Memory.SerialNumber`+`DeviceLocator`, `Drive.SerialNumber`+`WWN`+`PhysicalLocation`)
and Metal3 (`storage[].{name,serial_number,wwn,model}`, `nics[].mac`) — vocabulary by reference.

## 6. Raw resources — available, allocated, retired (SPEC-DESIGN-REQUIREMENTS §28)

A resource that exists physically but is not yet allocated (a racked-but-unassigned server, a spare
drive, a brownfield import) is **raw**: tracked with Discovered records and **no Intent**. Where it sits
is read from its state records, never stored as a field (row 113; the element `allocation_state` is gone):

| It is | When |
|---|---|
| available | it has Discovered records and no Intent record |
| allocated | an Intent has been **adopted** onto it (it entered the managed lifecycle, UUID preserved) |
| retired | it is Decommissioned, kept for history |

Metal3's `BareMetalHost.status.provisioning.state` (`available` is its inspected-but-unprovisioned
state) lands on the same reading. See `docs/spec/foundations/four-states.md` §2.4 (raw /
discovered-first entry) and SPEC-DESIGN-REQUIREMENTS §28 (ingest-raw-then-adopt, UUID-preserving).

## 7. `device_class` — device implementation (hardware device classes)

A hardware component Base is the **device/component layer** and may be physical, virtualized, passed
through to a guest, a slice carved from a physical parent, or a composite built from several interfaces.
The canonical `device_class` discriminator (with `partition_mechanism`, `aggregation`/`bridge`, and a
`parent_device` **or** `lower_layer` reference) keeps all of these expressible in the **same** component
Bases (`NetworkInterface`, `Processor`, `GPU`, `StorageDevice`). So the whole device tree is traversable:
physical → slices, and physical → aggregate → bridge → sub-interface.

```yaml
device_class: physical          # physical | virtual | passthrough | partition | aggregate | bridge
partition_mechanism: sr_iov     # OPTIONAL; only when device_class=partition: sr_iov | mediated | mig |
                               # vlan | macvlan | …  (the slicing mechanism; extensible)
# parent_device: a `references` relationship to the ONE parent component entity (1→N) —
#   REQUIRED when device_class ∈ {passthrough, partition}.
# lower_layer:   a `references` relationship to the MANY member component entities (N→1) —
#   REQUIRED when device_class ∈ {aggregate, bridge}. RFC 8343 lower-layer-if.
```

| device_class | meaning | example | member edge |
|---|---|---|---|
| `physical` | a whole dedicated device | a real DIMM / GPU / NIC PF / disk | — |
| `virtual` | fully synthetic, no hardware parent | virtio disk, emulated NIC, veth pair | — |
| `passthrough` | a whole physical device assigned to a guest | VFIO whole-GPU / whole-NIC | `parent_device` → the physical device |
| `partition` | a **slice of one** physical parent (1→N) | **SR-IOV VF, vGPU/MIG, VLAN/macvlan sub-interface** | `parent_device` → the physical parent |
| `aggregate` | a **composite of many** interfaces (N→1) | **bond / LACP LAG** (802.1AX) | `lower_layer` → the member NICs |
| `bridge` | a **software L2 bridge over many** ports (N→1) | **Linux bridge / OVS bridge** (802.1Q) | `lower_layer` → the bridged ports |

The device-partition mechanism, worked on interfaces: an **SR-IOV VF / vETH** =
`NetworkInterface` `device_class: partition`, `partition_mechanism: sr_iov` (or `vlan`/`macvlan`),
`parent_device` → the physical NIC. A **bond** = `NetworkInterface` `device_class: aggregate`,
`aggregation.mode: 802.3ad`, `lower_layer` → its member NICs; a **bridge** =
`NetworkInterface` `device_class: bridge`, `lower_layer` → the bond (or NICs) it bridges. The
host L2 stack is thus one chain: `eno1`+`eno2` (physical) → `bond0` (aggregate) → `br0` (bridge) →
tenant sub-interfaces (partition). `parent_device` (1→N) and `lower_layer` (N→1) are the two
**methods that relate a derived interface to its foundational components**. A vGPU/MIG slice is the
same shape on `GPU` (`device_class: partition`, `partition_mechanism: mig`). Both edges are
self-referential `references` relationships (a device → a device of the same class); the §27 `Identity` block still
distinguishes instances (a VF/vGPU keyed by `location`/index even with no hardware serial). Grounded in
SR-IOV, the Linux mdev/vGPU + NVIDIA MIG frameworks, IEEE 802.1AX (aggregation), IEEE 802.1Q (bridging),
and RFC 8343 interface stacking; mirrors Redfish `NetworkAdapter`→`NetworkDeviceFunction` /
`PCIeDevice`→`PCIeFunction`. `device_class` is a UDLM-defined cross-cutting classifier (no single
standard owns it).

### 7a. `connects_to` — physical adjacency (the third traversal method)

§7's `parent_device` (composition **down**, 1→N) and `lower_layer` (composition **up**, N→1) relate an
interface to its foundational components *within* one device. **`connects_to`** (§9) is the cross-device
edge: a physical interface's link to its **peer termination point** — host NIC ↔ switch port, switch ↔
switch uplink. A self-referential `references` relationship (`NetworkInterface →
NetworkInterface`, 0..1 per physical port), symmetric, declared once from either end.

```yaml
# host side                              # switch side
- id: host01-eno2                        - id: sw-leaf01-port14
  type: NetworkInterface          type: NetworkInterface
  contained_by: host01                     contained_by: sw-leaf01           # a NetworkSwitch
  connects_to: sw-leaf01-port14           attrs: { identity: { location: "Port 14" } }
```

Together the three make the estate graph traversable end-to-end from ANY resource:
`IP → bridge → (lower_layer) bond → (lower_layer) NIC → (connects_to) switch port → (contained_by)
switch → (depends_on) power feed` — and the reverse walk answers "what goes dark if this feed drops."

**Discovery & drift:** grounded in **IEEE 802.1AB (LLDP)**. The Chassis ID + Port ID TLVs name the peer,
so `connects_to` enters as **Discovered** state from an LLDP probe (`lldpcli show neighbors`). A mismatch
between declared cabling and the observed neighbor is **drift** (OBS-001), never silently merged.
**RFC 8345** (ietf-network-topology) models the same thing as a first-class *link* between two
*termination-points*. UDLM keeps it as a reference for minimal surface area; promote to a link entity
only if links ever need their own attributes (cable id, patch panel, medium).

## 8. Timestamps, notes, and audit-grade recording (normative)

Provenance is only actionable if its times and notes are. These rules apply to **every** time
field and note in the registry (type specs) and in instance records (state records and the entity view), and are
enforced by pattern in both schemas.

### 8.1 Timestamps

- **Format:** RFC 3339 (the internet profile of ISO 8601), **normalized to UTC** with the `Z`
  designator, seconds precision minimum: `2026-07-05T21:18:04Z`. Local offsets, date-only
  values, and zone-less times are non-conformant — the schemas reject them.
- **Source of time (`time_source`):** a timestamp without clock attribution is a claim, not
  evidence. State snapshots carry `time_source` naming the producing clock — host + sync
  discipline (e.g. `host01 chrony, stratum 2, NTP-traceable upstream`) — or, for a backfilled
  instant, the auditable carrier it came from (e.g. `git commit <sha> committer clock,
  NTP-synced workstation`).
- **No fabricated precision:** never widen a calendar-precision claim into an invented instant.
  Backfill only from an auditable carrier (git commit instants, log lines, NTP-disciplined
  capture at probe time) and say so in `time_source`.
- **Alignment:** RFC 9562 v7 UUIDs (identifier-scheme §2.1, declared time-ordered fields only)
  draw on the same clock discipline; a v7 field and its record's timestamps must not come from
  different unsynchronized clocks.

### 8.2 Notes are auditable records

`metadata.notes` is **attributed, timestamped entries** (`{at, author, text}`), never an
anonymous mutable blob. `author` is a person, an agent+session, or a process uuid (a Process
Resource that writes a note cites itself — the provenance obligation for processes,
resource-service-entities.md §6.4, applies to notes too). Editing
history rides the store's carrier (git or the four-state store).

### 8.3 Field-level provenance is profile-implemented, never profile-optional

E4 field-level provenance and G3 (audit consumes the same record) hold in **every** profile —
foundations.md: a profile with minimal operational overhead implements the architecture; it does
not disable it. What a profile chooses is the **implementation**, from these three. Which posture
requires which is the UDLM Profile Set's to say (croadfeldt/udlm-profiles; register row 140), not
this document's.

| Implementation | What conforms |
|---|---|
| **Derivable-carrier provenance** | Records live in a git-carried store; field-level provenance entries are *materialized on demand* from the carrier's history by tooling, with the documented mapping — `source: {kind: actor, id: <commit author>}`, `timestamp` = committer instant normalized to UTC, previous value from the parent revision. The carrier must be able to produce a conforming `provenance` object for any record at any time; CI verifies derivability. |
| **Materialized provenance** | A `provenance` object written at assembly/implementation time (the control plane writes, UDLM carries). |
| **Materialized provenance with audit linkage** | Materialized provenance **plus** the tamper-evident audit chain linkage (`audit.log_head`, AUD-001/002). |

A store that can neither carry nor derive field-level provenance for its records does not
conform in any profile.

## 9. Relation vocabulary — named, standards-adopted edge semantics (normative)

Edges carry two tiers of meaning, and each tier has one authoritative field:

- **`edge_type`** (universal, closed: `depends_on` | `contained_by` | `binds_to` | `references`) — the
  **dependency-graph tier**. Generic enough to apply to every resource type, specific enough to
  act on: ordering, traversal, DEP rules, and lifecycle projections consume ONLY edge_type + requirement (`needs` | `wants` | `uses`, service-dependencies §4).
  Aligned with OASIS TOSCA root relationship types (`DependsOn`, `HostedOn`, `BindsTo`) and with
  ECMA-424 CycloneDX's minimal `dependsOn` graph.
- **`name`** (type layer) / **`relation`** (instance layer) — the **domain tier**. Each Resource
  Type declares its relationships with a machine-readable `name`; the type spec IS the relation
  registry for its instances (the RFC 8288 registered-vocabulary pattern, applied per type).
  Instance edges cite the declared name via `dependencies[].relation`.

| Rule | Statement |
|---|---|
| `REL-001` | An instance edge's `relation` MUST be a relationship `name` declared by the entity's pinned Resource Type. Undeclared relation strings are invalid. |
| `REL-002` | Relationship cardinalities declared by the type are enforceable on instances — a type-required relationship (cardinality `1..`) with no matching instance edge is a completeness failure. Conditional requirements (e.g. `lower_layer` required only for `device_class: aggregate\|bridge`) are enforced per the type's stated condition. Templates that share a `name` declare **one relation with alternative targets**: the cardinality is the relation's, counted across all of its targets, and the templates state the same `edge_type`, `cardinality` and `enforcement`. An instance edge counts toward the relation it names in `relation`; an edge that carries no `relation` (a discovered record's) counts toward the relation that declares its target's class. |
| `REL-003` | A relation **refines** its declared edge_type and MUST NOT alter the edge_type's ordering semantics (the TOSCA derivation rule). A consumer that does not understand a relation falls back to edge_type behavior — the dependency graph is always a strict projection of the data. |
| `REL-004` | Relation names are **adopted, not invented**: where a standard names the concept, the relationship declares it in `adopted_from` (and the type's `adopts[]` carries the source + license verdict). Invented names are permitted only where no standard names the concept, and follow naming-conventions. |

**Adopted relation names (current):** `lower_layer`, `parent_device` (RFC 8343
`lower-layer-if`; parent_device is a declared 1→N refinement) · `connects_to` (OASIS TOSCA
`ConnectsTo`) · `attaches_to` (OASIS TOSCA `AttachesTo`) · `supporting_node` (RFC 8345
`supporting-node`).

**Prior art considered** is recorded once, in `standards-adoption-register.md` § "Prior art": the
relation-vocabulary survey behind these adoptions and rejections.
