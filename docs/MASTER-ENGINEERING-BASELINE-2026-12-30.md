# StackAlign — Master Engineering Baseline and Release Readiness

**Assessment date:** 2026-12-30  
**Repository:** `ljrseals-dev/StackAlign`  
**Ground truth:** `main`  
**Baseline commit:** `721d86936278b92eac9c34aee3ef26982f1a48c1`  
**Program work order:** `STACKALIGN-MASTER-COMPLETION-001`  
**Project status:** EXPERIMENTAL BETA — NOT PRODUCTION-READY

This is a point-in-time source/PR/CI reconciliation. It is not a real-host certification, security certification, backup recovery attestation, or release approval. A source declaration or merged PR is not operational acceptance.

The complete baseline branch and pull-request name inventory, including head SHAs, base/head branches, merge/draft states, and relevant CI runs, is recorded in [the repository inventory appendix](STACKALIGN-REPOSITORY-INVENTORY-2026-12-30.md).

## 1. Baseline and repository reconciliation

- Baseline `main`: `721d86936278b92eac9c34aee3ef26982f1a48c1`.
- At baseline, there were no open StackAlign PRs.
- The baseline PR inventory contained 121 PRs: 84 merged and 37 closed unmerged. Closed unmerged work is not treated as integrated.
- The branch inventory contained 133 pre-existing branches. A large number are stale feature, fix, integration, and reconciliation branches. Do not reuse or delete them without inspecting ancestry and open-PR dependencies.
- Current main's latest baseline CI run is [#52432107388](https://github.com/ljrseals-dev/StackAlign/actions/runs/52432107388), successful on the exact baseline commit.
- Main branch protection is disabled: `protected=false`, required status checks are not enforced. This is a governance/security finding; green CI is not enforced by branch protection.

### Reconciled configuration history

- PR #71 (fail-closed INI parser) is merged to `main`.
- PR #72 (broader server/PHP/Redis/site schema v1 validator) was merged into its stacked feature branch, not integrated into current `main`. Do not copy that stale schema wholesale. Current main's accepted runtime schema is narrower: `meta.config_version`, `meta.allow_override`, `security.password_mode`, and `security.passphrase_wordlist`; broader site/server examples remain proposals.
- PR #81 (schema-agnostic atomic configuration writer) is merged to `main`. It stages in the destination directory, uses a cooperating-writer lock, preserves existing mode/ownership, creates new files as 0600, and promises atomic visibility, not fsync/power-loss durability.
- New P0 hardening is under review in [StackAlign PR #122](https://github.com/ljrseals-dev/StackAlign/pull/122), branch `stackalign/p0-config-validation-hardening`. It adds a read-only config validation CLI, path/owner/mode checks, and tests. It is a draft and is not merged or accepted.
- Reusable program work orders are under review in [Prompt-Playbook-Pro PR #4](https://github.com/ljrseals-dev/Prompt-Playbook-Pro/pull/4).

## 2. Architecture map

```text
bin/stackalign
  ├── command dispatch, global flags, plan/apply gates
  ├── lib/config.sh       INI-as-data parser + atomic persistence primitive
  ├── lib/exec.sh         executable allowlist, clean environment, timeout, redaction
  ├── lib/validate.sh     semantic/path/text-file validators
  ├── lib/common.sh       shared helpers
  ├── lib/lemp.sh         EL9 x86_64 single-host LEMP bootstrap
  ├── lib/site.sh         vhost inventory/diagnostics; lifecycle gates
  ├── lib/db.sh           DB discovery, inventory, guarded create
  ├── lib/backup.sh       logical/physical backup, list, limited verification
  ├── lib/history.sh      local snapshots and rollback helpers
  ├── lib/tls.sh          clock/client/status/preflight; issue/renew blocked
  ├── lib/repo*.sh        repository inventory, pins, package/update support
  ├── lib/update*.sh      guarded package/update workflows
  └── other subsystem libraries (SFTP, egress, alerts, LLM planner, etc.)

security/
  ├── read-only host audits (firewall, SSH, auditd)
  └── audit trigger/monitor integration

harness/
  ├── Python-canonical read-only audit/evidence implementation
  ├── golden/parity tests
  └── experimental C++17 implementation (non-authoritative)

.github/workflows/ci.yml + Makefile
  ├── security / lint / headers / shell fixture suites
  ├── Ubuntu and EL-family container/fixture jobs
  ├── Python audit contract/golden tests
  └── experimental C++ build signal (continue-on-error)
```

The architecture deliberately separates inspection, evidence collection, analysis, authority decisions, and remediation. Do not make the C++ harness authoritative because it compiles or passes limited fixtures.

## 3. Capability and evidence matrix

| Capability | Source state | Automated evidence | Real-host / operational acceptance |
|---|---|---|---|
| CLI and host doctor | Implemented, broad but incomplete | Baseline CI and fixture tests | Not certified on EL hosts |
| EL9 LEMP bootstrap | Implemented for Alma/Rocky/RHEL/Oracle/CentOS Stream EL9 x86_64 apply | Shell/fixture coverage and CI | Disposable EL9 install/recovery drill not evidenced |
| AlmaLinux/Rocky Linux EL10 deployment | Not approved by LEMP host gate | EL10 fixture compatibility exists | Not supported for LEMP apply; separate acceptance required |
| Configuration parser | Strict narrow version-1 parser, INI treated as data | Existing tests | Secure ownership/path hardening pending PR #122 |
| Configuration persistence | Atomic writer exists; schema-agnostic | Writer regression tests | No fsync/power-loss durability; no live migration |
| Backups | Logical dump and prepared physical backup creation, list, limited checks | Fake-tool tests | No clean-target MariaDB restore evidence |
| Backup integrity/authenticity | gzip integrity and MariaBackup checkpoint checks only | Fixture tests | No versioned artifact manifest, encryption/key lifecycle, or authenticity proof |
| Restore | Read-only preflight; destructive apply explicitly blocked | CLI preflight tests | Restore/rollback not accepted |
| Privileged execution | Allowlisted executable mapping, array-preserved argv, clean child environment, timeout, bounded redaction | Static and fixture tests | Full command-by-command privileged boundary review still required |
| Path/text validation | Canonical-root checks and pinned-descriptor text inspection | Hostile-input fixtures | Full SELinux/systemd/filesystem adversarial review pending |
| Administrator-managed hosting | Inventory/diagnostics and guarded EL9 single-host baseline | Fixture tests | Nginx/Apache/hybrid lifecycle incomplete |
| Independent-user shared hosting | Explicitly blocked | No isolation acceptance | Not implemented; separate roots alone do not isolate tenants |
| TLS | Read-only status, client inventory, clock and scheduler preflight | Fixture tests | Issuance, renewal, migration, scheduler activation blocked |
| Diagnostics/evidence | Doctor and subsystem diagnostics exist | Fixture tests | Manifest-versus-evidence checker and unified audit history incomplete |
| Local LLM planner | Optional planning-only integration | Tests/fixtures | Not a host authority; generated output is never execution authorization |
| Audit harness | Python implementation is canonical; C++ experimental | Python tests, goldens, C++ build signal | C++ parity/authority not accepted |
| Performance tuning | Provisional arithmetic/planner | Contract fixtures | PHP-FPM/DB memory measurements and workload benchmarks pending |
| Release/update trust | Trust design and manual-only update boundaries | Verification helper tests | Full signed-manifest anti-rollback integration and real-host release drill pending |

### Evidence vocabulary

Use distinct states: `DECLARED`, `SOURCE_PRESENT`, `AUTOMATED_TESTED`, `CI_VERIFIED`, `REAL_HOST_VERIFIED`, `BLOCKED`, and `INSUFFICIENT_EVIDENCE`. A source declaration never upgrades itself to a verified capability. Fixture/container evidence is not real-host acceptance.

## 4. Security findings and remediation record

### SEC-01 — Main branch has no enforced required checks

**Severity:** High governance risk  
**Evidence:** GitHub branch metadata reports `protected=false`; required status checks enforcement is off.  
**Impact:** A merge can be possible without the CI gates being enforced by GitHub.  
**Disposition:** No branch protection mutation was made in this work. Repository administrators should require the applicable CI checks, dismiss stale approvals on new commits, and prohibit force pushes. Until then, manually enforce the no-merge-with-red-or-missing-CI policy.

### SEC-02 — Backup artifacts do not establish recoverability

**Severity:** High data-integrity risk  
**Evidence:** Logical verify checks gzip container integrity only. Physical verify checks a prepared checkpoint marker. No clean-target MariaDB restore is demonstrated.  
**Impact:** A readable archive or checkpoint does not prove a database can be restored or that the restored data is correct.  
**Disposition:** Keep destructive restore blocked. P0 backup work must add versioned manifests, SHA-256 records, completeness checks, confidentiality/key design, retention, interrupted-backup handling, and disposable restore/rollback drills. Hashes are integrity records, not authenticity.

### SEC-03 — Independent-user tenant isolation is not implemented

**Severity:** Critical if shared-hosting claims are made  
**Evidence:** `sa_site_isolate` returns BLOCKED; hosting documentation distinguishes administrator-managed sites from independent users.  
**Impact:** Separate document roots or vhosts do not isolate mutually untrusted users.  
**Disposition:** Keep independent-user shared hosting disabled until separate Unix identities, PHP-FPM pools/sockets, filesystem boundaries, process/resource controls, service ownership, and adversarial cross-tenant tests pass.

### SEC-04 — TLS issuance and renewal remain blocked

**Severity:** High if production TLS lifecycle is claimed  
**Evidence:** `sa_tls_issue` blocks issuance; renewal timer enablement is blocked; preflight is read-only and detects scheduler conflicts.  
**Impact:** Client presence or a valid certificate does not prove safe lineage ownership, secret transport, renewal isolation, or crash-safe deployment.  
**Disposition:** Keep issuance/renewal/migration blocked pending lineage ownership, protected credentials, atomic cert/key activation, scheduler isolation, reload validation, and recovery tests.

### SEC-05 — Deployment target scope is narrower than the requested platform roadmap

**Severity:** High compatibility/release risk  
**Evidence:** `sa_lemp_host_check` explicitly allows EL9 x86_64 only. EL10 CI jobs are fixture compatibility tests, not deployment approval.  
**Impact:** Do not claim AlmaLinux 10 or Rocky Linux 10 deployment support based on fixture CI.  
**Disposition:** Preserve EL9-only LEMP apply until separate AlmaLinux 10 and Rocky Linux 10 disposable-host acceptance is completed. ARM64 is later and independent.

### SEC-06 — Configuration file trust boundary needs completion

**Severity:** High for privileged consumers  
**Evidence:** Main has fail-closed parsing and a schema-agnostic writer, but the read-only CLI validator and stronger file/parent ownership/mode checks are in draft PR #122.  
**Impact:** Parser correctness alone does not establish safe path resolution, ownership, permission, concurrency, migration, or crash-recovery behavior.  
**Disposition:** Review PR #122, pass exact-head CI, add remaining race/interrupted-write coverage, and keep configuration application/migration separate.

### SEC-07 — Historical manual contains obsolete implementation statements

**Severity:** Medium documentation risk  
**Evidence:** The manual labels itself a historical draft and says its claims are non-authoritative where they conflict with current source/README/LEMP beta/status docs.  
**Disposition:** Do not use it as a source of truth for current capabilities. Reconcile selectively in a dedicated documentation review; do not silently rewrite historical claims as current acceptance.

## 5. Prioritized engineering backlog

### P0 — Must precede release claims

1. **Configuration integrity:** complete PR #122 review/CI; explicit defaults and precedence; safe version migration; ownership/symlink/TOCTOU; atomic write cleanup; concurrency and interrupted-write recovery. Do not connect to mutating config workflows until separately accepted.
2. **Backup/recovery:** versioned manifest and SHA-256 records; confidentiality/encryption/key handling; completeness and destination validation; retention; interrupted backup; clean-target MariaDB restore; pre-restore snapshot and rollback; measured RPO/RTO limitations.
3. **Security architecture:** command-by-command privilege map; environment and argument boundary; secret redaction; filesystem traversal/TOCTOU; SELinux; systemd; service ownership/resource controls; dependency provenance; independent review.
4. **Platform acceptance:** disposable AlmaLinux 9/10 and Rocky Linux 9/10 hosts. Keep EL10 deployment blocked until its own acceptance passes.

### P1 — Operational lifecycle

1. Nginx/Apache/hybrid plan-validate-activate-disable-remove lifecycle, operator include preservation, and rollback.
2. TLS lineage ownership, ACME selection, protected credential transport, challenge planning, atomic activation, scheduler ownership/isolation, renewal failure detection, reload and crash recovery.
3. Unified diagnostics, operation IDs, stable exit codes, redacted evidence bundles, audit history, and manifest-versus-evidence checker.
4. Independent-user hosting only after the P0 security/tenant acceptance gate.

### P2 — Optional/performance work

1. Measure actual PHP-FPM and database memory.
2. Validate named workload profiles and constrained-memory behavior.
3. Evaluate caching, optional runtimes, and other hosting capabilities only after P0/P1.

## 6. Dependency graph

```text
Current-main reconciliation
          |
          v
P0 configuration integrity ----+
          |                     |
          v                     v
P0 security architecture --> P1 hosting lifecycle
          |                     |
          v                     v
Tenant isolation gate       P1 diagnostics/evidence
          |                     |
          +----------+----------+
                     |
P0 backup manifest -> disposable restore/rollback
                     |
P1 TLS lineage + secrets + scheduler + crash recovery
                     |
                     v
          Release acceptance gate
                     |
                     v
     Experimental beta exit review

P2 measurements/performance follow P0/P1 acceptance.
```

## 7. CI and validation record

### Baseline main

- Commit: `721d86936278b92eac9c34aee3ef26982f1a48c1`
- Run: [#52432107388](https://github.com/ljrseals-dev/StackAlign/actions/runs/52432107388)
- Result: success. Ubuntu security/lint/headers/tests, EL-family fixture jobs, Python audit tests/goldens, and experimental C++ build completed. The C++ job is explicitly `continue-on-error` and is not an authority gate.
- These are CI/container/fixture results, not EL VM/host installation or restore acceptance.

### PR #122 current P0 configuration work

- PR: [#122](https://github.com/ljrseals-dev/StackAlign/pull/122)
- Branch: `stackalign/p0-config-validation-hardening`
- Current head at this report: `950ebd66f80170178951f989a2db6dd9ef7de3cd`
- Initial run [#52700866479](https://github.com/ljrseals-dev/StackAlign/actions/runs/52700866479) exposed a nondeterministic race-test fixture; later attempts exposed fixture synchronization issues. The test was changed to use process substitution and a barrier, and the writer now invokes fixed absolute system utility paths.
- Exact-head run [#52703140029](https://github.com/ljrseals-dev/StackAlign/actions/runs/52703140029) passed all 9 jobs at head `950ebd66f80170178951f989a2db6dd9ef7de3cd`. Ubuntu `make security`, `make lint` (ShellCheck), `make headers`, and `make test` passed; `bash -n` passed for 119 shell files; configuration tests reported 35 passed/0 failed and the CLI validation suite passed. AlmaLinux 9/10, Rocky Linux 9/10, and CentOS Stream 9 fixture jobs passed; Python harness/goldens passed; experimental C++ build passed as a non-authoritative signal.
- Local clone/test execution was **NOT RUN** because the container could not resolve `github.com`.
- Disposable EL real-host installation, restore, SELinux, systemd, TLS, and tenant-isolation acceptance: **NOT RUN**.

## 8. Release-readiness assessment

**EXPERIMENTAL BETA — NOT PRODUCTION-READY**

StackAlign has substantial implementation and CI fixture coverage, but release completion is blocked by missing real-host evidence, backup recovery, encryption/key lifecycle, tenant isolation, TLS issuance/renewal safety, evidence-state reconciliation, EL10 deployment acceptance, and branch protection.

Do not merge PR #122 while its exact-head CI/retry and independent review remain incomplete. Do not merge with missing or failed required checks. Do not represent the experimental C++ auditor as authoritative. Do not advertise unsupported EL10/ARM64 deployment or independent-user shared hosting.

This report is a baseline snapshot. Refresh it from current `main`, current PR heads, and exact workflow run IDs before using it as a later release decision.
