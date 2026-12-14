# UDLM — Time and Clock Model Contract

**Established:** 2026-05-26
**Maps to:** DATA
**Governed by:** [ADR-005 — Time integrity](../../adr/ADR-005-time-integrity.md)

> Defines how time is represented, how events are ordered, how clock
> synchronization is required, and how independent peers agree on ordering and
> audit. Wire-compatible: any conformant peer MUST emit timestamps any other
> peer can interpret without ambiguity — and ordering MUST be reconstructible
> without trusting anyone's clock.

---

## 1. Purpose

Audit chains depend on ordering; federation depends on peers agreeing on that
ordering; regulated data depends on time being accurate to a known bound. This
contract keeps those three concerns **separate**, because conflating them is how
time models go wrong:

- **Ordering is structural, not temporal** (§4). Order comes from a hash-linked
  sequence and causal references — never from comparing wall clocks. Audit stays
  correct even when a clock is wrong.
- **Cross-peer agreement is a causal partial order plus mutual attestation** (§5),
  not a fictional single global line.
- **Clock accuracy is a profile-declared, adopt-by-reference capability** (§6).
  The platform mandates no tolerance; the profile binds the standard.

---

## 2. Time representation

A conformant implementation MUST:

- Use **UTC** for all timestamps crossing interop boundaries. Local time is
  permitted only in UI rendering, converted to UTC before persistence or transport.
- Encode timestamps as **ISO 8601 / RFC 3339** with explicit `Z`. Example:
  `2026-05-26T14:32:18.456Z`.
- Carry **seconds precision at least**. Sub-second precision is permitted, and a
  timestamp is **never truncated in transit**: a peer passes on the precision it
  received (WIR-007). The commit log records microseconds (universal-audit §7), and
  an event inherits that instant (EVT-003); truncating it would reorder the log.
  Clock *accuracy* is carried by the sync-capability attestation (§6), not by the
  number of digits. This is the one precision rule; other pages cite it.
- NEVER use Unix epoch seconds, fractional days, or other non-ISO encodings on the wire.

A **UUIDv7** identifier is itself a conformant time source at millisecond resolution: per RFC 9562 it embeds
a Unix-epoch **millisecond** UTC timestamp. Where an artifact's identity and its creation time are the same
fact (e.g. `sequence_uuid`, §4), the UUIDv7 carries the time — no separate wire timestamp is needed for it.
It does not replace an ISO 8601 field where finer human-readable time is required, and it is a millisecond
source (not sub-millisecond — §4).

### 2.1 Required precision and format

| Field type | Required precision | Wire format example |
|---|---|---|
| Event timestamps | Second minimum; inherits the commit-log instant (EVT-003) | `2026-05-26T14:32:18.456123Z` |
| Audit record timestamps | Second minimum; commit-log entries carry microseconds | `2026-05-26T14:32:18.456123Z` |
| Lifecycle state transitions | Second minimum (finer permitted) | `2026-05-26T14:32:18.456Z` |
| Scheduled request times (`not_before`, etc.) | Second minimum (finer permitted) | `2026-05-26T15:00:00Z` |
| Date-only fields (rare) | Day | `2026-05-26` |

Peers MUST reject timestamps lacking timezone indication or failing ISO 8601
parsing with `validation.timestamp_malformed`.

---

## 3. Authoritative timestamps

Where an artifact has multiple timestamp candidates, this is the authoritative one:

| Artifact | Authoritative timestamp source |
|---|---|
| Event | Set by the commit log at append time, NOT by the emitter |
| Audit record | Set by the commit log at the synchronous write (AUD-013), not at later enrichment |
| Lifecycle state transition | Set by the system effecting the transition |
| Scheduled request `not_before` | Set by the consumer at submission |
| Provider callback report | Provider-supplied; subject to §7 validation |

The authoritative timestamp is used for **correlation and display**. It is **not**
the basis of ordering — see §4.

---

## 4. Ordering is structural (not temporal)

Ordering MUST NOT depend on wall-clock comparison. A conformant implementation
orders as follows:

1. **Within an audit stream — a total order by construction.** The audit chain
   ([`universal-audit.md`](universal-audit.md)) is hash-linked:
   each entry references the hash of its predecessor. Ties (entries appended in
   the same millisecond) break on `sequence_uuid`, a **UUIDv7** generated at
   append time and **carried by the audit record itself**. It is a required field on
   `registry/audit-record.schema.json`, so the order lives in the record rather
   than only in this sentence. A UUIDv7 carries a **millisecond**-resolution Unix timestamp (not
   sub-millisecond); the same-millisecond tie-break is **structural, not
   temporal** — a **monotonic counter** seeded into its random field (RFC 9562
   §6.2 monotonicity), *not* finer-grained time. A conformant peer MUST
   reconstruct the total order of any contiguous segment from the hash links +
   `sequence_uuid` **alone** — the wall-clock timestamp (§3) is never transmitted
   or compared for ordering; it is for correlation and display only.
2. **Across streams — a causal partial order.** Every event carries **causal
   references** (the events/entities it depends on — already present as the audit
   record's references). A conformant peer MUST preserve *happened-after* order:
   if `X → Y` then no peer may order `Y` before `X`. Events with **no** causal
   link are **concurrent**; different peers MAY linearize them differently, and
   that is not a conflict — the shared truth is the DAG, not any single line.
   Hybrid Logical Clocks (HLC) or vector clocks MAY be used where tight cross-node
   ordering granularity is required.
3. **A genuine total order across peers** (needed only for a *shared* resource
   two peers both act on) is established by an **explicit, audited authority** —
   the resource's single-writer owner — or by a consensus round. The tie-break
   decision is itself a signed audit event; it is never implied by clocks.

---

## 5. Cross-peer agreement and attestation

When two independent implementations exchange or co-observe events, they reconcile
by causality and prove integrity by mutual attestation:

1. **Reconcile to the causal DAG** (§4.2). "Peer A says XYZ, peer B says YXZ" is
   either **concurrency** (both are valid linearizations of the same DAG — no
   conflict) or a **causal-order violation** (detected below).
2. **Mutual signed checkpoints.** Each peer periodically publishes a **signed
   checkpoint** (`registry/log-checkpoint.schema.json`) — its audit-chain Merkle
   root plus its `sequence_uuid`/HLC high-water-mark — under an **attested
   identity** (see the trust/attestation model). A witness signs the same tuple
   the issuer signed; signing a different digest witnesses a different statement,
   and the two signatures would then agree about nothing. When peer A cross-references an event from peer B, A embeds B's signed
   root at that point.
3. **Divergence is detectable and attributable.** A peer that reorders or rewrites
   its chain breaks the cross-anchors its peers hold; verification against the
   embedded roots fails, and the fault is attributable to a signed identity. This
   is the Certificate-Transparency cross-witnessing pattern (no shared ledger
   required for a known federation). The cross-peer audit data model that carries it is
   implementation architecture.

---

## 6. Clock synchronization — a profile-declared capability

The platform mandates **no** fixed skew tolerance. Instead:

1. UDLM defines the **shape** of a `TimeSync` requirement — UTC-traceable, a
   `max_divergence` bound, and a mechanism class — and no value.
   `common-elements.schema.json#/$defs/TimeSync` is that shape; a provider or node
   carries one to declare the sync it can hold, and placement matches against it.

   It is the same shape as `sovereignty_declaration` and for the same reason: a
   claim, honorable when attested, matched at placement. `attested_by` absent
   means **self-asserted**, which is a real posture rather than an error — a
   profile decides whether to honor one.
2. The **profile declares the standard**, adopted **by reference** (T5), not a
   value coined here:

   A profile sets `time.sync_tolerance` (`max_divergence`) and names the standard it adopts;
   UDLM sets neither. Standards a profile may adopt include FINRA **CAT** (PT0.05S, 50 ms),
   **MiFID II RTS 25** (PT1S, PT0.001S or PT0.0001S by trading activity), or a regime's national
   time standard. A profile may also leave the bound self-declared. A bound is still always in
   effect (`WIR-008`); what varies is whether a standard binds it or the implementation declares
   its own. What each standard posture requires is stated by the UDLM Profile Set, not here
   (row 140: UDLM ships the profile mechanism, not the postures).

   Values are ISO 8601 durations, the form `TimeSync.max_divergence` takes — fractional seconds
   carry the small end (`PT0.0001S` is 100 µs).

   Sub-µs is reachable in any profile that declares it: **PTP (IEEE 1588)** with hardware
   timestamping is a `mechanism`, not a profile tier, and treating it as one implied a precision
   ceiling no profile actually sets.

   An implementation **MAY declare its own** `max_divergence` in place of the
   profile's. The profile value is the **floor the profile expects**, not a ceiling
   on what an implementation may say about itself. A small estate that can hold only
   250 ms declares 250 ms rather than claiming 50 ms it cannot keep. Nothing is
   lost by allowing it: the declared bound is what placement admits against (3),
   so an implementation that declares a looser bound simply fails admission for
   the workloads needing a tighter one. A bound honestly declared and enforced is
   a fact the model can act on; one asserted to clear a floor is not.

3. **Providers advertise and attest** achievable sync as a capability
   ([ADR-PROV-002](../../adr/ADR-PROV-002-provider-capabilities-and-categories.md)); **placement
   admits** a workload only where the node's attested capability meets its
   profile's declared `max_divergence`.
4. **Skew detection.** A peer MUST detect inbound artifacts whose divergence
   exceeds the **applicable profile bound** and:
   - provider-supplied: reject with `validation.timestamp_skew_exceeded`;
   - peer-supplied in federation: record an audit event and proceed, flagging the
     source for sync investigation.
   Any timestamp beyond the profile bound **in the future** MUST be rejected.

Traceability to UTC (NIST / BIPM) is required in every profile; only the bound and
mechanism vary. Because ordering is structural (§4), sync accuracy governs
**correlation and admission**, never order-correctness.

---

## 7. Provider timestamp validation

Provider callbacks include timestamps. A conformant peer:

1. MUST require the provider timestamp to be UTC + ISO 8601.
2. MUST validate it against the **applicable profile's `max_divergence`** (§6),
   not a fixed constant.
3. MUST, on failure, reject via the standard error envelope
   ([`error-model.md`](error-model.md)) — never silently rewrite a provider
   timestamp. Accept or reject.

---

## 8. Leap seconds

**Audit order is not at risk during a leap second**, because ordering is **structural** (§4): the
append-only Merkle log (RFC 9162) and the `sequence_uuid` monotonic counter are unaffected by any
wall-clock adjustment. So this
section is about **clock accuracy**, not order. It deliberately does **not** require a specific
leap-handling strategy, for two reasons. There is no interoperable standard for one (smearing schemes
differ across public-cloud providers). A peer's choice is also not observable on the wire (timestamps
are UTC either way, §2).

A conformant implementation MUST:
- Keep its clock **UTC-traceable** across a leap-second event — it stays within its profile's
  `max_divergence` bound (§6); the leap does not push it out of tolerance.
- **Declare its leap-handling strategy** in its conformance declaration.

It **MAY** use any strategy that preserves that traceability. Two common ones: smearing (a gradual
adjustment over a window, the common public-cloud approach, forward-compatible with the CGPM's decision to
retire leap seconds by 2035), and a leap-aware representation (a repeated or `:60` second). Note that
"monotonic" applies to **audit ordering** (guaranteed structurally, §4), **not** to the wall-clock
timestamp — a smeared or repeated second is fine precisely because order never comes from the clock.

---

## 9. Time zones (consumer-facing)

- Storage and transport: **UTC**.
- Display: per-user preference (UI MAY render local time).
- Audit records: always UTC; the source of truth is UTC regardless of display.

---

## 10. Validation rules (conformance checks)

A conformant implementation MUST:

- Reject non-UTC timestamps, and timestamps lacking explicit timezone, at ingest.
- Reject timestamps whose divergence exceeds the **applicable profile bound** (§6),
  categorized per §6.4.
- Keep the precision a timestamp arrived with; never truncate it in transit (§2).
- Reconstruct total order from hash links + `sequence_uuid` **without** relying on
  wall-clock comparison (§4).
- Keep the clock UTC-traceable (within the profile bound) through leap events, and declare its
  leap-handling strategy (§8); audit order is structural (§4), never clock-derived.

---

## 11. Related contracts

- [ADR-005 — Time integrity](../../adr/ADR-005-time-integrity.md) — the decision this contract implements
- [`identifier-scheme.md`](identifier-scheme.md) — UUIDv4 identity / UUIDv7 time-ordered policy
- [`event-catalog.md`](event-catalog.md) — events carry authoritative timestamps + causal references
- [`universal-audit.md`](universal-audit.md) — hash-linked audit chain, total ordering
- The control plane's cross-peer audit data model (implementation architecture) — federated causal reconciliation + cross-signed checkpoints
- [ADR-PROV-002](../../adr/ADR-PROV-002-provider-capabilities-and-categories.md) — the capability model `TimeSync` uses
- [`error-model.md`](error-model.md) — timestamp-related error codes
- [`scheduled-requests.md`](../lifecycle/scheduled-requests.md) — `not_before` and recurring schedules
