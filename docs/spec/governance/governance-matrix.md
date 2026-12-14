# UDLM — Unified Governance Matrix

**Background — read first** (skip if you have it):
[foundations.md](../foundations/foundations.md) — the triad; the matrix is Policy's boundary
face · [accreditation-and-authorization-matrix.md](accreditation-and-authorization-matrix.md)
— accreditation status and data classification, the two inputs every evaluation consumes ·
[provider-contract.md](../contracts/provider-contract.md) §4 — the boundary crossings where
the matrix is evaluated, every time, no bypass.

---

## 1. Purpose

The Unified Governance Matrix is the **single, declarative, multi-dimensional control surface** that governs every cross-boundary interaction in a UDLM-conformant implementation. It answers one question at every interaction point:

> **Given this subject, this data, this target, and this context — is this interaction permitted, and under what conditions?**

The Governance Matrix unifies what could otherwise be several overlapping control mechanisms (data/capability authorization matrix, sovereignty constraints in federation tunnels, profile-governed data boundaries) into a single substrate model with a single evaluation pattern and a single enforcement contract.

The accreditation model and data classification model from [Accreditation and Authorization Matrix](accreditation-and-authorization-matrix.md) are inputs to this evaluation.

**Key substrate properties of the Governance Matrix:**

- **Single enforcement point** — every interaction boundary evaluates the same matrix. Parallel enforcement paths are forbidden by the substrate.
- **Fine-grained to broad** — rules can target a single field path on a specific entity, or broadly govern all data of a given classification. Both are first-class.
- **Profile-bound rules** — a profile carries the matrix rules its posture needs, and they are operative as soon as it is active. UDLM ships none (row 140: UDLM ships the profile mechanism, not the postures).
- **Hard and soft enforcement** — hard rules cannot be relaxed by any downstream rule. Soft rules establish defaults that can be tightened but never relaxed.
- **Audited always** — every evaluation produces an audit record regardless of outcome.

---

## 1b. Governance Matrix and the Scoring Model

The Governance Matrix is **always boolean**. This is not a design limitation — it is an explicit substrate decision.

Governance Matrix decisions (ALLOW, DENY, ALLOW_WITH_CONDITIONS, STRIP_FIELD, REDACT, AUDIT_ONLY) govern whether data may cross a boundary. These are regulatory and legal facts — PHI either crosses a compliant boundary or it doesn't. "Mostly compliant" is not a legal defense. No Governance Matrix Rule may declare `scoring_weight` or `enforcement_class`.

**The Governance Matrix MUST fire before any scoring evaluation.** If a Governance Matrix Rule produces DENY, the request is halted and no risk score is calculated. Scoring only runs for requests that have already passed all Governance Matrix checks.

This substrate constraint ensures that scoring cannot be used to route around data sovereignty or regulatory boundaries.

---

## 2. The Four Matrix Axes (Substrate Contract)

Every governance matrix rule is expressed over four axes. The axes, their facts and the value vocabularies below are normative — the names and values are part of the wire contract. How a rule compares a fact to a value is the engine's, written in `match.rule` (policy-contract §2.5), so the blocks below carry no comparison keys. A rule fires when its comparison over the declared facts holds.

### 2.1 Axis 1 — Subject (Who)

The subject is the entity initiating or involved in the interaction.

```yaml
# illustrative: the facts of the subject axis, not schema-checked
subject:
  type: <subject_type>
  # Subject types (closed substrate vocabulary):
  # actor                — human or service account making a request
  # service_provider     — Service Provider sending/receiving data
  # peer_implementation     — federated peer implementation
  # external_policy_evaluation — External Policy Evaluator receiving payload data
  # data_store           — data store receiving/returning state data
  # notification_service — notification service receiving notification envelopes
  # information_provider — Information Provider returning external data
  # system               — internal control-plane component

  identity:
    provider_uuid: <uuid>              # specific provider instance
    peer_uuid: <uuid>                  # specific federated peer
    trust_posture: <verified|vouched|provisional>  # for peer subjects
    accreditation_level: <type>        # accreditation type the subject holds
    actor_role: <role>                 # for actor subjects

  tenant:
    uuid: <uuid>                       # specific Tenant
    relation: any_tenant | cross_tenant | system_tenant
```

### 2.2 Axis 2 — Data (What)

The data axis declares what is being accessed, sent, or operated on. This is where field-level granularity lives.

```yaml
# illustrative: the facts of a rule's data axis, not schema-checked
data:
  # Broad controls — classification level; the levels are ordered, from public and internal up
  # to restricted, phi, pci, sovereign and classified, so an engine can compare on the order
  classification: <level>

  # Resource-type scoping
  resource_type: <fqn> | <category>

  # Fine-grained controls — specific field paths
  field_paths:
    mode: allowlist | blocklist | any
    # allowlist: only these fields are permitted to cross the boundary
    # blocklist: these fields are explicitly prohibited
    # any: no field-level restriction (default)
    paths:
      - "fields.patient_id"
      - "fields.diagnosis_code"
      - "fields.treatment_plan"
    # Supports wildcards: "fields.phi_*" matches all fields prefixed phi_

  # The ACTION being exercised against the target
  action: <action>
    # Governed vocabulary: registry/taxonomies/action.yaml — the SAME terms the audit record
    # writes, so a permit and its audit entry are comparable without a translation table.
    # Standard set includes: read | write | store | replicate | export | notify |
    #                        execute | discover | query | federate | create | modify | delete | …
    # Extensible under that root; an estate's term enters `proposed` and is promoted by the same
    # curation ladder a standard term used.
```

> **`action`, not `capability`** (maintainer ruling 2026-08-11). Three different things share one
> word, and the matrix keeps them apart:
>
> | | is | lives in |
> |---|---|---|
> | **capability** | what a PROVIDER can do — `realize_resources`, `serve_data` | `taxonomies/provider-capability.yaml` |
> | **thing** | what it offers — `Machine.VM`, `Volume` | the class system |
> | **action** | what may be DONE to that thing — `read`, `replicate` | `taxonomies/action.yaml` |
>
> `read` is not something a provider is *capable of*; it is something an actor *does to* a
> resource. One vocabulary serves both the matrix and the audit record, so *"was this action
> authorized?"* is answered by matching a permit against a record.
>
> UDLM carries the vocabulary and the format. **A policy and the implementation decide whether a
> given actor may perform a given action** — the matrix declares the axes a decision is made over,
> never the decision.

### 2.3 Axis 3 — Target (Where)

The target is where the data is going — provider, peer implementation, storage, notification endpoint.

```yaml
# illustrative: the facts of the target axis, not schema-checked
target:
  type: <target_type>
  # service_provider | peer_implementation | data_store | notification_service |
  # information_provider | external_policy_evaluation | external_endpoint

  # Identity
  provider_uuid: <uuid>
  peer_uuid: <uuid>

  # Sovereignty
  sovereignty_zone: <zone_id>
  jurisdiction: [<country_codes>]        # ISO 3166 codes the target sits under

  # Trust and accreditation
  trust_posture: <posture>               # ordered: provisional < vouched < verified
  accreditation_held: [<framework>]      # the accreditations the target holds
  accreditation_type: <accreditation_type>   # the trust level of the strongest one held
```

### 2.4 Axis 4 — Context (Under What Conditions)

Context captures the operational conditions at the time of the interaction.

```yaml
# illustrative: the facts of the context axis, not schema-checked
context:
  # Active deployment governance
  profile:
    deployment_posture: <posture>
    compliance_domains: [<domain>]

  # Security posture
  zero_trust_posture: <level>            # ordered: none < boundary < full < hardware_attested
  tls_mutual: <required|present|absent>
  hardware_attestation: <required|present|absent>

  # Interaction characteristics
  federated: <true|false>
  cross_jurisdiction: <true|false>
  cross_tenant: <true|false>

  # Time-based conditions
  time_of_day: <range>                   # for regulated maintenance windows
  request_age_max: <ISO 8601 duration>   # reject stale requests
```

---

## 3. Rule Structure (Wire Contract)

### 3.1 The Governance Matrix Rule

```yaml
# illustrative: shape of the record, not schema-checked
governance_matrix_rule:
  # Identity, version and status (layering-and-versioning §4b)
  uuid: <uuid>
  handle: "system/matrix/phi-federation-boundary"
  version: "1.0.0"
  status: active                       # proposed | active | deprecated | retired (policy-contract §6)

  description: "PHI must not cross to federated peers without HIPAA accreditation"
  rationale: "HIPAA 45 CFR 164.502 — minimum necessary standard for PHI disclosure"

  # Match conditions (all declared axes must match for rule to fire)
  match:
    subject: { ... }
    data: { ... }
    target: { ... }
    context: { ... }

  # Decision
  decision: ALLOW | DENY | ALLOW_WITH_CONDITIONS | STRIP_FIELD | REDACT | AUDIT_ONLY

  # Obligations that must hold for ALLOW_WITH_CONDITIONS. Declarative requirements, not
  # comparisons: each names a REQUIRED STATE, and the subsumption rule in
  # accreditation-and-authorization-matrix.md §3.8 says how a broader holding satisfies a narrower
  # requirement. The decision shape is UDLM's (policy-contract §5); the comparison language is not
  # (policy-contract §2.5).
  requires:
    target.trust_posture: verified
    context.tls_mutual: required
    target.accreditation_held: [hipaa]

  # Field permission model (for ALLOW and ALLOW_WITH_CONDITIONS)
  field_permissions:
    mode: allowlist | blocklist | passthrough
    paths: [<field_path_list>]
    on_blocked_field: STRIP_FIELD | DENY_REQUEST | REDACT
    # STRIP_FIELD: remove field and proceed (if field is optional)
    # DENY_REQUEST: block entire interaction (if field is required)
    # REDACT: replace field value with <REDACTED> in payload
```

The rule holds logic. The values one deployment gives it are a policy configuration's (`POL-011`:
a policy holds logic and no deployment's values). A profile turns the configuration on or off
(`POL-014`), so the rule does not list its profiles.

```yaml
# illustrative: shape of the record, not schema-checked (policy-configuration.schema.json)
policy_configuration:
  # The one rule these values are for, pinned to a version (policy-contract §9)
  configures: "system/matrix/phi-federation-boundary@1.0.0"
  domain: system | platform | tenant | resource_type | entity

  # Enforcement level
  enforcement: hard | soft
  # hard: DENY only; cannot be relaxed by any downstream rule, ever
  # soft: a rule at the same or a more specific domain can tighten it further

  # Audit and notification
  audit_on: [ALLOW, DENY, STRIP_FIELD, REDACT]
  notification_on: [DENY]
  notification_urgency: low | medium | high | critical

  # Metadata
  compliance_basis: "HIPAA 45 CFR 164.502"                 # regulatory basis
  review_required_before: "2027-01-01"                     # when rule should be reviewed
```

### 3.2 Decision Vocabulary (Closed Substrate)

| Decision | Meaning | Field behavior |
|----------|---------|----------------|
| `ALLOW` | Interaction permitted unconditionally (within field_permissions) | Fields per field_permissions |
| `ALLOW_WITH_CONDITIONS` | Permitted only if every `requires` entry holds; DENY if one does not | Fields per field_permissions |
| `DENY` | Interaction blocked; interaction does not proceed | N/A — entire interaction stopped |
| `STRIP_FIELD` | Specific fields are removed from the payload; interaction proceeds with remaining fields | Named fields stripped |
| `REDACT` | Specific field values replaced with `<REDACTED>`; field presence is preserved | Named fields redacted |
| `AUDIT_ONLY` | Interaction proceeds but is flagged in the audit trail; no blocking | All fields pass |

### 3.3 Hard vs Soft Enforcement (Substrate Distinction)

**Hard enforcement (`enforcement: hard`):**
- The rule decision cannot be relaxed by any rule at any domain (`GMX-002`)
- A hard DENY is absolute — no Tenant-level, entity-level, or operator override can permit the interaction
- Hard rules are reserved for: sovereign/classified data classification boundaries, regulatory hard requirements (HIPAA BAA requirement for PHI), and explicit security policies
- `enforcement: hard` is meaningful only on DENY. An ALLOW is always soft: a more specific rule may tighten it, and any hard DENY overrides it

**Soft enforcement (`enforcement: soft`):**
- The rule establishes a default that can be tightened by more-specific downstream rules
- A soft ALLOW can be restricted to DENY or STRIP_FIELD by a more-specific rule
- A soft DENY cannot be relaxed to ALLOW by a downstream rule (DENY always wins at the same level)
- Most profile-level defaults are soft — they set sensible baselines that Tenants can restrict further

`enforcement` is not the `strength` of a dependency (service-dependencies §4). A soft dependency never
holds or fails its dependent. A soft rule still decides: soft means only that a more specific rule may
tighten it.

---

## 4. Evaluation Contract (Substrate Required)

A conformant implementation MUST evaluate matching rules and produce a single terminal decision according to the following substrate-required precedence:

1. **Collect** all active governance matrix rules whose `match` axes are satisfied by the interaction.
2. **Evaluate hard rules first.** Any hard DENY that matches produces an immediate terminal DENY; no further evaluation is required.
3. **Evaluate soft rules by domain precedence.** Sort matching soft rules: `entity > resource_type > tenant > platform > system`. At each precedence level, the most restrictive decision wins (`DENY > STRIP_FIELD > REDACT > ALLOW_WITH_CONDITIONS > AUDIT_ONLY > ALLOW`).
4. **Evaluate `requires` for `ALLOW_WITH_CONDITIONS`.** If any `requires` entry does not hold, the decision MUST be downgraded to DENY.
5. **Apply field permissions.** For surviving ALLOW / ALLOW_WITH_CONDITIONS decisions: enforce the rule's `field_permissions` (allowlist, blocklist, or passthrough). A stripped REQUIRED field MUST escalate to DENY_REQUEST.
6. **Produce an audit record.** Record interaction_uuid, all matching rules, terminal decision, fields stripped/redacted, and the rule that governed the decision. Notification fires for decisions listed in the rule's `notification_on`.
7. **Enforce the decision.** ALLOW / ALLOW_WITH_CONDITIONS: interaction proceeds with permitted fields. DENY: interaction blocked with 403 and `governance_matrix_rule_uuid`. STRIP_FIELD / REDACT: interaction proceeds with modified payload. AUDIT_ONLY: interaction proceeds with flagged audit record.

The specific algorithm by which an implementation performs collection, sorting, and caching is an implementation choice; the precedence and decision-monotonicity above are the substrate contract.

---

## 5. Sovereignty Zones (Substrate Artifact Contract)

Sovereignty zones are first-class artifacts that define geopolitical and regulatory boundaries. They are an input to the governance matrix — rules reference zones, not raw country codes. The artifact shape is normative:

```yaml
# illustrative: shape of the record, not schema-checked
sovereignty_zone:
  uuid: <uuid>
  handle: "zones/eu-west-sovereign"
  version: "1.0.0"
  status: active
  tier: system | platform

  display_name: "EU Western Europe Sovereign Zone"
  description: "GDPR-covered EU member states with NIS2 alignment"

  jurisdictions: [DE, FR, NL, BE, AT, LU]
  excluded_jurisdictions: []             # explicit exclusions within the zone

  data_residency_guarantee: EU           # GDPR Article 44 transfer basis
  regulatory_frameworks: [GDPR, NIS2, eIDAS]

  cross_zone_permitted: false            # data does not leave this zone by default
  inter_zone_agreements:                 # zones this zone has data transfer agreements with
    - zone_id: eu-north-sovereign
      agreement_basis: "EU adequacy decision"
      permitted_classifications: [public, internal, confidential]

  # What accreditation providers must hold to operate in this zone
  required_provider_accreditation: gdpr_adequacy | third_party
  required_provider_accreditation_minimum_type: third_party
```

Zone instances and their inter-zone agreements are implementation/organization data — but the artifact contract above is normative.

---

## 6. Field-Level Controls — Substrate Model

### 6.1 Field Path Syntax (Substrate-Normative)

Field paths use dot-notation to address specific fields within a payload:

```
fields.<field_name>                      # top-level field
fields.<field_name>.<subfield>           # nested field
fields.phi_*                             # wildcard: all fields matching prefix
fields.*                                 # all fields
metadata.<field_name>                    # metadata fields
provenance.<field_name>                  # provenance fields (rarely restricted)
```

### 6.2 Broad to Fine-Grained Rule Examples

**Broadest — classification-level block:**
```yaml
# illustrative: a rule's match and decision; the rule body is the engine's (policy-contract §2.5)
# Block ALL phi fields from crossing to non-HIPAA peers
match:
  facts: [data.classification, target.type, target.accreditation_held]
  rule: <engine expression: classification is phi, the target is a peer implementation, and it does not hold hipaa>
decision: DENY
enforcement: hard
```

**Mid-level — resource type + classification:**
```yaml
# illustrative: a rule's match and decision; the rule body is the engine's (policy-contract §2.5)
# For VM resources: restricted fields to EU zones only
match:
  facts: [data.classification, data.resource_type, target.sovereignty_zone]
  rule: <engine expression: classification is restricted, the type is Machine.VM, and the zone is outside eu-west-sovereign and eu-north-sovereign>
decision: STRIP_FIELD
field_permissions:
  mode: blocklist
  paths: ["fields.security_group_ids", "fields.network_interface_ids"]
  on_blocked_field: STRIP_FIELD
```

**Fine-grained — specific fields:**
```yaml
# illustrative: a rule's match and decision; the rule body is the engine's (policy-contract §2.5)
# Allow federated phi-accredited peers to receive limited PHI fields only
match:
  facts: [data.classification, target.type, target.accreditation_held, target.trust_posture]
  rule: <engine expression: classification is phi, the target is a verified peer implementation, and it holds hipaa>
decision: ALLOW_WITH_CONDITIONS
requires:
  context.tls_mutual: required
  context.zero_trust_posture: full
field_permissions:
  mode: allowlist
  paths:
    - "fields.resource_type"
    - "fields.lifecycle_state"
    - "fields.provider_entity_id"
    # PHI-containing fields explicitly NOT in allowlist:
    # fields.patient_id, fields.diagnosis_code, fields.treatment_plan
    # are stripped automatically
  on_blocked_field: STRIP_FIELD
```

**Most specific — entity-level rule:**
```yaml
# illustrative: a rule's match and decision; the rule body is the engine's (policy-contract §2.5)
# Provider A: explicit PHI block regardless of accreditation
match:
  facts: [target.provider_uuid, data.classification]
  rule: <engine expression: the target is provider A and classification is phi>
decision: DENY
enforcement: hard
reason: "Provider A has unresolved data handling concerns — PHI explicitly prohibited"
```

### 6.3 Field-Level Redaction vs Stripping (Substrate Semantics)

| Operation | Effect on payload | Use case |
|-----------|------------------|----------|
| `STRIP_FIELD` | Field entirely removed from payload | Field is optional; receiver has no need to know it exists |
| `REDACT` | Field present with value `<REDACTED>` | Receiver needs to know field exists but not its value (e.g., audit evidence that a field was present) |
| `DENY_REQUEST` | Entire interaction blocked | Field is required for the operation to make sense; stripping would produce invalid state |

### 6.4 Reduction is disclosed, and one scope governs both directions

Field-level control was specified above from the sender's side: what leaves the boundary. Two
consequences on the *receiver's* side decide whether the control is safe, and both have to be
stated, because a reader who applies §6.3 literally builds a system that silently corrupts data.

**A reduced payload says so.** `STRIP_FIELD` removes a field without a trace, which is correct
when the receiver is a foreign peer that must not learn the field exists. It is dangerous when
the receiver is the resource's own administrator reading a projection of state they will later
write back. Absence reads as ground truth, and a reconciler that round-trips a silently shrunk
projection proposes the missing fields as deletions. The industry name for this is a lossy
round-trip, and every configuration system that has met it has landed on the same answer —
distinguish "absent" from "withheld". So a projection served to an in-boundary consumer
carries a **reduction disclosure**: a response-level statement that policy reduced this payload,
and how many fields it touched. The disclosure is deliberately shallow — a count and the
governing rule, never the list of withheld field paths, because enumerating what is protected
is itself the disclosure the reduction prevented. `REDACT`'s in-band `<REDACTED>` sentinel
remains available where the receiver may know a specific field exists; the disclosure is the
mechanism for the case where it may not. The rule is `GMX-012`. On a served entity view the disclosure is the
`reduction` element (`fields_withheld`, `governing_rule`), `entity-view.schema.json`.

**A field an actor cannot read, that actor cannot write.** Read reduction and write control
are the same authorization question asked in two directions, and answering them from two
different mechanisms is how a masked field gets overwritten by the actor it was masked from.
One scope decides both: a field excluded from an actor's read scope is refused on write from
that actor, whether the write sets the field or clears it by omitting it from a round-tripped
projection. Without this, the only thing standing between a masked field and its erasure is a
hand-authored field lock (`docs/spec/contracts/policy-contract.md` §10 — `field_locks` with
`lock_type: immutable | constrained`), which is to say: whether someone remembered. The rule is
`GMX-013`.

---

## 7. Rules

| Rule | Statement |
|------|-----------|
| `GMX-001` | The Governance Matrix is the single enforcement point for all cross-boundary data and capability decisions. Parallel enforcement mechanisms (standalone sovereignty checks, standalone accreditation checks) are inputs to the matrix — not independent enforcement paths. |
| `GMX-002` | Hard rules cannot be relaxed by any downstream rule at any domain level. Hard DENY is absolute. |
| `GMX-003` | Soft rules establish defaults that can only be tightened by downstream rules. Soft DENY cannot be relaxed to ALLOW by a more-specific rule. |
| `GMX-004` | Sovereign and classified data classifications carry hard DENY rules for all federation and external provider interactions in every profile. This is the one rule that cannot be changed by any configuration. |
| `GMX-005` | Every governance matrix evaluation produces an audit record regardless of outcome. |
| `GMX-006` | Field-level stripping (STRIP_FIELD) is always audited with the field path and the `rule_uuid` that governed the stripping. |
| `GMX-007` | Matrix rules a profile carries are soft unless explicitly marked hard. Tenant and resource-type rules can tighten a profile's rules but cannot relax hard rules. |
| `GMX-008` | Compliance domain matrix rules are automatically added to the active rule set when the compliance domain is active. They compose with profile rules — they do not replace them. |
| `GMX-009` | The Governance Matrix is evaluated before provider dispatch, before federation tunnel data transmission, before notification delivery, and before any cross-boundary capability invocation. |
| `GMX-010` | A STRIP_FIELD decision that removes a required field escalates to DENY_REQUEST automatically. Optional fields may be stripped without blocking the interaction. |
| `GMX-011` | A refusal to cross a sovereignty boundary is emitted as `policy.sovereignty_egress_denied` and names the **declared boundary** and the **refusing rule** (`governance_matrix_rule_uuid`), so the requester can seek an in-boundary alternative. The decision is taken on the structural surface — the target authority carried in the reference — without dereferencing the protected data. Policy in its information-flow role matches the unresolved pointer (ADR-041), so sovereignty is enforced on the address, never by first reading what it points at. The refusal payload names no protected field and carries no protected value: a refusal is itself a boundary crossing and passes the same egress guard as any other payload ([`docs/spec/contracts/error-model.md`](../contracts/error-model.md) §8a). Timing is `GMX-009`'s — before dispatch, before transmission, before serialization — because a refusal issued after the crossing is a disclosure that cannot be withdrawn. **The datum exists: it is the URF authority axis.** A reference is a URF (`identifier-scheme.md` §9), and `//authority/` is one of its five axes — elided when the target is local, present when it is a peer's. So the authority this rule decides on is carried by the reference itself and is readable without dereferencing anything, which is exactly the structural surface the rule requires. |
| `GMX-012` | A payload reduced by a field-level decision is served with a **reduction disclosure**: the response states that policy reduced it and how many fields were affected, and names the governing rule. The disclosure MUST NOT enumerate the withheld field paths or values. Absence of the disclosure asserts a complete payload, so a consumer may treat an undisclosed absence as ground truth — which is why serving a reduced payload without it is a contract violation, not a cosmetic omission. The serve is auditable through the evaluation that reduced it: the field-level decision is recorded (`EVALUATE`, naming the governing rule and the affected-field count, joined by `request_id` to the served response). A reduced payload with no such record is an unaudited disclosure-shape, the read-side twin of `AUD-023`'s unaudited denial (§6.4). |
| `GMX-013` | One scope governs both directions: a field excluded from an actor's **read** scope is refused on **write** from that actor, emitted as `policy.field_scope_violation` naming the field path and the excluding scope. This holds for a write that sets the field and for a write that would clear it by omitting it from a round-tripped reduced projection — an omitted field an actor may not read is never merged as a deletion. The refusal names the field path and the scope; it carries neither the submitted value nor the masked one. |

---

*UDLM substrate document. Implementation-specific evaluation algorithm internals, hard/soft enforcement execution mechanics, sovereignty zone management runtime, profile-governed policy bundles and the registration-time evaluation pipeline, and policy caching/invalidation live in the consuming implementation's documentation.*
