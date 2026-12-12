# Worked example — a VM, end to end, and the intermediary resources it surfaces

**What this settles:** a concrete trace of one VM request from intent to realized, naming **every** resource and relationship — so we can see which intermediary types the model actually needs. The headline: the **vNIC is not a new type** (`NetworkInterface` with `device_class: virtual`), and VLAN is a foundational **`VLAN`** shared reference (like `Location`), not an inline field. This grounds ADR-009 (fulfillment) and `foundational-resources.md` (selections) in a real flow.

## The request

A consumer submits a catalog item `vm-service` — `consumer_fields`: `location_ref`, `network_ref`,
`disk_size`, plus the portable VM surface. Their intent:

```yaml
catalog_ref: vm-service
location_ref: fac-rack3      # selects an existing Location
network_ref:  net-dmz        # selects an existing VirtualNetwork
disk_size:    100Gi

# The type surface — sizing is a oneOf: EITHER a provider-neutral class...
instance_size: medium        # ...OR explicit topology (cpu: {count: 4}, memory: {size: 8Gi})
guest_os: uuid/8a2b1c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d?reference_data_type==os_image
                             # a data reference to the provider's os_image entry (register row 012:
                             # shared reference data is referenced by uuid, never copied). A policy
                             # validates membership at request. An inline OS spec is the explicit
                             # portability_breaking escape.
firmware:
  type: uefi                 # legacy or uefi; uefi default
  secure_boot: true
  vtpm: true                 # Win11-class guests need all three
run_state:
  desired_state: running     # running|stopped|suspended (default running)
```

Intent carries **no** IP, vNIC, host, or volume — none exist yet. It carries **selections of foundational resources** (`fac-rack3`, `net-dmz`) and VM-owned knobs.

## The resources (intent → realized)

**Foundational (pre-existing, selected — `foundational-resources.md`):**

| handle | type | how it got here |
|---|---|---|
| `fac-rack3` | `Location` | platform data layer / facilities provider |
| `net-dmz` | `VirtualNetwork` (`forward_mode: bridge`) | platform layer / network provider; `references net-vlan-20` |
| `net-vlan-20` | `VLAN` (`encapsulation: vlan`, `segment_id: 20`) | network/fabric provider — the shared segment `net-dmz` and `br0@host-a` ride |
| `pool-fast` | `StoragePool` | storage provider |
| `host-a` | `Machine.BareMetalHost` (the hypervisor) | discovered; `contained_by fac-rack3` |
| `br0@host-a` | `NetworkInterface` `device_class: bridge`, vlan_membership→`net-vlan-20` (tagged) | the host bridge carrying the DMZ VLAN (the OVN-localnet path) |

**Created by implementation (provider-reported, ADR-009 / provider-contract §1b):**

| handle | type | key relationships |
|---|---|---|
| `vm-app` | `Machine.VM` | `contained_by host-a` · `references fac-rack3` (placement) · `network_attachment net-dmz` (`depends_on`) · `disk vol-app` (`depends_on`) |
| `vnic-app-eth0` | **`NetworkInterface` `device_class: virtual`**, vlan_membership→`net-vlan-20` | `contained_by vm-app` · `parent_device br0@host-a` (rides the host bridge); its network is the one the VM attaches to |
| `ip-app` (192.0.2.55) | `IPAddress` | `attaches_to vnic-app-eth0` — allocated by the network/IPAM provider |
| `vol-app` (100Gi) | `Volume` | `pool pool-fast` (`contained_by`); `disk_entry: root` names which of the VM's disks it is |

That is the **entire** graph for one VM: 6 foundational + 4 realized resources, and 8 typed edges on the realized four. Every one resolves to an existing resource type.

**Realized outputs (the E2 binding surface).** At Realized, `vm-app` publishes its typed outputs:

```yaml
outputs:
  ip_addresses: ["192.0.2.55"]     # what an LB backend pool or DNS record binds to
  primary_ip: "192.0.2.55"
  hostname: "vm-app.dmz.example"
  mac_addresses: ["52:54:00:ab:12:34"]
  provider_handle: "vm-app-9f3c"    # opaque provider-native id — correlation only
  observed_run_state: running
```

A downstream consumer binds by contract, never by string-splicing: a `binds_to` edge with
`target_field: ip_addresses` is validated against this declaration (data-model-core [D8.3]) — the
composite examples' "app-server IPs feed the LB pool" flow is exactly this edge.

## The fulfillment modes at play (ADR-009)

- **placement** (`fac-rack3`) — **consumer** selection of a foundational resource; DCM checks eligibility by policy.
- **network attachment** (`net-dmz`) — **consumer** selection; the **vNIC + IP** are then **platform/provider** fulfilled: `allocation: dhcp` on the `IPAddress` → the network provider allocates `ip-app` and reports it back (realized relationship, provider-authoritative).
- **disk** — **platform** fulfilled: DCM provisions `vol-app` from `pool-fast` from `disk_size`.

## How it's realized — two-phase (ADR-011)

Provisioning this graph is **reserve → barrier → commit**, not a single pass. In the **reserve phase** the control plane (DCM here) validates and *holds* every target with **no side effects**: the host placement (`host-a`), the IP on `net-vlan-20`'s segment, the volume from `pool-fast`. Each returns its realize-time facts (the reserved segment, the reserved address) and a **TTL'd hold**. The IP's criteria are just the **target segment** (`net-dmz` → `net-vlan-20`), a shared reference — never the vNIC or MAC. Reservations feed each other and reconcile to a fixed point (a bounded, multi-round negotiation; a slow provider whose hold expires is named by `reservation.expired`). Only once **every** hold is valid and all applicable policy is green (the **commit barrier**) does DCM **commit** — the providers build, write realized state, and report the relationships below. Nothing is half-built: an abort, TTL expiry (implied release), or reconcile stalemate releases holds, never tears down.

## The intermediary types — what we actually need

1. **vNIC — already covered, do NOT add a `VirtualInterface` class.** A virtual NIC is `NetworkInterface` with `device_class: virtual` (the enum already has `physical | virtual | passthrough | bridge | aggregate | partition`). It carries `vlan_memberships` and stacks on the host bridge via `parent_device` — exactly the physical/bond/bridge/virtual stack the estate already models. Adding a parallel `Hardware.VirtualInterface` would duplicate it (minimal-surface: reject).

2. **VLAN — a foundational reference, like `Location` (settled).** A VLAN/segment is **not** an inline field; it is a first-class **`VLAN`** foundational resource, owned/advertised by a network/fabric provider (or a platform data layer) and **selected by reference** — a shared reference serving the information/operational layer. `net-dmz` (VirtualNetwork) `references net-vlan-20` (`VLAN`, `encapsulation: vlan`, `segment_id: 20`); the vNIC rides that segment via the network it attaches to. One source of truth for the segment, referenced by every resource on it — so blast-radius and dependency reasoning traverse it. (A provider may offer a `NetworkInterface` variant; the org ratifies which — base guidance, not a mandate.)

3. **Everything else exists** — VM, Location, VirtualNetwork, IPAddress, Volume, Pool, BareMetalHost, and the bridge/virtual NetworkInterface stack.

## The full lifecycle — where the rest of the shared references surface

Provisioning shows the storage/network/placement roots. The **operational lifecycle** is where the others appear — identity, DNS, credentials, time, telemetry, backup — each a shared reference with an owner. Walking all six phases roots them out:

| Phase | What happens | Shared references it introduces (owner) |
|---|---|---|
| **1. Provision** (`new_request`) | select foundational roots, provider allocates the rest | `Location` (facilities), `VLAN`/`VirtualNetwork` (network), `IPAddress` (IPAM), `StoragePool`→`Volume` (storage), `Machine.BareMetalHost` (compute/hypervisor) |
| **2. Operate** (running) | the VM serves; steady-state dependencies bind | `DirectoryService` realm — identity/auth (identity provider, scope-derived from `tenant_uuid`); **`DNSZone`** record — name→IP (DNS provider); `CredentialRef` — secrets (credential/secrets provider); **time-sync** capability (ADR-005, provider-attested); **observability sink** — logs/metrics (observability provider); `PowerFeed` via the host (facilities — the fault-domain anchor) |
| **3. Modify** (`modification`) | add a NIC / resize / re-home | new `VirtualNetwork`+`IPAddress` refs; new `Volume` from the same `StoragePool`; the provider re-reports the changed realized relationships |
| **4. Drift** (`drift_detection`) | discovered ≠ realized (an out-of-band IP change, a moved disk) | reconciles the VM's references against the **same shared resources** — the roots are the truth the drift is measured against |
| **5. Rehydrate** (`rehydration_*`) | **replay the original intent** + migrate data per dependency | rehydration-from-intent **re-requests the captured intent** (rebuilds the resources + relationships, `uuid` preserved) **and activates the DR / data-migration process for each target resource** to bring its data across — not backup-restore-only. `IPAddress`/host/vNIC **remapped** (soft refs); `Location`/`VLAN`/`VirtualNetwork` **re-selected** (may differ in provider-portable mode); **`DNSZone` record remapped to the new IP**; each dependency's data migrated by its owning provider's DR path (the model must not restrict this to a single mechanism) |
| **6. Decommission** (`decommission`) | teardown in reverse dependency order | **the shared roots are NOT torn down** — `Location`, `VLAN`, `Pool`, realm, DNS zone are shared and survive; only the VM's *references* release (IP back to IPAM, volume detached — data retained per policy, DNS record withdrawn). This is the proof the model is right: killing the VM releases references, it does not delete the shared resources others depend on. |

## Shared resources & likely owners (the catalog this roots out)

Every shared/foundational resource a VM touches across its whole life, and who owns it — the reference-and-owner map to build against:

| Shared resource | Type | VM references it as | Likely owner (provider) | Foundational? |
|---|---|---|---|---|
| Location | `Location` | placement (`references`) | facilities / DC | ✔ |
| VLAN / segment id | `VLAN` | segment (`references`, via the network) | network / fabric | ✔ |
| Virtual network | `VirtualNetwork` | attachment (`references`) | network | ✔ |
| IP address | `IPAddress` | `depends_on` (static, dhcp, link_layer or random) | IPAM | ✔ |
| DNS record/zone | `DNSZone` | name→IP (operate; remap on rehydrate) | DNS | ✔ |
| Storage pool | `StoragePool` / `StorageCluster` | volume source | storage | ✔ |
| Volume | `Volume` | disk: the VM declares `disk` (`depends_on`, the ordering edge); the volume's `disk_entry` field says which named disk it is | storage | — (consumable) |
| Hypervisor host | `Machine.BareMetalHost` | `contained_by` (placement result) | compute / hypervisor (libvirt, KubeVirt) | ✔ |
| Realm / identity | `DirectoryService` | auth (scope-derived from `tenant_uuid`) | identity (a directory service) | ✔ |
| Secret | `CredentialRef` | `references` (never inline) | credential / secrets | ✔ |
| Power feed | `PowerFeed` | through its host, which `depends_on` each feed (fault domain) | facilities | ✔ |
| Time sync | (ADR-005 capability) | clock discipline | provider-attested per profile | — (capability) |
| Telemetry sink | observability provider surface | logs/metrics | observability | ✔ |
| Backup / DR target | `Volume` (`replica_of`) and `VolumeSnapshot` | data replication (rehydrate) | backup / DR | ✔ |

**What this tells us:** the roots are all typed (`Location`, `VLAN`, `VirtualNetwork`, `IPAddress`, `DNSZone`, `StoragePool`, `DirectoryService`, `CredentialRef`, `PowerFeed`, `Machine.BareMetalHost`). The gaps are **capacity/inventory advertisement** on their owning providers (every ✔ owner must advertise what it offers so placement can select) and **quota** on consumption. No new resource *types* fall out of the full lifecycle — only the provider-advertisement + eligibility surface around the roots already named here.

## What this example relies on

- **`VLAN`** — a foundational shared reference (owned by a network/fabric provider, selected by reference like `Location`); `VirtualNetwork references VLAN`. No inline encapsulation field.
- **The VM selections exist**: `networks[].network_ref` + `placement.location_ref`, which this trace relies on.
- **Fault domain** shows up literally: `vm-app` and every other guest on `host-a` share `host-a`'s fault domain, and everything in `fac-rack3` shares the rack's — derived from these `contained_by`/`references` edges (ADR-010), no new authoring.

**Net:** the model realizes a full VM with **no new intermediary types** — `device_class: virtual` covers the vNIC — and VLAN modeled as a `VLAN` shared reference, consistent with every other foundational resource.
