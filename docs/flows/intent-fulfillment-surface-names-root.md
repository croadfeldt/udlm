# Surface names the root — the stage (must-reject)

**What this settles:** the content obligation on the consumer surface — a chain failure must name the
**root** unsatisfied dependency and the chain it took down, not only the proximate member. A surface
that says "container failed" without naming that the container was `blocked_permanent` because its PVC
was refused is **refused as insufficient surfacing**, even though it did emit a warning. It stages the
surfacing constraint that gates every cell of
[`intent-fulfillment-model.md`](../design/intent-fulfillment-model.md), paired with
[operational-transitive-refusal](intent-fulfillment-operational-transitive-refusal.md).

> **Use Case:** `intent-fulfillment/surface-names-root` (must-reject). **Persona:** platform-engineer
> · **Profile:** standard.

**In one breath.** A PVC is refused, taking down the container that operationally depends on it and
the app above. If the platform surfaces only "container failed," the consumer is sent to fix the wrong
thing. The surfacing contract requires the **root** (the PVC and its violated rule) plus the chain, so
the consumer acts on the cause. Naming the proximate failure is not the same as naming the root; a
root-less surface does not satisfy the contract, warning or no warning.

## The flow — only what's different

```mermaid
flowchart TD
    F["Chain failure: PVC refused → container blocked_permanent → app"] --> S{"What does the surface name?"}
    S -->|"only the proximate member ('container failed')"| R["REFUSED — insufficient surfacing;\nthe consumer chases the symptom"]
    S -->|"root (PVC + rule) + the chain"| A["ACCEPTED — consumer acts on the cause"]
    R -.corrective.-> A
```

## Invariants

- **Content, not just presence.** Emitting a warning is necessary but not sufficient; it must name
  the root and the chain.
- **Root over proximate.** "Container failed" is the symptom; "PVC refused (rule X) → container →
  app" is the surface the contract requires.
- **No blame-shift to the consumer.** "They could have traced the chain themselves" is not a defense.
- **Every path.** The root-naming obligation holds on every chain-failure path, transient or
  permanent.

## What UDLM does not decide

The presentation medium and channel of the surface, and any localization — the control plane's concerns over
the surfacing contract UDLM declares (ADR-008). UDLM owns the obligation: root dependency + chain,
always.

## Data · Policy · Provider (required lens — SPEC-DESIGN §29)

- **Data:** the surface must carry the root unsatisfied dependency and the transitive chain, not just
  the immediate member. The record stores only the immediate blocker, in `blocked_on`. The surface finds
  the root by walking the chain (DEP-017).
- **Policy:** the surfacing contract requires root + chain; naming only the proximate member is
  refused.
- **Provider:** reports the root failure; the platform composes it into a rooted surface rather than a
  proximate one.

## Where each piece is specified

| Piece | Contract |
|---|---|
| The surfacing constraint over the matrix | [`intent-fulfillment-model.md`](../design/intent-fulfillment-model.md) |
| The chain it surfaces | [operational-transitive-refusal](intent-fulfillment-operational-transitive-refusal.md) |
| The silent-partial sibling | [surfacing-mandatory](intent-fulfillment-surfacing-mandatory.md) (case 009 of the family) |
| The four fulfillment conditions and `blocked_on` | `docs/spec/foundations/service-dependencies.md` §13, DEP-017 (a member that has not realized says why and names its immediate blocker); `registry/state-record.schema.json` `status.conditions[]` |
| UC source | [`use-cases/intent-fulfillment/`](../../use-cases/intent-fulfillment/README.md) |
