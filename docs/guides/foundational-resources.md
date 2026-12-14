# Foundational (root) resources — the selectable base of the dependency graph

**What this settles:** a class of resources — **Locations, Networks, and their kin** — are not things a consumer or provider *invents per request*; they are **existing, selectable resources that everything else depends on**. They are **shared references** that serve the **information and operational aspect** of the data model: one source of truth that many resources point at. Blast-radius, dependency ordering, placement, and information queries then all reason over the same anchors. This names the class, says how it is populated and selected, and fixes the rule that dependents **reference** a foundational resource rather than defining one inline.

## The class

A **foundational resource** (equivalently, a *root resource*) is one that:

1. **Is a root of the dependency graph** — other resources `depends_on` / `references` / `contained_by` it; it depends on little or nothing itself. In the derived shutdown order it sits in the **deepest tiers** (it outlives its dependents); in blast-radius it is the resource whose loss has the widest reach.
2. **Is selected, not invented** — a consumer's intent and a provider's implementation **reference an existing** foundational resource by identity; they do not carry a free-form copy of it. A VM does not describe a network segment — it selects a `VirtualNetwork`. It does not describe a rack — it selects a `Location`.
3. **Is populated by the platform and/or a responsible provider.** The selectable set comes from **a platform-level data layer** (an admin/SRE defines the catalog of locations/networks as a base layer, `layering-and-versioning.md`). It can also come from the **provider that owns them**, which advertises them (a Location provider, a network provider) with their capacity/capability (`provider-contract.md` registration).
4. **Is eligibility-governed** — a policy (`policy-contract.md`) decides which foundational resources a given consumer may select, over the provider-supplied and platform-defined data. It is not a free choice. The responsible provider's data + policy decide the eligible set; the consumer selects within it.

## Base guidance, org ratification, provider variants

UDLM ships the **base definition** of each foundational resource as **guidance**, plus the **mechanisms to support and enforce** its production and consumption (typed relationships, policy match sources, the Governance Matrix). It does **not** mandate a closed vocabulary. **The organization ratifies** what a base resource definition is for their estate, and **providers define their offerings**. A provider may offer a variant base type (a `NetworkInterface` in place of `VirtualNetwork`, say). The org then decides, through policy and the Governance Matrix, which base or variant its providers must **produce** and its consumers may **consume**. The graph, placement, and diagnostics read whatever typed edges exist; they never require one specific type. So this table is the *recommended* base set and starting guidance, not a fixed list.

## The members (initial set)

| Foundational resource | Owned/advertised by | Dependents select it as |
|---|---|---|
| **`Location`** (site/room/rack/row) | platform data layer and/or a facilities/location provider | placement — `references Location` |
| **`VirtualNetwork`** (segment/VLAN/overlay) | platform data layer and/or a network provider | attachment — `references VirtualNetwork` |
| **`VLAN`** (802.1Q id / overlay VNI) | network/fabric provider and/or platform layer | segment — `references VLAN` (a VirtualNetwork or interface rides it) |
| **`IPAddress`** | IPAM / network provider | `depends_on` (dynamic, static or bring-your-own: register row 009, dependency fulfillment) |
| **`StoragePool` / `StorageCluster`** | storage provider | a volume is `contained_by` its `StoragePool` and `depends_on` the `StorageCluster` that provisioned it |
| **`DirectoryService`** (realm/identity) | identity provider | the realm is shared via `tenant_uuid`; no spec rule derives an edge from it yet, so author a `depends_on` where ordering needs one |
| **`PowerFeed`** | facilities provider | power — `Machine.BareMetalHost depends_on PowerFeed` (`0..n`; one edge per feed, so redundancy is authored) |

The list is open — the test is the four properties above, not membership on this table.

## The rule (why placement/networks are references, not fields)

A dependent resource's spec carries **the reference and the intent knobs it owns**, never a redefinition of the foundational resource:

- **Right:** on a `Machine.VM`, `fields.placement.location_ref → <Location>` and `fields.networks[].network_ref → <VirtualNetwork>`, plus knobs the VM owns (`zone`, `tier`, affinity to other resources).
- **Wrong:** `placement.location: "rack-3"` or `networks[].segment: "dmz"` as free-form strings — that invents a location/network the platform can't govern, dedup, place against, or reason about for blast-radius.

This keeps one source of truth per foundational resource, lets policy govern selection, and makes the dependency graph honest — the estate's ordered shutdown, blast-radius, and rehydration all traverse these references, so they must point at real resources, not strings.

## Consequences

- **Resource types that consume a foundational resource declare a `references`/`depends_on` relationship to it** (guidance: a template, not a gate), and put the *selection* (`*_ref`) in their spec.
- **Providers of foundational resources advertise their inventory + capacity** at registration (this feeds placement), and **a policy decides eligibility** over that data.
- **Foundational resources anchor fault domains** — a `Location` is the natural home for the shared-fault-domain reasoning the dependency graph needs: resources selecting the same location share its fault domain.

See `docs/spec/foundations/entity-relationships.md`, `docs/spec/foundations/layering-and-versioning.md` (the platform data layer), `docs/spec/contracts/provider-contract.md` §1b (selection vs realized relationships), and `docs/guides/graph-integrity.md` (the graph these roots anchor).
