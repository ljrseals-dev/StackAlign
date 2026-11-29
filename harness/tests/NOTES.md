# Test notes — logpath_matches residual

## What the tests lock

`test_logpath_matches.py` pins the *current* v2 semantics of
`logpath_matches` (exact, Python-list-repr, space-separated, glob via
`fnmatch`, and the directory-prefix clause).

## Residual false-positive (documented, not fixed)

Even after the v2 glob conversion, the third clause:

```python
if os.path.dirname(pat) and pat in actual:
    return True
```

still produces a substring match. Consequently:

```text
logpath_matches("/var/log/vsftpd.log", "/var/log/vsftpd.log.1")  → True
```

A jail configured with the exact filename will therefore be considered
aligned with a *rotated* log file. This is the classic pre-v2 false-
positive that pure glob matching was intended to eliminate.

The characterization test `test_exact_path_matches_rotated_via_substring`
exists so that any future tightening of the function surfaces as a deliberate
test failure rather than silent drift.

## Recommended hardening (not applied yet)

Replace the third clause with a path-component-aware check, or drop it
entirely when the pattern contains no wildcards:

```python
def logpath_matches(configured: str, actual: str) -> bool:
    cleaned = configured.strip().strip("[]").replace("'", "").replace('"', "")
    for pat in cleaned.split():
        if pat == actual:
            return True
        if fnmatch.fnmatch(actual, pat):
            return True
        # Prefer: only treat as directory prefix when the pattern ends with /
        # or is a known directory. Avoid bare `pat in actual`.
        if pat.endswith("/") and actual.startswith(pat):
            return True
    return False
```

Any change must be accompanied by an update to the characterization test
(change the expected value from `True` to `False`).

## Why this matters for the harness

The fail2ban ↔ vsftpd contract is the headline check of the auditor. A
false alignment here is exactly the silent failure mode the whole
StackAlign discipline is designed to prevent.

## Monkey-patch scoping for canned command output

`test_nginx_routing.py` (and any future suite that feeds canned
`nginx -T` / `ufw status` / `fail2ban-client` output) must:

1. Patch `stackalign_audit.sh` (the module-level helper), not
   `subprocess.run` globally.
2. Scope the patch with `unittest.mock.patch.object` inside the
   per-test helper so it cannot leak into other tests.
3. Return the canned dump **only** when `args[0]` matches the expected
   binary; return `None` for everything else.
4. Assert that the production path actually called the expected
   command (e.g. `["nginx", "-T"]`). If a refactor stops calling
   `sh`, the fixture is disconnected and the test must fail loudly.

Failure mode this prevents: a later test that legitimately wants to
exercise `fail2ban-client` or `ufw` silently receives an nginx dump
and passes for the wrong reason.
