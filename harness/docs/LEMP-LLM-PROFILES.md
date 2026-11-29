# LEMP and LLM profile fixtures

These are Python-only supplemental profiles. They do not alter the C++ check
modules or expand the C++ comparison corpus.

## Fixture layout

Each runnable fixture is a directory under `tests/parity/fixtures/` with:

- `case.json`: fixture ID, profile name, synthetic command output, and
  `cpp_parity: false` to keep it out of C++ comparison.
- `rootfs/etc/`: fixture-owned configuration files.
- `web-root/` and `ftp-root/`: isolated path roots required by the base auditor.
- `README.md`: evidence scope and explicit non-claims.

The runner sets `STACKALIGN_FIXTURE_ROOTFS`. Only the auditor's fixture-aware
`/etc` and `/var` reads are redirected. Missing fixture files must remain
missing and must never fall back to the executing host.

## LEMP profile

Run:

```sh
python3 tests/parity/run_parity.py --capture-python-goldens lemp-profile
python3 tests/parity/run_parity.py --compare-python-goldens lemp-profile
```

The profile checks effective Nginx output for TLS protocol configuration,
security headers, PHP routing, and rate limiting. It reads PHP-FPM pool and
PHP ini files for socket owner/group/mode, `expose_php`, `display_errors`,
and `open_basedir`. It reads MySQL/MariaDB option files for loopback
`bind-address` and disabled `local_infile`.

Anonymous database accounts are not a setting in `my.cnf`; they are account
rows. The file-only profile therefore emits `INSUFFICIENT_EVIDENCE` rather
than claiming that anonymous accounts are absent. Do not add credentials or
database dumps to fixtures.

## LLM inference profile

Run:

```sh
python3 tests/parity/run_parity.py --capture-python-goldens llm-inference-profile
python3 tests/parity/run_parity.py --compare-python-goldens llm-inference-profile
```

The profile reads an Ollama/vLLM/llama.cpp systemd unit, effective Nginx
configuration, UFW status text, model path settings, and logrotate files. It
checks explicit loopback binding, reverse-proxy authentication, common model
API port allow rules, model storage outside the common web root, and selected
systemd hardening directives.

GPU/driver runtime state is not probed. The report retains an
`INSUFFICIENT_EVIDENCE` item for that boundary. A fixture may contain
configuration-file evidence about drivers, but must not claim hardware or
runtime validation.

## Golden workflow

1. Add or update fixture inputs first.
2. Run the Python-only golden capture command.
3. Review the entire normalized JSON diff, including finding identities,
   severities, types, evidence gaps, and exit code.
4. Commit the golden only after manual review.
5. Run `--compare-python-goldens` and the complete Python test suite.

Never capture goldens from a live production host or include secrets,
credentials, customer data, private keys, or sensitive logs. Synthetic fixtures
are examples, not findings about an administered host.

## Boundaries

No Layer 8 dynamic probes, Layer 10 authority decisions, auto-remediation,
network-facing services, or C++ LEMP/LLM checks are part of these profiles.
