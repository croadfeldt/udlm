# UC-19 · Policy resolution by profile — the stage

**What this settles:** policy applicability is decided **by resolved-profile membership**. The request's
profile is resolved, only that profile's policies are evaluated, and the audit says `evaluated_pass`,
`evaluated_fail`, or `out_of_scope`, with out-of-scope kept distinct from skipped-and-passed. A **lighter**
flow: it **builds on [request-realization](request-realization.md)** and makes explicit the "resolved-profile
policies" step that flow assumes. It checks that the control plane provides policy applicability by resolved profile.

> **Use Case:** `governance/policy-resolution-capability`. **Persona:** platform-engineer · **Profile:** standard.

**In one breath.** Which policies apply is not a global sweep. The control plane resolves the request's profile
(an approved-list selection, or the platform default) and evaluates *only* the policies in that profile, by
construction. Policies outside the profile are recorded as **`out_of_scope`**, never as a silent soft-pass,
and there is no global fall-through that reaches them.

## What this adds over request-realization
- **Names the selection rule request-realization glosses.** The base flow says the "resolved-profile policies"
  are evaluated; this UC pins down *how* the set is chosen: by profile membership, by construction, not by a
  global list filtered at runtime.
- **Three-state outcomes, not pass/fail.** Every policy lands as `evaluated_pass`, `evaluated_fail`, or
  `out_of_scope` ([policy-contract §7.7](../spec/contracts/policy-contract.md)). The third state is the point:
  a policy that did not apply is honestly marked, not folded into "passed".
- **No silent soft-pass.** Out-of-scope is distinct from skipped-and-passed. A reviewer can tell "0 policies
  applied" (ungoverned) from "12 policies passed" (governed and clean); they are different facts.
- **No global fall-through.** Nothing outside the resolved profile is ever evaluated. Applicability is a
  positive membership decision, closed by construction.

## The flow — only what's different
```mermaid
flowchart TD
  R["Request"] --> RP["Resolve profile<br/>(approved-list selection or platform default)"]
  RP --> SEL["Select this profile's policies<br/>by construction"]
  SEL --> EV["Evaluate only those policies"]
  EV --> O["Three-state audit outcome<br/>evaluated_pass · evaluated_fail · out_of_scope"]
  OUT["Policies outside the profile"] -.->|never evaluated| O
```
Where these evaluations sit in the build is request-realization.

## Success criteria (from the UC)
- The control plane resolves the request's profile and selects that profile's policies by construction.
- Policies not in the resolved profile are not evaluated.
- The audit outcome distinguishes `evaluated_pass`, `evaluated_fail`, and `out_of_scope`.
- Out-of-scope policies are never recorded as skipped-and-passed (no silent soft-pass).
- No global policy fall-through evaluates policies outside the resolved profile.

## Data · Policy · Provider
- **Data:** the request records the resolved profile and its policy set; the durable `policy_results` list
  every policy with its three-state outcome.
- **Policy:** the engine resolves the profile, selects its policies by construction, and emits the three-state
  outcomes; no global fall-through.
- **Provider:** unaffected; this UC governs which policies gate the build, not how it is built.

## Who provides what, and when

The lifecycle answer — the personas, what a request contains, what data is added and **by whom**, why
**nobody sets placement**, and the worked VM-with-network-and-storage example — lives once in
[request-realization § Who provides what, and when](request-realization.md#who-provides-what-and-when).
It holds for every use case.

**This case's delta:** the driving persona is **`platform-engineer`**. Everything that persona relies on —
layers, tenant binding, policies, provider capability — was declared by the others *before* this
request existed, exactly as the lifecycle answer describes.

## Pointers
- Base flow: [request-realization](request-realization.md). Companion profile-resolution UC: [UC-20](uc-20-profile-resolution-capability.md). UC source: `governance/policy-resolution-capability`.
- The three-state outcome (§7.7): [`docs/spec/contracts/policy-contract.md`](../spec/contracts/policy-contract.md).
