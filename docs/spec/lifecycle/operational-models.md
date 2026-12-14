# UDLM — Operational Models

> The three foundational abstractions — Data, Provider, and Policy — are defined in
> [foundations.md](../foundations/foundations.md). This document applies the Policy
> abstraction: Recovery Policy types, trigger vocabulary, action vocabulary.

**Related Documents:** [Four States](../foundations/four-states.md) | [Resource/Service Entities](../foundations/resource-service-entities.md) | [Service Dependencies](../foundations/service-dependencies.md) | [Retry Semantics](../contracts/retry-semantics.md)

---

## 1. Purpose

This document defines the operational models that govern UDLM-conformant behavior at the edges of the normal provisioning lifecycle — when things go wrong, take too long, or produce ambiguous outcomes. Four operational models are defined:

1. **Timeout Model** — assembly, dispatch, and reserve-query timeouts
2. **Cancellation Propagation Model** — consumer-initiated cancellation at any lifecycle stage
3. **Discovery Scheduling Model** — what triggers discovery cycles and how they are managed
4. **Recovery Policy Model** — the unified, policy-governed response to all failure and ambiguity scenarios

The Recovery Policy Model is the foundational concept. Timeouts, cancellation outcomes, partial realization, and compensation failures all produce trigger conditions that Recovery Policies handle. Organizations declare their recovery posture via profile-bound Policy Groups — not via ad-hoc per-incident decisions.

---

## 2. Timeout Model

### 2.1 Three Timeout Scopes and Two Reservation Bounds (Substrate Contract)

The substrate defines three distinct timeout concerns. Each is independently configurable and independently audited. The contract is that these three scopes exist and each is a profile setting (`timeout.assembly`, `timeout.dispatch`, `timeout.reserve_query`). A profile sets each value; UDLM sets none (row 140: UDLM ships the profile mechanism, not the postures). The block below also declares two bounds on the reserve phase, `reservation_reconcile_grace` and `reservation_reconcile_budget`, which a profile sets the same way.

```yaml
# illustrative: the timeout settings; the values are the active profile's
timeout_declarations:
  assembly_timeout:
    description: "Maximum time for the Request Payload Processor to complete assembly"
    value: <ISO 8601 duration>        # the active profile's value; UDLM sets none
    on_timeout: trigger ASSEMBLY_TIMEOUT recovery policy
    includes: layer_resolution, policy_evaluation, placement_loop

  dispatch_timeout:
    description: "Maximum time to wait for provider implementation after dispatch"
    value: <ISO 8601 duration>        # the active profile's value; UDLM sets none
    resource_type_overrides:
      # Some resource types legitimately take longer to provision
      Machine.BareMetalHost: PT4H
      Volume: PT2H
    on_timeout: trigger DISPATCH_TIMEOUT recovery policy

  reserve_query_timeout:
    description: "Maximum time for a single provider to respond to a reserve query"
    value: <ISO 8601 duration>        # the active profile's value; UDLM sets none
    on_timeout: skip this provider; continue placement loop with remaining candidates
    # One provider timing out fires no recovery trigger. RESERVE_QUERY_ALL_EXHAUSTED
    # fires only when every candidate has timed out or refused.

  reservation_reconcile_grace:
    description: "control-plane-side watchdog after a reservation hold's expires_at. A provider MUST emit
      reservation.expired at expiry (provider-contract §6a); the control plane does not trust that for correctness.
      The control plane independently tracks expires_at (known from the reserve grant) and arms this grace timer.
      If no reservation.expired arrives within the grace, the control plane emits its OWN reservation.expiry_unconfirmed
      event and fires the RESERVATION_EXPIRY_UNCONFIRMED recovery policy."
    value: <ISO 8601 duration>        # the active profile's value; UDLM sets none
    on_timeout: emit reservation.expiry_unconfirmed (control-plane-authored); trigger RESERVATION_EXPIRY_UNCONFIRMED

  reservation_reconcile_budget:
    description: "Bound on the reserve-phase reconciliation loop (ADR-011). Reconciliation is
      multi-round NEGOTIATION — reserving one dependency returns facts that shift another's criteria,
      which re-reserves, and so on; each round is a real round-trip and takes time. This budget caps
      it: a maximum number of rounds AND a maximum wall-clock, with backoff. Exceeding it WITHOUT a
      fixed point is a stalemate (mutually unsatisfiable criteria, oscillation, or holds that cannot be
      kept valid long enough to converge) — distinct from RESERVE_QUERY_ALL_EXHAUSTED (no capacity)."
    max_rounds: <integer>             # the active profile's value; UDLM sets none
    max_duration: <ISO 8601 duration> # the active profile's value; UDLM sets none
    on_exhausted: release ALL holds; trigger RESERVATION_RECONCILE_STALEMATE (nothing was built)
```

### 2.2 Timeout Audit Record (Wire Contract)

Every timeout produces an audit record (`registry/audit-record.schema.json`). A timeout is a
`STATE_TRANSITION`; which timeout fired goes in `action_detail` (universal-audit §4, AUD-007). The
`recovery.timeout_fired` event accompanies it (event catalog §17c).

```yaml
# schema: audit-record.schema.json (excerpt; record_uuid, record_timestamp and sequence_uuid omitted)
record_type: audit_record
action: STATE_TRANSITION
actor:
  immediate:
    type: system_component
subject:
  entity_uuid: <uuid>
  entity_type: resource_entity
action_detail:
  component: <implementation-named component>
  timeout: assembly | dispatch | reserve_query
  timeout_duration: <configured duration>
  actual_elapsed: <ISO 8601 duration>
  step_at_timeout: <step name>
  recovery_policy_triggered: <policy uuid>
```

---

## 3. Cancellation Propagation Model

### 3.1 Three Cancellation Scenarios (Substrate Contract)

Cancellation behavior depends on the entity's lifecycle state at the time the consumer submits a cancellation request. The three scenarios below are the substrate contract.

**Scenario 1 — Cancel before dispatch (ACKNOWLEDGED → ASSEMBLING → AWAITING_APPROVAL):**

```
Consumer submits cancellation
  │
  ▼ Entity state: pre-DISPATCHED
  │   Assembly halted immediately
  │   No provider interaction required
  │   Intent State record marked CANCELLED
  │   Entity enters CANCELLED state (terminal)
  │   Audit: action STATE_TRANSITION (to cancelled)
  │   Recovery Policy: not triggered (clean cancel)
  │
  └── Response: 200 OK { "status": "CANCELLED" }
```

**Scenario 2 — Cancel after dispatch, provider not yet started (DISPATCHED):**

```
Consumer submits cancellation
  │
  ▼ Entity state: DISPATCHED (provider received payload but has not started)
  │   Implementation sends cancellation payload to provider cancel endpoint
  │   Provider acknowledges: "not started, cancellation clean"
  │   Entity enters CANCELLED state (terminal)
  │   Recovery Policy: not triggered (clean cancel)
  │
  └── Response: 202 Accepted { "status": "CANCELLING" }
      → status polling shows CANCELLED when provider confirms
```

**Scenario 3 — Cancel while provider is executing (PROVISIONING):**

```
Consumer submits cancellation
  │
  ▼ Entity state: PROVISIONING
  │   Implementation checks the provider's cancellation.supported
  │
  ├── Provider supports cancellation:
  │   Implementation sends cancellation payload
  │   Provider attempts rollback
  │   ├── Rollback clean: entity → CANCELLED (terminal)
  │   ├── Rollback partial: trigger CANCELLATION_FAILED recovery policy
  │   └── No response: trigger CANCELLATION_FAILED recovery policy
  │
  └── Provider does not support cancellation:
      Entity enters CANCEL_PENDING state
      Implementation waits for provider to complete
      On provider REALIZED response:
        Recovery Policy LATE_RESPONSE_RECEIVED fires
        (configured action: typically DISCARD_AND_REQUEUE for cancellation context)
      On provider FAILED response:
        Entity → FAILED (terminal) — no compensation needed
```

### 3.2 Provider Cancellation Capability Declaration (Wire Contract)

Providers declare cancellation support in their registration (`registry/provider-registration.schema.json`):

```yaml
# schema: provider-registration.schema.json
capability_profiles:
  realize_resources:
    cancellation:
      supported: true
      during: [dispatched, provisioning]  # dispatched: before work begins; provisioning: roll back mid-execution
      endpoint: POST /api/v1/provider/entities/{entity_uuid}/cancel
      response_time: PT30S                # how soon the provider answers a cancellation
      partial_rollback_possible: true     # true: may leave partial resources → CANCELLATION_FAILED path
```

### 3.3 Cancellation Payload (Wire Contract)

```json
{
  "cancellation_uuid": "<uuid>",
  "entity_uuid": "<uuid>",
  "requested_state_uuid": "<uuid>",
  "reason": "consumer_requested | timeout | policy_triggered",
  "requested_at": "<ISO 8601>",
  "best_effort": true
}
```

`best_effort: true` is always set — a UDLM-conformant implementation MUST NEVER guarantee cancellation success. The provider makes a best-effort attempt; outcomes flow through the Recovery Policy model.

---

## 4. Discovery Scheduling Model

### 4.1 Discovery Scheduling Substrate

The substrate requires that any UDLM-conformant implementation provide discovery scheduling capable of triggering discovery cycles by three independent mechanisms (Sections 4.2-4.4). The implementation (a "Discovery Scheduler" control-plane component, etc.) is an implementation choice; the existence of the three trigger types and the audit contract is the substrate.

Discovery scheduling is distinct from drift detection. Discovery scheduling triggers discovery and writes Discovered State. Drift Detection reads Discovered State and compares it to Realized State. These are separate concerns.

### 4.2 Trigger Type 1 — Scheduled (cron-based)

Discovery schedules are declared in the Resource Type Specification and in provider registrations. The implementation runs these on the declared cadence.

```yaml
# illustrative: shape of the record, not schema-checked
resource_type_spec:
  fqn: Machine.VM
  discovery_schedule:
    default_interval: PT15M      # discover VMs every 15 minutes
    # a profile may override the interval (discovery.interval)

  # Per-provider discovery endpoint
  discovery_endpoint_path: /api/v1/provider/discover
  discovery_method: api_query    # api_query | passive_event | hybrid
```

```yaml
# schema: provider-registration.schema.json
capability_profiles:
  realize_resources:
    discovery:
      supported: true
      method: api_query
      endpoint: POST /api/v1/provider/entities/discover
      max_entities_per_batch: 1000
      latency_p95: PT10S                 # how long discovery typically takes
      supports_incremental: true         # only entities changed since the last discovery
```

### 4.3 Trigger Type 2 — Event-triggered (Closed Substrate Vocabulary)

Specific events automatically schedule an out-of-cycle discovery pass. The trigger taxonomy is a closed substrate vocabulary:

```yaml
# illustrative: shape of the record, not schema-checked
event_triggered_discovery:
  triggers:
    - event: entity.realized
      discovery_delay: PT30S           # allow provider to stabilize
      scope: this_entity
      reason: "Confirm implementation matches Requested State"

    - event: drift.resolved
      discovery_delay: PT60S
      scope: this_entity
      reason: "Confirm remediation took effect"

    - event: provider_update.approved
      discovery_delay: PT30S
      scope: this_entity
      reason: "Confirm provider update is reflected in infrastructure"

    - event: provider.degraded
      discovery_delay: PT0S           # immediate
      scope: all_entities_on_provider
      reason: "Assess impact of provider degradation"

    - event: DISPATCH_TIMEOUT         # recovery trigger
      discovery_delay: PT5M
      scope: this_entity
      reason: "Orphan detection after timeout"

    - event: COMPENSATION_FAILED
      discovery_delay: PT0S           # immediate
      scope: this_entity_and_dependents
      reason: "Find orphaned resources after compensation failure"
```

### 4.4 Trigger Type 3 — On-demand (Wire Contract)

Platform admins and SREs can trigger discovery manually:

```
POST /api/v1/admin/discovery:trigger

{
  "scope": "entity | resource_type | provider | tenant",
  "entity_uuid": "<uuid>",          # if scope: entity
  "resource_type": "<fqn>",         # if scope: resource_type
  "provider_uuid": "<uuid>",         # if scope: provider
  "tenant_uuid": "<uuid>",           # if scope: tenant
  "reason": "incident investigation",
  "priority": "high"
}
```

On-demand discovery is also used by:
- Pre-validation steps (confirm current state before assembly)
- Brownfield ingestion (initial discovery of existing infrastructure)
- Orphan detection (targeted search for potentially-orphaned resources)

### 4.5 Discovery Priority Bands (Closed Substrate Vocabulary)

The substrate defines a closed priority vocabulary. Implementations MUST honor the relative ordering. Queue depth and drop policy are implementation-configurable.

1. **Critical** — COMPENSATION_FAILED orphan detection, sovereignty violation assessment
2. **High** — on-demand from platform admin, event-triggered (`provider.degraded`)
3. **Standard** — event-triggered (`entity.realized`, `drift.resolved`)
4. **Background** — scheduled discovery passes

### 4.6 Discovery Audit Record (Wire Contract)

Every discovery cycle produces an audit record (`registry/audit-record.schema.json`). A cycle is a
`DISCOVER`; its outcome goes in `action_detail` (universal-audit §4, AUD-007). A completed cycle also
emits `discovery.cycle_complete` (event catalog §17c).

```yaml
# schema: audit-record.schema.json (excerpt; record_uuid, record_timestamp and sequence_uuid omitted)
record_type: audit_record
action: DISCOVER
actor:
  immediate:
    type: system_component
subject:
  entity_uuid: <uuid>               # the entity, or the provider for a batch cycle
  entity_type: resource_entity      # provider for a batch cycle
action_detail:
  component: <implementation-named component>
  outcome: completed | failed
  trigger: scheduled | event_triggered | on_demand
  trigger_event_uuid: <uuid|null>
  entities_discovered: 47
  new_entities_found: 2             # brownfield candidates
  duration: PT8S
```

---

## 5. Recovery Policy Model

### 5.1 Recovery Policy as a Policy Type

Recovery Policies are a formal UDLM policy type alongside Validation and Transformation. They use the same authoring model, the same artifact store, the same shadow mode validation, the same activation workflow, and the same audit trail.

```yaml
# illustrative: shape of the record, not schema-checked
recovery_policy:
  uuid: <uuid>
  handle: "system/recovery/discard-on-timeout"
  version: "1.0.0"
  status: active

  policy_type: recovery
  trigger: DISPATCH_TIMEOUT         # the trigger condition this policy handles
  action: DISCARD_AND_REQUEUE       # the action to take

  # Optional additional facts this policy reads (policy-contract §2.1); the comparison is the
  # engine's, in match.rule
  match:
    facts: [resource_type, tenant_uuid]

  # Action parameters (depend on action type)
  action_parameters:
    requeue_delay: PT0S             # immediate requeue
    notify_before_action: true
    notification_urgency: high

  # Deadline for NOTIFY_AND_WAIT actions
  deadline: null                    # not applicable for DISCARD_AND_REQUEUE
  on_deadline_exceeded: null
```

### 5.2 Trigger Vocabulary (Closed Substrate)

| Trigger | Description |
|---------|-------------|
| `ASSEMBLY_TIMEOUT` | Assembly pipeline exceeded configured timeout |
| `DISPATCH_TIMEOUT` | Provider did not respond within dispatch_timeout |
| `RESERVE_QUERY_ALL_EXHAUSTED` | All placement candidates timed out or rejected — **no capacity** |
| `RESERVATION_RECONCILE_STALEMATE` | The reserve-phase reconciliation loop exhausted `reservation_reconcile_budget` (max rounds or max duration) **without reaching a fixed point** — mutually unsatisfiable criteria, oscillation, or holds that could not be kept valid long enough to converge. Distinct from `RESERVE_QUERY_ALL_EXHAUSTED` (that is *no capacity*; this is *no agreement*) |
| `RESERVATION_EXPIRY_UNCONFIRMED` | A reservation hold's TTL lapsed and the provider did **not** emit `reservation.expired` within `reservation_reconcile_grace` — provider non-conformance; the control plane must force-resolve the hold |
| `LATE_RESPONSE_RECEIVED` | Provider responded after timeout was declared |
| `CANCELLATION_SENT` | Cancellation sent to provider |
| `CANCELLATION_CONFIRMED` | Provider confirmed clean cancellation |
| `CANCELLATION_FAILED` | Provider could not cancel; partial state possible |
| `PARTIAL_REALIZATION` | Composite service partially realized |
| `COMPENSATION_IN_PROGRESS` | Rollback of partial components underway |
| `COMPENSATION_FAILED` | Rollback itself failed; orphaned resources possible |

### 5.3 Action Vocabulary (Closed Substrate)

| Action | Description |
|--------|-------------|
| `DRIFT_RECONCILE` | Schedule discovery pass; let drift detection resolve actual state via configured drift response policy |
| `DISCARD_AND_REQUEUE` | Best-effort cleanup sent to provider; new request cycle created immediately from Intent State |
| `DISCARD_NO_REQUEUE` | Best-effort cleanup sent to provider; entity FAILED; no automatic requeue |
| `ACCEPT_LATE_REALIZATION` | Accept late provider response; write Realized State; entity proceeds to OPERATIONAL |
| `RELEASE_AND_NOTIFY_AFFECTED` | Force-resolve an unconfirmed-expiry hold: issue an **explicit `release`** to the delinquent provider **and** to every affected party (providers holding dependent reservations in the same reserved graph), record the control-plane-authored release for audit, and flag the provider's non-conformance (`provider.capability_changed`) |
| `RELEASE_ALL_AND_SURFACE` | Stalemate handling: **release every hold** in the reserved graph (nothing was built, so this is a hold-drop, not a teardown) and **surface the non-convergence** — re-plan, or `NOTIFY_AND_WAIT` for human negotiation, or `ESCALATE`, per the profile's Recovery Policy for `RESERVATION_RECONCILE_STALEMATE` |
| `COMPENSATE_AND_FAIL` | Execute compensation rollback for composite service; entity FAILED when complete |
| `NOTIFY_AND_WAIT` | Fire notification to configured audience; wait for human decision up to deadline |
| `ESCALATE` | Notify platform admin immediately; no automatic action |
| `RETRY` | Retry the failed operation with configured backoff (see [retry-semantics](../contracts/retry-semantics.md)) |

### 5.4 The Four Named Recovery Profile Groups

The substrate defines four named recovery posture groups. A conformant implementation MUST recognize the names. Which group a profile binds is the profile's choice; UDLM ships no default. Specific durations and thresholds within each are implementation-configurable.

#### recovery-automated-reconciliation

"Let the system converge on correct state — trust drift detection and policy."

Appropriate for: standard and dev environments where operational continuity takes priority over strict consistency.

```yaml
recovery_policy_group:
  handle: "system/group/recovery-automated-reconciliation"
  concern_type: recovery_posture
  policies:
    - trigger: ASSEMBLY_TIMEOUT
      action: RETRY
      max_attempts: 3
      backoff: exponential
      initial_interval: PT30S
      on_exhaustion: ESCALATE

    - trigger: DISPATCH_TIMEOUT
      action: DRIFT_RECONCILE

    - trigger: LATE_RESPONSE_RECEIVED
      action: ACCEPT_LATE_REALIZATION

    - trigger: CANCELLATION_FAILED
      action: DRIFT_RECONCILE

    - trigger: PARTIAL_REALIZATION
      action: DRIFT_RECONCILE

    - trigger: COMPENSATION_FAILED
      action: ESCALATE
```

#### recovery-discard-and-requeue

"On any ambiguity, clean up and start fresh — prioritize consistency over continuity."

Appropriate for: environments where reproducibility is paramount, resources are cheap to reprovision, untracked resources are a compliance concern.

```yaml
recovery_policy_group:
  handle: "system/group/recovery-discard-and-requeue"
  concern_type: recovery_posture
  policies:
    - trigger: ASSEMBLY_TIMEOUT
      action: RETRY
      max_attempts: 2
      on_exhaustion: DISCARD_NO_REQUEUE

    - trigger: DISPATCH_TIMEOUT
      action: DISCARD_AND_REQUEUE

    - trigger: LATE_RESPONSE_RECEIVED
      action: DISCARD_AND_REQUEUE

    - trigger: CANCELLATION_FAILED
      action: DISCARD_NO_REQUEUE

    - trigger: PARTIAL_REALIZATION
      action: COMPENSATE_AND_FAIL

    - trigger: COMPENSATION_FAILED
      action: ESCALATE
```

#### recovery-notify-and-wait

"Never act automatically — always notify a human and wait for explicit authorization."

Appropriate for: FSI and sovereign environments where automated resource creation or deletion has regulatory implications, where change control processes must be honored.

```yaml
recovery_policy_group:
  handle: "system/group/recovery-notify-and-wait"
  concern_type: recovery_posture
  policies:
    - trigger: ASSEMBLY_TIMEOUT
      action: NOTIFY_AND_WAIT
      deadline: PT2H
      notification_urgency: high
      on_deadline_exceeded: ESCALATE

    - trigger: DISPATCH_TIMEOUT
      action: NOTIFY_AND_WAIT
      deadline: PT4H
      notification_urgency: high
      on_deadline_exceeded: ESCALATE

    - trigger: LATE_RESPONSE_RECEIVED
      action: NOTIFY_AND_WAIT
      deadline: PT4H
      notification_urgency: medium
      on_deadline_exceeded: DISCARD_NO_REQUEUE

    - trigger: CANCELLATION_FAILED
      action: NOTIFY_AND_WAIT
      deadline: PT8H
      notification_urgency: high
      on_deadline_exceeded: ESCALATE

    - trigger: PARTIAL_REALIZATION
      action: NOTIFY_AND_WAIT
      deadline: PT8H
      notification_urgency: high
      on_deadline_exceeded: COMPENSATE_AND_FAIL

    - trigger: COMPENSATION_FAILED
      action: ESCALATE
```

#### recovery-aggressive-retry

"Retry everything before giving up — maximize first-time success rate."

Appropriate for: environments with transient provider issues, where retries are cheap and manual intervention capacity is limited.

```yaml
recovery_policy_group:
  handle: "system/group/recovery-aggressive-retry"
  concern_type: recovery_posture
  policies:
    - trigger: ASSEMBLY_TIMEOUT
      action: RETRY
      max_attempts: 5
      backoff: exponential
      initial_interval: PT15S
      max_interval: PT5M
      on_exhaustion: NOTIFY_AND_WAIT
      deadline: PT2H

    - trigger: DISPATCH_TIMEOUT
      action: RETRY
      max_attempts: 3
      backoff: linear
      interval: PT5M
      on_exhaustion: DRIFT_RECONCILE

    - trigger: RESERVE_QUERY_ALL_EXHAUSTED
      action: RETRY
      max_attempts: 3
      backoff: exponential
      initial_interval: PT1M
      on_exhaustion: ESCALATE

    - trigger: PARTIAL_REALIZATION
      action: RETRY
      retry_scope: failed_components_only   # preserve succeeded components
      max_attempts: 3
      interval: PT15M
      on_exhaustion: COMPENSATE_AND_FAIL

    - trigger: CANCELLATION_FAILED
      action: DRIFT_RECONCILE

    - trigger: COMPENSATION_FAILED
      action: ESCALATE
```

### 5.5 Profile Binding

A profile binds one recovery profile group (`recovery.profile_group`); UDLM binds none. A Tenant or a resource type may override it:

```yaml
# illustrative: a profile's recovery binding
profile_recovery_binding:
  recovery_profile_group: recovery-notify-and-wait

# Tenant-level override
tenant_config:
  tenant_uuid: <uuid>
  recovery_profile_override: recovery-discard-and-requeue

# Resource-type-level override (most specific; wins over Tenant and profile)
resource_type_recovery_override:
  resource_type: Machine.VM
  recovery_profile: recovery-aggressive-retry
```

### 5.6 NOTIFY_AND_WAIT Consumer Interface (Wire Contract)

When a recovery policy fires `NOTIFY_AND_WAIT`, a notification is sent to the entity owner with a time-bounded decision interface. The wire shape is normative:

```
GET /api/v1/resources/{entity_uuid}/recovery-decisions

Response:
{
  "recovery_decision_uuid": "<uuid>",
  "trigger": "DISPATCH_TIMEOUT",
  "entity_uuid": "<uuid>",
  "deadline": "<ISO 8601>",
  "available_actions": [
    {
      "action": "DRIFT_RECONCILE",
      "description": "Let discovery determine actual state and reconcile automatically"
    },
    {
      "action": "DISCARD_AND_REQUEUE",
      "description": "Best-effort cleanup, then requeue as a new request"
    },
    {
      "action": "DISCARD_NO_REQUEUE",
      "description": "Best-effort cleanup only; no automatic requeue"
    }
  ]
}

POST /api/v1/resources/{entity_uuid}/recovery-decisions/{recovery_decision_uuid}
{
  "action": "DISCARD_AND_REQUEUE",
  "reason": "Provider was known to be degraded at time of timeout"
}
```

### 5.7 Recovery Policy Evaluation Precedence

The substrate defines the precedence order for recovery policy resolution:

```
1. Resource-type-level override (most specific)
2. Tenant-level override
3. Active profile's recovery posture group
4. System default (`recovery-automated-reconciliation`)

First matching policy for the trigger condition wins.
Multiple recovery policies for the same trigger at the same domain level
→ policy conflict; CONFLICT_ERROR at ingestion; platform admin notified.
```

---

## 6. Composite Service Compensation Model

### 6.1 Compensation Declaration (reference)

The declaration shape — `required_for_delivery: required|partial|optional`, `compensation_on_failure`,
`compensation_order`, `partial_delivery_policy` — has one home:
[template-composition-model](../foundations/template-composition-model.md) §2.4/§2.4a. This section owns only the
**runtime**: execution order (§6.2) and compensation failure (§6.3). In the worked example below, `vm` was
declared `required` with `compensation_order: 3` and `ip` `required` with `compensation_order: 1`; `dns` is
also `required`, and `loadbalancer` is `partial` (`compensation_on_failure: skip`).

### 6.2 Compensation Execution Order (Substrate Contract)

Compensation MUST always run in reverse dependency order — last-provisioned is first-decommissioned:

```
# illustrative: a trace of one run, not a record
Successful so far: vm ✓, ip ✓
Failed: dns ✗ (required)
Compensation triggered:
  Step 1: decommission vm (compensation_order: 3 → runs first in reverse)
  Step 2: release ip allocation (compensation_order: 1 → runs second in reverse)
  Composite entity → FAILED (terminal for this request cycle)
```

### 6.3 Compensation Failure

If a compensation step fails:

```
Compensation of vm FAILED
  Entity enters COMPENSATION_FAILED state
  COMPENSATION_FAILED recovery policy fires:
    default: ESCALATE to platform admin
  Orphan detection triggered immediately:
    Scoped to provider + entity characteristics
    Finds the entity that couldn't be decommissioned
    Creates ORPHAN_CANDIDATE record
  Platform admin reviews:
    Manually decommission at provider
    OR adopt into lifecycle as a new entity
```

---

## 7. Orphan Detection Pipeline (Substrate Contract)

When cleanup cannot be guaranteed, an orphan detection pass MUST run to find resources that may have been provisioned but have no corresponding Realized State record. Any UDLM-conformant implementation MUST implement orphan detection.

### 7.1 Orphan Detection Triggers (Closed Substrate Vocabulary)

- Dispatch timeout with cancellation sent
- Cancellation failed
- Compensation failed
- DISCARD_NO_REQUEUE action taken
- Manual platform admin trigger

### 7.2 Orphan Detection Query (Wire Contract)

```yaml
orphan_detection_query:
  provider_uuid: <uuid>
  time_window:
    from: <request_dispatched_at - PT5M>
    to: <now>
  match_criteria:
    resource_type: <from Requested State>
    characteristics:             # key fields from the Requested State
      name_pattern: <if name was declared>
      size_class: <cpu/memory range>
      tags: <tags from request>
  exclude:
    known_realized_state_uuids: [<uuid>, ...]   # entities the implementation knows about
```

### 7.3 Orphan Candidate Lifecycle (Wire Contract)

```yaml
orphan_candidate:
  orphan_candidate_uuid: <uuid>
  suspected_request_uuid: <uuid>     # the request that may have created this
  provider_entity_id: <string>       # what the provider calls it
  provider_uuid: <uuid>
  discovered_at: <ISO 8601>
  characteristics: { ... }
  status: <under_review | confirmed_orphan | adopted | false_positive>
  resolution:
    action: <manual_decommission | adopt_into_substrate | mark_false_positive>
    resolved_by: <actor_uuid>
    resolved_at: <ISO 8601>
```

Orphan candidates MUST be surfaced to platform admin and generate a NOTIFICATION (audience: Platform Admin) with urgency: high.

---

## 8. Recovery Conditions (Substrate Vocabulary)

Five recovery condition types are part of the substrate vocabulary. They are `status.conditions` on the entity, never values of `lifecycle_state` (four-states §2.5). Any conformant implementation MUST recognize and propagate these:

| Condition type | Meaning | Recovery Policy Trigger |
|-------|---------|------------------------|
| `TIMEOUT_PENDING` | Dispatch timeout fired; cancellation sent; awaiting outcome | `DISPATCH_TIMEOUT` |
| `LATE_REALIZATION_PENDING` | Provider responded after timeout; NOTIFY_AND_WAIT active | `LATE_RESPONSE_RECEIVED` |
| `INDETERMINATE_REALIZATION` | State is ambiguous; drift detection resolving | — (drift detection runs) |
| `COMPENSATION_IN_PROGRESS` | Composite service rollback underway | — |
| `COMPENSATION_FAILED` | Rollback itself failed; orphaned resources possible | `COMPENSATION_FAILED` |

> **Data-model note (data-model-core §3):** the recovery conditions above are `status.conditions` OVERLAYS on the universal four-state `lifecycle_state` — they are NOT new `lifecycle_state` enum values. A dispatch-timed-out entity is still `lifecycle_state: Requested`/`Realized`; `TIMEOUT_PENDING` etc. are condition types the recovery machinery reads. This control-plane-runtime state machine is the operational view over those conditions.

Updated state machine:

```
Normal flow:
REQUESTED → PENDING → PROVISIONING → REALIZED → OPERATIONAL → DECOMMISSIONED

Recovery states:
PROVISIONING → [timeout] → TIMEOUT_PENDING
  TIMEOUT_PENDING → [late response + NOTIFY_AND_WAIT] → LATE_REALIZATION_PENDING
  TIMEOUT_PENDING → [DRIFT_RECONCILE] → INDETERMINATE_REALIZATION
  TIMEOUT_PENDING → [DISCARD_AND_REQUEUE] → FAILED + new REQUESTED (new cycle)

PROVISIONING → [partial failure] → COMPENSATION_IN_PROGRESS
  COMPENSATION_IN_PROGRESS → [all compensated] → FAILED
  COMPENSATION_IN_PROGRESS → [compensation fails] → COMPENSATION_FAILED

LATE_REALIZATION_PENDING → [human accepts / ACCEPT_LATE] → REALIZED → OPERATIONAL
LATE_REALIZATION_PENDING → [human discards / DISCARD] → FAILED

INDETERMINATE_REALIZATION → [drift reconciles] → REALIZED or FAILED
COMPENSATION_FAILED → [human resolves] → FAILED (after manual cleanup)
```

---

## 9. Rules

| Rule | Statement |
|------|-----------|
| `OPS-010` | Assembly timeout, dispatch timeout, and reserve-query timeout are independently configurable. All are profile-governed with resource-type overrides permitted for types with legitimately long provisioning times. |
| `OPS-011` | Cancellation is always best-effort. A conformant implementation MUST NEVER guarantee cancellation success. All cancellation outcomes flow through the Recovery Policy model. |
| `OPS-012` | Provider cancellation capability is declared at registration. Providers that do not support cancellation use the CANCEL_PENDING → LATE_RESPONSE_RECEIVED path when a cancel is requested during PROVISIONING. |
| `OPS-013` | Discovery is triggered by three independent mechanisms: scheduled (cron), event-triggered, and on-demand. All three write to the Discovered Store independently. |
| `OPS-014` | Recovery Policies are a formal UDLM policy type. They use the same authoring, activation, shadow mode, and audit model as Validation and Transformation policies. |
| `OPS-015` | Four built-in recovery profile groups are provided: `recovery-automated-reconciliation`, `recovery-discard-and-requeue`, `recovery-notify-and-wait`, `recovery-aggressive-retry`. |
| `OPS-016` | Recovery profile defaults are bound to deployment profiles. Organizations may override at Tenant or resource-type level. Resource-type override wins over Tenant override wins over profile default. |
| `OPS-017` | Composite service compensation runs in reverse dependency order. Compensation failure triggers `COMPENSATION_FAILED` state and immediate orphan detection. |
| `OPS-018` | Orphan detection triggers on any path where cleanup cannot be guaranteed. Orphan candidates are surfaced to platform admin with urgency: high. |
| `OPS-019` | `NOTIFY_AND_WAIT` recovery actions carry a deadline. If the deadline passes without human resolution, the configured `on_deadline_exceeded` action fires automatically. |

---

*UDLM substrate document. Implementation-specific timeout enforcement mechanisms, cancellation execution code, orphan detection implementation, discovery job scheduling internals, recovery policy evaluation runtime, and compensation execution live in the consuming implementation's documentation.*
