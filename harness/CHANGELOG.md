## Unreleased
- Integrated the read-only harness as an isolated StackAlign module.
- Added Python-only LEMP and LLM inference profile fixtures; C++ modules remain unchanged.
- Added Python golden comparison as a separate oracle-drift guard.
- Added the no-shell, timeout-enforced C++ argv helper and utility regression tests.
- C++ remains experimental; caller allowlists and fixture comparison remain open.

# Changelog

## 2026-11-28 — pin v2 + add logpath tests (no C++ port)

- Pinned the authoritative v2 `scripts/stackalign_audit.py` from the
  StackAlign-Harness zip.
- Explicitly decided **not** to port the auditor to C++20.
  Rationale (see conversation history): the workload is I/O-bound config
  inspection; Python is already a hard dependency of fail2ban on the
  target hosts; std::regex is a strictly worse tool for the nginx -T
  patterns; a silent divergence between a C++ reimplementation and the
  readable Python reference is the worst failure mode for a security
  auditor.
- Added `tests/test_logpath_matches.py` that locks the actual v2
  semantics of the highest-risk function (`logpath_matches`).
- Documented the residual substring false-positive that still exists via
  the third clause of that function (`tests/NOTES.md`). The characterization
  test ensures any future tightening is visible.

Next recommended work (in priority order):

1. Fixture-based integration tests that run the auditor against synthetic
   /etc-shaped trees and assert on specific finding IDs / severities.
2. Optional hardening of `logpath_matches` (see NOTES.md) with the
   characterization test flipped.
3. If a single-file artifact is still desired: `python3 -m zipapp` or
   shiv — not a language port.

## 2026-11-28 (continued) — verdict + vsftpd contract fixtures

- Added `tests/test_verdict.py` (18 cases): pins Report.verdict() mechanical
  rules, exit-code mapping, and the full assert_baseline contract
  (verdict-rank regression + new critical/high by id).
- Added `tests/test_vsftpd_contract.py` (8 cases) with real fixture configs
  under `tests/fixtures/vsftpd/`:
    * good.conf + matching / glob jail → no contract_breach, ok() recorded
    * syslog_enable=YES → high contract_breach
    * xferlog_std_format=YES → high contract_breach
    * logpath mismatch → high contract_breach
    * missing vsftpd jail → INSUFFICIENT_EVIDENCE
    * anonymous_enable default / explicit checks
- Total: 37 tests, all passing against the pinned v2 source.
- No change to production code; residual logpath substring behaviour remains
  documented in tests/NOTES.md.

## 2026-11-28 (continued) — nginx routing / TLS fixtures

- Added `tests/test_nginx_routing.py` (7 cases) driven by canned
  `nginx -T` dumps under `tests/fixtures/nginx/`:
    * missing location /ftp/            → high misalignment
    * location /ftp/ without deny body  → high misalignment
    * TLS 1.0/1.1 enabled               → high misalignment
    * HSTS absent                       → medium misalignment
    * good dump                         → none of the above
    * facts extraction (rate, error_log, htpasswd path) for the
      fail2ban contract consumer
- Monkey-patches `sh` so tests need neither root nor a live nginx.
- Total: 44 tests, all passing.

## 2026-11-28 (continued) — evidence layer + UFW fixtures + patch hygiene

- Added `tests/test_evidence.py` (8 cases): same-input same-sha256,
  label sanitization matches production regex, file written under outdir,
  items dict shape (source/file/sha256/captured). The audit trail now has
  tests; it previously had none.
- Tightened the nginx `sh` monkey-patch: per-test scoped, returns canned
  dump only for args[0]=="nginx", asserts the production path actually
  called nginx. Documented the rules in tests/NOTES.md.
- Added `tests/test_ufw_firewall.py` (7 cases) with balanced good/bad
  fixtures under tests/fixtures/ufw/:
    * inactive                          → critical
    * default incoming allow            → high
    * pasv range absent from vsftpd     → medium contract_breach
    * pasv range set, no UFW rule       → high contract_breach
    * pasv range set AND rule present   → no finding (the good case)
  Each finding family has its own good fixture so over-fire is detectable.
- Total: 59 tests, all passing. Production code still untouched.

## 2026-11-28 (continued) — filesystem overlap + symlink fixtures

- Added `tests/test_filesystem.py` (8 cases) using real temp directories:
    * no overlap                         → no finding (good case)
    * equal roots                         → high contract_breach
    * FTP inside web                      → high contract_breach
    * web inside FTP                      → high contract_breach
    * symlink web → FTP tree              → high contract_breach
    * harmless symlink (elsewhere)        → ok(), no breach
    * no symlinks                         → ok()
    * missing web root                    → INSUFFICIENT_EVIDENCE
- Total: 67 tests, all passing. Production code still untouched.
