# Implementing a resource type — a worked walkthrough (`Machine.VM`)

**Audience:** an engineer building **provider** support for a UDLM resource type.
**What this answers:** *"can we actually implement this?"* — yes, and here is the whole path for one type,
each step pointing to the obligation that governs it. This is a map, not a re-spec: it never restates the
contracts. It uses `Machine.VM` throughout and **extends the four-states worked example**
([`four-states.md`](../spec/foundations/four-states.md) §2.6) from *what each state record holds* to *what you do
to produce it*.

## The boundary — read this first, so you build the right thing

You implement the **provider side**: naturalize intent → reserve → build → denaturalize → report. You do
**not** decide policy, resolve placement, enforce sovereignty, or author the Realized graph — **the control
plane does** ([ADR-008](../adr/ADR-008-udlm-dcm-boundary.md)); DCM is the example implementation throughout. You **present evidence**; DCM **decides and records**. Most
over-building comes from crossing this line — see `sovereignty` / `policy` in [`GLOSSARY.md`](../../GLOSSARY.md).

## The path, end to end

**0 · Declare what you support** — [`CONFORMANCE.md`](../../CONFORMANCE.md) §4. Pick a conformance level +
profile; declare the surfaces you implement and the types + versions you support
(`Machine.VM@<version>`). Register per [`provider-contract.md`](../spec/contracts/provider-contract.md) §2.

**1 · Read the type spec** — [`registry/generated/machine.vm.json`](../../registry/generated/machine.vm.json).
Its fields, typed `outputs`, edges, and `$id`/version are the **exact contract you validate against** — resolvable
offline, no runtime late-binding (VERSIONING publish law; P4 offline closure).

**2 · Naturalize the intent** — provider-contract §2, [`data-roles.md`](../spec/contracts/data-roles.md). Translate
the UDLM request into your native VM representation. Only **execution-role** data is naturalized — role-filtered
by contract, not your discretion.

**3 · Validate-and-reserve — build nothing yet** — four-states §2.3a; provider-contract §6a;
[ADR-011](../adr/ADR-011-validate-and-reserve.md). Validate against capacity/identity/policy, **hold** the result,
and return a **`reservation_hold_uuid` + your computed realize-time facts** (the address/port you *would* assign).
Write **no** Realized state. Release the hold on TTL or failure — because you built nothing, there is nothing to
compensate.

**4 · Commit at the barrier** — four-states §2.3a. Only when DCM signals that the whole graph is reserved and every
policy has passed do you **build** the VM. This is the *only* phase that mutates infrastructure.

**5 · Denaturalize + report (the load-bearing step)** — provider-contract §1a.5, §1b. Translate the built VM back
to UDLM and report realized/discovered state **per resource** with the **identity correlation** (UDLM `uuid` ↔ your
native `vm_id`). **You write the Realized record; the control plane authors the Realized relationships from your
correlation** — you supply the correlation, it sets the edge (§1b.2; four-states §2.7). Skip this
read-back and the control plane is blind to reality (§1a.5).

**6 · Observe continuously** — P2 (observability); four-states §2.4. Emit **Discovered** with `correlation_ids`
each cycle; DCM compares it against Realized to detect drift. You never write Realized from a discovery — discovery
only reports.

**7 · Stay in bounds** — provider-contract §2a (`SOV-*`), §4 (Governance Matrix), §5 (Zero Trust). Carry
`data_classification` and `tenant_uuid`; every edit or boundary crossing is governed exactly as any other, and a
provider-owned editor is **not** an audit bypass (§1a). You **enforce nothing** — you present classification +
evidence; DCM's Matrix decides.

## What you do **not** implement (the boundary, restated — it's where people over-build)

- **Policy, placement, sovereignty enforcement, the Realized graph** — all DCM (ADR-008). You supply facts and
  correlations; DCM decides and authors.
- **A central runtime the model depends on** — validation/conversion/cascade are *evaluable data* any host runs
  offline (G1); you are not required to stand up a controller for the model to be valid.

## "Could you build from this?" — the implementability self-test

Run this checklist against the cited contracts. Every box should be checkable **from the spec alone**:

- [ ] Read `machine.vm.json (generated — authored in registry/classes/resource/compute/machine/vm.yaml)` **offline** and know every field's shape and every typed output.
- [ ] Naturalize using **only execution-role** data (data-roles).
- [ ] Reserve returning a **hold + computed facts** without building anything (four-states §2.3a).
- [ ] Commit **only** on the barrier signal.
- [ ] Denaturalize with an **identity correlation per resource** (provider-contract §1a.5).
- [ ] Emit **Discovered with `correlation_ids`** each cycle.
- [ ] Carry `data_classification` / `tenant_uuid` on every crossing (§2a).

If any box is **not** checkable from the cited contract, that is a concrete implementability gap — **file it**.
Surfacing exactly those is the point of this walkthrough.

## The deeper proof

The strongest evidence that the contract can be built is a working **TOSCA profile** for this type.
`registry/tools/tosca_emit.py` emits one and round-trips it clean.
[`docs/research/tosca-profile-spike.md`](../research/tosca-profile-spike.md) records the result and answers
"why not extend TOSCA".

## The contracts you build against (CONFORMANCE §5)

Required, not excludable (CONFORMANCE §5.1 to §5.3) — **foundations** (context-and-purpose, data-model-core,
foundations, entity-types, four-states, layering-and-versioning, ownership-sharing-allocation), **wire**
(identifier-scheme, time-and-clock, error-model, event-catalog, schema-sharing), **operational**
(retry-semantics, rate-limit-and-backpressure, provider-contract, policy-contract, data-store-contracts).
§5.4 to §5.7 name more, some required and some excludable. The **test suite** (CONFORMANCE §8) is what certifies you did it.
