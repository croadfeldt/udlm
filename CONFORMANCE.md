# UDLM — Conformance Specification

**Release candidate** — `udlm/1.0-rc1` (register row 163); the wire-compat promise binds to a part once it is stable (`registry/stability.yaml`), and binds at `udlm/1.0` for the framework.
**Established:** 2026-05-26
**Maps to:** DATA (umbrella)

> Defines what an implementation MUST implement to be **udlm-conformant**. A
> conformant implementation is wire-compatible with any other conformant
> implementation of the same major udlm version — its data can be read, its
> events can be parsed, its contracts can be honored by peers without
> per-implementation adapters. This document is the conformance surface that
> an independent verifier tests against.

---

## 1. Conformance commitment and document purpose

### 1.1 The conformance commitment

A peer implementation that claims udlm conformance commits to:

- Producing data, events, and errors that any other conformant peer can
  deserialize and act on.
- Honoring the interface specifications in `docs/spec/` — contracts, lifecycle,
  governance, foundations (UDLM reserves the word
  *[contract](GLOSSARY.md)* for exactly these specs).
- Publishing schemas, capabilities, and a conformance declaration via the
  [schema-sharing protocol](docs/spec/contracts/schema-sharing.md) (the schema bundle at
  `/.well-known/udlm/schema-bundle`, consolidated in §6) so peers can discover
  compatibility.
- Maintaining versioning discipline so peers can negotiate.

### 1.2 Purpose of this document

This document defines the conformance surface in one place. Each individual
contract doc carries its own validation rules; CONFORMANCE.md consolidates them
and adds the meta-rules (declaration format, versioning, certification).

> **Transport binding.** The conformance and schema surfaces defined here — the
> conformance declaration, the schema bundle, and the error/event envelopes —
> are **transport-agnostic**. **HTTP is the normative v1 binding**: the
> `/.well-known/udlm/...` paths and the §3.2 status mapping are the HTTP binding
> of these surfaces, not a requirement that HTTP be the only transport. Other
> bindings MAY be defined in later versions; the HTTP-specific rules (well-known
> paths, status mapping, `Retry-After` header) apply only to peers using the
> HTTP binding.

---

## 2. What conformance certifies

Conformance certifies **wire-level interoperability** within a major udlm
version. Specifically, a conformant implementation:

| Certifies | Does NOT certify |
|---|---|
| Wire-compatible data exchange with peers | Implementation portability across implementations |
| Schema-compatible extensions via schema-sharing | Internal storage, APIs, or runtime mechanics |
| Closed-vocabulary errors and codes on interop surfaces | Operational performance, scale, or reliability |
| Conformant identifier, timestamp, and event formats | Specific deployment topology |
| Honoring the lifecycle state machine | UX, ergonomics, or operator tooling |

Two conformant implementations with disjoint runtime implementations can federate
and exchange data; they cannot necessarily swap controllers or share storage.

Requiring a document in [§5](#5-required-contracts) — including
`docs/spec/principles/design-priorities.md` and
`docs/spec/principles/data-contracts.md` — means requiring its **data
contracts** (append-only, versioning, tamper-evidence, tenant isolation, the
four design principles as constraints), **not** certifying storage technology,
internal APIs, or runtime mechanics. Contracts are certified; mechanics are not.

---

## 3. Conformance levels

### 3.1 Full Conformance

Implements every required contract listed in [§5](#5-required-contracts).
Publishes a conformance declaration with `level: "full"` and no exclusions.

### 3.2 Declared Partial Conformance

Implements a documented subset of required contracts. The implementation MUST:

- Publish a conformance declaration with `level: "partial"`.
- Enumerate excluded contracts in the `exclusions` field.
- Reject operations on excluded features with `conformance.feature_not_implemented`
  (see [§7](#7-new-error-code-added-by-this-contract)).
- NOT silently fail or partially implement an excluded contract.

A peer interacting with a partially-conformant implementation MUST check the
conformance declaration before depending on an excluded feature.

### 3.3 Conformance with Extensions

Implements full conformance AND publishes extensions (custom resource types,
custom event types, custom credential types, etc.) via the schema-sharing
protocol. Extensions MUST:

- Be published in the implementation's schema bundle.
- Use only allowed extension points (e.g., custom resource types within the
  resource type registry, not redefinitions of core types).
- Not break existing contracts.

Full Conformance and Conformance with Extensions are not separate levels in
the declaration; the latter is signaled by the presence of `extensions` in
the schema bundle.

---

## 4. Conformance declaration

Every conformant implementation MUST publish a conformance declaration. Over the
HTTP binding (the normative v1 binding — see the transport-binding note in §1)
it is served at:

```
GET /.well-known/udlm/conformance
```

### 4.1 Declaration schema

**The schema is [`registry/conformance-declaration.schema.json`](registry/conformance-declaration.schema.json)** — that is what `WIR-035` requires a declaration to match, and what an implementation validates against. The example below is the worked illustration of it, not the definition.

The schema deliberately leaves three things open, because this section states nothing about them and a schema that guesses becomes the requirement. The **set of interop-surface names**: `consumer_api`, `provider_callbacks`, `federation` and `audit_export` appear only as keys in the example and are defined as a set nowhere. The **`profile` value**: organizations author their own. And **`leap_second_strategy`**: `time-and-clock.md` §8 holds that set open on purpose.

The declaration body (the JSON response served at the endpoint above) has the
following shape:

```json
{
  "implementation": {
    "name": "example-implementation",
    "vendor": "example-org",
    "version": "1.4.2"
  },
  "udlm_version": "1.0.0",
  "profile": "standard",
  "level": "full",
  "exclusions": [],
  "extensions_published": true,
  "schema_bundle_url": "/.well-known/udlm/schema-bundle",
  "interop_surfaces": {
    "consumer_api": { "available": true, "transport": "http", "base_url": "https://example-implementation/api/v1" },
    "provider_callbacks": { "available": true, "transport": "http", "auth": "mtls+credential" },
    "federation": { "available": true, "transport": "http", "auth": "mtls+credential" },
    "audit_export": { "available": true, "transport": "http" }
  },
  "leap_second_strategy": "smear",
  "auth_mechanism_for_schema_endpoints": "credential",
  "conformance_test_suite_version": "1.0.0",
  "self_certified_at": "2026-05-26T14:32:18.456Z",
  "independent_verification": {
    "verifier": "example-verifier",
    "verifier_version": "0.9.45",
    "verification_uuid": "f3b64dda-...",
    "verified_at": "2026-05-26T16:00:00.000Z",
    "report_url": "https://dav.example/reports/f3b64dda"
  }
}
```

### 4.2 Field semantics

| Field | Required | Description |
|---|---|---|
| `implementation` | yes | Self-identification |
| `udlm_version` | yes | udlm semver this implementation conforms to |
| `profile` | yes | The handle of the implementation's active **base profile**, a profile record (`registry/profile.schema.json`). The standard postures are the UDLM Profile Set's (croadfeldt/udlm-profiles), not this repository's (register row 140); an estate may run its own. In v1 a profile is advertised **platform-wide** (one active base profile per deployment); the model is designed to become **group-scopable** later (bound to a tenant/service/domain) — see the profile-scope note in [foundations.md](docs/spec/foundations/foundations.md) and [ADR-007](docs/adr/ADR-007-profile-model.md). Overlays compose on the base profile. |
| `level` | yes | `"full"` or `"partial"` |
| `exclusions` | required if level=partial | List of contract names not implemented |
| `extensions_published` | yes | Whether schema bundle includes extensions |
| `schema_bundle_url` | yes | Where to fetch the schema bundle |
| `interop_surfaces` | yes | Which surfaces are available and how to reach them |
| `leap_second_strategy` | yes | The peer's **declared** leap-second handling, drawn from the named, open set defined in [`time-and-clock.md`](docs/spec/contracts/time-and-clock.md) §8 (e.g. `smear`, `step`). A monotonic clock is **required**; smearing is **recommended**. The peer states its strategy rather than being forced to a single one. |
| `auth_mechanism_for_schema_endpoints` | yes | How peers authenticate to fetch schemas |
| `conformance_test_suite_version` | yes | Which version of the test suite (see §8) was run |
| `self_certified_at` | yes | RFC 3339 UTC; when self-certification was performed |
| `independent_verification` | optional | Present if an independent verifier has validated |

### 4.3 Declaring multiple major versions

An implementation MAY conform to more than one major udlm version concurrently
(see [§9.2](#92-compatibility-windows)). The conformance declaration is a
**single document** that expresses **all** supported majors: its top-level
`declarations` field is a list of per-major declaration objects, each object
carrying the §4.1 shape (`udlm_version`, `profile`, `level`, `exclusions`,
`interop_surfaces`, and the rest). An implementation that supports exactly one major
MAY serve the bare §4.1 object directly.

Whether that single document is served at one `/.well-known/udlm/conformance`
path or split across per-major paths is an **implementation choice at the HTTP
binding** (§1), not part of the data model. The **v1 HTTP binding is one path**:
`GET /.well-known/udlm/conformance` returns the multi-version document.

---

## 5. Required contracts

A Full Conformance implementation MUST implement every contract below. Each
contract is either **required (not excludable)** or **excludable (must
declare)** — a partial-conformance implementation MAY omit an excludable contract
only if it enumerates the exclusion in its declaration (§3.2).

> Resource and entity **types** referenced by these contracts are defined
> canonically in the [registry](registry) — the Resource Type Specifications
> and the meta-schema. The contracts below bind their *behavior*; the registry
> is where the type members live.

### 5.1 Foundations (required — not excludable)

- `docs/spec/foundations/context-and-purpose.md`
- `docs/spec/foundations/data-model-core.md` — the settled core decisions ([D1]-[D9]: edge model, status conditions, derived shape)
- `docs/spec/foundations/foundations.md`
- `docs/spec/foundations/entity-types.md`
- `docs/spec/foundations/four-states.md` — the four-state lifecycle is non-negotiable
- `docs/spec/foundations/layering-and-versioning.md`
- `docs/spec/foundations/ownership-sharing-allocation.md`
- `docs/spec/foundations/service-dependencies.md` — edge requirement, walks and the DEP rules
- `docs/spec/foundations/resource-grouping.md`
- `docs/spec/foundations/entity-type-families.md`

### 5.2 Wire-compatibility contracts (required — not excludable)

These are the contracts that make wire-compatibility work. Excluding any of
them disqualifies the implementation from any conformance level.

- `docs/spec/contracts/identifier-scheme.md`
- `docs/spec/contracts/time-and-clock.md`
- `docs/spec/contracts/error-model.md`
- `docs/spec/contracts/event-catalog.md`
- `docs/spec/contracts/schema-sharing.md`

### 5.3 Operational contracts (required and excludable)

- `docs/spec/contracts/retry-semantics.md`
- `docs/spec/contracts/rate-limit-and-backpressure.md`
- `docs/spec/contracts/provider-contract.md`
- `docs/spec/contracts/policy-contract.md`
- `docs/spec/contracts/data-store-contracts.md`
- `docs/spec/contracts/data-roles.md`
- `docs/spec/contracts/provider-callback-auth.md`
- `docs/spec/contracts/storage-providers.md` — **excludable (must declare)**
- `docs/spec/contracts/information-providers.md` — **excludable (must declare)**
- `docs/spec/contracts/information-providers-advanced.md` — **excludable (must declare)**
- `docs/spec/contracts/cost-metering-linkage.md` — **excludable (must declare)**

### 5.4 Entity and lifecycle contracts (required and excludable)

- `docs/spec/foundations/resource-service-entities.md` — required (not excludable)
- `docs/spec/foundations/class-tiers.md` — required (not excludable)
- `docs/spec/foundations/entity-relationships.md` — required (not excludable)
- `docs/spec/lifecycle/operational-models.md` — required (not excludable)
- `docs/spec/foundations/template-composition-model.md` — **excludable (must declare)**
- `docs/spec/foundations/knowledge-family.md` — **excludable (must declare)**
- `docs/spec/foundations/identity-escrow.md` — **excludable (must declare)**
- `docs/spec/lifecycle/scheduled-requests.md` — **excludable (must declare)**
- `docs/spec/lifecycle/request-dependency-graph.md` — **excludable (must declare)**
- `docs/spec/lifecycle/subscription-lifecycle.md` — **excludable (must declare)**
- `docs/spec/lifecycle/ingestion-model.md` — **excludable (must declare)** (peer may not support brownfield)

### 5.5 Governance contracts (required and excludable)

- `docs/spec/governance/governance-matrix.md` — required (not excludable)
- `docs/spec/governance/auth-providers.md` — required (not excludable; at least one auth mode)
- `docs/spec/governance/credentials.md` — required (not excludable)
- `docs/spec/governance/authority-tier-model.md` — required (not excludable)
- `docs/spec/governance/accreditation-and-authorization-matrix.md` — required (not excludable)
- `docs/spec/governance/registry-governance.md` — **excludable (must declare)** (peer may not host a registry)
- `docs/spec/governance/federated-contribution-model.md` — **excludable (must declare)** (peer may not accept federation contributions)

### 5.6 Observability (required — not excludable)

- `docs/spec/contracts/audit-provenance-observability.md` — required (not excludable)
- `docs/spec/contracts/universal-audit.md` — required (not excludable)
- `docs/spec/foundations/universal-groups.md` — required (not excludable)

### 5.7 Topology and design principles

- `docs/spec/foundations/location-topology-layers.md` — required (the layered-topology contract; specific hierarchies are implementation choice)
- `docs/spec/principles/design-priorities.md` — required (the four principles as contracts)
- `docs/spec/principles/data-contracts.md` — required (the data-contract principle; persistence required, technology is implementation choice)

### 5.8 Reference

- `registry/standards-catalog.md` — required as the normative external-standards basis

### 5.9 Not conformance-bearing

These pages bind no implementation: `docs/spec/foundations/examples.md`,
`docs/spec/foundations/layering-and-versioning-annex.md`, `docs/spec/governance/graduation.md`, and the
`docs/spec/principles/` pages not listed in §5.7 (`README.md`, `adopted-standards.md`, `core-tenets.md`,
`cross-cutting-requirements.md`, `naming-charter.md`, `portable-values.md`).

---

## 6. Wire-compatibility checklist

Consolidated MUSTs from all wire-compat contract docs. A conformant implementation
MUST satisfy every item.

**Sub-numbers.** A `WIR-012.1`-style id is a requirement that ELABORATES its parent rather than
standing alone — the reciprocal of an obligation, or the precise form of a general one. It is a
requirement in its own right and is cited like any other; grouping it under its parent keeps the
count of top-level ids near the count of *concerns*, rather than inflating it with detail.

**Where these come from.** This section consolidates the MUSTs of the contract documents it links.
Where a source document carries its own conformance list, that list is authoritative and this one
must not be shorter than it. `error-model.md` §9 is the worked case: it states nine conformance
checks, and the Errors table below carries every one of them (`tests/check_conformance_consolidation.py`).

**Who can test each item.** Every row says what kind of thing has to be exercised to check it, because
the answer decides where the test can live at all:

- **artifact** — checkable against something in this repository. 8 of the 40 top-level ids. These are the only ones the
  corpus in `registry/examples/` can ever cover, and `WIR-001`/`WIR-002` already have cases there.
- **wire** — checkable against a message an implementation emits: an error envelope, an event, a
  rate-limit response. Needs a peer to talk to, not a live estate.
- **runtime** — checkable only against a running implementation over time: clock skew, retry budgets,
  backoff, endpoints answering at a well-known path.

**The consequence is worth stating plainly: 32 of the 40 top-level requirements cannot be tested from
inside this repository.** No amount of corpus work reaches them. They are what §8's suite exists for, and why
that suite has to be an artifact a third party runs against their own implementation rather than more
gates here.


### Identifiers ([`identifier-scheme.md`](docs/spec/contracts/identifier-scheme.md))

| Rule | Tested by | Requirement |
|---|---|---|
| `WIR-001` | artifact | UUIDs use RFC 9562 canonical form (lowercase hyphenated) |
| `WIR-002` | artifact | UUIDv4 for identity; UUIDv7 ONLY for declared time-ordered fields; v1/v3/v5/v6/v8 REJECTED at ingest (version nibble + variant bits checked) |
| `WIR-003` | artifact | Handles match `[a-z0-9][a-z0-9-]{0,61}[a-z0-9]` with namespace pattern |
| `WIR-004` | artifact | A reference is a URF (`[//authority/]path[@pin]`) resolving to exactly one target; authored by handle, resolved to the uuid form — never resolved by name alone, and more than one match is refused as `ambiguous` rather than silently narrowed |
| `WIR-005` | artifact | Identifier reassignment is rejected; uuids are never reused after decommission |
| `WIR-006` | runtime | Handle changes are audited |

### Time ([`time-and-clock.md`](docs/spec/contracts/time-and-clock.md))

| Rule | Tested by | Requirement |
|---|---|---|
| `WIR-007` | artifact | All wire timestamps are RFC 3339 instants normalized to UTC with a `Z` suffix, seconds precision minimum; sub-second precision is permitted, and the producing clock is attributed via the nearest `time_source` |
| `WIR-008` | runtime | A `max_divergence` bound is **in effect and declared** — the profile adopts one by reference (`time-and-clock.md` §6), and an implementation MAY declare its own — and the implementation enforces the bound it declared: provider-supplied artifacts beyond it are rejected with `validation.timestamp_skew_exceeded`, peer-supplied ones are audited and the source flagged (§6) |
| `WIR-009` | runtime | A timestamp beyond the declared bound **in the future** is rejected (`time-and-clock.md` §6) |
| `WIR-010` | runtime | Leap-second strategy declared (monotonic clock required; smear recommended) per [`time-and-clock.md`](docs/spec/contracts/time-and-clock.md) §8 |
| `WIR-011` | runtime | Total order within a stream is reconstructible from the hash links + `sequence_uuid` **alone** — the wall-clock timestamp is never transmitted or compared for ordering (`time-and-clock.md` §4) |

### Errors ([`error-model.md`](docs/spec/contracts/error-model.md))

| Rule | Tested by | Requirement |
|---|---|---|
| `WIR-012` | wire | Error envelope schema matches §2 exactly |
| `WIR-012.1` | wire | Malformed problem objects received from a peer are rejected with `validation.error_envelope_malformed` — the reciprocal duty. Emitting correctly is half of an envelope contract; accepting a malformed one silently is how a peer's defect becomes yours |
| `WIR-013` | wire | Error codes drawn from closed vocabulary or declared extensions |
| `WIR-013.1` | wire | The code emitted names the **violation class** for the surface (error-model §3.4) — not a neighbouring code that happens to carry a plausible status. A valid code that misnames the failure sends the consumer to the wrong remedy |
| `WIR-013.2` | wire | Neither `type`, `status`, `detail`, nor response timing varies on the existence of a target **outside** the actor's authorization scope (error-model §3.3). The standard 403-over-404 posture: an authorization refusal that differs for a real target turns every refusal into an existence oracle |
| `WIR-014` | wire | `retryable` flag set correctly per code definitions |
| `WIR-015` | wire | `request_id` and `audit_uuid` present in every error |
| `WIR-015.1` | runtime | Every refusal writes a `REFUSE` audit record, linked by `instance`, naming the refusing authority. The other end of the audit link: without the record, `instance` points at nothing, and a probing pattern is invisible rather than legible |
| `WIR-016` | wire | HTTP status mapping per §3.2 for HTTP transports |
| `WIR-038` | wire | A refusal carries the remediation mechanism in `detail` or a named extension member, and carries **neither a protected value nor the protected structure** — naming the one field that failed is itself disclosure. Actionable without leaking is the whole difficulty of a refusal, and it is one requirement, not two |

### Events ([`event-catalog.md`](docs/spec/contracts/event-catalog.md))

| Rule | Tested by | Requirement |
|---|---|---|
| `WIR-017` | wire | Event envelope schema matches the catalog |
| `WIR-017.1` | wire | An event type not in the catalog is non-standard and carries a **reverse-DNS prefix** (`com.acme.custom_event`). The catalog is the authoritative name list, so an unprefixed unknown name is indistinguishable from a standard event a peer has not learned yet — and a peer would be right to treat it as one |
| `WIR-018` | runtime | Event timestamps set by commit log, not emitter |
| `WIR-019` | wire | `event_uuid` enables idempotent processing |
| `WIR-019.1` | wire | `event_schema_version` increments on any breaking payload change — a removed field, a changed type, or changed semantics. Adding an optional field is not breaking. Without the increment a consumer parses a payload against the wrong contract and reads a field that no longer means what it did |
| `WIR-040` | runtime | An event with `urgency: critical` is delivered on the push channel where the notification service supports it, **regardless of subscription preference**. Delivery a consumer can opt out of is not a guarantee |
| `WIR-040.1` | runtime | `audit.*` events at `urgency: critical` are additionally **non-suppressable** — not filterable by consumer preference at all. Stronger than WIR-040 and separate from it: without this, the subject of an audit record could turn off its emission |

### Retries ([`retry-semantics.md`](docs/spec/contracts/retry-semantics.md))

| Rule | Tested by | Requirement |
|---|---|---|
| `WIR-020` | runtime | `retryable: false` is never retried |
| `WIR-021` | runtime | `retry_after_seconds` honored |
| `WIR-022` | runtime | Idempotency-Key preserved across attempts |
| `WIR-022.1` | wire | Reuse of an Idempotency-Key with a **different payload** is rejected with `validation.idempotency_key_mismatch`. Preserving the key is half of idempotency; without this, a retry that silently changed its body is indistinguishable from the original and the guarantee is gone |
| `WIR-023` | runtime | Exponential backoff with jitter within prescribed bounds |
| `WIR-024` | runtime | Per-operation budget enforced (5 attempts / 6 total) |
| `WIR-039` | runtime | Every retry attempt is audited. A retried operation that leaves one record is indistinguishable in audit from one that succeeded first time, so a retry storm reads as normal traffic |

### Rate limits ([`rate-limit-and-backpressure.md`](docs/spec/contracts/rate-limit-and-backpressure.md))

| Rule | Tested by | Requirement |
|---|---|---|
| `WIR-025` | runtime | Rate-limit declarations published via capability discovery |
| `WIR-026` | wire | `rate_limit.exceeded` with `retry_after_seconds` on overflow |
| `WIR-026.1` | runtime | `rate_limit.exceeded` received from a peer is recognised and backed off on — the reciprocal of emitting it. A peer that signals correctly and ignores the same signal from others is half-conformant, and it is the half that causes the outage |
| `WIR-026.2` | wire | Soft-threshold signalling is provided where declared. A limit that is only announced at the moment it is breached gives a well-behaved client nothing to slow down with |
| `WIR-027` | wire | `Retry-After` HTTP header on HTTP transports |
| `WIR-028` | runtime | Per-scope fairness enforced |

### Schema sharing ([`schema-sharing.md`](docs/spec/contracts/schema-sharing.md))

| Rule | Tested by | Requirement |
|---|---|---|
| `WIR-029` | runtime | Schema bundle published at `/.well-known/udlm/schema-bundle` |
| `WIR-029.1` | runtime | Individual schemas are published at the URLs the bundle manifest declares. A manifest whose entries do not resolve is a directory to nothing — the bundle exists to be followed, not read |
| `WIR-030` | artifact | JSON Schema Draft 2020-12 for all schemas |
| `WIR-031` | runtime | Per-schema URLs immutable for `(id, version)` tuples |
| `WIR-032` | runtime | Version negotiation honors semver |
| `WIR-032.1` | wire | An incompatible-version interaction is refused with `schema.version_incompatible`, and unknown-type data where a REQUIRED field is affected is refused with `schema.unknown_type` — degrading gracefully is correct only where the unknown field is optional. A typed refusal is what lets a peer distinguish "I cannot read this" from "I read it and it was invalid" |
| `WIR-033` | runtime | Unknown-type data triggers schema fetch or graceful degradation |
| `WIR-033.1` | runtime | Remote bundles are cached correctly and **revalidated on update notification**. A cache that never revalidates turns a published schema change into a silent divergence between two peers that both believe they are current |

### Conformance declaration (this doc)

| Rule | Tested by | Requirement |
|---|---|---|
| `WIR-034` | runtime | Declaration published at `/.well-known/udlm/conformance` |
| `WIR-035` | artifact | Declaration validates against [`registry/conformance-declaration.schema.json`](registry/conformance-declaration.schema.json) (§4.1) |
| `WIR-036` | wire | Exclusions enumerated for partial conformance |
| `WIR-037` | runtime | Excluded features respond with `conformance.feature_not_implemented` |

---

## 7. New error code added by this contract

This document adds one error code namespace to the closed vocabulary:

| Code | Retryable | HTTP status |
|---|---|---|
| `conformance.feature_not_implemented` | no | 501 |
| `conformance.version_unsupported` | no | 409 |
| `conformance.declaration_unavailable` | yes (transient retrieval failure) | 503 |

The `conformance.*` codes are **defined here and registered into** the closed
error vocabulary in [`error-model.md`](docs/spec/contracts/error-model.md).

---
## 8. Test suite

Conformance is verified by the udlm conformance test suite, `tests/conformance.py`. **Suite 1.0.0 is
record level**: it judges the records an implementation writes, against the rules a record can be judged
by alone or with the records beside it. Run it against a directory of your records (YAML, multi-document
allowed, or JSON):

```bash
python3 tests/conformance.py path/to/records --report conformance-report.json
```

It applies, to every state record (intent, requested, realized, discovered):

- **schema:** a stream head validates against `registry/state-record.schema.json`, which binds
  CLS-010, DEP-015, RHY-007 and WIR-001/002/003/007 among others. A superseded record is history,
  judged by its chain.
- **Integrity** (INT-001, INT-002): a declared integrity head recomputes, and a superseding record's
  `previous` is its predecessor's head.
- **Transition provenance** (TRN-001..003): a transition from a referenced record is attributed,
  carries the referenced head, and resolves.
- **Fulfillment** (FUL-001..003): a fulfillment condition is governed, names its blocker, and its
  blocker chain reaches a root.
- **Dispatch** (DSP-002..004): a requested record carries a dispatch receipt admitting only execution
  elements or grants.
- **payload:** a head's fields, and a realized or discovered head's outputs, validate at the class
  version it pins. A version this registry does not serve is reported, not failed.

Exit 0 means every rule held. The report records the suite version and the udlm commit, for the
declaration's `conformance_test_suite_version` (§4.1).

The suite tests itself on every change (`--self-test`): this repository's worked records in
`registry/examples/` must pass, and every case in `registry/examples/must-reject/` bound to one of these
rules must be refused for the rule it names. A rule that stopped refusing would turn CI red. Every rule
the suite applies has at least one such case, and the self-test fails if a rule loses its last one.

**What is not in 1.0.0.** The wire-level checklist of §6 (operations issued against an implementation's
interop surfaces) is the 1.x half of the suite. Until it exists, a declaration states suite 1.0.0 and the
record level it covers.

**The 1.0 bar** (maintainer rulings 2026-10-28 and 2026-10-29, `registry/UDLM-1.0-LOCKDOWN.md` §1).
Suite 1.0.0 is the bar: one command a peer runs against a tree of its own records, versioned with
the spec. A 1.0 declaration certifies the record contracts and lists the §6 wire-level checklist in
`exclusions` until the 1.x half exists. The first run is the authors' own deployment, and the
declaration says so: UDLM 1.0 claims one production deployment, not the two independent
implementations the IETF and W3C require for their top level.

Implementations MUST run the test suite as part of self-certification. The test
suite version is recorded in the conformance declaration
(`conformance_test_suite_version`).

An implementation MAY undergo **independent verification** by a third-party
verifier. Independent verification:

- Runs the same test suite from outside the implementation's trust boundary.
- Produces a verification report linked from the conformance declaration.
- Carries more weight for peers evaluating whether to federate.

**Certification progression.** Self-certification is the **baseline until the
`udlm/1.0` tag**: an implementation runs the suite and records the suite version
and results in its declaration. Independent verification is **optional until
then** but **carries more weight** for peers deciding whether to federate. A **required run of the shared
certified suite** is the **1.0 conformance bar**: at 1.0, self-certification
alone no longer suffices for a full conformance claim. This is a deliberate
escalation, not "self-signed forever."

---

## 9. Versioning and compatibility windows

### 9.1 udlm versioning

udlm follows semver — the two-axis (SPEC / ENTITY) definition is owned by [`registry/VERSIONING.md`](registry/VERSIONING.md); this section states only the **conformance** implication of the SPEC major axis:

- **Major** (1.x → 2.x): backward-incompatible changes to required contracts.
- **Minor** (1.0 → 1.1): backward-compatible additions (new optional contracts,
  new error codes within existing namespaces, new fields with safe defaults).
- **Patch** (1.0.0 → 1.0.1): documentation, examples, clarifications. No
  conformance impact.

### 9.2 Compatibility windows

- Two implementations conformant to the **same major version** of udlm are
  wire-compatible. Schema version negotiation per
  [`schema-sharing.md`](docs/spec/contracts/schema-sharing.md) handles minor-version
  differences.
- Cross-major-version interoperation is NOT guaranteed. Implementations MAY
  support multiple major versions concurrently by publishing schemas for each
  and expressing every supported major in the single conformance declaration
  (see [§4.3](#43-declaring-multiple-major-versions)).
- An implementation deprecating support for an older major version MUST give peers
  at least **6 months** notice via federation events
  (`conformance.version_deprecated`; see [`event-catalog.md`](docs/spec/contracts/event-catalog.md)).

### 9.3 Deprecation policy

- Contracts deprecated in a minor version remain functional until the next
  major version.
- Deprecation is signaled in the schema bundle and conformance declaration.
- Peers SHOULD migrate before the major version transition.

---

## 10. Self-certification process

An implementation claiming conformance follows this process:

1. **Implement** the required contracts per §5.
2. **Publish** schema bundle, capability declarations, and conformance
   declaration at the well-known endpoints.
3. **Run** the conformance test suite (§8) against the records the implementation writes.
4. **Record** the test results, suite version, and timestamp in the conformance
   declaration.
5. **Make public** the conformance declaration URL so peers can verify before
   federating.
6. **Re-run** the test suite after any change affecting interop surfaces. Update
   the `self_certified_at` timestamp.

Self-certification is the baseline until the `udlm/1.0` tag. Independent
verification ([§8](#8-test-suite)) is stronger but optional until then, and a
required certified-suite run becomes the 1.0 bar (see the certification
progression in §8).

---

## 11. Peer verification flow

Before federating, a peer SHOULD:

1. Fetch the remote implementation's conformance declaration.
2. Verify `udlm_version` is compatible with the local implementation's version.
3. Check `profile` compatibility — confirm the remote's advertised base profile
   (and any overlays) satisfies local policy for federation (for example, a peer
   whose profile requires sovereign placement may refuse a peer whose profile does not).
4. Check `level` and `exclusions` against the features needed for the planned
   federation.
5. For each interop surface the federation will use, confirm that surface's
   `available` flag (and its declared transport/auth) in the remote
   `interop_surfaces`; if a required surface is unavailable, refuse with
   `conformance.feature_not_implemented`.
6. Optionally verify `independent_verification.report_url` for third-party
   validation.
7. Fetch the remote schema bundle and cache it.
8. Proceed with federation per the relevant contracts.

The substrate carries the **declaration and the compatibility check**; how a
implementation orchestrates the resulting federation is an implementation concern.

If any check fails, the peer MUST refuse federation with the appropriate
error (`conformance.version_unsupported`, `conformance.feature_not_implemented`,
or `federation.peer_version_incompatible`).

---

## 12. Conformance state and reporting

The conformance state of an implementation is **public** by design. Peers and
operators can:

- Fetch `/.well-known/udlm/conformance` at any time.
- Subscribe to the `conformance.*` federation events (see
  [`event-catalog.md`](docs/spec/contracts/event-catalog.md)) for change notifications.
- Compare independent verification reports across implementations.

An implementation MUST NOT misrepresent its conformance state. False claims are
detectable by running the test suite; verifiers MAY publish discrepancies.

---

## 13. Related documents

- [`docs/spec/contracts/identifier-scheme.md`](docs/spec/contracts/identifier-scheme.md)
- [`docs/spec/contracts/time-and-clock.md`](docs/spec/contracts/time-and-clock.md)
- [`docs/spec/contracts/error-model.md`](docs/spec/contracts/error-model.md)
- [`docs/spec/contracts/retry-semantics.md`](docs/spec/contracts/retry-semantics.md)
- [`docs/spec/contracts/rate-limit-and-backpressure.md`](docs/spec/contracts/rate-limit-and-backpressure.md)
- [`docs/spec/contracts/schema-sharing.md`](docs/spec/contracts/schema-sharing.md)
- [`docs/spec/contracts/event-catalog.md`](docs/spec/contracts/event-catalog.md)
- [`docs/spec/contracts/provider-contract.md`](docs/spec/contracts/provider-contract.md)
- [`docs/spec/contracts/policy-contract.md`](docs/spec/contracts/policy-contract.md)
- [`tests/test-framework-specification.md`](tests/test-framework-specification.md) — the test-framework specification; the suite itself is `tests/conformance.py` (§8)
- [`docs/spec/foundations/data-model-core.md`](docs/spec/foundations/data-model-core.md) — the settled core decisions
- [`docs/spec/foundations/layering-and-versioning.md`](docs/spec/foundations/layering-and-versioning.md) — semver basis
