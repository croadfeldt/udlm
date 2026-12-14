# UDLM — Federated Contribution Model

**Background — read first** (skip if you have it):
[layering-and-versioning.md](../foundations/layering-and-versioning.md) — the artifact
lifecycle and layer model every contribution flows through ·
[governance-matrix.md](governance-matrix.md) — the boundary evaluation contributions cross ·
[authority-tier-model.md](authority-tier-model.md) — the decision-gravity vocabulary reviews
consume.

---

## 1. Purpose and Principle

A UDLM implementation is a multi-user, multi-contributor system. Platform admins are not the only actors who create data. Consumers define their own service configurations, resource groups, and policy overlays. Service Providers publish their own resource type specs and catalog items. Peer implementations contribute registry entries across federation boundaries. Organizations extend with their own artifact types.

**The federated contribution model** is the substrate framework for how all of these actors create, review, activate, and lifecycle-manage data artifacts. It extends the Data abstraction with one additional universal property:

> **Every UDLM data artifact has a contributor** — an actor or system that authored it — and that contributor's role determines what review is required before the artifact becomes active.

This is not a special model for special cases. It is the lifecycle every governed record follows (layering-and-versioning §4b.2: drafted, proposed for review, then `active`, `deprecated`, `retired`). It is the same domain precedence (system → platform → tenant → resource_type → entity), applied consistently across all contributor types.

**The core substrate principle:** UDLM defaults to a federated model for data creation, import, usage, and lifecycle. Every authorized actor can contribute within the bounds their role permits. The Governance Matrix governs the boundaries. Profile-bound auto-approval policies determine what needs human review and what does not.

The specific transport (GitOps PR, REST API, message bus) is an implementation choice. The substrate requires only that there be a reviewable, auditable contribution channel that honors the contributor permission table and the universal pipeline.

---

## 2. Contributor Types and Permissions (Substrate Contract)

### 2.1 The Five Contributor Types (Closed Substrate Vocabulary)

The closed list is `contributor_type` in `registry/common-elements.schema.json`.

| `contributor_type` | Examples | Default domain scope |
|-------------|---------|---------------------|
| `platform_admin` | Implementation operators, SRE team | `system`, `platform` — all artifact types |
| `tenant_admin` | Tenant administrators | `tenant` — scoped to their Tenant |
| `consumer` | Application teams, developers | `tenant` — their own requests |
| `provider` | Infrastructure teams, automation platforms | `resource_type` — the types they offer |
| `system` | The implementation itself | `system` |

A peer implementation is not a contributor type. What a peer contributes arrives through federation and is admitted by a local contributor, in the domain the federation trust posture permits. The tables below keep a "Consumer/Tenant" column for `tenant_admin` and `consumer`, and a "Peer Implementation" column for what federation admits.

### 2.2 What Each Contributor Can Contribute

**Platform Admin:** All artifact types at all domain levels. No restrictions within the local deployment.

**Consumer / Tenant:**
- Tenant-domain policies (Validation Policy, Transformation, Recovery, Lifecycle, Orchestration Flow)
- Resource groups and group memberships within their Tenant
- Notification subscriptions for their Tenant
- Webhook registrations for their Tenant
- Custom catalog item definitions (within their Tenant's resource type scope)
- Tenant-scoped data layers (Request Layer — directly attached to their requests)
- Cross-tenant authorization records (requires counterpart Tenant acceptance)

**Service Provider:**
- Resource Type Specifications for resource types they offer (Organization or Verified Community tier)
- Provider Catalog Items for their registered resource types
- Service Layers for their offered resource types
- Provider-specific Validation policies (`resource_type` domain)
- Cost metadata updates
- Sovereignty declaration updates

**Peer Implementation:**
- Registry entries (Resource Type Specs, provider type definitions) contributed through federation channels
- Policy bundles contributed through verified federation relationships
- Layer contributions through Hub-governed federation
- Accreditation vouching for providers registered with the contributing peer

### 2.3 What Each Contributor Cannot Contribute

| Contributor | Cannot contribute |
|-------------|-----------------|
| Consumer | System or platform domain policies; core layers; resource type specs (unless granted elevated role); provider catalog items for other providers |
| Service Provider | Policies outside their resource type domain; core layers; other providers' catalog items; tenant-domain policies for specific Tenants |
| Peer Implementation | Artifacts above the federation trust level granted; system-domain policies without authorized approval; sovereignty zones for jurisdictions not in their declared scope |

---

## 3. Contribution Artifact Types (Substrate Permission Matrix)

Every UDLM data artifact type has a declared set of contributor permissions. The following matrix is normative:

| Artifact Type | Platform Admin | Consumer/Tenant | Service Provider | Peer Implementation |
|--------------|---------------|-----------------|-----------------|---------|
| Resource Type Specification | All tiers | ❌ | Org + Community tiers | Community tier (via federation) |
| Provider Catalog Item | All | ❌ | Their resource types only | ❌ |
| Core Layer | ✅ | ❌ | ❌ | ❌ |
| Service Layer | ✅ | ❌ | Their resource types only | ❌ |
| Request Layer | ✅ | Their requests only | ❌ | ❌ |
| Validation Policy | All domains | Tenant domain only | `resource_type` domain only | Via federation governance |
| Transformation Policy | All domains | Tenant domain only | `resource_type` domain only | Via federation governance |
| Recovery Policy | All domains | Tenant domain only | `resource_type` domain only | Via federation governance |
| Orchestration Flow Policy | All domains | Tenant domain only | ❌ | ❌ |
| Governance Matrix Rule | All domains | Tenant domain only | ❌ | ❌ |
| Lifecycle Policy | All domains | Tenant domain (on their entities) | ❌ | ❌ |
| Accreditation | All | ❌ | Their own accreditations | Vouching for their providers |
| Sovereignty Zone | ✅ | ❌ | ❌ | ❌ |
| Group / Resource Group | All | Tenant domain only | ❌ | ❌ |
| Notification Subscription | All | Their Tenant only | ❌ | ❌ |
| Webhook Registration | All | Their Tenant only | ❌ | ❌ |

---

## 4. The Universal Contribution Pipeline (Substrate Contract)

All contributions — regardless of contributor type — MUST flow through the same substrate pipeline. What varies is:
- **The target store** (which artifact repository receives the contribution)
- **The review requirement** (auto-approval vs human review vs dual approval)
- **The shadow mode behavior** (policies enter shadow mode automatically; other artifacts enter proposed status)

### 4.1 The Pipeline

```
Contributor authors a data artifact
  │
  │ Via a contribution surface offered by the implementation
  │ (GUI, API, source-control PR, message bus, etc.)
  │
  ▼ Contributor drafts the artifact (local only; a draft has no status)
  │
  ▼ Contributor submits for review → status: proposed
  │   For policies: shadow mode activates automatically
  │   For other artifacts: staged in proposed state
  │
  ▼ Governance Matrix evaluates the contribution:
  │   Is this contributor permitted to contribute this artifact type?
  │   Is the artifact in the correct domain for this contributor?
  │   Does the artifact pass structural validation?
  │   DENY → rejected with reason; no further processing
  │
  ▼ Review flow (per profile + artifact type):
  │   auto:         artifact activates immediately
  │   reviewed:     one platform admin or designated reviewer approves
  │   verified:     two independent reviewers approve
  │   authorized:   N members of declared authority group record decisions
  │
  ▼ On approval → status: active
  │   For policies: shadow mode results reviewed; full enforcement begins
  │   For resource type specs: available in registry
  │   For catalog items: visible in service catalog (per RBAC)
  │
  ▼ Lifecycle managed by contributor (deprecate, retire)
      Subject to platform admin override at any time
```

### 4.2 Review Requirements by Contributor and Artifact Type (Substrate Defaults)

Review requirements are profile-governed. The substrate defaults are:

| Artifact Type | Platform Admin | Consumer/Tenant | Service Provider |
|--------------|---------------|-----------------|-----------------|
| Tenant-domain policy | auto | set by the profile | reviewed |
| Resource Type Spec (Org tier) | auto | ❌ | reviewed |
| Resource Type Spec (Community tier) | reviewed | ❌ | verified |
| Provider Catalog Item | auto | ❌ | reviewed |
| Service Layer | auto | ❌ | reviewed |
| Governance Matrix Rule (tenant) | auto | verified | ❌ |
| Governance Matrix Rule (platform) | reviewed | ❌ | ❌ |
| Accreditation | reviewed | ❌ | reviewed |

**Profile override.** A profile may raise any cell above to a stricter review level (`contribution.review_level`, per contributor type and artifact type), and may make shadow mode optional or required (`contribution.shadow_mode`). UDLM sets no override. What each standard posture requires is stated by the UDLM Profile Set, not here (row 140: UDLM ships the profile mechanism, not the postures).

---

## 5. Consumer Contribution Model (Contract)

### 5.1 Consumer as Policy Author

Consumers are not passive requesters. Tenant admins and designated Tenant members with the `policy_owner` role can define and maintain their own Tenant-domain policies directly.

**What this enables:**
- A Payments team defining their own cost ceiling compliance-class Validation Policy: "Reject any VM request over $500/month"
- An Operations team defining their own expiry Transformation: "All dev VMs get a 30-day TTL injected"
- A Security team defining their own governance matrix rule: "Our Tenant never sends confidential data to unaccredited providers"

**The scope constraint MUST be enforced by the substrate, not by convention.** When a consumer submits a policy with `domain: tenant`, the implementation MUST validate that the contributing actor belongs to that Tenant. Attempts to submit platform or system domain policies MUST be rejected by the Governance Matrix at contribution time.

### 5.2 Consumer Contribution Wire Shape (Normative)

```text
POST /api/v1/contribute/policy

Authorization: Bearer <token>
X-Tenant: <tenant-uuid>

{
  "policy_type": "validation",
  "enforcement_class": "compliance",
  "handle": "tenant/payments/validation/cost-ceiling",
  "domain": "tenant",
  "concern_type": "operational",
  "enforcement": "soft",
  "match": {
    "payload_type": "request.policies_evaluated",
    "conditions": [
      { "field": "payload.cost_estimate.per_month", "operator": "gt", "value": 500 }
    ]
  },
  "output": {
    "decision": "deny",
    "reason": "Estimated monthly cost exceeds Tenant budget ceiling of $500"
  },
  "shadow_mode": true,           # start in shadow mode (proposed status)
  "commit_message": "Add monthly cost ceiling compliance-class Validation Policy for Payments Tenant"
}

Response 202 Accepted:
{
  "contribution_uuid": "<uuid>",
  "artifact_type": "policy",
  "policy_handle": "tenant/payments/validation/cost-ceiling",
  "status": "proposed",
  "shadow_mode": true,
  "review_required": true,
  "review_type": "reviewed",
  "reviewer_group": "platform-admins",
  "shadow_results_url": "/.../shadow/<policy_uuid>"
}
```

---

## 6. Service Provider Contribution Model (Contract)

### 6.1 Provider as Resource Type Publisher

**Resource Type Authority vs Service Provider Publisher — the distinction:**

The **Resource Type Authority** is the team responsible for defining and maintaining the Resource Type Specification — the vendor-neutral contract all providers must implement. The authority may be a UDLM project maintainer (Tier 1), a named community maintainer (Tier 2), or an organization's domain team (Tier 3).

A **Service Provider** implements that specification in their Catalog Item and publishes provider_specific extensions and Service Layers on top of it. A provider is the publisher of their catalog item — not necessarily the author of the underlying Resource Type Spec.

In many cases they are the same team: a networking team may both define `VLAN` as the Resource Type Authority AND register as the Service Provider that realizes VLANs. In other cases they are different: a platform team defines `Machine.VM` as the Resource Type Authority, and multiple compute providers each independently register Catalog Items implementing that specification.

Service Providers are first-class contributors of the resource type definitions that consumers request. A provider registering a new virtual machine offering publishes the Resource Type Specification, the Catalog Item, and the Service Layer that consumers use to interact with it.

Provider contributions flow through the same registry governance as all other registry entries — submitted, reviewed per profile requirements, activated when approved.

### 6.2 Provider Contribution Wire Shape (Normative)

```text
POST /api/v1/provider/contribute/resource-type-spec

Authorization: mTLS + provider credential

{
  "resource_type_fqn": "Volume.Gluster",
  "tier": "organization",
  "version": "1.0.0",
  "schema": {
    "fields": [
      { "field_name": "capacity_gb", "type": "integer", "required": true },
      { "field_name": "replication_factor", "type": "integer",
        "default": 3, "constraint": { "min": 1, "max": 5 } },
      { "field_name": "encryption_at_rest", "type": "boolean", "default": true }
    ]
  },
  "portability_class": "provider_specific",
  "commit_message": "Publish DistributedVolume resource type v1.0.0"
}

Response 202 Accepted:
{
  "contribution_uuid": "<uuid>",
  "resource_type_fqn": "Volume.Gluster",
  "status": "proposed",
  "review_required": true,
  "review_type": "reviewed"
}
```

### 6.3 Provider Service Layer Contribution

Providers contribute Service Layers that are applied during request assembly for their resource types:

```
POST /api/v1/provider/contribute/service-layer

{
  "resource_type_fqn": "Machine.VM",
  "layer_handle": "providers/eu-west-prod-1/layers/vm-defaults",
  "layer_type": "service",
  "provider_uuid": "<uuid>",
  "version": "2.0.0",
  "fields": {
    "hypervisor": { "value": "KVM", "metadata": { "override": "immutable" } },
    "network_segment": { "value": "prod-segment-01" },
    "backup_enabled": { "value": true }
  }
}
```

---

## 7. Federation Contribution Model (Contract)

### 7.1 Peer Implementation as Contributor

A federated peer implementation is a contributor to the receiving implementation's artifact stores, subject to the federation trust posture. This enables:

- **Hub implementation contributing policy templates** to Regional peers — standard compliance policies distributed from a central Hub
- **Community registry contributions** — a community-maintained peer publishing Verified Community resource type specs to subscribing organizations
- **Provider contributions across peer boundaries** — a provider registered with Peer-A contributing its resource type specs to Peer-B through a verified federation relationship

### 7.2 Federation Contribution Trust Model (Closed Vocabulary)

Federation contributions inherit the federation trust posture of the contributing peer:

| Peer trust posture | Contribution review requirement | Artifact types permitted |
|-------------------|--------------------------------|------------------------|
| `verified` | set by the profile (`auto` or `reviewed`) | Registry entries, policy templates, service layers |
| `vouched` | reviewed always | Registry entries, service layers only |
| `provisional` | `authorized` tier approval | Registry entries only (no policies) |

**Hard substrate rule:** A peer implementation MUST NOT contribute artifacts at a higher domain level than its trust posture permits. A `vouched` peer cannot contribute system-domain policies. This is enforced by the Governance Matrix at the federation contribution boundary.

### 7.3 Federation Contribution Flow

```text
Peer implementation publishes a contribution bundle:
  Content: resource type specs, policy templates, or layers
  Transport: federation tunnel (mTLS, signed, scoped credential)
  Metadata: contributing_peer_uuid, trust_posture, artifact_list

Receiving implementation evaluates:
  1. Governance Matrix: is this peer permitted to contribute this artifact type?
  2. Signature verification: bundle signed by peer's private key?
  3. Structural validation: artifacts conform to substrate schemas?
  4. Domain scope check: artifacts within peer's permitted domain?

On validation pass:
  Artifacts enter proposed status in receiving implementation's policy/registry store
  Review flow per receiving implementation's profile + peer trust posture

On approval:
  Artifacts become active in receiving implementation
  Source attribution: contributed_by.peer_uuid, contributed_by.trust_posture
```

### 7.4 Hub Policy Distribution (Contract)

In a Hub-Spoke federation, the Hub peer is the authoritative source for platform-wide policy templates. Regional peers subscribe to the Hub's policy distribution feed:

```yaml
# illustrative: shape of a hub distribution feed, not schema-checked
hub_policy_distribution:
  hub_peer_uuid: <uuid>
  distribution_type: push          # Hub pushes on policy change
  auto_approve_from_hub: false     # the active profile's value; UDLM sets none
  policy_handles_subscribed:
    - "system/compliance/hipaa/*"
    - "system/governance/drift-remediation"
  # Regional peer always reviews before activating
  # Hub cannot force-activate policies on Regional peers
```

---

## 8. Artifact Lifecycle Across Contributors

### 8.1 Contributor Ownership and Transfer

Every artifact is owned by its contributor at creation. Ownership can be transferred:
- Consumer-authored policies transfer to a new Tenant admin when the original actor departs
- Provider-contributed catalog items remain owned by the provider registration
- Federation-contributed artifacts are owned by the contributing peer implementation

Ownership transfer requires the receiving owner's explicit acceptance (same model as entity ownership transfer in the Consumer API).

### 8.2 Platform Admin Override

Platform admins can override any contributor's artifact lifecycle at any time:
- Suspend an active consumer-authored policy that is causing harm
- Retire a provider-contributed resource type spec that is no longer safe
- Reject a proposed federation contribution without providing a public reason (security discretion)

Override actions MUST always be audited with the overriding admin's actor UUID and reason.

### 8.3 Deprecation and Sunset

Contributors deprecate their own artifacts. When a Service Provider deprecates a resource type spec:
1. All consumers using that type receive deprecation notifications
2. A sunset period is declared — the per-profile minimums are owned by [registry-governance](registry-governance.md) §5 (`REG-DP-*`, the profile-governed sunset table)
3. During sunset: new requests using the deprecated spec are warned; existing resources unaffected
4. After sunset: new requests using the deprecated spec are blocked
5. Platform admin must confirm final retirement

### 8.4 Orphaned Artifacts

When a contributor's access is revoked (actor departs, provider deregisters, peer federation ends):
- Active artifacts remain active — orphaned artifacts do not automatically deactivate
- A platform admin is notified: "Artifact tenant/payments/validation/cost-ceiling has no active owner"
- Platform admin assigns a new owner or explicitly retires the artifact
- Auto-retire-on-orphan is a profile setting (`contribution.auto_retire_orphans`, boolean); UDLM sets none

---

## 9. Contributor attribution

Attribution has two parts with two homes.

**Who may author the record, and the review it needs**, is on the record: its `contributor` block.

```yaml
# illustrative: shape of the record, not schema-checked
contributor:
  contributor_type: tenant_admin     # platform_admin | tenant_admin | consumer | provider | system
  review: per_profile                # auto | per_profile | none | dual_approval
```

**Who actually submitted it, how, and who approved it** is on the submission's audit record
(`audit-record.schema.json`). The record carries the acting identity, the tenant, the method
(API, GUI, source-control pull request, federation push), the pull request if there is one, and
the approving reviewers. That record is immutable, so attribution cannot be rewritten after the
fact.

---

## 10. Rules

| Rule | Statement |
|------|-----------|
| `FCM-001` | Every UDLM data artifact has a contributor. Its `contributor` block says who may author it and the review it needs; the submission's audit record names who did, and is immutable. |
| `FCM-002` | Contributor permissions are enforced by the Governance Matrix at submission time. Domain scope violations are hard DENY — they cannot be overridden by the contributor. |
| `FCM-003` | All contributions flow through the universal pipeline. No contributor can write directly to the authoritative artifact store without review (unless the active profile grants auto-approval for that contributor type and artifact type combination). |
| `FCM-004` | A policy change from any contributor is shadow-run while under review (layering-and-versioning §4b.3). Shadow results must be available before the active profile's shadow review period expires. |
| `FCM-005` | Platform admins may override any contributor's artifact lifecycle at any time. Override actions are audited. |
| `FCM-006` | Orphaned artifacts (contributor access revoked) do not automatically deactivate. A platform admin assigns a new owner or explicitly retires them. Exception: where the active profile sets `contribution.auto_retire_orphans`, orphaned artifacts retire automatically. |
| `FCM-007` | Federation contributions from peer implementations are scoped by the peer's federation trust posture. Verified peers: the review level the active profile sets. Vouched peers: reviewed always. Provisional peers: authorized approval. |
| `FCM-008` | Contributor-tier scope limits are absolute. A consumer-authored policy in the tenant domain cannot affect the system or platform domain regardless of the policy's declared match conditions. |

---

*UDLM substrate document. Implementation-specific contribution store structure, review queue / approval workflow mechanics (GitOps PR transport, branch protection rules), contribution pipeline orchestration, consumer/provider contribution enforcement code, and federation contribution synchronization mechanics live in the consuming implementation's documentation.*
