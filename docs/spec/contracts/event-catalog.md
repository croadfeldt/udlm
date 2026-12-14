# UDLM — Event Catalog

**What this settles.** The single authoritative source for every event type: what events
exist, when each fires, and what its payload contains. Any document referencing an event type
is authoritative only if it agrees with this catalog — conflicts resolve in favor of this
document. Delivery (pipeline, audience resolution, urgency routing, Message Bus) is
implementation concern, defined in the consuming implementation's docs.

**In one breath.** Every event shares one envelope (§1) with event-specific fields under
`payload`; delivery is **at-least-once**, so consumers implement idempotency on `event_uuid`;
**per-entity ordering is guaranteed, cross-entity ordering is not**.

**Background — read first** (skip if you have it):
[universal-audit.md](universal-audit.md) — events and audit records are distinct surfaces; the
envelope timestamp inherits the Commit Log's authoritative instant ·
[credentials.md](../governance/credentials.md) — the credential lifecycle the `credential.*`
events narrate.

---

## 1. Base Envelope

Every control-plane event shares a common envelope. Event-specific fields are in the `payload` object. The envelope follows the CloudEvents core as a pattern: each core attribute has a UDLM field, so a binding can carry an event as a CloudEvent (standards adoption register, CloudEvents — PATTERN).

```yaml
# illustrative: the event envelope; no registry schema governs events
# UDLM Event Envelope — all events
event_uuid: <uuid>                  # RFC 9562 v7 (time-ordered — identifier-scheme §2.1); idempotency key; stable across retries
event_type: <string>                # fully qualified: domain.event_name
event_schema_version: "1.0"         # increments on breaking payload changes
timestamp: <RFC 3339 UTC 'Z'>       # from Commit Log — authoritative source of truth (common-elements §8.1);
                                    # inherits the Commit Log's microsecond-precision instant (universal-audit §7)
implementation_version: <semver>    # version of the implementation instance that generated the event
implementation_instance_uuid: <uuid> # identifies the implementation instance (federation context)

subject:
  entity_uuid: <uuid | null>        # primary entity this event concerns
  entity_type: <string | null>      # entity type FQN (e.g. Machine.VM)
  entity_handle: <string | null>    # human-readable identifier
  tenant_uuid: <uuid | null>        # tenant scope; null for system-scope events
  actor_uuid: <uuid | null>         # actor who triggered the event; null for system events

urgency: critical | high | medium | low | info   # governs notification routing

payload: {}                         # event-specific fields — see Section 3+

links:
  self: <url>                       # the control plane API URL for the subject entity or record
  audit_record: <url>               # the control plane API URL for the audit record for this event
```

### 1.1 Urgency Levels

| Urgency | Meaning | Delivery expectation |
|---------|---------|---------------------|
| `critical` | Security or compliance event requiring immediate action | Push notification; page if configured |
| `high` | Significant operational event; action likely required | Push notification |
| `medium` | Notable event; review recommended | Standard delivery |
| `low` | Informational; action unlikely required | Standard delivery |
| `info` | Observational; no action expected | Batch or webhook only |

### 1.2 Schema Versioning

`event_schema_version` increments when breaking changes occur to the `payload` schema for an event type. Consumers should validate against the declared version. Non-breaking additions (new optional fields) do not increment the version.

---

## 2. Event Domain Index

| Domain | Events | Description |
|--------|--------|-------------|
| `request.*` | 19 | Request pipeline lifecycle |
| `entity.*` | 15 | Resource entity lifecycle |
| `reservation.*` | 3 | Reservation holds in two-phase realization (§4) |
| `drift.*` | 4 | Drift detection and resolution |
| `provider.*` | 7 | Provider registration, health, capability and capacity |
| `provider_update.*` | 5 | Provider-initiated update lifecycle |
| `rehydration.*` | 5 | Entity rehydration lifecycle |
| `policy.*` | 6 | Policy contribution lifecycle and governance refusals |
| `override.*` | 3 | Policy override requests and decisions (§9a) |
| `credential.*` | 4 | Credential lifecycle |
| `approval.*` | 4 | Approval pipeline |
| `tier_registry.*` | 4 | Authority tier registry changes |
| `audit.*` | 3 | Audit integrity (Merkle) |
| `dependency.*` | 2 | Entity dependency events (drift events catalogued in §14) |
| `stakeholder.*` | 1 | Stakeholder notifications |
| `allocation.*` | 2 | Resource allocation events |
| `ingestion.*` | 3 | Brownfield ingestion lifecycle |
| `governance.*` | 3 | Catalog and profile governance |
| `security.*` | 3 | Security events |
| `sovereignty.*` | 2 | Sovereignty constraint events |
| `federation.*` | 1 | Federation tunnel events |
| `auth.*` | 1 | Authentication provider events |
| `conformance.*` | 3 | UDLM conformance lifecycle (version deprecation, bundle updates, level changes) |
| `schema.*` | 1 | Schema bundle updates |
| `process.*` | 1 | Process Resource execution events (§17a) |
| `maintenance.*` | 3 | Provider maintenance on the resources it hosts (§17c) |
| `discovery.*` | 1 | Discovery cycle completion (§17c) |
| `recovery.*` | 1 | Timeouts that trigger a Recovery Policy (§17c) |
| `rate_limit.*` | 1 | Rate-limit soft thresholds (§17c) |
| `registry.*` | 1 | Registry synchronization (§17c) |
| `information.*` | 5 | Changes to records an Information Provider references (§17c) |
| `subscription.*` | 15 | Subscription lifecycle (§17b; defined in subscription-lifecycle.md) |
| `accreditation.*` | 8 | Accreditation verification lifecycle (§20) |
| `itsm.*` | 3 | ITSM integration record lifecycle (§21) |
| `group.*` | 4 | grouping lifecycle (appendix) |
| `authorization.*` | 1 | Cross-tenant authorization events (appendix) |
| **Total** | **148** | across 36 domains |

---

## 3. Request Events (`request.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `request.submitted` | info | Consumer submitted a request via API or UI |
| `request.intent_captured` | info | Intent State created; entity UUID assigned |
| `request.layers_assembled` | info | Layer assembly complete; composite payload ready for policy evaluation |
| `request.policies_evaluated` | info | Policy evaluation complete; score computed; routing tier determined |
| `request.requires_approval` | medium | Score routed to `reviewed`, `verified`, or `authorized` tier; pipeline holds |
| `request.approved` | info | Required tier approval recorded; pipeline resumes |
| `request.placement_complete` | info | Provider placement complete; Requested State committed |
| `request.dispatched` | info | Payload dispatched to provider(s) |
| `request.compound_assembled` | info | Composite service payload assembled |
| `request.dependencies_resolved` | info | Constituent dependencies resolved (composite service) |
| `request.realized` | medium | Provider confirmed implementation; Realized State written |
| `request.failed` | high | Request failed at any stage |
| `request.gating_rejected` | high | Compliance-class Validation Policy denied the request |
| `request.cancelled` | low | Consumer cancelled; pipeline terminated |
| `request.progress_updated` | info | Provider sent interim progress update; constituent_status updated |
| `request.pending_dependency` | info | A request waits for a request it depends on (request-dependency-graph); queryable and cancellable, no own timeout |
| `request.schedule_deadline_missed` | high | A scheduled request's `not_after` deadline passed before dispatch; terminal (scheduled-requests) |
| `request.policy_blocked` | high | A policy blocked the request and no automatic resolution applied; the request takes the `POLICY_BLOCKED` outcome (policy-contract §18.8) |
| `request.resolution_chosen` | info | The consumer chose how to resolve a blocked request: modify, request override, cancel or escalate (policy-contract §18.8) |

### 3.1 Payload Schemas

#### `request.submitted` / `request.intent_captured`
```yaml
payload:
  request_uuid: <uuid>
  catalog_item_uuid: <uuid>
  catalog_item_handle: <string>
  resource_type: <string>            # FQN e.g. Machine.VM
  submitted_fields: {}               # consumer-declared fields (may be partial)
```

#### `request.layers_assembled` / `request.policies_evaluated`
```yaml
payload:
  request_uuid: <uuid>
  risk_score: <0-100>                # present after policies_evaluated
  routing_tier: auto | reviewed | verified | authorized | <custom>
  score_drivers:                     # top contributing signals
    - signal: operational_gating
      contribution: 12
```

#### `request.requires_approval`
```yaml
payload:
  request_uuid: <uuid>
  approval_uuid: <uuid>
  required_tier: reviewed | verified | authorized | <custom>
  required_tier_gravity: routine | elevated | critical
  risk_score: <0-100>
  window_expires_at: <RFC 3339 UTC 'Z'>
  dcmgroup_uuid: <uuid | null>       # non-null for authorized tier
  quorum_required: <N | null>
```

#### `request.realized` / `request.failed`
```yaml
payload:
  request_uuid: <uuid>
  provider_uuid: <uuid>
  outcome: realized | failed | degraded
  failure_reason: <string | null>
  realized_fields: {}                # key provider-returned values (IP, VM ID, etc.)
  composite_status: <string | null>  # for composite requests
```

#### `request.gating_rejected`
```yaml
payload:
  request_uuid: <uuid>
  policy_handle: <string>
  enforcement_class: compliance | operational
  rejection_reason: <string>
  risk_score: <0-100>
```

---

## 4. Entity Lifecycle Events (`entity.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `entity.realized` | medium | Entity first realized; Realized State written |
| `entity.state_changed` | medium | Entity lifecycle state transition. |
| `entity.degraded` | high | The hosting provider reports a realized resource degraded but still operating (provider-contract §6) |
| `entity.health_changed` | medium | The hosting provider reports a change in a realized resource's health (provider-contract §6) |
| `entity.modified` | info | Entity fields updated (Day-2 operation) |
| `entity.ttl_warning` | medium | TTL expires within declared warning window |
| `entity.ttl_expired` | high | TTL reached; expiry action triggered |
| `reservation.ttl_changed` | medium | A reservation hold's granted TTL changed — provider-initiated extend/shorten (provider-contract §6a two-phase realization) |
| `reservation.expired` | high | A reservation hold's TTL lapsed without commit; the hold is **implicitly released** (auto-dropped). The control plane audits and updates the request (re-reserve / re-plan) |
| `reservation.expiry_unconfirmed` | critical | **control-plane-authored backstop:** the hold's TTL lapsed and the provider did **not** emit `reservation.expired` within `reservation_reconcile_grace`. The control plane emits this, force-resolves via `RELEASE_AND_NOTIFY_AFFECTED`, and flags provider non-conformance |
| `entity.suspended` | high | Entity entered SUSPENDED state |
| `entity.resumed` | medium | Entity exited SUSPENDED state |
| `entity.decommissioning` | medium | Decommission initiated, by the pipeline or by the hosting provider's notice that it is retiring the underlying resource |
| `entity.decommissioned` | low | Entity fully decommissioned; resources released. |
| `entity.decommission_deferred` | medium | Decommission blocked by active stakes |
| `entity.ownership_transferred` | medium | Ownership moved to a different Tenant |
| `entity.pending_review` | medium | Entity entered PENDING_REVIEW state |
| `entity.expired` | high | Entity reached terminal expired state |

### 4.1 Payload Schemas

#### `entity.realized`
```yaml
payload:
  request_uuid: <uuid>
  provider_uuid: <uuid>
  realized_fields: {}                # key fields returned by provider
  composite_entity: <bool>           # true for composite service composite services
  composite_status: <string | null>
```

#### `entity.state_changed`
```yaml
payload:
  previous_state: <string>
  new_state: <string>
  triggered_by: ttl | decommission | consumer | policy | provider | system
  reason: <string | null>
```

#### `entity.ttl_warning` / `entity.ttl_expired`
```yaml
payload:
  ttl_expires_at: <RFC 3339 UTC 'Z'>
  expiry_action: decommission | suspend | notify_only
  warning_window: <ISO 8601 duration>  # e.g. P7D
```

#### `reservation.ttl_changed` / `reservation.expired`
```yaml
# Two-phase realization holds (provider-contract §6a, ADR-011).
payload:
  reservation_hold_uuid: <uuid>
  entity_uuid: <uuid>                   # the target the hold reserves
  provider_uuid: <uuid>
  granted_ttl: <ISO 8601 duration>      # ttl_changed: the new granted TTL
  expires_at: <RFC 3339 UTC 'Z'>        # ttl_changed: new absolute expiry
  change_direction: extend | shorten    # ttl_changed only — provider-initiated
  outcome: implicit_release             # reservation.expired only — hold auto-dropped, capacity freed
```

#### `reservation.expiry_unconfirmed`
```yaml
# control-plane-authored backstop when a provider misses its required reservation.expired (provider-contract §6a).
payload:
  reservation_hold_uuid: <uuid>
  entity_uuid: <uuid>
  provider_uuid: <uuid>                 # the non-conformant provider
  expires_at: <RFC 3339 UTC 'Z'>        # the hold's original expiry
  grace_elapsed: <ISO 8601 duration>    # reservation_reconcile_grace waited before the control plane acted
  recovery_action: RELEASE_AND_NOTIFY_AFFECTED
  affected_holds: [<reservation_hold_uuid>, ...]  # dependent holds explicitly released
  authored_by: dcm                      # provenance — the control plane, not the provider
```

#### `entity.decommissioning` / `entity.decommissioned`
```yaml
payload:
  initiated_by: <actor_uuid | null>
  initiated_at: <RFC 3339 UTC 'Z'>
  reason: <string | null>
  stakes_resolved: <bool>
  credential_revocation_status: complete | partial | pending
```

#### `entity.decommission_deferred`
```yaml
payload:
  blocking_stakes:
    - stake_uuid: <uuid>
      stake_type: required | preferred | optional   # canonical stake vocabulary — defers to ownership-sharing-allocation (data-model-core §7)
      stakeholder_tenant_uuid: <uuid>
      stakeholder_entity_uuid: <uuid>
  retry_after: <RFC 3339 UTC 'Z' | null>
```

#### `entity.ownership_transferred`
```yaml
payload:
  previous_owner_tenant_uuid: <uuid>
  new_owner_tenant_uuid: <uuid>
  transfer_reason: <string | null>
  transferred_by: <actor_uuid>
```

---

## 5. Drift Events (`drift.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `drift.detected` | high | Discovered State differs from Realized State |
| `drift.severity_escalated` | high | Drift severity increased (e.g. minor → significant) |
| `drift.resolved` | low | Drift resolved via REVERT or UPDATE_DEFINITION |
| `drift.escalated` | high | Drift escalated to human review |

### 5.1 Payload Schemas

#### `drift.detected`
```yaml
payload:
  drift_record_uuid: <uuid>
  drift_severity: minor | significant | critical      # canonical enum (data-model-core §7, D6)
  drifted_fields:
    - field: <string>                # field path e.g. "cpu_count"
      realized_value: <any>
      discovered_value: <any>
  discovery_run_uuid: <uuid>
  discovered_at: <RFC 3339 UTC 'Z'>
```

#### `drift.severity_escalated`
```yaml
payload:
  drift_record_uuid: <uuid>
  previous_severity: minor | significant | critical
  new_severity: minor | significant | critical
  escalation_trigger: time_elapsed | field_count | field_sensitivity
```

#### `drift.resolved`
```yaml
payload:
  drift_record_uuid: <uuid>
  resolution: REVERT | UPDATE_DEFINITION | MANUAL
  resolved_by: <actor_uuid | null>
  resolved_at: <RFC 3339 UTC 'Z'>
```

---

## 6. Provider Events (`provider.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `provider.registered` | info | Provider successfully registered and activated |
| `provider.deregistered` | medium | Provider deregistered; active entities may be affected |
| `provider.healthy` | info | Provider health check returned healthy after unhealthy period |
| `provider.unhealthy` | high | Provider health check failed |
| `provider.degraded` | high | Provider reporting degraded capacity |
| `provider.capability_changed` | medium | A provider's declared capabilities or a capability version changed; accreditation bindings are re-evaluated (accreditation-and-authorization-matrix §3.3) |
| `provider.capacity_changed` | info | A provider pushed a change to its free capacity, so placement reads current values (provider-contract §6, §8) |

### 6.1 Payload Schemas

#### `provider.registered` / `provider.deregistered`
```yaml
# illustrative: event payload fields; no registry schema governs events
payload:
  provider_uuid: <uuid>
  provider_type: service_provider | information_provider | process_provider | peer_dcm
  # The provider KINDS of docs/spec/contracts/provider-contract.md §8/§9 (data-model-core §7 [D5],
  # ADR-PROV-002 capability model). There is no auth_provider (or credential_provider) kind —
  # auth/credential issuance/notification/ITSM/telemetry are CAPABILITIES a kind declares;
  # peer_dcm is the federation kind (provider-contract §8.5).
  provider_handle: <string>
  resource_types_affected: [<string>]  # on deregistered: types now unserviced
  active_entity_count: <int>           # on deregistered: entities at risk
```

#### `provider.unhealthy` / `provider.degraded`
```yaml
payload:
  provider_uuid: <uuid>
  health_check_uuid: <uuid>
  failure_reason: <string>
  consecutive_failures: <int>
  last_healthy_at: <RFC 3339 UTC 'Z'>
  affected_resource_types: [<string>]
```

---

## 7. Provider Update Events (`provider_update.*`)

Provider-initiated update notifications — when a provider reports a change to an entity it manages.

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `provider_update.submitted` | medium | Provider submitted an update notification for a realized entity |
| `provider_update.requires_approval` | medium | Provider update requires consumer approval before applying |
| `provider_update.approved` | info | Consumer approved; Realized State updated |
| `provider_update.rejected` | medium | Consumer rejected; update becomes tracked drift |
| `provider_update.auto_approved` | info | Update auto-approved per policy |

### 7.1 Payload Schema

```yaml
payload:
  provider_update_uuid: <uuid>
  provider_uuid: <uuid>
  update_type: patch | deprecation | security_advisory | capacity_change
  update_summary: <string>
  proposed_field_changes: {}         # what the provider wants to change
  approval_required: <bool>
  approval_uuid: <uuid | null>
```

---

## 8. Rehydration Events (`rehydration.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `rehydration.started` | info | Rehydration pipeline initiated |
| `rehydration.paused` | medium | Rehydration paused (e.g. waiting on dependent constituent) |
| `rehydration.interrupted` | high | Rehydration interrupted by error or cancellation |
| `rehydration.completed` | medium | All constituents rehydrated; entity OPERATIONAL |
| `rehydration.blocked` | high | Rehydration blocked — provider unavailable or policy prevents |

### 8.1 Payload Schema

```yaml
payload:
  rehydration_uuid: <uuid>
  trigger: ttl_expiry | manual | drift_recovery | system
  constituents_total: <int>
  constituents_complete: <int>
  block_reason: <string | null>      # for rehydration.blocked
```

---

## 9. Policy Events (`policy.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `policy.activated` | medium | Policy promoted from shadow to active |
| `policy.deactivated` | medium | Policy deactivated |
| `policy.evaluated` | info | Policy evaluated against a request payload (shadow or active) |
| `policy.shadow_result` | info | Shadow evaluation diverged from expected outcome |
| `policy.sovereignty_egress_denied` | high | A crossing of a declared sovereignty boundary was refused; names the boundary and the refusing rule (GMX-011) |
| `policy.field_scope_violation` | high | A write touched a field outside the actor's scope; names the field path and the excluding rule (GMX-013) |

### 9.1 Payload Schema

#### `policy.activated` / `policy.deactivated`
```yaml
payload:
  policy_uuid: <uuid>
  policy_handle: <string>
  policy_type: validation | transformation | recovery | orchestration_flow
  enforcement_class: compliance | operational    # for validation
  shadow_period_days: <int>
  approved_by: <actor_uuid>
```

#### `policy.shadow_result`
```yaml
payload:
  policy_uuid: <uuid>
  request_uuid: <uuid>
  shadow_decision: allow | deny | transform
  active_decision: allow | deny | transform      # what active policies decided
  diverged: <bool>
  divergence_detail: <string | null>
```

---

## 9a. Override Events (`override.*`)

The override flow itself is control-plane (policy-contract §18.9); these are the events it publishes.

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `override.requested` | medium | A consumer requested an override for a blocked request; the request enters `PENDING_OVERRIDE` |
| `override.approved` | medium | An approver approved the override; the pipeline resumes from the blocked stage |
| `override.rejected` | medium | An approver rejected the override, or its window lapsed |

---

## 10. Credential Events (`credential.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `credential.rotating` | medium | Rotation initiated; transition window open |
| `credential.revoked` | high | Credential revoked; all holders must stop using |
| `credential.idle` | medium | Credential not retrieved within profile threshold |
| `credential.expired` | medium | Credential reached `expires_at`; no longer valid |

### 10.1 Payload Schema

#### `credential.rotating`
```yaml
payload:
  credential_uuid: <uuid>           # old credential
  new_credential_uuid: <uuid>
  rotation_trigger: pre_expiry | scheduled | security_event | actor_request
  transition_window_ends: <RFC 3339 UTC 'Z'>
  retrieval_url: <url>              # where to retrieve new value
```

#### `credential.revoked`
```yaml
payload:
  credential_uuid: <uuid>
  revocation_trigger: actor_deprovisioned | entity_decommissioned | security_event | ...
  revocation_reason: <string>
  effective_at: <RFC 3339 UTC 'Z'>
  entity_uuid: <uuid | null>
```

#### `credential.idle`
```yaml
payload:
  credential_uuid: <uuid>
  credential_type: <string>
  issued_at: <RFC 3339 UTC 'Z'>
  threshold_elapsed: <ISO 8601 duration>
  retrieval_count: 0
```

---

## 11. Approval Events (`approval.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `approval.decision_recorded` | info | A reviewer recorded an approve or reject decision |
| `approval.quorum_reached` | medium | Authorized tier quorum satisfied; pipeline resuming |
| `approval.window_expiring` | medium | Approval window approaching expiry (75% elapsed) |
| `approval.expired` | high | Approval window expired without decision |

### 11.1 Payload Schema

#### `approval.decision_recorded`
```yaml
payload:
  approval_uuid: <uuid>
  subject_type: request | policy_contribution | provider_registration | federation_contribution
  subject_uuid: <uuid>
  required_tier: reviewed | verified | authorized | <custom>
  decision: approve | reject
  voter_uuid: <uuid>
  recorded_via: dcm_admin_ui | servicenow | jira | slack_bot | api_direct | other
  votes_recorded: <int>
  quorum_required: <int | null>
  quorum_reached: <bool>
```

#### `approval.expired`
```yaml
payload:
  approval_uuid: <uuid>
  subject_type: <string>
  subject_uuid: <uuid>
  required_tier: <string>
  votes_recorded: <int>
  quorum_required: <int | null>
  expiry_action: reject | escalate
```

---

## 12. Tier Registry Events (`tier_registry.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `tier_registry.proposed` | medium | Tier registry change proposed; impact assessment starting |
| `tier_registry.impact_assessed` | medium | Tier impact diff complete; review may be required |
| `tier_registry.degradation_detected` | high | SECURITY_DEGRADATION items found; activation blocked |
| `tier_registry.activated` | medium | Tier registry change activated; new list in effect |

### 12.1 Payload Schema

#### `tier_registry.proposed`
```yaml
payload:
  registry_change_uuid: <uuid>
  proposed_by: <actor_uuid>
  tiers_added: [<string>]
  tiers_removed: [<string>]
  tiers_repositioned: [<string>]
```

#### `tier_registry.impact_assessed`
```yaml
payload:
  registry_change_uuid: <uuid>
  degradations: <int>
  broken_references: <int>
  profile_gaps: <int>
  upgrades: <int>
  activation_blocked: <bool>
```

#### `tier_registry.degradation_detected`
```yaml
payload:
  registry_change_uuid: <uuid>
  affected_item_uuid: <uuid>
  affected_item_type: <string>
  tier_name: <string>
  old_gravity: none | routine | elevated | critical
  new_gravity: none | routine | elevated | critical
  acceptance_required_by: <RFC 3339 UTC 'Z'>
```

---

## 13. Audit Events (`audit.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `audit.integrity_alert` | critical | Merkle verification failed (inclusion/consistency proof); audit trail may be compromised |
| `audit.integrity_break` | critical | Explicit integrity break detected in the audit Merkle tree |
| `audit.forward_failed` | high | Audit record failed to forward to external audit sink |

### 13.1 Payload Schema

#### `audit.integrity_alert`
```yaml
payload:
  affected_record_uuid: <uuid>
  expected_hash: <string>
  actual_hash: <string>
  leaf_range_start: <uuid>
  leaf_range_end: <uuid>
  records_in_range: <int>
```

---

## 14. Dependency and Stakeholder Events

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `dependency.state_changed` | medium | A dependency entity changed state; dependents may be affected |
| `dependency.drift_detected` | medium (declared edge missing in observed) / info (others) | Observed dependency set returned by a Service Provider's introspection endpoint differs from the declared dependency graph for the same entity. See [Service Dependencies](../foundations/service-dependencies.md) §3a.4. |
| `stakeholder.resource_decommissioning` | medium | Resource this actor has a stake in is being decommissioned |
| `allocation.pool_capacity_low` | high | Allocation pool approaching capacity limit |
| `allocation.released` | info | Allocation returned to pool |

### 14.1 Payload Schemas

#### `dependency.state_changed`
```yaml
payload:
  dependency_entity_uuid: <uuid>
  previous_state: <string>
  new_state: <string>
  dependent_entity_uuids: [<uuid>]
  impact_assessment: degraded | blocked | unaffected
```

#### `dependency.drift_detected`
```yaml
# illustrative: a dependency drift event, declared and observed requirement side by side
payload:
  entity_uuid: <uuid>                # entity whose graph was compared
  reported_by_provider_uuid: <uuid>
  observed_at: <RFC 3339 UTC 'Z'>
  drift_cases:                       # one entry per differing edge
    - case: declared_missing_in_observed | observed_missing_in_declared | requirement_mismatch
      edge_ref:
        from_entity_uuid: <uuid>
        to_entity_ref: <object>      # entity_uuid or external_handle
      declared:
        present: <bool>
        requirement: <needs|wants|uses|null>   # depends_on only (service-dependencies §4)
      observed:
        present: <bool>
        requirement: <needs|wants|uses|null>
        observation_method: <string|null>
        confidence: <string|null>
  recommended_action: review | reintrospect | none
```

#### `stakeholder.resource_decommissioning`
```yaml
payload:
  resource_entity_uuid: <uuid>
  stake_type: required | preferred | optional   # canonical stake vocabulary — defers to ownership-sharing-allocation (data-model-core §7)
  decommission_at: <RFC 3339 UTC 'Z' | null>
  action_required: <bool>            # true for required stakes
  action_url: <url | null>
```

---

## 15. Ingestion Events (`ingestion.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `ingestion.transitional_created` | info | Brownfield entity created as Transitional entity |
| `ingestion.enriched` | info | Transitional entity enriched with additional data |
| `ingestion.promotion_approved` | medium | Transitional entity approved for promotion to full control-plane entity |

### 15.1 Payload Schema

```yaml
payload:
  ingestion_seal_uuid: <uuid — the admitting write's L2 seal (ADR-059)>
  source_system: <string>
  entity_handle: <string>
  confidence_level: high | medium | low
  missing_fields: [<string>]         # for ingestion.enriched
  promoted_entity_uuid: <uuid | null> # for ingestion.promotion_approved
```

---

## 16. Governance Events (`governance.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `governance.catalog_item_deprecated` | medium | Service catalog item marked for deprecation |
| `governance.profile_changed` | high | Active profile configuration changed |
| `governance.policy_trust_elevated` | medium | Policy provider trust level elevated |

### 16.1 Payload Schema

#### `governance.profile_changed`
```yaml
payload:
  previous_profile: <string>
  new_profile: <string>
  changed_by: <actor_uuid>
  effective_at: <RFC 3339 UTC 'Z'>
  affected_threshold_tiers: [<string>]
```

---

## 16a. Conformance and Schema Events (`conformance.*`, `schema.*`)

Conformance events let a UDLM-conformant peer signal lifecycle changes in its
conformance state and schema bundle. Other peers subscribe to these so they
can re-negotiate compatibility, refresh cached schemas, or plan migrations
before a deprecated major version is removed.

See [`CONFORMANCE.md`](../../../CONFORMANCE.md) §9 for the versioning and deprecation
policy that drives these events, and
[`schema-sharing.md`](schema-sharing.md) for the bundle update flow.

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `conformance.version_deprecated` | high | The publishing peer has deprecated a major UDLM version it previously supported. Per CONFORMANCE.md §9.2, peers receive at least 6 months notice before removal. |
| `conformance.level_changed` | medium | The publishing peer's conformance level changed (e.g., `partial` → `full`, or exclusions added/removed). |
| `conformance.declaration_updated` | low | The publishing peer's conformance declaration was re-published (e.g., after a fresh test-suite run or independent verification). |
| `schema.bundle_updated` | medium | The publishing peer published a new schema bundle version. Subscribers SHOULD refresh cached schemas. |

### 16a.1 Payload Schemas

#### `conformance.version_deprecated`
```yaml
payload:
  implementation:
    name: <string>             # e.g., "the control plane"
    vendor: <string>
    version: <semver>
  deprecated_udlm_version: <semver>   # the major version being deprecated
  remaining_supported_versions: [<semver>, ...]
  removal_at: <RFC 3339 UTC 'Z'>       # earliest date support will be removed
  reason: <string>             # human-readable rationale
  migration_guide_url: <string>
```

#### `conformance.level_changed`
```yaml
payload:
  implementation:
    name: <string>
    vendor: <string>
    version: <semver>
  previous_level: full | partial
  new_level: full | partial
  previous_exclusions: [<string>, ...]
  new_exclusions: [<string>, ...]
  effective_at: <RFC 3339 UTC 'Z'>
  conformance_declaration_url: <string>
```

#### `conformance.declaration_updated`
```yaml
payload:
  implementation:
    name: <string>
    vendor: <string>
    version: <semver>
  udlm_version: <semver>
  conformance_test_suite_version: <semver>
  self_certified_at: <RFC 3339 UTC 'Z'>
  independent_verification_uuid: <uuid> | null
  conformance_declaration_url: <string>
```

#### `schema.bundle_updated`
```yaml
payload:
  implementation:
    name: <string>
    vendor: <string>
    version: <semver>
  previous_bundle_version: <semver>
  new_bundle_version: <semver>
  changed_schemas: [{ category: <string>, id: <string>, version: <semver>, change_type: added | modified | removed }]
  schema_bundle_url: <string>
  published_at: <RFC 3339 UTC 'Z'>
```

---

## 17. Security and Sovereignty Events

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `security.unsanctioned_provider_write` | critical | Provider wrote to an entity without a corresponding Requested State record |
| `security.credential_compromised` | critical | An implementation or provider reports a credential compromised; emergency rotation follows (credentials §5) |
| `security.anomalous_usage_detected` | critical | An unusual access pattern was detected, including repeated callback scope or IP-binding violations from one provider (provider-callback-auth §6, PCA-004); the provider is suspended |
| `sovereignty.violation` | critical | Data or operation crossed a declared sovereignty boundary |
| `sovereignty.migration_required` | high | Entity must migrate to comply with sovereignty constraints |
| `federation.tunnel_degraded` | high | Federation tunnel to peer control plane degraded or unavailable |
| `auth.provider_failover` | high | Auth Provider failed; failover to secondary |

### 17.1 Payload Schemas

#### `security.unsanctioned_provider_write`
```yaml
payload:
  provider_uuid: <uuid>
  entity_uuid: <uuid>
  write_detected_at: <RFC 3339 UTC 'Z'>
  changed_fields: [<string>]
  discovery_run_uuid: <uuid>
```

#### `sovereignty.violation`
```yaml
payload:
  violation_type: data_boundary | operation_boundary | residency_requirement
  constraint_uuid: <uuid>
  constraint_handle: <string>
  triggering_operation: <string>
  remediation_required: <bool>
```

---

## 17a. Process Events (`process.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `process.timeout` | high | A Process exceeded its mandatory `max_execution_time`; execution_state moved to FAILED. This is the `PROCESS_TIMEOUT` event declared in [entity-types](../foundations/entity-types.md) §2.3 (ENT-004). |

### 17a.1 Payload Schema

#### `process.timeout`
```yaml
payload:
  job_uuid: <uuid>
  definition_ref: <the definition the run executes — the domain derives from it>
  max_execution_time: <ISO 8601 duration>    # e.g. PT30M
  started_at: <RFC 3339 UTC 'Z'>
  timed_out_at: <RFC 3339 UTC 'Z'>
  on_max_exceeded: terminate | notify | escalate
  affected_entity_uuids: [<uuid>]            # entities the run had modified before timeout
```

---

## 17b. Subscription Events (`subscription.*`)

The fifteen subscription events, from `subscription.created` to `subscription.decommissioned`, are defined
once, with what fires each and its urgency, in [subscription-lifecycle.md](../lifecycle/subscription-lifecycle.md)
under "Changes and policy triggers". They use the standard envelope above. This catalog lists them so the
index is complete; it does not restate them.

## 17c. Operational Events

Events that the policy, provider and governance pages name for provider maintenance, discovery,
recovery, rate limits, registry synchronization and Information Providers.

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `maintenance.scheduled` | medium | A provider declared a planned maintenance window for resources it hosts |
| `maintenance.started` | medium | The provider's maintenance began |
| `maintenance.completed` | info | The provider's maintenance ended |
| `discovery.cycle_complete` | info | A discovery cycle finished; its audit record is a `DISCOVER` action (operational-models §4.6) |
| `recovery.timeout_fired` | high | An assembly, dispatch or reserve-query timeout fired and its Recovery Policy was triggered (operational-models §2, §5) |
| `rate_limit.threshold_crossed` | low | Utilization crossed a declared soft threshold (rate-limit-and-backpressure §4) |
| `registry.sync_completed` | info | An air-gapped deployment imported a signed registry update bundle (registry-governance §6.3) |
| `information.record_deactivated` | medium | An Information Provider deactivated a record the control plane references; the reference status is updated and policy evaluates |
| `information.record_merged` | medium | Two referenced records merged; the reference's `external_uuid` may change |
| `information.record_split` | medium | One referenced record split into several; policy decides which applies |
| `information.record_uuid_changed` | medium | A referenced record's identifier changed in the external system; every reference is re-verified |
| `information.record_updated` | info | Standard field values of a referenced record changed |

## 18. Rules

| Rule | Statement |
|------|-----------|
| `EVT-001` | Every event must include the base envelope fields (`event_uuid`, `event_type`, `event_schema_version`, `timestamp`, `implementation_version`, `implementation_instance_uuid`, `urgency`). Events omitting required envelope fields are invalid and must not be published. |
| `EVT-002` | `event_uuid` is the idempotency key. Consumers must treat duplicate `event_uuid` values as already-processed. The control plane may re-deliver events on failure; this is not a bug. |
| `EVT-003` | `timestamp` is sourced from the Commit Log Stage 1 write and **inherits the Commit Log's RFC 3339 UTC 'Z' microsecond-precision instant** (universal-audit §7) — one cross-store precision, no re-stamping, never truncated in transit ([time-and-clock](time-and-clock.md) §2). It represents when the event was authoritatively recorded, not when it was delivered. |
| `EVT-004` | `event_schema_version` must increment on any breaking change to a payload schema. Adding optional fields is not a breaking change. Removing fields, changing field types, or changing field semantics are breaking changes. |
| `EVT-005` | Events with `urgency: critical` must be delivered via the push channel if the notification service supports it, regardless of consumer subscription preferences. |
| `EVT-006` | This catalog is the authoritative source for event type names. Any event type not in this catalog is non-standard. Non-standard events may be published by providers or extensions but must use a reverse-DNS prefix (e.g. `com.acme.custom_event`). |
| `EVT-007` | The `audit.*` events with `urgency: critical` are non-suppressable. They are delivered regardless of audience subscription rules and cannot be filtered by consumer preference. |

---

## 19. Event Type Quick Reference

```
request.submitted          request.intent_captured      request.layers_assembled
request.policies_evaluated request.requires_approval    request.approved
request.placement_complete request.dispatched           request.compound_assembled
request.dependencies_resolved  request.realized          request.failed
request.gating_rejected    request.cancelled            request.progress_updated
request.pending_dependency request.schedule_deadline_missed
request.policy_blocked     request.resolution_chosen

entity.realized            entity.state_changed         entity.modified
entity.ttl_warning         entity.ttl_expired           entity.suspended
entity.resumed             entity.decommissioning       entity.decommissioned
entity.decommission_deferred   entity.ownership_transferred  entity.pending_review
entity.expired             entity.degraded              entity.health_changed

reservation.ttl_changed    reservation.expired          reservation.expiry_unconfirmed

drift.detected             drift.severity_escalated     drift.resolved
drift.escalated

provider.registered        provider.deregistered        provider.healthy
provider.unhealthy         provider.degraded
provider.capability_changed  provider.capacity_changed

provider_update.submitted  provider_update.requires_approval  provider_update.approved
provider_update.rejected   provider_update.auto_approved

rehydration.started        rehydration.paused           rehydration.interrupted
rehydration.completed      rehydration.blocked

policy.activated           policy.deactivated           policy.evaluated
policy.shadow_result       policy.sovereignty_egress_denied  policy.field_scope_violation

override.requested         override.approved            override.rejected

credential.rotating        credential.revoked           credential.idle
credential.expired

approval.decision_recorded approval.quorum_reached      approval.window_expiring
approval.expired

tier_registry.proposed     tier_registry.impact_assessed
tier_registry.degradation_detected  tier_registry.activated

audit.integrity_alert      audit.integrity_break      audit.forward_failed

dependency.state_changed   dependency.drift_detected
stakeholder.resource_decommissioning
allocation.pool_capacity_low  allocation.released

ingestion.transitional_created  ingestion.enriched      ingestion.promotion_approved

governance.catalog_item_deprecated  governance.profile_changed
governance.policy_trust_elevated

security.unsanctioned_provider_write  security.credential_compromised
security.anomalous_usage_detected
sovereignty.violation      sovereignty.migration_required
federation.tunnel_degraded
auth.provider_failover

conformance.version_deprecated  conformance.level_changed
conformance.declaration_updated
schema.bundle_updated

process.timeout

maintenance.scheduled      maintenance.started          maintenance.completed
discovery.cycle_complete   recovery.timeout_fired       rate_limit.threshold_crossed
registry.sync_completed
information.record_deactivated  information.record_merged  information.record_split
information.record_uuid_changed information.record_updated

subscription.*             (15 events, §17b; named in subscription-lifecycle.md)

accreditation.verified     accreditation.status_changed accreditation.registry_mismatch
accreditation.verification_stale  accreditation.document_expired
accreditation.contract_event      accreditation.expiry_approaching
accreditation.gap_detected

itsm.record_created        itsm.record_updated          itsm.record_failed

group.deleted              group.member_added           group.member_removed
group.membership_expired
authorization.granted
```

**Total: 148 event types across 36 domains.** The index (§2), this total, and the quick reference above agree.

---

---

## 20. Accreditation Events (`accreditation.*`)

Fired by the Accreditation Monitor ([accreditation-and-authorization-matrix.md](../governance/accreditation-and-authorization-matrix.md)) when external verification
of a registered accreditation produces a result or requires attention.

| Event Type | Urgency | Description |
|-----------|---------|-------------|
| `accreditation.verified` | low | Periodic external confirmation — accreditation still active in external registry |
| `accreditation.status_changed` | high or critical | External registry reports a different status than control-plane records — requires platform admin review |
| `accreditation.registry_mismatch` | high | External registry cannot find the accreditation by its `external_registry_id` — ID may need correction |
| `accreditation.verification_stale` | varies | `last_checked_at` exceeds `stale_after` threshold — stale_action applied per configuration |
| `accreditation.document_expired` | high | Evidence document (SOC 2 report, AoC) is older than `max_age` threshold — new document required |
| `accreditation.contract_event` | varies | Contract management webhook received (BAA signed, amended, or terminated) |
| `accreditation.expiry_approaching` | medium | Approaching `expires_at` within `renewal_warning_before` window (automated complement to TTL-based check) |
| `accreditation.gap_detected` | high | A required accreditation is missing, expired or revoked and an interaction was denied; the owner and platform admin are notified (accreditation-and-authorization-matrix §3.5) |

### 20.1 Payload Schemas

```yaml
# accreditation.status_changed — the most critical event
accreditation.status_changed:
  accreditation_uuid: <uuid>
  subject_uuid: <provider-or-deployment-uuid>
  framework: fedramp_high | iso_27001 | cmmc_2 | ...
  from_status: authorized | active | certified
  to_status: in_process | revoked | suspended | withdrawn
  external_source: fedramp_marketplace | cmmc_ab | iaf_certsearch | contract_webhook
  detected_at: <RFC 3339 UTC 'Z'>
  action_taken: pending_review | immediate_revocation
  # immediate_revocation when to_status is 'revoked' or 'terminated'

# accreditation.verification_stale
accreditation.verification_stale:
  accreditation_uuid: <uuid>
  subject_uuid: <uuid>
  framework: <string>
  last_checked_at: <RFC 3339 UTC 'Z'>
  stale_after: P7D
  stale_action_taken: warn | suspended | escalated
  consecutive_failures: <integer>

# accreditation.contract_event
accreditation.contract_event:
  accreditation_uuid: <uuid>
  subject_uuid: <uuid>
  framework: hipaa | dod_il4 | <custom>
  contract_event_type: signed | amended | terminated | renewal_due | renewed
  contract_id: <string>
  effective_date: <RFC 3339 UTC 'Z'>
  dcm_action_taken: activated | pending_review | revoked | none
```

### 20.2 Rules (`EVT-ACM-*`)

| Rule | Statement |
|------|-----------|
| `EVT-ACM-001` | `accreditation.status_changed` events with `action_taken: immediate_revocation` are non-suppressable — they are delivered to Compliance Team and Platform Admin regardless of notification preferences. |
| `EVT-ACM-002` | `accreditation.verification_stale` urgency (`low`, `medium` or `high`) is set by the active profile; UDLM sets none. |

---

## 21. ITSM Events (`itsm.*`)

| Event Type | Urgency | Trigger |
|-----------|---------|---------|
| `itsm.record_created` | info | ITSM integration successfully created a record in the external ITSM system |
| `itsm.record_updated` | info | ITSM integration successfully updated an existing ITSM record |
| `itsm.record_failed` | medium | ITSM integration failed to create/update a record; or `block_until_created` timeout reached |

### 21.1 Payload Schema

#### `itsm.record_created` / `itsm.record_updated`
```yaml
payload:
  itsm_provider_uuid: <uuid>
  itsm_system: servicenow | jira_service_management | ...
  action: create_change_request | create_incident | ...
  record_type: change_request | incident | cmdb_ci | service_request
  record_id: "<external-record-id>"    # e.g. CHG0012345, INC-4821
  record_url: "<url>"                  # deep link to record in ITSM system
  policy_handle: "<string>"            # which ITSM Policy triggered this
  stored_on_entity: <bool>

```

#### `itsm.record_failed`
```yaml
payload:
  itsm_provider_uuid: <uuid>
  action: <string>
  failure_reason: <string>
  timeout_expired: <bool>             # true if block_until_created timeout hit
  policy_handle: <string>
```

---

### Additional Event Types

| Event Type | Urgency | Description | Key Fields | Consumers |
|------------|---------|-------------|-----------|----------|
| `group.deleted` | low | A grouping has been deleted | group_uuid, from_state, to_state | LCM, AUD, OBS |
| `group.member_added` | low | A member (actor or entity) has been added to a grouping | group_uuid, member_uuid, expires_at (if time-bounded) | LCM, AUD, OBS |
| `group.member_removed` | low | A member (actor or entity) has been removed from a grouping (actual removal only) | entity_uuid, group_uuid, member_uuid | LCM, AUD, OBS |
| `group.membership_expired` | low | A time-bounded group membership reached expires_at ([universal-groups](../foundations/universal-groups.md) §9a.4, GRP-014) — distinct from removal: the `notify`/`suspend_member` on_expiry actions emit ONLY this event; the `remove` action additionally emits `group.member_removed` | group_uuid, member_uuid, expires_at, on_expiry action taken | LCM, AUD, OBS |
| `authorization.granted` | low | A cross-tenant authorization has been granted | authorization_uuid, grantor_tenant_uuid, grantee_tenant_uuid | LCM, AUD, OBS |

---

*Part of the UDLM specification. For contributions see [CONTRIBUTING.md](../../../CONTRIBUTING.md).*
