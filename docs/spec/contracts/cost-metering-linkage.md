# UDLM — Cost / Metering Linkage (PROPOSED)

**Related:** [ADR-COST-001](../../../docs/adr/ADR-COST-001-metering-placement-reference-dont-model.md) (placement) | [information-providers.md](information-providers.md) | [ownership-sharing-allocation.md](../foundations/ownership-sharing-allocation.md)

> **This document maps to: DATA + PROVIDER.** It defines the *hooks* UDLM carries so an implementation
> can exchange cost with an external cost engine. It defines no rates and no calculation — those are
> the engine's ([ADR-COST-001](../../../docs/adr/ADR-COST-001-metering-placement-reference-dont-model.md)).

---

## 1. The reciprocal contract

Cost is a **two-way** contract between a UDLM-conformant implementation (for example, the control plane) and a cost engine — neither side owns both halves:

```text
                 outbound: metering inputs
   implementation ───────────────────────────────▶  cost engine (serve_data:cost)
   (the control plane)         resource ref + priced_by +          applies its cost model
                 resolved meterable dimensions        (rates, capex/opex math)
        ▲                                                     │
        └───────────────────────────────────────────────────┘
                 inbound: cost.attributed {capex, opex}
```

- **Outbound (the substrate and its control plane → engine):** for a resource, the implementation hands the engine (a) the `priced_by` cost-model reference and (b) the resolved values of the resource's meterable dimensions. This is the "give the engine a method to look up resource data."

- **Inbound (engine → the substrate and its control plane):** the engine returns cost (`cost.attributed`, provider-contract §10), which the implementation **consumes** — attributing it to the owning tenant, and OPTIONALLY feeding it into its own decisions (placement, budgets). 

**The engine computes; it never decides.** No placement, budget, or quota decision is delegated into the cost calculation. Those decisions stay in the implementation, where a policy makes them using returned cost as an *input* ([ADR-COST-001](../../../docs/adr/ADR-COST-001-metering-placement-reference-dont-model.md): a policy decides cost questions, a provider calculates). The cost engine is a pure function: `(resource dimensions + cost model) → cost`.

---

## 2. The three hooks UDLM carries

### 2.1 Meterable dimensions (the cost surface) — `spec.metering`

On a Resource Type Spec, a `metering.dimensions[]` list declares **what** about the resource is measurable and **where** each value is resolved from. Each dimension: `name`, `unit`, `cost_class` (**capex** = capital/allocation, amortized; **opex** = operational/usage), and a `source`:

| `source.kind` | Meaning | Resolved by the implementation from |
|---------------|---------|----------------------------------|
| `field` | a declared field/output | direct read of the Realized-state field named by `source.ref` |
| `lifecycle` | a time interval | the four-state clock (e.g. `realized_to_decommissioned`) — the amortization / usage window |
| `telemetry` | an external metric | a `serve_data` telemetry Information Provider, keyed by `source.metric` |

There is **deliberately no `formula`/`derived` kind** — UDLM declares *sources*, never computes. Combining dimensions into a number is the engine's job. This is the line that keeps calculation out of the data model.

### 2.2 Cost-model reference (the pricing anchor) — `priced_by`

A `priced_by` reference associates a resource with the external cost model that prices it:

```yaml
# schema: state-record.schema.json
priced_by:
  information_provider_uuid: <the serve_data:cost provider — the cost engine>
  external_model_id: "onprem-baremetal-2026-q3"   # opaque to UDLM
```

- On a **Resource Type Spec** → the default for all instances of the type.
- On a **realized entity** → a per-instance **override** (per-customer / per-contract pricing, whose lifecycle stays external).

`external_model_id` is a black box: UDLM never defines the cost model's contents. A policy decides **which** `priced_by` applies (type default vs instance override, per customer/contract); it is not data.

### 2.3 The lookup contract (resolution)

Given an `entity_uuid`, a conformant implementation MUST be able to resolve every declared meterable dimension to a value using its `source` (field read / lifecycle interval / telemetry lookup). That resolved set + `priced_by` is exactly the outbound half of §1. UDLM declares WHAT is meterable and WHERE each value comes from; the implementation performs the resolution; the engine does the math.

---

## 3. Worked example — a bare-metal host, capex + opex

No registry class declares `metering` yet. A `Machine.BareMetalHost` could declare, for example:

| Dimension | class | source | Meaning |
|-----------|-------|--------|---------|
| `installed_cores` | capex | field `spec.cpu.cores` | the hardware you bought … |
| `installed_memory` | capex | field `spec.memory.size` | … amortized over |
| `installed_storage` | capex | field `spec.storage.capacity` | … |
| `provisioned_hours` | capex | lifecycle `realized_to_decommissioned` | its in-service window |
| `power_kwh` | opex | telemetry `host.power.draw` | actual energy consumed |

`priced_by → onprem-baremetal-2026-q3` in the cost engine. The control plane resolves the capex dimensions from fields + the lifecycle clock and the opex dimension from a power-telemetry provider. It hands them to the engine with the `priced_by` ref, and consumes the returned `cost.attributed {capex, opex}`, attributing it to the host's owning tenant. A **VM** (`Machine.VM`) would follow the identical pattern — capex = allocated vCPU/memory/disk over `provisioned_hours`; opex = `cpu_hours_used`, `network_egress_gb`, `power_kwh`.

---

## 4. control-plane side — enabling the hooks

The cost engine registers as a provider declaring the reciprocal need:

```yaml
# illustrative: no registry schema carries this shape yet
provider:
  name: "cost engine"
  capabilities: { serve_data: { data_domains: [cost] } }
  needs_from_implementation:
    - domain: entity_lifecycle    # realized/decommissioned → amortization windows
    - domain: metering            # the meterable dimensions
```

The control plane's metering resolver walks each Resource Type's `metering.dimensions`, resolves values per `source`, and calls the engine with `{resource ref, priced_by, values}`. It consumes `cost.attributed`, attributes to the owning tenant (the accountability edge in [ownership-sharing-allocation.md](../foundations/ownership-sharing-allocation.md) §7), and MAY use the result as a placement/budget input — but that decision stays in control-plane policy, never in the engine.

---

## 5. Data · Policy · Provider

- **Data:** `spec.metering` (the meterable surface) + `priced_by` (the cost-model reference). No rates, no formulas.

- **Policy:** which `priced_by` wins (type default vs per-customer instance override); whether returned cost gates placement/budget/quota — a policy in the implementation decides both.

- **Provider:** the cost engine (`serve_data:cost`) computes; a telemetry provider (`serve_data`) supplies opex usage. The implementation consumes; neither decides on the engine's behalf.
