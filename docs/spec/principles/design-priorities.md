# UDLM — Design Priorities

**Related Documents:** [Foundational Abstractions](../foundations/foundations.md) | [Authority Tier Model](../governance/authority-tier-model.md) | [Provider Contract](../contracts/provider-contract.md) | [Policy Contract](../contracts/policy-contract.md)

>
> Design priorities govern every decision across all three abstractions. They are not guidelines — they are the decision framework used when priorities conflict. Every contributor, implementer, and reviewer of a UDLM implementation should apply this framework.

---

## Design Principles as Interoperability Substrate

The four principles below are **invariant**. Any implementation conformant to UDLM must honor them; they are the **immutable ground rules** of the [substrate](../../../GLOSSARY.md) — the shared, implementation-neutral layer every conformant peer binds to. Specific enforcement strictness, threshold values, and operational trade-offs are implementation choices (a peer implementation could pick differently and still be a valid UDLM peer). The principles themselves are not negotiable.

When priorities conflict, higher priorities win. When there is no conflict, all four apply simultaneously.

---

### Priority 1 — Industry Best Practices for Security

Security is not a feature, a profile option, or a compliance checkbox. It is the baseline that every other design decision must respect.

**What this means:**

Security properties — value separation, rotation, audit trails, idle detection, algorithm baselines, scoped credentials, revocation propagation, shadow mode evaluation — are **architecturally present in every profile**. What profiles control is enforcement strictness, threshold values, and automation level — not whether the security property applies.

**The `homelab` profile is "security with minimal operational overhead" — not "minimal security."**

A `homelab` profile implementation keeps every one of these properties, only scaled down. Here a *[credential](../governance/credentials.md)* is a consumer-facing secret brokered under the credential contract:

- Rotates credentials (at longer intervals with manual triggers acceptable — not never)
- Detects idle credentials (at a generous threshold — not never)
- Enforces a cryptographic-algorithm baseline by **denying weak algorithms via a forbidden list**, rather than leaving the approved set open (`approved_algorithms` is never null)
- Runs shadow mode on contributed policies (always — not optionally)
- Audits the first retrieval of a provisioned credential (always — not sometimes)
- Maintains a **revocation registry** — the fast "revoked-but-not-yet-expired" check every component consults per request (with a bounded cache TTL — not disabled)

Every one of these security properties is present in `homelab`; only its enforcement strictness and operational automation are scaled down.

**When security and convenience conflict, security wins** — but the design must find a way to make the secure option easy. A security model that is routinely bypassed because it is too burdensome has failed at both security and usability. The profile system is the mechanism: the right profile makes secure behavior automatic, not effortful.

**Security properties that are non-negotiable in all profiles** — this table is the single normative list. The `homelab`-profile narrative above illustrates it, the Profile Scaling Table shows the direction each property scales, and the `DPO-*` rules enforce it — none re-defines it:

| Property | Rule | Reference |
|----------|------|-----------|
| Credential values never in implementation-internal stores of consumer-facing credentials | Absolute, no profile exception | [credentials](../governance/credentials.md) |
| Governance Matrix always boolean | Scoring never applies to boundary decisions | [governance-matrix](../governance/governance-matrix.md) |
| Every provider dispatch requires scoped interaction credential | Substrate requirement | [credentials](../governance/credentials.md) |
| Shadow mode on all contributed policies | Substrate requirement | [federated-contribution-model](../governance/federated-contribution-model.md) |
| Bounded auto-approve threshold in all profiles | Substrate requirement | [authority-tier-model](../governance/authority-tier-model.md) |
| First credential retrieval always audited | Substrate requirement | [credentials](../governance/credentials.md) |
| Forbidden algorithm baseline always enforced | Substrate requirement (no null approved_algorithms) | [credentials](../governance/credentials.md) |
| Revocation registry always maintained | Substrate requirement | [credentials](../governance/credentials.md) |

---

### Priority 2 — Ease of Use

A UDLM implementation exists to enable self-service for consumers. If the right path is also the hard path, consumers will find other paths — and those other paths are ungoverned.

**What this means:**

The secure path must also be the easy path. Profile defaults should work for most deployments without customization. Ordinary requests should auto-approve without human intervention. Policy authoring should not require deep policy-language expertise for common patterns. Consumer-facing surfaces (GUIs, scoring models, contribution endpoints) exist to make governed behavior less operationally burdensome.

**Ease of use serves security.** An organization that finds the system too cumbersome and routes requests outside it has eliminated all of its security benefits. A team that circumvents credential management because it's too complex has no credential management.

**The design principle:** When implementing a security requirement, simultaneously design the ease-of-use mechanism that makes it effortless to comply with. A scoring model's auto-approval threshold (not making every request require human review) is ease of use in service of security.

**Human-in-the-loop is never the platform's default — and always the organization's option.** This priority governs what the **platform builds as its defaults**: a *platform* design that constructs a mandatory human gate where a declared policy could decide has failed this priority (`DPO-007`). The goal is automated, policy-driven governance where a *policy* decides. And `route-to-review` exists so a governed **exception** has an auditable path. What an **organization declares** is a different matter entirely. An approval ceremony an estate writes into its own change policy is a legitimate, priced, visible disposition the platform enables and never judges (the operational response matrix, `docs/design/operational-response-matrix.md` — *approved* is a first-class response).

**Things that should be easy in all profiles:**
- Requesting a standard resource (auto-approve for clean requests)
- Authoring a common policy without specialized expertise
- Retrieving a credential after resource provisioning (direct API call)
- Understanding why a request was scored a certain way
- Contributing a policy through an API rather than a manual workflow

---

### Priority 3 — Extensibility and Capability Grouping

The profile system, compliance domain overlays, policy groups, capability extensions, and registry governance make UDLM adaptable to arbitrary organizational requirements without code changes.

**What this means:**

New compliance requirements should be expressible as policy additions within the existing framework. New provider types should fit the existing Provider base contract. New deployment contexts should be addressable through profile configuration. A substrate that requires modifying source code for each new deployment context is not a substrate — it is a template.

**Grouping is the mechanism for extensibility.** Compliance domain overlays compose with base profiles. Policy groups compose with profile policies. Capability extensions compose with base provider contracts. The three-abstraction model (Data, Provider, Policy) is the foundation that makes all of this compositional.

**Extensibility must not compromise security or usability.** An extension mechanism that allows downstream users to disable security properties (rather than scale them) fails priority 1. An extension mechanism that requires expertise to configure fails priority 2. Hard constraints (bounded auto-approve, value-separation for credentials) are precisely the boundaries that prevent extensibility from undermining security.

---

### Priority 4 — Fit for Purpose

A UDLM implementation must manage data center infrastructure lifecycle. All of the above is in service of this purpose. An architecturally beautiful system that cannot provision a VM, track its drift, and decommission it cleanly has failed at its reason for existing.

**What this means:**

Design decisions that serve priorities 1–3 but break the end-to-end lifecycle (request → provision → operate → decommission) are not acceptable. Every capability added must have a clear answer to "how does this serve the lifecycle management mission?"

Fit for purpose is not a fourth priority that can be traded against the first three — it is a precondition. If a design cannot fulfill its stated purpose, priorities 1–3 become irrelevant. This is why it is listed fourth rather than first: it is assumed, not aspirational.

---

## Applying the Priorities — Decision Framework

The sequence below is **descriptive design rationale** — it records how the priority order resolves a conflict, so a reader can reconstruct *why* a decision went the way it did. It is not a runbook and not enforced by tooling: the concrete, testable thresholds an implementation must meet live in [CONFORMANCE](../../../CONFORMANCE.md), and this document stays at the level of *principle*. Read the steps as "the priority order implies…", not as commands.

When priorities seem to conflict, the resolution follows this order:

```
1. Does this design decision compromise a non-negotiable security property?
   YES → redesign until it does not. No exceptions.

2. Does the secure option create significant operational burden?
   YES → design the ease-of-use mechanism simultaneously.
         The secure path must also be the easy path.
         If you cannot make it easy enough, reconsider whether the
         security property is correctly scoped.

3. Can this behavior be expressed through the existing profile/policy/extension system?
   YES → use it. Do not add new mechanisms when existing ones suffice.
   NO  → extend the existing mechanism before creating a new one.

4. Does this design decision support the complete lifecycle?
   NO  → do not proceed until it does.
```

### Common Misapplications

**"We can disable X in the homelab profile for simplicity."**
Wrong application. The homelab profile scales down operational burden, not security properties. The question is: what is the minimum viable implementation of X that requires no operational overhead? That is what the homelab profile gets.

**"Security is too complex for our users, so we'll make it optional."**
Wrong application. If security is too complex, the design of the security mechanism needs to improve (priority 2). Making security optional removes it — that fails priority 1. Design a simpler mechanism that achieves the same security outcome.

**"We need a new mechanism for this capability."**
Wrong starting point (priority 3 failure). The question is: can this be expressed through profiles, policies, provider capability extensions, or compliance overlays? Usually yes. If genuinely not, extend the nearest existing mechanism rather than creating a new one.

**"This edge case isn't part of the lifecycle."**
Wrong framing (priority 4). Every edge case in the lifecycle — partial realization, compensation, drift remediation, credential revocation on decommission — is part of the lifecycle. Fit for purpose means handling the complete lifecycle, not just the happy path.

---

## Profile Scaling Model (Definition)

The profile system is the primary mechanism for expressing priorities 1–3 simultaneously. Understanding what profiles control — and what they do not — is essential to applying the priority order correctly.

**Profiles control:**
- Enforcement strictness (how strictly a security property is enforced)
- Threshold values (how long, how often, how many)
- Automation level (automated vs manual trigger)
- Approval tier (auto-approve vs human review vs verified vs authorized)
- Review periods (how long shadow mode runs before promotion)

**Profiles do not control:**
- Whether a security property is present (it always is)
- Which non-negotiable constraints apply
- Whether the audit trail is maintained (always maintained; retention varies)
- Whether the data model is valid (schema conformance is not profile-dependent)

### Named Profiles (Substrate Vocabulary)

UDLM defines the following named profiles as the substrate vocabulary. Implementations may extend with additional named profiles but must support the substrate set so that artifacts and contributions referencing these names interoperate across peers.

- `homelab` — security with minimal operational overhead
- `dev` — developer/lab settings with relaxed thresholds
- `standard` — typical production-ish defaults
- `prod` — strict production
- `fsi` — financial-services-industry compliance overlay
- `sovereign` — sovereignty/regulated-jurisdiction overlay

### Profile Scaling Table (Reference)

The table below shows the **shape** of profile scaling: each dimension and the direction it runs, loose to tight. It assigns no point to any posture. Which point a profile takes is that profile's composed choice; what each standard posture takes is stated by the UDLM Profile Set (row 140: UDLM ships the profile mechanism, not the postures). Profiles are **composed sets, not ordered levels** ([ADR-007](../../adr/ADR-007-profile-model.md)): there is **no monotonic total order across profiles**. "Present" means the property is architecturally required in every profile; what varies is the configuration.

| Security property | Present in every profile? | Loose end → tight end | Setting |
|------------------|---------------------------|----------------------|---------|
| Credential rotation | Yes | long interval, manual trigger → short interval, hardware-triggered | `credential.rotation` |
| Idle detection threshold | Yes | days → hours | `credential.idle_detection_threshold` |
| Algorithm baseline | Yes (forbidden list always applies) | forbidden list only → approved list → FIPS-only → HSM-generated only | `crypto.allowed_algorithms` |
| Shadow mode on contribution | Yes, always on | — | — |
| First retrieval audit | Yes, always | — | — |
| Revocation cache TTL | Yes | minutes → seconds | `credential.revocation_check_frequency` |
| Auto-approve threshold | Yes | looser → strictest | `authority.auto_approve_threshold` |
| Step-up MFA for credentials | Yes (optional at the loose end) | optional → sensitive types → all types → hardware MFA → mTLS | `credential.value_retrieval_auth_required` |
| FIPS level | Yes (none required at the loose end) | none → Level 1 → Level 2 → Level 3 | `credential.fips_140_level_required` |
| IP binding | Yes (not required at the loose end) | not required → required | `credential.ip_binding_required` |
| Hub contribution auto-approve | Yes | auto-approve → human review → verified → authorized | `contribution.auto_approve_from_hub` |

---

## Authority Tiers (Model Definition)

UDLM defines an ordered authority tier vocabulary that applies to requests, policy contributions, provider registrations, and any pipeline decision requiring human authorization. The tier vocabulary is the substrate; the runtime enforcement mechanisms are implementation choices.

> **Full specification:** See [Authority Tier Model](../governance/authority-tier-model.md) for the complete ordered tier list, custom tier contribution model, dynamic threshold format, and tier-governing system policies.

### Default Tier Vocabulary

Each tier carries a `decision_gravity` (the governance weight of a decision). The values and the per-tier `tier → decision_gravity` mapping are specified once in [Authority Tier Model](../governance/authority-tier-model.md) (glossed in [GLOSSARY](../../../GLOSSARY.md)) — not restated here. This document carries only the ordered tier vocabulary and its substrate role:

| Tier | Required authority | Substrate role |
|------|-------------------------|-----------------|
| `auto` | None — system confidence sufficient | Validation passes; automatic activation |
| `reviewed` | Standard — one qualified reviewer in the relevant domain | One actor with reviewer role records a decision |
| `verified` | Elevated — independent confirmation required; separation of duties | Two distinct actors with reviewer role each record a decision |
| `authorized` | Senior/governing — highest organizational weight; most consequential decisions | N members of the declared group record decisions within a window |

### Tier Extensibility (Vocabulary)

The ordered tier vocabulary is extensible: custom tiers may be inserted into the ordered list between existing tiers (e.g. `compliance_reviewed` between `verified` and `authorized`), tier names are stable, and existing references continue to resolve. The **mechanics** — how numeric weight derives from list position, the quorum/vote/notification/audit machinery that `authorized` requires, the custom-tier contribution model, and the dynamic threshold format — are specified once in [Authority Tier Model](../governance/authority-tier-model.md). This document carries only the tier **vocabulary** (the ordered list and the `on_expiry` closed set); it does not restate the mechanism.

### Deadline and Escalation (Substrate Vocabulary)

UDLM defines the vocabulary for approval windows and on-expiry policies. Specific window durations are implementation-configurable:

```yaml
# illustrative: no registry schema carries this shape yet
approval_window:
  reviewed: <duration>
  verified: <duration>
  authorized: <duration>
  on_expiry:
    reviewed:  escalate | reject
    verified:  escalate | reject
    authorized:    escalate | reject
```

The `on_expiry` action vocabulary (`escalate`, `reject`) is closed at the substrate. Implementations MUST implement both; window durations MAY vary per implementation and per profile.

---

## Rules (Substrate)

| Rule | Statement |
|------|-----------|
| `DPO-001` | Security properties are architecturally present in all profiles. Profiles control enforcement strictness, thresholds, and automation level — not whether the property exists. |
| `DPO-002` | Every security requirement must be accompanied by an ease-of-use mechanism that makes compliance effortless for the common case. A security model routinely bypassed because of complexity has failed. |
| `DPO-003` | New capabilities should be expressed through the existing profile/policy/provider extension system before creating new mechanisms. Extensibility is achieved through composition, not proliferation. |
| `DPO-004` | Fit for purpose is a precondition, not a priority. All four priorities apply only within the constraint that the system can fulfill its lifecycle management mission. |
| `DPO-005` | The `homelab` profile is "security with minimal operational overhead" — not "minimal security." Design decisions that disable security properties rather than scaling them violate DPO-001. |
| `DPO-006` | When security and ease of use conflict, redesign the ease-of-use mechanism — not the security requirement. The secure path must also be the easy path. |
| `DPO-007` | The platform MUST NOT construct mandatory human gates as its own defaults where a declared policy could decide — human-in-the-loop as a *platform default* is the anti-pattern, and policy-only automation must be possible in every profile. The MUST NOT binds platform-built defaults only: a human approval ceremony an **organization declares** in its own change policy is a legitimate disposition the platform enables, prices, and never judges (see the operational response matrix, `docs/design/operational-response-matrix.md`). |

---

*UDLM substrate document. Implementation-specific details (specific thresholds, enforcement code, profile-governed runtime constraints, policy-as-code engine integration, documentation discipline) live in the consuming implementation's repository.*
