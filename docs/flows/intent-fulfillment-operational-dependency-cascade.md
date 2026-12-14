# Operational dependency cascade — the stage

**What this settles:** how an intent behaves when a member operationally depends on another that
cannot realize now for a **transient** reason — the container-needs-PVC case. The dependency
*nature* is **operational** (a Realized-layer "can't function without" coupling, directional), so
the dependent is **blocked** while its dependency is unsatisfied, and — the window being open
(`w>0`) — it **converges** the moment the dependency does. It builds on
[request-realization](request-realization.md); the new twist is that a member's implementation is
gated on another member's, and the block is *transient*, not a failure. The model this flow stages
is [`intent-fulfillment-model.md`](../design/intent-fulfillment-model.md) (the operational ·
transient rows).

> **Use Case:** `intent-fulfillment/operational-dependency-cascade`. **Persona:** platform-engineer
> · **Profile:** standard.

**In one breath.** A container operationally depends on a PVC, and the edge is `needs`; the PVC has no storage capacity
yet (transient). Because the coupling is operational, the container does not realize dangling
against a volume that is not there — it is classified **blocked_transient** and waits. Independent
members (a ConfigMap, an unrelated service) realize now — the operational block is scoped to the
directional chain, not the whole intent. The reconciliation loop keeps re-attempting the PVC; when
capacity frees, the PVC realizes and the container converges behind it, with no new request. The
consumer is told throughout: a warning names the **PVC as the root**, why it waits, and that the
container will converge.

## The flow — only what's different

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Platform (reconciler)
    participant PVC as PVC (operational dep)
    participant Ct as Container (dependent)
    participant Ind as Independent members
    C->>P: Intent (container operationally depends on PVC, plus independents)
    P->>Ind: reserve + realize (no dependency on PVC)
    Ind-->>C: Realized
    P->>PVC: reserve? no eligible storage capacity (transient)
    P->>Ct: hold — dependency unsatisfied
    Note over Ct: status = blocked_transient (not failed, not dangling)
    P-->>C: WARNING — root=PVC (transient capacity), container converges when PVC does
    loop reconciliation (w > 0)
        P->>PVC: re-attempt reserve
    end
    PVC-->>P: capacity freed, PVC Realized
    P->>Ct: recompute dependents, then reserve + realize
    Ct-->>C: Realized (converged)
    P-->>C: warning clears
```

## Invariants

- **Operational = blocked, never dangling.** A container is never realized pointing at a PVC that
  is not there; while the PVC is unsatisfied the container is `blocked_transient`.
- **The block is scoped to the directional chain.** Members with no operational dependency on the
  PVC realize now; the block does not spread to the whole intent.
- **Convergence is the existing loop.** With `w>0` the container carries no new machinery — the
  `reserve → recompute-dependents` loop realizes the PVC then the container.
- **The root is named.** The surface names the PVC (the root unsatisfied dependency), not just
  "container waiting" — the surfacing contract (case 008 of the family) applies here.

## What UDLM does not decide

The **window value** (`w`) and whether a stalled transient member is eventually given up or waits
forever, and the schedule on which the reconciler re-attempts: a control-plane policy decides these, over
the window and nature UDLM declares (ADR-008). UDLM defines the operational nature, the `blocked_transient`
status, the convergence-order contract, and the surfacing obligation; the control plane's reconciler drives them.

## Data · Policy · Provider (required lens — SPEC-DESIGN §29)

- **Data:** the operational (`needs`, directional) dependency edge; the container's `blocked_transient`
  status; the PVC as the named root.
- **Policy:** operational nature blocks the dependent while unsatisfied; independents proceed; the
  block is transient, so it converges rather than fails.
- **Provider:** reports no eligible storage now, then capacity freed; the PVC reserves and realizes,
  the container behind it.

## Where each piece is specified

| Piece | Contract |
|---|---|
| The model + the matrix cell | [`intent-fulfillment-model.md`](../design/intent-fulfillment-model.md) (operational · transient) |
| Reservation vs activation | ADR-011 (validate-and-reserve) |
| Edge requirement (`needs`/`wants`/`uses`) | `docs/spec/foundations/service-dependencies.md` §4 (what each requirement does to an operation; register row 199), ADR-027 |
| The four fulfillment conditions and `blocked_on` | `docs/spec/foundations/service-dependencies.md` §13, DEP-017 (a member that has not realized says why and names its immediate blocker); `registry/state-record.schema.json` `status.conditions[]` |
| UC source | [`use-cases/intent-fulfillment/`](../../use-cases/intent-fulfillment/README.md) |
