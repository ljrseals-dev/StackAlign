# LEMP profile fixture

Synthetic, file-only configuration evidence for the Python LEMP profile. The
fixture covers effective Nginx TLS, response headers, PHP routing and rate
limits; PHP-FPM socket ownership/mode; PHP exposure/error/open_basedir policy;
and MariaDB bind/local_infile options.

The account table is intentionally not represented: anonymous-account absence
cannot be proved from my.cnf. The auditor must retain an
INSUFFICIENT_EVIDENCE item for that question.

Run from this directory's parent harness root:

```sh
python3 tests/parity/run_parity.py --capture-python-goldens lemp-profile
python3 tests/parity/run_parity.py --compare-python-goldens lemp-profile
``

This fixture is synthetic and does not describe any live host.
