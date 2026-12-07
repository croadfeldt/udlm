# Flows by persona — how each role uses the system

**What this settles:** which flows each **persona** drives: a usage view of the system, one role at a
time. It lists the 21 September-release use cases, UC-22 and four cross-cutting flows. The
intent-fulfillment and family flows are in the [README](README.md) index. Every entry is a **lighter** flow that builds on
[request-realization](request-realization.md); read that first. Each release flow has a **stage** (in
dcm-project/udlm, the model's telling) and a **play** (in the example implementation, croadfeldt/dcm,
the engine's telling). The links below resolve to the docs in *this* repo.

## application-team-member — request and consume resources
The everyday consumer: asks for what they need in portable terms and lets the system realize it.
- [Governed automation, end to end — the consumer journey](governed-automation-end-to-end.md)
- [Container lifecycle — one model with VMs, on-prem or cloud](container-lifecycle-uniformity.md)
- [UC-04 · VM intent onto OSAC](uc-04-vm-intent-osac-placement.md)
- [UC-13 · Idempotent reconvergence](uc-13-idempotent-reconvergence.md)

## platform-operator — model, register, and operate the estate
Runs the substrate: models resources and their dependency graph, registers providers, keeps ordering sound.
- [UC-01 · VM as a first-class resource](uc-01-vm-resource-representation.md)
- [UC-07 · Dependency graph as first-class data](uc-07-udlm-dependency-graph-data-model.md)
- [UC-08 · Cross-provider ordering](uc-08-cross-provider-dependency-ordering.md)

## platform-engineer — provision, and day-2: rehydration, drift, policy, profiles
Owns the running system: standard provisioning, recovery, drift, policy overrides, and how profiles resolve.
- [UC-03 · Standard VM provision](uc-03-vm-standard-provision.md)
- [UC-06 · Persistent volume with attach](uc-06-persistent-volume-provision.md)
- [UC-09 · Broken dependency, surfaced](uc-09-dependency-failure-impact.md)
- [UC-11 · VM provision, provider fails mid-implementation](uc-11-vm-provision-with-provider-failure.md)
- [UC-16 · Policy override approval](uc-16-policy-override-approval.md)
- [UC-10 · Dynamic rehydration](uc-10-dynamic-rehydration.md)
- [UC-12 · Rehydration RTO measurement](uc-12-rehydration-rto-measurement.md)
- [UC-14 · Drift detection & remediation](uc-14-drift-detection-remediation.md)
- [UC-19 · Policy resolution by profile](uc-19-policy-resolution-capability.md)
- [UC-20 · Profile resolution & atomic onboarding](uc-20-profile-resolution-capability.md)
- [UC-22 · Governed automation](uc-22-governed-automation.md)
- [Secure software supply chain — the orchestrated pipeline](secure-software-supply-chain.md)
- [Data mobility — moving the data for rehydration / migration](data-mobility.md)

## cloud-operator — register a cloud provider and keep workloads portable
Runs a cloud or sovereign capacity provider: registers it with its capabilities and advertises capacity, and proves the same intent realizes on a new cloud.
- [UC-17 · Provider registration + capability](uc-17-provider-registration-capability.md)
- [UC-18 · Provider-portable rebuild](uc-18-provider-portable-rebuild.md)

## compliance-auditor — provenance and cryptographic audit
Verifies what happened: field-level provenance and tamper-evident proofs.
- [UC-05 · Realized status with field-level provenance](uc-05-vm-status-provenance.md)
- [UC-15 · Cryptographic audit verification](uc-15-audit-merkle-tree-verification.md)
- [UC-21 · Transparency-log capability validation](uc-21-audit-chain-proofs-capability.md)

## solution-architect — decompose an architecture into resources
Turns a whole architecture into ordered, dependency-aware resource requests.
- [UC-02 · Solution architecture deployment](uc-02-solution-architecture-deployment.md)
