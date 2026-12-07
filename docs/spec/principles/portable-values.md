# Portable-value discipline (PVD)

The home of the **PVD** rule family (ADR-037). A sibling of the outward/inward tenets — **T5** (adopt external
standards by reference, don't re-express) and **T7** (reduce to an existing mechanism) — aimed at *how a
portable value is shaped*: **reference what the model already owns; don't restate it inline.** Whether the
"what" is a *vocabulary* (PVD-001) or a *standard/type shape* (PVD-002), a value that a provider naturalizes or
that must federate across providers is not written as a free string or an inline copy.

This discipline is load-bearing for portability — the project's reason to exist — so it is enforced,
not advised: the automated gate is `tests/check_portable_values.py` (`PVD-001`), CI-wired. It fails a
NEW free-string selectable value; the set present when it landed is triaged in
`tests/portable-values-baseline.yaml`, where each entry is either a real finding needing a
vocabulary or a value the name heuristic could not tell from one.

## Rules

| Rule | Statement |
|---|---|
| `PVD-001` | **Free-string vocabulary is a finding.** A value chosen from a set — provider-advertised, standardized, or requirement-satisfiable — MUST take one of three forms. The first is a `data_reference` to a `reference_data` kind (register row 012 — a data reference is uuid-authoritative and version-pinned; layering §3.7). The second is a bounded **codelist** (`enum`, or an adopted-standard codelist, T5). The third is a **requirements descriptor** the provider matches. An unconstrained string for such a value is non-conformant. *Out of scope (legitimately free):* human names/descriptions/handles; opaque provider-reported ids in `outputs` / discovered state; values already constrained to an adopted format (FQDN/RFC 1035, CPE). *Admission path:* PVD-001 is the **destination** discipline — an admission-time string reaches it via the vocabulary-intake ladder (`docs/design/vocabulary-intake-ladder.md` / ADR-039: match/mint/promote, profile-priced); strictness gates *minting*, never *matching*. |
| `PVD-002` | **Inline re-expression is a finding.** A field MUST NOT restate, inline, the body of an **adopted standard** (adopt it by reference — T5) or the **shape of a referenceable resource type** (bind it by a reference or a relationship edge — T7). The reference is register row 025's: a resource reference follows AEP-124 and resolves at reserve. Duplicating a shape the model already owns is non-conformant even when no free string is present. |

## Selection rule (which of the three, for PVD-001)

- **Reference** — when the vocabulary is itself portable: a first-class type/catalog the provider advertises, whose *identity* is portable (e.g. `os_image` keyed to an adopted OS-identity standard, ADR-035).
- **Requirement** — when the candidate set is inherently **vendor-native** (storage classes: `StorageClass` adopts Kubernetes and does not port). State the requirements (tier / IOPS / durability / …); the provider matches; the chosen native class is a realized fact, never portable intent (ADR-036).
- **Codelist** — for a small, neutral, bounded set (`enum`, or an adopted Tier-1 codelist).

Do not default to "reference": a reference to a *non-portable* type just relocates the leak — that is the trap
PVD catches.

## The three shapes, applied per element

A class author decides per element how its values are governed. Three shapes; the selection rule above
says which.

| Shape | Form on the element | Use when | Adding a value |
|---|---|---|---|
| **Governed reference** | `values.reference_data_type`, or a `data_reference` schema | the valid set is owned by an authority, changes over time, and each value carries structured data (a location, an OS image, a network zone, a storage tier) | add a term to the reference data; no class change |
| **Codelist** | `enum` (an adopted codelist by `$ref` where a standard has one) | the values are intrinsic to the class (an access mode, a protocol, a topology) and do not depend on what an organization has approved | a class version |
| **Free text** | `pattern`, or no constraint | genuinely non-referential text: names, descriptions, labels, provider-reported identifiers | — |

A provider narrows a codelist or a range on its Provider Class through `supports` and never widens it
(class-tiers §5.1). Reference data follows the same lifecycle, authority and versioning as classes do;
the authority that curates a vocabulary is the authority on what values are valid for every element that
references it. Moving an element from a codelist to a governed reference is a MINOR change.

## Enforcement

- **Automated** — `tests/check_portable_values.py` (`PVD-001`, CI-wired) flags a class element that
  is a bare string with no `enum`, no `$ref` and no `values.reference_data_type`, unless its name is
  one the rule puts out of scope. It scans the classes under `registry/classes/` only. Instances,
  layer-contributed `fields` and examples are a review check. `PVD-002` — a `spec` object whose field-set substantially overlaps an adopted-standard
  body or a referenceable type's shape — is not automated; it is a review finding.
- **Judgment** — the review sweep checks the same, plus the generalizations recorded in ADR-038: *one canonical
  mechanism & notation* (no parallel selector/filter/query construct; identity dotted, address/selector URL),
  and *reference-discipline in data, not just definitions*.

Related: ADR-035 (reference-vocabulary portability), ADR-036 (storage requirements), ADR-037 (this family's DR),
ADR-038 (the scoped-Class paradigm these apply under), core-tenets T5/T7.
