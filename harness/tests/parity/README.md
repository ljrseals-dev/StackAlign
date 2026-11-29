# Python/C++ parity runner

The C++ vsftpd and Fail2Ban modules have partial implementations; four other check translation units remain explicit insufficient-evidence stubs. This runner is scaffolding, not a passing parity suite.

## Python golden capture

Run:

```sh
python3 tests/parity/run_parity.py --capture-python-goldens
```

The fixture manifest provides canned output for command shims and a `rootfs/` snapshot for fixed `/etc` and `/var` file reads. The runner sets `STACKALIGN_FIXTURE_ROOTFS`; the Python auditor redirects only those system paths into that tree. Missing fixture files remain missing and never fall back to the host. The runner creates temporary executable shims in each backend's output directory, prepends them to `PATH`, and sets `STACKALIGN_FIXTURE_MODE=1` and `STACKALIGN_FIXTURE_ROOT`. It passes fixture paths for the web root, FTP root, and vsftpd config.

**Isolation boundary:** fixed `/etc` and `/var` file reads performed through the auditor's fixture-aware helpers are redirected into `rootfs/`. The adapter is opt-in and production behavior is unchanged when `STACKALIGN_FIXTURE_ROOTFS` is unset. Missing fixture files do not fall back to the host. This is not a general syscall sandbox; any new direct host-path access must be routed through the adapter.

## Comparison

After building C++:

```sh
cmake -S . -B build
cmake --build build --parallel
python3 tests/parity/run_parity.py
```

The runner compares verdict, finding tuples `(layer, key, severity, type)`, evidence-gap tuples `(layer, missing)`, and exit code. Display IDs, timestamps, evidence hashes, JSON order, and exit-output prose are intentionally excluded. Duplicate finding/gap identities and malformed reports fail closed.

Custom runner commands can be supplied as shell-like argv strings or JSON arrays. Supported placeholders are `{repo}`, `{fixture}`, `{out}`, and `{python}`. Both commands must write `{out}/report.json`.

## Fixture contract

Each runnable directory under `fixtures/` has a `case.json` manifest. Optional `sha256` entries pin fixture inputs. The default CLI expects `web-root/`, `ftp-root/`, and `vsftpd.conf`; command snapshots are stored under `commands` in the manifest and exposed through temporary shims.

The `nginx-edge-cases/` directory is a parser corpus, not a runnable host fixture. It contains eight adversarial syntax/semantics inputs. A future parser test must assert syntax rejection and effective configuration semantics, not merely regex matches.

No runner may modify host firewall/service state. The C++ shell helper currently ignores its timeout and uses a shell; do not pass untrusted fixture content through it.

## Status

- Runner and report normalizer: written; CI test status pending for this revision.
- Fixed `/etc` and `/var` file reads: fixture-root adapter and unit tests written; tests not yet run on this revision.
- Python-only golden capture: implemented, NOT RUN.
- C++ check modules: vsftpd config checks and Fail2Ban required-jail discovery are partial; four modules remain stubs; parity comparison is expected to fail. CMake build not yet run on this revision.
- Nginx edge corpus: written; not yet consumed by a parser test.
- No live-host audit, dynamic test, or Layer 8/10 claim is made.

## LEMP and LLM profiles

The `lemp-profile` and `llm-inference-profile` fixtures are Python-only.
Their manifests set `cpp_parity: false`; do not port these checks into C++ in
this integration. See [the profile fixture guide](../../docs/LEMP-LLM-PROFILES.md)
for required evidence, missing-evidence behavior, golden review, and run commands.
