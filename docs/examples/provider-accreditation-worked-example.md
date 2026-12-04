# Worked example — declaring a full-stack provider and its sovereignty accreditations

**What this shows:** how one provider declares itself and declares that it manages the **full lifecycle of
VMs, containers, and Kubernetes clusters** (and all their constituent capabilities). It then shows how
**three different sovereignty postures** are modelled with the accreditation record. It uses nothing but
the provider capability declaration (`registry/provider-adopted-standards.schema.json`) and the accreditation
record (`registry/accreditation.schema.json`; `docs/spec/governance/accreditation-and-authorization-matrix.md`).
DCM is the example control plane throughout.

The scenario:
- **Region sovereignty (US + Canada) for everything** the provider offers — *except* cluster lifecycle.
- **State sovereignty (Minnesota) for containers.**
- **No sovereignty accreditation for Cluster Lifecycle** at all.

The two accreditations are live, validated instances — `registry/examples/accreditation-region-us-ca.yaml`
and `registry/examples/accreditation-state-mn.yaml`. The provider declaration is **not a repo
artifact**: capabilities are declared at **DCM registration** (the classes a provider supports, or
provider classes it injects — [provider-contract §2](../spec/contracts/provider-contract.md)). The
payload below is what crosses the wire; it validates against
`registry/provider-adopted-standards.schema.json` at admission.

---

## 1. The provider declares itself and its capabilities

A **capability** is the versioned, accreditable unit (`capability_uuid` + `version`); it **contains** the
`(verb × domain)` **categories** it realizes, where topology and sovereignty actually vary (ADR-PROV-002).
`full-stack-sp` declares three capabilities:

| Capability (`capability_uuid`, v1.0.0) | Realizes these categories (constituent capabilities) |
|---|---|
| **Virtual Machine Lifecycle** `44e7eb3d…` | `realize_resources/Machine` (Machine.VM) · `…/Network` (IPAddress, VirtualNetwork) · `…/Storage` (Volume) |
| **Container Lifecycle** `a26c91c8…` | `realize_resources/Container` (Container) · `…/Network` · `…/Storage` |
| **Cluster Lifecycle** `31aa387c…` | `realize_resources/KubernetesCluster` (KubernetesCluster) · `…/Network` (VirtualNetwork, NetworkGateway) · `…/Storage` (Volume, StorageCluster) |

So "full lifecycle of X and all its constituent capabilities" = **one capability that spans the
categories X is built from**. Operational primitives (drain, online-migrate, rolling-update, rehearsal)
are declared per category — e.g. the VM's Machine category advertises `online_migrate` + `drain`.

**The declared sovereignty stance (a *claim*, not yet trust):**
- `provider_defaults.sovereignty = { operating_jurisdictions: [US, CA] }` — the provider's default
  residency stance, inherited by every capability/category that does not override it. So VM, Container,
  **and Cluster** all *claim* US + CA.
- The Container capability's `realize_resources/Container` category **overrides** it to add Minnesota:
  `{ operating_jurisdictions: [US, CA], data_residency_zones: [us-mn], enforcement_plane: both }`
  (finest-granularity-wins). `enforcement_plane: both` means the provider claims to enforce **both** the
  control plane (who operates/sees telemetry) **and** the data plane (where the bytes rest) — matrix §3.8.
- The provider also **self-declares conformance** to standards it adheres to —
  `provider_defaults.conformance_claims = [iso_27001, soc2_type2, gdpr]`. Like sovereignty, a conformance
  claim is **self-asserted until an accreditation attests that framework** (matrix §3.7).

Declaring a stance does **not** make it trusted — that takes a matching, **verifiable** accreditation (§3).

**The registration payload** (abridged — Network/Storage constituent categories elided for length;
they carry no per-category override and inherit the provider default):

```json
{
  "provider": { "name": "full-stack-sp", "uuid": "ee72f521-…", "kind": "service", "version": "1.0.0" },
  "adopted_standard_support": [
    { "standard": "Redfish",    "supports": ">=1.0",   "direction": "consume" },
    { "standard": "KubeVirt",   "supports": ">=1.0",   "direction": "consume" },
    { "standard": "Kubernetes", "supports": ">=1.28",  "direction": "both" }
  ],
  "provider_defaults": {
    "sovereignty": { "operating_jurisdictions": ["US", "CA"], "enforcement_plane": "both" },
    "conformance_claims": [ { "framework": "iso_27001" }, { "framework": "soc2_type2" },
                            { "framework": "gdpr", "statement": "GDPR processor obligations for EU personal data" } ]
  },
  "capabilities": [
    { "capability_uuid": "44e7eb3d-…", "version": "1.0.0", "name": "Virtual Machine Lifecycle",
      "categories": [
        { "category": "realize_resources/Machine", "resource_types": ["Machine.VM"],
          "topology_capability": { "kinds_supported": ["region","zone","host"], "max_separation": "zone" },
          "operational_capability": { "drain": true, "online_migrate": true, "maintenance_mode": true, "rehearsal_support": ["rehearsal"] } },
        { "category": "realize_resources/Network", "resource_types": ["IPAddress","VirtualNetwork"] },
        { "category": "realize_resources/Storage", "resource_types": ["Volume"] } ] },

    { "capability_uuid": "a26c91c8-…", "version": "1.0.0", "name": "Container Lifecycle",
      "categories": [
        { "category": "realize_resources/Container", "resource_types": ["Container"],
          "operational_capability": { "drain": true, "rolling_update": true, "online_migrate": true, "rehearsal_support": ["rehearsal"] },
          "sovereignty": { "operating_jurisdictions": ["US","CA"], "data_residency_zones": ["us-mn"], "enforcement_plane": "both" } },
        { "category": "realize_resources/Network", "resource_types": ["IPAddress"] },
        { "category": "realize_resources/Storage", "resource_types": ["Volume"] } ] },

    { "capability_uuid": "31aa387c-…", "version": "1.0.0", "name": "Cluster Lifecycle",
      "categories": [
        { "category": "realize_resources/KubernetesCluster", "resource_types": ["KubernetesCluster"],
          "operational_capability": { "drain": true, "rolling_update": true, "maintenance_mode": true, "rehearsal_support": ["rehearsal"] } },
        { "category": "realize_resources/Network", "resource_types": ["VirtualNetwork","NetworkGateway"] },
        { "category": "realize_resources/Storage", "resource_types": ["Volume","StorageCluster"] } ] }
  ]
}
```

Note there is **no `sovereignty` block on the cluster capability** — it silently inherits the provider
default `{US, CA}`, which is exactly the *claim* §3 shows is untrusted for want of an accreditation.

## 2. Two accreditations attest specific scopes

Trust requires a **1-1 match** between a sovereignty *claim* and an accreditation attesting **exactly**
its scope — **provider × capability × jurisdiction × data-classification × plane** (§3.3.1). Each record
is also a **verifiable credential**: it carries a `proof` (the accreditor's signature) and a `trust_anchor`
(here a `government_registry`), which DCM verifies **before** it appraises scope (the two-gate, §3.7). Two
accreditation records provide the match:

**A — Region (US + CA), everything except cluster lifecycle** (`accreditation-region-us-ca.yaml`):
```yaml
subject_uuid: ee72f521-…            # full-stack-sp
framework: sovereign
scope:
  capability_scope:
    - capability_uuid: 44e7eb3d-…   # VM Lifecycle      (whole capability, any version — grain 2)
    - capability_uuid: a26c91c8-…   # Container Lifecycle
    # Cluster Lifecycle (31aa387c-…) intentionally absent
  geographic_scope: [US, CA]
  data_classifications: [sovereign]
  plane: both                       # attests BOTH data-plane residency AND control-plane operator access
trust_anchor: { type: government_registry, reference: "na-sovereignty-authority/root" }
proof: { type: DataIntegrityProof, verification_method: "did:web:na-sovereignty-authority#key-1",
         proof_purpose: assertionMethod, proof_value: "z3FXQ…" }
```

**B — State (Minnesota), containers only** (`accreditation-state-mn.yaml`):
```yaml
subject_uuid: ee72f521-…
framework: sovereign
scope:
  capability_scope:
    - capability_uuid: a26c91c8-…            # Container Lifecycle…
      category: realize_resources/Container  # …narrowed to the container category (grain 2 + category)
  geographic_scope: [US-MN]
  data_classifications: [sovereign]
  plane: both
trust_anchor: { type: government_registry, reference: "mn-data-sovereignty-authority/root" }
proof: { type: DataIntegrityProof, verification_method: "did:web:mn-data-sovereignty-authority#key-1",
         proof_purpose: assertionMethod, proof_value: "z5Kd…" }
```

## 3. What is trusted where — the 1-1 match resolved

For a **sovereign/restricted** placement request, a capability's residency claim is honored only if an
active, **cryptographically verified** accreditation matches it on all axes (provider × capability ×
jurisdiction × data-classification × plane). Otherwise the claim is `self_asserted` and the placement is
**not** honored (DCM ADR-022). The axes that vary in this scenario are capability and jurisdiction, so the
table keys on those:

| Request | Matching accreditation | Trusted for sovereign placement? |
|---|---|---|
| **VM** in US or CA | A (`44e7eb3d` ∈ scope, geo US/CA) | ✅ yes |
| **Container** in US or CA | A (`a26c91c8` ∈ scope, geo US/CA) | ✅ yes |
| **Container** with **Minnesota** residency | B (`a26c91c8`/`…/Container`, geo US-MN) | ✅ yes — the finer state grain |
| **VM** with Minnesota residency | *(none — A is country-grain US/CA, B is containers-only)* | ❌ no |
| **Cluster** in US or CA | *(none — A omits `31aa387c`)* | ❌ **no — self_asserted** |
| VM/Container in the **EU** | *(none — geo is US/CA only)* | ❌ no |

The two consequences worth stating plainly:
- **A cluster can still be *provisioned*** — the provider genuinely manages its lifecycle. It just
  **cannot satisfy a sovereign/restricted placement**: with no accreditation covering `31aa387c`, its
  US/CA claim is `self_asserted`. Under a non-sovereign profile (dev/standard) it places normally; under
  sovereign/fsi it is filtered out for any sovereignty-gated request.
- **The region accreditation does not vouch for the state requirement.** A container that must reside in
  Minnesota needs accreditation **B**; **A** (country-grain US/CA) is not a match for `US-MN`. Conversely
  B does not vouch for a VM — its `capability_scope` is the container category only.

## 3a. The gap surfaced — a VM that must reside in Minnesota

A consumer submits a **VM** intent under a **sovereign** profile with a **Minnesota residency**
requirement. DCM resolves placement and runs the 1-1 match for (`full-stack-sp` × VM capability
`44e7eb3d` × `US-MN`):

- Accreditation **A** covers the VM capability — but its `geographic_scope` is country-grain `[US, CA]`,
  which does **not** match `US-MN`.
- Accreditation **B** covers `US-MN` — but its `capability_scope` is the **Container** category only,
  so it does **not** cover the VM capability.

No accreditation matches all three axes, so the VM's Minnesota claim is `self_asserted`. Under a sovereign
profile that is a **hard fail**: the provider is **not eligible** for this request. With no other
eligible provider, DCM opens an **accreditation-gap finding** instead of silently placing it (§3.5 — an
ADR-060 finding: opened once, closed only by citing the resolution). The finding carries the §3.5 content
contract:

- `gap_type: missing` · severity `critical` · the provider (`full-stack-sp`)
- what required it: the VM intent requiring US-MN residency, under `framework: sovereign`
- the **unmet match axes** at the capability grain: capability `44e7eb3d` (VM Lifecycle),
  category `realize_resources/Machine`, no version pinned (country-grain requirement) —
  and jurisdiction `US-MN`
- the policy response taken: `NOTIFY_AND_WAIT` (the sovereign-profile default)

The outcome is **explicit and diagnosable**: the request does not fail with a vague "no capacity" — it
names exactly what is missing (a Minnesota accreditation for the VM capability). The remedy is equally
explicit: `full-stack-sp` obtains a state-MN accreditation whose `capability_scope` includes the VM
capability `44e7eb3d`, and the same request then matches. Contrast the container case, which already has
that accreditation (B) — the *only* difference between "VM in MN → gap" and "Container in MN → honored"
is one accreditation record's `capability_scope`.

That is the point of the per-capability × jurisdiction 1-1 match: a sovereignty shortfall is a **named,
actionable gap at the capability grain**, not an opaque placement failure.

## 4. Lifecycle: what happens when a capability changes

Because each capability carries a `version`, the platform can require the strict binding grain
(§3.3.1 grain 3: `capability_uuid` + `version`) for sovereign/fsi. If `full-stack-sp` changes its
Container capability — new residency zone, new operational primitive, new resource type — it bumps
`a26c91c8` to `1.1.0` and emits `provider.capability_changed`. A grain-3 accreditation bound to `1.0.0`
no longer matches, so the Minnesota claim reverts to `self_asserted` until re-attested. Region/grain-2
bindings (used above) survive the bump. Whether the change expires a binding is the platform's
policy — the dial in §3.3.1.

## 5. Verifiable trust and the data-plane handoff

Two things make the match above trustworthy rather than merely declared:

- **The two-gate decision (§3.7).** Before DCM appraises whether accreditation A's *scope* covers a
  request, it **verifies the credential**: the `proof` signature is valid, it chains to the declared
  `trust_anchor`, and it is current (not expired/suspended). Only then does gate 2 run the 1-1 scope
  match. A forged-but-in-scope credential fails gate 1; a genuine-but-out-of-scope one fails gate 2 —
  distinct outcomes, neither alone grants trust. (RATS Evidence→Result→policy; W3C VC verify-then-validate.)
- **The data-plane handoff (§3.8).** `plane: both` means the accreditation attests residency of the
  **bytes**, not just control-plane operator access. UDLM/DCM does not itself enforce where bytes rest —
  it is a declaration-and-placement layer. So when a request carries a data-plane residency requirement,
  DCM **conveys the requirement + the execution-slice to the enforcing provider and verifies that
  provider's data-plane attestation** (`enforcement_plane`); the provider enforces the bytes. A
  control-plane-only accreditation (`plane: control`) would **not** satisfy a data-plane requirement.

## Takeaways

- A provider declares its **capabilities** (versioned, accreditable), each spanning the `(verb × domain)`
  **categories** it realizes; sovereignty is claimed per category, finest-wins over the provider default.
  It also **self-declares conformance** to standards (`conformance_claims`), self-asserted until attested.
- **Claim ≠ trust.** Trust is a 1-1 accreditation match on provider × capability × jurisdiction ×
  data-classification × plane, and the accreditation must **cryptographically verify** first (two-gate).
  No match → `self_asserted` → not honored for sovereign placement.
- **Different grains coexist cleanly:** region (country) for VM + Container, state (Minnesota) for
  Containers, nothing for Cluster Lifecycle — three postures, two accreditation records, one provider.
- **Sovereignty splits by plane.** Control-plane and data-plane are attested separately; a data-plane
  requirement is enforced by the provider that holds the bytes, with DCM conveying the requirement and
  verifying that provider's attestation.
