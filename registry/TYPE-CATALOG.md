# Type catalog — every resource type, in plain English

> GENERATED from the `context` blocks in `registry/generated/` by
> `registry/tools/generate_type_catalog.py` — edit the spec, regenerate, never edit here.
> Missing entries are types without a `context` block yet (tracked by the rule-36 gate).

## AddressService

### AddressService (0.10.0)

**Purpose:** Represents a site's DHCP/DNS service as one operated capability the dependency graph can order around.

The thing that hands out addresses and answers name lookups, as a single, thin service record. It says which capabilities are served — the `services` list (`dhcp`, `dns`) — and whether service is redundant (`ha`, a boolean), and points at the host(s) or VM(s) running it. Its job in the model is ordering: hosts that need leases and name resolution depend on it, so it stops late and starts early. The serving software is a provider; the data it serves is projected from address records and scope/zone records.

**Use when:**
- You need shutdown/startup ordering to account for everything here needing DHCP/DNS up first.
- You need the DHCP/DNS role pinned to the specific hosts that serve it.

**Not for:**
- A subnet's pools and options — DHCPScope is the config surface.
- A zone and its records — DNSZone.
- A single address — IPAddress.

**Works with:**
- Machine.BareMetalHost / Machine.VM — where the service runs; it stops before its host.
- DHCPScope — the per-subnet config this service serves.
- DNSZone — the zones it answers for.

## Automation

### Automation (1.3.2)

**Purpose:** Declares an automation — what a run is, portable across engines — so any engine that exposes run, status and cancel can execute it.

The definition of something that can be run: what it takes in, what it gives back, whether running it twice is safe, how long it may take, how it retries and how it is undone. Executing it produces a Job record, which is the receipt. An order at this Base is satisfied by any engine that offers any Automation type.

**Use when:**
- You need to register a runnable definition without committing to an engine or a type of automation.
- You want the portable contract every engine must honor before a specific type adds its own fields.

**Not for:**
- A run — that is a Job.
- A specific automation with its own fields — order the Type (Automation.OSPatch and kin).

**Works with:**
- Job — the receipt of running it.
- Automation.OSPatch — a Type that narrows it.

### Automation.OSPatch (1.4.2)

**Purpose:** The portable OS-patching process — what org policy gates, schedules reference, and compliance reports against, independent of which engine executes it.

Declares that hosts get patched: which package sets, within which maintenance windows, at which severity floor. Both engines (blue today, green tomorrow) satisfy this one definition — swapping engines never touches the declared process.

**Use when:**
- You schedule or gate OS patching as governed automation
- You need engine-portable patch compliance reporting

**Not for:**
- Application deployment (a different process family)
- Ad-hoc one-host package installs

**Works with:**
- Machine.BareMetalHost — the patched substrate
- Machine.VM — the patched substrate
- Automation.OSPatch.EngineBlue / EngineGreen — the executing engines

## BMC

### BMC (0.9.3)

**Purpose:** Models a host's baseboard management controller so power and reset actions have a first-class, addressable target.

The always-on management controller inside a server that answers even when the host is off — each board vendor ships its own flavor. This record carries its `management_address`, the single `protocol` it answers — `redfish`, `ipmi`, or the combined `redfish_and_ipmi` — and its `vendor`, and points at the one host it controls. Credentials are never stored here — they are referenced. It exists so that power that host off resolves to a concrete address and mechanism instead of prose.

**Use when:**
- You need out-of-band power/reset control of a host to be addressable data, for shutdown ordering and recovery automation.
- You need the management-network surface of the fleet inventoried separately from in-band host addresses.

**Not for:**
- The host itself — Machine.BareMetalHost; the BMC manages it, one-to-one.
- The BMC login secret — CredentialRef, referenced not stored.

**Works with:**
- Machine.BareMetalHost — the host this BMC is the power/reset surface for.
- CredentialRef — the BMC credential, by reference.
- Machine.BareMetalHost#firmware — the portable firmware settings the host converges to; vendor attribute sets are provider data applied over this BMC's path.

## Bucket

### Bucket (0.2.0)

**Purpose:** Declares an object-storage bucket a workload reaches over an object protocol.

A bucket: which class provisions it, which object protocols it must speak, and whether its data is kept on release. Once realized, the driver reports its id and the endpoint consumers reach it at. Readiness is a `Ready` status condition. A machine uses it by listing it in `buckets`, with the credential it reads it with; many machines may share one bucket.

**Use when:**
- You need object storage (S3 and the like) ordered portably and shared by the workloads that use it.

**Not for:**
- Attached block or file storage — Volume.
- A mounted network share — FileShare.

**Works with:**
- BucketClass — the class that provisions it.
- StorageCluster — the object store that serves it.
- Machine — machines that use it (their `buckets`, which declare the edge).
- CredentialRef — the access credential a consumer uses, held by reference, never inline.

## BucketClass

### BucketClass (0.1.3)

**Purpose:** Declares how object-storage buckets of a kind are provisioned.

The object-storage counterpart of StorageClass: the driver that creates buckets of this class, whether their data is kept or deleted on release, and the driver's own parameters.

**Use when:**
- You need buckets ordered by kind, portable across object stores.

**Not for:**
- Block or file storage — StorageClass.
- A bucket itself — Bucket.

**Works with:**
- Bucket — the buckets of this class.
- StorageCluster — the object store that serves them.

## Capability

### Capability (0.6.0)

**Purpose:** Names one discrete platform capability so architecture analysis can track, normalize, and gap-score it.

A single named thing a platform can do — e.g. workload placement, or secret rotation — kept as a curated fact rather than provisioned infrastructure. Capabilities move through a curation lifecycle — the `curation_state` property: `proposed`, `under_review`, `canonical`, `deprecated`; once canonical, other records bind to the capability's normalized handle instead of free-text names, so the same capability spelled five ways converges onto one record. Nothing is ever built from a Capability — it is knowledge about the platform, not a resource in it.

**Use when:**
- You need to track which architectural capabilities a platform has, is missing, or has duplicated across teams.
- You need many differently-worded mentions of the same capability to converge onto one canonical name.

**Not for:**
- The vocabulary term a capability normalizes onto — that is TaxonomyTerm (the authority); Capability is the observed thing being normalized.
- A provider's concrete operation vocabulary (create-volume, allocate-address) — that lives as provider-capability terms under TaxonomyTerm, not here.

**Works with:**
- TaxonomyTerm — the canonical taxonomy a capability is mapped onto (normalized_to).
- Capability — capabilities depend on other capabilities, forming the capability map.

## ConnectionProfile

### ConnectionProfile (0.6.2)

**Purpose:** Captures a host interface's desired network configuration — addressing, routes, DNS, bond/bridge/VLAN membership — as declarative state a provider applies.

What a host interface's network configuration should be, in NMstate's own schema: the opaque body is `desired_state`, interpreted against the pinned `nmstate_schema_version` it declares — the profile does not re-describe NMstate's fields. A NetworkManager-family provider applies it (a configuration-management engine, Kubernetes-NMState); the state read back from the host is published, and a difference between desired and discovered is drift. It replaces per-tool host-network variable files with one governed record per interface.

**Use when:**
- You need host interface config (static addressing, routes, VLANs on a bond) declared once and converged by automation.
- You need drift in host networking detected from data, not by logging into hosts.

**Not for:**
- The interface device itself — NetworkInterface; the profile configures a device that type inventories.
- BIOS settings — the host's `firmware` element and, for vendor attribute sets, a Provider Class under Machine.BareMetalHost.

**Works with:**
- NetworkInterface — the adapter or port the profile applies to.
- VLAN — the segments the configured VLANs and sub-interfaces ride.

## Container

### Container (2.0.0)

**Purpose:** Declares one container workload — image, resources, environment, mounts, ports — for a provider to run.

A single containerized workload: the `image` it runs, the `resources` it needs (`cpu` as a number of cores — 0.5, 2 — never a millicore string, plus `memory`), its environment and mounted paths (`process.env`, `process.mounts`), and its exposed ports (`network.ports`). It runs either on a cluster or directly on a host (e.g. rootless podman). Secrets never appear inline — anything sensitive in env or mounts points at a CredentialRef instead. The image is an object either way: the inline form wraps the OCI string as `image.reference` (optionally pinned by `image.digest`), or `image` is a reference into governed image data, which is what lets change-impact analysis find every container affected when a base image is patched.

**Use when:**
- You need to run a specific image with declared resources, environment, and ports on a cluster or a host.
- You need workload records that secret-handling rules and image blast-radius analysis can reason over.

**Not for:**
- A multi-part application (several containers and/or systemd units behaving as one thing) — that is Workload, which references containers as constituents.
- The image itself as a fact (digest, bill-of-materials anchor) — that is SoftwareImage; the container runs an image, it is not the image.
- A one-shot automation task with a bounded runtime — that is Job.

**Works with:**
- KubernetesCluster / Machine.BareMetalHost — exactly one of them is where the container runs.
- CredentialRef — every secret the container consumes, by reference only.
- SoftwareImage — the digest-identified image the container runs; the anchor for vulnerability analysis.
- Database — connection outputs the container binds to.

## CredentialRef

### CredentialRef (0.10.0)

**Purpose:** Points at a credential held by an issuing provider — which credential, held where, at what assurance — without the value ever entering the model.

A reference to a secret, never the secret. It names the kind of credential (the required `credential_type`), the issuer that holds it (`issuer_ref`), the provider-side path it resolves at (`secret_path`), its `scope` — an object saying what it may operate on — and the minimum assurance the consumer requires (`required_assurance`). At realization the issuer resolves it and delivers the value directly to the authorized consumer — the value never passes through the model, audit, source control, or logs. What IS recorded: that it resolved, which version, and when it was first retrieved.

**Use when:**
- You need any resource (a container, a service, a BMC, a bind account) to consume a secret without the secret appearing in data.
- You need audit facts about credential resolution and first retrieval, without exposure.
- You need consumers to demand a minimum assurance level and have weaker issuers filtered out before binding.

**Not for:**
- The identity that authenticates with the credential — Identity.Person / Identity.ServiceAccount; an identity references its credentials, this is the credential side.
- Storing an actual password, key, or token anywhere — no type is for that; the value lives only with the issuer.

**Works with:**
- Identity.Person / Identity.ServiceAccount — whose credential this is. The identity states it; the credential never names its holder (register row 193).
- Container / Workload / FileShare — consumers that reference it from env, mounts, or config.
- Machine — local accounts that accept an `ssh_key` credential's `public_key` (`authorized_keys`).

## DHCPScope

### DHCPScope (0.12.0)

**Purpose:** Declares a subnet's DHCP configuration — dynamic pools, options, lease time — as the neutral surface any DHCP provider serves.

One subnet's DHCP setup: the required `subnet` CIDR, the dynamic ranges leased from — `pools` here (start/end pairs; the allocation-side IPAddressPool calls its ranges `ranges`) — common `options` (router, dns_servers, domain_name), and `lease_time`. Reservations are not authored here — they are derived: every statically-allocated address record bound to an interface projects into this scope's reservation list, so the fact that an address belongs to a MAC lives in exactly one place. The DHCP server software is a provider; this record is what it renders its config from.

**Use when:**
- You need a subnet's dynamic ranges and options declared portably, independent of which DHCP server serves them.
- You need static reservations to fall out of address records automatically instead of being maintained twice.

**Not for:**
- Allocation-side accounting of a range (who holds which address, is it exhausted) — IPAddressPool; the scope is service-side config. The two overlap on ranges by design, and both document it.
- One address or reservation — IPAddress with static allocation; it projects into the scope.

**Works with:**
- IPAddress — the address records whose static allocations project into reservations.
- AddressService — the operated service serving this scope, and the one record that says where it runs.

## DNSZone

### DNSZone (0.7.2)

**Purpose:** Declares an authoritative DNS zone — its name, role, and records — independent of the software serving it.

One DNS zone — its required `zone_name`, e.g. example.com — with its authoritative role spelled `zone_type` (`primary`, `secondary`, `stub`, `forward`) and, optionally, its resource `records`. The serving software (BIND, directory-integrated DNS, a cloud DNS) is a provider. Once realized, the zone's nameservers are published. One asymmetry is a documented open decision: records here are authored inline, while the DHCP side derives its reservations from address records.

**Use when:**
- You need zones inventoried with their authoritative role and their serving relationships.
- You need zone data declared portably so the serving software can change without the model changing.

**Not for:**
- The DNS service as a running dependency — AddressService; the zone is data, the service is what stops and starts.
- The address facts behind A/PTR entries — those originate on IPAddress records; the zone holds the name-side projection.

**Works with:**
- DirectoryService — when a directory service serves the zone.
- AddressService — the operated DNS capability answering for the zone.

## Database

### Database (0.11.0)

**Purpose:** Declares a managed relational database instance and publishes the connection facts other resources bind to.

The request for a database: engine (e.g. postgres), a version that may be concrete (16) or an abstract channel the provider resolves (latest, lts), and the required `resources` sizing — `cpu` as a string (`500m` or `2`), with `memory` and `storage` as sizes like `16GB`. Once realized, it publishes host, port, and connection details that applications bind to, plus the concrete version provisioned — so a latest at request time is still an auditable fact afterwards. Where it runs (a VM, a cluster, a managed service) and which volume holds its data are first-class edges, not prose.

**Use when:**
- You need a database provisioned to a declared engine, version, and size, with its connection surface published for consumers.
- You need the database's backing volume and host in the graph so ordering (volume before database, database before app) is derivable.

**Not for:**
- The volume storing the data — Volume; the database references it.
- The secret material for connecting — that belongs with CredentialRef (the current sensitive connection outputs are a known open decision).

**Works with:**
- Volume — the persistent volume backing the data directory.
- Machine / KubernetesCluster — where the database runs, when self-hosted.
- Workload / Container — the consumers that bind to its connection outputs.

## DirectoryService

### DirectoryService (0.9.0)

**Purpose:** Models the directory server — LDAP and optionally Kerberos — that identities authenticate against and services bind to.

The identity directory as a running server: which `protocols` it serves — required; `ldap`, `ldaps`, `kerberos` — its `realm` and `base_dn`, and its role in a replication topology, spelled `replication_role` (`primary`, `replica`, `standalone`; a replica depends on its primary). Consumers get endpoints once realized — the LDAP URL, the Kerberos KDC, the base DN to bind under. The server is distinct from the identity data in it: people, groups, and service accounts are their own records; an integrated identity suite realizes this server plus DNS zones.

**Use when:**
- You need services and hosts that authenticate against the directory to depend on it, so it stops last among them.
- You need the directory replication topology (primary/replica) explicit for recovery planning.

**Not for:**
- The identities inside — Identity.Person / IdentityGroup / Identity.ServiceAccount.
- The DNS zones a directory suite serves — DNSZone; related, but its own record.
- The bind credential — CredentialRef.

**Works with:**
- Machine.VM / Machine.BareMetalHost — where the directory runs.
- IdentityGroup — external groups sourced from this directory.
- Workload — services that use the directory.
- DNSZone — zones served when DNS is directory-integrated.

## FileShare

### FileShare (0.8.1)

**Purpose:** Declares a file-sharing service and its exported shares — who may reach which path over which protocol.

A file server's sharing surface: the protocol (SMB today, extensible to NFS), the exported shares with their paths and access rules, and the directory service that authenticates the principals named in them — membership stays in the directory, referenced not copied. Share-level knobs the model doesn't type ride through a passthrough field the provider serializes (e.g. into smb.conf). Once realized, the reachable share URI is published.

**Use when:**
- You need network file shares — their paths, access lists, read-only flags — governed as data rather than living only in a config file.
- You need share authentication tied to the directory service that holds the principals.

**Not for:**
- The local storage behind the share path — Volume.ZFS / Volume; the share exposes storage, it isn't the storage.
- The identity data of who may connect — DirectoryService holds it; shares reference principals.

**Works with:**
- DirectoryService — authenticates the share principals.
- Volume — the underlying storage the shares expose.
- Machine.BareMetalHost / Container — where the file service runs.
- CredentialRef — service credentials (e.g. a keytab), by reference.
- Machine — machines whose guest mounts an export (their `mounts`, which declare the edge).

## FirmwareRelease

### FirmwareRelease (0.2.0)

**Purpose:** Records a firmware release as a fact — the thing a device runs, and the subject its software bill of materials describes — so one advisory about a release reaches every device that runs it.

One firmware release, identified by who makes it, the device model it is for and its version, each written exactly as a device reports it. It is knowledge about the estate, never provisioned. Nothing ties it to a device by a stored edge: a device already states its maker, its model and the firmware version it runs, and a device that states the same three values runs this release. So twenty switches on one release share one record, and a device that is updated stops matching the old release without anyone editing either record. What is inside the release is not listed here: a SoftwareBillOfMaterials describes it and lists its components, one today for most devices and many where a maker publishes a full list.

**Use when:**
- You need every device tied to the exact firmware release it runs, deduplicated across the fleet.
- You need the subject a firmware bill of materials hangs from: release ← document → packages → vulnerabilities.

**Not for:**
- The device — NetworkSwitch, NetworkGateway, WirelessAccessPoint and the other device classes state the version they run; this is the release as a fact.
- A container or operating-system image — SoftwareImage, identified by its digest.
- The firmware file itself — a binary identified by its digest is an image. This record names a release and holds no digest, and one file a maker ships for several models is one release per model.
- A component inside the release — SoftwarePackage, listed by the release's SoftwareBillOfMaterials.
- A host's boot firmware settings — the Machine `firmware` element.

**Works with:**
- NetworkSwitch, NetworkGateway and WirelessAccessPoint — the devices that run a release, matched by the maker, model and firmware version each one states.
- SoftwareBillOfMaterials — the document that describes the release and lists its components.

## GPU

### GPU (0.8.5)

**Purpose:** Inventories a GPU or accelerator — physical card, whole-GPU passthrough, or a vGPU/MIG partition — as a component of its host or guest.

One GPU as a component record. The same type covers three shapes, distinguished by device_class: the physical card installed in a host, a whole card passed through to a guest, and a partition (a vGPU or MIG slice) carved from a physical card — a partition points at its parent physical device. Attributes are discovered facts. Identity facts — model, location (slot or instance id), serial, manufacturer — nest under the `identity` block, not at the top level; `memory` is an object whose size is a whole-number quantity like 48GB. The type publishes no runtime binding surface because nothing binds to a GPU record directly — schedulers bind through the host or guest.

**Use when:**
- You need GPU inventory across hosts — which cards, where, with what memory and architecture.
- You need the passthrough/partition chain (guest slice → physical card → host) traversable for maintenance impact.

**Not for:**
- CPU sockets — Processor.
- Requesting GPU capacity for a workload — that is placement against advertised capability (e.g. KubernetesNodePool capabilities), not a GPU component record.

**Works with:**
- Machine.BareMetalHost — the host the physical card is installed in.
- Machine.VM — the guest a passthrough or partition is presented to.
- GPU — parent_device: the physical card a partition is carved from.

## Grouping

### Grouping (0.3.4)

**Purpose:** Declares a grouping — the native anchor other things bind to: a membership criterion, the obligations members inherit, and the opaque subject bindings an authorization engine evaluates.

A named set of things with a rule for what belongs in it. A tenant is a grouping with an isolation obligation; an authorization is a grouping that grants a stake. A plain Grouping is an advisory set — a deployment, a team's resources. Only an advisory grouping may select members by a rule over other fields.

**Use when:**
- You need to name a set of resources so policy, cost or drift can address them together.

**Not for:**
- A tenant boundary — Grouping.Tenant.
- A cross-tenant grant — Grouping.Authorization.

**Works with:**
- Grouping.Tenant and Grouping.Authorization — the Types that narrow it.
- Any resource — a member by criterion.

### Grouping.Authorization (0.3.1)

**Purpose:** One grouping permitting another to use something it holds. The grant is a record with its own identity and lifecycle, so it can be found, audited, time-bounded, and withdrawn.

Permission for the members of one grouping to use resources held by another — who granted it, who received it, which resources, what they may do, and until when. Usually two tenants; the same record covers any pair of groupings that isolate. Withdrawing it does not seize anything: every dependent entity moves to review, and a human or policy decides whether to re-authorize, release, or migrate.

**Use when:**
- A relationship needs to cross a boundary that is otherwise closed — most often two tenants
- A shared resource is used by a grouping that does not hold it
- An allocation is carved from a pool another grouping holds
- Members of a federation share resources while staying independent

**Not for:**
- Deciding who may act inside a tenant — external RBAC owns that (ADR-008)
- Resource types that waive the per-grant requirement by standing declaration (`publicly_stakeable` / `publicly_allocatable`, CTX-008) — those need no grant at all
- Ownership transfer. A grant never moves ownership; it permits use

**Works with:**
- Grouping.Tenant — the usual pair of boundaries a grant spans
- The required-grant set (CTX-005) — derived from a request's edges and diffed against these

### Grouping.Tenant (0.2.1)

**Purpose:** The ownership and isolation border. Every record in the model carries a tenant_uuid pointing at one of these, and it is the referent that ownership, cost attribution, audit scope, drift accountability, and policy scope all resolve against.

A tenant. A thing belongs to exactly one at a time, and that is a structural lock rather than a convention — crossing the border is a deliberate, recorded act, not a default. Tenants may nest: a child keeps its own resources and its own isolation, while the parent gets governance overlay, cost rollup, and audit aggregation across its children.

**Use when:**
- Something must have exactly one owner, and moving it between owners must be visible
- You need a boundary that cost, audit, drift, and policy all agree on
- You are modelling a business unit, a customer, or a team that owns infrastructure

**Not for:**
- Grouping without isolation — a cost centre, a project, a label. That is a plain Grouping, where a member may belong to many and enforcement is advisory
- Deciding who may act — external RBAC owns that (ADR-008); this decides what belongs to whom
- Permitting one tenant to use another's resources — that is Grouping.Authorization

**Works with:**
- Grouping.Authorization — the recorded exception that lets a relationship cross this border
- Every estate record — tenant_uuid resolves here (TEN-001/003, [D3])
- The governance matrix — isolation obligations are enforced over the derived member set

## IPAddress

### IPAddress (0.16.0)

**Purpose:** Makes a single IP address its own record — origin, interface binding, and allocation — so each address fact lives in exactly one place.

One IP address, bound to the interface it is configured on, with how it came to be — `allocation`: `static` (a fixed reservation — this IS the DHCP reservation; there is no second record), `dhcp` (leased), or self-assigned as `link_layer` or `random` (SLAAC/privacy). The `address` itself is CIDR with prefix length — 192.0.2.10/24, never a bare 192.0.2.10. A static record authors the address up front; a dynamic one gets its address filled in once observed. From this one record, projections are derived — a DHCP scope's reservation list, name-side entries — instead of the same fact being retyped per system.

**Use when:**
- You need address assignments tracked per interface with their `allocation` origin (`static`, `dhcp`, `link_layer`, `random`).
- You need one authoritative record that DHCP reservation lists and other projections derive from.
- You need to say which address is a machine's primary one (`role`); bindings read it here.

**Not for:**
- The range addresses come from — IPAddressPool.
- The subnet's DHCP service configuration — DHCPScope.
- The interface itself — NetworkInterface; the address attaches to it.

**Works with:**
- NetworkInterface — the interface the address is configured on.
- IPAddressPool — the pool the address was carved from.
- Machine.VM — consumers that request or bring addresses.

## IPAddressPool

### IPAddressPool (0.11.1)

**Purpose:** Makes an allocatable IP range a first-class record so allocation ownership and exhaustion are visible facts.

A range of addresses that individual address records are carved from: the required subnet `prefix` (CIDR), the allocatable `ranges` inside it (start/end pairs — this allocation-side name differs from a DHCP scope's `pools` by design), `exclusions` (gateway, broadcast, known statics), and how addresses leave it — `allocation_mode`: `dynamic` (leased), `static` (reserved ahead of time), or `mixed`. Once realized it reports totals — allocated, free, exhausted — the signal capacity and placement policies read before asking for another address. Same pattern as a storage pool feeding datasets: the pool is the source, the carved record depends on it.

**Use when:**
- You need to know which addresses are in play, who holds each, and when a range is close to exhausted.
- You need address allocation scoped to the one network segment the pool serves.

**Not for:**
- Service-side DHCP config for the subnet (options, lease time) — DHCPScope; the pool is intent-side inventory. The range overlap between the two is deliberate and documented on both.
- A single address — IPAddress, carved from this pool.

**Works with:**
- IPAddress — the records carved from the pool (allocated_from).
- VirtualNetwork — the segment the pool serves, read through its subnet.
- DHCPScope — the service-side projection of the same subnet.

## Identity

### Identity (1.3.3)

**Purpose:** Declares a subject the control plane authenticates and authorizes — a person or a service account — with the login, authentication source and credential reference every identity provider serves.

Who can act. An identity has a `login`, where it is `authenticated_by`, an optional `credential_ref` to the secret that proves it, and a `status`. It is the subject side of the RBAC bridge: a Grouping's subject bindings name identities, and the function-capability matrix says what those identities may do. Modelled on SCIM's User so a directory, an IdP and a cloud IAM all fill it the same way.

**Use when:**
- You need a person or a service account as a first-class subject that groupings can bind and audit records can name.
- You need identities portable across directories and identity providers by the SCIM vocabulary.

**Not for:**
- A set of identities — IdentityGroup.
- The secret itself — CredentialRef holds the reference; custody stays with the store.
- What an identity may do — Grouping subject bindings and the function-capability matrix.

**Works with:**
- IdentityGroup — groups this identity belongs to.
- Grouping — bindings that grant this identity access to resources.
- CredentialRef — the credential that authenticates it.
- DirectoryService — the directory that authenticates it.

### Identity.Person (0.8.0)

**Purpose:** Models a human account — the actor that gets authenticated, authorized, and audited.

One human's identity: its `login`, plus email, status, and how they authenticate (the built-in provider by default, or a directory/IdP when federated). It carries no secret material — a password or key is referenced through a CredentialRef, never stored. Every audited action and role assignment points back at this record's stable actor id.

**Use when:**
- You need human accounts as records that role assignments and audit trails reference.
- You need a federated user tied to their external IdP subject without copying the IdP's data.

**Not for:**
- Automation, agents, or API-key holders — Identity.ServiceAccount.
- The credential itself — CredentialRef; a person references credentials, never contains them.
- The directory server — DirectoryService is the server; this is one identity in it.

**Works with:**
- IdentityGroup — memberships that drive role binding.
- CredentialRef — the person's credentials, by reference.
- DirectoryService — the external authenticator when federated.

### Identity.ServiceAccount (0.8.0)

**Purpose:** Models a non-human account — automation, an agent, a provider integration — as an authenticated, auditable actor.

An account for something that is not a person: a pipeline, an agent, an integration holding an API key. Like a person it has a required `login`, an authenticator, and referenced-only credentials; unlike a person it declares an `owner_ref` — the person or group accountable for it. Its stable actor id is what role assignments and audit records bind to.

**Use when:**
- You need automation to authenticate with its own identity instead of borrowing a person's.
- You need every non-human credential holder to have a named accountable owner.

**Not for:**
- A human account — Identity.Person.
- The API key or token itself — CredentialRef, referenced not stored.

**Works with:**
- Identity.Person — the accountable owner.
- CredentialRef — the account's key/token, by reference.
- IdentityGroup — memberships that grant it roles.

## IdentityEscrow

### IdentityEscrow (0.6.0)

**Purpose:** Declares which identity state survives a host's re-realization — captured before the wipe, restored as part of converge — without the secret material ever entering the model.

Some machines are routinely wiped and rebuilt, but parts of their identity must not die with the disk: a remote-access enrollment, an application session, a device certificate. This record is the contract for that state. It lists the items to escrow, when each is captured (at registration, before a wipe) and when it is restored (on re-realization), and whether restore is required for the rebuild to count as converged. Each item points at a credential reference — the escrow store holds the material; the model only ever holds the pointer and the capture/restore evidence. Because the escrow is bound to the host's stable entity UUID rather than to any one installation, a re-imaged machine gets its identity back by contract, and a brand-new machine can never silently claim another machine's identity.

**Use when:**
- A host is periodically re-imaged or replaced and named identity state must survive the rebuild by contract, not by operator memory.
- You need one legible allowlist of what persists across a wipe — everything else dying by default.
- You need restore to gate convergence: a rebuilt host with a required item unrestored is visibly not converged, never silently identity-less.
- You need decommission of an identity-bearing host to force an explicit, audited disposition of its escrowed identity (destroy or transfer).

**Not for:**
- The credential reference itself — that is CredentialRef; an escrow item wraps one, it does not replace it.
- General backup or data protection of a host's contents — this carries identity state only, not data-migration payloads.
- The identity that acts in requests — that is the Access family's Identity types (Identity.Person / Identity.ServiceAccount); an escrow preserves identity state across realizations, it is not itself an actor.

**Works with:**
- CredentialRef — the custody leg each escrowed item wraps; the escrow store is the issuer.
- Machine.BareMetalHost — the typical host entity whose re-realization triggers restore.
- Identity.ServiceAccount — the acting identity an escrowed credential may authenticate.

## IdentityGroup

### IdentityGroup (0.6.2)

**Purpose:** Models a group of identities — native or mirrored from a directory — that role bindings and memberships resolve through.

A named set of person and service-account identities, keyed by its required `handle`. Two sources — the required `source` property: a `built_in` group owns its `members` list locally; an `external` group mirrors a directory/IdP group and is referenced, never copied — membership stays authoritative in the directory. Access-control machinery binds roles to groups rather than to individuals, so joining or leaving a group is the whole access change.

**Use when:**
- You need role assignments to bind to a set of identities instead of to individuals.
- You need a directory (LDAP/IdP) group represented in the model without duplicating its membership.

**Not for:**
- The directory server that hosts an external group — DirectoryService.
- The secret an account authenticates with — CredentialRef; groups hold identities, never credentials.

**Works with:**
- Identity.Person / Identity.ServiceAccount — the members, for built_in groups.
- DirectoryService — the source of an external group's membership.

## Job

### Job (2.0.0)

**Purpose:** The source of truth for executions — start, stop, track, and inspect a run of anything as one governed object, with results readable and every transition sealed.

A Job is one run. Starting something means submitting intent for a Job bound to a definition; stopping it is a change request against the Job; inspecting it is reading the record (current execution state, results) and walking its seals (who started it, why, what each transition was). Discovery runs, automation runs, and operational actions (power on a host) are all Jobs — one lifecycle, one retention family, one query surface.

**Use when:**
- You start or stop an execution of anything — the governed alternative to a bespoke verb API (udlm#330)
- You need what's-running-now against a resource (blast radius gains the mid-flight dimension as a plain query)
- You need a run's results as readable state for dependent steps or readiness gates

**Not for:**
- The definition of WHAT can run (Automation.* classes — offered, not executed)
- Run HISTORY beyond current state (the ledger's — a Job record makes state claims only)

**Works with:**
- Automation.OSPatch — a definition this executes (executes_definition)
- Automation.OSPatch.EngineBlue / EngineGreen — the engines a provider realizes the run through

## KubernetesCluster

### KubernetesCluster (3.0.1)

**Purpose:** Declares a managed Kubernetes cluster — release and network ranges — as one provisionable intent; its node pools are KubernetesNodePool records contained by it.

The request for a control plane: which release and what internal network ranges it uses. The nodes come as separate KubernetesNodePool orders contained by the cluster, so a cluster with its pools is a composition of records, never one record. A provider (e.g. hosted control planes behind a management hub) turns this into a running cluster and publishes back the API URL, console URL, and admin access that everything deployed onto the cluster then uses. Namespaces, quotas, node pools, and workloads all hang off a cluster record.

**Use when:**
- You need to request a new Kubernetes cluster with a declared release rather than hand-building one; the pools follow as KubernetesNodePool orders.
- You need cluster-scoped resources (namespaces, node pools) to have a single parent record they cannot outlive.

**Not for:**
- A distributed storage cluster (Ceph and kin) — that is StorageCluster; this type is the container-orchestration platform.
- A group of nodes — that is KubernetesNodePool, always, whether ordered with the cluster or later (ruling 072).

**Works with:**
- KubernetesNamespace — the isolation boundaries carved inside the cluster.
- KubernetesNodePool — homogeneous slices of the cluster's node capacity.
- VirtualNetwork — the network the cluster is realized onto.
- Container — the workloads scheduled onto the cluster.
- Workload (service_kind fleet_manager) — the fleet manager above this cluster: contained_by when hub-provisioned, depends_on (`uses`) when imported.

## KubernetesNamespace

### KubernetesNamespace (2.0.0)

**Purpose:** Declares the isolation boundary inside a cluster that workloads are placed into and tenancy binds to.

What Kubernetes calls a Namespace (and some distributions overlay as a project): a named partition of a cluster that workloads live in. Its `name` is required and authored as intent — the same name is published back at realization alongside the platform UID. It is owned by one tenant (the record's `tenant_uuid`; another tenant using it holds a stake), references its cluster (`cluster_ref`), carries `labels` and `annotations`, and cannot outlive its cluster. Providers and placement policies use it to answer which namespace a request lands in.

**Use when:**
- You need workloads partitioned per tenant, team, or environment inside a shared cluster.
- You need quota and placement policy to operate on a governed namespace record, not an ad-hoc string.

**Not for:**
- The cluster itself — KubernetesCluster.

**Works with:**
- KubernetesCluster — the cluster the namespace exists within.
- Container / Workload — workloads placed into it.

## KubernetesNodePool

### KubernetesNodePool (2.0.0)

**Purpose:** Declares a homogeneous slice of a cluster's node capacity — shared hardware traits, labels, taints — that placement matches workloads against.

A named group of like nodes in a cluster — its `name` is required: how many (`node_count`), what they offer — `capabilities`, where advertisements are structured objects, not booleans (`gpu` carries available/models/count_per_node, beside `architecture` and `memory_tier`) — what `labels` they carry, and what `taints` a workload must tolerate to land there. Placement reads the capability advertisements to match a workload's requirements to a pool. Cloud platforms call this a node pool or machine set.

**Use when:**
- You need GPU or otherwise-special nodes grouped so only workloads that need (and tolerate) them land there.
- You need placement to select capacity by declared capability (architecture, memory tier) rather than by node names.

**Not for:**
- The cluster — KubernetesCluster; it carries no pools of its own (ruling 072).
- One physical machine — Machine.BareMetalHost; a pool is a cluster-level grouping, not a host record.

**Works with:**
- KubernetesCluster — the cluster the pool belongs to.
- KubernetesNamespace — namespaces whose workloads schedule onto pools.

## Location

### Location (0.7.0)

**Purpose:** Names a physical place — site, room, rack, bench — that resources sit in, nesting into a containment hierarchy.

A physical place, at whatever granularity is useful: a site contains rooms, a room contains racks, a rack has positions. Equipment declares where it sits by a located_in edge to one location, at whatever precision is known; everything contained in that equipment is where it is, derived up the containment chain and never stored. A thing with no such edge up its chain has no place, which is a finding, not a default. Location-scoped concerns like cooling or a shared uplink attach at the right level of the hierarchy. Power is not carried here — each host declares its own power-feed edges, because two hosts in one rack can draw from different feeds.

**Use when:**
- You need to record where equipment physically is, down to a rack position.
- You need placement intent for a VM or workload to select among existing places.

**Not for:**
- Failure or locality domains for placement constraints (zone, power domain, rack-as-failure-domain) — that is Topology: put resources IN Locations, constrain placement AGAINST Topology.
- Power sources — PowerFeed, referenced per host, not per location.

**Works with:**
- Location — the parent place this one nests inside.
- Machine.BareMetalHost, NetworkSwitch, NetworkGateway, WirelessAccessPoint, Printer, PowerFeed, UPS — the equipment that declares its location by a located_in edge; nothing is placed by inference from power or network.
- Topology — the failure-domain view of the same physical reality.

## LogShipper

### LogShipper (0.10.3)

**Purpose:** Declares the outcome that a resource's logs reach a log store, without saying anything about how.

A statement of outcome: logs from one resource (a machine, a BMC, a switch, a gateway or a cluster, named by a `contained_by` edge) reach a log store (the `sink` edge), filtered by `source` and a `filter` criterion, and tagged with the resource's identity. The protocol is chosen by the Type: Syslog or OTLP. The consumer never sees the mechanism; whether a provider satisfies it with an automation-managed agent, a device setting or a cluster forwarder is the provider's business, and swapping mechanisms changes nothing in this record. Realized state reports whether shipping is healthy and when the store last heard from the target, which drives staleness detection.

**Use when:**
- You need logs-from-resource-X-land-in-the-store as a declared, checkable fact per resource.
- You need shipping health and last-delivery time surfaced for drift and staleness detection.

**Not for:**
- The log store itself — that is LogStore; this class binds to it.
- Metrics or trace collection — not covered; this class is logs.

**Works with:**
- Machine / BMC / NetworkSwitch / NetworkGateway / KubernetesCluster — the resource whose logs are shipped.
- LogStore — where the logs go; its published intake is what the shipper binds.

### LogShipper.OTLP (0.1.4)

**Purpose:** Ships a resource's logs over OTLP.

A LogShipper that speaks OTLP: which encoding and whether to compress. The endpoint is not here; it comes from the LogStore's published OTLP intake.

**Use when:**
- The sender is an OpenTelemetry Collector or SDK exporter.

**Not for:**
- Senders that speak syslog — LogShipper.Syslog.

**Works with:**
- LogStore — whose `intake` must offer `otlp`.

### LogShipper.Syslog (0.2.2)

**Purpose:** Ships a resource's logs over syslog.

A LogShipper that speaks syslog: which transport (TLS preferred) and which message format. What to send is the Base's `filter`. These are the settings RFC 9742 defines for a remote syslog destination, so a host agent, a BMC and a switch all read the same record the same way. The destination address is not here; it comes from the LogStore's published syslog intake.

**Use when:**
- The sender speaks syslog — a host agent, an appliance, a BMC or a switch.

**Not for:**
- Senders that speak OTLP — LogShipper.OTLP.

**Works with:**
- LogStore — whose `intake` must offer `syslog` over the same transport.

## LogStore

### LogStore (0.3.3)

**Purpose:** Declares a log store by what it accepts, how long it keeps it, and who may read it.

The request for a log store: how many days to keep messages by default, rules that keep some kinds longer or shorter or limit who reads them (authentication logs for a year, readable by security; debug lines for a week), which intake to offer (syslog over TLS, OTLP over HTTP, and so on), and which groups may read. Once realized, it publishes the address and port of each intake, and LogShipper records bind those. Which product stores the logs, and where its data lives, is the provider's business.

**Use when:**
- You need a central log store whose retention, intake and readers are declared and checkable.

**Not for:**
- Getting logs into it — that is LogShipper, one per source.
- Querying — not standardized across stores, so not modelled here.

**Works with:**
- LogShipper — its senders, bound to its published intake.
- Grouping — who may read.
- KubernetesCluster / Machine — where it runs.

## Machine

### Machine (4.0.0)

**Purpose:** Declares an OS-bearing machine — an image booted onto cpu, memory, disk and network — without saying whether it is a VM, a bare-metal host or a logical partition.

The most portable way to ask for a machine: how big, what image, which disks, what storage tier. Placement decides the form (VM, bare metal, LPAR) and the provider; policy fills what the form needs. A producer bound at any of the three forms must accept this order (class-tiers CLS-002 (c)).

**Use when:**
- You need a host and do not care whether it is virtual or physical.
- A rebuild after loss where the original form is not worth preserving.

**Not for:**
- A container (Container) or a Kubernetes cluster (KubernetesCluster) — neither can honor `guest_os`.
- When the form matters — order Machine.VM, Machine.BareMetalHost or Machine.LPAR.

**Works with:**
- Machine.VM, Machine.BareMetalHost, Machine.LPAR — the forms an order here resolves to.
- Volume and VirtualNetwork — what the realized machine attaches to.
- FileShare — the network shares its guest mounts (`mounts`).
- Volume — a local volume its guest mounts in place of a share (`mounts`, `volume_ref`).
- Bucket — the object-storage buckets its workloads use (`buckets`), each with a CredentialRef.
- CredentialRef — an SSH key a local account accepts (`authorized_keys`), when held by reference.
- KubernetesNodePool — the node pool a worker machine joined (`node_pool`).

### Machine.BareMetalHost (2.0.0)

**Purpose:** Models a physical machine as a managed asset — the box itself, whether or not anything is running on it yet.

One physical server: its identity (serial, model, asset tag), its aggregate capacity (CPU sockets and cores, memory, local storage), and its lifecycle state. It can sit unallocated in inventory before anything is deployed on it. Components like NICs can be modeled as their own records attached to the host; CPU, memory, and disk normally stay as rollup numbers on the host itself. Everything that runs — VMs, containers, storage daemons — ultimately sits on one of these, which makes it a central node in shutdown and startup ordering.

**Use when:**
- You need an inventory of physical servers, including ones not yet assigned to any workload.
- You need the dependency chain workload → host → power feed, so an outage or maintenance walk knows what stops when.
- You need per-host aggregate capacity (cores, memory, storage) for allocation decisions.
- you need host provisioning to be replayable intent — image, root device, boot MAC, power target — so a lost host rebuilds from the estate (the bare-metal leg of rehydration)

**Not for:**
- A virtual machine — that is Machine.VM; a host is hardware you can touch.
- The host's out-of-band management controller — that is BMC, its own record with its own address and power-control surface.
- Individual NICs, GPUs, or drives inside the host — those are NetworkInterface / GPU / StorageDevice records contained by the host.

**Works with:**
- PowerFeed — the power source the host draws from; roots the shutdown ordering.
- The host's own `firmware` element — the portable BIOS settings it converges to; vendor attribute sets are Provider Class data.
- NetworkInterface, StorageDevice, GPU, BMC — the host's components, as contained records.
- Machine.VM — the guests the host runs.

### Machine.LPAR (2.0.0)

**Purpose:** Declares a logical partition on a partitioned system as one provisionable Machine.

The request for a slice of a big partitioned server: how much processor capacity it is entitled to and whether it may borrow more, how much memory, which image, and how its disks and network are served. The provider (an HMC-managed Power system, a PR/SM-managed mainframe) activates the partition and reports its identifier and state.

**Use when:**
- You need an OS instance on a partitioned system and want to state entitlement rather than pick a frame.
- You are rebuilding an estate whose workloads run on Power or Z and need those hosts in the same graph as VMs and bare metal.

**Not for:**
- A VM on a hypervisor — that is Machine.VM.
- The partitioned system itself — that is Machine.BareMetalHost; the partition is contained_by it.

**Works with:**
- Machine.BareMetalHost — the frame that hosts the partition.
- Volume — the disks served through virtual I/O.
- VirtualNetwork — the network a virtual adapter attaches to.

### Machine.VM (6.0.0)

**Purpose:** Declares a virtual machine — sizing, guest OS, storage requirements, network attachments, placement — as portable intent any virtualization provider can realize.

The request for one VM: how big — a named size class (`instance_size`), or explicit `cpu` and `memory` in its place — what `guest_os`, what storage it needs (`storage` minima and a governed `storage_tier`), which disks it has (`disks`, on Machine), and which existing networks its NICs attach to (`networks`, each entry naming a `network_ref`). Placement is a selection of an existing location, not an invention. Once the provider builds it, the record carries realized facts back: IP addresses, hostname, provider handle. The hypervisor (KubeVirt, libvirt, a cloud) is a provider detail, never part of the type.

**Use when:**
- You need to request a VM with declared size, OS, storage requirements, and network attachments, portable across hypervisors.
- You need VM records in the dependency graph so ordering (host before VM, VM before its services) is derivable.
- You need a VM's addresses to reference existing IPAddress records rather than duplicate them.

**Not for:**
- The physical machine it runs on — Machine.BareMetalHost.
- A containerized workload — Container; the VM carries a full guest OS.
- The vNIC as a device record — that is NetworkInterface with a virtual device_class; the VM's networks list declares attachment intent, not device inventory.

**Works with:**
- VirtualNetwork — the networks the VM's NICs attach to.
- Volume — the consumable volumes realizing its `disks` entries.
- Location — where the VM is placed (selected from existing places, policy-governed).
- IPAddress — pre-allocated addresses the VM consumes.

## NetworkGateway

### NetworkGateway (0.10.0)

**Purpose:** Models the network edge — routing, NAT, and firewalling between segments and to the outside — as a node the graph can reason about.

The router/firewall at the edge of a network: which functions it provides (routing, NAT, firewall, VPN) and which segments it connects, each segment referencing the VLAN it rides. The vendor box or software (a firewall distribution, a vendor firewall appliance) is a provider. Detailed routing tables and firewall rulesets are not modeled — the portable surface is functions and segments; once realized it publishes the external address it presents.

**Use when:**
- You need what connects this network to the outside as an explicit node with its segments.
- You need segment boundaries (LAN, DMZ, mgmt) and their VLANs recorded at the edge that routes between them.

**Not for:**
- An L2 switch — NetworkSwitch; the gateway is the L3 edge.
- Service-level L4/L7 traffic entry (the Kubernetes Gateway API sense) — that is the adopted naming ancestor, but this type is the broader network edge; application ingress belongs to the platform.
- Handing out addresses on its segments — DHCPScope / AddressService.

**Works with:**
- VLAN — each gateway segment rides a referenced VLAN.
- DHCPScope — scopes serving the segments the gateway routes.
- NetworkSwitch — the fabric behind the edge.

## NetworkInterface

### NetworkInterface (0.17.3)

**Purpose:** Models every kind of network interface — physical NIC, virtual NIC, SR-IOV slice, bond, bridge, and switch port — as one traversable device type.

One network interface, of any kind: device_class says whether it is a physical NIC, a fully virtual interface (virtio/veth), a whole-NIC passthrough, a partition carved from one physical NIC (an SR-IOV VF or VLAN sub-interface, pointing up at its parent), or a composite built from many members (a bond or a bridge, pointing down at its members). The same type also serves switch ports. Identity facts — the MAC address (`mac_address`), location, serial, model — nest under the `identity` block, not at the top level. A physical interface carries a connects_to edge to its discovered peer port, which is what makes host → NIC → switch port → switch a walkable path. VLAN membership is declared by referencing VLAN records, never by retyping raw tags.

**Use when:**
- You need the full host interface stack — NICs, bond, bridge, sub-interfaces — as records whose parent/member links mirror reality.
- You need host-NIC-to-switch-port cabling (LLDP-discovered) in the graph for impact analysis.
- You need a port's VLAN membership (native/tagged) declared against shared VLAN records.

**Not for:**
- The attachment point guests plug into — VirtualNetwork; a bridge here is the device, the VirtualNetwork is the workload-facing network on top of it.
- The desired configuration applied to an interface (addressing, routes, DNS) — ConnectionProfile configures the device this type inventories.
- The VLAN segment itself — VLAN; interfaces are members of a segment, they don't define it.

**Works with:**
- Machine.BareMetalHost / NetworkSwitch — what contains the interface (host NIC vs switch port).
- NetworkInterface — parent_device, lower_layer, and connects_to: partition parentage, bond/bridge membership, cable adjacency.
- VLAN — the segments the port is a member of.
- ConnectionProfile — the declarative config realized onto this interface.

## NetworkSwitch

### NetworkSwitch (0.14.0)

**Purpose:** Models a physical network switch as a managed asset — the fabric peer of a bare-metal host, with its ports as contained interface records.

One physical L2/L3 switch: chassis identity keyed by its LLDP chassis id (normally the chassis MAC — stable and discoverable), a port rollup — the `ports` object (count, predominant speed) — and its management VLAN by reference (`management_vlan_ref`; the switch record carries no management address of its own — addresses live on its interface records). Identity facts — the `chassis_id`, serial, model, manufacturer, system name — nest under the `identity` block, not at the top level. Its individual ports are not a separate type — they are NetworkInterface records contained by the switch, the same type host NICs use, which is what lets a cable be a single edge between two interface records. A switch can enter the model as discovered (via LLDP) before being formally adopted; vendor specifics stay with the provider.

**Use when:**
- You need the switching fabric in the dependency graph so connectivity-outlives-compute is derivable in shutdown ordering.
- You need per-port records (VLAN membership, host adjacency) on real switch hardware.
- You need brownfield discovery — switches found via LLDP, then adopted.

**Not for:**
- A software bridge on a host — NetworkInterface with device_class bridge.
- The routed/NAT edge — NetworkGateway.
- The VLAN segments themselves — VLAN; the switch carries segments, it doesn't define them.

**Works with:**
- NetworkInterface — its ports, and the host NICs those ports connect to.
- PowerFeed — the power the switch draws; UPS-backed fabric stops last.
- VLAN — segments carried on the fabric, including the referenced management VLAN.

## PowerFeed

### PowerFeed (0.11.0)

**Purpose:** Models a power source — utility circuit, UPS, PDU, generator — as the root that shutdown/startup ordering of everything drawing from it hangs on.

One source of power feeding equipment. Hosts and switches declare which feed they draw from, so what loses power when a UPS drains is a graph walk, not tribal knowledge. For UPS feeds it carries live status (online, on-battery, low-battery), battery charge, and estimated runtime — the facts an automated graceful shutdown triggers on. Rated `capacity` (watts, voltage, phases) and `redundancy` — the enum `none`, `n_plus_1`, or `2n`, not a boolean — are declared up front.

**Use when:**
- You need equipment tied to its actual power source so a UPS on-battery event can drive an ordered shutdown of exactly what that UPS feeds.
- You need rated capacity and feed redundancy recorded per circuit/UPS/PDU.

**Not for:**
- The place equipment sits — Location; a rack is a place, a feed is a power source, and the two vary independently.
- Powering one host off — that action targets the host's BMC control surface, not the feed.

**Works with:**
- Machine.BareMetalHost — hosts declare depends_on the feed(s) they draw from.
- NetworkSwitch — a UPS-backed switch outlives hosts in a shutdown; connectivity goes last.
- Job — the shutdown job a feed's on-battery status triggers.

## Printer

### Printer (0.1.0)

**Purpose:** Models a network printer or multifunction device as a managed asset — an embedded computer with its own firmware, so its exposure to an advisory can be judged like any other device's.

One printer or multifunction device: who made it, its model and serial number, the UUID it states for itself, the firmware version it runs and where it stands. It carries no queues, trays, supplies, jobs or scan destinations; those belong to the device and its print service, which is the provider. It enters the model as discovered, from what the device answers when asked to describe itself, and is then claimed and placed like a switch.

**Use when:**
- You need every device that runs firmware inventoried with its version, so an advisory about that firmware can be matched to the devices that run it.
- You need the printers on a network recorded with a stated place and owner, the same way switches and hosts are.

**Not for:**
- A print server or spooler that runs on a host — a Workload on a Machine.
- A print queue, a job or a driver — provider configuration, not a UDLM entity.
- The network interfaces of the printer — not modeled in 0.1.0; its address is the management_address output.

**Works with:**
- Location — where it stands.
- FirmwareRelease — the firmware it runs, matched by the maker, model and firmware version it states. No edge is stored.

## Processor

### Processor (0.7.5)

**Purpose:** Inventories a CPU — a physical socket or a vCPU presented to a guest — as a first-class component when the host rollup is not enough.

One processor as its own record: `cores` (required), `threads`, `architecture`, and its clock as `max_speed_mhz`. Identity facts — model, location (the socket designation), serial — nest under the `identity` block, not at the top level. Most estates only need the aggregate CPU numbers already carried on the host; this type exists for when a socket must be individually addressable (asset tracking, heterogeneous sockets). device_class distinguishes the physical socket from a virtual CPU presented to a guest. Nothing binds to a processor at runtime, so it publishes no outputs — it is inventory.

**Use when:**
- You need per-socket inventory (exact model, position, serial) beyond the host's aggregate core/thread rollup.
- You need virtual CPUs presented to a guest tracked as components.

**Not for:**
- Ordinary capacity accounting — the cpu rollup on Machine.BareMetalHost covers that without per-socket records.
- GPUs and accelerators — GPU.

**Works with:**
- Machine.BareMetalHost — the host the socket is installed in, which carries the reconciled rollup.
- Machine.VM — the guest a virtual CPU is presented to.

## SoftwareBillOfMaterials

### SoftwareBillOfMaterials (0.4.0)

**Purpose:** Records one software bill of materials — which subject it describes, where the document is kept, and which packages it lists — so what a thing contains is a graph walk and the document stays where it is authoritative.

One bill of materials about one subject: a container image, a machine whose packages are installed one by one, a cluster, or a device that runs firmware. The record says where the document is kept (`document_url`) and its `document_digest`, when it was produced, and the signed form if there is one. It then carries one `contains` edge per package. It names the document's `format`. The subject declares nothing: a host with fifteen hundred packages keeps a small record, and each rescan supersedes this record and leaves the host's history alone. The four states read as they do for all curated knowledge: a supplier's published document is the canonical (Realized) record, a scan is the observed (Discovered) one, and a difference between them is drift.

**Use when:**
- You need what-does-this-thing-contain answerable for images, hosts, clusters and firmware in one shape.
- You need the captured package list checked against the store it came from, by digest.
- You need to point at a signed bill of materials without copying it.

**Not for:**
- The package itself — SoftwarePackage, one record per package URL, shared by every document that lists it.
- Whether a listed package is exploitable — VexStatement.
- The thing described — SoftwareImage, Machine or the device; this is a document about it.

**Works with:**
- SoftwareImage, FirmwareRelease, Machine, KubernetesCluster, NetworkSwitch, NetworkGateway, BMC — the subjects a document describes.
- SoftwarePackage — the packages a document lists.
- Vulnerability — reached through the package, for the walk from an advisory to every subject.

## SoftwareImage

### SoftwareImage (0.4.1)

**Purpose:** Records an OCI image as a digest-identified fact — the thing a container runs or a machine boots, and the subject its software bill of materials describes.

One image, identified by its content digest (one observed `tag` is recorded, singular and advisory — tags move, the digest does not). It is knowledge about the estate, discovered by scanning, never provisioned: which `repository` and `registry` it came from and what platform it targets (`os` and `arch`). A container image and a bootable operating-system image are the same kind of artifact and the same class. What is inside the image is not listed here: a SoftwareBillOfMaterials describes the image and lists its packages, so two scans of one image are two documents about one record. That chain is what turns which containers run something shipping a given library from an investigation into a graph walk.

**Use when:**
- You need every running container tied to the exact image digest it runs, deduplicated across the fleet.
- You need a host that boots an image tied to that image, so a fix is a new image and not a package update.
- You need the subject a bill of materials hangs from: image ← document → packages → vulnerabilities.

**Not for:**
- The running workload — Container runs an image; this is the image as a fact.
- A package inside the image — SoftwarePackage, listed by the image's SoftwareBillOfMaterials.

**Works with:**
- Container and Machine — the things that run this image, joined by the digest each one states.
- SoftwareBillOfMaterials — the document that describes the image and lists its packages.

## SoftwarePackage

### SoftwarePackage (0.6.0)

**Purpose:** Records a software component as one shared fact per package URL, so every bill of materials that lists it points at the same record.

One component at one version — a library, an application, an operating system release or a firmware build — identified by its purl (Package URL), the portable id that carries ecosystem, name, and version in one string. Firmware and appliances with no package ecosystem use the `generic` purl type and carry a `cpe`, the name a vulnerability database knows them by. There is exactly one record per purl no matter how many documents list it, which is what makes blast-radius questions cheap: find the package once, walk back to every image, host and device that carries it. Discovered by scanners; never built or provisioned.

**Use when:**
- You need where-do-we-run-version-X-of-library-Y answerable as a graph walk.
- You need packages linked to the advisories that name them, through the statements that say so.

**Not for:**
- The image or host carrying the package — its SoftwareBillOfMaterials lists packages.
- The advisory itself — Vulnerability.
- Which advisories concern it, and on whose word — VexStatement, one per source.

**Works with:**
- SoftwareBillOfMaterials — the documents that list this package, each about one image, host or device.
- VexStatement — each source's statement that a vulnerability concerns this package version.

## SovereigntyZone

### SovereigntyZone (0.2.1)

**Purpose:** Give a coined zone name a declared meaning, so that "is this entity's placement covered by that accreditation?" is a question the model can answer.

What a zone name actually means. `eu-west` is Germany and the Netherlands, under EU law. Written down once by whoever knows, so every peer reads the same answer and an auditor gets exactly one.

**Use when:**
- An entity's `sovereignty.zone` needs to be checked against an accreditation's geographic scope
- A peer must understand your zone names without a private mapping table
- A zone spans more than one jurisdiction, or sits under a supranational regime

**Not for:**
- Physical location — a site, a rack, a datacenter. That is `Location`, and it does not cross a peer boundary
- Naming an authority or a peer — that is the URF `//authority/` axis, which is naming rather than location
- Recording where a workload happens to run right now. This declares what a zone MEANS, not what is in it; membership derives from the entities that cite it

**Works with:**
- accreditation records — `scope.geographic_scope` speaks the same ISO 3166 vocabulary
- a realized entity's `sovereignty.zone`, which cites a zone by handle

## StorageClass

### StorageClass (0.12.0)

**Purpose:** Names a storage provisioning policy — provisioner, reclaim, binding mode, capabilities — that volumes request storage by.

The Kubernetes StorageClass construct: a named policy — its `name` and `provisioner` are required — saying which provisioner builds volumes, what happens to data on release (`reclaim_policy`), when binding happens (`volume_binding_mode`, Kubernetes-cased: `Immediate` or `WaitForFirstConsumer`), whether volumes can grow (`allow_volume_expansion`), and what the class can do (`capabilities` — IOPS, encryption, replication, snapshots). A volume asks for storage by naming a class; placement policies select classes by capability. Provisioner-specific parameters ride along opaquely — the provisioner interprets them, the model does not.

**Use when:**
- You need volumes to request storage by named policy instead of naming backends.
- You need placement to pick storage by advertised capability (encrypted, fast, replicated).

**Not for:**
- The volume itself — Volume references a class.
- The backing storage system — StorageCluster; the class is the policy naming what the cluster serves.
- Host-local pools — StoragePool; a class is a platform-level provisioning policy.

**Works with:**
- Volume — volumes declare their class by reference.
- StorageCluster — the storage cluster backing the class.
- Machine.VM — VM disks select a storage class.

## StorageCluster

### StorageCluster (0.10.0)

**Purpose:** Models a distributed storage system serving block, file, and/or object storage — the platform volumes are provisioned from.

A multi-node storage system — Ceph is the reference implementation, but the technology is the provider, never the type. It declares which `protocols` it serves (required: `block`, `file`, `object`), its `capacity` — an object whose `total` and `usable` are whole-number sizes like 50TB, not a bare size string — and its redundancy scheme, spelled `data_protection` (a `scheme` of `replication` or `erasure_coding`, plus replica count), and publishes the consumption surfaces: the block and file storage-class names volumes provision through, and the S3-compatible object endpoint. Its own nodes are hosts or VMs it depends on — the cluster needs its quorum up.

**Use when:**
- You need the storage platform in the graph so volumes and their consumers order correctly against it and its member nodes.
- You need the cluster's protocols, capacity, and protection scheme declared vendor-neutrally.

**Not for:**
- A host-local pool of drives (ZFS zpool, LVM VG) — StoragePool; a StorageCluster is distributed across nodes.
- The consumable volume — Volume, provisioned from this cluster.
- The provisioning policy name — StorageClass; the cluster backs a class, the class is the policy record.

**Works with:**
- Machine.BareMetalHost / Machine.VM — the nodes the cluster runs across.
- Volume — volumes provisioned from the cluster.
- StorageClass — the class records naming what this cluster serves.

## StorageDevice

### StorageDevice (0.8.6)

**Purpose:** Inventories a disk/SSD/NVMe — physical drive or virtual disk — with the identity (WWN, serial, bay) that ties failures and replacements to one device.

One storage device as a record: its required `capacity` — a whole-number quantity like 4TB; fractional sizes do not validate — its `media_type` and bus `protocol`, and where and what it is. Identity facts — bay or slot (`location`), model, serial, WWN, and the semantic `role` (boot, data, cache, a storage daemon's member drive) — nest under the `identity` block, not at the top level. device_class separates a physical drive from a virtual disk presented to a guest; a virtual disk points at the storage that backs it. Once realized, the OS device path is published, tying the inventory record to what the host sees.

**Use when:**
- You need drive-level inventory — which drive, in which bay, of which host — so a failing disk maps to a physical pull-and-replace.
- You need pool or cluster membership grounded in real devices (a vdev's members, a storage daemon's backing drive).

**Not for:**
- The consumable volume a workload attaches — Volume; a device is hardware, a volume is provisioned capacity.
- The aggregation layer over drives — StoragePool (host-local) or StorageCluster (distributed).

**Works with:**
- Machine.BareMetalHost — the host the drive is installed in.
- StoragePool — pools whose redundancy groups hold these drives.
- Machine.VM — the guest a virtual disk is presented to.

## StoragePool

### StoragePool (0.9.0)

**Purpose:** Models a host-local aggregation of physical drives into redundancy-protected capacity that volumes are carved from.

The generic redundancy group — one shape for every backend, named by the required `pool_kind` (`zfs` for a zpool, `md` for an md array, `hardware_raid` for a controller virtual disk, `lvm` for a VG, `btrfs`): a set of drives on one host grouped into `redundancy_groups`, each carrying a protection scheme spelled `type` (mirror, raidz, stripe). The group topology is why the type exists — a flat volume-on-host edge would lose which drives protect which data and how many failures the pool survives. Its members name the drives below it, and the volumes above it are carved from it; a pool stops after its volumes.

**Use when:**
- You need the drive → redundancy group → pool → volume chain explicit so drive failures and maintenance map to affected data.
- You need host-local capacity facts (usable after redundancy, degraded state) as data.
- You have RAID anywhere — firmware, mdadm, zpool — and want one reusable model for it (declared hardware-RAID pools drive controller config at bare-metal provision time).

**Not for:**
- Distributed multi-node storage — StorageCluster.
- The consumable unit workloads mount — Volume.ZFS, carved from the pool.
- An allocatable range of IP addresses — IPAddressPool is the same pool pattern in the network domain.
- RAID fields on the host type — a host never carries RAID; it contains pools (see Machine.BareMetalHost).

**Works with:**
- Machine.BareMetalHost — the host whose drives form the pool.
- Volume.ZFS — the volumes carved from the pool.
- StorageDevice — the physical member drives of the redundancy groups.

## Subnet

### Subnet (0.4.2)

**Purpose:** Give the layer 3 network a first-class identity, so a consumer can require an IP network without naming a segment, and an allocation pool has something to sit inside.

The IP side of a network — the address range, the way out of it, and how hosts on it get an address. Usually paired with one VLAN, but not always, which is why it is its own thing.

**Use when:**
- A workload must land on a particular IP network, whatever segment carries it
- An address pool needs an L3 network to belong to
- A /28 is allocated from a larger prefix somebody else holds

**Not for:**
- The layer 2 segment — that is `VLAN`, and a subnet may not map to exactly one
- Handing out individual addresses — that is `IPAddressPool` within this subnet
- Routing between networks — that is `NetworkGateway`

**Works with:**
- `VLAN` — the segment this subnet usually rides on, when there is one
- `IPAddressPool` — the allocatable ranges within this subnet
- `NetworkGateway` — the egress from it

## TaxonomyTerm

### TaxonomyTerm (0.5.2)

**Purpose:** Holds one canonical vocabulary term — the fixed point that free-text mentions are normalized onto.

A term with an authoritative definition, living in a named vocabulary tree (its root), with a parent chain that never crosses into another vocabulary. Several vocabularies share this one type while staying disjoint — e.g. an architecture-capability taxonomy and a provider-operation vocabulary are separate roots. Terms are curated — the `curation_state` property: `proposed`, `under_review`, `canonical`, `deprecated`; once canonical, the term's handle is what other records bind to instead of restating names.

**Use when:**
- You need an authoritative vocabulary that observed, free-text items normalize onto.
- You need several disjoint controlled vocabularies without minting a new type per vocabulary.

**Not for:**
- The observed thing being normalized — Capability records normalize onto terms; the term is the authority, not the observation.
- Ad-hoc classification of resources — labels on resource records cover that; TaxonomyTerm is for governed vocabularies with curation.

**Works with:**
- Capability — capabilities normalize onto terms (normalized_to).
- TaxonomyTerm — the parent term; chains stay inside one vocabulary root.

## Template

### Template (0.2.3)

**Purpose:** Declares a consumable composition — the mechanism by which an orderable unit is assembled from other classes and references, declared once and realized many times.

The thing on a menu that is made of other things. The Base carries only the composition mechanism: the sovereignty floor every realization must sit within, and the groupings a realization joins. What it composes is on the Type (Template.Application and kin).

**Use when:**
- You need the composition floor without saying what kind of thing is composed.

**Not for:**
- An application stack — that is Template.Application.
- A single resource — order its class directly.

**Works with:**
- Template.Application — the Type that says what is composed.
- SovereigntyZone — what the floor names.

### Template.Application (0.2.3)

**Purpose:** Let a consumer order an application as ONE thing — the whole shape, wired, placed and reconciled together — instead of ordering the parts and re-deriving how they connect every time.

A ready-made application shape. Somebody who knows how the pieces fit wrote it down once; you order it, choose the few things that are yours to choose, and get a running application.

**Use when:**
- An application is ordered repeatedly and its shape should not be re-derived per order
- The parts must be placed, reconciled and decommissioned as a unit rather than individually
- A sovereignty or grouping requirement applies to the WHOLE rather than to each part

**Not for:**
- A single resource with no parts — order the resource class directly
- Work whose outcome is a run that completes rather than a thing that keeps running; that is a terminal-yield category, which must declare a bounded execution time and this one cannot
- Recording a composition nobody is offering — an ingested diagram or a consumer's own bundle is a composition record, which never mints a class into the shared vocabulary

**Works with:**
- the provider tier beneath this class, which carries the actual constituents and the `supports` ranges a consumer picks from
- a realized System, whose `tenant_uuid`, sovereignty and edges are written at placement

## TestEvidence

### TestEvidence (0.5.3)

**Purpose:** Records the evidence a test provides about a subject — any test, from any suite, in the result format the suite already emits.

One test, what it was about, and how it went: the subject it exercised, the kind of test, the outcome and duration as a CTRF or JUnit report states them, and the run that produced it. A suite with nothing more to say binds here; a suite that checks a vulnerability binds at TestEvidence.VulnerabilityCheck; a producer with metrics of its own binds at its Provider Class.

**Use when:**
- Any test suite's results need to live in the estate as evidence with provenance.
- A test result should be citable by other records (a VEX statement, a finding) by uuid.

**Not for:**
- The run — that is a Job.
- A vulnerability claim — that is VexStatement, which cites this evidence.

**Works with:**
- Job — the run that produced the evidence.
- TestEvidence.VulnerabilityCheck — the Type for CVE checks.
- VexStatement — cites evidence records.

### TestEvidence.VulnerabilityCheck (0.3.0)

**Purpose:** Records one test that checks one known vulnerability in one package version, so a claim that a vulnerability is fixed or reachable can be traced to a test that ran.

The vulnerability-check dialect of test evidence: the subject is a package version, the test is either an exposure check (the application's own call pattern with the known trigger) or a fix-pinning check (fails on the vulnerable version, passes on the fixed one), and the record names the vulnerability, the role, the VEX statement it supports, and the version range it applies to. Any generator can produce one; what only a particular generator knows lives in its Provider Class below.

**Use when:**
- A test exists whose point is one known vulnerability in one package, whatever produced it.
- A VEX status of fixed or affected needs a test behind it.
- A reviewer wants to know which vulnerabilities on a change are proven and which are only claimed.

## Topology

### Topology (0.6.2)

**Purpose:** Declares the failure and locality domains — region, zone, rack, power, network — that placement, residency, and maintenance gating resolve against.

One record describing a graph of domains, framed by its required `scope` (`global`, `region`, `facility`, or `logical` — the breadth the topology describes); each domain has a stable id, an abstract kind (zone, rack, power, and so on), a parent, and labels (e.g. jurisdiction). Portable intent constrains against kinds — spread across power domains — while what a resource landed in is a concrete id. Domains are addressable data inside this one type, not separate records. Observed per-domain status (active, draining, unavailable) is the signal maintenance gating reads — a draining domain holds off further maintenance.

**Use when:**
- You need placement or anti-affinity constraints that reference abstract domain kinds portably.
- You need residency and sovereignty resolved against domain labels (jurisdiction, region).
- You need maintenance serialization gated on domain status — e.g. not starting the next host while a domain is draining.

**Not for:**
- The physical places themselves — Location is where things sit; Topology is the failure/locality view constraints resolve against. A rack appears in both, on purpose, in different roles.
- Network segments — VLAN / VirtualNetwork; a network domain here is a failure domain, not the segment object.

**Works with:**
- Location — the physical containment the domains often mirror.
- Machine.VM — placement intent resolved against domain kinds.
- StorageCluster — fault-domain-aware placement and maintenance gating.

## UPS

### UPS (0.2.3)

**Purpose:** Models the battery-backed unit itself — what it is rated for, what wears, when it must signal low battery, and what it reports — so the feed it protects can be supplied_by a real entity instead of a feed_type string.

A UPS as a thing you own, separate from the circuit it protects. You declare its make and model, its rating, its battery set and the point at which it must announce low battery; it reports whether it is online or on battery, how much charge and runtime remain, and how loaded it is. The daemon or card that produces those numbers (NUT, a vendor SNMP card, a Redfish power shelf) is the provider on the instance, not part of the type. The circuit the UPS feeds stays a PowerFeed, now supplied_by the UPS, so nothing about shutdown ordering changes.

**Use when:**
- You need the UPS behind a power feed to be an entity — its identity, rating, battery age and low-battery policy — rather than a feed_type string.
- You need live UPS telemetry (status, charge, runtime, load) attributed to the unit that produced it, with the producer recorded as a provider.

**Not for:**
- The circuit that equipment draws from — PowerFeed; hosts depend_on feeds, not on UPSes.
- A PDU, transfer switch, or power shelf — no API abstracts them together with a UPS as one deliverable (ADR-075, CLS-002).

**Works with:**
- PowerFeed — a feed is supplied_by the UPS that conditions it.
- Workload — the NUT upsd (or equivalent) that observes the unit is a service on a host, named as the instance's provider.
- Job — the graceful-shutdown job that the unit's status drives, via the feed.

## VLAN

### VLAN (0.7.3)

**Purpose:** Names a network segment — an 802.1Q VLAN or an overlay VNI — once, as the shared object everything that rides it references.

The segment itself: its `encapsulation` — spelled `vlan` for an 802.1Q tag, `vxlan` or `geneve` for an overlay VNI, `flat` for untagged — and its id, `segment_id`. It exists so a segment id appears in exactly one record — switch ports, host sub-interfaces, gateway segments, and virtual networks all reference the VLAN record rather than each retyping the tag. It is a root resource: dependents select an existing VLAN, they do not invent one inline.

**Use when:**
- You need one authoritative record per segment that ports, virtual networks, and gateway segments all reference.
- You need overlay segments (VXLAN/Geneve VNIs) modeled with the same shape as 802.1Q VLANs.

**Not for:**
- The workload attachment point — VirtualNetwork rides a VLAN; guests attach to the VirtualNetwork, not to the VLAN.
- A port's tagging configuration — that is vlan_memberships on NetworkInterface, referencing this record.

**Works with:**
- NetworkInterface — ports and sub-interfaces declare membership by reference.
- VirtualNetwork — virtual networks ride a referenced segment.
- NetworkSwitch — the fabric carrying the segment.
- NetworkGateway — edge segments each ride a referenced VLAN.

## VexStatement

### VexStatement (0.2.0)

**Purpose:** Records one party's statement about one vulnerability in one package version, in its own words, so a policy can decide what it means.

One statement per (vulnerability, package version, party). It names the party and the format, keeps the party's own status word for word, and carries one of the four shared VEX statuses where the party's status is one of them. It covers links someone else concluded, such as a supplier's VEX or an SBOM store's finding. A link the estate concludes itself is not stored. It is read from the Vulnerability's `applicability` and the package's purl or CPE. Product Security confirms a statement (the realized record).

**Use when:**
- A supplier, a scanner, an SBOM store or a test harness says something about a vulnerability in a package, and the claim needs keeping with who made it.
- A consumer or regulator asks what was verified about a known vulnerability in a shipped package.

**Not for:**
- Deciding whether something is exposed. That is a policy over these facts (policy-contract.md).
- What an advisory says it applies to. That is the Vulnerability's `applicability`, one entry per source.

## VirtualNetwork

### VirtualNetwork (0.9.6)

**Purpose:** Models the attachment point workloads plug into — the host- or cluster-scoped network a guest names when it says attach me here.

The network a VM's or pod's NIC attaches to: a libvirt network, a Kubernetes NetworkAttachmentDefinition, an OVN logical switch — whichever; the mechanism is the provider. It declares how traffic leaves — `forward_mode`, in libvirt's vocabulary: `bridge` (straight onto a host bridge), `nat`, `routed`, or `isolated` — and references downward: the VLAN segment it rides and the host bridge or uplink interface supporting it. Following those references one at a time reads the path guest → virtual network → bridge → bond → NIC → switch; no walk follows them.

**Use when:**
- You need VMs or pods to attach to networks by selecting an existing named network rather than describing L2 details inline.
- You need the guest-to-physical-network path traversable for impact analysis — e.g. which guests a bridge change affects.

**Not for:**
- The VLAN id or segment itself — VLAN; a virtual network rides a segment, referenced not restated.
- The host bridge device — NetworkInterface (device_class bridge) supports this network from below.
- Per-guest NIC intent — that lives on Machine.VM's own networks list.

**Works with:**
- Machine.VM / KubernetesCluster — the guests that attach, and the scope that hosts the network.
- VLAN — the underlying segment, selected by reference.
- NetworkInterface — the supporting bridge or uplink on the host.
- IPAddressPool — the address pool scoped to this segment.

## Volume

### Volume (0.22.0)

**Purpose:** Declares a consumable persistent volume — the block or file storage a workload attaches — independent of what provisions it.

The unit of storage a workload asks for and attaches: requested `capacity`, how concurrently it may be attached — `access_mode`, in the model's snake_case spelling: `read_write_once`, `read_only_many`, `read_write_many`, `read_write_once_pod` (the Kubernetes camelCase forms do not validate) — `volume_mode` (filesystem versus raw block), and which `storage_class` provisions it. It is distinct from the platform that builds it and the devices that back it. Once realized, the provider's volume handle comes back, tying the request to the actual volume.

**Use when:**
- You need a workload's storage requested by capacity, access mode, and class, portable across provisioners.
- You need volumes ordered in the graph: realized before their consumer, never outliving their provisioning cluster.

**Not for:**
- The provisioning policy — StorageClass; the volume references a class by name.
- The storage platform — StorageCluster provisions volumes.
- Host-local ZFS/LVM storage a host service mounts — Volume.ZFS.
- The physical drive — StorageDevice.

**Works with:**
- StorageClass — the class declaring what kind of storage the volume gets.
- StorageCluster — the platform provisioning it.
- Machine.VM — the VM whose `disk` edge names this volume; `disk_entry` says which disk.
- VolumeSnapshot — a point-in-time copy it can be restored from (`data_source`).
- Volume — the volume it replicates (`replica_of`), or the replicas that follow it.
- Database — databases whose data directory it backs.

### Volume.ZFS (0.12.0)

**Purpose:** Models a ZFS dataset or zvol carved from a host-local pool — the mounted filesystem or block device host workloads use.

A volume realized by ZFS on one host: its `volume_mode` says whether it is a mounted dataset (`filesystem`) or a zvol block device (`block`); its `capacity` is the quota or volsize; `mountpoint`, reported passthrough `properties` are the ZFS-native details. It is what a podman container or host service bind-mounts, so it is the storage node those workloads depend on. Volumes nest (parent chains) and cannot outlive the pool they are carved from. Snapshot and replication policy is orchestration, not stored here.

**Use when:**
- You need host services and containers tied to the specific dataset they store on, so the dataset outlives them in shutdown order.
- You need the pool → dataset → workload chain explicit for capacity and migration planning.

**Not for:**
- The pool it is carved from — StoragePool owns the drives and redundancy.
- Cluster-provisioned volumes a platform attaches — order at Volume, or a Type of another provisioner; a ZFS volume is host-local.
- A network share exported to other machines — FileShare exposes storage; this is the local storage itself.

**Works with:**
- StoragePool — the pool the volume is carved from.
- Machine.BareMetalHost — the host the volume is local to.
- Volume.ZFS — the parent dataset, when nested.

## VolumeSnapshot

### VolumeSnapshot (0.1.2)

**Purpose:** Declares a point-in-time copy of a volume's data that a new volume can be restored from.

A snapshot of one volume, taken at one moment. It names the volume it copies (`source`) and what happens to its data when the record is released (`deletion_policy`). Once realized, the provider reports its handle and how large a volume restored from it must be. Whether it is ready to restore from is a `Ready` status condition, not a field. A new Volume restores from it by naming it in `data_source`.

**Use when:**
- You need a point-in-time copy of a volume to restore, clone or move its data from.
- You need a restored volume's lineage, which snapshot of which volume it came from, kept in the graph.

**Not for:**
- Continuous replication of a volume to another site, which is a different relationship (a stream, not a copy).
- A backup held outside the provisioner, which is not restorable by the provisioner alone.
- The volume itself — Volume.

**Works with:**
- Volume — the volume it copies (`source`), and the volumes restored from it (their `data_source`).

## Vulnerability

### Vulnerability (0.4.0)

**Purpose:** Records a known vulnerability — CVE, GHSA, or OSV advisory — once, as the shared fact every affected package points at.

One advisory, one record, keyed by its public id (e.g. a CVE id). It carries the working set — `severity`, CVSS score and vector (`cvss`), the weakness class as `cwe`, and `applicability`: what each source (the CVE record, NVD, a vendor's CSAF, OSV) says it applies to, word for word — and points at the full advisory through `references` (URLs) rather than restating it. It is the terminal node of the software-knowledge chain: impact analysis walks from here — advisory → the packages its applicability names, and the statements about it → images → running containers.

**Use when:**
- You need what-in-the-estate-is-exposed-to-this-advisory as a reverse graph walk.
- You need scanner findings deduplicated onto one record per advisory id, with severity and scoring at hand.

**Not for:**
- The link to a package. A package is linked when read, by its purl or CPE against `applicability`; a link another party concluded is a VexStatement naming that party.
- Whether a particular deployment is exploitable — that applicability assessment (the VEX role) is analysis on top, not this record.

**Works with:**
- SoftwarePackage — the packages whose purl or CPE `applicability` names.
- VexStatement — a party's statement about this advisory and one package version.
- SoftwareImage — reached transitively for blast radius (advisory → package → image).

## WirelessAccessPoint

### WirelessAccessPoint (0.3.0)

**Purpose:** Models a physical wireless access point as a managed asset — the wireless edge of the fabric, with the switch it hangs off and the place it stands in.

One physical access point: chassis identity keyed by its chassis MAC, its management VLAN by reference, the switch it uplinks to and the place it hangs in. It carries no radios, SSIDs or channels; those belong to the wireless controller, which is the provider. It enters the model as discovered, from the controller that adopted it or from LLDP on its switch, and is then claimed and placed like a switch.

**Use when:**
- You need the wireless edge in the dependency graph, so an access point goes down with its switch in a reverse-topology shutdown and comes back after it.
- You need every network device inventoried with a stated place, the same way switches and hosts are.

**Not for:**
- The switch it hangs off — NetworkSwitch.
- The wireless network it broadcasts (SSID, band, channel) — provider configuration, not a UDLM entity.
- A client of the wireless network — those are not network devices.

**Works with:**
- NetworkSwitch — its uplink and, for PoE, its power.
- Location — where it hangs.
- VLAN — the referenced management VLAN.

## Workload

### Workload (0.15.0)

**Purpose:** Models a logical running service — one or more containers and/or systemd units acting as one thing — so application-level dependencies carry order.

The application layer: the mail service, the registry, model serving — a named service, classified by its required `service_kind` (application, infrastructure_daemon, database, and kin), composed of `constituents` that each declare their `form`: a `container` constituent references its container record via `container_ref`; a `systemd` constituent names its host by reference (`host_ref`) and its `units`. It declares what the service needs — a database, a directory, name service, storage, another service, each one it needs, wants or uses — which is what makes infrastructure-daemons-stop-after-applications derivable. `exposure` states the names and visibility it asks for; the `endpoints` output says where the provider put it; readiness is a status condition.

**Use when:**
- You need an application composed of several workloads treated as one node with one dependency surface.
- You need service-to-service and service-to-infrastructure dependencies (`needs`, `wants`, `uses`) to drive shutdown/startup order.
- You need host services (systemd units) and containerized services modeled uniformly.

**Not for:**
- A single container's runtime spec — Container; the service references containers as constituents.
- A bounded-runtime task — Job.
- The database a service uses — Database, referenced as a dependency.

**Works with:**
- Container — containerized constituents, by reference.
- KubernetesCluster / Machine.BareMetalHost / Machine.VM — where the constituents run.
- Database / DirectoryService / AddressService — what the service requires.
- CredentialRef — the service's secrets, by reference.

---
*71 types; 71 with context, 0 pending.*
