# UDLM — Audit, Provenance, and Observability

**Related Documents:** [Four States](../foundations/four-states.md) | [data stores](storage-providers.md) | [Context and Purpose](../foundations/context-and-purpose.md)

> The three foundational abstractions — Data, Provider, and Policy — are defined in
> [foundations.md](../foundations/foundations.md). This document details one of them:
> the Data abstraction — audit records, and provenance as structural data.

---

## 1. Purpose

Audit, Provenance, and Observability are three distinct but related capabilities in the model. They are often conflated — this document separates them precisely, defines their relationship, and establishes the architectural model for each.

| Capability | Question Answered | Audience | Time Orientation |
|------------|------------------|----------|-----------------|
| **Provenance** | Where did this data come from and how did it change? | System — embedded in data | Embedded in every payload |
| **Audit** | What happened, who authorized it, can you prove it? | Auditors, Compliance, Security | Backward-looking |
| **Observability** | Is the system healthy and performing within expectations? | SRE, Platform Engineers | Forward-looking, real-time |

---

## 2. Provenance

### 2.1 Definition

Provenance is the structural data-lineage mechanism embedded in every field of every managed payload. It is not a separate system — it is part of the data itself. Every field that can be created or modified by any process carries provenance metadata alongside its value.

Provenance answers: "where did this value come from, what modified it, and why?"

Audit queries provenance to answer its questions. Observability does not use provenance directly — it operates on event streams and metrics.

### 2.2 Provenance Structure

The shape audit reads is
[`registry/entity-view.schema.json`](../../../registry/entity-view.schema.json)
`provenance` — per-field ordered modification chains whose entries map 1:1 to the audit
modification records (origin = the first entry). `source.kind` is the canonical source
vocabulary (`layer | policy | actor | provider | discovery | rehydration | override` — a
consumer acts as an authenticated `actor`). Override-control metadata is the Layering §5a
model. Neither shape is restated here — the schema binds.

> **Supersession (ADR-059).** In-record provenance is superseded by the `udlm_provenance`
> seal facet on the sealed ledger; it retires when the receipt shape lands. Audit's
> consumption moves with it — the ledger, not the record, is where history claims live.

### 2.3 Provenance Obligations

Every component that modifies data carries a provenance obligation — it must record its UUID, operation type, actor, timestamp, and reason for every field it touches. A component that modifies data without recording provenance violates the data model contract.

| Component | Provenance Obligation |
|-----------|----------------------|
| Request Payload Processor | Record source UUID and type for every field assembled from layers |
| Policy Engine | Record policy UUID, level, operation type, and reason for every field modified or locked |
| Service Provider (Denaturalization) | Record provider UUID and timestamp for every field in the realized payload |
| data store | Emit provenance event to Audit component on every write |
| Resource Discovery | Record provider UUID, timestamp, and method for every discovered field |
| Rehydration Pipeline | Record source store, source record UUID, rehydration reason, and actor UUID |

### 2.4 Provenance Across the Full Lifecycle

The provenance chain for a single field may span multiple lifecycle stages:

```
Base Layer sets encryption_standard: AES-128
  origin: {source: {kind: layer, uuid: layer-uuid-001}}

Transformation Policy enriches to AES-256
  modification: {source_uuid: policy-uuid-001, operation: transformation,
                 reason: "Security standard requires AES-256 minimum"}

Compliance-class Validation Policy locks as immutable
  modification: {source_uuid: policy-uuid-002, operation: lock,
                 reason: "CISO mandate — encryption standard non-negotiable"}

Provider reports realized value: AES-256
  modification: {source_uuid: provider-uuid-001, operation: denaturalization,
                 reason: "Provider confirmed encryption standard applied"}

Drift detected: discovered value AES-128
  modification: {source_uuid: discovery-uuid-001, operation: discovery,
                 reason: "Direct modification detected outside the managed lifecycle"}
```

The complete chain tells the full story of that field across its entire existence.

### 2.5 Transition provenance — the map from intent to realized (TRN)

A resource is four records (`four-states.md` §2.7). The question an auditor asks is not "is each
record intact" but "what changed between them, and who did it." Three things already on the records
answer that, held to one rule:

- the **references** — a requested record names the intent record it was assembled from
  (`intent_ref`), a realized record names the requested record it realizes (`requested_ref`) —
  point at one immutable record each;

- the **per-field provenance** on the referencing record says who set every field that differs from
  the record it references, with the value it replaced;

- the **reference head** (`intent_ref_head`, `requested_ref_head`) binds the reference to the bytes
  the transition consumed, when the referenced record is sealed (ADR-059).

The rule is a diff. Take a record and the record it references; every leaf that differs must be
attributed. An unattributed difference is an unknown change, and the gate fails. Nothing else can
give that guarantee: the integrity chain proves a record was not altered after it was written, per
state stream, and says nothing about what changed between states; a reference proves which record a
transition consumed. Only provenance says who changed what. The integrity chain does not cross states
(`previous` links versions within one state's stream; the map between states is the references).

| Rule | Statement |
|---|---|
| `TRN-001` | **Every difference between a record and the record it references is attributed.** For a requested record, every leaf of `fields` that differs from the referenced intent record's `fields` (added, changed, or removed) has a `provenance` entry at that path or an ancestor or descendant of it. Where the entry carries `previous_value`, it equals the referenced record's value. For a realized record, the same against the referenced requested record's `fields`, and additionally every leaf of `outputs` has an entry at `outputs.<path>`. Leaf paths are dot paths; an array of objects is indexed (`networks[0].network_ref`); an array of scalars is one leaf. Gate: `tests/check_transition_provenance.py`. |
| `TRN-002` | **A reference to a sealed record carries its head.** When the referenced record carries `integrity`, the referencing record carries `intent_ref_head` (requested) or `requested_ref_head` (realized) equal to the referenced record's `integrity.head`, so the transition is bound to bytes and verifiable with no other record in hand. When the referenced record is unsealed the head field is absent. |
| `TRN-003` | **A reference resolves to the right record.** `intent_ref` names an `intent_record` and `requested_ref` a `requested_record`, each with the same `entity_uuid` as the referencing record, and each present in the store the referencing record is in. A reference that resolves to nothing, to another kind, or to another entity is a broken map. |

Enforced on every record set the registry ships: the gate scans `registry/examples/`. The estate and the control plane run the same gate over the records they write. Known debt in
the shipped examples is listed in `tests/transition_provenance_baseline.txt`, which only shrinks.

### 2.6 The integrity chain (INT)

A record may carry an `integrity` block (ADR-059: the working record and its provenance chains). Its
`head` is SHA-256 over the RFC 8785 form of the record without the block, with `previous` folded in;
`previous` is the head of the version this record supersedes in the same state stream. The block is
optional: an unsealed record passes. What is not optional is that a declared chain be real.

| Rule | Statement |
|---|---|
| `INT-001` | **A declared head recomputes.** When a record carries `integrity`, its `head` equals the head recomputed from the record's current bytes and its stated `previous`. A record edited after sealing fails. |
| `INT-002` | **A superseding record chains to the head it supersedes.** When a sealed record names a predecessor in `supersedes`, its `integrity.previous` equals that predecessor's `integrity.head`. A dropped or reordered version fails. |
| `INT-003` | **The block is well-formed.** `algorithm` names a construction a verifier knows (`sha256_jcs`; `sha256-jcs` is the same construction under its pre-row-120 spelling), and `previous` is present: `null` marks the chain's root, and an absent `previous` is a link never stated. |

Gates: `tests/check_integrity_chain.py` (INT-001, INT-003) over the registry's records, and the
conformance suite `tests/conformance.py` (INT-001, INT-002) over an implementation's records.

---

## 3. Audit

Audit answers "what happened, who authorized it, can you prove it?" — backward-looking, for auditors and
compliance. The **universal audit record**, its action vocabulary, the composite actor ("who"), retention,
and the tamper-evidence (Merkle / RFC 9162) contract are defined canonically in
**[universal-audit.md](universal-audit.md)** — this document does not restate them.

What is provenance-specific and stays here: audit *queries provenance* to answer field-level "why"
questions, and any store holding state has the **provenance-emission obligation** (§2.3) — it emits an event
to the audit store on every write. How an implementation implements the audit store, the audit query API, and
the synchronous-commit / async-enrich write path is implementation architecture (see
[universal-audit.md](universal-audit.md) §7 and control-plane architecture docs).

---

## 4. Observability

Observability answers "is the system healthy and performing?" — forward-looking, real-time, for SRE. It
operates on **event streams and metrics**, not on provenance or the audit trail.

Observability is almost entirely **implementation architecture**: the metrics surface (metric names, labels),
the collection pipeline, the dashboards, and the telemetry backends are owned by control-plane architecture docs,
not by the data model. The one durable data-model point is the **audit-vs-observability distinction**,
stated canonically in [universal-audit.md](universal-audit.md) §11. Audit is the tamper-evident record of
*what changed and who authorized it* (retained for years, compliance-grade, authoritative); observability is
*operational health signal* (retained for weeks, non-authoritative, rebuildable). They are different
concerns with different stores, retention, and integrity requirements; conflating them is the error this
separation exists to prevent.

---

## 5. Rules (`APO-*`)

These are UDLM data (profile-governed where noted); the mechanism an implementation uses to satisfy them lives
in control-plane architecture docs.

| Rule | Statement |
|------|-----------|
| `APO-001` | The audit store is a specialized store contract — append-only, RFC 9162 Merkle integrity ([D2]/AUD-006), reference-based retention, compliance-grade queries. The event stream is the delivery channel only, not the compliance destination. |
| `APO-002` | Audit records are replicated by live sync (regional peers) or signed-bundle export (sovereign peers); sovereignty checks are required before any replication, and Merkle integrity ([D2]) is preserved across transport. A fully isolated sovereign peer keeps a local-only audit store with manual export. |
| `APO-003` | Store failures are themselves recorded via the synchronous commit-log entry (a consensus-durable store independent of all data stores). An audit-store self-failure produces `pending_forward` records. On recovery a gap record (`AUDIT_STORE_UNAVAILABLE`) with the outage window is inserted, so the audit-tree gap is explicit and auditable. |
| `APO-004` | An implementation ships a default observability dashboard (e.g. Grafana-based). A profile may require an enterprise platform in its place, or a local dashboard with no external connections; UDLM requires neither. |
| `APO-005` | Observability artifacts — dashboards, reporting, alerting, and their management — are scoped to the appropriate business/operational groups (grouping) by entity attribution alone, with no side-channel scoping configuration. |

---

## 6. What is specified elsewhere (moved from this document)

- The **audit record, action vocabulary, actor, retention, and Merkle contract** →
  [universal-audit.md](universal-audit.md).

- The **audit store architecture, the audit query API / API gateway, the two-stage write pipeline,
  cross-site audit replication, and the observability metrics surface + collection pipeline + dashboards**
  → control-plane architecture docs. These are implementation architecture; a peer implements them
  differently and still conforms.
