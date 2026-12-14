# Authoring a process

**What this gets you.** A process — a job or operation with a blast-radius — modeled so that what it needs
stays up while it runs, what it may touch is declared, and the engine that runs it is a swappable provider
detail. UDLM gives you **two shapes** for a process; this doc tells you which to reach for and how to
author each so CI accepts it.

A process is the Process family (`family: Process`): a bounded execution, not a maintained state. The two
shapes are:

- **A Process-family Class** (`registry/classes/process/automation*`, validated against
  `registry/class.schema.json`) — the portable, multi-engine definition. Use it when the *point* is that
  more than one engine can honor the same process, so migration between engines is a provider swap.
- **The `Job` class** (`registry/classes/process/job/_base.yaml`, a childless instantiable base
  validated against `registry/class.schema.json`) — a run as a first-class node in the dependency
  graph. Every execution instantiates this ONE class — no per-domain subtypes; the domain derives
  from the definition it executes (`job.running?family=automation` is a filter, never a subtype).

Read both schemas and both worked examples before choosing.

## 1. When to use it — which shape, and when neither

**Author a Process-family Class** when the recurring problem is **platform-to-platform automation
migration**. Two engines (blue today, green tomorrow) must run *the same* OS-patch or backup definition.
Org policy gates the portable definition. Lock-in should be readable as exactly the elements sitting at
engine scope. Resource-provider migration is episodic; automation-engine migration is recurring — this
shape exists for the recurring case.

**Instantiate the `Job` class** when you need **a run as a graph node with real
dependencies** — its executor host, the fabric it traverses, the name service it resolves through. An
ordered operation (a UPS-triggered graceful shutdown, a rolling upgrade) then falls out of the
reverse-topological sort with no hand-written runbook. A resource can also cite the job that changed it
in its provenance. It carries the automation intent (`definition_ref`, `parameters`, `targets`, `schedule`) portably, but
does not itself model multiple engines competing on one definition.

Do **not** author a process when:

- The thing is **a maintained state**, not a bounded execution (a Service the job *deploys*, a Container
  the job *runs in*) — that is a resource type: author its Class ([`scoped-class.md`](scoped-class.md)). A process
  must declare a bound on its execution time; a service has no scheduled end.
- The behavior is **computed or executed** rather than declared — the run engine, the placement, the
  give-up window are DCM's, not the data model's (the ADR-008 peer test).

## 2. The steps, in order

### Shape A — a Process-family Class

Follow [`scoped-class.md`](scoped-class.md) for the full Class procedure; the Process-specific parts:

1. **Author the Base and Type Classes.** The Process Base Class carries what every run shares —
   `inputs_schema`, `outputs_schema`, `idempotency` (`idempotent` / `at_most_once` / `unsafe_repeat` —
   the re-run semantics), `timeout`, `retry_policy`, `compensation`, and **`affected_entities`** (the
   blast-radius declaration — which records this run may mutate). Your Type Class (`Automation.OSPatch`)
   extends it with the domain intent (`targets`, `patch_policy`, `reboot_policy`) under Liskov.
   **Produces:** `registry/classes/process/automation/_base.yaml` + `registry/classes/process/automation/ospatch/_base.yaml`.
2. **Author a Provider Class per engine.** Each engine (`Automation.OSPatch.EngineBlue`,
   `…EngineGreen`) adds only its engine-native elements (`definition_ref`, `control_server`,
   `start_jitter`) — never contradicting the portable Type. **Two engines declaring the same Type Class
   is the multi-provider declaration**: engine migration becomes a provider swap on an untouched
   `Automation.OSPatch`. **Produces:** the provider-tier bindings; the lock-in surface, made readable.
3. **Compile and cover.** Run the generator, commit `registry/generated/automation.ospatch.json`, and add a
   `coverage:` block. Point it at the process/migration corpus below.

### Shape B — a `Job` record

The class already exists — you instantiate it, you do not subtype it. The process-specific parts of a
conformant Job record:

1. **Declare the mandatory execution bound.** **`max_execution_time`** (ISO-8601 duration) is required
   (ENT-002) — a job that never declares when it must stop is not a job. Add `on_max_exceeded`
   and `trigger` (`manual` / `event` / `schedule`); the domain derives from the bound definition,
   not from a field.
2. **Carry the automation intent portably.** `definition_ref` (a typed reference or a version-pinned
   `automation_definition` data_reference — never an inline body or a provider-native id), `parameters`
   (opaque to the substrate, validated by the provider at naturalization), `targets` (typed resource
   References by `target_handle`), and `schedule` (`expression`, `overlap_policy`, `missed_run_policy`).
   Because the intent lives on the record, moving to a different engine is a provider change on an
   untouched definition.
3. **Declare the blast-radius, and the outputs stance.** `depends_on` edges are the executor host, fabric,
   and resolver — a running job pins them (orchestrator stops last). The `affected_entities` edge is
   informational (§6.4 makes the *affected* entity cite the job's uuid). The Job **is** the run
   instance, so run-history facts are its declared `outputs` — `results`, `started_at`, `completed_at`.

## 3. Completeness checklist — and the gate that enforces each

**Shape A (Process-family Class):**

| Ships with it | Enforced by |
|---|---|
| Validates against `class.schema.json`; every redeclare refines its parent | `tests/check_class_liskov.py` — **LSK-001** |
| Type Class compiles to a conformant flat spec, committed and fresh | `registry/tools/generate_class_specs.py --check` — **GEN-001/002/003** |
| `coverage:` block resolves | `registry/tools/spec_coverage.py --check` — **COV-001** |

**Shape B (the `Job` class, served as `registry/generated/job.json`):**

| Ships with it | Enforced by |
|---|---|
| At least one validating example in `spec_examples` on the class (served as `spec.examples`) | `tests/check_spec_examples.py` — **EXG-001/002** |
| Satisfiable and discriminating schema | `registry/tools/fuzz_type_specs.py` |
| `outputs` **or** an `outputs_exempt:` note, a `context` block, resolvable relationship targets, `adopts[]` backing adoption prose | `tests/check_type_standard.py` — rule-36 **G1/G2/G5/G7** |
| `coverage:` block resolves (or the spec visibly joins the backlog) | `registry/tools/spec_coverage.py --check` — **COV-001/002** |

> **On the backlog grace:** `spec_coverage` COV-002 permits a spec to sit in
> `registry/spec-coverage-backlog.yaml` (the backfill list) *only* as long as the backlog file stays in
> sync with the tree. The backlog held 62 of 75 classes on 2026-12-14
> (`python3 registry/tools/spec_coverage.py --check` prints today's count). The gate lets a new class join
> it, visibly, in the same diff (`CONTRIBUTING.md`, spec completeness). Don't: declare a `coverage:` block.

## 4. A worked pointer

- **Process-family Class:** copy `registry/classes/process/automation/_base.yaml` (Base — note the `affected_entities`
  blast-radius element and the `idempotency` codelist), `registry/classes/process/automation/ospatch/_base.yaml` (Type),
  and `registry/classes/process/automation/ospatch/engine-blue.yaml` + `…engine-green.yaml` (the two Provider Classes
  that make migration a provider swap).
- **The `Job` class:** copy `registry/classes/process/job/_base.yaml`. It carries `depends_on` graph
  edges, the portable-intent block (`definition_ref` / `parameters` / `targets` / `schedule`), the run
  outputs (`results` / `started_at` / `completed_at`) and its `spec_examples`. The use case and flow that exercise it are
  `use-cases/automation/run-automation-job.yaml` (an idempotent run with a declared blast-radius) and
  `docs/flows/automation-migration-and-promotion.md`; the class does not declare them in a
  `coverage:` block yet.
- **Corpus and flow:** `use-cases/process-migration/` (`automation-staged-promotion`,
  `blue-green-engine-verification`, `engine-migration-canary-cutover`, `engine-upgrade-regression`,
  `process-portability-structural-query`) and `docs/flows/automation-migration-and-promotion.md` — how
  automation moves between engines, engine versions, and environments using only placement machinery, with
  verification as an empty output-diff. (The worked `Automation.OSPatch` pilot pair currently declares its
  coverage against the `scoped-class/*` corpus and `docs/flows/scoped-class-lifecycle.md`, because it is
  also the Class-system pilot; a production process should point at the process-migration corpus above.)

## 5. Run the gates

**Shape A — a Process-family Class:**

```
python3 tests/check_class_liskov.py
python3 registry/tools/generate_class_specs.py --check
python3 registry/tools/spec_coverage.py --check
```

Pass: `N class(es) checked, 0 Liskov violation(s)`; an `ok (fresh)  Automation.OSPatch → generated/automation.ospatch.json (N props)`
line, with the run ending `N class(es) compiled (types + orderable bases), 0 issue(s)`; and `… 0 dangling` — each exit 0.

**Shape B — a `Job` resource type:**

```
python3 tests/check_spec_examples.py
python3 registry/tools/fuzz_type_specs.py
python3 tests/check_type_standard.py
python3 registry/tools/spec_coverage.py --check
```

Pass: `… carry a validated example` (no `FAIL [EXG-…`); `OK — every spec is satisfiable and
discriminating`; `N violation(s): … 0 NEW`; and `… 0 dangling` — each exit 0.

`./scripts/signoff.sh` runs both sets with the full gate suite before you open a PR.
