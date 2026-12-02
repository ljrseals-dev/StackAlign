# FCIM integration boundary

**Status: optional add-on source vendored; build and host verification NOT RUN.**

StackAlign includes the FCIM HTTP/2 telemetry source under `extras/fcim/`.
It is not a core runtime component and is not called by the installer, CLI,
Makefile, or normal LEMP deployment path.

## Why it is isolated

StackAlign's LEMP beta uses distribution-packaged NGINX from already-enabled
DNF repositories and does not compile NGINX from source. FCIM is an NGINX
dynamic module whose binary compatibility depends on the exact vendor NGINX
version and build configuration. Automatically compiling or loading it would
violate the DNF-first boundary and could make NGINX fail to start.

## Operator-controlled use

Read `extras/fcim/README.md` before attempting a build. Build only against the
matching vendor source/configuration, install manually, validate with
`nginx -t`, and reload only after a successful syntax check. The sample
hardening file is an example and must be reviewed for the actual NGINX version
and workload. FCIM logging remains off by default.

## Security claims and non-claims

FCIM logs request duration and connection-level byte counters. It does not
observe per-stream HTTP/2 flow-control accounting and cannot claim to detect or
mitigate flow-control accounting vulnerabilities. The connection byte counter
must not be represented as a per-stream measurement. Use vendor-patched NGINX
or disable HTTP/2 on affected server blocks where vendor guidance calls for it.

Request-context allocation failure is fail-open in the vendored source so
telemetry does not intentionally turn an otherwise processable request into
an HTTP error. Failure to allocate/register module handlers during NGINX
configuration remains a startup failure.

## Verification

No NGINX module compile, real-host configuration test, HTTP/2 traffic exercise,
or EL9 vendor compatibility test is claimed by this integration. Those checks
remain NOT RUN until performed on a disposable supported EL9 host with matching
vendor packages and source.
