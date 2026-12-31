# StackAlign

**A guarded Bash toolkit for Linux host inspection and carefully gated administration.**

StackAlign is an experimental project for EL-family Linux systems. It provides a command-line interface, shell modules, tests, and operational documentation. Its current scope is intentionally conservative: inspect first, produce plans before changes, and keep high-risk operations blocked until their safety and recovery contracts are implemented and validated.

> [!WARNING]
> **Experimental beta — not production-ready.** Use disposable virtual machines or containers only. Do not run this project on production hosts or systems containing important data or real credentials. Passing unit tests or CI does not establish safe real-host operation.

## Safety principles

- Mutating workflows require explicit opt-in where implemented; plan/read-only modes are preferred.
- No hidden telemetry, remote configuration, or automatic network bootstrap.
- Secrets must not be committed, logged, or passed in process arguments.
- Preserve repository history. Use focused branches and pull requests; do not force-push.
- Distinguish implemented behavior, mock-test coverage, CI evidence, and real-host acceptance.
- Block destructive or security-sensitive workflows when prerequisites and rollback guarantees are absent.

## Current capabilities

| Area | Current state | Important limitation |
|---|---|---|
| CLI and host diagnostics | Version/help, read-only host doctor, repository doctor (`doctor --section repo [--json] [--strict]`), planning, and subsystem commands | Repository metadata reachability, GPG verification, journal hygiene, and repository backup checks remain explicitly SKIP; a timed-out/failed RPM probe is reported as skipped. |
| EL9 LEMP bootstrap | Plan/apply path for distribution-packaged Nginx, MariaDB, and PHP-FPM | EL9 x86_64 scope; experimental and not production-validated. |
| Hosting and vhosts | Read-only Nginx/Apache inventory and diagnostics; hosting plans | Site lifecycle and independent-tenant isolation remain gated. |
| Database | Read-only server discovery, WordPress static configuration inventory/doctor, schema/user inventory, and guarded database creation | PHP is never executed; passwords and usernames are not emitted; configured endpoint matches are candidates only, not proof of a live connection. User grants and destructive drop are not implemented. |
| Local state | Optional SQLite task ledger with pending/running/succeeded/failed transitions and an event history | Local state only; initialization and task writes require explicit `--apply`; protect the database and parent directory. |
| Backups | Logical/physical backup creation, listing, and limited artifact checks | Restore, encryption, retention, off-host replication, and disaster recovery remain gated. |
| Configuration | Read-only `stackalign config validate [file]` validates the narrow version-1 meta/security schema; INI is parsed as data; `sa_config_write_atomic` provides schema-agnostic atomic replacement | Validation does not apply settings or migrate versions. The writer is not wired to a configuration-update CLI and does not provide fsync/power-loss durability. |
| Agent integration | Optional `stackalign agent ask` sends read-only doctor/inventory context to a configured sidecar; model output is displayed, never executed | This is a planning-only client, not an LLM hosting/runtime manager or autonomous host agent. Remote HTTPS requires explicit opt-in. |
| TLS | Read-only certificate status, client inventory, and renewal-scheduler preflight | Issuance, renewal, migration, and scheduler activation remain blocked. |
| Credential preflight | MySQL defaults-file checks require an absolute canonical path, regular non-symlink file, owner match, and mode 400 or 600 | Does not replace a real-host credential and recovery review. |
| Egress and SFTP | Guarded modules and fixture/integration test paths | Real-kernel firewall behavior and real-host SFTP acceptance remain unverified. |
| Oracle Linux migration | Guarded legacy conversion/update wrapper | Fake-tool tests only; live conversion and update have not been validated. |

The TLS clock gate requires `timedatectl` to report `NTPSynchronized=yes` before TLS preflight or Certbot HTTP-01 planning proceeds. It reports timezone separately and does not change system time, enable NTP, or modify timezone settings. See [TLS clock preflight](docs/TLS-CLOCK-PREFLIGHT.md).

TLS issuance and renewal remain blocked because protected secret transport, atomic certificate/key activation, crash recovery, scheduler isolation, and real-host acceptance are not yet established. A plan preview is not certificate issuance.

The configuration writer is deliberately lower-level than a configuration-management feature: callers must validate the complete content before using it. The accepted runtime keys and the writer's precise guarantees are documented in [Configuration schema](docs/CONFIG-SCHEMA.md).

## Requirements

- Bash on GNU/Linux
- `make`
- Python 3 for the complete test suite
- EL9 x86_64 for the experimental LEMP apply path
- Root only for operations that explicitly require privileged apply

Ubuntu is used for CI; it is not currently a supported LEMP deployment target.

## Quick start

Inspect the CLI without applying changes:

```bash
bash bin/stackalign version
bash bin/stackalign help
bash bin/stackalign doctor
```

Inspect read-only plans:

```bash
bash bin/stackalign hosting plan nginx
bash bin/stackalign hosting plan apache
bash bin/stackalign hosting plan hybrid
bash bin/stackalign tls status
bash bin/stackalign tls preflight
```

The optional sidecar client is planning-only. Review [Pinecone Neural integration](docs/PINECONE-AGENT-INTEGRATION.md) before connecting it. Do not send secrets, credentials, customer data, private keys, or sensitive logs to an external model provider.

The LEMP installer is plan-first. Review its output and [LEMP beta guide](docs/LEMP-BETA.md) before considering an explicitly mutating apply:

```bash
sudo bash bin/stackalign install
sudo bash bin/stackalign install --apply
```

Do not run apply on a production host.

## Database credential file

Database commands that need client credentials use a MySQL defaults file rather than a password argument. Set `SA_MYSQL_DEFAULTS_FILE` to an absolute canonical path. The file must be a regular readable non-symlink file, owned by the invoking effective user, with permissions `400` or `600`.

```bash
export SA_MYSQL_DEFAULTS_FILE=/etc/stackalign/mysql-admin.cnf
bash bin/stackalign db status
bash bin/stackalign db list
```

Keep the file outside the repository. Do not put credentials in shell history, command-line arguments, test output, or commits.

## System-wide alerts

StackAlign has a shared email/SMS notification policy for integrated alert producers. Configure recipients, severity thresholds, categories, and quiet hours with `stackalign-alert-config`. See [System-wide alerts](extras/alerts/README.md).

## Development and tests

Run the standard checks:

```bash
make security
make lint
make headers
make test
```

- `make security` runs the repository's security lint checks.
- `make lint` runs security lint, Bash syntax checks, and ShellCheck when installed.
- `make headers` checks configured SPDX/author headers.
- `make test` runs the shell test suites and Python tuning tests.
- A failure in any suite means the overall test run is not green.

CI workflows cover Ubuntu, AlmaLinux 9, and CentOS Stream 9 fixture environments. CI is revision-specific evidence, not proof of successful deployment, live package transactions, firewall behavior, recovery, or production readiness. Report checks as **PASS**, **FAIL**, **NOT RUN**, or **UNVERIFIED** and identify the exact commit/environment.

## Audit harness

The isolated `harness/` directory contains the Python-canonical, read-only
Layers 1–7 host auditor and its fixture/documentation set. It is separate from
Watchtower, the installer, and all apply workflows.

Run the supplemental profiles against a host you administer:

```bash
sudo python3 harness/scripts/stackalign_audit.py --profile lemp --out evidence-lemp
sudo python3 harness/scripts/stackalign_audit.py --profile llm --out evidence-llm
```

The LEMP profile inspects Nginx, PHP-FPM, PHP and MySQL/MariaDB configuration
evidence. The LLM profile inspects inference-service unit/configuration files,
Nginx proxy authentication, UFW text evidence, model storage paths, and
log-rotation files. Missing or unreadable evidence is reported as
`INSUFFICIENT_EVIDENCE`; database account inventory and GPU/driver runtime
state are explicitly outside the file-only proof boundary.

The auditor does not run Layer 8 dynamic probes, make Layer 10 authority
decisions, perform remediation, start services, change packages, or expose a
network-facing service. It is not called by `stackalign install` or
`lib/watchtower.sh`.

The experimental C++ target remains a separate research implementation. The
Python auditor is authoritative; the C++ target is not promoted by a successful
compile or by the Python golden comparison. See
[harness/PORT_STATUS.md](harness/PORT_STATUS.md) and
[harness/docs/06-python-cpp-fixture-parity-plan.md](harness/docs/06-python-cpp-fixture-parity-plan.md).

Run the harness checks from its own root:

```bash
cd harness
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 tests/parity/run_parity.py --compare-python-goldens
```

Fixture authoring and review instructions are in
[harness/tests/parity/README.md](harness/tests/parity/README.md) and the
[LEMP/LLM profile fixture guide](harness/docs/LEMP-LLM-PROFILES.md).

## Engineering assessments and documentation

- [LEMP beta guide](docs/LEMP-BETA.md) — supported scope, apply behavior, and recovery limitations.
- [Beta hosting scope](docs/BETA-SCOPE-AND-HOSTING.md) — vhosts, hosting modes, and isolation boundaries.
- [Hosting modes](docs/HOSTING-MODES.md) — Nginx, Apache, and hybrid plans.
- [Configuration schema](docs/CONFIG-SCHEMA.md) — accepted runtime keys, design-only settings, and atomic persistence guarantees.
- [Engineering gap assessment](docs/ENGINEERING-GAP-ASSESSMENT-2026-11-18.md) — evidence-pinned initial comparison with Centmin Mod; not a parity or production-readiness claim.
- [Master prompt coverage audit](docs/MASTER-PROMPT-COVERAGE-AUDIT-2026-11-18.md) — first-pass A–O coverage classification and remaining work.
- [Quantized LLM footprint assessment](docs/QUANTIZED-LLM-FOOTPRINT.md) — ONNX-to-Cmajor limitations and model-deployment validation gates; no model is bundled or deployed.
- [Pinecone Neural integration](docs/PINECONE-AGENT-INTEGRATION.md) — optional planning-only sidecar, deployment gate, and authority boundary.
- [Internet access](docs/INTERNET-ACCESS.md) — access preferences and planning boundaries.
- [TLS client design](docs/TLS-CLIENTS.md) — client/lineage ownership and orchestration limits.
- [TLS clock preflight](docs/TLS-CLOCK-PREFLIGHT.md) — synchronized-clock gate and validation scope.
- [Egress controls](docs/EGRESS.md) — opt-in firewall policy and passive LAN inspection.
- [Release trust](docs/RELEASE-TRUST.md) — signature and artifact verification boundaries.
- [Oracle Linux migration](docs/ORACLE-LINUX-MIGRATION.md) — guarded legacy migration/update wrapper.
- [Security architecture comparison](docs/SECURITY-ARCHITECTURE-COMPARISON.md) — control and acceptance policy.
- [Clean-room provenance audit](docs/design/clean-room-provenance-audit.md) — outstanding provenance evidence; not a legal opinion.

## Contributing

Use a focused branch and submit a pull request. Preserve existing history; do not force-push or bypass review/CI protections. Include reproducible commands, full relevant output, exit status, OS/release/kernel/architecture, and whether the environment is disposable. Remove all credentials and sensitive host details from reports.

Do not describe a feature as complete until the implementation and required validation evidence are present.

## License

MIT. See [LICENSE](LICENSE).

| Local LLM runtime | Read-only loopback Ollama status/model inventory and private planner config; model pull remains blocked pending SHA-256 pinning | No runtime install, service enablement, or model download is performed by StackAlign. |


## Honey Trap staging

The optional Honey Trap module stages a synthetic decoy marker and auditd/Fail2Ban configuration only. Automatic banning is disabled by default; the Fail2Ban jail remains disabled. StackAlign does not activate, reload, restart, or remove these files. See [Honey Trap security boundary](docs/HONEYTRAP-SECURITY.md). This feature is experimental and does not establish live enforcement.
