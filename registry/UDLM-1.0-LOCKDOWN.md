# UDLM 1.0 — Lockdown plan

**Normative** — how UDLM gets from `udlm/0.1` to the `udlm/1.0` tag (register row 127).
**What this settles:** what 1.0 promises, what has to change before the tag because it would
cost a 2.0 afterwards, what waits for 1.x because it only adds, and the order the work lands in.
It replaces the exit criteria in [`UDLM-0.1-SCOPE.md`](UDLM-0.1-SCOPE.md) §5.

## 1. Three rulings (maintainer, 2026-10-28)

1. **The maintainer cuts 1.0.** In July, 1.0 was to be conferred by an engineering review (#217).
   Since then the register has accepted 47 of 49 ADRs one row at a time, and the estate has used
   the model end to end (rows 082–125). That is the review. #217 closes when 1.0 is tagged.
2. **The conformance suite is the existing checks, packaged.** The record checks in `tests/` and
   the examples in `registry/examples/` become suite `1.0.0`: one command anyone can run against
   their own records, versioned with the spec, named in `CONFORMANCE.md` §8. The HTTP-level
   checklist (§6) comes in 1.x; a 1.0 declaration says so. The estate's records are the first run.
3. **Class versions stay as they are** (#645). `conforms_to` says which spec a record follows;
   `version` says which revision of the class. A class version only means something inside its
   spec major, so `Machine 2.4.1` promises the same under `udlm/1.0` as it did under `0.1`.
   `VERSIONING.md` says so (the cut procedure, step 4). No `type_ref`, pin or estate record changes.

Three more, from the research in [`docs/research/udlm-1.0-research.md`](../docs/research/udlm-1.0-research.md)
(maintainer, 2026-10-29). These set up the framework; none of them says we are there yet.

4. **Every part is marked stable or experimental.** Seven of nine specs studied declare stability
   per component, and ship 1.0 with the unsettled parts marked experimental rather than waiting for
   them. UDLM does the same: each schema, class and contract carries a `stability` marker, and only
   stable parts carry the 1.0 promise. WP0 added the manifest and its gate
   (`registry/stability.yaml`, `tests/check_stability.py`); no part is stable yet (ruling 7).
5. **One production deployment, stated honestly.** The estate runs the model end to end and passes
   suite 1.0.0; the conformance declaration says it is the authors' own deployment. Two independent
   implementations is the IETF and W3C floor; UDLM does not claim that level and says so.
6. **A release candidate with a 30-day hold.** When the exit criteria hold, the repo is tagged
   `udlm/1.0-rc1`. 1.0 is tagged only after 30 days with no breaking change and the suite green;
   a breaking change restarts the clock (OCI's rule). The maintainer's go is recorded as a register
   row. The repo was tagged `udlm/1.0-rc1` on 2026-11-04 (row 163: 1.0 is cut as a release
   candidate that declares no part stable).

Two more (maintainer, 2026-11-03), on what stable means and how a part earns it.

7. **Nothing is stable until it is used and validated** (row 144). A part is stable
   once a running implementation has used it and the conformance suite has judged its records.
   Until then it is experimental, whatever it looks like on paper. Every part is experimental
   today; the stable list is earned one part at a time, by a register row each. The 1.0 tag
   covers the stable parts at that time, and the maintainer decides when that set is enough.
8. **A part graduates by a ladder, not by a declaration** (row 145). Three
   stages: experimental, candidate, stable. Candidate needs a worked record, a must-reject case for
   every rule it carries, readable text, no open blocker, and a register row. Stable needs 90 days
   as a candidate with no breaking change and a conformance report from a running implementation
   that judged at least ten of its records. The ladder is `docs/spec/governance/graduation.md`.

## 2. What 1.0 means

**The definition.** UDLM 1.0 is the point where the record contracts and the class grammar become
a promise: within 1.x nothing stable is removed, renamed or narrowed; additions are minor bumps; a
breaking change is 2.0. Every schema, class and contract is marked stable or experimental; only
stable parts carry the promise, and experimental parts may change without notice. Stable is
earned by use and validation, never declared (ruling 7). 1.0 is reached
from a release candidate that has held with no breaking change for 30 days and has passed conformance
suite 1.0.0 against at least one production deployment. The maintainer ratifies the cut in the
register. A stable element is removed only in a major, after at least one minor as deprecated;
peers get six months' notice before an old major is dropped.

This matches what the field does. 1.0 is a compatibility promise, not a completeness claim (8 of
9 specs shipped with parts left out). Stability is per component (7 of 9). A candidate stage with
a minimum hold is near-universal (8 of 9). Nobody promises compatibility across majors (9 of 9).
Where UDLM is stricter: a conformance suite is a gate (3 of 9). Where it is weaker, and says so:
one deployment by the authors, where the IETF and W3C floor is two independent implementations.

From the tag, any two implementations on the same spec major can exchange records
(`VERSIONING.md`, `CONFORMANCE.md` §9). To keep that true:

- Record schemas (`state-record`, `entity-view`, `composition-record`, `decision-record`, audit
  and ledger records) and `common-elements` only gain things; nothing is removed or renamed.
- The class grammar (`class.schema.json`), the served specs under `registry/generated/` and the
  three class tiers (ADR-082) only gain things. A breaking change to one class is that class's
  own major bump.
- Every rule ID in `rule-id-registry.yaml` keeps its meaning. A rule is retired by deprecation,
  never by editing it in place.
- The integrity chain (`sha256_jcs`; `sha256-jcs` still reads as history, row 121) and the
  identifier scheme (v7 record ids, v4 entity ids) do not change.
- Breaking any of these means `udlm/2.0`.

Not promised at 1.0: anything marked experimental, the HTTP binding (§6), the profile set (moving
out, #488), and everything in §4.2.

## 3. The freeze

From the day this document merges:

- Nothing new lands in 0.1 except the blockers in §4.1. A new idea becomes an issue labelled
  `1.x` and waits.
- A blocker is anything that would be a breaking change after the tag **in a part that will be
  stable**. That means a rename; a field removed, narrowed or made required; a closed list of values
  that is not settled; or a wrong default. It also means a rule the spec states that no schema
  carries, or a decision the spec claims that nothing implements. A part that is not settled can instead ship marked experimental
  (ruling 4); WP0 decides that per row and records it.
- Adding things (an optional field, a class, an edge, an output) is never a blocker. Adding is no
  harder after 1.0, so it waits.
- A class whose own version is `0.x` takes a minor bump for a breaking change, before and after
  the tag; a class at `1.x` or above takes a major (`registry/VERSIONING.md`, "Classes still at
  `0.x`"; 12-04 sweep ruling 28).
- Additive work raised during the freeze goes up as a draft PR that says it is waiting on this
  section, until the maintainer rules on it (first case: volume replication, #689).

## 4. The open issues (90 on 2026-10-28), sorted

One decision per kind of problem, the way the field sweep worked (row 108). Each row says why.
WP0 sorted §4.1 by the stability manifest: a row stays a blocker if its part is stable at 1.0;
eleven rows moved to §4.2 because their part is experimental.

### 4.1 Blockers — must land before the tag

| # | Problem | Why it cannot wait | Package |
|---|---|---|---|
| #641 | 36 enum values are not snake_case | renaming later is breaking; adopted code lists keep their spelling and say so | WP1 |
| #678 | the decision-record ladder is uppercase; composition and curation_state are not | one ladder with two spellings; renaming later is breaking | WP1 |
| #351 | rebuild lineage: RHY-005 names fields no schema has | a rule no schema carries cannot be certified | WP2 |
| #352 | reduction disclosure: the portable element (listing the paths waits for 1.x) | same | WP2 |
| #353 | zero-output classes are exempted by a hand-kept list, not a marker in the schema | the marker changes the grammar; add it before the grammar freezes | WP2 |
| #559 | fill strategy (`auto`, `prompt`, `auto_with_override`) is documented but has no field | give it a field or delete the text | WP2 |
| #445 | two of six identifier rules do not hold (WIR-003 is unenforced; one describes a removed design) | adding a pattern later narrows the field; confirm `$defs/handle` covers WIR-003, drop the dead one | WP2 |
| #412 | `component_id` has no scope, so nested templates collide | scoping a key later is breaking | WP2 |
| #415 | `ownership_model` is declared on 9 of 71 classes | declare it everywhere or never require it; requiring it later is breaking | WP2 |
| #469 | StorageVolume is listed under two ownership models | the contradiction behind #415 | WP2 |
| #406 | cross-tenant grants have no use limit and default to never expiring | changing a default is breaking | WP2 |
| #189 | `reference_data` is still a `layer_type`; `applies_on` and `from_layers` are not built (ADR-038) | removing an enum value is breaking | WP2 |
| #634 | provider registration has no schema | the provider contract is experimental at 1.0 (`registry/stability.yaml`); WP3 continues, but the tag does not wait for it | WP3 |
| #632 | entity-relationships describes fields no schema has; four rules depend on them | the document is experimental at 1.0; the rows become control-plane obligations in WP3; the tag does not wait for it | WP3 |
| #614 | every network class declares zone and tier, even where they do not apply | removing fields is breaking | WP4 |
| #612 | ADR-082 follow-ups | the udlm side is done; what remains is estate work; close here | WP4 |
| #646 | LogShipper names OpenTelemetry but adopts nothing; KubernetesNodePool adopts nothing | the standards register must be true at the tag | WP4 |
| #488 | the six profiles are not UDLM's | 1.0 cannot ship one implementation's profiles; move them to `udlm-profiles` | WP5 |
| #489 | per-profile values are spread over 10 documents and 55 rows | the same move | WP5 |
| #490 | two picked numbers (request groups capped at 50, auto-approve score capped at 50) | a local decision shipped as a rule would have to be kept | WP5 |
| #503 | the spec names an implementation | "independent of any implementation" has to be true at the tag | WP6 |
| #491 | a dot means three things and the spec says two | a grammar statement; it already caused one wrong design | WP6 |
| #428 | ADR-059's record test has no written reason | the rule exists; a reader needs the why | WP6 |
| #382 | reference aliases: the rule for resolving an unpinned name was never written | a resolution rule added later changes behaviour | WP6 |
| #328 | identity is not address | one paragraph: UDLM never says how a provider reaches a thing | WP6 |
| #401 | does the model carry GUI layout? | ruling: no; close | WP6 |
| #417 / #442 / #434 | no conformance suite exists; must-reject covers 24 cases | ruling 2: package the checks and examples as suite 1.0.0; give every checked rule a must-reject case | WP7 |
| #383 | the reference lint has two blind spots | a suite with known blind spots is not a 1.0 suite | WP7 |
| #424 | nothing checks the merged result | a required check on `main` or a merge queue; two green branches once made a red main | WP7 |
| #645 | class versions overstate stability | ruling 3: keep them; one sentence in `VERSIONING.md` | WP8 |
| #321 | the control plane flattens the class graph; UDLM's generator is the reference | ruling made; confirm the spec says it, close | WP8 |
| #217 | ratification pass | closes with the tag (ruling 1) | WP9 |

### 4.2 Experimental at 1.0 — no longer blocking (WP0, `registry/stability.yaml`)

The part each of these touches is marked experimental, so it carries no 1.0 promise and can
change in a minor. The work stays open; the tag does not wait for it.

| # | Problem | Experimental part |
|---|---|---|
| #472 | `sovereignty.classification` is free text with no list of values | `SovereigntyZone`; the classification vocabulary |
| #346 | the request status ladder is not settled | `lifecycle/scheduled-requests.md` |
| #410 | two isolation vocabularies that do not match, neither recordable | the isolation vocabularies (grouping obligations) |
| #466 | the rehydration policy has four values and nowhere to record them | the rehydration policy vocabulary |
| #562 | `cohesion: same_zone` exists and nothing refuses a violation | `Template` (cohesion) |
| #460 | template-composition-model: about 60 lines to cut, 37 belong to the control plane | `foundations/template-composition-model.md` |
| #392 | does the assembly engine own its own conditions, as the policy engine does (ADR-065)? | `evaluation-context.schema.json` |
| #394 | ADR-059's typed chains have no schema | the ledger schemas (audit-leaf, audit-record, log-checkpoint, commit-log-entry) |
| #407 | ADR-066 A–E: the tenant boundary is operational | `governance/accreditation-and-authorization-matrix.md` and the grant surface |
| #385 | the residency rule in §3.8 cannot be evaluated (ISO 3166 vs `sovereignty.zone`) | `governance/accreditation-and-authorization-matrix.md` |
| #474 / #477 | a catalog item is a provider class; retire the record kind; catalog metadata has no home | `Template`, `Template.Application`, `Template.Application.AcmeThreeTier` |

### 4.3 1.x — only adds, waits for the tag

New classes, optional fields, outputs, edges and capabilities. Each is a minor bump after 1.0 and
loses nothing by waiting:

- Operations: #330 start and stop as processes, #331 freeze, #332 notifications, #333 runtime
  role, #336 operational health, #334 enablement chains, #338 operational data model, #337 shape
  layer with reconvergence, #59 setpoints.
- Intent and composition: #224 true intent, #335 consumer-authored composition, #481 constituent
  counts, #324 cross-element constraints, #325 shared elements across a provider family, #409
  checking that the pieces of one thing landed together.
- Network: #350 NetworkRoute, #500 and #501 VPC, #199 portable isolation intent, #384 where
  control-plane components may run.
- Storage and compute: #250 DR pairing, #251 FileShare outputs, #241 vCPU ceiling, #242 CPU
  mode, #243 day-0 access, #244 thin provisioning, #615 vendor BIOS provider class, #613 type
  tiers on demand.
- Knowledge: #190 `runs_image`, #188 third-party SBOM system of record, #195 FSI flow rewrite,
  #197 knowledge records as proof of concept.
- Tooling and adoption: #222 SDK, #326 authoring scaffolding, #341 provider class library, #343
  cross-provider adoption, #486 CI check for local decisions dressed as rules, #553 synthetic
  estate.
- Conformance, second half: the HTTP-level runner (§6).

### 4.4 Closed by this plan or by checks that already run

- #194 and #198 (is every stored field derivable? is it used?): the field sweep (rows 100–119,
  #664) asked both of every element; row 108 is the standing rule. Close.
- #567 and #623 (monthly cleanliness reviews): the checks run on every change; the freeze makes
  the review redundant. Close. The monthly workflow that opened them retired with #761: every check it ran now runs on every
  change, two of them tightened to match (`check_standards_registered.py` hard, `check_type_standard.py`
  with an empty baseline). The semantic sweep runs on demand, not on a timer.
- #327 (edges have no state): row 078 put observed edges on the discovered record; comparing
  declared with observed edges is the drift check. Close with a pointer.

## 5. Work packages and order

Each package is one PR of at most 3k lines: spec first, every derived file in the same PR, one
register row. Order is by what unblocks what; WP1–WP6 can run in parallel. Owners on 2026-10-28:
the estate session has WP4, WP7, WP3 in that order; the udlm session has WP0, WP1, WP2, WP5, WP6,
WP8, WP9. WP0 comes first because it changes what counts as a blocker.

| Package | What it does | Closes |
|---|---|---|
| WP0 stability | `registry/stability.yaml`: every class, record schema and spec document marked stable, experimental or reference; gate `tests/check_stability.py`; §4.1 re-sorted by it (row 133) | — |
| WP1 vocabulary | fixes casing and settles the four open lists of values | #641 #678 #472 #346 #410 #466 |
| WP2 schema homes | every field the spec mentions gets a schema, or the mention goes | #351 #352 #353 #559 #562 #445 #412 #415 #469 #406 #189 |
| WP3 provider contract | a provider-registration schema; entity-relationships matched to the schema | #634 #632 |
| WP4 ADR-082 closeout | prune zone and tier from network classes; fill the adopts gaps | #614 #612 #646 |
| WP5 profiles out | move the profiles and per-profile values to `udlm-profiles`; remove the picked numbers | #488 #489 #490 |
| WP6 spec text | remove implementation names, state the dot grammar, audit MUST/SHOULD, cut stale text, four short rulings | #503 #491 #460 #428 #382 #328 #392 #401 (#416 moved to 1.x by row 139) |
| WP7 conformance | suite 1.0.0: a runner that takes a record tree, a must-reject case for every checked rule, the lint blind spots, a merge check | #417 #442 #434 #383 #424 |
| WP8 built as decided | every accepted ADR is built, superseded or narrowed; the catalog-item retirement finished | #645 #394 #407 #385 #321 #474 #477 |
| WP9 the tag | first make the cut ready: the re-stamp in `VERSIONING.md` (`conforms_to`, `$id`, the meta-schema `$id`, `CONFORMANCE.md` from Draft to binding) as a script with a dry run on a branch; then, on the maintainer's go, one PR and the tag `udlm/1.0` | #217 |

## 6. Exit criteria

The tag is cut when all of these hold **and the maintainer says go**. Meeting the criteria
means ready, not tagged (maintainer, 2026-10-29). `tests/check_status_claims.py` checks this
document against them.

0. Every class, record schema and spec document has a row in `registry/stability.yaml` (gate STB-001).
   The tag promises the framework, not any part's shape: a part is stable only once used and
   validated (ruling 7), and the maintainer decides when that set is enough (GRD-006). At rc1 every
   part is experimental (row 163).
1. Every issue in §4.1 is closed, or moved to another bin by a register row.
2. `check_adr_realization` finds no accepted ADR with nothing built behind it.
3. The suite runner passes against the estate's records, and `CONFORMANCE.md` §8 names suite
   `1.0.0` without "under construction".
4. The profiles are out of the repo, and the current version of every record in `registry/`
   says `conforms_to: udlm/1.0`. A layer's earlier versions stay in their file, pinned by the
   references that name them (row 163).
5. Every validate.yml step passes on the tagged commit.

When all six hold, the repo is tagged `udlm/1.0-rc1` (ruling 6). `udlm/1.0` follows after 30 days
with no breaking change to a stable part and the suite still green, on the maintainer's go.
