# UDLM Registry — Versioning & Compatibility Policy

UDLM versions two things independently. Getting this separation right is what lets the spec
evolve without breaking the registry, and lets a resource type evolve without a spec bump.

## The two axes

| Axis | What it versions | Scheme | Rule |
|---|---|---|---|
| **SPEC** | the UDLM meta-model: this meta-schema, the contracts, four-state lifecycle, identifier scheme | `MAJOR.MINOR` semver | Peers conformant to the same **MAJOR** are wire-compatible (CONFORMANCE.md §9). Cross-major interop = support both majors concurrently. |
| **ENTITY** | each Resource Type Specification | `MAJOR.MINOR.REVISION` | Immutable once published; any change publishes a new version. |

**The binding:** every entity declares `conforms_to: udlm/<spec MAJOR.MINOR>` — its `apiVersion`.
That tells the registry which meta-schema version validates it. Downstream, **constraint
profiles / catalog items (E1)** and **realized instances (E5)** pin the *entity* version they
were built from, so drift is measured against the exact contract that produced them.

**The publish law (ADR-051), stated beside the rules it completes:** a published
(identity, version) pair is immutable. Any content change — semantic, doc-only, anything —
ships at least a REVISION bump; publishing different bytes under an already-published pair is
refused (`tests/check_identity_integrity.py` R2, via the pin manifest). A class is published only at
the release cut: until then a changed class keeps its version, marked `unreleased: true`, and is not
published (row 205, "Versions are assigned once, at the release cut"). The bump *size* is
classified by the entity-semver table below; the bump *existence* is this law.

## Spec status — `udlm/1.0`, release candidate

**The UDLM spec is `1.0`, tagged `udlm/1.0-rc1` on 2026-11-04** (lockdown plan rulings 1 and 6;
register row 163). `udlm/1.0` follows after 30 days with no breaking change to a stable part and
the conformance suite green, on the maintainer's go.

**What 1.0 promises, and what it does not.** 1.0 fixes the framework: the two version axes and
the publish law in this document, the four records and the class tiers, the conformance suite
(`CONFORMANCE.md`), and the graduation ladder (`docs/spec/governance/graduation.md`). It does not
declare any part stable. Every part is `experimental` in `registry/stability.yaml`, by ruling:
stability is earned by use and validation (row 144), never declared. The same-MAJOR
wire-compatibility promise below applies to a part once it is `stable`; an experimental part may
change in a MINOR without a deprecation window, and the manifest says which is which. A breaking
change to a stable part warrants `2.0`; there are no stable parts yet.

**Who confers `1.0` (maintainer ruling 2026-10-28, amending 2026-07-27):** the maintainer cuts it,
on the lockdown plan in [`UDLM-1.0-LOCKDOWN.md`](UDLM-1.0-LOCKDOWN.md). The July ruling made 1.0
something engineering acceptance confers (#217). Since then the decisions were ratified row by row
in the register (47 of 49 ADRs Accepted), and the estate consumed the model end to end as its proving
ground. That is the acceptance the July ruling asked for. #217 closes with the cut.

**The pre-1.0 bump floor (one rule, gate-enforced):** a MAJOR-classified (breaking) change is
accepted under a **MINOR** bump until 1.0 — never under a REVISION. This is exactly what
`tests/ci_compat_gate.py` enforces ("MAJOR relaxed to MINOR"); any prose stating the bump a
breaking change requires must cite this floor, not post-1.0 MAJOR semantics. Bumping an entity
to `1.0.0` is never the remedy for a breaking change — 1.0 is earned by the stability
commitment above, and an entity crossing it enters the strict regime.

### Cutting the spec `0.1 → 1.0` — the mechanical procedure

The 1.0 exit criteria are enumerated in [`UDLM-1.0-LOCKDOWN.md`](UDLM-1.0-LOCKDOWN.md) §6
(succeeding `UDLM-0.1-SCOPE.md` §5). Once they are met,
declaring 1.0 is a **repo-wide, mechanical re-stamp** — not a redesign:

1. **Re-stamp `conforms_to`** on every type spec, schema, and instance: `udlm/0.1 → udlm/1.0`.
2. **Re-mint each `$id` spec-segment** to match (`.../udlm/0.1/... → .../udlm/1.0/...`).
   `tests/validate_registry.py` enforces `$id` spec-segment == `conforms_to`, so 1 and 2 move together
   or CI fails.
3. **Bump the meta-schema `$id`** (`resource-type-spec.schema.json` and the record schemas) to `udlm/1.0`.
4. **Entity versions do NOT rebase.** `conforms_to` is the SPEC axis; the per-entity `version` is the
   independent entity axis (the two-axes rule above). A type at `0.6.0` stays `0.6.0` under `udlm/1.0`.
   A class version is meaningful only within its spec major: `Machine 2.4.1` under `udlm/0.1` promises
   nothing beyond `0.1`, and the same number under `udlm/1.0` enters the strict regime from the tag
   (ruling 2026-10-28, #645). Rename-driven MAJOR bumps before the tag are history, not a stability claim.
5. **Tag `udlm/1.0-rc1`, hold 30 days.** A release candidate first (ruling 2026-10-29): 1.0 follows
   only after 30 days with no breaking change to a stable part and the conformance suite green; a
   breaking change restarts the clock.
6. **Tag the repo `udlm/1.0`** on the maintainer's go, recorded as a register row. From this tag,
   "same SPEC-MAJOR = wire-compatible" becomes a binding promise for stable parts; the next breaking
   spec change is `udlm/2.0`.

This is deliberately deferred until the exit criteria pass — re-stamping early would spend the 1.0
compatibility promise on an unfinished surface.

## Lifecycle vs. maturity — two independent axes

A definition has two orthogonal signals; don't conflate them into one field:

- **Lifecycle = `status`** (`active | deprecated | retired`) — where a *published* version sits in its
  life. This is the meta-schema field.
- **Maturity / stability = the version itself** — `0.x` is pre-stable (experimental/incubating), `1.0`
  is the earned-stable milestone. This is exactly the **Kubernetes** model (maturity rides the version —
  `v1alpha1` / `v1beta1` / `v1` — while deprecation is tracked separately), not a second status enum.
  So "how baked is this?" is read from the version, and a thing can be `active` **and** still `0.x`
  (active-but-not-yet-stable) without overloading `status`.
- **Review stage** (`developing` / `proposed` / accepted) is a **third** thing — the governance
  *workflow* an artifact moves through on its way into the registry (`docs/spec/governance/registry-governance.md`
  §3). It is **not** a `status` value: a definition only appears in the validated registry once accepted
  (`status: active`). Don't put review states in `status`.

- **Stability marker = `stability`** (`stable | experimental`), on every schema, class and contract
  (ruling 2026-10-29, `UDLM-1.0-LOCKDOWN.md` §1 ruling 4). Only stable parts carry the 1.0 promise;
  an experimental part may change in a minor without deprecation. Stable is earned, never declared:
  a part is stable once a running implementation has used it and the conformance suite has judged
  its records (row 144); until then it is experimental. The steps between, and what each needs,
  are `docs/spec/governance/graduation.md` (GRD-001 to GRD-006, row 145). Seven of the nine specs
  studied declare stability this way. The manifest is `registry/stability.yaml`, one row per part, gated by
  `tests/check_stability.py`; a third value, `reference`, marks a document that states no rule.

## Entity semver — what bumps what

| Change | Bump |
|---|---|
| Add an **optional** field; add an **output**; add a relationship; **loosen** a numeric/string range | **MINOR** |
| Add an **enum value** to a field marked `x-extensible-enum: true` | **MINOR** |
| Add an **enum value** to a closed (unmarked) enum — consumers that exhaustively switch on values break (Kubernetes api_changes rule) | **MAJOR** |
| **Remove/rename** a field; make an existing field **required**; **narrow** validation (tighter enum/range); remove an output/relationship; change `entity_type`/`portability`/lifecycle | **MAJOR** |
| **Change a field's declared `type`** (string→object, integer→string, …) — every existing instance of the field is invalidated | **MAJOR** |
| Narrow a class element's **scope** (Base→Type, Type→Provider) — the derived portable surface of every carrier shrinks, even with no schema-shape change (ADR-045) | **MAJOR** |
| Docs, descriptions, metadata, non-semantic edits | **REVISION** |

A **MAJOR** bump is a breaking change: the prior version moves to `deprecated`, and the new
version's `deprecation`-linked predecessor MUST carry `migration_guidance`. Consumers pinned to
the old major keep working until it is `retired`.

## Deprecation lifecycle (universal model, docs/spec/foundations/layering-and-versioning.md)

```
active ──► deprecated ──► retired
```
- `deprecated` versions still resolve and still serve pinned consumers; they carry
  `deprecation.{date, reason, replacement_uuid, migration_guidance}`.
- **Deprecation window (K8s-informed):** a `deprecated` major is supported for a published
  minimum window before `retired`, so consumers have a real migration runway. Don't retire under
  anyone still pinned without that window.

## Version conversion (K8s-informed)

Multiple entity versions can be live at once. When a consumer pins `vN` but a provider
implements `vM`, conversion is **schema-declared and lossless within a major** (a MINOR adds only
optional/widened fields, so up/down-conversion is mechanical). Cross-major conversion requires an
explicit, declared mapping — never an implicit guess. This mirrors Kubernetes' storage-version +
conversion model: one canonical version per major, declared conversions between the rest.

## Registry resolution

**Scope: the consumer edge.** Version constraints govern how *consumers* — estate records,
downstream registries, external tooling — reference registry entities. **Inside the registry,
none of this applies to class references** (ADR-045): a Type or Provider Class references its
parent by handle only and compiles against the release's current version; the registry ref
(commit) is the sole intra-registry pin. A subclass bumps only when its parent's change affects its compatibility; see the next section. The revision store behind consumer pins is the
registry's git history. A `thing@version` or `thing@sha256:<hex>` pin (ADR-051) resolves within
the registry ref (or ref range) the consumer declares it consumes. That is how a pin can be
legally *behind* the current ref, while a pin resolving in no declared ref is refused as unknown.

- Reference a type by `resource_type` + a version constraint: exact (`1.2.0`), minor-floating
  (`~1.2`), or major-floating (`^1`). Default resolution returns the latest **active** version
  satisfying the constraint.
- `deprecated` versions resolve only to consumers that pin them; `retired` versions do not resolve.

## Versions are assigned once, at the release cut

Register row 205 (2026-12-14) sets when a class gets a new version. It supersedes the cascade of
row 171 (a parent's bump forced the same level on every child).

- **A branch carries no version numbers.** A class, or any other versioned document (a policy, a
  profile, the edge and walk registries), that changes keeps its last published version and is marked
  `unreleased: true`. The pin manifest records no digest for it, and the site never serves its
  bytes, so its changed content never claims the published number it still names. Where upstream
  published that number, the site serves upstream's bytes for it (row 206). A document new on the
  branch starts at `0.1.0`, also marked `unreleased: true`.
- **A branch is a minor lane.** It may hold anything additive or new, and a breaking change only as
  its non-breaking half: the new form lands, and the old form stays accepted. A removed field comes
  back as an optional field marked deprecated; an old edge form stays a deprecated alias
  (`registry/edge-types.yaml`, `deprecated_forms`); a field the branch adds is optional until the
  major. The removals wait for one major later (croadfeldt/udlm#72 lists them).
  `tests/check_upstream_compat.py` compares every served spec with upstream's, constraints and edge
  cardinality included, and refuses a break that nothing covers, except the few listed there as
  awaiting a ruling or accepted by Chris for the push. `tests/check_upstream_documents.py` validates upstream's own documents with the
  branch's schemas and refuses a failure it does not list.
- **The cut assigns one bump per class.** Each changed class takes one bump from its published
  version, sized by the entity-semver table above for everything that changed since then. A fork
  that re-syncs adopts the numbers the cut assigned.
- **A subclass bumps only when its parent's change affects its compatibility.** A required field
  added or a field removed does. An optional field added to `Machine` does not bump `Machine.VM`.
  A served spec compiled from an unreleased ancestor is marked `unreleased: true` too, so the cut
  sees that it changed and sizes its bump by what the change does to it.
- **Each descendant version names one version of every ancestor.** The served spec records them
  in `compilation_provenance.sources`. A consumer can tell what `Machine.VM` at a given version
  accepts without knowing a registry commit.
- **A class inside the registry still does not pin its parent.** Siblings always share one
  version of their Base. That is what keeps a record portable between them.
- **A provider's bound version is its statement of support.** A provider registers a class at a
  version (`class_binding`: `fqn` plus `version`). That says it honours every element of the
  class at that version, ancestors' elements included. A provider that cannot yet honour a new
  element stays bound to the earlier version until it can.
- **Fit is a comparison.** Within one major of the Base, a record fits any provider whose bound
  version carries every element the record states. Across a major it needs a declared conversion
  ("Version conversion" above).
- **The compat gate checks the served specs.** `tests/ci_compat_gate.py` compares every changed
  spec under `registry/generated/` with its version on the base branch. One pass covers a class
  and every class beneath it. It skips an unreleased spec, which declares no bump.

**What CI refuses.** Each line is a check in `.github/workflows/validate.yml`.

| Refused | Rule | Check |
|---|---|---|
| A served spec whose change is bigger than its declared bump, or whose version went backwards | `REG-011` | `tests/ci_compat_gate.py` |
| A provider binding with no version | schema | `registry/provider-registration.schema.json` |
| A provider binding to a version the registry never published | `REG-014` | `registry/tools/validate.py` |

Row 205 moved two of row 172's checks to a later batch: a descendant left behind its ancestor
(`REG-017`, now superseded) and a provider registration that changed a binding without a bump of its
own (`REG-018`). Neither runs in CI. Two more things are stated and not yet checked. A binding for a Process-family class carries no version
(`execute_workflows.supported_definitions` is a list of names). Nothing compares a record with a
provider's bound version at placement; that belongs to the control plane.

**Where the pin is.** A class holds no pin. A provider's pin is the `fqn` and `version` in its
registration, and it moves when the provider re-registers.

| Example | What it shows |
|---|---|
| `registry/examples/example-provider-binds-a-type.yaml` | A provider with no Provider Class binds `Machine.VM` at a version. |
| `registry/examples/example-provider-binds-a-provider-class.yaml` | A provider with data of its own binds its Provider Class at a version. |
| `registry/examples/example-provider-raises-a-binding.yaml` | A provider that stayed on `NetworkGateway` 0.9.2 takes up 0.10.0, and its registration goes 1.0.0 to 1.1.0. |
| `registry/examples/must-reject/042-provider-binding-with-no-version.yaml` | A binding that names no version is refused. |
| `registry/examples/must-reject/043-provider-binding-to-an-unpublished-version.yaml` | A binding to a version the registry never published is refused. |

**How a cut sizes a subclass.** Suppose the branch adds an optional element to `Machine` and a
required one to `Machine.VM`. Both are marked `unreleased: true`, and so are the served specs of
`Machine.BareMetalHost` and `Machine.LPAR`. At the cut, `Machine` takes a minor for its own change and
`Machine.VM` takes the bump its required element calls for. `Machine.BareMetalHost` and `Machine.LPAR`
gain only an optional element, which does not affect their compatibility, so they do not bump.

## Identity, version, digest

Three fields, three jobs — never one field doing two (the Kubernetes
`uid`/`generation`/`resourceVersion` split):

- **UUID = identity.** The uuid names the thing, is frozen at creation, and is never reused.
  No edit ever changes one; nothing about content is inferable from one.
- **Version = the compat contract, under the publish law.** The bump table above is
  unchanged; in addition, **(identity, version) is immutable once published** — any content
  change ships a version bump (≥ REVISION), and republishing an already-published
  (identity, version) with different bytes is refused (the npm publish law).
- **Digest = change transparency.** sha256 over the RFC 8785 (JCS) canonical form of the
  parsed document (JSON and YAML digest identically). Artifacts never carry their own digest
  (the OCI referrer rule): digests live in the generated
  [`pin-manifest.json`](pin-manifest.json), provenance blocks, attestations, and promotion
  evidence.
- **Pins are `thing@version` (human-legible) or `thing@sha256:<hex>` (exact),** both
  first-class; a profile may require digest pins (fsi).
- **Two document families.** Mutable-in-place documents (type specs, providers, policies,
  profiles) keep their uuid and bump their version on edit. Immutable record streams
  (decision records, layers, audit records, accreditations, regeneration manifests,
  finding-routing records) change by publishing a **new record** (new identity uuid) with
  `supersedes` naming the predecessor; editing or deleting a published record is refused.

Gate failures (`tests/check_identity_integrity.py`): a changed mutable document whose uuid
moved or whose version did not; a republished (identity, version) with different bytes; an
edited or deleted immutable record; a changed nested provider/capability identity.
`registry/tools/generate_pin_manifest.py --check` holds the manifest current and append-only.

### The one re-baseline: row 190

Row 190 gave every served URL its file extension (`…/Machine.VM/2.9.0` became `…/Machine.VM/2.9.0.json`)
and moved six meta-schema `$id`s under the spec segment. A `$id` is part of a document's bytes, so the
rewrite changed the digest of every class and of every record that carries a `type_ref`. It was done
once, before udlm.dev served anything, as a **re-baseline**, not as hundreds of version bumps:

- **Unsealed documents keep their identity and version.** The identity gate and the pin manifest accept
  a changed digest only where undoing the row-190 rewrite on the new bytes reproduces the recorded
  digest (`registry/tools/served_url.py`, `before_row_190`). Any other change in the same document
  still needs its bump. Each re-baselined manifest row keeps the old digest in `rebaselined_from`.
- **Sealed records are re-issued, not re-baselined.** A seal is a promise about bytes, so a sealed
  record the rewrite touched got a new id, `supersedes` naming the old one, and a new seal whose
  `previous` is the old head, exactly as a spec cut re-issues records.

This is not a precedent. Every later change to the URL form, or to anything else inside the bytes,
follows the publish law above. The exemption is inert once the base carries the new form: undoing the
rewrite on a document that already has it cannot reproduce a digest the base recorded.

## Pre-1.0 versioning discipline

While the spec is `0.x` the surface is still being **defined**, so changes are *expansion of the v0.x
surface*, not refinement of a released contract (see "Spec status" above).

**Pre-1.0 we do NOT follow the full versioning rules above.** Those rules (MAJOR for breaking changes + deprecation window) are the *post-1.0* discipline that protects consumers
pinned to a released contract — which don't exist yet. While `0.x`:

- Versions still **advance** (we bump the REVISION) so a reader can tell a definition changed, **but a
  `0.x` REVISION/MINOR MAY carry backward-incompatible (breaking) changes** that post-1.0 would require
  a MAJOR + deprecation. No deprecation ceremony is performed pre-1.0; the version bump and the
  compat gate's priced diff are the record of the change.


## Serialization — JSON **and** YAML, natively

The normative *model* is JSON Schema 2020-12; the *serialization* is not privileged. A registry
document MAY be authored in **JSON or YAML** — they parse to the same document and validate against
the same meta-schema. In practice the authored surface (`registry/classes/`) is YAML and every
served spec (`registry/generated/`) is JSON — the same document either way. JSON is the canonical
*wire/interchange* form (schema-sharing); YAML is offered for authoring ergonomics. Tooling
(`tools/validate.py`, `tools/compat-check.py`) loads both.

## Enum extensibility

Adding an enum value looks additive but breaks consumers that exhaustively handle known values
(adopted from the Kubernetes API-change rules, where even enum additions are classified
backward-incompatible unless the field is documented as extensible). A type spec opts a field
into open-world semantics by annotating it `x-extensible-enum: true` next to the `enum` —
consumers of such fields MUST tolerate unknown values. Unmarked enums are closed: additions are
MAJOR.

