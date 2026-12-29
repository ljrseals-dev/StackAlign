# STACKALIGN-MASTER-RECONCILIATION-001

**Status:** IN PROGRESS — initial repository inventory recorded; implementation verification not complete.  
**Ground truth:** `main`  
**Original main SHA:** `eb101a30ba40c635a3de8d6eb67e2a5b81c7376e`  
**Working branch:** `stackalign/master-reconciliation-001`  
**Orchestrator requested:** Apple Cider (not connected through this execution session; no agent execution is claimed).

## Evidence rules

This record distinguishes repository inspection, automated CI, local execution, and real-host acceptance. GitHub check results apply only to the exact commit and named job. A passing fixture suite does not prove privileged host behavior, EL10 support, rollback restoration on a live system, or production readiness. Missing evidence remains `INSUFFICIENT_EVIDENCE`.

## Initial contract reconciliation

| Requirement | Current evidence | Initial status | Required follow-up |
|---|---|---|---|
| AlmaLinux/Rocky Linux 9 and 10 primary platforms | README describes EL9 x86_64 LEMP apply; LEMP beta lists EL9 variants; CI has AlmaLinux 9 and CentOS Stream 9 only | CONFLICT / INSUFFICIENT_EVIDENCE | Reconcile platform matrix; add EL10 fixtures and disposable-host evidence before claiming EL10 support |
| Bash-first / DNF-first | Shell CLI and modules; LEMP guide says packages from already-enabled DNF repos | PARTIALLY IMPLEMENTED | Inspect all package-manager paths and fallback behavior |
| No Ubuntu primary-platform assumptions | Ubuntu is a CI job; README says Ubuntu is not LEMP deployment target | PASS for stated distinction; implementation audit pending | Inspect scripts for Ubuntu-specific assumptions |
| ARM64 future-only unless evidenced | README and PR #110 summary state x86_64 limits; CI has no ARM64 job | INSUFFICIENT_EVIDENCE | Inspect platform gates and all claims |
| No downgrade / no hidden update | `lib/update_transaction.sh` contains a guarded DNF downgrade rollback path, explicitly not CLI-wired and gated | CONFLICT requiring precise semantics | Distinguish prohibited automatic package downgrade from an explicitly authorized rollback; test gate and ensure no unattended path |
| No telemetry / hidden background operations | README safety statements; FCIM is optional vendored source, explicitly not installer/CLI/Makefile integrated | PARTIALLY VERIFIED by source inspection | Inspect scheduled jobs, service/timer installation, network clients, and all integrations |
| Configuration integrity | `lib/config.sh` parses values as data and has an atomic visibility writer; schema is narrow and writer does not promise fsync/power-loss durability | PARTIALLY IMPLEMENTED | Audit path races, symlink parents, ownership, locking, provenance, authorization, crash semantics |
| FCIM boundary | `docs/FCIM-INTEGRATION.md` says optional add-on source, not core; build/host verification NOT RUN | DOCUMENTED / UNVERIFIED | Clarify relationship between FCIM add-on and any configuration-integrity terminology; do not conflate |
| Transaction and rollback | LEMP beta documents file snapshots and service recovery limits; DNF packages and service enablement are not rolled back | PARTIAL / NOT TRANSACTIONAL | Failure-injection and restoration evidence; document residual state |
| Manifest-versus-evidence checker | No dedicated manifest/evidence checker found in initial main-tree path inventory | OPEN | Design deterministic manifest schema and fail-closed checker with tests |
| llm-models separation | README describes optional planning-only sidecar; PR #83 proposes local Ollama management | CONFLICT / REVIEW REQUIRED | Keep model management out of core unless explicitly accepted; review PR #83 against current separation policy |
| Production readiness | README explicitly says experimental beta, not production-ready | VERIFIED DOCUMENTED NON-CLAIM | Preserve this statement |

## Open pull request inventory

The repository exposed 15 open PRs at the inventory snapshot. CI state below is from check-runs queried for each exact PR head; duplicate workflow runs may exist.

| PR | Head | Head SHA | Initial CI observation | Initial disposition |
|---:|---|---|---|---|
| 111 | `reconcile/atomic-write-and-rollback-safety` | `0d1b7b2807d7bef77e1d30013683502955f9325a` | 12 checks; latest observed jobs include in-progress/queued jobs and completed harness successes | WAIT; review diff and await required jobs |
| 110 | `reconcile/repo-doctor-current-main` | `8481093fc17d1b78104739b7db92dd84279f6d07` | Ubuntu, AlmaLinux 9, and CentOS Stream 9 failures; harness checks passed | BLOCKED pending failure diagnosis |
| 109 | `reconcile/backup-restore-preflight` | `901700889eff9bd10b09cab75524b993ef85c96a` | Ubuntu, AlmaLinux 9, and CentOS Stream 9 failures; harness checks passed | BLOCKED pending failure diagnosis |
| 108 | `reconcile/credential-boundary-regressions` | `a7d3048d39043850df53eb561cb7c46a73269890` | Ubuntu, AlmaLinux 9, and CentOS Stream 9 failures; harness checks passed | BLOCKED pending failure diagnosis |
| 107 | `reconcile/pr105-selfupdate-path-hardening` | `0799c15b95d97d0f4e496308ad3be784539219ca` | Ubuntu, AlmaLinux 9, and CentOS Stream 9 failures; harness checks passed | BLOCKED pending failure diagnosis |
| 105 | `fix/selfupdate-path-hardening` | `f66f525bb9c88cf5617616137ad04fd66515366a` | Self-update and platform CI failures; harness checks passed | BLOCKED; compare with replacement PR #107 |
| 97 | `feat/phase1b-wordpress-inventory` | `8cd14ebd56ba11f70ab680292b0d7da6cee211ad` | Six observed platform checks passed | REVIEW; base is older than current main |
| 95 | `chore/stackalign-audit-cleanup-2026-11-22` | `c7e6c5fa7a7576746d9ca0a22ca13676504fc834` | Six observed platform checks passed | REVIEW; overlapping fixes now ported by #111; base is older |
| 92 | `feat/honeytrap-audit-dispatch-correlation` | `91f8e7cd7ccdda9f752584b9c8f6fa0e09212e38` | Three observed platform checks passed | SECURITY REVIEW; installer auto-enablement and privileged behavior require scrutiny |
| 83 | `feat/stackalign-llm-planner` | `9f7b5772729f92e6c4e57795bfa305be888cf1cf` | Six observed platform checks passed | REVIEW; conflicts with requested model-management separation |
| 82 | `feat/local-state-task-engine` | `d155febd97aef5cf09c15f2082d1c683f6040f22` | Three observed platform checks passed | REVIEW; inspect data lifecycle and atomicity |
| 79 | `feat/backup-restore-preflight` | `ef997d4102c7855af4293dbb4a2399dba65da472` | Four observed platform checks passed | REVIEW; superseded/overlaps #109; compare before disposition |
| 73 | `fix/backup-credential-path-validation` | `2ff8ea3fb338cf8d39a7946a54c6133154d29260` | Four observed platform checks passed | REVIEW; overlaps credential tests and current implementation |
| 69 | `fix/repo-doctor-fixture-parser-current-main` | `2795e4c95d80c9ce8acaceb620c09f8fdbb52482` | Four observed platform checks passed | REVIEW; overlaps #110; compare parser and CLI changes |
| 68 | `fix/db-credential-boundaries-current-main` | `fe17284ad504cc69fb1c918d7660ff94f44b9a9b` | Four observed platform checks passed | REVIEW; overlaps #108; compare test coverage |

This table is an inventory, not a final code review. CI status is time-sensitive and must be refreshed before any merge decision.

## Initial documentation hierarchy

1. GitHub `main` source and its exact tests/workflows establish current implementation facts.
2. README and subsystem guides describe current intended scope, subject to source/test verification.
3. `docs/Technical Manual.md` is explicitly marked HISTORICAL DRAFT version 0.1.0 and is not authoritative where it conflicts with current sources.
4. Design documents and older status records are historical/specification evidence, not proof of implementation.

No new authoritative manual is declared by this initial inventory.

## Execution log

| Step | Status | Evidence |
|---|---|---|
| Repository access and write permission | PASS | GitHub repository metadata returned admin/maintain/push permissions |
| Original main SHA recorded | PASS | `eb101a30ba40c635a3de8d6eb67e2a5b81c7376e` |
| Open PR inventory | PASS | 15 open PRs observed |
| Branch inventory | PARTIAL | First 100 branches returned; pagination and full branch review remain |
| Technical Manual inspected | PARTIAL | Historical-draft declaration and initial sections inspected |
| README, LEMP beta, STATUS, FCIM, config schema, Makefile, CI inspected | PARTIAL | Initial source/document snapshots inspected |
| Local build/test execution | NOT RUN | No local checkout/test environment used in this session |
| AlmaLinux/Rocky EL9/10 privileged acceptance | NOT RUN | Disposable distribution VMs and privileged test access not established |
| Apple Cider agent execution | NOT RUN | No Apple Cider runner/connector is available in this session |

## Safety hold

Do not merge any PR based only on this inventory. Do not execute installer/apply, package-management, firewall, service, rollback, or host-mutating tests on the connected environment. PRs with failed, queued, or in-progress required checks remain ineligible for merge.

## CI baseline failure diagnosis — 2026-12-29 UTC

**Ground-truth main run:** [52420503549](https://github.com/ljrseals-dev/StackAlign/actions/runs/52420503549) on `eb101a30ba40c635a3de8d6eb67e2a5b81c7376e`.

- Ubuntu `make test`: FAIL.
- AlmaLinux 9 and CentOS Stream 9 unprivileged fixture test step: FAIL.
- `make lint` passed on all three jobs.
- Audit-harness Python and golden checks passed; experimental C++ build passed but remains non-gating.

Decoded logs identify `tests/test_selfupdate.sh` as the failing suite. The observed failures include:
1. Release fixture `SHA256SUMS` was generated with an absolute artifact path, while the updater correctly requires the artifact basename; the valid signed release therefore failed checksum-entry lookup (exit 5).
2. `assert_unchanged` passed expected exit code and artifact directory in reverse order, so the test attempted integer comparisons against a path and reported usage exit 64.
3. `sa_selfupdate_check` did not fail closed for an unknown installed version; it returned downgrade-refusal code 7 instead of blocked code 2.
4. Expiry syntax validation accepted a structurally shaped but impossible calendar date.

**Changes written to reconciliation branch (not yet verified):**
- `c9a4bc58921e7ac3801d4fd6caf5b27ccaae6ca1`: unknown installed version now returns BLOCKED (2); signed expiry is parsed and round-tripped through GNU `date` before freshness comparison.
- `4f334adae97ddaa86e4420638bb95e8481b44b2d`: test fixture writes a basename-relative checksum; helper argument order corrected.

**Validation:** The GitHub Actions run for head `4f334adae97ddaa86e4420638bb95e8481b44b2d` is queued as run `52422359077` at the time of this update. These changes are WRITTEN — NOT YET COMPILED/RUN; no passing result is claimed.

**PR #111 ShellCheck finding:** Its latest Ubuntu check failed `make lint` on ShellCheck SC2034 for unused `tmp_parent` in `lib/internet.sh`. The unused declaration and assignment were removed on that PR's own branch in commit `57d150c8f8475615ce8559572ade509b507e3763`; re-run CI is pending. No other PR #111 code has been changed by this narrow correction.
