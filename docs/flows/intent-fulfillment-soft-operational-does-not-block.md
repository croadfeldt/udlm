# A `uses` operational dependency does not block — the stage

**What this settles:** that an operational dependency the dependent only `uses` never blocks it —
the container-uses-DNS case. It is the edge's `requirement` (`needs` | `wants` | `uses`,
service-dependencies §4), read through the operational nature: `needs` blocks the dependent; `uses`
lets it converge **degraded** and surfaces the shortfall. (`wants` also never blocks; it differs only
in pulling the target in and waiting at most its wait budget.) It builds on
[operational-dependency-cascade](intent-fulfillment-operational-dependency-cascade.md) (the `needs`
sibling) and stages the non-blocking rows of
[`intent-fulfillment-model.md`](../design/intent-fulfillment-model.md).

> **Use Case:** `intent-fulfillment/soft-operational-does-not-block`. **Persona:** platform-engineer
> · **Profile:** standard.

**In one breath.** A container operationally depends on DNS, but the edge is **`uses`** — better
with it, functional without it. DNS is unrealized. Because a `uses` dependency never blocks, the
container still converges and realizes — **degraded**, not blocked, not held; the window does not gate
it at all. The degradation is not silent: the container is surfaced as realized-degraded with a
warning naming the missing DNS and the reduced capability. Were the edge `needs`, the container would
be blocked instead — the requirement is the only thing that differs.

## The flow — only what's different

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Platform (reconciler)
    participant DNS as DNS (operational dep, uses)
    participant Ct as Container (dependent)
    C->>P: Intent (container uses DNS if it is there)
    P->>DNS: reserve? unrealized
    Note over Ct: a uses edge never blocks, the window is not consulted
    P->>Ct: reserve + realize — DEGRADED
    Ct-->>C: Realized (degraded — reduced capability)
    P-->>C: WARNING — missing DNS named, capability reduced (not silent)
    Note over Ct: were the edge NEEDS, Ct would be blocked (see the needs sibling)
```

## Invariants

- **`uses` never blocks.** The dependent converges whatever state the target is in; it is never
  `blocked_transient` or `blocked_permanent` on a `uses` or `wants` edge.
- **The window is inert for the dependent.** A `uses` dependent does not wait, so `w` does not gate
  it; the target's own fate follows the ordinary operational rows.
- **Degraded is surfaced, not silent.** Realized-degraded carries a warning naming the missing
  dependency and the reduced capability (`DEGRADED` / `partial_delivery`).
- **The requirement is the switch.** The same edge as `needs` would block; as `uses`, it degrades.
  Nature names the layer; the requirement names the blocking behavior.

## What UDLM does not decide

What "degraded" operationally means for a given workload and whether an operator is paged on it:
a control-plane or provider policy decides both, over the degraded surface UDLM declares (ADR-008). UDLM owns the `uses`-never-blocks
semantics and the degraded/partial surfacing vocabulary.

## Data · Policy · Provider (required lens — SPEC-DESIGN §29)

- **Data:** the operational edge with `requirement: uses` (declared by the class relationship); the container realized-degraded, not dangling.
- **Policy:** a `uses` operational dependency never blocks the dependent — converge degraded; `needs`
  would block.
- **Provider:** DNS unrealized; the container is realized without it, capability reduced (`DEGRADED`).

## Where each piece is specified

| Piece | Contract |
|---|---|
| The model + the non-blocking rows | [`intent-fulfillment-model.md`](../design/intent-fulfillment-model.md) (non-blocking) |
| The `needs` sibling | [operational-dependency-cascade](intent-fulfillment-operational-dependency-cascade.md) |
| Edge requirement, degraded | `docs/spec/foundations/service-dependencies.md` §4 (what `needs`, `wants` and `uses` each do to an operation; register row 199), `docs/spec/contracts/provider-contract.md` §8.3 (`partial_delivery_supported`, `DEGRADED`) |
| UC source | [`use-cases/intent-fulfillment/`](../../use-cases/intent-fulfillment/README.md) |
