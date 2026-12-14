# UDLM — Knowledge Entity-Type Family

**Family:** Knowledge (architecture / capability knowledge) — first exercised by the **DAV** implementation (a non-normative example; UDLM depends on no implementation — see `GLOSSARY.md`)

> The three foundational abstractions are in [foundations.md](foundations.md);
> the family concept in [Entity-Type Families](entity-type-families.md).
> **This document maps to: DATA.**
> **Universality:** these are UDLM definitions grouped here for organization. They are
> **free to use by any implementation, regardless of family** — the control plane or any peer may use a
> `Capability` exactly as the first implementation does. Constraints apply to *instances* (ownership,
> classification, scope), never to these definitions.
> **Implementation:** `dav/docs/capability-catalog-design.md`. Case study:
> [`../../examples/case-study-dav-knowledge-realization.md`](../../examples/case-study-dav-knowledge-realization.md).

---

## 1. Domain

The Knowledge family models **architecture and capability knowledge** — the artifacts a
system reasons about when it asks *"what should be able to happen, what does it take, and
where are the gaps"*? Where the Resource family tracks resources through **provisioning**,
the Knowledge family tracks definitions through **curation**: proposed → reviewed →
canonical, against a backdrop of what is **observed** in the field.

## 2. Lifecycle archetype — curation (the family's four-state interpretation)

Every Knowledge entity is UDLM Data and exists in the four states; the family interprets
them for curated knowledge. The curation state is the `curation_state` property, and it has one
home there; the four state records carry it as below:

| UDLM state | Knowledge interpretation | Storage semantics |
|------------|--------------------------|-------------------|
| **Intent** | `proposed` — a proposed definition ("what we think should exist") | append-only, immutable record of the proposal |
| **Requested** | `under_review` — the proposal submitted into curation (the contribution under review) | append-only per review cycle |
| **Realized** | `canonical` — accepted, authoritative | versioned snapshots, `is_current` flag |
| **Discovered** | `observed` — what an assessment / UC analysis observes in the field | ephemeral, refreshed per assessment/analysis run |

Shared state machine skeleton (per-type tweaks allowed):

```
observed ─┐                        (parallel evidence from the field)
          ▼
proposed ──► under_review ──► canonical ──► deprecated
   ▲             │
   └─────────────┘  (revision)
```

**The signature operation:** the gap between `canonical` (what should be) and `observed`
(what an assessment found) is **drift detection applied to knowledge** — identical in shape
to the Resource family's Realized-vs-Discovered drift. This *is* the first implementation's gap analysis.

## 3. Shared semantics

- **Universal contracts honored:** UUID stable across lifecycle; record identity, version
  and status (layering-and-versioning §4b); field-level
  provenance; data classification; contributor identity (the LLM-proposes / human-curates
  step is UDLM's federated-contribution model).

- **Provenance is first-order:** every field records origin — e.g. a `Capability.domain`
  sourced from the control plane taxonomy vs an `evidence` field sourced from a specific assessment
  finding.

- **Classification defaults:** canonical, shared vocabulary (TaxonomyTerm, Alias,
  Antipattern seeded from public taxonomy) defaults **public**; field-derived
  instances (e.g. capabilities discovered in a client assessment) default
  **client-confidential**. Set per instance, per field.

- **Family tag:** every definition here carries `family: Knowledge` — the disambiguation
  namespace (see [Entity-Type Families §6](entity-type-families.md)). So
  `Capability [Knowledge]` is distinct from any same-named term in another family, and
  collision-prone words (`Process`, `Policy`, `Service`, `Provider`, `Capability`) stay
  unambiguous as "term + family". It disambiguates meaning; it does not restrict use.

- **Ownership / scope is instance-level**, per
  [Ownership, Sharing, and Allocation](ownership-sharing-allocation.md):
  global / shared / domain / project tiers (the first implementation's tier+tags model maps onto this). The
  *definitions* below are universal; only the artifacts built from them are scoped.

## 4. Entity-type definitions

### 4.1 Capability
A discrete ability that must be present to realize use cases (platform, people/process, or
enablement). The unit the catalog inventories and the roadmap sequences.

- **Fields:** name (handle), description, pillar, domain (capability-domain prefix),
  normalization_status (normalized | proposed-gap | unmapped), demand (count/refs of UCs
  requiring it), leverage (foundational-dependency metric), evidence.

- **Relationships:** `normalized_to` → TaxonomyTerm; `depends_on` → Capability;
  `required_by` → UseCase *(future)*; `surfaced_by` → Assessment/Finding *(future)*.

- **States:** typically enters as `observed` (from an assessment) and/or `proposed`, then
  `under_review` → `canonical`; `deprecated` is terminal.

### 4.2 TaxonomyTerm
A canonical vocabulary term — the **normalization authority** the catalog normalizes onto.

- **Fields:** term (handle), definition, pillar, domain (prefix + name), parent
  (→ TaxonomyTerm), normalization_rules (how to normalize items for this subject matter),
  category (source grouping).

- **Relationships:** `parent` → TaxonomyTerm; normalized **by** Capability/Alias.

- **States:** `proposed` (a back-fill candidate the catalog surfaced) → `under_review` →
  `canonical`. Seeded `canonical` from an authoritative taxonomy (an implementation's own, for example).
  `deprecated` for retired terms.

- **Note:** TaxonomyTerm is the "spec"; Capability is "reality." Their gap drives back-fill
  (Discovered/observed capabilities with no term ⇒ propose a term ⇒ the taxonomy grows).

### 4.3 Alias
A normalization rule mapping a non-canonical string/term to its canonical TaxonomyTerm —
i.e. anti-vocabulary ("avoid → use instead") and discovered synonyms.

- **Fields:** avoid (handle), use_instead, reason, source (taxonomy | discovered | manual).

- **Relationships:** `resolves_to` → TaxonomyTerm.

- **States:** `canonical` when seeded from a taxonomy's anti-vocabulary; `proposed` →
  `canonical` for synonyms discovered during normalization.

### 4.4 Antipattern
A pattern to avoid relative to the taxonomy/architecture (a "what not to do," with the
recommended alternative).

- **Fields:** name (handle), description, why, instead (recommended pattern), pillar,
  domain.

- **Relationships:** `related_to` → TaxonomyTerm / Capability.

- **States:** `proposed` → `canonical`; `deprecated` when superseded.

### 4.5 DecisionRecord (a Decision Record / ADR — adopted, not invented)
> **Machine-validatable schema:** `registry/decision-record.schema.json` (data-model-core §2 [D8.6]); `registry/tools/validate.py` dispatches `record_type: decision_record`. The Data·Policy·Provider decomposition is schema-required (SPEC-DESIGN §29).
A `DecisionRecord` is the established **Decision Record (DR)** concept — of which an **ADR (Architecture Decision
Record) is the architecture-scoped kind** — expressed as a first-class UDLM entity. We **adopt the ADR/DR format
and lifecycle by reference** (per the "adopt, don't absorb" tenet, [core-tenets.md](../principles/core-tenets.md))
and add only what a loose markdown ADR lacks: **structure, anchoring, provenance, and (where applicable)
validation**. It records *why* a decision was made — the rationale resolving a Finding (or class) about a
Capability / dependency / spec element — so any implementation carries decision provenance natively (pairs with
[Universal Audit](../contracts/universal-audit.md) + field-level provenance). **An ADR = a DecisionRecord whose
anchor is architecture;** process/enablement decisions are DecisionRecords too.

- **Fields:** title (handle, e.g. `DCM ADR-017`-style within an owning scope). **`rationale` / body is the prose
  ADR narrative — kept first-class; the structure is an *envelope* around it, never a replacement**. The remaining
  fields: question/finding refs, options_considered, decision, action (`answer | clarify | change_spec | defer |
  wontfix`), validation_evidence *(optional — see Note)*, supersedes, provenance (proposed_by: human + model/prompt
  version). **`abstraction_decomposition` is required: the `Data · Policy · Provider` aspects of the decision — the
  three foundational abstractions; SPEC-DESIGN-REQUIREMENTS §29. A record that can't name all three (or mark one
  "n/a, because…") isn't fully scoped.**

- **Relationships:** `decides` → Finding(s) *(future member; M:N — one record closes a class)*;
  `about` → Capability / TaxonomyTerm / spec element (the anchor it justifies); `produces` → a change/proposal
  *(implementation-specific)*; `supersedes` → DecisionRecord.

- **States (curation = ADR status):** `proposed` (drafted) → `under_review` → `canonical` (accepted / the
  authoritative WHY) → re-`observed` if its premises drift; `deprecated`/superseded when a later record replaces
  it (ADR's "never edit, supersede" rule *is* UDLM immutability + `supersedes`).

- **Note (validation is a gate *where applicable*, not universal):** when the decision is testable, it reaches
  `canonical` **only with passing use-case validation** (evaluated against UCs — submitted + generated-with-
  variance — on the same engine that finds gaps). The WHY is *earned, not asserted*. Non-validatable decisions
  (e.g. a naming choice) may be `canonical` without it, preserving compatibility with ordinary ADRs.
  Implementation: `dav/docs/findings-resolution-design.md`; answers the "`depends_on` says *what* but not *why*"
  feedback by making the WHY a first-class, queryable record.

- **Scope & scope-appropriate validation.** A record's anchor places it in one of three scopes (the
  `Data · Policy · Provider` triad), and each reaches `canonical` through *its own* mechanism — there is **no single
  "validation runner"**; validation is the scope's existing machinery:

  - **architecture-scoped** (an ADR; anchor = a foundational/architecture decision) → **use-case / conformance
    validation**.

  - **policy-scoped** (the *why* of a policy) → **Policy-Engine validation + Shadow Mode** (a `proposed` policy
    evaluated against real traffic, never applied).

  - **provider-scoped** (the *why* of a provider / capability adoption) → **attestation verification + conformance**.

  This is **distinct from a *runtime* decision** (a policy firing, a placement / provider selection), which is
  captured as **Audit + field-level provenance** ([Universal Audit](../contracts/universal-audit.md)) — **not** a
  DecisionRecord. A DecisionRecord is the deliberate *why* at **authoring time** (any scope); audit is *what
  happened* at **runtime**. A consuming control plane records its architecture decisions *as*
  architecture-scoped DecisionRecords (its ADRs) per this definition rather than maintaining a parallel form.

> **Fit with the UDLM model (coherence).** The ADR/DR sits cleanly on the substrate: it is `Data` (Knowledge),
> never a Provider/Policy (it may be *about* one); ADR's "supersede, don't edit" **is** UDLM immutability +
> versioning + `supersedes`; ADR status **is** the curation lifecycle; the `Discovered`/`observed` state adds
> *decision-drift* (do the premises still hold?) — a gain, not a clash. One semantic caveat: the four-state names
> carry provisioning connotation ("Requested" ≈ dispatched-to-a-provider), which the Knowledge family reinterprets
> as `under_review` for curated artifacts. No structural incompatibility.

### 4.6 SoftwareImage · SoftwareBillOfMaterials · SoftwarePackage · Vulnerability — the software supply chain
Facts *about* resources: what software each one carries and which advisories affect it. A scanner or a
supplier produces them and the resource estate references them. This is the first **knowledge-domain
ingestion** under this family, and the method is reusable: a discovery avenue → Knowledge classes →
reference edges → a named walk (service-dependencies.md §6.5).

> **The store is the system of record; the record is captured from it and checked against it**
> (row 170). The bill of materials document stays in an SBOM store, and a `SoftwareBillOfMaterials`
> record carries its location and digest. The package list is captured into the record as edges, so
> an advisory reaches every image, host and device by a graph walk. A captured list is only as good
> as its last check: the record's `document_digest` is compared with what the store serves, and the
> record is refreshed on a declared rhythm (`expected_observation`, ADR-048). *Which* store, how
> often it is read and which source wins a disagreement are **operational details each organization
> sets by its own policy**. The store is an Information Provider.

- **`SoftwareImage`** — an OCI image (correlation id: **digest**). *Adopts:* OCI image-spec. A
  `Container` runs it and a `Machine` whose operating system is delivered as an image boots it. Each
  states the digest it runs, so which things run an image is derived by matching digests and no edge
  is stored. The image lists no packages itself.

- **`FirmwareRelease`** — one firmware release (correlation id: **firmware_release**, the maker, model and
  version together). *Adopts:* the Redfish SoftwareInventory vocabulary. It is to a device what a
  `SoftwareImage` is to a `Container`. A switch, a gateway, an access point or a printer states its maker, its
  model and the firmware version it runs. Which devices run a release is derived by matching those
  three values, and no edge is stored (row 177). Twenty devices on one release share one record and one
  bill of materials, and a device that is updated stops matching the old release with no edit to
  either record. Class: `registry/classes/knowledge/firmware-release/_base.yaml`.

- **`SoftwareBillOfMaterials`** — one bill of materials document about one subject. *Adopts:* SPDX and
  CycloneDX (the document, by reference) and the in-toto Statement (its signed form). `describes` →
  the subject: a SoftwareImage, a FirmwareRelease, a Machine, a KubernetesCluster, a NetworkSwitch, a
  NetworkGateway or a BMC, or any other resource that carries software. `contains` → one SoftwarePackage per component
  listed. The subject declares nothing, so a rescan supersedes this record and leaves the subject's
  history alone. A supplier's published document is the canonical record, a scan is the observed one,
  and a difference between them is drift. Class:
  `registry/classes/knowledge/software-bill-of-materials/_base.yaml`.

- **`SoftwarePackage`** — a software component: a library, an application, an operating system or a
  firmware build (correlation id: **purl**). *Adopts:* Package-URL, CPE, and the SPDX/CycloneDX
  component. One record per purl, shared by every document that lists it. Firmware and appliances
  use the `generic` purl type and carry a `cpe`. It names no vulnerability. An advisory's
  `applicability` names it by purl or CPE, and a party's statement about it is a VexStatement (§4.10).

- **`Vulnerability`** — a CVE / GHSA / OSV advisory (correlation id: **id**). *Adopts:* OSV and CVSS.
  Terminal in the chain; the affected walk starts here. `applicability` keeps what each source says
  the advisory applies to, in the source's own words: one entry per source and configuration, each
  naming products by purl, CPE or name, with version ranges as VERS. Where NVD names firmware on
  given hardware, the hardware is kept in `runs_on` (row 179).

- **Lifecycle:** curated upstream (NVD, OSV, the supplier), **`Discovered`** locally. A scanner is a
  discovery avenue and never a provider that realizes anything. A discovered record names its edge
  targets by natural key: `oci_digest`, `firmware_release`, `purl`, `vulnerability_id` (`correlation_ids`,
  RHY-007).

- **Whether a vulnerability is exploited in the wild is derived, not stored** (row 174). Severity says
  how bad a vulnerability could be and not whether attackers use it anywhere. The fact is about the
  vulnerability and never about the estate: it does not say the estate was attacked. A party other than the advisory
  says that, a known-exploited catalog or a vendor, and it changes on that party's clock. So the
  `Vulnerability` record does not carry it (DRV-001). It is the policy fact
  `vulnerability.exploitation` (`registry/taxonomies/policy-fact.yaml`): computed when the answer is
  read, from what the sources read report, with the values of the SSVC Exploitation decision point.
  No report means the fact is absent, and absent is never read as "not exploited". A decision keeps
  the value it used in its audit snapshot (policy-contract §7.5). The catalog is an Information
  Provider, as the store is.

- **Edges** are `edge_type: references`. They order nothing, so they stay outside a shutdown or a
  rebuild sort. Read in reverse they answer what an advisory reaches. That path is the `affected`
  walk; `registry/walks.yaml` is its single source and the diagram restates it (service-dependencies.md
  §6.5, DEP-019):

  ```
  Vulnerability ⇒ same purl or CPE (derived) ⇒ SoftwarePackage ← contains ← SoftwareBillOfMaterials
  Vulnerability ← about ← VexStatement → concerns → SoftwarePackage
      → describes → SoftwareImage ⇐ same digest ⇐ Container, Machine   (derived, not stored)
      → describes → FirmwareRelease ⇐ same maker, model and version ⇐ NetworkSwitch, NetworkGateway,
                                                 WirelessAccessPoint, Printer   (derived, not stored)
      → describes → Machine, KubernetesCluster, NetworkSwitch, NetworkGateway, BMC
  ```

- **States:** `proposed` → `canonical`; established at setup and governed thereafter.

### 4.7 Pattern
A pattern to follow — the reusable "what a thing of this kind IS" at type level: Antipattern's
twin, positive polarity. ADR-033 places Pattern in Knowledge as a **definition** — the first of the
Pattern → Template → System chain's two definition tiers, where a Pattern leaves parts open and a
Template has cut them. ADR-033 also deliberately deferred the schema implementation "unless a use
case pulls it in". The pull arrived: an external field-device fleet adopter models "what a field device of role X is"
(the capabilities a role requires, the shape a season build asserts) as reusable role
definitions, exactly this member.

- **Fields:** name (handle), description, why (the outcome the pattern serves), pillar,
  domain — Antipattern's field shape at positive polarity.

- **Relationships:** `related_to` → TaxonomyTerm / Capability (the capabilities the pattern
  requires or asserts); a Template (ADR-033) `refines` a Pattern — a reference between two
  definitions, so one Pattern yields many Templates.

- **States:** `proposed` → `canonical`; `deprecated` when superseded.

### 4.8 SovereigntyZone
What a coined zone name means jurisdictionally. The accreditation side speaks ISO 3166
(`scope.geographic_scope`); the entity side carries `sovereignty.zone`, a coined label such as
`eu-west`. Nothing connected them, so the §3.8 residency-subsumption rule had nothing to evaluate.
A zone declares the jurisdictions it spans in the accreditation's own vocabulary, which turns that
match from an assumption into a computation. Knowledge rather than Resource because a zone is
declared, curated and never realized by a provider — the Vulnerability shape: a structured record
whose truth is held by the party that declares it.

- **Fields:** jurisdictions (ISO 3166-1/3166-2, required and non-empty), regimes (supranational,
  e.g. EU), description. **Physical location is deliberately absent** — that is `Location`,
  and it does not cross a peer boundary.

- **Relationships:** cited by a realized entity's `sovereignty.zone`; matched against an
  accreditation's `scope.geographic_scope`.

- **States:** `proposed` → `canonical`; established at setup and governed thereafter.

### 4.9 TestEvidence
The evidence one test provides about a subject — any test, from any suite, in the result format the
suite already emits (CTRF or JUnit). A suite that checks a vulnerability binds at the Type
`TestEvidence.VulnerabilityCheck`. Class: `registry/classes/knowledge/test-evidence/_base.yaml`.

- **Fields:** test_id, subject_ref, category, result, job_ref, file_path, file_digest, scope.

- **Relationships:** `references` → Job (`produced_by` — the run that executed the test).

### 4.10 VexStatement
One party's statement about one vulnerability in one package version, in its own words (row 179).
A supplier's VEX, an SBOM store's finding and a test harness's result are each one. The party's
statement is drafted (the intent record); product security confirms it (the realized record). Class:
`registry/classes/knowledge/vex-statement/_base.yaml`.

- **How a package and a vulnerability are linked.** There is no stored edge. Where the estate
  makes the link, it is derived: the advisory's `applicability` names a product by purl or CPE, and
  the package states the same one. Where another party made the link, it is a statement naming
  that party. A product named by name alone is never joined by the walk. A matcher that links
  one by name says so in a statement, with itself as the party.

- **It records what was said and decides nothing.** `source` holds who said it and the format
  (the CVE record, NVD, CSAF, OSV, OpenVEX, CycloneDX or SPDX). `source_status` and
  `source_justification` keep the party's own words. `status` carries one of the four shared VEX
  statuses where the party's status is one of them. Whether a version falls in a source's range,
  and whether a running thing is exposed, is a policy's answer over these facts
  (policy-contract.md). Two estates can read the same facts under different rules.

- **One statement per party.** Two parties saying different things about one pair make two
  statements, and both are kept.

- **Fields:** vulnerability_ref, software_package_ref, source, source_status, source_justification,
  status, justification, status_notes, evidence_refs.

- **Relationships:** `references` → Vulnerability (`about`), → SoftwarePackage (`concerns`),
  → TestEvidence (`rests_on`).

- **States:** `proposed` (drafted) → `canonical` (confirmed); `deprecated` when superseded.

## 5. Relationship graph (summary)

```
   Assessment/Finding ──surfaces──► Capability ──normalized_to──► TaxonomyTerm ◄──parent── TaxonomyTerm
        (future)                       │  ▲                            ▲
                                       │  └──depends_on (Capability)   │ resolves_to
                                  required_by                          │
                                       ▼                            Alias
                                   UseCase (future)        Antipattern ──related_to──► TaxonomyTerm / Capability
```

## 6. Future members
`Gap`, `Assessment`, `Finding`, **`Resolution`** extend this family as the first implementation's UDLM-conformance
expands beyond the capability catalog (the pilot). Each follows the curation archetype and
the universal contracts; all remain universal definitions, free to use by any implementation.
(`SoftwareImage` / `SoftwareBillOfMaterials` / `SoftwarePackage` / `Vulnerability` have landed — §4.6.)

> **`Finding` / `Resolution`** arrive with the **Findings & Resolutions** implementation
> (`dav/docs/findings-resolution-design.md`): a `Finding` is an externally-surfaced observation about the
> architecture (a review comment, a gap, an assessment finding); a `Resolution`/**`DecisionRecord`** (§4.5, defined
> now) is its validation-backed, capability-anchored answer — the **WHY**. Together they make this family the
> substrate's system of record for *why the model is the way it is*.
