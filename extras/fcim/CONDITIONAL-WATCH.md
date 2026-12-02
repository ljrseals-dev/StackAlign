# FCIM conditional watch

**Status: scripts and configuration templates committed; installation and live delivery NOT RUN.**

## Activation

Create `/etc/stackalign/fcim-watch.enabled` only for an NGINX-backed vhost
or microVM where FCIM is intentionally installed and enabled. Remove the
marker when the last applicable workload is removed or FCIM is disabled.
Marker lifecycle remains operator-managed until a verified StackAlign
provisioning hook exists.

## Shared alert delivery

FCIM uses the StackAlign system-wide alert dispatcher. Install and configure
the common service as documented in [System-wide alerts](../alerts/README.md).
The legacy `stackalign-fcim-notify.sh` path is retained as a compatibility
shim; it forwards to the shared dispatcher. The legacy
`configure_alerts.sh` CLI also forwards to the shared preference CLI and
imports old FCIM recipients once only when the old file is root-owned, private,
and within the 2 KiB migration limit.

Install the watcher and cron schedule after review:

```bash
sudo install -d -m 0750 /usr/local/libexec
sudo install -m 0750 extras/fcim/scripts/watch.sh /usr/local/libexec/stackalign-fcim-watch.sh
sudo install -m 0644 extras/fcim/cron/stackalign-fcim-watch /etc/cron.d/stackalign-fcim-watch
```

The five-minute cron watcher sends state-transition alerts for missing NGINX,
invalid configuration, failed configuration dump, missing FCIM module,
disabled FCIM logging, and recovery to healthy. It records a transition only
after the shared dispatcher succeeds; configured delivery failures are
retried on the next cron run.

## Email and SMS provider setup

Email uses the host's configured `mailx` or `mail` transport. StackAlign
does not configure SMTP credentials or relay policy.

SMS uses Twilio. Copy the example credentials file outside the repository:

```bash
sudo install -m 0600 extras/fcim/twilio.env.example /etc/stackalign/fcim-twilio.env
sudoedit /etc/stackalign/fcim-twilio.env
sudo chown root:root /etc/stackalign/fcim-twilio.env
sudo chmod 0600 /etc/stackalign/fcim-twilio.env
```

Configure the recipient and policy through `stackalign-alert-config`; see
the shared alerts guide. Never put real recipients or credentials in Git.

## Limits and verification

This watcher checks NGINX/FCIM deployment state. It is not continuous HTTP/2
traffic inspection, a per-stream flow-control detector, or a mitigation.
Email and SMS depend on external services and may be delayed or rejected.

Shell syntax checks, cron execution, email delivery, Twilio SMS delivery,
and EL9 runtime validation: **NOT RUN**.
