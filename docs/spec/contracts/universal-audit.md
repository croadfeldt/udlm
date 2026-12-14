# UDLM — Universal Audit Model

> **Machine-validatable schemas:** `registry/audit-record.schema.json` (Stage-2), `registry/commit-log-entry.schema.json` (Stage-1), `registry/audit-leaf.schema.json` (RFC 9162 Merkle leaf + signed_tree_head). `registry/tools/validate.py` dispatches by `record_type`. data-model-core §2 [D8].

**Related Documents:** [Context and Purpose](../foundations/context-and-purpose.md) | [Audit, Provenance, and Observability](audit-provenance-observability.md) | [data stores](storage-providers.md) | [Universal Groups](../foundations/universal-groups.md)

> The three foundational abstractions — Data, Provider, and Policy — are defined in
> [foundations.md](../foundations/foundations.md). This document details one of them:
> the Data abstraction — the audit record structure and the tamper-evident Merkle tree.

---

## 1. Purpose

The Universal Audit Model defines the **unconditional obligation** for every control-plane component to record every change to every artifact in a uniform, tamper-evident, retention-governed audit trail. No change is silent. No change is exempt.

**The four required fields for every audit record:**
- **Date and time** — when the change occurred (RFC 3339, normalized to UTC `Z`; seconds at least, finer permitted and never truncated in transit — [time-and-clock](time-and-clock.md) §2)
- **Who** — the complete actor chain (immediate actor + human authorization chain)
- **What** — the subject of the change (entity UUID, type, handle)
- **Action** — what happened (closed vocabulary — not free text)

**The retention requirement:** Audit records must survive at least as long as any referenced resource or group is live. A policy decides what happens after all affected parties reach terminal state.

---

## 2. Design Principles

**Universal — no exceptions.** Every mutation to every control-plane artifact produces an audit record. Resources, policies, layers, groups, relationships, providers, configurations, authorizations, external evaluation queries, ingestion events, rehydration events, drift events, login events — all covered.

**Append-only — tamper-evident.** Audit records are never modified or deleted while retention obligations apply. Each record is a leaf in the RFC 9162 Merkle tree (§8; [D2]/AUD-006) — inclusion and consistency proofs against signed tree heads make insertion, modification, or deletion of already-logged records detectable.

**Durable before success, enriched after.** A change writes a commit-log entry to a consensus-durable store before it reports success (§7, AUD-001). The full audit record is built from that entry and delivered to the Audit Store afterwards, with retry. A change is never silent: the entry is kept until the Audit Store confirms receipt (AUD-009).

**Reference-based retention — not time-based.** Audit records are retained while any referenced entity is live. Fixed time schedules (7 years, 10 years) are applied only after all referenced entities reach terminal state. A record created 20 years ago is retained unconditionally if any entity it references is still operational.

**Policy-governed post-lifecycle retention.** After all referenced entities reach terminal state, a policy decides how long to keep the audit record. Default is 7 years post-retirement (FSI-aligned). Organizations configure per Profile.

---

## 3. The Universal Audit Record

```yaml
# illustrative: a summary; context, retention and integrity here are not yet fields of registry/audit-record.schema.json (#723)
audit_record:
  # IDENTITY — immutable once written
  record_uuid: <uuid v7>
  sequence_uuid: <uuid v7 — position in the stream, required (time-and-clock §4)>
  record_timestamp: <RFC 3339 UTC 'Z', seconds at least, finer permitted (time-and-clock §2) — when the change occurred>
  implementation_version: <version of the implementation that produced this record>

  # WHO — composite actor chain
  actor:
    # The immediate actor that performed the change
    immediate:
      type: <human|service_account|system_component|policy|provider|scheduled_job>
      # ONE actor.type vocabulary (used by every audit surface — §5.1, §10.3, AUD-016)
      uuid: <uuid of the actor — policy UUID, provider UUID, component UUID, etc.>
      display_name: <human-readable name>
      session_uuid: <session UUID — for human actors>

    # The human who ultimately authorized this action (traceable chain)
    authorized_by:
      uuid: <human actor UUID — if traceable to a person>
      display_name: <name>
      authorization_method: <direct_action|request_submission|policy_activation|system_policy|scheduled>
      # direct_action:      human directly performed this
      # request_submission: human submitted the request that triggered this
      # policy_activation:  human activated the policy that triggered this
      # system_policy:      System Policy — no individual human
      # scheduled:          scheduled job — authorized by job owner

    # Links to originating context
    request_uuid: <uuid — originating request, if applicable>
    policy_uuid: <uuid — policy that triggered this, if applicable>
    policy_version: <version — of the policy at time of execution>
    correlation_id: <cross-system ID — e.g., external evaluation audit_token>

  # WHAT — the subject of the change
  subject:
    entity_uuid: <uuid of the artifact that changed>
    entity_type: <resource_entity|policy|layer|group|relationship|provider|
                  configuration|authorization|audit_record>
    entity_handle: <human-readable handle — non-authoritative, display only>
    entity_version_before: <Major.Minor.Revision — version before change>
    entity_version_after: <Major.Minor.Revision — version after change>

  # ACTION — closed vocabulary
  action: <see Section 4>

  # ACTION DETAIL — structured per action type
  action_detail:
    # For MODIFY, ENRICH, LOCK
    field_changes:
      - field: <field path — e.g., lifecycle_constraints.ttl.duration>
        previous_value: <value>
        new_value: <value>
        change_reason: <human-readable>
        locked_after: <true|false — if LOCK action set immutable>

    # For STATE_TRANSITION
    state_transition:
      from_state: <state>
      to_state: <state>
      transition_reason: <human-readable>
      triggered_by: <actor or policy>

    # For RELATIONSHIP_CREATE, RELATIONSHIP_RELEASE
    relationship_detail:
      related_entity_uuid: <uuid>
      related_entity_type: <type>
      edge_type: <depends_on|contained_by|binds_to|references>
      relation: <declared relation name — refines edge_type (common-elements §9)>
      cross_tenant: <true|false>

    # For MEMBER_ADD, MEMBER_REMOVE, MEMBERSHIP_EXPIRE
    membership_detail:
      group_uuid: <uuid>
      record kind: <class>
      member_role: <role>
      time_bounded: <true|false>
      expires_at: <RFC 3339 UTC 'Z' — if time-bounded>

    # For EVALUATE (policy evaluation)
    evaluation_detail:
      policy_uuid: <uuid>
      policy_version: <version>
      outcome: <pass|fail|warn|gate|implicit_approval>
      placement_phase: <pre|loop|post>
      missing_fields: [<field paths if implicit_approval>]

    # For QUERY (external evaluation)
    query_detail:
      provider_uuid: <uuid>
      fields_queried: [<field names — not values>]
      result_type: <pass_fail|score|enrichment|multi_factor>
      outcome: <pass|fail|score_value>
      audit_token: <provider audit token>
      cached_result: <true|false>

    # For DRIFT_DETECT
    drift_detail:
      drifted_fields:
        - field: <path>
          realized_value: <value>
          discovered_value: <value>
      drift_severity: <minor|significant|critical>
      policy_response: <REVERT|UPDATE_DEFINITION|ALERT|ESCALATE>

  # CONTEXT
  context:
    tenant_uuid: <uuid — owning Tenant of the subject>
    request_uuid: <originating request — if part of request lifecycle>
    session_uuid: <actor session — for human actors>
    profile_active: <handle of active Profile at time of change>
    tags: [...]   # arbitrary searchable tags

  # RETENTION — what the record references; nothing here changes after the record is sealed
  retention:
    referenced_entities:
      - entity_uuid: <uuid>
        entity_type: <type>
  # The retention status (live | all_retired | policy_governed) and the retain-until instant are
  # not stored. They are derived at query time from the referenced entities' current lifecycle
  # state and the governing retention policy (§6.1).

  # INTEGRITY — RFC 9162 Merkle model (§8; [D2]/AUD-006)
  integrity:
    record_hash: <SHA-256 of this record's content — the Merkle leaf hash (§8.2)>
    # The record is a leaf in the audit Merkle tree; inclusion + consistency
    # proofs against signed tree heads (§8.3–8.4) make insertion, modification,
    # or deletion of historical records detectable
    signed_by: <signing authority UUID — if audit signing is configured>
    signature: <cryptographic signature — if configured>
```

---

## 4. Action Vocabulary

The `action` field uses a GOVERNED vocabulary — `registry/taxonomies/action.yaml`, the single declaration the audit record, the audit leaf and the governance matrix all resolve against. The vocabulary is closed: free-text actions and terms outside it are invalid and rejected at write time (AUD-007), and the audit record schema enforces the list. A case without its own term uses the nearest one and puts the specifics in `action_detail` — a timeout is `STATE_TRANSITION`, a discovery cycle is `DISCOVER` (operational-models §2.2, §4.6). What the audit SHOWS and what a policy PERMITS are the same terms because they are the same source.

| Action | Applies To | Description |
|--------|-----------|-------------|
| `CREATE` | All | New artifact created |
| `MODIFY` | All | Artifact field changed |
| `STATE_TRANSITION` | Entities, groups | Lifecycle state changed |
| `DELETE` | All | Artifact destroyed / decommissioned |
| `ACTIVATE` | Policies, profiles, groups | Artifact made active |
| `DEACTIVATE` | Policies, profiles, groups | Artifact made inactive |
| `DEPRECATE` | All | Artifact deprecated |
| `RETIRE` | All | Artifact retired |
| `MEMBER_ADD` | Groups | Member added to group |
| `MEMBER_REMOVE` | Groups | Member removed from group (actual removal only) |
| `MEMBERSHIP_EXPIRE` | Groups | Time-bounded membership expired (universal-groups §9a.4) — distinct from removal; the `remove` on_expiry action additionally emits MEMBER_REMOVE |
| `RELATIONSHIP_CREATE` | Entities | Relationship established |
| `RELATIONSHIP_RELEASE` | Entities | Relationship released |
| `AUTHORIZE` | Cross-tenant, actors | Authorization granted |
| `REVOKE` | Cross-tenant, actors | Authorization revoked |
| `EVALUATE` | Policies | Policy evaluated (with outcome) |
| `REFUSE` | Requests, changes, dispatches, promotions | A request, change, dispatch, or promotion was refused by a named rule at a named enforcement point (`AUD-023`). Distinct from `EVALUATE`: an evaluation that happened to fail is a policy fact, a refusal is an operational one — the thing the actor asked for did not happen |
| `ENRICH` | Fields | Field enriched by policy, layer, or external policy evaluation |
| `LOCK` | Fields | Field locked (override: immutable set) |
| `RESERVE` | Resources | Provider validated it can satisfy the request and holds it — no side effects |
| `COMMIT` | Resources | A held reservation is built |
| `RELEASE` | Resources | A held reservation is dropped without being built |
| `INQUIRE` | Resources | A provider is asked what it COULD do, with no hold taken |
| `CONVERGE` | Resources | The provider is driven to make realized match requested |
| `DECOMMISSION` | Resources | The provider tears down a realized thing |
| `DRIFT_DETECT` | Entities | Drift detected between Realized and Discovered |
| `DRIFT_RESOLVE` | Entities | Drift resolved |
| `INGEST` | Entities | Entity ingested (brownfield or import) |
| `PROMOTE` | Entities | Ingested entity promoted to full lifecycle |
| `EXPIRE` | Entities | Lifecycle time constraint expiry action fired |
| `REHYDRATE` | Entities | Rehydration requested |
| `QUERY` | external evaluation | Black box query sent and result received |
| `DISCOVER` | Entities | Discovery cycle completed |
| `LOGIN` | Actors | Actor authentication event |
| `LOGOUT` | Actors | Actor session ended |
| `CONFIG_CHANGE` | Platform | The control plane configuration changed (profile activated, etc.) |
| `READ` | Data | Data is looked at |
| `WRITE` | Data | Data is placed into a thing |
| `STORE` | Data | Data is durably retained somewhere. Distinct from `WRITE`: where it lands is the governed question |
| `REPLICATE` | Data | Data is copied to a second location |
| `EXPORT` | Data | Data leaves the boundary for a destination outside it |
| `NOTIFY` | Data | Data is sent to an endpoint as a message |
| `FEDERATE` | Data, requests | Data or a request crosses to a peer authority |
| `EXECUTE` | Processes | A process runs against a thing |
| `CAPABILITY_ADMIT` | Providers | A declared provider capability is admitted to the effective set |

---

## 5. The "Who" — Composite Actor Record

The `who` in an audit record is not a single identity — it is a **composite actor chain** tracing from the immediate action back to the human who ultimately authorized it.

### 5.1 Actor Types

| Type | Example | authorized_by |
|------|---------|--------------|
| `human` | Platform admin changes a policy | Self |
| `service_account` | API/programmatic change via a service identity | Owner of the service account → human who authorized it |
| `system_component` | Lifecycle Constraint Enforcer fires expiry | Policy that set the constraint → human who activated policy |
| `policy` | Transformation Policy enriches a field | Human who activated the policy |
| `provider` | Service Provider updates Realized State; external ("black box") policy evaluation enriches a field | Dispatch that triggered it → human who submitted request (or, for external evaluation: policy that triggered the query → human who activated policy) |
| `scheduled_job` | Discovery cycle runs | Owner of the scheduled job |

This is the ONE `actor.type` enum. External policy-evaluation ("black box") actors are
`provider` actors.

### 5.2 System-Initiated Actions

For system-initiated changes where there is no immediate human actor, the authorization chain traces back as far as possible:

```yaml
actor:
  immediate:
    type: system_component
    uuid: <lifecycle-constraint-enforcer-uuid>
    display_name: "Lifecycle Constraint Enforcer"
  authorized_by:
    uuid: null   # no specific human — system policy
    display_name: "System Policy LTC-003"
    authorization_method: system_policy
  policy_uuid: <uuid of LTC-003>
  policy_version: "1.0.0"
```

---

## 6. Retention Model

### 6.1 Reference-Based Retention

Audit records are retained based on the lifecycle state of all referenced entities — not on a fixed time schedule.

The retention status is derived, never stored. A sealed record is a Merkle leaf (§8), so a field
that changed after sealing would break its own leaf hash (AUD-002, AUD-006). The record names the
entities it references; the audit store reads their current lifecycle state when it answers a
query or runs a retention sweep:

```
retention status, derived at query time
  live             at least one referenced entity is not in a terminal state
  all_retired      every referenced entity is in a terminal state
  policy_governed  all_retired, and the governing retention policy (§6.2) sets the
                   retain-until instant, counted from the last entity's retirement

retain-until reached → the record is eligible for destruction or archival
```

### 6.2 Post-Lifecycle Retention Options

| Policy Setting | Meaning |
|---------------|---------|
| `destroy_immediately` | Destroy when last entity retires |
| `retain_for: <duration>` | Keep for the ISO 8601 duration after retirement, e.g. `P90D`, `P3Y`, `P7Y` |
| `retain_indefinitely` | Never destroy |
| `archive_after: <duration>` | Move to cold storage the given duration after retirement |

A profile sets the retention (`audit.retention`) and may forbid `destroy_immediately`; UDLM sets none. What each standard posture requires is stated by the UDLM Profile Set, not here (row 140: UDLM ships the profile mechanism, not the postures).

### 6.3 Retention Shorter Than Referenced Entity Lifetime

This cannot happen. While any referenced entity is live, the derived retention status is `live` and the record is retained unconditionally. The retention policy only applies **after** all referenced entities reach terminal state. A 90-day retention policy means "90 days after the last referenced entity is retired" — not "90 days after creation."

---

## 7. The commit-log entry and the synchronous-durability invariant

The contract requires a change's occurrence to be **durably recorded before the operation reports
success** — no silent, unaudited change. That guarantee is carried by a minimal **commit-log entry** (a
registered type, `registry/commit-log-entry.schema.json`), written synchronously to a consensus-durable
store before the operation returns; the full `audit_record` (§3) is enriched from it and inserted into the
Merkle tree afterwards.

```yaml
commit_log_entry:
  entry_uuid: <uuid>            # links to the full audit_record
  sequence: <integer>           # monotonically increasing — global ordering
  timestamp: <RFC 3339 UTC 'Z', microsecond precision>   # authoritative audit timestamp (common-elements §8.1)
  entity_uuid: <uuid>
  entity_type: <type>
  action: <closed vocabulary>
  actor_uuid: <uuid>            # immediate actor only
  request_uuid: <uuid>          # if applicable
  tenant_uuid: <uuid>
  change_fingerprint: <SHA-256 of change payload>   # lets enrichment verify the full record matches
  status: <pending_forward|forwarded|forward_failed>
  forwarded_at: <RFC 3339 UTC 'Z'>
  audit_record_uuid: <uuid>     # UUID of the full audit_record
```

**Contract invariants:**
- The entry is **durable before success is returned**; if the durable store cannot confirm the write, the
  operation **aborts** — never a silent change (AUD-001).
- The entry's **timestamp is the authoritative audit timestamp** (AUD-013) — not the later enrichment time.
- Every entry is **eventually enriched** into a full `audit_record` the Merkle tree covers, and any
  un-forwarded entries are replayed on restart before new operations proceed (AUD-009/011).

*How* an implementation implements this is implementation architecture, specified in control-plane
architecture docs. That covers the two-stage synchronous-commit / asynchronous-forward pipeline, the
quorum/consensus store (e.g. a Raft-class store such as etcd), the forward-service retry and recovery
handling, and the latency budget.

## 8. Tamper-Evidence and Payload Integrity — Merkle Tree

The control plane unifies audit trail integrity and payload chain-of-custody verification into a single mechanism: a **Merkle tree** following the RFC 9162 (Certificate Transparency v2.0) pattern. Each audit record is a leaf in the tree. The tree provides O(log n) inclusion proofs (prove a record exists) and O(log n) consistency proofs (prove the log is append-only). Signed Tree Heads provide the root of trust.

This model satisfies NIST SP 800-53 AU-9(3) (cryptographic protection of audit information), AU-10 (non-repudiation with AU-10(2) producer identity binding, AU-10(3) chain of custody, AU-10(5) digital signatures), SI-7 (information integrity), and NIST SP 800-171 3.3 (audit and accountability for CUI/CMMC).

### 8.1 Audit Granularity Levels

Administrators configure how granular the audit trail is. Higher granularity produces more leaves per request, enabling more precise forensics at the cost of more storage and processing.

| Level | Leaves per request | What is tracked | Use case |
|-------|-------------------|----------------|----------|
| **stage** | ~5–6 | One leaf per pipeline stage (intent, assembly, policy, placement, dispatch, callback). Each leaf includes before/after payload hash for the entire stage. | Small or disposable estates and demos — proves the pipeline executed correctly. |
| **mutation** | ~15–30 | One leaf per individual change — each layer merge, each policy evaluation, each constraint resolution, each placement decision. Before/after payload hash per mutation. | Production — full chain of custody. Shows exactly which policy or layer caused each change. |
| **field** | ~15–30 (same leaf count, richer content) | Mutation-level plus per-field old/new value hashes on every mutation. For overrides, records both old and new value hashes. | Regulated estates (FedRAMP, financial services, sovereignty-bound) — maximum auditability. An auditor can verify not just that a field changed, but what it changed from and to. |

**Profile setting.** A profile sets the granularity (`audit.granularity`) and whether an estate may lower it; an estate may always raise it. UDLM sets none.

**Configuration:**
```yaml
# illustrative: audit settings; no registry schema governs them
audit:
  granularity: stage | mutation | field      # the active profile's value
  signed_tree_head_interval: 100             # compute STH every N leaves (default)
  signed_tree_head_max_delay: PT60S          # or every T seconds, whichever comes first
  verification_mode: synchronous | asynchronous | disabled
  tree_node_storage: materialized | computed # store intermediate nodes or recompute
```

`verification_mode` controls whether the next pipeline stage verifies the previous stage's signature before processing:
- `synchronous` — next stage blocks until verification passes
- `asynchronous` — verification runs in background; pipeline proceeds optimistically
- `disabled` — no inter-stage verification

A profile sets the mode (`audit.verification_mode`) and may forbid the weaker ones; UDLM sets none.

### 8.2 Leaf Structure

Every audit record (regardless of granularity level) is a Merkle tree leaf with this structure:

```yaml
# illustrative: the leaf shape; the schema is registry/audit-leaf.schema.json
audit_leaf:
  # Identity
  leaf_uuid: <uuid>
  leaf_index: <int>                         # position in global Merkle tree
  request_uuid: <uuid>                      # which request this belongs to
  entity_uuid: <uuid | null>                # primary entity (null for system events)
  tenant_uuid: <uuid>

  # What happened
  stage: intent_submitted | layer_applied | policy_evaluated | constraint_resolved |
         placement_scored | dispatched | provider_callback | ...
  source: "<handle>"                        # which layer, policy, or service
  source_type: actor | layer_merge | policy_validation | policy_transformation |
               constraint_resolution | placement | dispatch | provider_callback | system
  action: <closed vocabulary>               # from Section 4
  decision: <allow | deny | applied | resolved | ...>

  # Chain of custody — payload integrity
  input_payload_hash: <sha-256>             # hash of payload BEFORE this mutation
  output_payload_hash: <sha-256>            # hash of payload AFTER this mutation
  context_hash: <sha-256 | null>            # evaluation context hash (policy stages only)

  # Field-level detail (mutation and field granularity only)
  fields_changed: ["field.path.one", "field.path.two"]    # mutation+ only
  field_mutations:                                         # field granularity only
    - field: "monitoring.agent_config"
      action: injected | overridden | removed
      old_value_hash: <sha-256 | null>      # null for injected (no previous value)
      new_value_hash: <sha-256>

  # Who
  signer_uuid: <uuid>                       # service or actor identity
  signer_type: service | actor | provider
  timestamp: <RFC 3339 UTC 'Z'>

  # Cryptographic binding
  signature: <Ed25519 or ECDSA-P256>        # signature over all above fields
  previous_leaf_hash: <sha-256>             # hash of the previous leaf for this request
```

At **stage** granularity, `fields_changed` and `field_mutations` are omitted. The leaf records only the before/after payload hash for the entire stage.

At **mutation** granularity, `fields_changed` is populated (which fields changed) but `field_mutations` (old/new value hashes per field) is omitted.

At **field** granularity, both are populated. Full forensic detail.

### 8.3 Signed Tree Heads

The audit tree's root of trust is a signed Merkle root, recomputed and signed periodically (the interval is profile-governed; the computing component is an implementation concern):

```yaml
# illustrative: shape of the record, not schema-checked
signed_tree_head:
  tree_size: <int>                          # number of leaves in the tree
  timestamp: <RFC 3339 UTC 'Z'>
  sha256_root_hash: <sha-256>               # Merkle root
  signature: <Ed25519 or ECDSA-P256>        # signed by the control plane's audit signing key
```

Signed Tree Heads are computed every N leaves or every T seconds (configurable). They are the root of trust for all verification. External auditors verify records against the signed tree head — they don't need access to the database, only the tree head and the inclusion proof.

### 8.4 Verification

Three proofs are the verification contract (RFC 9162). A conforming implementation MUST be able to produce
them; how it exposes them (the API surface) is implementation control-plane, not fixed here.

- **Inclusion proof** — proves a specific record exists in the tree: an O(log n) proof path from leaf to
  root, checkable against a signed tree head without database access.
- **Consistency proof** — proves the current tree is a strict superset of an earlier tree (an O(log n)
  path), so any modification of already-logged records is detectable.
- **Request-chain verification** — proves a request's full pipeline integrity: every leaf is in the tree
  (inclusion), `output_payload_hash[N] == input_payload_hash[N+1]` (chain of custody), signatures verify
  against known keys, and timestamps are monotonic. Result: `VERIFIED | CHAIN_BREAK (with location) |
  SIGNATURE_INVALID`.

### 8.5 Applicable Standards

| Standard | Control | How the model satisfies it |
|----------|---------|---------------------|
| RFC 9162 | Certificate Transparency v2.0 — Merkle tree, inclusion/consistency proofs, signed tree heads | Structural model for the audit tree |
| NIST 800-53 AU-9(3) | Cryptographic protection of audit information | Merkle tree + signed tree heads |
| NIST 800-53 AU-10(2) | Validate binding of information producer identity | Each leaf signed by producing service |
| NIST 800-53 AU-10(3) | Chain of custody | input/output payload hash linking across leaves |
| NIST 800-53 AU-10(5) | Digital signatures on audit records | Ed25519/ECDSA-P256 per leaf + tree head |
| NIST 800-53 SI-7(1) | Integrity checks | Payload hash verification at each stage transition |
| NIST 800-171 3.3 | Audit and accountability for CUI | Full audit trail with integrity protection |
| FIPS 186-5 | Digital Signature Standard | Ed25519 or ECDSA-P256 for signatures; ML-DSA ready for post-quantum |
| FIPS 180-4 | SHA-2 | SHA-256 for all hashing |
| FedRAMP High | AU-10 non-repudiation required | Merkle tree + signing satisfies all AU-10 enhancements |
| SOC 2 Type II CC7.2 | Detection of unauthorized changes | Consistency proofs detect any log modification |

---

## 9. Rules (`AUD-*`)

| Rule | Statement |
|------|-----------|
| `AUD-001` | Every modification to any control-plane artifact must produce a Commit Log entry synchronously before the operation returns success. Commit Log write failure aborts the operation — no silent unaudited changes. |
| `AUD-002` | Audit records are append-only and immutable. No field of a sealed record changes; the retention status is derived at query time (§6.1), not stored. No audit record may be deleted while its retention status is `live` or `policy_governed`. |
| `AUD-003` | Audit records must survive at least as long as any referenced entity is in a non-retired/non-decommissioned state (derived retention status `live`, §6.1). |
| `AUD-004` | A policy decides post-lifecycle retention. Default is `retain_for: P7Y` after all referenced entities reach terminal state. |
| `AUD-005` | The actor field must identify both the immediate actor and the authorized_by human actor chain to the extent traceable. |
| `AUD-006` | Audit records form a Merkle tree (RFC 9162 pattern). Each leaf carries a signature from the producing service and a payload hash linking it to adjacent leaves in the request chain. |
| `AUD-007` | The action field must use a term of the closed action vocabulary (§4). Free text, or a term outside the vocabulary, is invalid and must be rejected at write time. |
| `AUD-008` | Audit Store implementations must support queries by: entity_uuid, actor_uuid, action, timestamp range, tenant_uuid, request_uuid, leaf_index, and derived retention status (§6.1). |
| `AUD-009` | Every commit-log entry must be delivered to the audit store with retry; an entry may only be cleared after both (a) the audit store confirms receipt AND (b) the entry has aged beyond the commit-log retention window. (The delivery/forward process is an implementation concern.) |
| `AUD-010` | Merkle-tree verification (inclusion, consistency, request-chain proofs) must be available as a first-class operation; verification failures trigger immediate security alerts. |
| `AUD-011` | On restart, an implementation must replay all `status: pending_forward` commit-log entries before accepting new operations. |
| `AUD-012` | Signed Tree Heads must be computed at the interval configured by the deployment profile. The STH signing key is held by a **Credential Provider** ([docs/spec/governance/credentials.md](../governance/credentials.md) — a capability-declaring provider selected against the profile's assurance/attestation floor); key values are NEVER stored in implementation stores (CPX-001). The substrate carries only the key reference and signature. |
| `AUD-013` | The Stage 1 timestamp in the Commit Log is the authoritative audit timestamp. Stage 2 enrichment timestamps record when the full audit record became queryable — not when the change occurred. |
| `AUD-014` | Audit granularity level is set by the active profile, which may forbid lowering it; UDLM sets none. |
| `AUD-015` | Inter-stage verification mode is set by the active profile; UDLM sets none. Under `synchronous` verification the pipeline halts if any signature verification fails. |
| `AUD-023` | A refusal is recorded under the `REFUSE` action, not inferred from an `EVALUATE` record whose outcome was negative. The record names the **refusing rule** (`policy_uuid`, `rule_uuid`, or the rule ID for a substrate rule). It names the **enforcement point** that ran it (intent intake, registry validation, estate validation, request validation, modification validation, dispatch, promotion). It names the **problem `type`** the actor received ([`docs/spec/contracts/error-model.md`](error-model.md) §3 — the closed error-code vocabulary). Together these let an operator join what the actor saw to what the substrate decided. A refusal produced with no `REFUSE` record is an unaudited denial. |
| `AUD-024` | A refusal record names **every subject of the crossing it refused**, not only the requesting one. A cross-tenant refusal carries both tenant identities and the attempted target identifier; a boundary-egress refusal carries the source and the declared boundary; a dispatch refusal carries the intended provider. Values that the refusal existed to protect are excluded — the record carries field paths, identifiers, and rule identities, never the protected content (the §8.2 hash-only leaf discipline, applied to the refusal record). |

---

## 10. Verification, capacity, system actors and distributed trees

### 10.1 Integrity Verification Modes

Merkle-tree integrity verification operates at three independent levels:

```yaml
# illustrative: integrity verification settings; no registry schema governs them
integrity_verification:
  continuous_write: true              # always — leaf hashed and inserted on every write (tree append)

  scheduled_sweep:
    enabled: true
    schedule: "0 2 * * *"            # cron; the active profile's value (audit.sweep_schedule)

  on_demand:
    enabled: true                     # always available to platform admin
    max_range: P365D                  # maximum time range per verification run

  on_verification_failure:
    action: alert_security_team
    halt_new_writes: false            # do not halt — alert and investigate
    # Halting writes is itself a security risk; alerting is the correct response
    create_integrity_incident: true
```

Continuous verification is part of tree append (not a separate process). Scheduled sweep catches tampering between writes. On-demand is available for incident investigation, compliance audit, and pre-report verification.

### 10.2 Commit Log Maximum Capacity

The Commit Log has a configurable maximum capacity with a declared overflow policy — different profiles have different trade-offs between availability and audit completeness.

```yaml
# illustrative: commit-log capacity settings; no registry schema governs them
commit_log_capacity:
  max_size: 10Gi                      # configurable; profile-governed
  max_age: P7D                        # records older than 7d escalate regardless
  on_capacity_exceeded: reject_new_ops   # alert_and_continue | reject_new_ops; the active profile's value
  warn_at_percent: 75                 # alert at 75% capacity
  urgent_at_percent: 90              # urgent alert at 90%
```

**Why a profile picks `reject_new_ops`:** Operating without a functional audit trail is a compliance violation in regulated environments. Stopping operations is preferable to operating unaudited — same principle as Commit Log quorum unavailability → abort operation (STO-002).

### 10.3 System-Initiated Audit Records

Audit records for system-initiated changes use the same **nested actor shape as every other
record** (§3, AUD-005): `actor.immediate.type: system_component`, with the component and its trigger in
`action_detail`, and the `authorized_by` chain naming the authorizing policy. The §3 nested model with the single §5.1 vocabulary is canonical.

```yaml
# illustrative: the actor and action_detail of a system-initiated record (audit-record.schema.json)
audit_record:
  action: REHYDRATE
  actor:
    immediate:
      type: system_component          # ONE actor.type enum — §3/§5.1:
                                      # human | service_account | system_component |
                                      # policy | provider | scheduled_job
      uuid: <lifecycle-constraint-enforcer-uuid>
      display_name: "Lifecycle Constraint Enforcer"
    authorized_by:
      uuid: null                      # no specific human — traceable to the policy
      display_name: "Policy <policy-handle>"
      authorization_method: policy_activation   # or system_policy for System Policies
    policy_uuid: <policy-that-triggered>
  action_detail:                      # the component and what triggered it
    component: lifecycle_constraint_enforcer
    trigger: entity_ttl_expired
    entity_uuid: <triggering-entity-uuid>
```

System actor records are full audit records — they appear in all queries and compliance reports. `actor.immediate.type` enables filtering:
- `filter: actor.immediate.type = human` → all human-initiated changes
- `filter: actor.immediate.type IN (system_component, policy, scheduled_job)` → all automated lifecycle operations
- `filter: actor.immediate.type = service_account` → all API/programmatic changes

### 10.4 Distributed Audit Integrity

In distributed control-plane deployments (hub, regional and sovereign instances), each instance maintains its own independent Merkle tree. UDLM fixes the invariant, not the topology: each instance's tree is verifiable on its own, and divergence between instances is detectable and attributable to a signed identity. Mutual signed checkpoints ([time-and-clock](time-and-clock.md) §5, Certificate-Transparency cross-witnessing) meet it; a hub that collects and signs every instance's root is one deployment of that pattern, not a requirement.

```yaml
# illustrative: the per-instance tree model; no registry schema governs it
distributed_audit_trees:
  model: per_instance               # each control-plane instance has its own Merkle tree
  instance_tree:
    tree_id: <instance-uuid>        # tree scoped to this instance
  checkpoint: registry/log-checkpoint.schema.json   # signed root + high-water mark (time-and-clock §5)
```

**Cross-instance queries:** Records from different trees are presented as parallel trees with cross-references via `correlation_id`. Not merged into a single chain — each instance's chain remains independently verifiable. Per-instance verification is always available locally; cross-instance verification checks the signed checkpoints peers hold for each other.

### 10.5 Rules (`AUD-*`)

| Rule | Statement |
|------|-----------|
| `AUD-020` | Merkle-tree integrity verification operates at three levels: continuous (leaf hashed and inserted on every write), scheduled sweep (weekly to every 6 hours per profile), and on-demand (operator-triggered for any time range). Verification failure triggers a security alert and integrity incident. New audit writes continue — halting writes is itself a security risk. |
| `AUD-021` | The Commit Log has configurable maximum capacity with a declared overflow policy, `alert_and_continue` or `reject_new_ops`, which the active profile sets. Backpressure alerts fire at 75% and 90% capacity. Records older than P7D trigger escalation regardless of capacity. |
| `AUD-016` | Audit records for system-initiated changes use the nested actor shape (AUD-005): actor.immediate.type: system_component, with the control-plane component and its trigger in action_detail, and an authorized_by chain naming the authorizing policy. System actor records are full audit records appearing in all queries and compliance reports. actor.immediate.type (single vocabulary: human, service_account, system_component, policy, provider, scheduled_job) enables filtering between human-, service-account-, and system-initiated changes. |
| `AUD-017` | In distributed control-plane deployments, each instance maintains its own independent Merkle tree scoped to that instance. Each tree MUST be verifiable on its own, and divergence between instances MUST be detectable and attributable to a signed identity (time-and-clock §5). The topology that meets this is the implementation's. Cross-instance audit queries present parallel chains with cross-references via correlation_id. |

## 11. Audit vs Observability — The Definitive Distinction

Audit and Observability are separate components with separate storage contracts, separate consumers, and opposite fundamental trade-offs. They cannot be combined without violating one contract or the other.

### 11.1 Comparison

| Dimension | Audit | Observability |
|-----------|-------|--------------|
| **Purpose** | Immutable record of WHAT HAPPENED and WHO authorized it | Real-time visibility into SYSTEM HEALTH and PERFORMANCE |
| **Primary consumers** | Auditors, compliance, security, legal, regulators | SREs, platform engineers, operators, dashboards |
| **Write rate** | Low — one record per action | Very high — multiple per second per component |
| **Retention** | Very long — P7Y+ (compliance-driven) | Short — days to months (operational) |
| **Mutability** | Never — append-only, Merkle-inserted | Downsampling and aggregation acceptable |
| **Accuracy** | 100% required — no sampling | Statistical sampling acceptable |
| **Compliance grade** | Required | Not required |
| **Cost per event** | High — leaf hashing, tree insertion, signing | Low — time series append |
| **Failure behavior** | Missing audit = compliance violation | Missing observability = operational inconvenience |
| **Query model** | Point-in-time, actor-based, compliance reports | Time-series, rate queries, anomaly detection |
| **Data model** | Closed action vocabulary (§4), structured | Open schema — any component emits any metric |
| **Storage type** | Audit Store (specialized sub-type) | Time-series database (Prometheus, InfluxDB) |

### 11.2 The Relationship

Observability data MAY reference audit record UUIDs for correlation — a spike in error rate can link to audit records from that time window. But they live in separate stores with separate contracts.

- **Audit** answers: "What happened and who authorized it?"
- **Observability** answers: "Is the system healthy and how is it performing?"

These are different questions requiring different storage architectures.

### 11.3 Rules (`AUD-*`)

| Rule | Statement |
|------|-----------|
| `AUD-022` | Audit and Observability are separate components with separate storage contracts, consumers, and failure behaviors. Audit is compliance-grade, append-only, Merkle-treed (RFC 9162 — per-instance trees, signed tree heads), long-retention. Observability is operational, time-series, high-throughput, short-retention. They serve different consumers and cannot be combined without violating one contract or the other. Observability data may reference audit record UUIDs for correlation but is stored separately. |

---

## 13. Related Concepts

- **[audit-provenance-observability.md](audit-provenance-observability.md)** — three distinct concerns; this document covers the audit concern in full
- **Field-Level Provenance** — data lineage embedded in every payload; separate from audit records
- **[data-store-contracts.md](data-store-contracts.md)** — Audit Store contract: append-only, commit-log delivery, RFC 9162 Merkle tree (signed tree heads), retention tracking
- **[universal-groups.md](../foundations/universal-groups.md)** — all group changes produce audit records per this model
- **[policy-contract.md](policy-contract.md)** — policy activation, shadow evaluation, and external evaluation queries all produce audit records

---

*Part of the UDLM specification. For contributions see [CONTRIBUTING.md](../../../CONTRIBUTING.md).*
