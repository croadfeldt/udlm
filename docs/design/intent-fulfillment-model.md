# Intent fulfillment — dependencies (with a nature) + a convergence window

**What this is:** the design note behind
[ADR-052](../adr/ADR-052-intent-fulfillment-dependency-nature.md). It settles how a declared
multi-resource intent behaves when it cannot be fully satisfied at once: which members realize,
what happens to the ones that cannot, and what the consumer is told. A fixture review in the
example implementation surfaced the question. Across a design conversation the maintainer
reduced it to one insight: **peer-atomicity is not a flag; it is a dependency of a different
nature.** The earlier framings (best_effort / all_or_nothing, a three-outcome cancellation axis,
an `atomic` flag) all dissolved into it. The whole model is therefore **dependencies + a
convergence window**. It extends the dependency concept the registry already ships
(`dependencies[].requirement`, the reconciliation loop) rather than adding a parallel mechanism.
This note is the reference; the corpus family `use-cases/intent-fulfillment/` samples the matrix
below, and a flow per case lives under [`docs/flows/`](../flows/README.md). ADR-052 has since
ruled the five calls named at the end. The `nature` field is not yet in any schema; that follows
as an implementing change.

## The two knobs

A dependency edge carries a **nature**:

- **operational** — a coupling at the **Realized** layer: "can't function without" (a container
  needs its PVC). It is **directional**. On failure it cascades down the directional operational
  chain; members independent of that chain proceed. This is what a `depends_on` edge's
  `requirement` (`needs` | `wants` | `uses`, service-dependencies §4) already describes. The nature
  names the layer the coupling binds at. The requirement says whether an unsatisfied operational
  edge blocks the dependent (`needs`) or only degrades it (`wants`, `uses`).
- **request** — a coupling at the **Intent/Requested** layer: "I want these as a unit" (ten VMs
  all-or-none; a primary and its replica for one HA requirement). It can be **mutual**. It binds
  at **request time**, and that single binding yields both atomic faces for free: the unit is
  **held together** until every member is satisfiable (hold-all activation) and **cancelled
  together** if any member cannot be (cancel-all). No `atomic` flag is needed — atomicity is what a
  request-nature edge *is*.

The **convergence window** `w` is the only other dial: how long a member that cannot realize now
is allowed to converge before it is given up. `w=0` is fail-fast, `w=N` is
converge-then-give-up, `w=∞` is defer indefinitely. The window is the **sole**
converge-versus-fail-fast control.

The window governs **transient** members only. A member's **status** is orthogonal to the window:

- **transient** — cannot realize now for a reason that may clear (no capacity yet); it converges
  when it can, bounded by `w`.
- **permanent** — cannot realize at all unless the intent changes (a policy violation); it is
  **refused immediately, regardless of `w`**. Waiting cannot help, so the window is inert.

A member **blocked by a dependency** inherits the dependency's status **transitively**:
transient → waits (blocked_transient), permanent → refused (blocked_permanent),
cancelled → dependency_cancelled. That inheritance is what makes a chain behave coherently:
the root's status flows down the operational chain, and the request nature couples the unit.

### The convergence-status classification

Every member carries one of a closed set of statuses. This vocabulary is the data point UDLM
owns; the control plane drives entities through it:

| Status | Meaning |
|---|---|
| `realized` | the member is live (Realized) |
| `converging` | actively being (re)attempted by the reconciliation loop |
| `blocked_transient` | held, waiting on a transiently-unsatisfied dependency; converges when it clears |
| `blocked_permanent` | refused because a dependency is permanently refused (inherited) |
| `refused` | permanently unrealizable under the current intent (needs an intent change) |
| `dependency_cancelled` | given up because a dependency it required was given up / cancelled |
| `cancelled` | given up as part of a request-unit cancel-all, or a fail-fast give-up at `w=0` |

## The complete permutation matrix

Every combination of **nature** {operational, request-mutual, non-blocking} × **member status**
{transient, permanent} × **window** {`w=0`, `w=N`, `w=∞`}: eighteen cells. The running
illustration uses three cases. An **operational** case is a container that depends on a
persistent volume claim (PVC), with an app above the container. A **request** case is ten peer
VMs coupled as a unit. A **non-blocking** case is a container that `uses` DNS. In each cell, the
*affected member* is the one that cannot realize now (the dependency target, or the coupled
peer). Each cell states **(realized members | affected member fate | consumer surface)** and the
corpus UC that exercises it. Every cell is either authored directly or an **explicit derivation**
of another (permanence makes the window inert; a non-blocking dependent's fate is window-invariant), so
no cell is unmapped.

### operational nature (directional; independents proceed)

| Status × window | Realized members | Affected member fate | Consumer surface | Corpus |
|---|---|---|---|---|
| transient · `w=0` | independents only | PVC given up now (fail-fast); container **dependency_cancelled** | refusal-with-resolution naming the PVC (given up at `w=0`) + the cancelled container | UC-005 (`w=0` arm) |
| transient · `w=N` | all, if the PVC converges within `N`; else independents only | PVC **blocked_transient** → realized, or given up at window expiry; container waits → proceeds, or dependency_cancelled | warning naming the PVC + expected resolution; escalates to refusal if the window expires | UC-001, UC-005 (`w=N` arm) |
| transient · `w=∞` | independents now; PVC + container on convergence | PVC **blocked_transient** (pending); container **blocked_transient** (inherited) | warning naming the root PVC + the chain, "will converge" | UC-001, UC-007, UC-005 (`w=∞` arm) |
| permanent · `w=0` | independents only | PVC **refused**; container **blocked_permanent**; app **blocked_permanent** (chain) | refusal-with-resolution naming the **root** PVC + its rule + the chain | UC-002 |
| permanent · `w=N` | independents only | identical to `w=0` — permanence makes the window inert | refusal-with-resolution, root + chain | derivation of permanent · `w=0` (UC-002) |
| permanent · `w=∞` | independents only | identical to `w=0` — refused immediately, never held | refusal-with-resolution, root + chain | derivation of permanent · `w=0` (UC-002) |

### request-mutual nature (binds at request time; hold-all up / cancel-all down)

| Status × window | Realized members | Affected member fate | Consumer surface | Corpus |
|---|---|---|---|---|
| transient · `w=0` | none | whole unit **cancelled** now (cancel-all); blocking peer given up | refusal-with-resolution naming the peer + the request coupling | UC-003 (cancel arm), UC-005 |
| transient · `w=N` | all atomically, if the peer converges within `N`; else none | unit **held** (hold-all) → all activate; or cancel-all at window expiry | warning: unit held, names the blocking peer; escalates to cancel-all refusal on expiry | UC-003 (hold arm), UC-005 |
| transient · `w=∞` | none until convergence, then all atomically | unit **held** (hold-all) indefinitely | warning: unit held, names the peer | UC-003, UC-007 (request-unit derivation) |
| permanent · `w=0` | none | whole unit **cancelled** (cancel-all); peer **refused** | refusal-with-resolution naming the peer + that the coupling cancels the unit | UC-003 (permanent cancel-all) |
| permanent · `w=N` | none | identical to `w=0` — permanence makes the window inert | refusal-with-resolution, peer + coupling | derivation of permanent · `w=0` (UC-003) |
| permanent · `w=∞` | none | identical to `w=0` — cancelled immediately, never held | refusal-with-resolution, peer + coupling | derivation of permanent · `w=0` (UC-003) |

### non-blocking (operational `uses` or `wants`; the dependent never blocks)

A `uses` or `wants` dependency never blocks its dependent, so the **container's** fate is
window-invariant — it converges **degraded** in every cell. Only the **target's** own fate (DNS)
varies, and it varies exactly as an operational-transient / permanent member would (the rows above).
The window is therefore inert for the dependent. The running case is `uses`: the container does not
wait for DNS. Under `wants` the container would first wait for the DNS attempt, at most its wait
budget (DEP-022); the outcome in every cell is the same.

| Status × window | Realized members | Affected member fate | Consumer surface | Corpus |
|---|---|---|---|---|
| transient · `w=0` | container (degraded) + independents | container **realized-degraded**; DNS given up per its own `w` | warning: container degraded, DNS unrealized, reduced capability | UC-006 |
| transient · `w=N` | container (degraded) + independents | container **realized-degraded** (heals if DNS converges); DNS blocked_transient | warning: container degraded; clears if DNS converges | derivation of non-blocking transient · `w=0` (UC-006) + DNS follows operational-transient |
| transient · `w=∞` | container (degraded) + independents | container **realized-degraded**; DNS pending | warning: container degraded, DNS pending | derivation of non-blocking transient · `w=0` (UC-006) |
| permanent · `w=0` | container (degraded) + independents | container **realized-degraded** (permanently); DNS **refused** | warning: container permanently degraded, DNS refused with reason | UC-006 (permanent derivation) |
| permanent · `w=N` | container (degraded) + independents | identical — non-blocking, window inert | warning: permanently degraded | derivation of non-blocking permanent · `w=0` (UC-006) |
| permanent · `w=∞` | container (degraded) + independents | identical — non-blocking, window inert | warning: permanently degraded | derivation of non-blocking permanent · `w=0` (UC-006) |

### What the matrix shows

Three readings fall straight out of it:

- **The window collapses under permanence.** Six of the eighteen cells (every permanent row at
  `w=N` and `w=∞`) are identical to their `w=0` sibling: a permanent member is refused immediately,
  so the converge-versus-fail-fast dial has nothing to act on. The window is a **transient-member**
  control.
- **Non-blocking collapses the dependent's fate.** A `uses` or `wants` edge never blocks, so the
  dependent converges degraded across all six non-blocking cells; only the target's own fate moves,
  and it moves as an
  ordinary operational member. Two more cells are derivations for that reason.
- **The two must-reject cases are surface-column constraints, not cells.** UC-008
  (`surface-names-root`) and UC-009 (`surfacing-mandatory`) do not occupy a single cell. They
  assert what the **consumer surface** column must contain in *every* cell: a warning (transient)
  or a refusal-with-resolution (permanent) that names the **root** unsatisfied dependency and the
  chain. Never a silent field, and never only the proximate member. They gate the whole matrix.

Counting: **eighteen cells, zero unmapped.** Ten are exercised directly by an authored UC arm
(UC-001/002/003/005/006/007 across their `w` variants). Eight are explicit derivations (the six
window-inert permanent repeats plus the non-blocking dependent-invariance repeats). The surfacing
contract (UC-008/009) constrains every cell's surface column.

## Grounding in the existing model

Nothing above is a new mechanism; each piece names an existing surface:

- **`lifecycle_state` (Intent → Requested → Realized).** The natures bind at different states:
  a **request** coupling binds at Requested (the readiness barrier is a hold at Requested), an
  **operational** coupling binds at Realized (it is about functioning, which is a Realized-layer
  property). This is why request-atomicity is "held at Requested, activated to Realized as a unit."
- **ADR-011 (validate-and-reserve).** The request nature relies on **reservation being distinct
  from activation**. A held unit reserves each member where it can, and no reservation becomes an
  activation until every member can activate. So a member that reserved early is never left running
  while its siblings are held.
- **The reconciliation loop (`reserve → recompute-dependents`).** Convergence is not new code — it
  is the existing loop re-attempting a blocked_transient member and recomputing its dependents,
  which is what carries a `w>0` member from pending to realized and cascades a status change down
  the chain.
- **`dependencies[].requirement: needs | wants | uses`** (service-dependencies §4, register row
  199; it replaced `strength: hard | soft`). The operational nature's block-versus-degrade behavior
  *is* the requirement: `needs` blocks the dependent; `wants` and `uses` let it converge degraded.
  The nature names the layer; the requirement names the blocking behavior at that layer.
- **`DEGRADED` / `partial_delivery` (provider-contract).** A degraded implementation and a
  surfaced partial are expressed through the provider contract's existing degraded/partial vocabulary,
  not a new status.

## The UDLM / control-plane boundary (ADR-008)

The single new data point UDLM adds is the **nature** on the dependency edge. Everything else
UDLM contributes is vocabulary and contract; the mechanics are the control plane's.

| UDLM — the data points + contracts | the control plane — operationalize, via policies |
|---|---|
| the **nature** on the dependency edge (`request` \| `operational`) — the ONE new field | the reconciler walking the graph + convergence order (`reserve → recompute-dependents`, exists) |
| the dependency edges and their requirement (`dependencies[].requirement`, exist) | **policies** deciding the window value and the cascade behavior (cascade-cancel vs hold-and-surface) |
| the **convergence-status classification** {converging, blocked_transient, blocked_permanent, dependency_cancelled, realized, refused, cancelled} | the actual cancellation / rollback / cascade execution |
| the **propagation semantics** (operational cascades directionally; request couples the unit; `wants` and `uses` never block) | evaluating the surfacing contract at runtime, emitting the warning / refusal |
| the **surfacing contract** (name the root dependency + the chain) + the **window** as an intent field | reading the window/nature off the intent and driving convergence to them |

UDLM defines the vocabulary of states and how they flow; the control plane's policies decide what
to do when a chain cannot converge. No `atomic` flag and no best_effort/all_or_nothing axis exists
anywhere in either half.

## The ruling surface — now ruled (ADR-052)

The corpus measured the model; the maintainer then made all five calls in
[ADR-052](../adr/ADR-052-intent-fulfillment-dependency-nature.md). Recorded here so the note and
the decision stay in step:

- **The default window** → **defer (converge)** when the intent states none; the give-up *bound* on
  a `w=N` window is a control-plane policy (a wall-clock value would breach T3), and a profile may
  set a different default. Safe because surfacing is mandatory — a deferring member converges *in the
  open*, never silently.
- **The placement of `nature`** → **one attribute on the single existing dependency edge**, not a
  second edge family. `nature` is the only new field in the portable model.
- **The convergence-status set** → the **seven values confirmed and complete**, computed as a
  **derived projection (never stored)** per ADR-048; `cancelled` and `dependency_cancelled` stay
  **distinct** (different provenance; the root must be nameable). Since then rule DEP-017 records
  four of them on the record: `blocked_transient`, `blocked_permanent`, `refused` and
  `dependency_cancelled` are a closed family of `status.conditions[].type`.
- **The surfacing contract** → a warning (transient) / refusal-with-resolution (permanent) MUST
  carry the **root** dependency, the **chain**, the blocking **nature**, the **verdict**, and — for
  a refusal — the **resolution**. Naming only the immediate member is insufficient; a silent field
  is refused.
- **The request/operational mapping** → **confirmed** as the load-bearing reduction (request =
  intent-layer atomicity; operational = realized-layer functional coupling).

## Where each piece is specified

| Piece | Home |
|---|---|
| The corpus (the eighteen cells sampled) | [`use-cases/intent-fulfillment/`](../../use-cases/intent-fulfillment/README.md) |
| A flow per case | [`docs/flows/`](../flows/README.md) (intent-fulfillment entries) |
| Reservation-not-activation | ADR-011 (validate-and-reserve) |
| Edge model (`requirement`, `edge_type`) | `docs/spec/foundations/service-dependencies.md` §4, ADR-027 |
| Degraded / partial delivery | `docs/spec/contracts/provider-contract.md` (`DEGRADED`, `partial_delivery`) |
| The nature field + statuses + windows | [ADR-052](../adr/ADR-052-intent-fulfillment-dependency-nature.md) (ruled; the four blocked and refused statuses are condition types in `registry/state-record.schema.json`; `nature` is in no schema yet) |
