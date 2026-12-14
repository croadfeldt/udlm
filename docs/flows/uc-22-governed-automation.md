# UC-22 · Governed automation — the stage

**What this settles:** how an automation is governed by **what it does**, its declared or inspected
**effect**, not merely by who may run the artifact. The automation's effect is resolved into a profile,
policy is evaluated **over that effect**, and the whole thing is scoped to a tenant boundary, all **before**
it is dispatched. A **lighter** flow: it **builds on [request-realization](request-realization.md)** and
documents only what this case adds.

> **Use Case:** `governance/governed-automation`. **Persona:** platform-engineer · **Profile:** prod.

**In one breath.** A tenant submits an automation to run. Before anything dispatches, its **effect-profile**
is resolved: the resources it targets and the actions it takes, from its *declared* intent or *derived by
inspection* when undeclared. Policy is evaluated against that profile: who may author it, who may run this
specific automation, whether its targets are in scope, what actions it may take. Sovereignty scopes it to the
tenant's estate and the approved hosts. Only an automation whose **effect** clears governance is dispatched,
and a target outside scope is refused **structurally**, whatever the automation's code says.

## What this adds over request-realization
- **The governed subject is the *effect*, not the artifact.** An automation is an `Automation` record (the
  Process family's base class: the portable statement of what a run is) whose realization touches other
  resources. What governance evaluates is its **effect-profile** (targets · actions · blast-radius), never
  just the playbook/workflow wrapper or the credential.
- **Inspect → govern → tenancy, in that order.** (1) Resolve the effect-profile, from the automation's
  *declared* intent, or *derived by content inspection* when it is undeclared. (2) Evaluate policy over the
  profile. (3) Scope to the tenant boundary. You cannot govern what you have not inspected, and tenancy is
  governance scoped to a boundary.
- **Effect is bounded structurally.** Policy bounds the **targets**; sovereignty gates the **hosts**
  (approved-list, [ADR-057](../adr/ADR-057-sovereignty-placement-and-provenance.md)); the **information
  firewall** bounds cross-boundary reach ([ADR-041](../adr/ADR-041-policy-information-firewall.md)); the
  **dependency graph** yields blast-radius *before* the run. A target outside scope is refused, regardless
  of the code.
- **Author ≠ executor; who × which-specific automation.** Authoring and execution are separate authorities
  (separation of duties); a grant is to a **specific** automation capability, not a class-wide "may run
  automation". Delegation is set-contained (UC-19/UC-20).
- **UDLM carries; the control plane decides.** UDLM carries the declared targets as data
  (`Automation.affected_entities`), the policy inputs and the scope, and records the verdict. The actions a
  run may take have no field yet, so "effect-profile" here names the targets plus those actions, not a
  registry shape. The control plane evaluates, decides, and dispatches; the
  inspection that derives an *undeclared* effect is a policy or provider capability it applies. UDLM does
  not run automation or enforce.

## The flow — only what's different
```mermaid
flowchart TD
  S["Tenant submits an automation"] --> I["Resolve effect-profile<br/>declared intent — or derived by inspection"]
  I --> G{"Govern over the effect<br/>author/run authority · targets in scope · actions allowed"}
  G -- "fails" --> X["Refuse — with the reason<br/>(out-of-scope target · unallowed action · authority)"]
  G -- "passes" --> T["Scope to tenancy<br/>tenant boundary + approved hosts (sovereignty)"]
  T -- "target outside scope" --> X
  T -- "in scope" --> D["Dispatch to the automation provider<br/>run the governed, bounded automation"]
  D --> R["Report realized effect back — audit-linked"]
```
Everything inside dispatch is request-realization; the automation provider is the realizer.

## Success criteria (from the UC)
- An automation's **effect-profile** is resolved (declared or inspected) **before** dispatch.
- Policy is evaluated over the **effect** (targets and actions), not just the artifact or credential.
- A target outside the tenant's scope, or off the approved-host list, is refused **structurally**.
- **Authoring and execution are separate authorities**; a grant is to a specific automation, not a class.
- The dispatch verdict **and** the effect-profile are recorded on the audit chain.
- The automation platform runs only the governed, in-scope automation and reports the realized effect back.

## Data · Policy · Provider
- **Data:** the `Automation` record, its declared targets (`affected_entities`; actions have no field yet), the tenant/sovereignty scope,
  and the audit record of the verdict.
- **Policy:** evaluates authoring/execution authority, target-in-scope, and action-allowed over the profile;
  deriving an *undeclared* effect by inspection, and categorizing it, is a policy/analysis step the control
  plane applies.
- **Provider:** the automation platform is the **realizer**: it runs only the governed, in-scope automation
  and reports the realized effect back for reconciliation.

## Who provides what, and when

The lifecycle answer — the personas, what a request contains, what data is added and **by whom**, why
**nobody sets placement**, and the worked VM-with-network-and-storage example — lives once in
[request-realization § Who provides what, and when](request-realization.md#who-provides-what-and-when).
It holds for every use case.

**This case's delta:** the driving persona is **`platform-engineer`**. Everything that persona relies on —
layers, tenant binding, policies, provider capability — was declared by the others *before* this
request existed, exactly as the lifecycle answer describes.

## Pointers
- Base flow: [request-realization](request-realization.md). Related: [ADR-041](../adr/ADR-041-policy-information-firewall.md)
  (information firewall), [ADR-057](../adr/ADR-057-sovereignty-placement-and-provenance.md) (sovereignty /
  approved-host), [uc-16](uc-16-policy-override-approval.md) (approval / SoD),
  [uc-19](uc-19-policy-resolution-capability.md) / [uc-20](uc-20-profile-resolution-capability.md)
  (profile-closed policy, set-containment). UC source: `governance/governed-automation`.
- The `Automation` class: `registry/classes/process/automation/_base.yaml`.
