# UDLM profile-settings index — every profile-governed knob and its one home

**Purpose.** One home per setting. This index lists every **profile-governed** setting (a value that varies across the `homelab | dev | standard | prod | fsi | sovereign` profiles) and the single document that **defines** it. Before you describe a setting, find it here and **reference its home**. This is the settings companion to [`docs/file-index.md`](../docs/file-index.md) and the model in [ADR-015](../docs/adr/ADR-015-settings-and-config-bundles.md) (settings and config bundles).

**UDLM defines the settings and sets no value for any posture** (row 140: UDLM ships the profile mechanism, not the postures). Each owning document names the setting and the shape of its value. What each standard posture requires of it is the UDLM Profile Set's (croadfeldt/udlm-profiles), and an estate's own profile is a record in its own namespace (`registry/profile.schema.json` `contains[].settings`). The check `tests/check_profile_tables.py` fails on any per-posture value table in this repo. The one exception is the Profile Scaling Table in [`docs/spec/principles/design-priorities.md`](../docs/spec/principles/design-priorities.md), which shows only the direction each dimension runs.

| Setting | Bundle / owning block | What it governs per profile |
|---|---|---|
| `crypto.ca_algorithms` | `registry/standards-catalog.md` §3 | CA / mTLS certificate algorithm obligations |
| `crypto.min_key_size` / `crypto.allowed_algorithms` | `docs/spec/governance/credentials.md` §10.2 | smallest key size per algorithm family; algorithm families allowed |
| `credential.max_lifetime` (per credential type) | `docs/spec/governance/credentials.md` §12.1 | how long a credential is valid before rotation |
| `credential.permitted_credential_types` | `docs/spec/governance/credentials.md` §12.1 | which credential types may be issued |
| `credential.rotation`, `credential.min_transition_window`, `credential.value_retrieval_auth_required`, `credential.step_up_sensitive_types`, `credential.audit_every_retrieval`, `credential.idle_detection_threshold`, `credential.ip_binding_required`, `credential.fips_140_level_required`, `credential.revocation_check_frequency`, `credential.revocation_sla` | `docs/spec/governance/credentials.md` §12.1 | rotation, retrieval authentication and audit, idle alert, IP binding, FIPS level, revocation |
| `auth.assurance_level` | `docs/spec/governance/credentials.md` §12.2 | the NIST SP 800-63B AAL required for credential retrieval |
| `credential.callback_token_lifetime` | `docs/spec/contracts/provider-callback-auth.md` §5 | provider-callback token lifetime + pre-expiry rotation |
| `registry.version_policy` (default) | `docs/spec/governance/registry-governance.md` §4.3 | request-time version resolution default (`compatible`/`latest_minor`/`exact`) |
| `registry.review_period` (by change type) | `docs/spec/governance/registry-governance.md` §3.2 | community review + shadow-validation durations |
| `registry.deprecation` / sunset window | `docs/spec/governance/registry-governance.md` §5 (`REG-DP-*`) | deprecation notice + tiered sunset periods |
| `authority.auto_approve_threshold` / approval tier | `docs/spec/governance/authority-tier-model.md` (vocabulary) + `docs/spec/principles/design-priorities.md` | how strict auto-approve is; which tier a decision needs |
| `contribution.review_level`, `contribution.shadow_mode`, `contribution.auto_approve_from_hub`, `contribution.auto_retire_orphans` | `docs/spec/governance/federated-contribution-model.md` §4.2, §7.4, §8.4 | review level per contributor and artifact type; shadow mode; hub-contribution auto-approve; orphan retirement |
| `zero_trust.posture`, `zero_trust.max_data_classification`, `zero_trust.federation` | `docs/spec/governance/accreditation-and-authorization-matrix.md` §7 | zero-trust posture; highest classification that may cross a boundary; federation condition |
| `observation.ttl` | `docs/spec/foundations/service-dependencies.md` (`OBS-005`) | observed-dependency staleness TTL |
| `time.sync_tolerance` | `docs/spec/contracts/time-and-clock.md` (per ADR-005) | clock-sync tolerance floor |
| `storage.failure_policy` | `docs/spec/contracts/storage-providers.md` §7 (`STO-002`) | store-failure behaviour (queue / abort / degrade) |
| `policy.min_lifecycle_scope` | `docs/spec/contracts/policy-contract.md` §2.3 | minimum lifecycle scope per policy kind |
| `policy.override_dual_approval` | `docs/spec/contracts/policy-contract.md` §18.4 | whether every override mechanism needs dual approval |
| `policy.block_timeout` / override / escalation | `docs/spec/contracts/policy-contract.md` (timeout-behavior block) | block auto-cancel, override, and override-escalation timeouts |
| `provenance.group` | `docs/spec/foundations/layering-and-versioning.md` §3a.3 | which provenance Policy Group is active |
| `constraint.visibility` | `docs/spec/foundations/layering-and-versioning.md` (constraint visibility) | how much of a constraint a consumer sees (`full` / `summary` / `hidden`) |
| `auth.available_modes` | `docs/spec/governance/auth-providers.md` §8 | per feature: `forbidden` / `optional` / `recommended` / `required` |
| `auth.mfa_default` | `docs/spec/governance/auth-providers.md` (`AUTH-014`) | the default MFA requirement |
| `audit.granularity`, `audit.verification_mode`, `audit.sweep_schedule`, commit-log overflow | `docs/spec/contracts/universal-audit.md` §8.1, §10 (`AUD-014/015/021`) | audit granularity, inter-stage verification mode, integrity sweep schedule, commit-log overflow policy |
| `audit.retention` | `docs/spec/contracts/universal-audit.md` §6.2 | post-lifecycle retention |
| `groups.tenant_boundary_inheritance` | `docs/spec/foundations/universal-groups.md` (`GRP-015`) | whether a tenant_boundary group's policies cascade to children (`opt_out`) or not (`opt_in`) |
| `accreditation.verification_stale_urgency` | `docs/spec/contracts/event-catalog.md` (`EVT-ACM-002`) | urgency of the stale-verification event |
| `timeout.assembly`, `timeout.dispatch`, `timeout.reserve_query`, `reservation.reconcile_grace`, `reservation.reconcile_budget` | `docs/spec/lifecycle/operational-models.md` §2.1 | assembly, dispatch and reserve-query timeouts; the reserve-phase grace and round budget |
| `discovery.interval` | `docs/spec/lifecycle/operational-models.md` §4.2 | override of a type's discovery interval |
| `recovery.profile_group` | `docs/spec/lifecycle/operational-models.md` §5.5 | which recovery profile group is bound |

*Seeded 2026-07-15; grows as settings are added. When a new profile-governed setting is introduced, add its row here in the same change (SPEC-DESIGN §33). If a setting is not profile-governed, it does not belong here — it lives in its module doc without a per-profile table.*
