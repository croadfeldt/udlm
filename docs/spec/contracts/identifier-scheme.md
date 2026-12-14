# UDLM — Identifier Scheme Contract

**Established:** 2026-05-26
**Maps to:** DATA

> Defines how entities, requests, policies, events, and other first-class
> artifacts are identified, scoped, and referenced across a udlm-conformant
> implementation and between peers. Wire-compatible: any conformant peer MUST
> produce identifiers that any other conformant peer can deserialize, scope-resolve,
> and reference.

---

## 1. Purpose

A peer implementation that consumes data emitted by another peer must be able to:

- Recognize what kind of thing an identifier refers to.
- Determine the identifier's scope (global vs tenant vs implementation).
- Decide whether the identifier is portable across implementations or local-only.
- Resolve cross-references between artifacts without prior knowledge of the
  emitting system's internals.

*Worked example.* Peer A emits a VM entity that references a `VirtualNetwork` by handle. Peer B,
receiving it, must recognize the reference *kind* (a network) and determine its *scope* (a global,
portable handle — not A's implementation-local uuid). It must then resolve it to B's own copy of that
network, and reject it if the scope doesn't match — all without knowing A's internals. The rules below
make that mechanical.

This document defines the rules every conformant implementation MUST follow when
generating, formatting, scoping, and referencing identifiers.

---

## 2. Identifier types

A conformant implementation MUST distinguish three identifier types:

| Type | Form | Scope | Mutability | Portable across peers |
|---|---|---|---|---|
| **UUID** | RFC 9562 stringified | Globally unique | Immutable | Yes |
| **Handle** | namespaced string | Tenant- or realm-scoped | Mutable (with audit) | No — must be rebound on import |
| **Reference** | typed cross-doc pointer | Inherits target's scope | Tracks target | Yes if target is portable |

### 2.1 UUID — THE identifier standard (normative)

The substrate and its control plane standardize on **RFC 9562** (Universally Unique IDentifiers, May 2024 — obsoletes its
2005 predecessor; all earlier-era formats remain valid under 9562, which additionally defines
v6/v7/v8). Every UUID citation in this spec is RFC 9562.

- **Format**: RFC 9562 §4 canonical textual form — lowercase, hyphenated, no braces, no `urn:`
  prefix. Example: `f3b64dda-2c95-4a1b-8d3e-7a9c1b2e4f8d`.
- **Version policy (closed — not extensible):**

  | Version | Status | Use | Why |
  |---|---|---|---|
  | **v4** | **REQUIRED** | entity/artifact IDENTITY (resources, types, policies, providers, requests) | unpredictable (CSPRNG), leaks nothing, collision-safe across independent implementations; the Kubernetes-uid pattern |
  | **v7** | **REQUIRED** | TIME-ORDERED artifacts only (state records, audit-chain leaves, audit records, commit-log entries, audit sessions, event ids) — declared in the field schema | millisecond-ordered → index locality + total order for the audit chain |
  | v1/v6 | PROHIBITED | — | embed MAC/timestamp (information leak); ordering need is served by v7 |
  | v3/v5 | PROHIBITED | — | name-derived/deterministic: two implementations hashing the same name mint the SAME uuid — violates the identity-is-minted-once model and §5 no-reassignment |
  | v8 | PROHIBITED | — | vendor-defined layout: not interoperable across peers |

- **Generation**: v4 from a cryptographically secure RNG (the platform's standard source —
  `uuidgen`, `uuid.uuid4()`, `crypto.randomUUID()`); v7 per RFC 9562 §5.7.
- **Validation**: peers MUST reject at ingest any malformed UUID and any version outside
  {v4, v7-where-declared} — checking BOTH the version nibble and the variant bits
  (`^[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`, version per field).
  A schema declares the version by `$ref` to `common-elements.schema.json` `uuid_v4` or
  `uuid_v7`, by the table above; audit records, commit-log entries and audit sessions are
  time-ordered, so v7. No schema declares a uuid pattern inline (`tests/check_uuid_refs.py`).
- **Uniqueness**: globally unique across all implementations. Collision probability is assumed zero
  for v4; v7 collisions handled by the audit-chain ordering rule.

### 2.2 Handle

- **Format**: `[namespace/]name` where `name` matches `[a-z0-9][a-z0-9-]{0,61}[a-z0-9]` and `namespace` follows the same pattern with `/` separators allowed.
- **Scope**: tenant-scoped by default; implementation-scoped if explicitly declared.
- **Mutability**: handles MAY change. Every change MUST be audited (old handle, new handle, timestamp, actor).
- **Portability**: handles are NOT portable across peers. On import from another peer, a handle MUST be rebound (the target keeps its UUID; the importing peer assigns its own handle if needed).
- **Resolution**: a handle resolves to exactly one UUID within its scope. Reverse resolution (UUID → current handle) is always available.

**Identity is not address** (#328). UDLM records what a thing *is* — its uuid, handle and
correlation ids — never how a provider reaches it. An endpoint, a connection string, an API path or
a management address is a provider-side fact: it belongs in outputs or in the provider's own
naturalization, never in identity. An automation that needs to reach a thing reads its outputs; it
does not expect the identifier to be reachable.

### 2.3 Reference

A reference is a typed pointer to another artifact. Wire format:

```json
{
  "ref_type": "entity" | "request" | "policy" | "event" | "credential" | ...,
  "uuid": "f3b64dda-...",
  "handle": "tenant-a/web-tier-vm",   // optional, advisory only
  "version": "1.2.0"                   // optional, target version
}
```

- `uuid` is REQUIRED and authoritative.
- `handle` is OPTIONAL and advisory — peers MUST NOT rely on it for resolution.
- `version`, if present, refers to the target's content version (see versioning rules in `layering-and-versioning.md`).

---

## 3. Scope rules

Every identifier carries an implicit scope. A conformant implementation MUST be
able to express and honor these scopes:

| Scope | Holders | Cross-scope resolution |
|---|---|---|
| **Global** | UUIDs | Always resolvable across peers |
| **Implementation** | Internal-only handles, internal credentials | NOT exported to peers; opaque outside |
| **Tenant** | Tenant-scoped handles, tenant artifacts | Resolved within the tenant; cross-tenant requires explicit authorization |
| **Request-local** | Field-injection bindings within a request group | Exists only for the lifetime of the request |

A peer MUST refuse to resolve a scope it does not recognize, returning the
error `validation.scope_not_recognized` (see [`error-model.md`](error-model.md)).

---

## 4. Portability rules

When a peer imports data from another peer (federation, brownfield ingestion,
peering):

1. **UUIDs are preserved.** The importing peer MUST NOT regenerate UUIDs for
   imported artifacts. If a UUID collision is detected with a local artifact,
   the import MUST fail with `validation.uuid_collision`.
2. **Handles are rebound.** Imported handles MAY conflict with local namespace
   conventions; the importing peer assigns its own handle while preserving the
   UUID.
3. **References are preserved by UUID.** Reference handles MAY be re-rendered
   to match the importing peer's bindings, but the underlying UUID is canonical.
4. **Internal-scope identifiers MUST NOT be exported.** A peer that exports
   data MUST omit fields scoped to its own implementation.

---

## 5. Identifier reassignment

Some operational scenarios reassign an artifact's owner or scope:

- **Tenant migration**: an entity moves from tenant A to tenant B. The
  `entity_uuid` is preserved. The tenant-scoped handle MAY change. An audit
  record MUST be written.
- **Implementation migration** (rare): an artifact moves between peer implementations.
  The UUID is preserved. The new implementation treats it as imported (§4, rules 1 to 3).
- **Decommissioning**: an artifact transitions to a terminal lifecycle state.
  Its UUID remains valid for historical resolution; the handle MAY be released
  for reuse after the retention period defined in the audit policy.

UUIDs MUST NEVER be reassigned to a different artifact. Reuse is a contract
violation and MUST be detected and rejected by conformant peers.

---

## 6. Wire format

When serialized for transport between peers:

- UUIDs as lowercase hyphenated strings (no braces, no URN prefix).
- Handles as plain strings.
- References as JSON objects per section 2.3.
- All identifier fields appear in the artifact's declared schema (see
  [`schema-sharing.md`](schema-sharing.md)).

---

## 7. Validation rules (conformance checks)

A conformant implementation MUST:

- Reject malformed UUIDs at ingest.
- Reject handles violating the format pattern.
- Reject references missing the `uuid` field.
- Reject identifier reassignment attempts.
- Audit every handle change.
- Refuse to export internal-scope identifiers.

A test suite for these rules is part of the conformance specification
([`CONFORMANCE.md`](../../../CONFORMANCE.md)).

---

## 8. Related contracts

- [`time-and-clock.md`](time-and-clock.md) — timestamps embedded in identifiers (UUIDv7)
- **RFC 9562** (https://www.rfc-editor.org/rfc/rfc9562) — the adopted UUID standard (IETF Trust, compatible_reference)
- [`schema-sharing.md`](schema-sharing.md) — how peers exchange the type definitions identifiers point to
- [`error-model.md`](error-model.md) — error codes raised on identifier violations
- [`event-catalog.md`](event-catalog.md) — identifiers used in event envelopes
- [`provider-contract.md`](provider-contract.md) — provider identifier declaration

---

## 9. The reference/filter URL (URF)

**What this settles.** One URL grammar for every way the system points at data — type and
instance references, version/digest pins, filters, stored criteria, layer targeting, and
field projection — and the `URF-*` rules that govern it. Two conformance tests define the
mechanism:

1. **Dereference** — every well-formed URF resolves to its target data via the resolution
   contract (§9.6). UDLM owns the denotation; serving it is implementation (ADR-008 — the
   boundary test between the substrate and its control plane).
2. **Portability** — a filter moves **verbatim** between a live query, a stored criterion,
   layer targeting, and a tool argument, meaning the same set everywhere. Re-expressing a
   filter to move it between surfaces is nonconformant.

Design invariant: **one canonical string form; any number of one-way projections** (the
block form §9.4, JSON embedding, English renderings) — never a second parse surface.

### 9.1 Grammar — five axes

```
[//authority/]path[@pin][?query][#fragment]
```

| Axis | Delimiter | Carries | Values |
|---|---|---|---|
| authority | `//` | whose namespace; elided = local | dotted authority (ADR-038 §10; peer roots per governance-matrix.md — peers are distinct authorities that resolve their own estate) |
| path | `/` | WHAT | `Base[/Type[/Provider]]` (registry space) · `estate/<handle>` (instance space) · `uuid/<v4>` (resolved form) |
| pin | `@` | WHICH version/bytes | `@MAJOR.MINOR.REVISION` or `@sha256:<hex>` — ADR-051's grammar, carried verbatim |
| query | `?` | WHICH ONES | one RSQL expression (§9.2) + operational terms (§9.3) |
| fragment | `#` | WHICH FIELD | dot-path element/field projection |

- **A reference is a filter constrained to cardinality 1.** A URF used where one thing is
  required must resolve uniquely; more than one match refuses `ambiguous` with
  `candidate_targets`. The diagnosis names `ambiguous` from the closed dependency-diagnostic
  vocabulary (`registry/taxonomies/dependency-diagnostic.yaml`, ADR-010). The candidates
  accompany it because "ambiguous" without them cannot be acted on.
- **Authored by handle, resolved to uuid — both ends one grammar** (AEP-124 unchanged):
  `estate/jobs/nightly-backup` resolves to `uuid/4c1f8e2a-…@sha256:…`; a sealed citation is
  itself a valid URF.
- **Names are not paths.** Dotted PascalCase (`Machine.VM`) is the type NAME and appears in
  *values* (`resource_type==Machine.VM`); the slash form is the *path* spelling of the same
  identity (`Machine/VM` — lossless bijection, since name segments never contain dots).
  A dot means one of three things, and the reader can always tell which (#491). In
  `PascalCase.Dotted` it separates the segments of a type name. In `snake_case.dotted` it separates
  the steps of a field path. Inside a handle or a value (`estate/acme.prod`, `10.0.90.*`) it is a
  literal character and separates nothing. Selector dots address **within one record only** —
  crossing an edge is never a dot (virtual fields §9.2 are the sanctioned bridge).
- **The class address is the URF registry subset.** ADR-038 §10's coordinate
  (`https://udlm.dev/class/Machine/VM#cpu`) IS a URF; `registry/tools/resolve_class_address.py`
  is the registry half of the URF resolver.

### 9.2 The query axis — uniform RSQL

The query is **one RSQL expression**. The accepted subset — exactly this, never "RSQL" by
name alone:

- Comparators: `==` `!=` `=gt=` `=ge=` `=lt=` `=le=` `=in=` `=out=`
- Pattern match: `=match=` — the value is a regular expression in **I-Regexp** (RFC 9485, the
  interoperable subset every major engine agrees on), matched against the **whole** field value
  (the semantics of RFC 9535's `match()`). The comparator declares the value's language: a glob
  after `==`, a pattern after `=match=`, a literal everywhere else. The pattern is always
  single-quoted (`host_name=match='db-[0-9]+'`), so it may contain `;` `,` `(` `)` and `=`; it may
  not contain `'`, which ends the quote (match an apostrophe with `.`). It is literal: `{self}`
  is not substituted inside it. There are no anchors: `^` and `$` must be escaped (URF-012).
- Comparators outside this list fail to parse (URF-001). A peer whose spec version predates a
  comparator refuses a criterion that uses it; it never reads it as something else.
- AND: `;` (canonical) — `&` accepted on input, canonicalized to `;`
- OR: `,` · Grouping: `( )`
- Selectors: dot-path field addresses (`cpu.count`, `labels.concern`, `status.state`)
- Values: bare when URL-unreserved; single-quoted otherwise (`'a b'`) — `'` is URL-legal
  unencoded; `"` is not accepted
- Wildcard: `*` inside `==`/`!=` values = glob, zero-or-more (the FIQL-native wildcard;
  URL-legal). Not valid inside `=in=`/`=out=` members. Quoting makes it literal
  (`name=='a*b'`). Canonicalization treats it as an ordinary character.
- Placeholders: RFC 6570 level-1 templates; the one blessed variable is `{self}` (the
  record carrying the expression) — literal in canonical form, substituted at resolution.

**Virtual fields** (closed set; each is a derived predicate, never stored data):

- `member_of` — membership in a named grouping: `member_of==access/groupings/hold`,
  `member_of!=…` (exclusion), `member_of=in=(g1,g2)` (either). Criterion→criterion
  references form a dependency graph; **cycles refuse** (the CYCLE discipline applied to
  criteria).

- `filed_under` — the usage groups the record's class is filed under (ADR-082, `CLS-010`):
  `filed_under==hardware`, `filed_under=in=(storage,network)`. Resolved through the record's
  `resource_type` to the class's *current* filing, never to a pinned version, so it is declared and
  identity-stable and may appear in a stored criterion (URF-005), a `Grouping` criterion or a layer
  target. Its value is a canonical term of `registry/taxonomies/usage-group.yaml` (URF-010). It
  replaces the folder glob: `resource_type==Hardware.*` stops matching when the folder dissolves
  (URF-011); `filed_under==hardware` is what it meant.

- `via` — **read a field on the other end of a declared edge.** `via(<relation>)#<field>`
  resolves the named relationship from the record carrying the expression, then projects a field
  off the single record it resolves to: `via(located_in)#network.fabric_id` reads the fabric id
  from the Location this record is placed in.

  This is the bridge the "selector dots address within one record only" rule reserves. A dot stays
  what it always was — a field inside the record you already hold, free and unfailing. Crossing to
  another record stays visible, because it is a named traversal rather than a longer name.

  **Why a relation name and not a path of field names.** `via(located_in)` names an edge the type
  DECLARED (`relationships[].name`, REL-001), so what may be traversed is part of the contract
  rather than whatever a consumer can spell. A class or template cannot know *which* location it
  will sit in — that is placement's answer — but it can say it reads from *the one it is placed in*.
  That is the whole reason an absolute URF does not solve this case: the address is not knowable
  until realization, but the RELATION is knowable at authoring time.

  **One hop, and one record.** The relation must resolve to cardinality 1 (URF-004 — more than one
  match refuses `ambiguous` with `candidate_targets`); `via(a)#x` may not be chained into
  `via(a)via(b)#x`. Multi-hop is a graph query, and a value that depends on two other records is
  better modelled as a value on the thing in between.

  **It is a read, so it is a crossing.** §9.6 already rules that every dereference is evaluated by
  the governance matrix and that `#` projections cross the policy information firewall (ADR-041).
  `via` inherits both — it introduces no new permission path, which is the point of expressing it
  as a virtual field rather than a new axis. An unreadable target is refused exactly as any other
  unauthorized read; it does not silently resolve to absent.

  **Acyclic, by URF-006**, which already reserves the rule for "future virtual fields": a `via`
  chain that returns to its origin is refused at validation rather than at resolution.

  **The invariants a projection must satisfy (`PROJ-001..006`).** A projection lands a value that came
  from somewhere else, so the questions are what policy sees, whose policy runs, and what is
  recorded. These are the answers; ADR-054 ruled P1–P5 and ADR-041 added the ingress half its
  directional model requires.

  | Rule | Invariant |
  |---|---|
  | `PROJ-001` | **Resolve before policy.** A projection resolves within the merge, so policy sees a concrete value — never an unresolved traversal. A policy that matched on `via(located_in)#…` rather than on `fab-7` would be matching the address instead of the datum, and the two can be governed differently. |
  | `PROJ-002` | **The target's egress gate runs.** The dereference is evaluated against the TARGET's egress and sovereignty policy, not only the reader's. Addressing a thing is not reading it, and the party that owns the data decides whether it leaves. This is the anti-exfil guarantee: without it, anyone who can name a record can extract a field from it. |
  | `PROJ-003` | **Provenance is mandatory.** Source, edge and anchor are recorded for every projected value. Nothing enters an effective spec from nowhere — a value whose origin is unrecorded cannot be re-evaluated, re-pinned, or explained. |
  | `PROJ-004` | **Replay re-runs policy.** Rehydration re-evaluates policy as it stands TODAY. A pin reproduces the data; it never exempts that data from current rules, or a stale pin would become a way to carry an old permission forward. |
  | `PROJ-005` | **Edge nature is governed, not self-asserted.** The relation's nature is validated against the type's declaration (REL-001), so a dependency cannot be relabelled as context to escape lifecycle gating. |
  | `PROJ-006` | **Ingress admission.** A projected value is admitted by the RECEIVER's policy on arrival, not only released by the sender's. Egress and ingress are different security properties with different owners — a crossing both parties must permit is the directional pair ADR-041 rules for, and layer injection is one (`layering-and-versioning.md`). |

  **Why these attach to `via` and not to a second notation.** ADR-054 spells the same operation as a
  navigational coordinate — `self.located-in.network.fabric_id` — and it reaches exactly as far: one
  hop, then a field path, no chaining either way. The difference is what the syntax SHOWS. In the
  coordinate form `located-in`, `network` and `fabric_id` are spelled identically, so a reader cannot
  tell which dot leaves the record without the type definition in hand. The dot that leaves is the
  one that is governed, firewalled, and refusable; a dot inside the record is free and unfailing. A
  syntax that hides the crossing hides the only part these six rules are about.

Examples:

```
estate?resource_type==Machine.VM;tenant_uuid==abc;zone!=b
estate?resource_type==Machine.*                       # glob over the name
estate?uuid=in=(89d02cc3-…,4c1f8e2a-…)                # explicit set (the marked exception)
estate?tenant_uuid==abc;member_of!=access/groupings/maintenance-hold
Machine/VM@1.2.0#cpu                                  # pinned element projection
//state.mn/Machine/VM#firmware                        # federated authority
estate?via(located_in)#network.fabric_id              # a field on the other end of a declared edge
```

### 9.3 The operational layer — single `=` at dereference only

Denotational terms always use `==`/`!=`/`=op=`; **single `=` is reserved for operational
terms** — the lexical discriminator makes `estate?tenant_uuid==abc&page_size=50`
unambiguous. Reserved operational names: `page_size`, `page_token`, `order_by`, `fields`,
`view` (the AEP-132/158 vocabulary). Operational terms are legal **only at a live
dereference**: canonicalization strips them, and a stored form (criterion, covers, citation)
containing one is refused. Selectors may not collide with reserved operational names.

### 9.4 Block form — the URL split at its own delimiters

Authoring ergonomics for YAML: axis keys whose values are **verbatim URF substrings**;
query items are verbatim RSQL terms joined with `;`. Assembly is concatenation with each
axis's delimiter; splitting is the inverse. One parser validates both forms (block → join →
parse). A native YAML/JSON *map* form is *rejected* — it would be a second parse surface.

```yaml
# illustrative: no registry schema carries this shape yet
criterion: "estate?tenant_uuid=={self};resource_type==Machine.VM"   # canonical
criterion:                                                          # SAME value
  path: estate
  query:
    - tenant_uuid=={self}
    - resource_type==Machine.VM
```

### 9.5 Canonical form

Identity, comparison, and digests are computed **only over the assembled canonical
string**. Canonicalization applies RFC 3986 syntax normalization, then `&` → `;`. Operands of
the same operator are sorted bytewise, recursively (`b;a` ≡ `a;b`). Operational terms are
stripped. Percent-encoding is minimal, with uppercase hex (an `=match=` pattern encodes the same
way, `{` `}` included). Quoting uses single quotes. `{self}` is a literal outside patterns.
Dotted-name path input is rewritten to slash form. The characters `@ ? #` are **reserved** —
illegal in handles and name segments (naming-conventions §6).

Two transport rules: a URF longer than a practical URL limit is carried as the block form
in a request body — same canonical identity, not a second mechanism. **Credentials never
appear in a URF**: auth is transport-layer; a token in the query would leak into logs,
seals, and digests.

### 9.6 Resolution contract

| URF shape | Resolves to |
|---|---|
| `Base/Type` | the served type spec |
| `Base/Type@pin#element` | that version's element definition |
| `estate/<handle>` | the one instance record (cardinality 1) |
| `estate?…` | the matching record set |
| `…#field` | the field projection of a **cardinality-1** resolution |
| `//peer/…` | the same, resolved by that authority |

**Pinned and unpinned** (URF-014, #382). A URF with `@pin` resolves to that version for ever. A
URF without a pin resolves to the current version at the moment it is evaluated, and is re-resolved
on every evaluation. A name that moves — "the current RHEL 9 server image" — is an unpinned reference
to a lineage whose versions supersede one another: bind once, and each read follows the lineage. A
stored criterion that must not move pins.

`#` on a set resolution is **deferred** — refused at this revision; per-member projection
(columnar reports) is a named future extension requiring its own ruling. Every dereference
is a boundary crossing: the governance matrix evaluates the read, and `#` projections cross the
policy information firewall (ADR-041). Refusals follow error-model §3.3's existence-disclosure
rule: not-found inside the actor's scope; outside it, the authorization refusal whether or not
the target exists.

### 9.7 Stored criteria

A stored URF (an `Grouping` criterion, layer targeting, any persisted filter)
filters **declared fields only** — identity-stable data (`tenant_uuid`, ownership, labels,
type). Operational state (`run_state`, drift, staleness) composes at query time and never
appears inside a stored criterion.

**A criterion over something that is not a record.** Some fields filter things the estate does not
hold as records — the lines a log shipper sends, the messages a log store keeps. Such a field carries
the query axis alone (`format: udlm-filter-expr`): §9.2's expression with no path, pin or fragment,
because there is no collection to name. The class declaring the field names the subject and the
selectors it offers (a log criterion addresses the OpenTelemetry Logs Data Model:
`severity_number`, `body`, `resource.host.name`, `attributes.<key>`). Every comparator and connective
of §9.2 applies. The virtual fields do not: `member_of`, `filed_under` and `via` read the estate
graph, and the subject is not in it (URF-013).

### 9.8 What URF deliberately does not replace

**Graph diagnostics** — blast radius, reachability. Edge traversal is never in the filter
grammar; the virtual fields of §9.2 (`member_of`, `filed_under`, `via`) are the only sanctioned bridges.

**The ADR-041 firewall** — URF is the *addressing*; PROJ is the *policy* at the address.

**The pin grammar** — ADR-051, carried verbatim, not duplicated.

**The policy predicate language** — a policy declares the FACTS it reads (policy-contract
§2.1); how it compares them is the engine's, in the engine's own language (ADR-065). URF is
not a policy predicate grammar and does not become one.

### 9.9 Rules

| Rule | Statement |
|---|---|
| `URF-001` | A URF field (`format: udlm-ref-url` / `udlm-filter-url`) MUST parse under §9.1–§9.2's grammar; a malformed URF is refused at validation, never coerced. |
| `URF-002` | Identity, equality, and digests over a URF are computed ONLY over its canonical form (§9.5); two spellings with one canonical form are one identity. |
| `URF-003` | `@`, `?`, `#` are reserved: illegal in handles and name segments. |
| `URF-004` | A URF used as a reference (cardinality 1) that resolves to more than one target is refused `ambiguous` with `candidate_targets`; it is never silently narrowed. |
| `URF-005` | A stored URF filters declared fields only; a stored form containing an operational term (single `=`) or operational-state selector is refused. |
| `URF-006` | Criterion→criterion references (`member_of` and future virtual fields) MUST be acyclic; a cycle is refused at validation. |
| `URF-007` | Credentials or bearer material MUST NOT appear in any URF axis. |
| `URF-009` | `via(<relation>)#<field>` traverses ONE declared relationship (`relationships[].name`, REL-001) and projects a field off a cardinality-1 resolution. An undeclared relation name is refused at validation, never resolved; a relation resolving to more than one record refuses `ambiguous` (URF-004); `via` MUST NOT be chained. The traversal is a dereference — the governance matrix evaluates the read and the projection crosses the policy information firewall (§9.6, ADR-041) — so an unauthorized target is refused, never rendered absent. |
| `URF-014` | A URF with `@pin` resolves to that version for ever; one without resolves to the current version at evaluation and is re-resolved every time. A name that moves is an unpinned reference to a lineage. A stored criterion that must not move pins. |
| `URF-010` | A stored `filed_under` value MUST be a canonical term of the usage-group taxonomy; a retired or renamed term is refused at validation. Gate: `tests/check_urf_conformance.py`. |
| `URF-011` | A stored `resource_type` criterion spelled under a dissolved folder Base (`Hardware.*`, `VLAN`) is refused once the folder is gone; its replacement is `filed_under==<group>` or the renamed class (`registry/renames.yaml`). While the folder still exists the gate warns. |
| `URF-008` | Regex metacharacters (`^ $ [ ] { } \| \`) MUST NOT appear in the value of any comparator except `=match=`; those comparators match with `*` glob, so a regex there compares as a literal and silently never matches. Refused at validation. `{self}` (§9.2) is the one exception. A pattern belongs after `=match=` (URF-012). |
| `URF-012` | An `=match=` value MUST be a single-quoted I-Regexp (RFC 9485) pattern, matched against the whole field value. A pattern outside I-Regexp (a backreference, a lookaround, a flag) or an unquoted one is refused at validation, never passed to an engine to interpret its own way. An unescaped `^` or `$` outside a character class is refused too: matching is already whole-value, and I-Regexp reads them as literal characters, so a pattern written with anchors would silently never match. The literal is spelled `\^` or `[$]`. The pattern is literal: no placeholder is substituted inside it. Gate: `tests/check_urf.py`. |
| `URF-013` | A `udlm-filter-expr` field carries §9.2's expression alone and MUST parse as one; a path, pin, fragment, operational term or virtual field in it is refused at validation. Its selectors are the ones the declaring class names for its subject. Gate: `tests/check_urf.py`. |
