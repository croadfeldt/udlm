# UDLM 0.1 — Scope, Use-Case Coverage, and Exit Criteria

**Normative** — the committed definition of the 0.1 release surface.
**What this settles:** what UDLM 0.1 *is* for the September release. That is the data/contract
surface that enables the 21 release use cases, what is deliberately **deferred**, the **exit criteria**
that gate the `0.1 → 1.0` tag, and the **profile posture** (implement against dev/eval; architect for
sovereign/fsi). It turns the scattered `P1–P7` gap references into one checkable definition.

UDLM is the **data / contract / type** layer. The control plane is the orchestration/runtime. The boundary rule
(ADR-008): *"could a peer implement this differently and still be valid? Yes → the control plane; No → UDLM."*
Many use-case success criteria are satisfied by **control-plane runtime** behavior over a UDLM shape — those are
called out below and are **not** 0.1 spec gaps.

---

## 1. The two completeness bars

- **Bar A — enable the 21 release use cases (data/contract layer).** Reached. After #69/#70/#71 and
  the 0.1-definition changes, exactly the concrete gaps below remained, and both are now closed:
  **tenant quota (P7)** and **override on the machine-validatable surface (P6)**. Everything else is
  covered or is control-plane-runtime by the ADR-008 boundary.
- **Bar B — declare "UDLM 1.0" (ratified, backward-compat-committed).** A larger, mostly non-code bar:
  ratify the decisions, finish the load-bearing draft contracts, ship an executable conformance suite,
  and re-stamp `0.1 → 1.0`. Tracked in §5 (exit criteria) and §6 (deferred).

## 2. Profile posture — implement dev/eval, architect for sovereign/fsi

The architecture and wire contracts are **identical across profiles**; only the required *floor*
differs (ADR-007 — a profile is a composed set with a floor, not a level). The profile record shape is
`registry/profile.schema.json`; the six named postures are records in the UDLM Profile Set
(croadfeldt/udlm-profiles, row 140), floors nesting by set-containment
(`docs/guides/profile-resolution.md`). **dev** and **homelab** are on-ramp
siblings (small substrate, low ceremony), not rungs on the production ladder:

| Profile | Role | Floor adds (over the one below) |
|---|---|---|
| **dev** (default) | **September implementation / evaluation target** | baseline: structural validation, tenant isolation, resolved-profile eval, append-only audit, four-state; causal-only time; no attestation |
| **homelab** | **single-operator on-ramp (community/value/feedback — DCM ADR-017)** | dev's substrate + drift/recovery/discovery pre-tuned *on* at low ceremony via `operational_config`; governance-matrix/attestation/merkle available but not mandated (nothing shut off) |
| standard | baseline production | governance-matrix, recovery, drift reconciliation |
| prod | hardened production | blast-radius impact (ADR-010), dual-approval-destructive, bounded convergence |
| **fsi** | regulated (architected, not the impl target) | Merkle transparency audit, attestation-gated admission, override-approval, regulatory retention, attested time |
| **sovereign** | data-sovereignty (architected) | in-boundary key material (AUD-012), sovereign placement, sub-processor restriction |

September builds and validates the 21 UCs against **dev**; the sovereign/fsi floors exist so the
architecture is provably production-grade, not to be implemented first.

## 3. The 21 use cases → coverage (verified against merged `main`)

Grouped by what enables them. "Covered" cites the merged spec; "control-plane-runtime" = enabled by a UDLM shape
but executed by the control plane (ADR-008).

> **Corpus traceability (2026-09-15).** Every handle in the table below resolves to a file under `use-cases/`.
> Rows 10, 12–16 and 19–21 were imported unchanged from the sibling use-case corpus on 2026-09-14; rows 1, 4,
> 5, 7 and 8 were authored from their flow documents on 2026-09-15 under domain handles (`compute/`,
> `cross-domain/`), since the corpus organizes by domain rather than by provider.

| # | Use case (handle) | UDLM basis | Status |
|---|---|---|---|
| 1 | compute/vm-resource-representation | `Machine.VM` 2.0.0; `state-record` / `entity-view` | Covered |
| 2 | architecture/solution-architecture-decomposition | `Template.Application` + the composition record (`constituents[]`, bindings, fulfillment); realized receipt | Covered (DSL ingestion = the control plane/Information-Provider) |
| 3 | compute/provision-vm-standard | profile-resolution; policy §7.7; universal-audit | Covered |
| 4 | compute/vm-intent-osac-placement | provider-contract §8 `realize_resources`; osac-better-together; provider provenance | Covered (placement algo = DCM ADR-019) |
| 5 | compute/vm-status-provenance | per-state records: field-level `provenance`/`status`; drift computed from the latest realized and discovered records | Covered |
| 6 | storage/provision-volume-bound-to-pool | `Volume`; tenancy; **quota** (now defined) | **Closed this release (P7)** |
| 7 | cross-domain/udlm-dependency-graph-data-model | ordering `edge_type`s; ADR-010 derived fault-domain/blast-radius; graph-integrity | Covered |
| 8 | compute/cross-provider-dependency-ordering | graph-integrity DAG; DCM ADR-009; ADR-011 reserve ordering | Covered (convergence = DCM ADR-006) |
| 9 | intent-fulfillment/operational-dependency-cascade | ADR-010 `UnmetDependency` (blocking, blast_radius) | Covered |
| 10 | cross-domain/dynamic-rehydration | four-states §5 (replay intent; the UUID is kept on a restore in place, and a rebuild is a new UUID traced by lineage, RHY-005) | Covered (plan derivation = the control plane) |
| 11 | compute/vm-provision-provider-failure-refused | policy §13 recovery; four-states §2.5 conditions; ADR-011 release | Covered |
| 12 | observability/rehydration-rto-measurement | ADR-003 rto/rpo; realized snapshots | the control plane/Observability-runtime |
| 13 | compute/idempotent-reconvergence | `generation`/`observed_generation`; four-states §3 | Covered (no-op decision = DCM ADR-006) |
| 14 | observability/drift-detection-remediation | four-states §6 drift record; policy §13 | Covered |
| 15 | governance/audit-merkle-tree-verification | universal-audit §8 (RFC 9162); AUD-012 key residency | Covered |
| 16 | governance/policy-override-approval | policy-contract §18; **`override` policy_type** (now on schema) | **Closed this release (P6)** |
| 17 | osac/cloud-provider-registration | provider-contract §8.1a `resource_advertisement` (capacity) | Covered |
| 18 | osac/provider-portability-new-cloud | naturalization; portability + `bound_providers`; four-states §5.3 | Covered (re-resolution = the control plane) |
| 19 | governance/policy-resolution-capability | policy-contract §7.7 three-state; profile-resolution | Covered |
| 20 | cross-domain/profile-resolution-capability | profile-resolution; the `profile` record + instances | Covered |
| 21 | governance/audit-chain-proofs-capability | universal-audit §8 (single-signer v1; witness = follow-up) | Covered |

**Net:** all 21 are enabled at the UDLM layer. Residual items for this set are either already closed
by the merged spec (ADR-010 / §8.1a / state-record) or are control-plane-runtime by the ADR-008 boundary.

## 4. September `P#` gap tracker — consolidated

**A ✅ cites the ARTIFACT, never the decision.** Every row below names a schema, a version, or a contract section — something a consumer can resolve. An ADR is a decision that something SHOULD exist; citing one as evidence that it does is how P4 and P5 read ✅ while carrying no machine surface at all. `⏳` with what is missing is more useful than a ✅ nobody can check.

| P# | Item | Status |
|---|---|---|
| P1 | VM enrichment (placement/networks/power) | ✅ `Machine.VM` 2.0.0 |
| P2 | Profile schema | ✅ `profile.schema.json` |
| P3 | Provider capacity/inventory advertisement | ✅ provider-contract §8.1a `resource_advertisement` |
| P4 | Fault domains / SharedFaultDomain | ⏳ derivation ruled (ADR-010); no anchor designation or `SharedFaultDomain` projection yet |
| P5 | Blast-radius / redundancy / UnmetDependency | ⏳ partial — the diagnosis vocabulary ships (`registry/taxonomies/dependency-diagnostic.yaml`); the cycle facts ship (`policy.schema` `graph.has_cycle` / `graph.cycle_severity`); blast-radius and redundancy have no match source |
| P6 | Policy override (validatable surface) | ✅ `override` policy_type + allOf (this release) |
| P7 | Tenant quota (consumption) | ✅ quota settings on the tenancy `Grouping` + `quota.*` match sources (this release) |

## 5. Exit criteria to tag `udlm/1.0`

> **Superseded 2026-10-28** by [`UDLM-1.0-LOCKDOWN.md`](UDLM-1.0-LOCKDOWN.md) (row 127): the three
> rulings there (maintainer cuts, suite = gates + corpus packaged, class versions keep) replace
> criteria 1 and 3 below; the mechanical re-stamp (4) is unchanged. Kept as the record of what
> 0.1 set out to do.

The surface is complete (§3–§4). Remaining before the tag (`VERSIONING.md` "Cutting the spec 0.1→1.0"):

1. **Ratify the decisions.** 49 records in `docs/adr/` and 3 in `docs/dr/`, numbered to ADR-083.
   ADR-076..081 are register rows without files. Of the 49, 47 are `Accepted`, one is `Proposed` and
   one is `Rejected` (lockdown ruling 1: the register accepted them row by row). The 1.0 tag commits to backward-compat and cannot ship
   on unratified decisions, so this is the criterion with the most records behind it.
   Review-then-accept is the maintainer's call; the tracking issue is #217.

   The counts above are checked against the corpus (`tests/check_status_claims.py`): a roadmap that
   describes a repo which no longer exists sends a reader looking for work that is done, and past
   work that is not.
2. **Finish the load-bearing draft contract.** `docs/spec/contracts/schema-sharing.md` defines the
   `/.well-known/udlm/schema-bundle` the conformance surface depends on. It carries no status marker
   at all — neither Draft nor Complete — so "bring it to Complete" cannot be checked, and the first
   step is for it to state what it is. The other drafts (`error-model`, `time-and-clock`,
   `retry-semantics`, `rate-limit-and-backpressure`) are triaged in §6.
3. **Executable conformance suite.** `VERSIONING.md` makes "the `CONFORMANCE.md` suite passes" the
   literal 1.0 gate; today CI runs only the registry validators. Building the §6 wire-conformance
   runner is **deferred** (§6) — until it exists, 1.0 cannot honestly claim the conformance bar.
4. **`0.1 → 1.0` re-stamp** — the mechanical procedure in `VERSIONING.md`; runs last, once 1–3 pass.

   **No `Accepted` record may be unrealized at the tag.** In this phase `Accepted` means built
   (`docs/adr/README.md`): the gate refuses an Accepted record with nothing behind it
   (`ADR-REAL-005`, `tests/check_adr_realization.py`). So the gate holds this criterion on every
   change. A ratified decision with no surface would mean the spec does not describe the model it
   claims. Each record must be
   realized, superseded, or rejected before ratification rather than alongside it;
   `tests/check_adr_realization.py` reports the split and #544 tracks it.

## 6. Explicitly deferred (out of 0.1 scope, tracked)

- **Executable conformance test runner** — the record-level half exists: `tests/conformance.py`, suite
  1.0.0 (`CONFORMANCE.md` §8). The wire-level half, the §6 checklist run against an implementation's
  interop surfaces, is 1.x. `CONFORMANCE.md` has been at release candidate, not Draft,
  since the rc1 cut (its status line; row 163).
- **Draft contracts not load-bearing for the 21 UCs** — `error-model`, `time-and-clock`,
  `retry-semantics`, `rate-limit-and-backpressure`: finish or mark stable-by-reference before tag.
- **Per-part stability** — done: `registry/stability.yaml` holds one row for every class, record
  schema and spec document (row 133: every part of the spec says how stable it is).
- **Type completeness polish** — `relationships` blocks **added** to `Workload` / `BMC` /
  `Hardware.BiosProfile` (#98, 2026-07-15; retired by row 084); `CredentialRef` **defined** (#99, closing the
  referenced-but-undefined secrets-as-reference target). The `Credential.*` resource types (`credentials.md §2`) are
  **deferred by design, not a gap** — credential values never enter UDLM, so the reference model
  (`CredentialRef` + `credential_record`) covers 0.1 the way Kubernetes covers it (one `Secret` +
  a `type` discriminator). A future *requestable-credential* UC would split by **lifecycle** (Secret /
  Certificate / Key — the Key Vault / cert-manager pattern), never one type per `credential_type`.
- **Final resource-type quality sweep** (planned, once the type set stabilizes) — a human review pass over
  *every* type/definition/spec for: **adopt-not-invent** (T5 — grounded in a real standard, registered),
  **best-practice** shape, **no duplication** (single-source), and **concise, correctly-scoped docs**
  (ADR-016 — models the graph/audit/portable-definition, delegates provider config). Tooling is already in
  place (single-source guards, standards register, SPEC-DESIGN §34); this is the deliberate sweep on top.
- **How-to guides + worked examples** (planned, *after* the data is polished) — consumer/operator how-tos
  and per-type examples (`docs/`, `registry/examples/`), authored once the type set is stable.

## 7. The 0.1 surface (inventory)

- The resource types in the registry: 71 classes (`registry/MODEL-HEALTH.md`, `registry/stability.yaml`, row 133).
- 27 record schemas.
- The contracts listed in §5 and §6.
- The prose ADRs in `docs/adr/` (see `docs/adr/README.md`) + JSON DecisionRecords.
- The docs/spec foundations, lifecycle, governance and principles doc set.
- The profile mechanism (`registry/profile.schema.json`); the named postures are the UDLM Profile Set's (row 140).

Plus the 2026-07-15 **recurrence-prevention layer**: SPEC-DESIGN **§33** (single-source) / **§34**
(resource-type role, ADR-016), the guards `tests/check_single_source.py` · `check_profile_tables.py` ·
`check_standards_registered.py`, and the indices `docs/file-index.md` · `registry/profile-settings-index.md`.

Every class says `conforms_to: udlm/1.0` since the release-candidate cut (row 163: the cut re-stamped
the spec version). Of the worked examples under `registry/examples/`, 72 of 82 files say `udlm/1.0`
or carry no `conforms_to` because their kind's schema has none (the audit, commit-log,
conformance-declaration and evaluation-context examples); the layer examples and the network-zone
pair stay at their pinned `udlm/0.1`.
