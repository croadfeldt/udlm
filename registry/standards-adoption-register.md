# Standards Adoption Register

**Normative** — SPEC-DESIGN-REQUIREMENTS hard constraint 31.

Every standard this project **adopts**, absorbs a **pattern** from, **retires**, or deliberately
**rejects** is recorded here: what, why (including alternatives considered), where it is used,
when (git-derived instant — common-elements §8, no fabricated precision), who decided, and the
license verdict. Entries are DecisionRecord-shaped (docs/spec/foundations/knowledge-family.md §4.5 — the
ADR/DR concept, itself adopted not invented); statuses reuse the DecisionRecord curation states.

**Enforcement (`ADOPT-001`):** `tests/validate_registry.py` fails any `adopts[].standard` string
(type specs and provider matrices) that no entry here **Covers**. Adding an adoption without
registering the decision does not merge.

**Default decider attribution:** the project maintainer (recorded session rulings), research + drafting
by claude-fable-5 sessions; deviations noted per entry. **Dates** are the first git commit
introducing the adoption (committer clock, NTP-synced workstation, normalized UTC) unless noted.

**Statuses:** `CANONICAL` (adopted, authoritative) · `PATTERN` (mechanism absorbed, vocabulary
not) · `RETIRED` (was adopted, withdrawn) · `REJECTED` (evaluated, not adopted) · `PRIOR-ART`
(informed a decision; no conformance relationship).

---

## Format & foundations

### JSON Schema 2020-12 — CANONICAL
**Covers:** `JSON Schema` · **Body:** JSON Schema org (IETF-draft lineage) · **Since:** 2026-06-17T18:31:11Z
**Where:** the normative model for every type spec, the meta-schemas themselves, instance validation (hard constraint 1).
**Why:** valid-by-construction requires a machine-enforceable schema language with a mature multi-language validator ecosystem. *Alternatives:* OpenAPI Schema (a dialect of this, API-scoped), protobuf (binary-first, poor for hand-authored specs), CUE (stronger but tiny ecosystem — revisit if constraint logic outgrows JSON Schema). **License:** open specification — compatible.
**Caveat learned 2026-07-05:** `format:` is annotation-only in default validators — normative formats MUST be enforced by `pattern` (§8; the bare-date incident).

### Semantic Versioning (MAJOR.MINOR.REVISION) — CANONICAL
**Covers:** `SemVer` · **Since:** 2026-06-17T18:31:11Z · **Where:** `VERSIONING.md`, every type/spec version, E5 pinning.
**Why:** consumers must distinguish breaking/additive/doc changes mechanically. *Alternatives:* CalVer (encodes when, not compatibility — wrong axis for contracts). Refinement: enum addition = MAJOR unless `x-extensible-enum` (registry-specific rule, documented in VERSIONING.md).

### RFC 9562 (UUID) — CANONICAL
**Covers:** `RFC 9562` · **Body:** IETF · **Since:** 2026-07-05T00:41:50Z (ratified; obsoletes the RFC 4122 references used before) · **Where:** `docs/spec/contracts/identifier-scheme.md` §2.1, hard constraint 30, every uuid in types/instances/estate.
**Why:** universal identity needs one closed version policy: **v4** = identity (CSPRNG, no correlatable structure), **v7** = declared time-ordered fields only. *Alternatives within the standard, prohibited:* v1 (MAC + clock leak), v3/v5 (deterministic — collision-by-construction across independent minters), v6/v8 (interop/underspecified). *Alternatives outside:* ULID/KSUID (no IETF standardization, time-leak by default). **License:** IETF Trust — compatible_reference.

### RFC 3339 / ISO 8601 profile (timestamps) — CANONICAL
**Covers:** `RFC 3339` · **Body:** IETF · **Since:** first referenced 2026-05-27T01:33:19Z; ratified normative-with-patterns 2026-07-05 (common-elements §8) · **Where:** every time field in both schemas, estate records, `time_source` discipline.
**Why:** auditable provenance requires unambiguous instants: UTC-normalized (`Z`), seconds minimum, clock attribution (`time_source`), no fabricated precision. RFC 3339 is the interoperable profile of ISO 8601 (bare ISO 8601 permits zone-less/reduced forms — the ambiguity we're eliminating). Regulatory precedent: MiFID II RTS 25 clock-sync discipline. **License:** IETF Trust — compatible_reference.

### RFC 9457 (Problem Details for HTTP APIs) — CANONICAL
**Covers:** `RFC 9457` · **Body:** IETF (via **AEP-193**) · **Since:** 2026-07-15 · **Where:** `error-model.md` §2 (the error envelope); referenced by `rate-limit-and-backpressure.md`, `retry-semantics.md`, and every interop error surface.
**Why:** a shared, machine-readable error shape lets any conformant peer parse another's errors without per-implementation adapters; RFC 9457 is the IETF standard for it (`type`/`title`/`detail`/`instance` + top-level extension members). *Alternatives:* a bespoke envelope (reinvents a solved shape, no ecosystem — net-negative surface); gRPC `Status` (binary-first, off the REST surface). **License:** IETF Trust — compatible_reference.

### CloudEvents 1.0 — PATTERN
**Covers:** `CloudEvents` · **Body:** CNCF · **Since:** 2026-04-07T18:38:08Z (the event envelope; registered 2026-12-14, row 200) · **Where:** the event envelope, `docs/spec/contracts/event-catalog.md` §1.
**Why:** CloudEvents defines the same core an event needs: an identifier, a type, a source, a time, a subject and a body. UDLM's envelope maps onto it one to one (`event_uuid` → `id`, `event_type` → `type`, `implementation_instance_uuid` → `source`, `timestamp` → `time`, `subject` → `subject`, `payload` → `data`), so a binding can carry a UDLM event as a CloudEvent without loss. The structure is absorbed; the attribute names are not, because the envelope also carries UDLM fields CloudEvents leaves to extensions (`urgency`, `event_schema_version`, `links`). *Alternatives:* adopt CloudEvents as the envelope with UDLM extension attributes (renames six envelope fields; a 1.x question, not taken for 1.0); a bespoke envelope with no mapping (rejected: T5, adopt before inventing). **License:** Apache-2.0 — compatible_reference.

### IETF Idempotency-Key HTTP header (draft-ietf-httpapi-idempotency-key-header) — CANONICAL (vocabulary)
**Covers:** `Idempotency-Key` · **Body:** IETF HTTPAPI working group (Internet-Draft) · **Since:** 2026-05-27T01:33:19Z (registered 2026-12-14, row 200) · **Where:** `docs/spec/contracts/retry-semantics.md` §3, the `validation.idempotency_key_mismatch` code in `error-model.md` §3.2.
**Why:** a retried request must be recognizable as the same request, and the header name and its reuse semantics already exist as an IETF draft. UDLM uses the header as the draft names it. Because the draft is not yet an RFC, retry-semantics states the behaviour UDLM requires in full rather than by reference alone. *Alternatives:* a UDLM-named header (a second name for a solved problem). **License:** IETF Trust — compatible_reference.

### IETF RateLimit header fields (draft-ietf-httpapi-ratelimit-headers) — PRIOR-ART
**Covers:** `RateLimit` `RateLimit-Policy` · **Body:** IETF HTTPAPI working group (Internet-Draft) · **Since (evaluated):** 2026-12-14 (row 200) · **Where:** informs `docs/spec/contracts/rate-limit-and-backpressure.md` §2 (the declaration) and §4 (the soft-threshold signal).
**Why not adopted for 1.0:** the draft covers the same ground as UDLM's rate-limit declaration and its `X-Capacity-Level` header, which predate this entry. The draft is not yet an RFC, and adopting it renames a wire header, so it waits for 1.x. Recorded so the overlap is visible: the `X-` prefix is deprecated by RFC 6648, and aligning the declaration with `RateLimit-Policy` is the expected 1.x change. **License:** IETF Trust — compatible_reference.
### RFC 8785 (JSON Canonicalization Scheme) — CANONICAL
**Covers:** `RFC 8785` · **Body:** IETF · **Since:** 2026-08-04 · **Where:** `registry/VERSIONING.md` (the digest law: sha256 over the JCS canonical form of the parsed document) and `registry/tools/generate_pin_manifest.py` (the digest computation the identity gates verify).
**Why:** the publish law binds a (identity, version) pair to bytes, but the repo authors in both JSON and YAML — the digest must be serialization-independent or the same document digests twice. JCS is the IETF canonical JSON serialization; hashing the JCS form of the *parsed* document makes JSON and YAML digest identically. *Alternatives:* raw-byte hashing (same document, two digests — breaks the two-serialization rule); a bespoke canonicalization (reinvents a solved, subtle problem — key ordering, number forms, string escapes). **License:** IETF Trust — compatible_reference.

### AEP-124 (resource references) — CANONICAL (pattern absorption)
**Covers:** `AEP-124` · **Body:** aep.dev · **Since:** 2026-08-04 · **Where:** the author-by-handle / resolve-at-reserve discipline — `registry/common-elements.md` (the `Reference` shape), `docs/spec/foundations/entity-relationships.md` §2 (`target_handle` resolved to `target_uuid` at reserve).
**Why:** an edge must be authorable before its target exists; AEP-124's resource-reference pattern (reference by stable name, resolve late) is the established API answer, absorbed rather than inventing an ordering constraint. Pattern absorption, not schema adoption — no wire text is copied. *Alternatives:* require targets to exist at authoring (breaks intent-first composition); provisional uuids (mints identity before the identity exists). **License:** aep.dev (Apache-2.0 / CC-BY-4.0) — compatible_reference.

### RSQL (URL filter expressions) — CANONICAL
**Covers:** `RSQL` · **Body:** de-facto (jirutka/Spring lineage; FIQL expired-IETF-draft ancestor, draft-nottingham-atompub-fiql) · **Since:** 2026-08-05 · **Where:** the query axis of the reference/filter URL (`identifier-scheme.md` §9.2) — the accepted subset is pinned there exactly.
**Why:** URF's defining requirement is URL-safety by construction — filters ARE URLs, unencoded; RSQL's comparators and connectives are built from URL-legal characters, and the FIQL ancestor defines the in-value `*` wildcard URF adopts. Pedigree is de-facto, stated plainly. *Alternatives:* AEP-160, rejected **on URL-safety only**: its space/quote syntax percent-encodes into illegibility. The AEP line remains adopted for resource references (AEP-124) and errors (AEP-193); this entry records the deliberate departure. SCIM RFC 7644 §3.4.2 and OData `$filter` have the same space-syntax defect. Pure-HTTP `__op` key suffixes were rejected: an expressiveness ceiling and a coined convention. **License:** MIT-ecosystem parsers / IETF Trust draft — compatible_reference.

### RFC 3986 (URI generic syntax) — CANONICAL
**Covers:** `RFC 3986` · **Body:** IETF · **Since:** 2026-08-05 (a9418b8d) · **Where:** the URF canonical form (`identifier-scheme.md` §9.5): canonicalization applies RFC 3986 syntax normalization before URF's own steps, and identity, comparison and digests are computed only over the result (URF-002).
**Why:** a URF is a URL, so its normalization is the URL standard's, not a new one. **License:** IETF Trust — compatible_reference.

### AEP-132 (List) and AEP-158 (Pagination) — CANONICAL (vocabulary)
**Covers:** `AEP-132` `AEP-158` · **Body:** aep.dev · **Since:** 2026-08-05 (a9418b8d) · **Where:** the URF operational layer (`identifier-scheme.md` §9.3): the reserved names `page_size`, `page_token`, `order_by`, `fields` and `view`, legal only at a live dereference.
**Why:** list and pagination parameters every API client already knows, absorbed by name rather than reinvented. **License:** CC-BY-4.0 (aep.dev) — compatible_reference.

### RFC 9485 (I-Regexp) with RFC 9535's `match()` semantics — CANONICAL
**Covers:** `RFC 9485` `RFC 9535` · **Body:** IETF · **Since:** 2026-10-14T00:00:00Z · **Where:** the `=match=` comparator of the URF query axis (`identifier-scheme.md` §9.2, URF-012); the pattern is matched against the whole field value, as JSONPath's `match()` (RFC 9535) defines.
**Why:** a criterion is evaluated by whichever engine a provider runs, so a pattern must mean the same thing in all of them. I-Regexp is the IETF's subset that ECMAScript, PCRE, RE2, Go and XML Schema agree on, and it has no backreferences or lookaround, so matching stays linear-time on criteria other people author. *Alternatives:* ECMAScript or PCRE syntax (each engine reads the extras differently — a portable criterion would not be portable); POSIX ERE (no Unicode categories; anchors and `.` differ across engines). **License:** IETF Trust — compatible_reference.

### RFC 6570 (URI Template, level 1) — CANONICAL
**Covers:** `RFC 6570` · **Body:** IETF · **Since:** 2026-08-05 · **Where:** URF placeholders (`identifier-scheme.md` §9.2) — the one blessed variable is `{self}`, literal in canonical form, substituted at resolution.
**Why:** a stored criterion needs a self-reference (`tenant_uuid=={self}`); RFC 6570 level 1 is the standard template syntax at exactly the needed power — no invented placeholder grammar. *Alternatives:* a coined sigil (T5). **License:** IETF Trust — compatible_reference.

### RFC 9162 (Certificate Transparency v2 / Merkle logs) — CANONICAL
**Covers:** `RFC 9162` · **Body:** IETF · **Since:** 2026-04-07T18:38:08Z · **Where:** `docs/spec/contracts/universal-audit.md` AUD-006 (audit records form a Merkle tree; leaf signatures), `audit.log_head` in the state-record schema.
**Why:** tamper-evident audit for fsi/sovereign profiles needs an append-only structure with an established verification model; CT is the deployed-at-scale precedent. *Alternatives:* blockchain (consensus machinery we don't need), plain hash chain (no efficient inclusion proofs). **License:** IETF Trust — compatible_reference.

### ADR / Decision Record format — CANONICAL
**Covers:** `ADR` · **Since:** 2026-06-19 (knowledge-family §4.5, Findings & Resolutions design) · **Where:** `DecisionRecord` Knowledge entity, DCM ADRs, this register's entry shape.
**Why:** the WHY record is an established practice (Nygard ADRs); UDLM adds only envelope (structure, anchoring, provenance, validation) around the prose. "Never edit, supersede" = UDLM immutability + `supersedes`.

## Relationship & graph semantics (common-elements §9)

### OASIS TOSCA (relationship types) — CANONICAL
**Covers:** `OASIS TOSCA` · **Body:** OASIS · **Since:** 2026-07-06T01:05:46Z · **Where:** relation names `connects_to` (ConnectsTo), `attaches_to` (AttachesTo); the four `edge_type` values are retroactively aligned with TOSCA root relationship types (DependsOn/HostedOn/BindsTo); REL-003 is TOSCA's derivation rule; composition/relationship templates (Workload).
**Why:** the only standards-body vocabulary designed for infrastructure topology relationships, with an extension model (derive from root types) matching our augment-don't-fork rule. *Alternatives:* IANA link relations (REJECTED below), DMTF CIM associations (authoritative but aging; Redfish is its living profile — PRIOR-ART), invention (rejected on principle). **License:** OASIS — compatible_reference.

### RFC 8288 (Web Linking) — PATTERN
**Covers:** `RFC 8288` · **Body:** IETF · **Since:** 2026-07-06T01:05:46Z · **Where:** §9's mechanism — relation names come from a declared, extensible registry (here: per-type `relationships[].name`).
**Why:** the registered-vocabulary *mechanism* is exactly right; the IANA *vocabulary* is not (see rejection below). Convergent with TOSCA derivation, Backstage relations, and Zanzibar/SpiceDB per-type relation declarations. **License:** IETF Trust — compatible_reference.

### IANA Link Relations vocabulary — REJECTED
**Since (evaluated):** 2026-07-05 · **Why rejected:** the registered relation types (`next`, `canonical`, `item`, …) are web-document semantics; forcing infrastructure relationships into them violates the don't-force rule of the adoption methodology. The mechanism was adopted instead (RFC 8288 PATTERN above). Recorded so nobody re-evaluates it as "the obvious registry."

## Hardware & platform

### DMTF Redfish — CANONICAL
**Covers:** `Redfish` · **Body:** DMTF · **Since:** 2026-06-26T22:30:12Z. **Where:** the machine, network, hardware and facility classes. ComputerSystem (host summary incl. aggregate memory/CPU/GPU capacity), NetworkAdapter, Switch, Circuit (PowerFeed). Bios (the Machine `firmware` element; vendor attribute sets are Provider Class data). Manager + ComputerSystem.Reset (BMC). Processor (ProcessorType CPU or GPU: the inventory Bases `Processor` and `GPU`) and Drive (`StorageDevice`); the host carries their rollup. EventDestination with `SyslogFilters` (LogShipper.Syslog: how a BMC ships its log, and the `tcp`/`relp` transports). Location/Placement (Location).
**Why:** the vendor-neutral hardware-as-asset vocabulary, and the one the estate's producers actually speak (Redfish-capable BMCs; used for bare-metal provisioning). *Alternatives:* IPMI (no data model), DMTF CIM (superseded by Redfish for REST-era use — PRIOR-ART). **License:** DMTF — compatible_reference.

### IEEE 802.1AX / 802.1Q / 802.1AB — CANONICAL
**Covers:** `IEEE 802.1AX` `IEEE 802.1Q` `IEEE 802.1AB` · **Body:** IEEE · **Since:** 2026-07-04T19:10:59Z (AX/Q), 2026-07-04T20:12:42Z (AB) · **Where:** NetworkInterface aggregation/bridge vocabulary; LLDP as the Discovered-entry mechanism for switches and `connects_to` adjacency.
**Why:** the canonical definitions of link aggregation, bridging/VLANs, and neighbor discovery — the probes (`/proc/net/bonding`, `lldpcli`) are implementations of these documents. **License:** IEEE — reference_only (vocabulary referenced, text not reproduced).

### IEEE 802.11 — CANONICAL
**Covers:** `IEEE 802.11` · **Body:** IEEE · **Since:** 2026-11-06T18:00:00Z · **Where:** WirelessAccessPoint — what an access point is; the class carries the device as an asset and leaves what it broadcasts to the provider.
**Why:** the one definition of a wireless LAN access point; every vendor's AP implements it, which is what makes the class a Base (CLS-002). *Alternatives:* none. **License:** IEEE — reference_only (vocabulary referenced, text not reproduced).

### Internet Printing Protocol — RFC 8011, PWG 5100.13 — CANONICAL
**Covers:** `RFC 8011` `PWG 5100.13` · **Body:** IETF, IEEE-ISTO Printer Working Group · **Since:** 2026-11-19T22:00:00Z. **Where:** Printer. RFC 8011 gives the Printer object and its make, model and name. PWG 5100.13 gives `printer_uuid` and the value of `firmware_version`. The class carries the device as an asset and leaves queues, jobs and supplies to the provider.
**Why:** IPP is how a network printer describes itself, whoever made it, which is what makes the class a Base (CLS-002). A probe reads identity and firmware with one request and no vendor tool. *Alternatives:* the Printer MIB (RFC 3805) over SNMP states the same facts, but SNMP is often off and carries no UUID (PRIOR-ART). A vendor's management API is mechanism, not contract. **License:** IETF Trust — compatible_reference; PWG — reference_only (vocabulary referenced, text not reproduced).

### IETF YANG models — RFC 8343, RFC 8345 — CANONICAL
**Covers:** `RFC 8343` `RFC 8345` · **Body:** IETF · **Since:** 2026-07-04T19:10:59Z / 2026-07-04T20:12:42Z · **Where:** `lower_layer` + `parent_device` relation names (8343 `lower-layer-if`; parent_device is a declared 1→N refinement), `supporting_node` (8345), topology node/termination-point grounding for Switch, DEP-006's leafref degrade semantics.
**Why:** interface stacking and overlay/underlay topology are *already standardized* by the IETF network-management models; adopting their names makes our records legible to anyone who knows YANG. *Alternatives:* invention (rejected). **License:** IETF Trust — compatible_reference.

### SNIA Swordfish — CANONICAL
**Covers:** `SNIA-Swordfish` · **Body:** SNIA · **Since:** 2026-06-27T00:11:51Z · **Where:** StorageCluster (StorageSystem), StoragePool (StoragePool alignment).
**Why:** the storage-domain extension of Redfish — same family as our hardware vocabulary. **License:** SNIA — compatible_reference.

### OpenZFS — CANONICAL
**Covers:** `OpenZFS` · **Body:** OpenZFS project · **Since:** 2026-07-13 · **Where:** StoragePool (zpool/vdev topology, redundancy), Volume.ZFS (dataset/zvol, mountpoint, hierarchy, properties).
**Why:** the host-local pool/dataset layer between physical drives (Redfish Drive: the `StorageDevice` Base) and cluster-provisioned volumes (Volume/Swordfish) had no vocabulary. OpenZFS is the one the producers actually speak (`zpool`/`zfs` on the fleet's storage hosts) and the de-facto standard for the pool→vdev→dataset shape. *Alternatives:* model a pool as StorageCluster (wrong — "cluster" is multi-node/distributed; a zpool is single-host) and a dataset as Volume (wrong — a Volume is a cluster-provisioned PVC/CSI claim, not a host-local hierarchy-bearing filesystem); both rejected as semantic overloads. Swordfish StoragePool aligns the capacity/redundancy fields (§storage family). **License:** CDDL-1.0 — compatible_reference (vocabulary referenced, no code).

## Kubernetes / CNCF ecosystem

### Kubernetes vocabularies — CANONICAL
**Covers:** `Kubernetes` `Kubernetes NetworkAttachmentDefinition` `Kubernetes well-known topology labels` `Kubernetes-Gateway-API` `Kubernetes COSI` · **Body:** CNCF/Kubernetes SIGs · **Since:** 2026-06-27 (Gateway API, topology labels) → 2026-07-05 (NAD 02:10:32Z, batch Job 03:29:34Z). **Where:** NetworkGateway (Gateway API). Topology (well-known labels). VirtualNetwork (NAD attachment vocabulary). Job (batch/v1 run-to-completion semantics; `activeDeadlineSeconds` ≈ `max_execution_time`). KubernetesNodePool (core/v1 Node `labels` and `taints`; row 100). KubernetesCluster (the Kubernetes API its Base test stands on; row 129). Bucket / BucketClass / Machine `buckets` (COSI, objectstorage.k8s.io/v1alpha1; row 125: alpha upstream, names adopted, the value sets `protocols` and `deletionPolicy` verbatim).
**Why:** k8s is both a major producer and consumer in the estate (OCP) and the de-facto vocabulary source for cloud-native concepts; adopting its names keeps the control plane Provider boundary translation-free. `managedFields`/server-side apply was the model behind a merged-schema `ownership` block, retired by ruling 071 (one record per state, one author each does that job). **License:** Apache-2.0 — compatible_reference.

### Kubernetes ObjectReference / ownerReference (object-reference shape) — PATTERN
**Covers:** `Kubernetes ObjectReference` · **Body:** Kubernetes (CNCF) · **Since:** 2026-07-14 (UDLM ADR-012). **Where:** the data-reference shape (`registry/data-reference.schema.json`). The *semantic* is adopted: a field names a governed record by identity rather than inlining it, and resolution is keyed on the uuid alone. The *serialization* is UDLM's own URF string, not the k8s object literal. A field points at a governed Reference Data Layer instead of inlining a copy; `check_data_references` (`registry/tools/validate.py`) enforces referential integrity.
**Why:** k8s already solved "how does one object point at another and stay honest". ownerReferences carry `uid` (authoritative) AND `name` (advisory), and the GC resolves on `uid`. A `uid` that resolves to nothing is a *dangling* edge, never a silent rebind onto a same-named record. We adopt exactly that shape (uuid-authoritative, name-advisory) and its deterministic invalid-edge handling (`OwnerRefInvalidNamespace` → our dangling-reference failure). **Pattern, not vocabulary:** the reference *shape* and integrity discipline, not the k8s field names or the multi-doc apply model. Grounded in `docs/research/minimal-custom-surface-and-graph-resilience.md` findings #1/#2. Convergent with our own uuid+handle discipline (`docs/spec/contracts/identifier-scheme.md`). **License:** Apache-2.0 — compatible_reference.

### KubeVirt — CANONICAL
**Covers:** `KubeVirt` · **Body:** CNCF · **Since:** 2026-07-13 · **Where:** Machine.VM (VirtualMachine/VirtualMachineInstance — domain cpu/memory, interfaces->networks, volumes, runStrategy/power).
**Why:** the k8s-native VM implementation the estate actually runs (OpenShift Virtualization), the parallel to Metal3 for bare metal — Redfish ComputerSystem gives the vendor-neutral system+power shape, KubeVirt the implementation vocabulary. *Alternatives:* OpenStack Nova (not the deployment reality), DMTF OVF (VM packaging/portability — PRIOR-ART, reference only). **License:** Apache-2.0 — compatible_reference.

### Metal3 — CANONICAL
**Covers:** `Metal3` · **Since:** 2026-06-26T22:30:12Z · **Where:** Machine.BareMetalHost.
**Why:** k8s-native bare-metal lifecycle vocabulary (BareMetalHost CRD), OpenShift-aligned (deployment reality + OSS/Red Hat preference). *Alternatives:* pure Redfish (asset view only — no provisioning lifecycle), Ironic-standalone (Metal3 wraps it). **License:** Apache-2.0 — compatible_reference.

### Rook — CANONICAL
**Covers:** `Rook` · **Since:** 2026-06-26T22:30:12Z · **Where:** StorageCluster (CephCluster CRD as a provider-side vocabulary; the TYPE stays vendor-neutral per Tier-1 — `provider: ceph` is data).
**Why:** our actual Ceph control surface on OCP. **License:** Apache-2.0 — compatible_reference.

### external-dns — CANONICAL
**Covers:** `external-dns` · **Since:** 2026-06-27T00:01:17Z · **Where:** DNSZone (DNSEndpoint).
**Why:** the cloud-native record-declaration shape. **License:** Apache-2.0 — compatible_reference.

## Network & identity services

### ISC Kea + RFC 2131 (DHCP) — CANONICAL
**Covers:** `ISC Kea` `ISC-Kea` `RFC-2131` · **Since:** 2026-06-26T22:30:12Z / 2026-06-27T00:38:59Z · **Where:** AddressService, DHCPScope (subnet4/subnet).
**Why:** RFC 2131 defines the protocol concepts; Kea is the estate's operational DHCP implementation and its config vocabulary names the operational objects. Kea is MPL-2.0 → **reference_only** verdict (vocabulary referenced, no text reproduction); RFC — compatible_reference.

### IETF DNS — RFC 1035 family — CANONICAL
**Covers:** `IETF DNS` `RFC-1035` `RFC-3596` · **Since:** 2026-06-26T22:30:12Z · **Where:** AddressService, DNSZone (RFC 3596 = the AAAA/IPv6 resource record, part of the same DNS-RR family).
**Why:** name-resolution vocabulary is IETF's; nothing to decide. **License:** IETF Trust — compatible_reference.

### Kerberos (RFC 4120) + LDAP (RFC 4511) — CANONICAL
**Covers:** `RFC-4120` `RFC-4511` `RFC-4512` · **Since:** 2026-06-27T00:38:59Z · **Where:** DirectoryService (the FreeIPA grounding: KDC + Directory; RFC 4512 = the LDAP directory information models, companion to the 4511 protocol).
**Why:** directory services are these protocols; FreeIPA/AD are providers. **License:** IETF Trust — compatible_reference.

### NMstate + IETF ietf-ip (RFC 8344) — host addressing & network config — CANONICAL
**Covers:** `NMstate` `RFC-8344` · **Body:** nmstate.io (Red Hat) / IETF · **Since:** 2026-07-15 · **Where:** IPAddress (`address` + `allocation`-as-`origin`, RFC 8344 `origin` = NMstate `ipv4/ipv6.address`), ConnectionProfile (the NMstate interface schema by reference — state/ipv4/ipv6/vlan/link-aggregation/bridge/mac-vlan/routes/dns-resolver). Grounds the host-networking-as-data model (DCM ADR-023).
**Why:** the open standards converge on `{address, prefix, origin}` + parent-by-reference (RFC 8343/8344, NMstate, NetBox, Redfish) — the strongest adopt signal. NMstate is NetworkManager's **declarative** desired-state API — **Apache-2.0, a Red Hat project** (RHEL `network`-role backend, OpenShift Kubernetes-NMState operator) — and maps 1:1 to `NodeNetworkConfigurationPolicy.spec.desiredState`. Tier-2 adopt-by-reference: UDLM owns identity + the conformance pointer, NMstate owns the config body. **License:** NMstate Apache-2.0 — compatible_reference; RFC 8344 IETF Trust — compatible_reference.

### RFC 4632 (CIDR) — CANONICAL
**Covers:** `RFC 4632` · **Body:** IETF · **Since:** 2026-08-11 (48c99600) · **Where:** `Subnet`: the prefix notation and aggregation semantics of a subnet's address range, and the common `cidr` element.
**Why:** the prefix form every network tool already reads, adopted by reference and never re-expressed. **License:** IETF Trust — compatible_reference.

### Network virtualization overlays — RFC 7364 (NVO3), RFC 8926 (Geneve) — CANONICAL
**Covers:** `RFC 7364 / RFC 8926` · **Body:** IETF · **Since:** 2026-08-11 (48c99600) · **Where:** `VLAN` `encapsulation`: a VNI under VXLAN or Geneve is the overlay form of the segment identity 802.1Q gives on-prem.
**Why:** the class is a segment, and a VLAN is one encapsulation of it; naming the overlay standards keeps that honest. **License:** IETF Trust — compatible_reference.

### Public-cloud subnet model (AWS VPC, Azure VNet, GCP VPC) — PATTERN
**Covers:** `Public-cloud subnet` `Public-cloud VPC subnet` · **Body:** none (de-facto) · **Since:** 2026-08-11 (48c99600) · **Where:** `Subnet` and `VLAN`, the cloud form of an L3 network and of segment identity. The three clouds reached this model independently. A cloud provider fits these classes, not a cloud-only branch. The VPC that contains a subnet has no class (#500, #501).
**Why:** re-expressing a shape three clouds share would invent a fourth. **License:** vendor documentation — reference_only.

### SCIM 2.0 core schema — RFC 7643 — CANONICAL (vocabulary)
**Covers:** `SCIM` · **Body:** IETF · **Since:** 2026-09-29 (9539dd8a, row 089) · **Where:** `Identity` and `IdentityGroup`: the User and Group vocabulary (`userName`, `displayName`, `active`, `userType`; a person and a service account are both Users). The protocol, RFC 7644, is in the standards catalog as optional provisioning; UDLM adopts the vocabulary only.
**Why:** enterprise identity providers already speak it. **License:** IETF Trust (BCP 78) — compatible_reference.

### OpenSSH `authorized_keys` format — CANONICAL
**Covers:** `OpenSSH` · **Body:** OpenBSD project · **Since:** 2026-11-12 (5602c6d6, row 169) · **Where:** `Machine`: the `authorized_keys` element name and the `public_key` line format (key type, base64 key, comment).
**Why:** the format every SSH server reads; a machine's accepted keys are stated in it, not in a new one. **License:** BSD-2-Clause — compatible_reference.

### OAuth 2.0 Rich Authorization Requests — RFC 9396 — PATTERN
**Covers:** `RFC 9396` `RFC-9396` · **Body:** IETF · **Since:** registered 2026-07-15. **Where:** the capability-admission model, `provider-contract.md` §9: RAR is the structured `verb × domain` request shape behind `effective_capabilities` (SPEC-DESIGN adopt-by-ref §22–23).
**Why:** the provider-capability model needed a standard shape for "a request for authorization to do specific actions on specific resources"; RAR's typed `authorization_details` *is* our `verb × domain`, and it pairs with the IAM permission-boundary / OAuth-scope intersection semantics already adopted. **Adopt the mechanism (PATTERN), not a specific OAuth server.** *Alternatives:* plain OAuth scopes (flat strings, no resource/action structure), an invented request grammar (rejected on the don't-reinvent rule). **License:** IETF Trust — compatible_reference.

### Cluster API — CANONICAL
**Covers:** `Cluster API` `CAPI` · **Body:** CNCF (Kubernetes SIG Cluster Lifecycle) · **Since:** registered 2026-07-24. **Where:** the fleet-manager Workload and the KubernetesCluster hub edges (the management-cluster / workload-cluster vocabulary). KubernetesNodePool: a pool is a MachineDeployment, `node_count` its `replicas` (row 100).
**Why:** CAPI names exactly the multi-cluster split UDLM models: a management cluster provisions and manages workload clusters. the fleet-manager Workload is the management-cluster identity; the KubernetesCluster hub edges are the workload side. Apache-2.0, compatible_reference.

### Open Cluster Management — CANONICAL
**Covers:** `Open Cluster Management` `OCM` · **Body:** CNCF (ACM's upstream) · **Since:** registered 2026-07-24. **Where:** the fleet-manager Workload and the KubernetesCluster hub edges — the hub / ManagedCluster model.
**Why:** OCM's non-destructive import/detach of ManagedClusters is the semantic the imported-spoke edge mirrors (`depends_on` with `requirement: uses` — an imported cluster survives hub loss). Apache-2.0, compatible_reference.

### OCI Image Format Specification — CANONICAL
**Covers:** `OCI Image Format Specification` `OCI image-spec` · **Body:** Open Container Initiative (Linux Foundation) · **Since:** registered 2026-07-25 (SoftwareImage `adopts[]`). · **Where:** SoftwareImage — image identity/structure vocabulary.
**Why:** the image digest/manifest vocabulary is the industry's one shape for image identity. Apache-2.0, compatible_reference.

### purl — CANONICAL
**Covers:** `purl` `package URL` · **Body:** purl-spec community (ECMA TC54 track) · **Since:** registered 2026-07-25 (SoftwarePackage `adopts[]`). · **Where:** SoftwarePackage — canonical package identifier.
**Why:** the cross-ecosystem package identifier every SBOM tool speaks. MIT, compatible_reference.

### SPDX — CANONICAL
**Covers:** `SPDX` · **Body:** Linux Foundation / ISO 5962 · **Since:** registered 2026-07-25 (SoftwarePackage `adopts[]`). · **Where:** SoftwarePackage — SBOM interchange + license identifiers. SoftwareBillOfMaterials (row 170) — the document itself, pointed at by URL and digest, and the DESCRIBES and CONTAINS relationship types as its two relation names.
**Why:** SBOM interchange alignment; license identifiers use the SPDX license list (data CC0-1.0). Spec under Community-Spec terms — reference_only posture.

### CycloneDX — CANONICAL
**Covers:** `CycloneDX` · **Body:** OWASP / ECMA-424 · **Since:** registered 2026-07-25 (SoftwarePackage `adopts[]`). · **Where:** SoftwarePackage — SBOM component identity and, from 0.5.0, the component type codelist (`component_type`). SoftwareBillOfMaterials (row 170) — the document itself, pointed at by URL and digest.
**Why:** the second SBOM interchange lingua franca; component/bom-ref alignment. Apache-2.0, compatible_reference.

### CPE — CANONICAL
**Covers:** `CPE` `Common Platform Enumeration` · **Body:** NIST (NISTIR 7695, CPE Naming 2.3) · **Since:** registered 2026-11-13 (row 170; SoftwarePackage `adopts[]`). · **Where:** SoftwarePackage `cpe` — the second component identifier, for operating systems, appliances and firmware.
**Why:** a vulnerability database names an operating system, an appliance or a firmware build by CPE, and no package ecosystem gives those a purl with a registry behind it. Carrying the CPE beside the purl lets a scanner's match be recorded for a switch as it is for a library. Public domain (NIST), compatible_reference.

### OSV Schema — CANONICAL
**Covers:** `OSV Schema` `OSV` · **Body:** OpenSSF · **Since:** registered 2026-07-25 (Vulnerability `adopts[]`). · **Where:** Vulnerability — the interchange record shape.
**Why:** the open vulnerability interchange record the ecosystem converged on. Apache-2.0, compatible_reference.

### Vulnerability sources — OpenVEX, CVE Record Format, NVD CVE API, CSAF, VERS — CANONICAL
**Covers:** `OpenVEX` `CVE Record Format` `NVD CVE API` `CSAF` `VERS` · **Body:** OpenSSF (OpenVEX), the CVE Program (CVE JSON 5), NIST (NVD), OASIS (CSAF 2.0), the Package-URL project (VERS) · **Since:** 2026-11-20 (row 179; Vulnerability and VexStatement `adopts[]`). OpenVEX came with VexStatement 0.1.0 and is registered here. · **Where:** Vulnerability `applicability`, which copies what the CVE record, NVD, CSAF and OSV say an advisory applies to. VexStatement, whose shared statuses and justification labels are OpenVEX's. VERS is the one form every source's version bounds are written in.
**Why:** sources say different things about what an advisory applies to, each in its own format. UDLM keeps each source's words, so a policy decides what they mean and no vocabulary is lost in translation. VERS is the range form CSAF 2.0 recommends, and every bound NVD, the CVE record and OSV state has a VERS spelling. *Alternatives:* translating each source into one status at intake (rejected: the translation is a decision, and it belongs to policy); OSV ranges as the common form (rejected: OSV has no start-excluding bound, which NVD uses). **License:** OpenVEX, VERS — compatible_reference (Apache-2.0, MIT); NVD — public domain; CSAF — OASIS, compatible_reference; CVE record — CVE Terms of Use, reference_only.

### CVSS — CANONICAL
**Covers:** `CVSS` · **Body:** FIRST · **Since:** registered 2026-07-25 (Vulnerability `adopts[]`). · **Where:** Vulnerability — severity vector/score, by reference.
**Why:** the severity vocabulary; carried as vector+score fields, never restated. FIRST terms (use with attribution) — reference_only.

### CWE — CANONICAL
**Covers:** `CWE` · **Body:** MITRE · **Since:** registered 2026-07-25 (Vulnerability `adopts[]`). · **Where:** Vulnerability — weakness identifiers, by reference.
**Why:** weakness classification identifiers; carried by id, never restated. MITRE terms (free use with attribution) — reference_only.

### SSVC — CANONICAL
**Covers:** `SSVC` · **Body:** CERT/CC, Software Engineering Institute, Carnegie Mellon University · **Since:** registered 2026-11-18 (row 174). · **Where:** the policy fact `vulnerability.exploitation` (`registry/taxonomies/policy-fact.yaml`) — the value names of the Exploitation decision point, version 1.1.0.
**Why:** severity says how bad a vulnerability could be and not whether attackers use it anywhere. SSVC names that second question and gives it three values. The fact is derived when a decision is evaluated and is never stored on the `Vulnerability` record, because a party other than the advisory states it; an entry in a known-exploited catalog is evidence for `active`. SSVC's other inputs for an organization that applies patches are facts only the estate has: how far the system is reachable, which a workload's `exposure` states (row 166), and the impact on the organization. Its Automatable decision point is not adopted until a source the estate reads states it. Documentation CC BY-NC 4.0, data files MIT (SEI)-style; the three value names are used and SSVC's own text is referenced, never restated, compatible_reference.

### NUT (Network UPS Tools) — CANONICAL
**Covers:** `NUT` · **Since:** 2026-06-26T22:30:12Z · **Where:** PowerFeed (`ups.status` vocabulary).
**Why:** the estate's actual UPS telemetry producer (NUT upsd/upsmon daemons); its status vocabulary is the de-facto open standard. **License:** GPL-2.0+ — reference_only.

### IEC 62040-3 (UPS performance classification) — CANONICAL (vocabulary)
**Covers:** `IEC 62040-3` · **Body:** IEC · **Since:** 2026-09-27T00:00:00Z · **Where:** UPS (`topology`: double_conversion / line_interactive / standby = VFI / VI / VFD).
**Why:** the one standards-body classification of UPS kinds — the members of the `UPS` base (ADR-075). *Alternatives:* vendor marketing terms (online/offline/smart) — not a standard. **License:** IEC text is copyrighted — reference_only, names adopted by citation.

### Ansible — CANONICAL
**Covers:** `Ansible` · **Since (as adoption):** 2026-07-05T03:29:34Z (Job `process_type: playbook`); referenced in docs since 2026-04-07 · **Why:** playbook is the estate's dominant Process Resource form; the vocabulary names what actually runs. **License:** GPL-3.0 — reference_only.

### libvirt — CANONICAL
**Covers:** `libvirt virtual network` · **Since:** 2026-07-05T02:10:32Z · **Where:** VirtualNetwork (forward-mode vocabulary).
**Why:** the host-bridge attachment producer on all four virt hosts. **License:** LGPL — reference_only.

## Observability

### Syslog — RFC 9742 (ietf-syslog) with RFC 5424 / 5425 / 5426 / 6587 — CANONICAL
**Covers:** `RFC-9742` `RFC-5424` `RFC-5425` `RFC-5426` `RFC-6587` · **Body:** IETF · **Since:** 2026-10-10T00:00:00Z · **Where:** LogShipper.Syslog (`transport`, `format`; the facility-and-severity selector a provider renders from a `filter` criterion), LogStore (`syslog` intake).
**Why:** RFC 9742 is the IETF's data model for configuring a syslog sender: a remote destination, its transport and a facility/severity filter, the exact surface a log shipper declares. RFC 5424 is the message format and severity names; 5425 (TLS), 5426 (UDP) and 6587 (TCP framing) are the transports. *Alternatives:* OpenConfig system-logging (same shape, network-vendor scoped — PRIOR-ART); a tool's own config (rsyslog, syslog-ng — mechanism, not contract). **License:** IETF Trust — compatible_reference.

### OpenTelemetry — OTLP, semantic conventions, Logs Data Model — CANONICAL
**Covers:** `OpenTelemetry` · **Body:** CNCF · **Since:** 2026-10-10T00:00:00Z. **Where:** LogShipper (`labels`, the stamped `host.name`), LogShipper.OTLP (`protocol`, `compression`), LogStore (`otlp` intake). Also the record fields every log criterion addresses (`LogRecordCriterion`, with syslog fields under the Logs Data Model's RFC 5424 mapping).
**Why:** the vendor-neutral telemetry protocol and attribute vocabulary; its Logs Data Model maps syslog severities onto its own, so one severity filter holds on both protocols. *Alternatives:* inventing label names (rejected on principle); Loki stream labels (one product's). **License:** Apache-2.0 — compatible_reference.

## Container

### OCI Image Specification — CANONICAL
**Covers:** `OCI Image Specification` · **Body:** Open Container Initiative · **Since:** 2026-07-11T00:00:00Z · **Where:** `Container` image reference (`image.reference` + content-addressable digest).
**Why:** the vendor-neutral image-reference + digest vocabulary; adopting it keeps container image identity portable across any OCI runtime. *Alternatives:* Docker legacy image refs (subsumed by OCI). **License:** Apache-2.0 — compatible_reference.

### Open Application Model — CANONICAL
**Covers:** `Open Application Model` · **Body:** OAM (CNCF lineage) · **Since:** 2026-07-11T00:00:00Z · **Where:** `Container` infra-neutral workload shape (image, resources, env, ports).
**Why:** an infrastructure-neutral component/workload model matching UDLM's portable-intent goal — the shape is provider-agnostic and the provider naturalizes it. *Alternatives:* raw K8s PodSpec (runtime-coupled; used only as the field vocabulary below). **License:** MIT — compatible_reference.

### Kubernetes Container (core/v1) — PATTERN
**Covers:** `Kubernetes Container (core/v1)` · **Body:** Kubernetes (CNCF) · **Since:** 2026-07-11T00:00:00Z · **Where:** `Container` runtime field vocabulary (command/args, ports, mounts, restart) — naturalized by the provider, not restated in the base.
**Why:** the de-facto runtime container field vocabulary, absorbed as a naming pattern the provider naturalizes — consumers get familiar fields without coupling the base type to K8s. *Alternatives:* per-provider bespoke runtime fields (fragmenting). **License:** CC-BY-4.0 (docs) — reference_only.

## Storage

### SMB / CIFS — CANONICAL
**Covers:** `SMB / CIFS` · **Body:** Microsoft (MS-SMB2 open specification) · **Since:** 2026-07-11T00:00:00Z · **Where:** `FileShare` share + access vocabulary (share name, exported path, access, read-only).
**Why:** the dominant cross-platform file-share protocol; its share/access vocabulary is what a portable FileShare type must express. *Alternatives:* NFS (modeled alongside via the `protocol` enum). **License:** Microsoft Open Specification Promise — compatible_reference.

## Cost

### FOCUS — CANONICAL (scoped) / RETIRED (as the platform-wide cost model)
**Covers:** `FOCUS` · **Body:** FinOps Foundation · **Since:** 2026-06-18T01:17:10Z · **Where:** cost-field vocabulary on KubernetesCluster + Database and the cost-management provider matrix.
**Why:** billing-data column vocabulary where cost fields exist. The earlier *platform-wide* cost-model adoption was **retired** (2026-06, adopt-by-reference thesis review) — cost is a projection, not a core modeling axis; the scoped field-vocabulary use remains. **License:** FinOps Foundation — compatible_reference.

### OpenCost — CANONICAL
**Covers:** `OpenCost` · **Since:** 2026-06-18T01:34:51Z · **Where:** KubernetesCluster cost fields, cost-sp provider. **Why:** the CNCF in-cluster cost implementation matching FOCUS-shaped output. **License:** Apache-2.0 — compatible_reference.

## Orchestration & transactions

### TCC (Try-Confirm-Cancel) + Two-Phase Commit (X/Open XA, ISO/IEC 10026 OSI-TP) — PATTERN
**Covers:** `TCC` · `2PC` · **Body:** X/Open (XA DTP) · ISO/IEC 10026 (OSI-TP); TCC = established microservices distributed-transaction pattern · **Since:** 2026-07-13 (ADR-011).
**Where:** two-phase realization — `docs/spec/contracts/provider-contract.md` §6a, `docs/spec/foundations/four-states.md` §2.3a, SPEC-DESIGN hard constraint 15.
**Why:** implementation spans providers that cannot share a lock, so it needs a reservation-based commit protocol. **Try = `reserve`** (tentative hold, no side effects), **Confirm = `commit`**, **Cancel = `release`**. The control plane is the 2PC **coordinator** and providers are **participants** (a provider that cannot hold votes no by failing reserve); the **commit barrier** is the global commit decision. **Pattern, not vocabulary:** we adopt the try/confirm/cancel + coordinator/barrier shape and map it onto the existing REST dispatch channel — we do **not** absorb XA's C API or WS-AtomicTransaction/WS-BusinessActivity SOAP envelopes (the transport is already defined). *Contrast — SAGA:* commit-then-compensate; reserve-first avoids most compensation (nothing is built before the barrier), so SAGA applies only to a partially-failed *commit* (`COMPENSATE_AND_FAIL`). **License:** open specifications — compatible_reference.

### Lease (timeout-bounded reservation) — RFC 2131 (DHCP) as protocol precedent — PATTERN
**Covers:** `Lease` · **Body:** IETF (RFC 2131); Gray & Cheriton (leases) · **Since:** 2026-07-13 (ADR-011).
**Where:** reservation-hold TTL — `provider-contract.md` §6a (`requested_ttl` / `granted_ttl` / `min_hold_ttl` / `max_hold_ttl`), `reservation.expired` event.
**Why:** a hold must not leak reserved capacity if reconciliation stalls. DHCP is the near-exact precedent — `DHCPOFFER` = reserve, `DHCPREQUEST`/`ACK` = commit, and **lease expiry = implied release** — which is precisely our TTL semantics (expiry auto-drops the hold and emits `reservation.expired` for audit). **License:** IETF Trust — compatible_reference.

## Attestation, accreditation & sovereignty

*Vocabulary + patterns for the accreditation model (`docs/spec/governance/accreditation-and-authorization-matrix.md`, `registry/accreditation.schema.json`) — adopted after the 2026-07-14 sovereignty-enforcement prior-art review (`docs/research/sovereignty-enforcement-prior-art.md`). The taxonomy cross-walk is matrix §3.10.*

### W3C Verifiable Credentials Data Model 2.0 — CANONICAL (vocabulary)
**Covers:** `W3C-VC` · **Body:** W3C · **Since:** 2026-07-14 · **Where:** the accreditation record's `proof` (`type`/`verification_method`/`proof_purpose: assertionMethod`/`proof_value`) and `trust_anchor`; the issuer→holder→subject→verifier spine (accreditor→provider→capability→the control plane); `validFrom`/`validUntil` ≈ `issued_at`/`expires_at`; `credentialStatus` ≈ the verification/staleness block.
**Why:** an accreditation *is* a verifiable credential — a signed, independently-verifiable claim by an authority about a subject. Adopting VC's field vocabulary makes our records verifiable by any VC-aware tool and names the parties the way the identity world already does. **Adopt-not-absorb:** we take the data-model vocabulary, not JSON-LD `@context` machinery or a specific proof suite. *Alternatives:* bespoke signature envelope (re-inventing a solved, standardized shape). **License:** W3C Recommendation — compatible_reference.

### IETF RATS Architecture — RFC 9334 — CANONICAL (vocabulary + pattern)
**Covers:** `RFC 9334` · **Body:** IETF · **Since:** 2026-07-14. **Where:** the **two-gate** trust decision (matrix §3.7) = RATS's two appraisals (Evidence→Attestation-Result, then Result→policy). Attester/Verifier/Relying-Party ≈ provider/control-plane-verifier/placement-gate. The **verification summary** (matrix §3.9) = a RATS **Passport-model** Attestation Result carried forward so each hop need not re-run the raw appraisal. Endorsement ≈ `trust_anchor`.
**Why:** RATS is the IETF's model for exactly "verify evidence against policy, emit a portable result." Its **separation of verification (is the evidence authentic?) from appraisal (does it satisfy policy?)** is the precise justification for our two-gate split. Passport-vs-Background-check names our per-hop re-attestation choice. **Pattern + vocabulary**, not wire formats (no EAT/CoRIM tokens). **License:** IETF Trust — compatible_reference.

### NIST OSCAL / FedRAMP authorization model — PATTERN
**Covers:** `OSCAL` · **Body:** NIST · **Since:** 2026-07-14 · **Where:** conformance-claims → SSP control-implementation self-assertion; accreditation → assessment-result/ATO; the `scope` boundary ≈ OSCAL **authorization-boundary**; delegation (matrix §3.9) ≈ **leveraged-authorization** (inheriting a provider's existing ATO); gap records (matrix §3.5) ≈ **POA&M**.
**Why:** OSCAL is the government-scale precedent for "declared control implementation vs assessed/authorized," and its authorization-boundary + leveraged-authorization concepts are exactly our scope + delegation shapes. **Pattern:** we adopt the conceptual model (declare→assess→authorize, bounded, leverageable), not the OSCAL JSON/XML catalog format. **License:** NIST (public domain) — compatible_reference.

### Gaia-X Trust Framework — PATTERN
**Covers:** `Gaia-X` · **Body:** Gaia-X AISBL · **Since:** 2026-07-14. **Where:** the **conformance_claims** self-declaration = Gaia-X **self-descriptions** (provider-authored VCs). `trust_anchor` = Gaia-X **Trust Anchors** / GXDCH clearing. The layered strictness in profiles (dev→sovereign) ≈ **Label Levels L1/L2/L3**. The "declaration-and-placement layer, not a byte enforcer" framing is Gaia-X's own posture.
**Why:** Gaia-X is the closest existing system to what this model is — federated, self-described, trust-anchored sovereignty attestation for cloud providers — and validated the architecture (three-party spine, self-description-then-verify, no central byte enforcement). **Pattern:** conceptual alignment; we don't consume the Gaia-X ontology or credential-event service. *Related:* EUCS assurance levels (PRIOR-ART, informed the plane/level axes). **License:** Gaia-X (open) — compatible_reference.

### in-toto Attestation Framework — CANONICAL
**Covers:** `in-toto` `in-toto Statement` `in-toto Attestation Framework` `DSSE` · **Body:** CNCF (in-toto) · **Since:** pattern 2026-07-14; adopted 2026-09-13 (row 074, #558) · **Where:** the signed projection of a UDLM record. `TestEvidence` `adopts[]` the in-toto Statement with the `test-result/v0.1` predicate: the statement's subject is the realized record's `integrity.head` (ADR-059 canonical bytes), the envelope is DSSE, and the join runs one way, statement to record (row 071 brief, decision 4). Per-hop re-attestation down the fulfillment graph (accreditation-and-authorization-matrix.md §3.3.1) is in-toto's layout-step MATCH at each link, as before. `SoftwareBillOfMaterials.attestation` (row 170) points at a Statement with the SPDX or CycloneDX predicate, whose subject is the thing the document describes; the record never asserts that the signature verified.
**Why:** adopt, not invent. UDLM records carry provenance per field and a tamper-evident head per record; what they lacked was a signed, verifiable projection a supply-chain consumer already understands. The in-toto Statement is that projection, produced from the record rather than beside it, so a verifier checks the envelope signature, compares the subject to the record's head, and walks `supersedes`. **License:** Apache-2.0 — compatible_reference.

### SLSA — CANONICAL
**Covers:** `SLSA` `SLSA VSA` · **Body:** OpenSSF · **Since:** pattern 2026-07-14; adopted 2026-09-13 (row 074, #558). **Where:** `TestEvidence` `adopts[]` SLSA 1.2 build and source provenance levels. The level is the producer's to earn; UDLM carries it on the record and never claims it. The first producer is the ai-test-harness, emitting `TestEvidence.VulnerabilityCheck.AiTestHarness` records signed with a development key today and Trusted Artifact Signer in Konflux. Delegation (matrix §3.9) is SLSA's Verification Summary Attestation, as before.
**Why:** a realized record is a build in SLSA's sense — an artifact produced from intent by a provider — so its provenance can be a SLSA provenance statement without changing what the record carries. What stays UDLM's own is field-level provenance, which SLSA has no equivalent for and which is what makes a rehydration explainable. **License:** Apache-2.0 — compatible_reference.

### CTRF (Common Test Report Format) — CANONICAL
**Covers:** `CTRF` · **Body:** CTRF (ctrf.io) · **Since:** 2026-09-13 (row 074; the first test-report format adopted) · **Where:** `TestEvidence.result` — the outcome, duration and report reference of a test as any suite emits it; `format: ctrf` is preferred.
**Why:** every test suite emits a result; the model should read one neutral form of it rather than a shape of its own. CTRF is the JSON form built for that. **License:** MIT — compatible_reference.

### JUnit XML — CANONICAL
**Covers:** `JUnit XML` `xunit2` · **Body:** de facto (JUnit / xUnit lineage) · **Since:** 2026-09-13 (row 074) · **Where:** `TestEvidence.result` with `format: junit-xml` — accepted alongside CTRF because it is what nearly every CI tool emits today.
**Why:** adoption has to meet producers where they are; a result format no CI tool emits is not adopted, it is invented. **License:** EPL-2.0 (JUnit) — compatible_reference.

### ISO 3166 (jurisdiction hierarchy) — CANONICAL (vocabulary)
**Covers:** `ISO 3166` · **Body:** ISO · **Since:** 2026-07-14 · **Where:** `geographic_scope` / `operating_jurisdictions` (ISO 3166-1 country) and `data_residency_zones` down to ISO 3166-2 subdivisions (US → US-MN); the **residency-subsumes / sovereignty-exact** rule (matrix §3.8) keys off this hierarchy.
**Why:** residency subsumption ("a US accreditation covers US-MN") requires a standard containment hierarchy of jurisdictions; ISO 3166 is it. **License:** ISO (code lists referenced) — compatible_reference.

### eIDAS / trust-service-provider model — PRIOR-ART
**Since (evaluated):** 2026-07-14 · **Where:** informed the `trust_anchor.type: eidas_tsp` option and the qualified-vs-non-qualified distinction behind trust-anchor typing.
**Why:** eIDAS is the EU legal framework for qualified trust services (the TSPs that would issue real sovereignty credentials); referenced as an anchor type, no conformance relationship. Recorded so the `eidas_tsp` anchor option has a provenance. **License:** EU regulation (referenced).

### SPIFFE / SPIRE — PRIOR-ART
**Since (evaluated):** 2026-07-14 · **Where:** informed TODO #25 (JIT credential mechanism — short-lived SVID-like credentials issued at reserve/commit) and the workload-identity framing of credential-reference passing (TODO #24).
**Why:** SPIFFE/SPIRE is the deployed model for short-lived, attested workload identity — the reference design for the JIT-credential follow-on, not yet an adoption. Recorded to anchor #24/#25. **License:** Apache-2.0 (referenced).

## Prior art (informed decisions; no conformance relationship)

**Since (evaluated):** 2026-07-05, the relation-vocabulary research behind common-elements §9.
The sources, and what each informed:
- CNCF **Backstage** catalog relations (paired vocabulary).
- **SPDX** (ISO/IEC 5962) + **CycloneDX** (ECMA-424) relationship/dependency vocabularies: proof the two-tier generic/specific split is standardizable.
- **Google Zanzibar / SpiceDB** per-type declared relations: the model behind Red Hat **Project Kessel** `relations-api`, a possible future integration surface for the control plane.
- **Service Binding for Kubernetes** (CNCF spec, Red Hat-led): grounds `binds_to`/`bound_field`; a candidate for formal adoption when a type first declares a service-binding relationship.
- **DMTF CIM** associations (Redfish's ancestor).
- **W3C PROV**: the provenance entry shape agrees with its agent/activity attribution.
- Red Hat **OSAC** fulfillment API (verified 2026-07-05): named `*_ref` fields, no relation vocabulary. UDLM's model is a superset; the Provider-boundary mapping is name↔ref-field.
- The systemd ordering-vs-dependency split and VMware SRM recovery plans: informed the Job process-dependency design.

---

*Adding an adoption? Add the `adopts[]` entry AND a register entry in the same change —
`ADOPT-001` enforces the pairing. Rejecting one? Register the rejection; it's cheaper than the
next person re-running your evaluation.*
