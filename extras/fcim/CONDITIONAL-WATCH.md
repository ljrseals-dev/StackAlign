# Conditional FCIM cron watch

**Status: cron template and read-only watcher source; host installation and runtime NOT RUN.**

The watcher is intended for StackAlign deployments where a vhost or microVM
actually uses NGINX and FCIM is intended to be active. It must not run as an
active monitor on hosts that do not use this combination.

## Activation contract

The vhost/microVM provisioning path should create:

`/etc/stackalign/fcim-watch.enabled`

only after confirming all of the following:

1. The vhost or microVM is configured to use NGINX.
2. FCIM has been built for the exact installed NGINX build, installed, and
   loaded in the effective NGINX configuration.
3. The operator intends FCIM telemetry to be enabled.

Remove the marker when the last applicable NGINX-backed vhost/microVM is
removed, changes to a non-NGINX backend, or FCIM is intentionally disabled.
Until StackAlign's vhost/microVM lifecycle has an explicit hook, marker creation
and removal are operator-managed; this commit does not pretend that an
automatic lifecycle integration already exists.

## Schedule

The cron template runs every five minutes. It uses `flock` to prevent
overlapping executions. Install the watcher at
`/usr/local/libexec/stackalign-fcim-watch.sh` and the cron template as
`/etc/cron.d/stackalign-fcim-watch` after review. Both installation steps are
manual; StackAlign's installer is not changed by this add-on.

The watcher is read-only. It checks that NGINX exists, `nginx -t` succeeds,
the effective configuration loads an FCIM module, and `fcim_log on;` is
present. State transitions are sent to syslog using the
`stackalign-fcim-watch` tag; inspect with the host's journal/syslog tooling.

## Limits

This is a deployment/configuration watchdog, not continuous HTTP/2 traffic
inspection. It does not measure per-stream flow-control windows, identify
refund-accounting defects, block traffic, or prove mitigation. It cannot
replace vendor-patched NGINX, host monitoring, or a runtime security control.

The script and cron schedule have been written but NOT run on an EL9 host.
