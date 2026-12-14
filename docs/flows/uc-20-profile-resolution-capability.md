# UC-20 · Profile resolution and tenant onboarding — the stage

**What this settles:** where a request's profile *comes from*, and how a tenant is bound to it. An instance
declares an **approved list plus a default**; near-term, the default applies instance-wide. A tenant is
**onboarded atomically** against it: identity boundary, profile binding, quotas, and auth claims all persist
together or not at all. A **lighter** flow: it **builds on [request-realization](request-realization.md)** by
supplying the profile that flow later resolves policies from. It checks that the control plane provides profile resolution and atomic onboarding.

> **Use Case:** `cross-domain/profile-resolution-capability`. **Persona:** platform-engineer · **Profile:** fsi.

**In one breath.** The instance publishes an approved list of profiles and a default; profile resolution picks
from that list (near-term, the default applies instance-wide). Onboarding a tenant binds it to the resolved
profile and stands up its identity boundary, quotas, and auth claims as a single all-or-nothing transaction. A
compliance or sovereignty overlay is *composed with* the profile, not folded into it, and profiles are
compared as capability sets by set-containment, never ranked.

## What this adds over request-realization
- **Supplies the profile the base flow assumes.** request-realization resolves policies from a profile; this
  UC is where that profile is *resolved*, from the instance's approved list and default. A profile definition
  carries `approved` and `default` flags (`registry/profile.schema.json`).
- **Profiles are capability sets, compared by containment.** One profile is "more" than another only if its
  capability set contains the other's; there is no numeric rank. Comparison is by content, not by tier.
- **Onboarding is atomic.** Identity boundary, profile binding (membership of a policy-profile `Grouping`, universal-groups §2.2),
  quotas, and auth claims either all persist or none do. A partial tenant is never left behind.
- **Overlays compose, they don't merge in.** A compliance/sovereignty overlay is layered *with* the profile so
  it stays separable and auditable, not baked into the profile where it would be invisible.

## The flow — only what's different
```mermaid
flowchart TD
  I["Instance: approved profile list + default"] --> RES["Resolve profile<br/>(near-term: default applies instance-wide)"]
  RES --> OV["Compose compliance/sovereignty overlay<br/>(with the profile, not folded in)"]
  OV --> ON["Atomic tenant onboarding"]
  ON --> ID["Identity boundary + profile binding<br/>+ quotas + auth claims"]
  ID --> T{"All steps persist?"}
  T -- "yes" --> OK["Tenant bound to resolved profile"]
  T -- "no" --> RB["Roll back — nothing persists"]
```
Requests from this tenant then run request-realization under the bound profile.

## Success criteria (from the UC)
- The control plane resolves the instance profile from the platform approved list and default.
- Tenant onboarding binds the tenant to the resolved profile by membership of a policy-profile `Grouping`.
- Onboarding is atomic: either all steps persist or none do.
- A compliance/sovereignty overlay is composed with the profile, not folded into it.
- Profiles are capability sets compared by content set-containment, not by rank.

## Data · Policy · Provider
- **Data:** the tenant is bound to the instance profile; the compliance overlay is stored composed-but-separate.
- **Policy:** profile resolution from approved list plus default; an orchestration-flow policy enforces onboarding atomicity.
- **Provider:** the auth provider is configured with the tenant's claims-mapping reference as part of the atomic step.

## Who provides what, and when

The lifecycle answer — the personas, what a request contains, what data is added and **by whom**, why
**nobody sets placement**, and the worked VM-with-network-and-storage example — lives once in
[request-realization § Who provides what, and when](request-realization.md#who-provides-what-and-when).
It holds for every use case.

**This case's delta:** the driving persona is **`platform-engineer`**. Everything that persona relies on —
layers, tenant binding, policies, provider capability — was declared by the others *before* this
request existed, exactly as the lifecycle answer describes.

## Pointers
- Base flow: [request-realization](request-realization.md). Companion policy-resolution UC: [UC-19](uc-19-policy-resolution-capability.md). UC source: `cross-domain/profile-resolution-capability`.
- Groups, including the policy-profile grouping: [`docs/spec/foundations/universal-groups.md`](../spec/foundations/universal-groups.md).
