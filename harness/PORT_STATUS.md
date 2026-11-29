# C++ port status

**Status: foundation only — not auditor parity.**

The Python implementation in `scripts/stackalign_audit.py` remains the canonical
Layers 1–7 auditor. The C++17 target has not been rebuilt on this branch. The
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

- `tests/parity/run_parity.py` runs Python-only golden capture or strict
  normalized Python/C++ report comparison.
- Comparable fields are verdict, finding identities and attributes
  `(layer, key, severity, type)`, evidence gaps `(layer, missing)`, and exit code.
  Display IDs, timestamps, evidence hashes, and formatting are excluded.
- `tests/test_parity_runner.py` covers normalization, duplicate identity rejection,
  evidence-gap retention, fixture discovery, and `/etc`/`/var` path redirection.
- `tests/parity/fixtures/nginx-edge-cases/` contains eight parser edge inputs:
  nested blocks, quoted delimiters, comments/hash characters, include ordering,
  location precedence, inheritance, malformed syntax, and equivalent formatting.

**The parity runner and edge corpus are scaffolding, not a passing parity suite.**
The Python auditor now has an opt-in `STACKALIGN_FIXTURE_ROOTFS` adapter for
fixed `/etc` and `/var` reads; the runner points it at each fixture's `rootfs/`.
Missing fixture paths do not fall back to the real host. This is not a general
syscall sandbox, so new direct filesystem access must be routed through the
adapter. Deterministic fixture inputs do not themselves establish C++ parity.

## Known C++ blockers

- The C++ nginx inspection is not ported. The edge corpus is not proof of parser
  behavior; do not replace effective nginx semantics with regex-only extraction.
- The C++ shell helper currently ignores its timeout argument and uses
  `popen`; it is not a safe general command runner.
- C++ baseline parsing and JSON serialization still require dedicated parity
  and adversarial-input tests.
- The four stub modules listed above do not inspect host configuration. The partial vsftpd port does not correlate the Fail2Ban jail/logpath contract. The partial Fail2Ban port discovers required running jails and records their settings, but nginx filter/logpath/rate correlations and action/backend enforcement remain evidence gaps.

## Promotion gate

C++ remains non-promotable until all check modules are implemented, every
Layer 1–7 criterion is traced to a shared fixture or explicit evidence-gap
contract, Python and C++ pass the same fixture corpus in required CI, timeout
and read-only behavior are verified, and the parity record identifies exact
source commits and CI run IDs.

Layer 8 dynamic testing and Layer 10 authority decisions remain outside the
static auditor. Layer 9 provenance remains partial. A successful CMake build
proves compilation only, not report parity, read-only behavior, host safety,
runtime enforcement, or production suitability.

**Validation record for this work branch:** source and tests are written, not run
in this environment. No Actions run is associated with the latest commit yet;
CMake build and Python contract tests are pending. No fixture parity has been run
or claimed. No live-host audit has been performed.
