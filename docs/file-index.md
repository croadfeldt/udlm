# UDLM file index — what each document owns

**Purpose.** One home per concept. This index says, for every normative document, *what it is* and *what it canonically owns*. So before you write a rule, vocabulary, or wire-shape, you can find the file that already owns it and **reference it** rather than restate it. This is the human-readable companion to the single-source rule (`registry/SPEC-DESIGN-REQUIREMENTS.md` rule 33) and its check (`tests/check_single_source.py`).

**How to use it.** Look up the concept you're about to write. If a file below already *owns* it, put your rule there (or reference its ID). If nothing owns it, the file whose purpose is the closest fit is the home — add it there and note the new ownership here. Never define the same rule in two files; cite the owning file's ID with a one-line gist — the reference carries its own gist (e.g. `ADR-008 — the UDLM/DCM boundary test`), never a bare pointer.

Rule-ID families (`INF-*`, `ENT-*`, `DPO-*`, …) each belong to exactly one file — the "Owns" line names them.

---

## Root

- **`README.md`** — project entry point and orientation. *Owns:* nothing normative; summarizes and links.
- **`CONFORMANCE.md`** — what wire-level conformance certifies (and does not), the declaration shape, levels, and the wire-compatibility checklist. *Owns:* conformance levels, the `.well-known` declaration, the required-contracts list (§5), the wire-compat checklist (§6), `WIR-*`.
- **`CONTRIBUTING.md`** — how to contribute, and how documents in this repo are written. *Owns:* `DOC-*` (the writing rules) and `TERM-*` (a retired term stays retired).
- **`GLOSSARY.md`** — human-readable term definitions. *Owns:* short prose glosses only; the machine taxonomy lives in `registry/generated/taxonomy-term.json`.

- **`docs/dr/`** — project/process decision records (how we build): conventions adopted, where prose lives. Architecture decisions are ADRs in `docs/adr/`.

## `docs/spec/foundations/` — the core model everything else builds on

- **`foundations.md`** — the three abstractions (Data · Provider · Policy). *Owns:* the abstraction triad.
- **`data-model-core.md`** — *normative* core. *Owns:* the `lifecycle_state` five-value enum, the drift-severity enum, the `edge_type`+`relation` relationship model (§4), and the `[D1]–[D7]` core rules — including that operational/health are `status.conditions` and Process run dynamics are `execution_state`.
- **`four-states.md`** — the canonical definitions of Intent / Requested / Realized / Discovered and their immutability. *Owns:* the four-state semantics (the enum values themselves are in data-model-core §3), `RHY-*`.
- **`entity-types.md`** — the Resource and Process families and the derived Atomic/Composite shape (`has_constituents`), and their data models. *Owns:* the entity-type taxonomy, `ENT-*` entity-type invariants.
- **`entity-type-families.md`** — the four families (Resource, Process, Knowledge, Access). *Owns:* family membership.
- **`ownership-sharing-allocation.md`** — the ownership model. *Owns:* the `ownership_model` vocabulary (`whole_allocation | allocation | shareable`) and allocation semantics, `OWN-*`.
- **`layering-and-versioning.md`** — data layers and the assembly process. *Owns:* the layer model and the artifact status lifecycle (`active → deprecated → retired`) + transition rules, `LAY-*`.
- **`layering-and-versioning-annex.md`** — non-normative worked detail for the above.
- **`location-topology-layers.md`** — the layered topology contract: a location is a chain of versioned, authority-owned layers. *Owns:* the location and topology layer model, `LOC-*`.
- **`context-and-purpose.md`** — orientation/summary; defers to the canonical homes.
- **`examples.md`** — non-normative worked examples.

## `docs/spec/contracts/` — the wire contracts between DCM and providers/peers

- **`provider-contract.md`** — the unified provider base contract + capability extensions (§8). *Owns:* the base registration/health/lifecycle floor, `PRV-*`, the reserve/commit two-phase realize, `SOV-*` (sovereignty registration, §2a) and `DISC-*` (capability discovery, §10).
- **`policy-contract.md`** — the unified policy contract. *Owns:* policy evaluation surface, `POL-*`.
- **`data-store-contracts.md`** — enforcement contracts for the four data domains + audit. *Owns:* the Realized/Audit store domain invariants.
- **`storage-providers.md`** — the storage capability extension. *Owns:* store sub-profiles (GitOps/snapshot/event/search/audit) and `STO-*` — *not* provider types.
- **`information-providers.md`** — the `serve_data` capability. *Owns:* information-provider registration.
- **`information-providers-advanced.md`** — confidence, authority, schema versioning for information providers. *Owns:* `authority_level` not-self-declared and the IP `INF-*` rules.
- **`error-model.md`** — *Owns:* the error envelope (RFC 9457).
- **`event-catalog.md`** — *Owns:* the event catalog and delivery semantics (the wire event shapes), `EVT-*`.
- **`identifier-scheme.md`** — *Owns:* the UUID / handle / reference identity contract **and the URF reference/filter URL** (§9 — the one grammar for references, filters, criteria, and addresses; `URF-*`), and `PROJ-*` (what a projected value must satisfy).
- **`time-and-clock.md`** — *Owns:* the timestamp format and clock model.
- **`schema-sharing.md`** — *Owns:* the schema-sharing/extension protocol.
- **`rate-limit-and-backpressure.md`** — *Owns:* rate-limit + backpressure semantics.
- **`retry-semantics.md`** — *Owns:* retry/idempotency semantics.
- **`provider-callback-auth.md`** — *Owns:* provider callback authentication, `PCA-*`.
- **`data-roles.md`** (PROPOSED) — *Owns:* the `role:` data-role vocabulary that crosses the dispatch boundary, `DSP-*`.
- **`cost-metering-linkage.md`** (PROPOSED) — *Owns:* the cost-engine linkage contract.

## `docs/spec/principles/` — see its `README.md` for the in-directory index

- **`core-tenets.md`** — hard boundaries. *Owns:* `T1–T9`.
- **`design-priorities.md`** — ranked priorities + the profile and authority-tier *vocabularies*. *Owns:* `Priority 1–4`, `DPO-*`, the profile name vocabulary (nature of a profile defers to ADR-007).
- **`cross-cutting-requirements.md`** — always-on obligations. *Owns:* `P0–P4`, `G1–G4`.
- **`adopted-standards.md`** — how external standards enter (the *Adopt* disposition). *Owns:* the absorb/embed/adopt test + adoption constructs.
- **`data-contracts.md`** — the data-contract principle + the four persistent domains. *Owns:* `DSC-001–DSC-007` (persistence).
- **`portable-values.md`** — how a portable value is shaped. *Owns:* `PVD-001–PVD-002`.
- **`naming-charter.md`** (PROPOSED) — the canonical vocabulary and the renames still open.

## `docs/spec/governance/`

- **`credentials.md`** — *Owns:* the closed `credential_types` vocabulary (§2), the `credential_capability` declaration (§9), and the credential record wire-shape (§3) and scope (§1) — the single home for anything credential-shaped; `CPX-*`.
- **`auth-providers.md`** — the auth capability. *Owns:* auth provider registration + authentication-mode taxonomy (credential vocabulary defers to `credentials.md`), `AUTH-*`.
- **`authority-tier-model.md`** — *Owns:* the ordered authority-tier vocabulary and the `decision_gravity` mapping, `ATM-*`.
- **`accreditation-and-authorization-matrix.md`** — *Owns:* accreditation types, the data-authorization matrix, and zero-trust posture levels; `ACC-*`, `ZT-*`.
- **`governance-matrix.md`** — *Owns:* the (boolean) Governance Matrix evaluated at every boundary crossing, `GMX-*`.
- **`federated-contribution-model.md`** — *Owns:* the federated-contribution (shadow-mode) model, `FCM-*`.
- **`registry-governance.md`** — *Owns:* registry governance + sunset policy (`REG-DP-*`); versioning defers to `registry/VERSIONING.md`.
- **`graduation.md`** — *normative*. How a part moves from experimental to candidate to stable. *Owns:* `GRD-*`.

## `docs/spec/foundations/` — entity deep-dives

- **`resource-service-entities.md`** — resource/service entity lifecycle + Process entities. *Owns:* `RSE-*`, `LTC-*`; the operational-phase overlay (coarse lifecycle defers to data-model-core §3).
- **`template-composition-model.md`** — *Owns:* composite composition + compensation semantics, `CMP-*`.
- **`entity-relationships.md`** — everything built ON the edge model (which is data-model-core §4 / common-elements §9). *Owns:* `XTA-*` cross-tenant rules, the allocated- and shared-resource operational models, relationship lifecycle policies, declaration tiers, bundled expansion, notification traversal (`REL-022..024`), and `ERL-*` graph integrity.
- **`service-dependencies.md`** — *Owns:* the dependency graph, rehydration ordering, `DEP-*`, `OBS-*`.
- **`resource-grouping.md`** — *Owns:* grouping, tenant boundaries, the grouping / `GRP-*` model, `TEN-*`.
- **`class-tiers.md`** — *normative*. *Owns:* the Base / Type / Provider Class tier model — what earns a Base, usage-group filing (`filed_under`), the Type axis, Provider Classes, class naming and `short_name` (`CLS-*`). ADR-038 holds the why; this holds the rule.
- **`knowledge-family.md`** — *Owns:* the Knowledge entity family and its members (§4) — anchored by DAV.
- **`identity-escrow.md`** — *Owns:* the identity-escrow contract (identity state surviving host re-realization), `ESC-*`.

## `registry/` — the machine-checked spec surface + policy

- **`VERSIONING.md`** — *Owns:* the two-axis (SPEC / ENTITY) versioning + compatibility policy. The single versioning home.
- **`naming-conventions.md`** — *Owns:* casing (`snake_case`), `Base[.Type[.Provider]]` naming, file naming, the name-to-a-standard rule.
- **`common-elements.md`** — *Owns:* canonical shared shapes reused across types (`REL-*` shared elements, common patterns).
- **`SPEC-DESIGN-REQUIREMENTS.md`** — *Owns:* the resource-type-spec rubric (MUST/SHOULD), including rule 33, the single-source rule, and `DRV-*` (compute, never store).
- **`standards-adoption-register.md`** — *Owns:* the per-standard adoption decision + license verdict (`ADOPT-001`). The single home for license verdicts.
- **`resource-type-data-sources.md`** — per-type "what it adopts by reference" mapping (design input; license verdicts defer to the register).
- **`state-record.schema.json`** — *normative*. *Owns:* the per-state record shape (ruling 071; four-states.md §2.7): one envelope, four kinds (`intent_record`, `requested_record`, `realized_record`, `discovered_record`), one author each. The stored form of an entity's states.
- **`ENTITY-VIEW.md`** — the entity view (the merged read model) in prose: assembled from the per-state records (ruling 071), never written; `drift` and `ownership` are gone from it. *Owns:* `EVW-*`.
- **`UDLM-0.1-SCOPE.md`** — *normative*. The 0.1 scope and the 21 release use cases.
- **`UDLM-1.0-LOCKDOWN.md`** — *normative*. *Owns:* what 1.0 promises and the exit criteria for the `udlm/1.0` tag. It replaces the exit criteria in `UDLM-0.1-SCOPE.md` §5.
- **`README.md`** — registry overview.
- **`standards-catalog.md`** — *Owns:* the catalog of external standards and compliance frameworks the spec references, and the obligation each carries (normative or informative). Required by `CONFORMANCE.md` §5.8; license verdicts defer to the adoption register.
- **`profile-settings-index.md`** — *Owns:* the list of profile-governed settings and the one document that defines each. It sets no value for any posture (row 140).
- **`rule-id-naming.md`** — *Owns:* the rule-ID naming rules behind `rule-id-registry.yaml`; this page is the ruling's home (no decision record on file).
- **`TYPE-CATALOG.md`** — every resource type in plain English. GENERATED from the classes' `context` blocks by `registry/tools/generate_type_catalog.py`; never edit it.
- **`MODEL-HEALTH.md`** — the registry's per-type scoreboard (strictness, fuzz discrimination, coverage). GENERATED by `registry/tools/model_health.py` with `registry/model-health.json`; `--check` gates staleness.

## Groups and audit

- **`docs/spec/contracts/audit-provenance-observability.md`** — *Owns:* the audit, provenance and observability model, `APO-*` / `TRN-*`.
- **`docs/spec/contracts/universal-audit.md`** — *Owns:* the universal audit record model, `AUD-*`.
- **`docs/spec/foundations/universal-groups.md`** — *Owns:* the universal group model, `CTX-*` (and `GRP-*` where it extends grouping).

## `docs/spec/lifecycle/`

- **`ingestion-model.md`** — *Owns:* the ingestion model, `ING-*`.
- **`operational-models.md`** — *Owns:* operational models, `OPS-*`.
- **`request-dependency-graph.md`** — *Owns:* the consumer request dependency graph + binding fields, `RDG-*`.
- **`scheduled-requests.md`** — *Owns:* scheduled/deferred requests, `SCH-*`.
- **`subscription-lifecycle.md`** — *Owns:* subscription lifecycle, `SUB-*`.

## `docs/` and `docs/adr/`

- **`docs/adr/`** — Architecture Decision Records. A ratified ADR is the authority for the decision it records; spec prose conforms to it, never contradicts it (e.g. ADR-007 owns "profiles are composed sets, not levels"). Its README also indexes the family-named records (`ADR-PROV-*`, `ADR-COST-*`, and the `DR-*` records in `docs/dr/`). They are prose files, not machine records.
- **`docs/`** (root) — orientation: this file index and the two use-case maps below. **`docs/guides/`** — the settled narrative surface. It holds working-with-udlm (the front door), co-engineering, contributing-guide, consuming, reviewing and implementing-a-resource-type. It also holds the signoff procedure, consumer perspective, the 0.1 engineering handoff, **profiles.md** (the six profiles — personas/environments/differing characteristics), and the "what this settles" docs (dependency-modeling, foundational-resources, graph-integrity, host-network-and-config-model, profile-resolution). Non-normative unless a doc states otherwise.
- **`docs/start-here/`** — the ten-step course for a first reader (see its README).
- **`docs/authoring/`** — one procedure per artifact a contributor writes: scoped class, layer, policy, profile, process, provider API, reference data, flow, use case, ADR (see its README).
- **`docs/design/`** — design rationale + decision trails: architecture as capabilities, change-control knowledge sources, custom-class best practice, the intent-fulfillment model, the operational response matrix, prior art and positioning, and the vocabulary-intake ladder.
- **`docs/examples/`** — non-normative worked examples (the VM end-to-end trace, the composite VM workload, RAID pools, the multi-cluster hub, provider accreditation, class versioning, change control, the DAV knowledge case study, dependency modeling, and the two software supply-chain blueprints).
- **`docs/flows/`** — the flow tier (stage-level walkthroughs; see its README).
- **`docs/uc-scope-corpus-reconciliation.md`** — how each of the 21 release use cases maps to its handle in the corpus; the record behind `tests/check_uc_traceability.py`, whose baseline is empty.
- **`docs/uc-enablement-map.md`** — the 21 release use cases against three layers (model, control plane, provider): what exists in each layer today and where, so "Covered" in the scope manifest reads as model-layer only.
- **`docs/research/`** — prior-art surveys (sovereignty enforcement, tenancy models, storage layout, portability classification), programs and their research (class tiers, per-state records, platform fidelity, 1.0, graduation), the TOSCA profile spike, and explorations (architecture-as-code, LikeC4, OSAC, holistic vision, minimal custom surface, test-evidence records).

---

*Keep this current: when a document changes what it owns — a new rule-ID family, a moved vocabulary, a rename — update its line here in the same change.*

## Unindexed-until-now (linked here so nothing is orphaned)

- **`docs/guides/quickstart.md`** — the first read: one VM followed through its four records, each step pointing at the document that owns the rule. Non-normative.
- **`docs/guides/consumer-perspective.md`** — consumer-facing walkthrough of the model (maintained with the spec — the cleanliness sweep covers it).
- **`docs/guides/dependency-modeling.md`** — how the model represents dependencies (typed `edge_type` edges) and the four authoring patterns; resolution is DCM's.
- **`docs/guides/host-network-and-config-model.md`** — host-network modeling design (bond/bridge via NetworkInterface; Kea/NMstate projection).
- **`docs/design/custom-classes-best-practice.md`** — Provider-Class authoring best practice (search-first reuse; define at highest allowed scope).
- **`docs/examples/vm-end-to-end-example.md`** — a VM from intent to realized, end to end.
- **`docs/examples/provider-accreditation-worked-example.md`** — accreditation flow worked example (claim → attestation → verdict).
- **`docs/examples/cve-exposure-workflow.md`** — blueprint: from an advisory to every exposed asset and to its fix, step by step, naming the records and edges each step reads and which steps wait on a model change.
- **`docs/examples/keeping-software-knowledge-current.md`** — blueprint: the loop and the eight checks that keep bills of materials, packages, advisories and exploitability statements true, built on declared observation expectations (ADR-048).
- **`docs/research/architecture-as-code-ingestion.md`** — research: mapping CALM/LikeC4 architecture-as-code into UDLM edges.
- **`docs/research/likec4-and-udlm.md`** — research: LikeC4 view layer over UDLM data.
- **`docs/research/platform-fidelity-program.md`** — research: a discovery sweep observes facts today's classes cannot hold (no platform has a Provider Class; observed facts have no outputs); the platform-by-platform program that closes it, with the decisions it needs.
- **`docs/guides/engineering-handoff.md`** — the engineering handoff: where to start, what is experimental, what is known open, how to check your work.
