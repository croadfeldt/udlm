# Authoring an ADR

**A ruling gets a register row by default; it earns ADR prose only when the why needs a page.**
Every decision lands as one file under [`../adr/register/`](../adr/register/), rendered into [`../adr/README.md`](../adr/README.md) — the decisions
register: what it settled (the gist), where the content lives, what it supersedes. Write a full
ADR only for a genuinely contested, architecture-shaping decision whose rationale engineering
must be able to interrogate; a vocabulary call, naming ruling, or mechanism choice is a row,
with its normative content at its home doc. UDLM adopts the ADR/MADR format by reference; it
does not coin its own. This HOWTO is the procedure for the prose case; follow it and the
terminology, single-source, and link gates accept it.

> **Read once, first:** [`README.md`](README.md) (the universal contract), the ADR index above (how
> ADRs are written — the "Background — read first" discipline), and the exemplar below.

## 1. When to use it — and when not

Author an ADR when you make a **decision about the model** that a third party must be able to
reconstruct: a new mechanism, a boundary ruling, a reference-shape choice, a term retirement. An ADR
records the **why**; it points to the schema and the model, never reproduces them.

Do **not** reach here for:

- proving a capability *behaves* — that is a Use Case ([`use-case.md`](use-case.md));
- narrating a lifecycle across types — that is a flow ([`flow.md`](flow.md));
- a decision recorded as **machine-validated data** rather than prose — that is a `DecisionRecord`
  instance under `registry/examples/` (the `ADR-<FAMILY>-NNN` namespace, e.g. `ADR-PROV-002`; the
  worked record is `registry/examples/example-decision-record.yaml`),
  validated against [`../../registry/decision-record.schema.json`](../../registry/decision-record.schema.json).
  A file-based ADR and an instance record are the same entity in two homes; the schema's own
  description says an ADR *is* a `DecisionRecord` whose anchor is architecture. Use the instance form
  when the decision needs to be queryable/attested; use the file form (this HOWTO) for the narrative
  record.

**Reduce before you coin** (README's universal rule T7): show no existing mechanism composes to cover
the decision before you record a new one.

## 2. The steps, in order

1. **Claim the next number.** ADRs are locally sequenced `ADR-0NN`; create
   `docs/adr/ADR-0NN-<kebab-title>.md`. A control-plane decision is cited as `DCM ADR-0NN` and lives
   in the DCM repo — never renumber into the local space.
2. **Start from [`../adr/TEMPLATE.md`](../adr/TEMPLATE.md) and fill the header** — `**Status:**`
   (`Proposed` means decided and not built; `Accepted` means built), `**Realized by:**` (the schema,
   contract or gate that carries it, or `_not yet_`), `**Date:**`, `**Type:**`
   (Architecture Decision Record — a `DecisionRecord`, architecture scope).
3. **Write the on-ramp: `**Background — read first**`** (DOC-001). Cite each dependency **once, with
   what it settles** — never a bare number ("ADR-051 — identity = a spec's normative bytes, the digest
   and publish law", not "see ADR-051"). Label it as the on-ramp a reader with the context skips.
   Foundational material is a *denoted reading path*, not re-taught inline.
4. **Write the body** — `## Context` (the specific forces; assume domain literacy), `## Decision`
   (active, one decision-area, numbered clauses), `## Consequences` (only the non-obvious
   easier/harder). Cut anything that doesn't move the decision.
5. **Add `## Alternatives considered`** — what else was on the table and why it lost. Where the
   decision adopts a standard, say which rule it contributes.
6. **Add the `## Data · Policy · Provider` lens** — the three foundational abstractions, required on
   every ADR: *Data* = what UDLM models/holds, *Policy* = what DCM decides/computes, *Provider* = what
   is declared possible and executes. A decision that cannot name all three (or say "n/a, because…")
   is not fully scoped.
7. **State the scope edge** — a "what this does not decide" boundary (the UDLM/DCM split, ADR-008)
   where it applies.
8. **Add the register file** — `docs/adr/register/<number>.md`: a front-matter block (`id`, and
   `link` to the ADR file) and one line, the ruling's gist. The README's table is rendered from
   these files (`python3 registry/tools/render_register.py`), in a refresh pull request after the
   merge; do not edit the table by hand. Take the next free number; the gate refuses a duplicate.

**Immutability (ADR-051).** Once Accepted, an ADR is **not edited in place** — a new ADR *supersedes*
it, and the superseded one is marked, not rewritten. Amendments are new records. This is the same
record discipline the whole registry uses for immutable artifacts.

## 3. The completeness checklist — and the gate for each

| Ships with the ADR | Enforced by |
|---|---|
| No retired terminology in the prose (e.g. no `provider_extensions`, no merged-away policy names) | `tests/check_terminology.py` — TERM-001 |
| Any rule-ID you *define* lives only in its registered home file; elsewhere you *cite* it | `tests/check_single_source.py` — one prefix = one home (ADR-028); an out-of-home definition fails |
| Every relative Markdown link resolves (Background refs, the index row, the DCM/spec pointers) | `tests/check_links.py` |
| `**Realized by:**` is present, and every path it names exists | `tests/check_adr_realization.py` — ADR-REAL-001, ADR-REAL-002 |
| The Data · Policy · Provider lens is present | convention (the required lens; the decision-record schema makes it a required field) |
| The Background on-ramp cites each dependency once, with its gist | DOC-001 (author's job — no gate writes the clear sentence) |

**On rule-IDs (the single-source trap).** An ID-first Markdown table row (`` | `PFX-NNN` | … | ``) is
read by the gate as *defining* that rule. An ADR usually **cites** rules, so keep rule-IDs in prose or
in a non-leading table cell; only the prefix's registered home file may define them. Coin a new prefix
in `registry/rule-id-registry.yaml` **before** you use it.

## 4. A worked pointer

Start from [`../adr/TEMPLATE.md`](../adr/TEMPLATE.md). For a finished record read
[`../adr/ADR-048-staleness-as-declared-expectation.md`](../adr/ADR-048-staleness-as-declared-expectation.md)
(staleness is judged against a declared expectation): its on-ramp cites each dependency once, with
what it settles. For the Data · Policy · Provider section read
[`../adr/ADR-008-udlm-dcm-boundary.md`](../adr/ADR-008-udlm-dcm-boundary.md) (the UDLM and
control-plane boundary). ADR-048's one-line index row in
`../adr/README.md` shows the gist a new ADR must supply.

## 5. Run the gates

```console
$ python3 tests/check_terminology.py && python3 tests/check_single_source.py && python3 tests/check_links.py
841 files scanned, 0 terminology violation(s)
rule-id single-source: 54 registered prefix(es); 507 rule IDs across the normative surface; 0 collide (0 baselined); 2 sanctioned co-home(s), 0 spread-debt entr(y/ies).
vocabulary single-source: 97 closed list(s) >= 4 members across the authored registry; 1 declared in more than one file (0 baselined).
OK — every rule-ID prefix is registered; every ID has a single definition.
265 files scanned, 0 broken link(s), 0 new dead code-span path(s) (0 baselined)
```

The pass signals are `0 terminology violation(s)`, the single-source `OK — …` line, and `0 broken
link(s)`. The counts grow as files land. All three run in `./scripts/signoff.sh` with the full set.
