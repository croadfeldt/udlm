# The 21 release use cases vs the corpus — reconciliation

**What this settles:** how each of the 21 release-scope use cases (`registry/UDLM-0.1-SCOPE.md`) maps to
a handle in the `use-cases/` corpus. The corpus is the broader register (167 entries on 2026-12-04) and
contains the 21. All 44 flow citations resolve (`tests/check_uc_traceability.py`, baseline empty). The
sections below record how each mapping was decided.

**Why it matters:** every `uc-NN-*.md` flow ends with `UC source: <handle>` — the one pointer that makes
a flow traceable back to its authoritative scenario (success criteria, actors, refusal cases). Without
it an engineer reading a flow has nowhere to go.

**State when first written (2026-08-07):** 7 mapped (section A), 14 to author (section B), 0 unresolved,
and 14 of 44 citations resolved. The rest were declared debt in `tests/uc_traceability_baseline.txt`,
which only shrinks. `tests/check_uc_traceability.py` fails if a fixed pointer breaks again, or if a
resolved one is left in the baseline. The "What remains" section carries the state today.

---

## A — Rename: the corpus entry exists, the handles disagree

The scenario is the same; one of the two names is wrong. Cheapest to close, and closing it is a naming
decision, not authoring work.

| UC | Scope handle | Corpus handle | Note |
|---|---|---|---|
| 03 | `compute/vm-standard-provision` | `compute/provision-vm-standard` | Same words, reordered. Unambiguous. |
| 11 | `compute/vm-provision-with-provider-failure` | `compute/vm-provision-provider-failure-refused` | Corpus adds the `-refused` suffix its must-reject convention uses. |
| 06 | `data/persistent-volume-provision` | `storage/provision-volume-bound-to-pool` | Same scenario; corpus namespace is `storage/`, not `data/`, and names the pool binding. |
| 02 | `cross-domain/solution-architecture-deployment` | `architecture/solution-architecture-decomposition` | Same actor and output. *Deployment* vs *decomposition* is a real difference in emphasis — confirm the corpus entry covers the deploy leg, not just the decompose leg. |
| 09 | `libvirt-vm-provider/dependency-failure-impact` | `intent-fulfillment/operational-dependency-cascade` | **Ruled 2026-08-07.** Two of three criteria covered (unmet dependency named, dependent blocked). The third — blast-radius derivable — is uncovered and tracked below. |
| 17 | `libvirt-vm-provider/provider-registration-capability` | `osac/cloud-provider-registration` | **Ruled 2026-08-07.** The OSAC framing is additive: proving registration + declared capability + advertised capacity for a sovereign cloud proves the generic mechanism. |
| 18 | `cross-domain/provider-portable-rebuild` | `osac/provider-portability-new-cloud` | **Ruled 2026-08-07.** Same — portable intent becoming eligible on another provider, with naturalization at that provider's edge. |

## B — Absent: no corpus entry covers this scenario

Ten from the first pass, plus UC-07, 08, 10, and 16 from the section-C rulings — **fourteen**.

These needed authoring. Checked against the whole corpus as it stood then (149 entries) — the near-miss column names the closest entry and
why it is **not** the same use case.

| UC | Scope handle | Closest corpus entry | Why it does not cover it |
|---|---|---|---|
| 04 | `compute/vm-intent-osac-placement` | `osac/provider-portability-new-cloud` | The `osac/` set covers registration, capacity advertisement, rehydration, and portability. None is *a VM intent placed onto OSAC and realized with OSAC provenance* — which is the whole point of UC-04. |
| 12 | `…/rehydration-rto-measurement` | — | Nothing in the corpus measures rehydration time-to-restore. Zero keyword candidates. |
| 20 | `cross-domain/profile-resolution-capability` | — | Zero candidates. Profiles are exercised as a *dimension* across the corpus, never as a resolution use case. |
| 14 | `…/drift-detection-remediation` | `bare-metal/host-rehydration-replay-intent` | Rehydration replays intent; it does not detect divergence and open a drift record. No drift UC exists. |
| 15 | `…/audit-merkle-tree-verification` | `audit/refusal-emits-audit-record` | That entry is the single home of "every refusal emits a record". It does not verify a Merkle tree or an inclusion proof. |
| 21 | `…/audit-chain-proofs-capability` | `audit/refusal-emits-audit-record` | Same gap as UC-15 — emission is covered, *proof* is not. |
| 13 | `compute/idempotent-reconvergence` | `process-migration/blue-green-engine-verification` | Behavioural equivalence between engines, not resubmit-and-stop-before-dispatch. |
| 19 | `…/policy-resolution-capability` | `vocabulary-intake/near-match-never-silently-bound` | Vocabulary binding, not "evaluate only the policies in the resolved profile". |
| 05 | `compute/vm-status-provenance` | `compute/provision-vm-standard` | Provisioning publishes outputs; UC-05 is specifically *field-level provenance* — who produced each realized field, in which run, when. |
| 01 | `compute/vm-resource-representation` | `compute/provision-vm-standard` | UC-01 is about the **type**: what `Machine.VM` is made of (spec, lifecycle intent, realized status). The corpus entry is a provisioning scenario that *uses* the type. Check the `scoped-class/` set before authoring. |
| 07 | `cross-domain/udlm-dependency-graph-data-model` | `intent-fulfillment/*` (9 entries) | **Ruled.** That set proves how dependencies *behave*; UC-07 claims what the graph *is* — `edge_type`s as declared data, fault-domain and blast-radius derived from them. |
| 08 | `compute/cross-provider-dependency-ordering` | `intent-fulfillment/request-dependency-atomic` | **Ruled.** That entry is atomicity across peer VMs. UC-08 is `depends_on` crossing *provider boundaries*, converging topologically and tearing down in reverse. |
| 10 | `cross-domain/dynamic-rehydration` | 3 domain-specific rehydration entries | **Ruled.** Each proves rehydration in its domain; none asserts UC-10's claim that the plan is *derived from stored intent and the live graph, never replayed*. |
| 16 | `…/policy-override-approval` | `change-control/expedite-break-glass` | **Ruled.** Shares the elevated-approver ceremony but governs *change windows*. UC-16 is policy override — time-scoped, hard policies unoverridable, suppressed events audit-linked. |

## C — Rulings (closed 2026-08-07)

All seven resolved. Three became mappings (folded into section A above); four moved to section B.

| UC | Ruling | Why |
|---|---|---|
| 07 | **Author** | The `intent-fulfillment/` set proves how dependencies *behave*; UC-07 claims what the graph *is* — ordering `edge_type`s as declared data, with fault-domain and blast-radius derived from them. Different assertion, no home record. |
| 08 | **Author** | Decided by evidence, not judgment: `request-dependency-atomic` is ten peer VMs coupled as a unit — atomicity. UC-08 is `depends_on` crossing *provider boundaries*, converging topologically and tearing down in reverse. Different property. |
| 09 | **Map** → `operational-dependency-cascade`, with the blast-radius gap tracked. |
| 10 | **Author** | The three rehydration entries prove it works per domain; UC-10's claim is that the plan is *derived from stored intent and the live graph, never replayed from a recorded sequence*. That is the rehydration tenet, and no record states it. |
| 16 | **Author** | Decided by evidence: `expedite-break-glass` shares the elevated-approver ceremony but governs *change windows*. UC-16 is policy override — time-scoped grants, hard policies unoverridable, suppressed events audit-linked. Same ceremony, different mechanism. |
| 17 | **Map** → `osac/cloud-provider-registration`. |
| 18 | **Map** → `osac/provider-portability-new-cloud`. |

### The UC-09 gap (closed)

**Blast-radius derivability had no corpus coverage.** UC-09's third criterion — *impact / blast-radius
of the missing dependency is derivable from the graph* — was in no entry, and `operational-dependency-cascade`
did not carry it. It is the same derived-property claim UC-07 makes, so the two were settled
together: the record that asserts fault-domain and blast-radius are *derived* from the declared
graph (ADR-010) is where this criterion belongs. "What remains" names that record.

---

## Two structural problems the mapping exposed (settled)

**Six scope handles were document paths, not use cases.** UC-12, UC-14, UC-15, UC-16, UC-19, and UC-21
were spelled `docs/spec/contracts/…` and `docs/spec/governance/…` in the scope register's handle column.
A document is not a use case; those rows never had a corpus handle to dangle *from*. This is why the
`docs/spec/*` rows cluster in section B — the register recorded where the *requirement* is written, not
what the *scenario* is.

**The `libvirt-vm-provider/*` and `dcm-core/*` namespaces did not exist in the corpus at all.** Five scope
UCs used them. The corpus organizes by domain (`compute/`, `storage/`, `network/`) rather than by
provider, so those five needed a namespace decision, not just a rename.

## What remains

Nothing in the baseline. Section B's fourteen entries are closed. Nine were imported unchanged from the
sibling use-case corpus (rows 10, 12, 13, 14, 15, 16, 19, 20, 21). The remaining five (rows 01, 04, 05,
07, 08) were authored from their flow documents, as were the two flows without a release row
(`governance/governed-automation`, `governance/secure-software-supply-chain`).
`tests/uc_traceability_baseline.txt` carries no entries, and all 44 flow citations resolve.

**Blast-radius derivability** (the UC-09 gap above) is settled in `cross-domain/udlm-dependency-graph-data-model`:
its fifth criterion states that the blast radius of a missing or failed dependency is derivable from the
declared graph alone.

**The two namespace questions are settled by the corpus's own convention.** The six document-path rows now
carry the use-case handles they resolve to. The `libvirt-vm-provider/*` and `dcm-core/*` rows were placed by
domain: VM-centred scenarios under `compute/`, the dependency graph under `cross-domain/`. No provider-named
namespace was created.
