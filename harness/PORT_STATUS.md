# C++ port status

**Status: foundation only — not auditor parity.**

The Python implementation in `scripts/stackalign_audit.py` remains the canonical
Layers 1–7 auditor. The C++17 target compiled on the StackAlign integration branch
in GitHub Actions run `46213790125` at commit
`93a8a4d6275c303ccce012436604f49910e7aedf`; this proves compilation only. The
vsftpd and Fail2Ban translation units now have partial ports; four host-check
translation units remain explicit insufficient-evidence stubs:

| Translation unit | Function | Layer | Status |
|---|---|---|---|
| `src/checks_nginx.cpp` | `check_nginx` | nginx TLS/routing | Stub |
| `src/checks_vsftpd.cpp` | `check_vsftpd` | vsftpd | Partial: config checks; jail correlation gap |
| `src/checks_fail2ban.cpp` | `check_fail2ban` | Fail2Ban | Partial: jail discovery/required-jail checks; correlations incomplete |
| `src/checks_firewall.cpp` | `check_firewall` | edge firewall | Stub |
| `src/checks_filesystem.cpp` | `check_filesystem` | filesystem separation | Stub |
| `src/checks_observability.cpp` | `check_observability` | observability | Stub |

The inventory is maintained in `tests/parity/cpp_stub_inventory.json` and checked
by `tests/test_cpp_stub_inventory.py`. These checks prevent accidental promotion;
they do not implement or validate the C++ checks.

## Parity work written

- `tests/parity/run_parity.py` runs Python-only golden capture/comparison or strict
  normalized Python/C++ report comparison.
- Comparable fields are verdict, finding identities and attributes
  `(layer, key, severity, type)`, evidence gaps `(layer, missing)`, and exit code.
  Display IDs, timestamps, evidence hashes, and formatting are excluded.
- `tests/test_parity_runner.py` covers normalization, duplicate identity rejection,
  evidence-gap retention, fixture discovery, and `/etc`/`/var` path redirection.
- `tests/parity/fixtures/nginx-edge-cases/` contains eight parser edge inputs:
  nested blocks, quoted delimiters, comments/hash characters, include ordering,
  location precedence, inheritance, malformed syntax, and equivalent formatting.
- The LEMP and LLM fixtures are Python-only and are not included in C++ comparison.

**The parity runner and edge corpus are scaffolding, not a passing parity suite.**
The Python auditor has an opt-in `STACKALIGN_FIXTURE_ROOTFS` adapter for fixed
`/etc` and `/var` reads; the runner points it at each fixture's `rootfs/`.
Missing fixture paths do not fall back to the real host. This is not a general
syscall sandbox, so new direct filesystem access must be routed through the
adapter. Deterministic fixture inputs do not themselves establish C++ parity.

## Known C++ blockers

- The C++ nginx inspection is not ported. The edge corpus is not proof of parser
  behavior; do not replace effective nginx semantics with regex-only extraction.
- The C++ command helper uses no-shell `run_argv`, enforces a timeout, kills the
  child process group, discards partial output on timeout, and caps captured
  output. The legacy `sh()` rejects shell metacharacters. These helper behaviors
  are covered by `tests/cpp/util_test.cpp` and `tests/test_cpp_util.py`.
  **A read-only guarantee is NOT established:** callers can still execute
  arbitrary argv, so each caller's command allowlist remains to be reviewed.
- C++ baseline parsing and JSON serialization still require dedicated parity
  and adversarial-input tests.
- The four stub modules listed above do not inspect host configuration. The
  partial vsftpd port does not correlate the Fail2Ban jail/logpath contract. The
  partial Fail2Ban port discovers required running jails and records their
  settings, but nginx filter/logpath/rate correlations and action/backend
  enforcement remain evidence gaps.

## Promotion gate

C++ remains non-promotable until all check modules are implemented, every
Layer 1–7 criterion is traced to a shared fixture or explicit evidence-gap
contract, Python and C++ pass the same fixtures in required CI, timeout and
read-only behavior are verified, caller allowlists are reviewed, and the parity
record identifies exact source commits and CI run IDs.

Layer 8 dynamic testing and Layer 10 authority decisions remain outside the
static auditor. Layer 9 provenance remains partial. A successful CMake build
proves compilation only, not report parity, read-only behavior, host safety,
runtime enforcement, or suitability for production use.

**Validation record for StackAlign integration branch (GitHub Actions):**
- Python suite: **92 tests OK** at commit `93a8a4d6275c303ccce012436604f49910e7aedf`, run `46213790125`.
- Python-only golden comparison: **PASS** at the same commit/run. This includes
  `minimal-host`, `lemp-profile`, and `llm-inference-profile`; it is an oracle
  drift guard, not a Python/C++ comparison.
- C++ utility regression tests (SHA-256 vectors, no-shell argv execution, timeout)
  passed as part of the Python suite.
- CMake C++17 build: **PASS** at the same commit/run. The build still reports an
  existing misleading-indentation warning in `src/baseline.cpp`; the child stdio
  redirection in `src/util.cpp` checks its `freopen` results.
- The uploaded harness snapshot's recorded Python-vs-C++ `minimal-host` result is
  **FAIL** (findings and evidence gaps differ). The integration CI does not hide
  or reinterpret that result and does not run C++ comparison on the Python-only
  LEMP/LLM fixtures.
- No live-host audit has been performed. No Layer 8 dynamic test or Layer 10
  authority decision has been made. Layer 9 provenance remains partial.
