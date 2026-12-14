# UDLM — Unified Policy Contract

**What this settles.** The one base contract every policy implements — match conditions,
enforcement level, domain precedence, artifact structure, lifecycle — the evaluation model,
the eight typed output schemas, the override model, and the `POL-*` rules. It also
settles where a policy's values live: a **policy** holds logic, and a **policy configuration**
holds the values one deployment gives it (§9).

**In one breath.** Every policy is the same artifact with one varying part: its **output
schema** — what it produces when its match conditions are satisfied. **Adding a new policy
type = defining a new output schema** (POL-006); the base contract, evaluation algorithm,
lifecycle, and audit obligations are inherited. A policy fires when the data matches its
declared conditions — never by pre-assignment or routing table — and every evaluation is
audited (POL-002).

**Background — read first** (skip if you have it):
[foundations.md](../foundations/foundations.md) — the Data·Provider·Policy triad; policy is
the deciding abstraction · [layering-and-versioning.md](../foundations/layering-and-versioning.md)
§1b — policies apply *over* the merged layers, they are not layers ·
[governance-matrix.md](../governance/governance-matrix.md) — the boolean matrix one output
schema projects onto.

---

## 2. Base Contract — Match Conditions

**A policy fires when the data says it should fire** — declared match conditions against data
fields, never pre-assignment, routing tables, or static configuration. Any piece of data in
the request can be the trigger.

### 2.1 Five Match Sources

Policies can match against data from five sources, all available during evaluation:

| Source | What it contains | Examples |
|--------|-----------------|---------|
| **Request payload** | Consumer's declared fields + assembled layers + provenance | `resource_type`, `cpu_count`, `network_segment`, `sovereignty_zone`, `environment`, `application_uuid`, custom tags |
| **Operation context** | What lifecycle operation is being performed and what changed | `operation.type`, `operation.changed_fields`, `operation.pipeline_stage` |
| **Evaluation Context** | Constraints emitted by policies earlier in this evaluation pass | `allowed_zones`, `distribution_requirement`, `cost_ceiling`, `excluded_providers` |
| **Entity metadata** | Tenant, actor, resource classification, lifecycle state | `tenant_uuid`, `actor.roles`, `data_classification`, `lifecycle_state`, `cost_center` |
| **Reference graph** | The record's declared edges, matched **structurally** — no dereference | `edge_relation`, `edge_type`, `edge_target_authority`, `edge_target_lifecycle_state` |

All five sources are addressable via dot-notation field paths.

**The fifth is structural, and that is what makes it useful to a firewall** (ADR-041). The other four
match on VALUES; matching on a value means resolving the pointer first, and resolving is the act a
sovereignty boundary exists to control. Structural matching decides on the **address** — so it works
when resolution is gated, unavailable, or is itself what is being refused. *"Gate any edge to a
decommissioning DC"* and *"nothing in `tenant/acme` may reference into `state.wi/*`"* are answerable
without reading anything either side holds.

It also matches **stable identity** rather than transient value, and it reads the same graph
`impact_report` walks (ADR-010) — so decommission-impact and structural policy share one graph
rather than two that must agree.

**Closed, like the other four subtrees.** A general graph query language would make *"can this policy
be checked before it runs"* unanswerable; a fifth predicate arrives by the curation ladder.

### 2.2 Lifecycle Operation Types

Every request into the control plane carries an `operation.type` that identifies what lifecycle operation is being performed. This is the primary dimension for scoping which policies fire on which operations.

| Operation Type | When it occurs | Description |
|---------------|---------------|-------------|
| `initial_provisioning` | Day 0 — first request for a new resource | Full pipeline: assembly, all policies, placement, dispatch |
| `adoption` | An observed resource is brought under management (DCM ADR-017, ADR-030) | Adoption pipeline: a policy decides whether the observation counts and who owns it; reverse placement finds the claiming provider; a candidate intent is run dry through every policy, approved, then converged. Nothing is built or torn down before approval |
| `update` | Day 2 — modify an existing operational resource, including a change of capacity | Partial pipeline: assembly with existing entity as base, policies evaluate changed fields |
| `rehydration` | Rebuild from stored state (DR, migration, refresh) | Full pipeline: all current policies re-evaluate from intent or realized state |
| `decommission` | Day N — request to remove a resource | Decommission pipeline: dependency checks, notification, revocation, provider teardown |
| `ownership_transfer` | Transfer entity between tenants | Re-evaluates tenant-scoped policies under new tenant context |
| `subscription_renewal` | Subscription approaching expiry or renewal | Subscription lifecycle policies fire; may trigger re-evaluation of placement |
| `discovery` | A scan observes what is there | Read-only: writes discovered state, changes nothing; policies that classify observations fire |
| `drift_remediation` | Discovered state diverges from realized state | Remediation policies fire; may re-provision or accept drift |
| `provider_migration` | Move entity to a different provider | Full placement re-evaluation; sovereignty re-evaluation |
| `compliance_rescan` | Policy change triggers re-evaluation of existing resources | All matching policies re-evaluate; no placement unless policy requires it |
| `relationship_event` | A related entity changed state (entity-relationships §8) | Lifecycle policies decide what happens to the dependent entity |

**`operation.changed_fields`** — For `update` operations, this is an array of field paths that changed from the current realized state. This enables policies to fire only when relevant fields change:

```yaml
# schema: policy.schema.json
# A policy that fires on placement-affecting change declares WHICH facts it reads.
# Whether "initial_provisioning" counts, and whether the changed set contains
# "placement.zone", is the engine's comparison — in the engine's language.
match:
  facts: [operation.type, operation.changed_fields]
  rule:
    engine: rego
    body: |
      package udlm.placement_affecting
      fires if input.operation.type in {"initial_provisioning", "rehydration", "provider_migration"}
      fires if {
        input.operation.type == "update"
        "placement.zone" in input.operation.changed_fields
      }
```

The declaration is what makes the policy analyzable **without evaluating it**. Impact analysis
knows this policy is affected when `operation.changed_fields` changes shape. A policy binding to
a fact the model does not carry is refused rather than silently never firing.

### 2.3 Policy Lifecycle Scope

Each policy configuration declares which lifecycle operations its policy applies to, in `lifecycle_scope`. The scope is a deployment's value, so it is on the configuration (§9):

```yaml
# illustrative: three configurations; the schema is policy-configuration.schema.json, whose
# lifecycle_scope has no changed_field_filter (a policy reads operation.changed_fields, §2.2)
policy_configuration:
  handle: "placement/sovereignty-zone-check"
  lifecycle_scope:
    operations: [initial_provisioning, rehydration, provider_migration]
    # This policy fires on: new resources, rebuilds, and provider moves
    # Does NOT fire on: memory updates, scaling, decommissions

policy_configuration:
  handle: "validation/vm-size-limits"
  lifecycle_scope:
    operations: [initial_provisioning, update]
    changed_field_filter: ["cpu.count", "memory.size", "disks"]
    # Fires on new resources AND on updates that change sizing fields
    # Does NOT fire on: tag changes, owner changes, etc.

policy_configuration:
  handle: "sovereignty/data-residency"
  lifecycle_scope:
    operations: all                         # fires on EVERY lifecycle operation
    # Sovereignty is always checked — no exceptions
```

**Default lifecycle scope by policy type:**

| Policy Type | Default `lifecycle_scope.operations` | Rationale |
|-------------|-------------------------------------|-----------|
| Validation (compliance-class) | `all` | Compliance rules should always be checked |
| Validation (structural-class) | `[initial_provisioning, adoption, update, rehydration]` | Structural validation on any data change |
| Transformation | `[initial_provisioning, adoption, rehydration]` | Inject/enrich on new builds, adoptions and rebuilds; skip on minor updates |
| Recovery | `all` | Recovery posture always applicable |
| Orchestration Flow | `[initial_provisioning, rehydration, decommission]` | Pipeline orchestration on major lifecycle transitions |
| Governance Matrix Rule | `all` | Boundary controls always checked |
| Lifecycle | `all` | TTL/expiry constraints always active |
| ITSM Action | `[initial_provisioning, update, decommission]` | ITSM records on provisioning, changes, and teardown |

These defaults can be overridden per configuration. Profile-governed minimums prevent downgrading below security requirements:

A profile sets `policy.min_lifecycle_scope`: for each policy kind (for example compliance-class Validation Policy, Governance Matrix Rule, sovereignty-concern policy), the scope below which it may not be narrowed. A minimum of `all` means the policy cannot be scoped to skip any lifecycle operation. UDLM sets none. What each standard posture requires is stated by the UDLM Profile Set, not here (row 140: UDLM ships the profile mechanism, not the postures).

### 2.4 Specificity Spectrum

Specificity is a property of **which facts a policy reads** — a policy that declares one fact is
broad, a policy that declares four is narrow. The comparison never enters into it:

```yaml
# schema: policy.schema.json
# Universal — reads nothing, fires on everything
match:
  facts: []

# Classification-scoped — one fact
match:
  facts: [data_classification]

# Resource-type scoped
match:
  facts: [resource_type]

# Zone + segment scoped — two facts, so twice as narrow a binding
match:
  facts: [network_segment, placement.zone]

# Fully specific — the narrowest binding in this spec
match:
  facts: [resource_type, network_segment, placement.zone, application_uuid]

# Context-aware — reads a constraint another policy emitted this pass
match:
  facts: [allowed_zones]
```

Every name above is a term in the `policy-fact` taxonomy
(`registry/taxonomies/policy-fact.yaml`), or a dot-path under one of its open subtrees. A fact that
resolves to neither is refused (PFACT-001) — so a policy cannot silently bind to data the model
does not carry.

### 2.5 What UDLM does not specify

**The comparison language is the engine's.** UDLM declares which facts a policy reads (§2.1) and
which decision shape it produces (§5). How a policy compares a fact to a value — the operators, the
boolean composition, the evaluation strategy — is the engine's, expressed in the engine's own
language inside `match.rule`.

This is §7.2a's rule applied to the record rather than only to the deployment. An external engine is
a **Provider of policy decisions**. UDLM no more specifies its predicate grammar than it specifies a
provider's internal implementation (T9 — the substrate never translates into a provider's native
spec). `match.rule` is carried, never parsed.

What that buys: a policy record stays a complete governed artifact under §6 — identity, lifecycle,
provenance, audit. A peer that does not run this engine can still read its facts, its decision
shape, and its audit obligations without being able to evaluate it. The engine is swappable; the
record is not.

### 2.6 Boundary Match Conditions (Governance Matrix)

Governance Matrix Rules organize their facts along the four axes of the Governance Matrix — subject, data, target, and context. This block names **axes, not operators**: it says which dimensions a boundary decision is made over, which is governance structure (ADR-008) and therefore UDLM's. The comparison within each axis remains the engine's, exactly as in §2.5.

```yaml
# illustrative: the axes a rule's facts fall on; policy.schema.json allows only facts and rule under match
match:
  subject:
    type: <subject_type>
    identity: { ... }
    tenant: { ... }
  data:
    classification: <level>
    resource_type: <fqn>
    field_paths: { mode: allowlist | blocklist, paths: [...] }
  target:
    type: <target_type>
    sovereignty_zone: { match: <zone_id> }
    accreditation_held: { includes: [...] }
    trust_posture: <posture>
  context:
    profile: { deployment_posture: <posture> }
    zero_trust_posture: { minimum: <level> }
    federated: true | false
```

---

## 3. Base Contract — Enforcement Level

```yaml
# schema: policy-configuration.schema.json
enforcement: hard | soft

# hard: cannot be relaxed by any downstream rule at any domain level
#        A hard DENY cannot be overridden by any Tenant, entity, or operator override
#        Reserved for: sovereign/classified data boundaries, regulatory hard requirements

# soft: establishes a default that downstream rules can tighten
#        A soft ALLOW can be restricted to DENY by a more-specific rule
#        A soft DENY cannot be relaxed to ALLOW by a downstream rule
```

Most configurations are soft. Hard enforcement is reserved for absolute security constraints.

Enforcement is a policy configuration's value, not the policy's (§9): the same logic can block in
one deployment and advise in another. Where this contract says "a hard policy" or "a soft policy",
it means a policy as one configuration enforces it.

---

## 4. Base Contract — Domain Precedence

Policies operate within a domain hierarchy. More-specific domains win within the same concern type:

```
system (most trusted — control-plane built-in)
  └── platform (platform admin declared)
        └── tenant (Tenant admin declared)
              └── resource_type (per resource type spec)
                    └── entity (per specific entity — most specific)
```

Within the same domain level, DENY wins over ALLOW. More-specific domain wins over less-specific.
The domain is the configuration's (`domain`, §9): one policy can be configured at `platform` for
everyone and again at `tenant` for one tenant.

Two things are true at once, and the schema says both. The specific domain wins for a value: an
`entity` policy's value beats a `tenant` policy's. A higher domain can lock a value by declaring
`override: immutable`, and then nothing below it changes that value; that is how a `system` or
sovereignty mandate holds. The same two rules order layers (layering-and-versioning §4.1).

---

## 5. Base Contract — Artifact Structure

A policy is two first-class control-plane Data artifacts, each with the standard identity, version
and status (layering-and-versioning §4b). The **policy** holds the logic. The **policy
configuration** holds the values one deployment gives that logic and names the policy it is for
(§9). The split is by one question: would a second deployment keep this field unchanged? If yes it
is the policy's; if no it is the configuration's.

```yaml
# illustrative: shape of the record, not schema-checked (policy.schema.json)
policy:
  # Identity, version and status (every governed record carries these)
  uuid: <uuid>
  handle: "<concern>/<name>"
  version: "1.0.0"
  status: active | deprecated | retired

  # Policy classification
  policy_type: <type>                    # validation | transformation | recovery |
                                         # orchestration_flow | governance_matrix_rule |
                                         # placement | lifecycle | itsm_action | override
  concern_type: <concern>                # security | compliance | operational |
                                         # recovery_posture | zero_trust_posture |
                                         # data_authorization_boundary | orchestration_flow

  # Match conditions (see §2): the facts it reads, and the rule in the engine's language
  match: { ... }

  # The parameters a configuration supplies (see §9)
  parameter_schema: { ... }

  # Output schema (varies by policy_type — see §10–17)
  output: { ... }
```

```yaml
# illustrative: shape of the record, not schema-checked (policy-configuration.schema.json)
policy_configuration:
  uuid: <uuid>
  handle: "<domain>/<concern>/<name>"
  version: "1.0.0"
  status: proposed | active | deprecated | retired
  tenant_uuid: <uuid>                    # the owning tenant

  # The one policy these values are for, pinned to a version (see §9)
  configures: "<policy handle>@1.0.0"
  parameters: { ... }                    # satisfy the policy's parameter_schema

  # Scope and strictness
  domain: system | platform | tenant | resource_type | entity
  lifecycle_scope: { ... }               # see §2.3
  enforcement: hard | soft               # see §3
  schedule: [ ... ]                      # when a change may run (ADR-053)

  # Audit
  audit_on: [ALLOW, DENY, STRIP_FIELD]   # which decisions produce audit records
  notification_on: [DENY]               # which decisions trigger notifications
  notification_urgency: low | medium | high | critical

  # Compliance reference
  compliance_basis: "<regulatory citation>"
  review_required_before: "<ISO 8601 date>"
```

---

## 6. Base Contract — Lifecycle

A policy configuration follows the four-status lifecycle. An unpublished configuration has no
status; it is a draft in someone's working tree, not a record.

| Status | Behavior |
|--------|---------|
| `proposed` | Shadow mode: executes against real traffic; output captured but never applied. Used for safe validation. |
| `active` | Applied to all matching requests. |
| `deprecated` | Still active; replacement available; warning on evaluation. |
| `retired` | Terminal; cannot be used. |

A policy follows the same four statuses, and there they speak about the logic. A `proposed` policy
is provisional logic. Only a `proposed` configuration may pin it, so it runs in shadow mode wherever
it is tried and applies nowhere (`POL-015`). An `active` policy may be configured to apply. A
`deprecated` one may still be configured, with a replacement named. A `retired` one may not be pinned.

The two `proposed` states answer different questions. On a policy it says the logic is on trial. On a
configuration it says one deployment's values are. A new rule is published `proposed`, tried through
`proposed` configurations, and promoted to `active` by its author when the shadow results hold up.

**Shadow mode (proposed status):** The policy evaluates against real traffic with the configuration's values. Its output is captured in the Validation Store. Platform admins review shadow results before promoting to active. This is the primary mechanism for safe policy change management.

---

## 7. Evaluation Model

### 7.1 Evaluation Context

Every request evaluation creates a transient **Evaluation Context** — a shared constraint space that policies read from and write to during evaluation. The context accumulates constraints, hints, and resolutions across evaluation passes.

```yaml
# illustrative: the checked shape is registry/evaluation-context.schema.json; this block wraps it in a key
evaluation_context:
  request_uuid: <uuid>
  pass_number: 1
  max_passes: 3                         # configurable; default 3

  # Constraints accumulate — each has provenance
  constraints:
    - constraint_uuid: <uuid>
      source_policy: "<handle>"
      source_domain: system | platform | tenant | resource_type | entity
      # A canonical `evaluation-context` term (registry/taxonomies/policy-fact.yaml) — the SAME name
      # a later policy reads this back under. One vocabulary for both directions: emit
      # `allowed_zones`, read `allowed_zones`.
      constraint_type: allowed_zones | distribution_requirement | cost_ceiling | excluded_providers | …
      field: "<dot-notation path>"
      operator: restrict_to | require | prefer | exclude
      value: <any>
      binding: hard | soft              # hard = cannot be overridden; soft = preference
      reason: "<human-readable>"
      pass_added: <int>

  # Hints flow between policies — transient, never persisted as entity data
  hints:
    - from_policy: "<handle>"
      to_concern: "<concern_type>"      # placement, security, compliance, etc.
      hint_type: <string>
      value: <any>
      pass_added: <int>

  # Resolutions record how conflicts were handled
  resolutions:
    - conflict: "<description>"
      strategy: <string>                # from on_conflict declaration
      result: "<description>"
      resolved_by: auto | human | escalation
      pass_resolved: <int>

  # Resolved constraint set — what downstream policies and placement use
  resolved_constraints: { ... }
```

The shape above is normative and validated: `registry/evaluation-context.schema.json`, with a
worked two-pass example at `registry/examples/example-evaluation-context.yaml`. Provenance
(`source_policy`, `source_domain`, `pass_added`) and `binding` are REQUIRED — conflict
resolution is only possible when a constraint can be attributed and its overridability is
stated, never inferred.

The Evaluation Context is **transient** — it exists only during request evaluation. Hints are ephemeral. But the complete context snapshot at each pass is captured in the audit record.

### 7.2 Evaluation — the contract, not the algorithm

Evaluation is **re-entrant and convergent** (ADR-006). The contract fixes *what* must hold, not *how* an
engine gets there:

1. **Collect** — every policy whose match conditions hold emits its constraints into the Evaluation Context
   (§7.1/§7.3), each with provenance and a `hard`/`soft` binding. No final decisions at this step — only
   constraint declarations.
2. **Resolve** — conflicting constraints are reconciled by the conflicting policies' declared `on_conflict`
   strategies; a conflict with no available resolution is surfaced (the request is paused for a decision),
   never silently dropped.
3. **Apply + re-validate** — the resolved constraint set is applied and the assembled payload re-validated
   against it; an unmet check becomes a new constraint and evaluation re-enters.

Two invariants bind any conforming implementation: a `hard` constraint cannot be overridden downstream (a
`soft` one is a default a more-specific policy may tighten); and re-evaluation is **idempotent** (ADR-006 —
re-evaluating unchanged state must not double-apply). Given the same context, two implementations must reach
the same resolved constraint set.

*How* an engine reaches convergence is an **implementation concern**, specified in control-plane
architecture docs, not fixed here (§7.2a: built-in or delegated, the contract is identical). That
covers the multi-pass loop, its pass bound, the concrete collection→resolution→application
scheduling, and the worked convergence/escalation traces.

### 7.2a Policy engine — built-in vs. delegated (external)

This document is the policy **contract**. *Where* policies live and *who* evaluates them is an implementation choice, in one of two modes — the contract is identical either way:

- **Built-in engine (default).** An implementation evaluates with its own engine, and its policies are **first-class, implementation-controlled Data** — under the same lifecycle, provenance, audit, and security governance as every other artifact (§6). For the control plane specifically, **policies are control-plane-controlled**: the policy engine is a core control-plane component and its policy store sits under the control plane's governance. Whether that store is *physically* the same database as the other control plane Data or a separate one is an **implementation detail**. The contract requires the governance, lifecycle, security, and capability constraints to hold, not any particular physical colocation.
- **Delegated to an external engine.** An implementation MAY delegate evaluation to an external engine (e.g. OPA or a third-party decision service). An external engine is a **black box governed by this contract**: the implementation sends the **evaluation context** (§7.1) and receives a **decision / constraint set** (§7.2 outputs). It does **not** see or store the external engine's policies — only the data in and the decision out. An external engine is, in effect, a *Provider of policy decisions*, bound by the contract, not by shared storage.

Wire-compatibility holds regardless: a peer cannot tell — and need not care — whether a decision came from a built-in or a delegated engine, only that it conforms to §2–§5 and the re-entrant, convergent evaluation contract (§7.2; ADR-006).

If evaluation cannot converge, the request fails with a full conflict report — every constraint, every conflict, and every attempted resolution. The convergence bound itself (e.g. a maximum pass count) is an engine parameter, set by the implementation (the control plane), not by this contract.

### 7.3 Constraint Emission

Policies declare what constraints they emit. `policy.schema.json` is closed and has no `emits_constraints` or `on_conflict` yet; the blocks below show the declaration, not a record shape:

```yaml
# illustrative: emits_constraints and on_conflict are not fields of policy.schema.json yet
policy:
  handle: "sovereignty/eu-data-residency"
  policy_type: validation
  match:
    facts: [data_classification]

  # What this policy contributes to the evaluation context
  policy_class: compliance
  emits_constraints:
    - field: "placement.allowed_zones"
      constraint_type: allowed_zones
      binding: hard
    - field: "placement.excluded_providers"
      constraint_type: excluded_providers
      binding: hard

  # How to handle conflicts with this policy's constraints
  on_conflict:
    default: deny                       # hard sovereignty — no auto-resolution
```

```yaml
# illustrative: emits_constraints and on_conflict are not fields of policy.schema.json yet
policy:
  handle: "tier/tier-1-ha-distribution"
  policy_type: transformation
  match:
    facts: [request-payload.tier]

  emits_constraints:
    - field: "placement.zone_distribution"
      constraint_type: distribution_requirement
      binding: hard

  on_conflict:
    zone_shortage: redistribute         # auto-resolve: spread across available zones
    replica_shortage: deny              # can't reduce replicas — deny
    default: escalate
```

### 7.4 Evaluation Order

Within a single pass:

1. **Domain precedence** — system evaluates first, then platform, then tenant, then resource_type, then entity. More-specific domains evaluate after (and can override) less-specific.
2. **Within a domain level** — policies evaluate in declared priority order.
3. **Parallel evaluation** — policies with no data dependencies on each other evaluate concurrently within the same domain level and phase.
4. **Context-dependent policies** — policies matching on `context.constraints.*` evaluate after the policies that emit those constraints.
5. **DENY wins** — at the same domain level, any DENY blocks regardless of other policies at that level.

### 7.5 Per-Pass Audit

Every evaluation pass produces an audit record. The record captures the complete state — not just the outcome:

```yaml
# illustrative: no registry schema carries this shape yet
policy_evaluation_audit:
  request_uuid: <uuid>
  pass_number: <int>
  evaluation_context_snapshot: { ... }    # full context at this pass
  policies_evaluated:
    - policy_uuid: <uuid>
      policy_version: "<semver>"
      matched: true | false
      output: { ... }
      constraints_emitted: [...]
      hints_emitted: [...]
      duration_ms: <int>
  conflicts_detected: [...]
  resolutions_applied: [...]
  pass_result: converged | loop | escalated | failed
  total_duration_ms: <int>
```

Every pass, every constraint, every hint, every resolution — fully auditable. If an auditor asks "why 3/3 instead of 2/2/2?" the trail shows: sovereignty restricted zones, tier auto-resolved via redistribute, placement honored resolved constraints.

---

### 7.6 Reserve-phase reconciliation participation

Implementation is two-phase (ADR-011): the **reserve phase** is a reconciliation loop in which holds land incrementally, each yielding new reserved facts (a reserved segment, a placement), converging to a fixed point before the commit barrier. Policy evaluation is **re-entrant** (ADR-006) — but a policy **declares whether it participates in that loop**, via the `reconciliation` block (`registry/policy.schema.json`):

- **`participates: true`** — the policy is **re-evaluated as new reserved data arrives** during reconciliation (filtered by `reevaluate_on`: `reservation_added` | `reservation_changed` | `reservation_released` | `fact_updated`). This is the right setting for rules that must act on the *enriched* reserved graph as it converges — **placement**, **cycle/graph** integrity, **quota** (running totals across landing holds), and **governance-matrix** boundary rules whose inputs are reserved facts. Reserved facts are addressable as `reserved.*` match sources.
- **`participates: false` (default)** — the policy is evaluated **once, at the commit barrier**, against the completed reserved graph. Correct for cheap, static, or request-only checks (a data-residency `deny`, a fixed compliance gate) that gain nothing from re-running each iteration and would only add cost.

Two obligations hold regardless: re-evaluation MUST be **idempotent** (ADR-006 — re-evaluating unchanged state must not double-apply), and **every** applicable policy — participating or not — MUST be green at the commit barrier before anything commits (§commit barrier, ADR-011). Participation changes *when and how often* a policy runs during reserve, never whether it must ultimately pass.

### 7.7 Policy evaluation outcome — three states (governance honesty)

A policy's result in the durable `policy_results` (Requested domain, data-store-contracts §2.2) is one of **three** states, never two:

- **`evaluated_pass`** — the match conditions applied AND the policy passed (allow / valid).
- **`evaluated_fail`** — the match conditions applied AND the policy failed (deny / invalid).
- **`out_of_scope`** — the match conditions did **not** apply to this request; the policy was not evaluated.

**`out_of_scope` is recorded, never collapsed into `evaluated_pass`.** A request that *no* compliance policy applied to is not the same as a request that *every* compliance policy passed — the first is **ungoverned**, the second is **governed-and-clean**. Folding out-of-scope into pass hides ungoverned requests, so the distinction is a governance-honesty invariant: a compliance auditor MUST be able to tell "0 policies applied" from "12 policies passed." This lifts the per-pass audit `matched` flag (§7.5: `matched: false` → `out_of_scope`) into the stored per-policy outcome.

```yaml
# illustrative: no registry schema carries this shape yet
policy_results:
  - policy_uuid: <uuid>
    policy_version: "<semver>"
    outcome: evaluated_pass | evaluated_fail | out_of_scope
    detail: { ... }              # field_results / decision / reason (per output schema)
coverage:
  applicable: <int>              # policies with outcome != out_of_scope
  out_of_scope: <int>
  # applicable == 0 for a governed concern => the request is UNGOVERNED for it — surfaced, not hidden.
```

## 8. Constraint Type Registry

Constraint types are the shared vocabulary of the Evaluation Context. The registry is the `evaluation-context` subtree of `registry/taxonomies/policy-fact.yaml`; its emitted-constraint terms are `allowed_zones`, `excluded_providers`, `distribution_requirement` and `cost_ceiling`. Every constraint emitted by a policy and every context field matched by a policy must reference a registered term. Freeform strings are not permitted — if two policies should interact, they must agree on the vocabulary, and the registry enforces that agreement.

### 8.1 Registry Entry

```yaml
# illustrative: what a term would record; policy-fact.yaml terms carry term, root, parent, curation_state and definition
constraint_type:
  handle: "allowed_zones"
  version: "1.0.0"
  tier: core                              # core (control-plane built-in) | organization (custom)
  schema:                                 # OpenAPI v3 schema for the constraint value
    type: object
    properties:
      allowed:
        type: array
        items: { type: string }
        description: "Zones where placement is permitted"
      excluded:
        type: array
        items: { type: string }
        description: "Zones where placement is prohibited"
    additionalProperties: false
  semantic: "Restricts which zones a resource may be placed in"
  binding_levels: [hard, soft]
  emittable_by: [validation, governance_matrix_rule]
  consumable_by: [transformation, validation]
```

### 8.2 Built-In Constraint Types (Core Tier)

| Constraint Type | Schema (key fields) | Emitted by | Consumed by |
|----------------|---------------------|------------|-------------|
| `allowed_zones` | `{allowed: [string], excluded: [string]}` | Sovereignty, compliance | Placement, distribution |
| `excluded_providers` | `{allowed: [uuid], excluded: [uuid]}` | Sovereignty, accreditation | Placement |
| `distribution_requirement` | `{min_replicas: int, min_zones: int, distribution: enum}` | Tier/HA policies | Placement |
| `cost_ceiling` | `{max_per_unit_hour: decimal, currency: string}` | Budget policies | Placement, approval |
| `network_restriction` (not yet a term) | `{allowed_segments: [string], excluded: [string]}` | Security, compliance | Transformation, placement |
| `resource_limits` (not yet a term) | `{max_cpu: int, max_memory_gb: int, max_storage_gb: int}` | Tier policies, quotas | Validation |
| `compliance_requirement` (not yet a term) | `{frameworks: [string], controls: [string]}` | Compliance profiles | Validation, transformation |
| `sovereignty_boundary` (not yet a term) | `{data_residency: string, jurisdictions: [string]}` | Sovereignty | All downstream |
| `approval_requirement` (not yet a term) | `{required: bool, approvers: [string], quorum: int}` | Tier, compliance | Approval flow |
| `scheduling_constraint` (not yet a term) | `{maintenance_window: cron, blackout_periods: [range]}` | Operational | Placement, lifecycle |

The first four rows are the taxonomy's terms; the other six are not yet terms, so a policy cannot emit them. Organizations can register custom constraint types (same as custom resource types). A financial services org might register `trading_window_restriction` or `pci_scope_boundary`.

### 8.3 Hint Types

Hints are soft, advisory signals — not hard constraints. They follow the same registry pattern:

```yaml
# illustrative: no schema or taxonomy carries hint types yet
hint_type:
  handle: "cost_preference"
  version: "1.0.0"
  schema:
    type: object
    properties:
      preferred_zones: { type: array, items: { type: string } }
      reason: { type: string }
  semantic: "Advisory preference for lower-cost zones"
  emittable_by: [transformation, validation]
  consumable_by: [validation, transformation]
```

### 8.4 Validation at Policy Activation

When a configuration enters `proposed` (shadow mode), policy activation validates:

1. Every `emits_constraints[].constraint_type` is a term of the `evaluation-context` subtree
2. The emitted value structure matches the registered schema
3. The emitting policy's type is in the constraint type's `emittable_by` list
4. Every `match.facts[]` entry that names an evaluation-context term corresponds to a registered constraint type
5. The consuming policy's type is in the constraint type's `consumable_by` list

If any check fails, the policy cannot be activated. Vocabulary mismatches are caught at authoring time, not when a production request fails silently.

---

## 9. Policy and Policy Configuration

A policy holds logic. A policy configuration holds the values one deployment gives it. They are
two records, so one policy serves any number of deployments unchanged, and a deployment changes
what a policy does for it without touching the logic. The pattern is OPA Gatekeeper's
ConstraintTemplate and Constraint, the reference model; Rego is shown throughout this section as
the reference example, not a mandate (§7.2a).

Before this section the schema held both in one `policy` record, and a profile entry's `settings`
was a third place a value could sit. Two deployments that wanted one rule with different values
kept two copies of the rule.

### 9.1 The policy: logic

```yaml
# illustrative: registry/examples/example-policy.yaml is the checked record
policy:
  handle: "data-residency-gate"
  version: "3.0.0"
  policy_type: validation

  match:
    facts: [data_classification, sovereignty_zone]
    rule:
      engine: rego
      body: |
        package udlm.residency
        deny if {
          input.data_classification in input.parameters.classification_levels
          not input.sovereignty_zone in input.parameters.allowed_zones
        }

  # The parameters a configuration supplies (JSON Schema, draft 2020-12)
  parameter_schema:
    type: object
    required: [classification_levels, allowed_zones]
    properties:
      classification_levels: { type: array, items: { type: string } }
      allowed_zones: { type: array, items: { type: string } }

  output:
    decision: deny
```

`parameter_schema` is the policy's whole contract with a configuration. A value the rule needs
from a deployment is declared there, and nowhere else. A policy that needs none omits it. UDLM
validates a configuration against it and reads nothing else from it. How the rule addresses a
parameter is the engine's: the engine hands the configuration's parameters to the rule beside the
facts, and in the reference engine they arrive as `input.parameters`.

A parameter is not a fact. A fact is data the model carries about the request or the estate
(§2.1). A parameter is a choice the deployment made about the rule. `match.facts` lists the first
and `parameter_schema` the second.

### 9.2 The policy configuration: values

```yaml
# illustrative: registry/examples/example-policy-configuration.yaml is the checked record
policy_configuration:
  handle: "eu-data-residency-gate"
  version: "1.0.0"
  tenant_uuid: <uuid>

  configures: "data-residency-gate@3.0.0"
  parameters:
    classification_levels: [eu_personal]
    allowed_zones: [eu-west, eu-central, eu-north]

  domain: tenant
  enforcement: hard
  lifecycle_scope:
    operations: [all]
```

The configuration carries everything a second deployment would choose differently. That is the
parameters, the owning tenant, the domain and lifecycle scope it applies at, the enforcement level
and the schedule clauses. It is also the audit and notification settings, the regulatory citation
and the review deadline. It has its own identity, version and status.

### 9.3 The relationships

Three relationships hold the two records and a profile together.

| Relationship | Carried by | Rule |
|---|---|---|
| A configuration **configures** exactly one policy, at a pinned version | the configuration's `configures`, a pinned reference (identifier-scheme §9) | `POL-012` |
| A configuration's parameters **satisfy** that policy's `parameter_schema` | the configuration's `parameters` | `POL-013` |
| A profile **turns a configuration on or off** and holds no values for it | the profile's `contains[]` (`required`, `advisory`, `off`) | `POL-014` |
| A configuration of a **proposed** policy is itself proposed | the `status.state` of both records | `POL-015` |

**The pin.** A configuration names its policy with a version or a digest, never without. An
unpinned reference follows the policy to its next version, so the logic a deployment runs would
change when someone else published. With the pin, a new version of a policy reaches a deployment
only when a new version of the configuration moves the pin, and that change is the deployment's
own record to review.

**What is evaluated.** The policy engine evaluates a configuration, never a bare policy: the
pinned policy's rule, over the facts it declares, with this configuration's parameters, at this
configuration's domain, scope and enforcement level. A policy with no active configuration decides
nothing. A policy configured twice is evaluated twice, and each evaluation is audited as its own
(`POL-002`).

**The profile.** A profile lists configurations and says whether each is required, advisory or
off in that posture. It holds no parameter and no enforcement level for one: an entry's `settings`
is for artifacts that have no record of their own to hold a value.

### 9.4 Constraint-type constructor libraries (implementation-provided)

The contract is that every emitted constraint references a **registered constraint type** (§8) — freeform
constraint objects are not permitted. *How* an implementation makes that ergonomic for policy authors — e.g.
auto-generating an engine-native constructor library from the Constraint Type Registry so wrong field
names/types are caught at bundle-compile time rather than at runtime — is an implementation concern. The control plane
implementation ships such a library for its engine; that library and its packaging live in the control plane
architecture docs, not in this contract.

### 9.5 Registration validation

When a policy is registered:

1. The rule compiles in the engine it names
2. `parameter_schema`, when present, is a valid JSON Schema for an object
3. Emitted constraints reference registered constraint types (§8), not freeform objects (however the implementation's engine enforces this)

When a policy configuration is registered:

1. `configures` resolves to exactly one policy at the pinned version, and that policy is not retired (`POL-012`)
2. `parameters` satisfy the policy's `parameter_schema`, and no parameter is supplied that it does not declare (`POL-013`)
3. Schedule clauses appear only on a configuration of a `validation` or `orchestration_flow` policy (ADR-053)

`tests/check_policy_configurations.py` holds the configuration checks over the worked examples.

---

## 10. Output Schema — Validation Policy (compliance-class)

**Fires on:** Request payload at assembly time.
**Produces:** An allow or deny decision for the request.

```yaml
# illustrative: no registry schema carries this shape yet
validation_compliance_output:
  decision: allow | deny
  reason: "<human-readable — required for deny>"
  field_locks:                           # optional: lock specific fields as immutable
    - field: <field_path>
      lock_type: immutable | constrained
      constraint_schema: <JSON Schema>   # if constrained
  warnings: ["<optional advisory messages>"]
```

**Application semantics:**
- `allow` → request proceeds; field_locks applied to payload
- `deny` → request blocked; `reason` included in consumer error response
- Any active compliance-class Validation Policy producing `deny` → request blocked (all must allow)

---

## 11. Output Schema — Validation Policy (structural-class)

**Fires on:** Request payload; validates correctness of field values.
**Produces:** Pass or fail with field-level detail.

```yaml
# illustrative: no registry schema carries this shape yet
validation_output:
  result: pass | fail
  field_results:
    - field: <field_path>
      result: valid | invalid
      message: "<validation failure description>"
      suggested_value: <value>           # optional
  advisory: ["<non-blocking notes>"]
```

**Application semantics:**
- `pass` → request proceeds
- `fail` → request blocked; `field_results` included in consumer error response

**Egress guard on the consumer-error path** (`docs/spec/contracts/error-model.md` §8a — a refusal is
itself a boundary crossing): `field_results` names only fields the submitting actor named or
is entitled to read. A field outside the actor's read scope is reported through the
scope-violation refusal (`GMX-012`/`GMX-013`), never enumerated here. `suggested_value`
MUST NOT carry a value derived from data the actor cannot read. The validation output an
internal evaluator sees and the one a consumer receives may therefore lawfully differ; the
filter runs before serialization.

---

## 12. Output Schema — Transformation

**Fires on:** Request payload; enriches, modifies, or injects field values.
**Produces:** A set of field mutations to apply to the payload.

```yaml
# illustrative: no registry schema carries this shape yet
transformation_output:
  mutations:
    - field: <field_path>
      operation: set | append | delete | lock
      value: <new_value>                 # for set/append
      reason: "<why this mutation was made>"
      source_type: enrichment | injection | normalization | correction
```

**Application semantics:** All mutations from all active Transformation policies are collected and applied to the payload. Each mutation is recorded in field-level provenance with the policy_uuid as source.

---

## 13. Output Schema — Recovery

**Fires on:** A failure or ambiguity trigger condition (DISPATCH_TIMEOUT, PARTIAL_REALIZATION, CANCELLATION_FAILED, etc.).
**Produces:** A recovery action and parameters.

```yaml
# illustrative: no registry schema carries this shape yet
recovery_output:
  action: DRIFT_RECONCILE | DISCARD_AND_REQUEUE | DISCARD_NO_REQUEUE |
          ACCEPT_LATE_REALIZATION | COMPENSATE_AND_FAIL |
          NOTIFY_AND_WAIT | ESCALATE | RETRY
  action_parameters:
    requeue_delay: PT0S                  # for DISCARD_AND_REQUEUE
    max_attempts: 3                      # for RETRY
    backoff: exponential                 # for RETRY
    deadline: PT4H                       # for NOTIFY_AND_WAIT
    on_deadline_exceeded: ESCALATE       # for NOTIFY_AND_WAIT
  notify_before_action: true
  notification_urgency: high
```

**Application semantics:** The first matching Recovery policy's action is executed. Recovery policies follow the same domain precedence — resource_type override wins over tenant override wins over profile default.

---

## 14. Output Schema — Orchestration Flow

**The two-level orchestration model:**

Orchestration operates at two levels that compose through the same policy-evaluation contract:

- **Level 1 — Named Workflow Artifacts:** Orchestration Flow Policies with `ordered: true` declare an explicit, visible, auditable sequence of steps. Each step references a payload type from the closed vocabulary. This is what operators see and reason about. Adding a step = adding to a workflow Policy.
- **Level 2 — Dynamic Policies:** Validation, Transformation, Recovery, and Governance Matrix Policies fire when their conditions match, within or alongside workflow steps, without being declared in the workflow. Adding conditional behavior = writing a dynamic policy.

Both named workflow steps and dynamic policies evaluate against the same payload-type events, through the same evaluation contract; an implementation's event bus routes them (the control plane). The workflow provides the skeleton; dynamic policies fill in conditional behavior.

**Fires on:** Pipeline payload type events.
**Produces:** A flow directive governing step ordering.

```yaml
# illustrative: no registry schema carries this shape yet
orchestration_flow_output:
  ordered: true | false
  steps:
    - step: 1
      policy_handle: "<policy to execute at this step>"
      condition: "<additional condition for this step>"
      on_fail: halt | skip | escalate
  parallel_groups:                       # steps that may execute in parallel
    - [step_1_id, step_2_id]
```

**Step vocabulary** — steps reference payload types from the closed vocabulary, mapping to control plane operations:

| Payload type | Maps to |
|-------------|---------|
| `request.initiated` | Start of request pipeline |
| `request.layers_assembled` | Layer assembly complete |
| `request.policies_evaluated` | All policies evaluated |
| `request.placement_complete` | Provider selected |
| `request.dispatched` | Sent to provider |
| `discovery.cycle_complete` | Discovery cycle done |
| `drift.detected` | Drift found |
| `recovery.timeout_fired` | Dispatch timeout |
| `provider_update.received` | Provider update notification |

Custom steps extend this vocabulary by publishing new payload types.

**Application semantics:** When `ordered: true`, steps execute in declared sequence. When `ordered: false`, steps with no data dependencies may execute in parallel (the scheduling is an implementation detail). Orchestration Flow policies compose with standard Validation and Transformation policies — both types evaluate in the same pipeline.

---

## 15. Output Schema — Governance Matrix Rule

**Fires on:** Any cross-boundary interaction (the control plane → Provider, the control plane → peer control plane, Provider → the control plane).
**Produces:** A boundary control decision with optional field permissions.

```yaml
# illustrative: no registry schema carries this shape yet
governance_matrix_output:
  decision: ALLOW | DENY | ALLOW_WITH_CONDITIONS | STRIP_FIELD | REDACT | AUDIT_ONLY
  conditions:                            # for ALLOW_WITH_CONDITIONS
    - field: <axis_field>
      operator: <operator>
      value: <value>
  field_permissions:
    mode: allowlist | blocklist | passthrough
    paths: ["<field_path>", ...]
    on_blocked_field: STRIP_FIELD | DENY_REQUEST | REDACT
  audit_on: [ALLOW, DENY, STRIP_FIELD]
  notification_on: [DENY]
  notification_urgency: critical
```

**Application semantics:** Hard DENY evaluated first — any hard DENY is terminal. Soft decisions evaluated by domain precedence; DENY wins over ALLOW at the same level. Field permissions applied after decision determined. Audit record always written.

---

## 16. Output Schema — Lifecycle Policy

**Fires on:** Relationship events (related entity state changes, relationship creation/release).
**Produces:** A lifecycle action to apply to related entities.

```yaml
# illustrative: no registry schema carries this shape yet
lifecycle_policy_output:
  on_related_destroy: cascade | protect | detach | notify
  on_related_suspend: cascade | ignore | notify
  on_last_relationship_released: destroy | retain | notify
  propagation_depth: 1 | 2 | N          # how many relationship hops to propagate
  action_delay: PT0S                     # grace period before executing action
```

**Application semantics:** When a relationship event occurs, all matching Lifecycle policies on both related entities are evaluated. The most restrictive action wins (save beats destroy). Conflicts between policies at the same domain level produce a CONFLICT_ERROR at policy ingestion time.

---

## 17. Output Schema — ITSM Action

The ITSM Action policy type triggers actions in connected ITSM systems as a side-effect of control-plane pipeline events.

```yaml
# illustrative: no registry schema carries this shape yet
itsm_action_output:
  type: itsm_action
  itsm_provider_uuid: <uuid>       # registered ITSM integration UUID
  action: create_change_request | update_change_request | close_change_request |
          create_incident | update_incident | close_incident |
          update_cmdb_ci | create_cmdb_ci | retire_cmdb_ci |
          create_service_request | link_parent_record
  action_payload:
    <field>: <value | "{{ template_expression }}">
  store_reference_on_entity: <bool>   # default: false
  reference_label: <string>
  block_until_created: <bool>         # default: false — see ITSM-005
  block_timeout: <ISO 8601 duration>  # required if block_until_created: true
  on_failure: log_and_continue | alert_and_continue | alert_only
```

> **ITSM Integration** (implementation-specific; see the implementation's documentation) covers full ITSM integration registration, capability declarations, supported ITSM systems (ServiceNow, Jira, Remedy, Freshservice, PagerDuty, generic REST), policy examples, and its own system policies (the implementation's rule ids, not UDLM rules).

**Key constraints:**
- ITSM Action policies are side-effect only — they do not produce allow/deny decisions
- `block_until_created: true` creates a pipeline gate with mandatory timeout
- Multiple ITSM Action policies on the same event fire independently
- Full audit record produced on every evaluation

## 18. Policy Override Model

Overrides and `route-to-review` are a **last-resort path**, not a common one. A human-in-the-loop point is a necessary anti-pattern to minimize (`design-priorities.md` `DPO-007`). The goal is that a policy decides automatically, and a request routes to a human only for a genuine authorized exception. When a block genuinely needs override, five override mechanisms are available, organized by severity. Every override — regardless of mechanism — produces a Merkle tree audit leaf capturing the override justification, authorizer identity, and the policy that was overridden.

### 18.1 Override Policy (Planned Exceptions)

A policy that explicitly overrides another policy, as one configuration enforces it, for a defined scope. Its configuration goes through the standard lifecycle (proposed → active) with review and shadow testing.

```yaml
# illustrative: an override (policy_type: override); not schema-checked
policy:
  handle: "override/payments-team-zone-c-exception"
  policy_type: override
  overrides: "sovereignty/eu-data-residency"
  scope:
    tenant_tags: ["payments"]
    resource_types: ["Machine.VM"]
    operations: [rehydration, provider_migration]
  effect: relax                              # relax a deny → allow
  justification: "Payments team DR requires zone-c replica per BCP-2026-04"
  expires_at: "2027-01-01"
  review_required_before: "2026-10-01"
  compensating_controls: []                  # optional — see §18.5
```

**Constraint:** Override policies cannot target an `enforcement: hard` configuration (`output.target_configuration_uuid` names the configuration, because enforcement is the configuration's). Hard policies can only be overridden via Exception Grant or Manual Override with dual-approval. This is validated at policy activation — attempting to create an override policy targeting a hard policy is rejected.

### 18.2 Exception Grant (Pre-Authorized Waivers)

A pre-authorized, time-bounded, scope-limited waiver registered before any specific request needs it. Used for known upcoming needs (DR exercises, compliance transition periods, migration windows).

```yaml
# illustrative: no registry schema carries this shape yet
exception_grant:
  grant_uuid: <uuid>
  policy_handle: "sovereignty/eu-data-residency"
  scope:
    tenants: ["payments-team"]
    resource_types: ["Machine.VM"]
    operations: [rehydration, provider_migration]
  effect: relax
  compensating_controls:
    - "audit/enhanced-logging"               # require field-granularity audit during grant
    - "notification/security-team-alert"     # notify security team on every use
  authorized_by: <actor_uuid>
  approved_by: <actor_uuid>                  # dual-approval required for hard policies
  justification: "BCP-2026-04 DR requires zone-c capability during Q2"
  effective_from: "2026-04-01"
  expires_at: "2026-07-01"
  review_required_before: "2026-06-15"
  renewable: true
  max_renewals: 2
  max_usage: null                            # null = unlimited within time window
  # usage is DERIVED from the grant's audit trail — every use is an audited event;
  # max_usage caps that derived count, there is no stored counter
```

Exception Grants can target hard enforcement policies — but require dual-approval. Compensating controls are mandatory when overriding hard policies.

### 18.3 Manual Override (Immediate Authorization)

A human with override authority grants a one-time exception for a specific blocked request. Used when a request is blocked and needs to proceed immediately (DR scenario, production incident, time-sensitive deployment).

```yaml
# illustrative: no registry schema carries this shape yet
manual_override:
  override_uuid: <uuid>
  request_uuid: <uuid>                       # tied to a specific request
  policy_overridden: "sovereignty/eu-data-residency"
  authorized_by: <actor_uuid>                # must have override authority role
  approved_by: <actor_uuid | null>           # second approver (required for hard policies)
  reason: "DR scenario — zone-a unavailable, need zone-c placement"
  scope: single_request                      # this request only — cannot be reused
  expires_at: "2026-04-05T00:00:00Z"         # expires if not used within window
  compensating_controls:
    - "audit/enhanced-logging"
```

**Constraint:** Manual overrides of `enforcement: hard` policies require dual-approval (see §18.4). A single person can never override a hard policy.

### 18.4 Dual-Approval Escalation

Not a separate override mechanism — a modifier on Exception Grants and Manual Overrides that applies whenever a `hard` enforcement policy is being overridden. Two authorized individuals from different roles must independently approve.

```yaml
# illustrative: no registry schema carries this shape yet
dual_approval:
  first_approver:
    actor_uuid: <uuid>
    role: security_officer                   # must be from security role
    approved_at: <ISO 8601>
  second_approver:
    actor_uuid: <uuid>
    role: operations_lead                    # must be from operations role
    approved_at: <ISO 8601>
  role_separation_enforced: true             # same role cannot fill both slots
```

Dual-approval is automatically required whenever:
- A Manual Override targets a `hard` enforcement policy
- An Exception Grant targets a `hard` enforcement policy
- The active profile requires dual approval for every override mechanism (`policy.override_dual_approval`, boolean; UDLM sets none)

### 18.5 Compensating Control Substitution

Instead of overriding a policy, substitute a different set of controls that satisfies the same security/compliance intent through a different mechanism. The original policy is not relaxed — it is satisfied differently.

```yaml
# illustrative: no registry schema carries this shape yet
compensating_control:
  control_uuid: <uuid>
  replaces_policy: "sovereignty/eu-data-residency"
  when:
    facts: [operation.type]
  substitute_controls:
    - policy_handle: "sovereignty/sovereign-grade-encryption"
    - policy_handle: "audit/field-granularity-override"
    - policy_handle: "notification/security-team-immediate"
  justification: "Zone-c permitted for DR if sovereign-grade encryption and enhanced audit active"
  validated_by: <actor_uuid>                 # compliance officer who validated equivalence
```

Compensating controls are the only mechanism that does not actually override the policy — it replaces the enforcement with equivalent protection. Not all policies have meaningful compensating controls (data residency laws cannot be compensated by encryption).

### 18.6 Severity Spectrum Summary

| Severity | Mechanism | When | Who | Can target hard? | Audit |
|----------|-----------|------|-----|-----------------|-------|
| **Planned** | Override Policy | Known recurring exception | Policy author + reviewer | No — caught at activation | Full policy lifecycle |
| **Pre-authorized** | Exception Grant | Known upcoming need | Dual-approval authority | Yes — with dual-approval + compensating controls | Grant record + usage tracking |
| **Immediate** | Manual Override | Blocked request, needs to proceed now | Override authority | Yes — with dual-approval | Override record + justification |
| **Structural** | Compensating Control | Policy can be met differently | Policy author + compliance | N/A — policy is satisfied, not overridden | Substitute control record |
| **Modifier** | Dual-Approval | Any override of hard policy | Two individuals, different roles | Required | Both approver records |

### 18.7 Override Audit

Every override produces its own Merkle tree leaf:

```yaml
# illustrative: the facts an override leaf must carry; audit-leaf.schema.json does not carry them yet
audit_leaf:
  stage: policy_override
  source: "override/payments-team-zone-c-exception"  # or exception_grant/manual_override UUID
  source_type: override_policy | exception_grant | manual_override | compensating_control
  override_target: "sovereignty/eu-data-residency"
  override_effect: relax
  authorized_by: <actor_uuid>
  approved_by: <actor_uuid | null>
  dual_approval: true | false
  compensating_controls: [...]
  justification: "..."
  input_payload_hash: <sha-256>
  output_payload_hash: <sha-256>
  before_context_hash: <sha-256>
  after_context_hash: <sha-256>
  signature: <ed25519>
```

An auditor asking "why did this request bypass sovereignty?" gets the complete answer: which override mechanism was used, who authorized it, what compensating controls were active, and the cryptographic proof that the override was properly authorized.

### 18.8 Policy Block Resolution

When a policy blocks a request and no automatic resolution exists, the control plane does not silently enter an override queue. The consumer is notified with actionable guidance: what blocked the request, why, and what their options are to resolve it.

**Resolution precedence (contract).** When a policy blocks a request, automatic resolution is attempted in
a fixed order — an active **Override Policy**, then an **Exception Grant**, then a **Compensating Control**
covering the scope; the first that applies lets the request continue. If none applies, the request takes the
`POLICY_BLOCKED` outcome, carrying the resolution guidance below. *How* an implementation then surfaces
the block and drives the consumer's choice — the events it publishes, the notifications it routes, the API
it exposes — is control-plane, specified in control-plane architecture docs, not fixed by this contract.

**Resolution options presented to the consumer:**

| Option | Action | What happens |
|--------|--------|-------------|
| **Modify request** | Consumer changes the blocked fields to be compliant | Request re-enters pipeline from assembly with updated fields. All policies re-evaluate. |
| **Request override** | Consumer requests an override with justification | Request enters PENDING_OVERRIDE. Override approval flow begins (§18.9). |
| **Cancel request** | Consumer abandons the request | Request moves to CANCELLED. Audit trail records cancellation with blocking context. |
| **Escalate** | Consumer requests review by the responsible policy domain owner | Notification routed to the role responsible for the blocking policy domain (e.g., sovereignty admin, security admin, cost admin) with full context. The domain owner can modify policies, register exception grant, or advise consumer. Routing is configurable per policy domain and profile. |

**Resolution guidance (data shape):**

```yaml
# illustrative: no registry schema carries this shape yet
policy_block_resolution:
  request_uuid: <uuid>
  status: POLICY_BLOCKED
  blocking_details:
    - policy_handle: "sovereignty/eu-data-residency"
      enforcement: hard
      reason: "Zone eu-west-3 not in allowed zones [eu-west-1, eu-central-1]"
      blocking_fields:
        - field: placement.zone
          current_value: "eu-west-3"
          allowed_values: ["eu-west-1", "eu-central-1"]

  resolution_options:
    modify:
      available: true
      guidance:
        - field: placement.zone
          suggestion: "Change to eu-west-1 or eu-central-1 to comply with data residency policy"
          compliant_values: ["eu-west-1", "eu-central-1"]
    request_override:
      available: true                        # false if profile prohibits consumer-initiated overrides
      requires: dual_approval                # derived from enforcement level and profile
      eligible_approver_roles: [security_officer, operations_lead]
    cancel:
      available: true                        # always available
    escalate:
      available: true
      routes_to: [platform_admin]

  timeout_at: <ISO 8601>                     # how long the request stays in POLICY_BLOCKED before auto-cancel
```

The `compliant_values` guidance is derived from the blocking policy's constraint output: a sovereignty policy with `allowed_zones: [eu-west-1, eu-central-1]` yields those as the suggestion; a Validation Policy with `max_cpu: 32` against a request for 64 yields values ≤ 32. For complex multi-policy interactions the guidance provides what can be determined and flags when manual review is needed. (Producing it is an implementation function; the shape above is the contract.)

The consumer-facing resolution API (`GET …/resolution`, `POST …:resolve` with a `modify` / `request_override`
/ `cancel` / `escalate` action) is the implementation's control-plane surface. So are the
`request.policy_blocked` / `request.resolution_chosen` / `override.*` lifecycle events. Both are specified
in control-plane architecture docs and the [event catalog](event-catalog.md), not fixed by this contract.

### 18.9 Override Approval Flow

When the consumer chooses "request override," the request moves from `POLICY_BLOCKED` to `PENDING_OVERRIDE` and an approval flow begins. The implementation provides the approval gate, the audit trail, and the API; the organization provides the deliberation process. The override itself is a **data record** (below); the flow that drives it is control-plane.

**Override request record:**

```yaml
# illustrative: no registry schema carries this shape yet
override_request:
  override_request_uuid: <uuid>
  request_uuid: <uuid>
  blocking_policy_handle: "sovereignty/eu-data-residency"
  blocking_policy_enforcement: hard | soft
  blocking_reason: "Zone eu-west-3 not in allowed zones [eu-west-1, eu-central-1]"
  required_approval_type: single | dual
  eligible_approver_roles: [security_officer, operations_lead]
  consumer_justification: "DR scenario — zone-a unavailable"
  consumer_compensating_controls: ["audit/enhanced-logging"]
  status: pending | approved | rejected | expired
  timeout_at: <ISO 8601>
  created_at: <ISO 8601>
  first_approval:
    actor_uuid: <uuid>
    role: <role>
    justification: "Approved — DR scenario confirmed, enhanced logging active"
    approved_at: <ISO 8601>
  second_approval:
    actor_uuid: <uuid>
    role: <role>
    approved_at: <ISO 8601>
```

**Control-plane surface (implementation / the control plane).** The approver Admin API
(`POST …/overrides/{id}/approve|reject`, `GET …/overrides`), the notification routing (which roles and
webhooks are notified per policy domain and enforcement level), and the block/override **timeout values**
are implementation control-plane — specified in control-plane architecture docs, not fixed by this contract.

Three facts the contract *does* fix:
- **Timeouts are profile-governed.** A `POLICY_BLOCKED` request has a bounded window for a consumer action
  before auto-cancel, and a `PENDING_OVERRIDE` request a bounded window for approver action; stricter
  profiles cut both (see [ADR-007 — Profile model](../../adr/ADR-007-profile-model.md)). The concrete
  per-profile durations are an implementation/profile setting.
- **Resume is deterministic.** On approval the pipeline resumes **from the stage where it was blocked**;
  the assembled payload, earlier policy evaluations, and the Evaluation Context are preserved. The
  approved override is injected into the Evaluation Context as a constraint modification before the
  blocked policy re-evaluates. On modify, the request re-enters from assembly and all policies re-evaluate.
- **Every path is audited.** Modify → a modification leaf + re-evaluation leaves; override → an
  override-approval leaf (§18.7) + a re-evaluation leaf. All are Merkle audit leaves.

---

## 19. Policy Composition

Policies compose through four mechanisms:

**Domain precedence** (Section 4) — more-specific domains override less-specific:
```
System policy (Validation Policy: cpu_count max 64)
  └── Platform policy (Validation Policy: prod VMs require manager approval)
        └── Tenant policy (Validation Policy: payments team max cpu_count 32)
              └── Resource-type policy (Transformation: inject monitoring)
```

**Evaluation Context** (Section 7) — policies inform each other through constraints and hints. Sovereignty emits zone restrictions; tier distribution reads them and adjusts. Conflicts are detected and resolved automatically or escalated.

**Policy Groups** — Data artifacts that group related policies by concern_type. Profiles activate Policy Groups. "Apply the HIPAA profile" activates the HIPAA compliance domain's Policy Group.

**Override Model** (Section 18) — Override policies, exception grants, manual overrides, compensating controls, and dual-approval provide governed mechanisms for exceptions. Every override is auditable and time-bounded.

For a single request, all active matching policies at all domain levels evaluate across multiple passes if needed. Active overrides modify the evaluation: an override policy relaxes or tightens a specific policy's effect; an exception grant temporarily suspends a policy for a scoped set of requests; a manual override suspends a policy for one request. Overrides participate in the Evaluation Context — downstream policies see the override's effect.

---

## 20. Rules (`POL-*`)

| Rule | Statement |
|--------|------|
| `POL-001` | All control-plane policy types implement the unified base contract. The output schema is the only thing that varies. |
| `POL-002` | Every policy evaluation produces an audit record. No evaluation is silent. |
| `POL-003` | Hard enforcement policies require dual-approval to override. Override policies (§18.1) cannot target hard policies — caught at activation. |
| `POL-004` | A policy configuration in `proposed` status executes in shadow mode — output is captured and never applied. Shadow mode is the primary mechanism for safe policy change management. |
| `POL-005` | The policy evaluator is the sole evaluator of all policies. No component bypasses it to enforce rules directly. |
| `POL-006` | Adding a new policy type requires defining a new output schema. The base contract, evaluation algorithm, lifecycle, and audit obligations are inherited. |
| `POL-007` | Policies ARE the orchestration. Pipeline steps are Policies firing on payload type events. Static flows are Orchestration Flow Policies with `ordered: true`. |
| `POL-008` | Every override produces a Merkle tree audit leaf. Override justification, authorizer identity, compensating controls, and the overridden policy are captured. |
| `POL-009` | Exception Grants and Manual Overrides must have expiry dates. Permanent overrides are not permitted — use an Override Policy with a review cycle instead. |
| `POL-010` | Compensating controls must be validated by a compliance officer role before activation. Self-validation is not permitted. |
| `POL-011` | A policy holds logic and no deployment's values. The values (parameters, tenant, scope, enforcement level, schedule, audit and notification settings) are a policy configuration's. A policy with no active configuration decides nothing. |
| `POL-012` | A policy configuration configures exactly one policy, pinned to a version or a digest. A new version of the policy reaches a deployment only when a new version of the configuration moves the pin. |
| `POL-013` | A configuration's parameters satisfy the pinned policy's `parameter_schema`, and it supplies no parameter the policy does not declare. A policy that declares none takes none. |
| `POL-014` | A profile turns a policy configuration on or off and holds no values for it. Each value has one home, the configuration. |
| `POL-015` | A `proposed` policy is provisional logic. Only a `proposed` configuration may pin it, so it runs in shadow mode and applies nowhere until the policy is `active`. |

---

*Part of the UDLM specification. For contributions see [CONTRIBUTING.md](../../../CONTRIBUTING.md).*
