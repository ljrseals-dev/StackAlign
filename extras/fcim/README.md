# StackAlign FCIM — optional NGINX HTTP/2 telemetry add-on

**Status: vendored source; build and runtime validation NOT RUN.**  
**Author:** Lewis James Seals Jr.  
**Copyright:** © 2026 Lewis James Seals Jr.  
**License:** MIT (see [LICENSE](LICENSE)).

FCIM is an optional, observation-only NGINX dynamic module. It records request
duration, HTTP version, connection number, connection-level bytes sent, and
request bytes received. It can emit a duration warning. Telemetry is disabled
unless `fcim_log on;` is explicitly configured.

## Boundary

- FCIM does not block, modify, rate-limit, or terminate requests.
- It does not inspect HTTP/2 per-stream flow-control windows, frame accounting,
  or refund events. It is **not** a detector or mitigation for HTTP/2 flow-control
  accounting vulnerabilities. Slow, low-volume behavior may not produce a useful
  signal.
- The byte counter `r->connection->sent` is connection-level, not per-stream.
  HTTP/2 multiplexes requests on a connection; do not attribute that value to
  one stream.
- Request-context allocation failure logs an error and continues the request
  (fail-open). NGINX configuration/phase-handler allocation failures still
  prevent module startup, as expected.
- The optional `FCIM_WITH_STREAM_ID` build path depends on NGINX internal
  structure members and is not enabled by this integration.

## Why this is not part of the normal installer

StackAlign installs distribution-packaged NGINX through DNF and does not compile
NGINX or third-party modules from source. FCIM therefore lives under
`extras/fcim/` and is **not** installed, loaded, enabled, or built by
`install.sh`, `stackalign install`, or the standard Makefile targets.

Dynamic modules must be built against the exact NGINX vendor version and
compatible configure/build options. The included build script is a starting
point, not proof of compatibility. The script uses `--with-compat` and
`--with-http_v2_module`; compare its configuration with the installed binary
and vendor source before relying on the result. Do not overwrite a vendor
module or NGINX configuration.

## Manual build outline

1. Confirm HTTP/2 is enabled in the installed NGINX build and obtain the
   matching vendor source and build configuration.
2. Review `scripts/build.sh`; run it only in a disposable build environment
   with the matching source tree.
3. Review the resulting shared object and install it using your distribution's
   module-directory conventions.
4. Add the `load_module` directive in the main NGINX context and run
   `nginx -t`. Do not reload unless validation succeeds.
5. Include the sample directives from
   `conf/stackalign-h2-hardening.conf` only after checking every directive
   against the installed NGINX version and workload.
6. Enable `fcim_log on;` only where explicitly intended. Set an appropriate
   error-log level if INFO telemetry is required.

The sample hardening configuration is illustrative, not a universal policy.
For actual vulnerability mitigation, use a vendor-patched NGINX release or
disable HTTP/2 on affected server blocks when no patch is available, following
vendor and distribution advisories. No CVE assertion is made here.

## Verification record

| Check | Status |
|---|---|
| Source copied into StackAlign feature branch | Implemented |
| Fail-open request allocation behavior | Source changed; compile/runtime NOT RUN |
| NGINX dynamic-module build | NOT RUN |
| `nginx -t` against a real host | NOT RUN |
| HTTP/2 request/telemetry exercise | NOT RUN |
| EL9 vendor NGINX compatibility | NOT RUN |
| Installer integration | Intentionally excluded |

This add-on is not a production security control and does not change StackAlign's
LEMP beta support or its installer behavior.
