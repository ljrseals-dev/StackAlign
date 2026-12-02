# StackAlign system-wide alerts

**Status: shared dispatcher, preference CLI, Watchtower routing, and FCIM routing committed on a feature branch. Installation, provider delivery, and host validation NOT RUN.**

## Policy model

All integrated StackAlign alert producers use one dispatcher:
`/usr/local/libexec/stackalign-notify.sh`. Preferences are stored outside the
repository in `/etc/stackalign/alerts.conf` (root:root, mode 0600).

The policy supports:

- Email, SMS, both, or neither as external channels.
- Minimum severity: `info`, `warning`, `error`, or `critical`.
- Category selection: `all` or a comma-separated allow-list.
- Optional quiet hours in host-local time. Critical alerts bypass quiet hours.
- Local syslog remains enabled regardless of external channel preferences.

Defaults when a setting is omitted: both channels are eligible, minimum
severity is `warning`, all categories are eligible, and quiet hours are off.
A channel sends only when its corresponding recipient is configured.

## Install

From the repository root on the EL host:

```bash
sudo install -d -m 0750 /usr/local/libexec /etc/stackalign
sudo install -m 0750 extras/alerts/scripts/notify.sh /usr/local/libexec/stackalign-notify.sh
sudo install -m 0750 extras/alerts/scripts/configure.sh /usr/local/sbin/stackalign-alert-config
sudo install -m 0750 extras/fcim/scripts/watch.sh /usr/local/libexec/stackalign-fcim-watch.sh
sudo install -m 0750 extras/fcim/scripts/notify.sh /usr/local/libexec/stackalign-fcim-notify.sh
sudo install -m 0750 extras/fcim/scripts/configure_alerts.sh /usr/local/libexec/stackalign-fcim-alert-config
```

## Configure from the CLI

```bash
sudo stackalign-alert-config --email admin@example.com --phone +15551234567
sudo stackalign-alert-config --channels email,sms --min-severity warning
sudo stackalign-alert-config --categories system,watchtower,fcim,security
sudo stackalign-alert-config --quiet-hours 22:00-07:00
sudo stackalign-alert-config --show
sudo stackalign-alert-config --test
```

Use `--channels none` to disable external delivery while retaining local
syslog. Use `--categories all` and `--quiet-hours none` to restore those
defaults. The CLI validates email syntax, E.164 phone format, supported
severity/category values, and writes the preference file atomically with
mode 0600. Recipient values are masked by `--show`.

Email requires a configured host `mailx` or `mail` transport. SMS requires
Twilio credentials in `/etc/stackalign/fcim-twilio.env`, root ownership,
mode 0600, a permitted sender, and outbound HTTPS. Keep provider credentials
out of the repository and command-line arguments.

## Current event integrations

- FCIM watcher state transitions and recovery use the shared dispatcher.
- Watchtower findings use the shared dispatcher and severity mapping:
  CRITICAL → critical, HIGH → error, MED/MEDIUM → warning.
- Shared `log()` calls that explicitly begin with `ALERT:`, `CRITICAL:`,
  `ERROR:`, or `WARNING:` are routed through the same policy.

Other subsystem output that is not emitted through these event paths is not
automatically converted into an alert merely because it is displayed on the
terminal. New alert producers should source `lib/common.sh` and call:

```bash
sa_alert_emit warning security "Describe the actionable event"
```

Use stable categories from the supported list. Avoid sending credentials,
tokens, private keys, customer content, or sensitive log excerpts in alert
messages.

## Delivery and safety boundaries

- Local syslog is written before external delivery and remains the fallback.
- External delivery failure returns non-zero to the caller; callers decide
  whether to retry. FCIM retries on its next five-minute cron run.
- With both channels enabled, partial delivery failure can cause a duplicate
  on the channel that succeeded when the caller retries (at-least-once).
- Quiet hours suppress non-critical external delivery; events are not queued
  for later. Critical alerts bypass quiet hours. The dispatcher independently
  validates clock ranges, so malformed persisted values cannot create an
  out-of-range time calculation.
- Preference files must be root-owned, private regular files no larger than
  8 KiB; Twilio credentials are limited to 4 KiB. Alert text is flattened and
  capped at 1,200 bytes before provider delivery.
- Duplicate suppression uses a bounded 1,024-slot state ring and a cooldown
  capped at seven days; it does not create an unbounded file per unique event.
- The FCIM watcher reads at most 4 MiB of `nginx -T` output and writes its
  transition state atomically.
- This is notification delivery, not a monitoring guarantee or incident
  response service. Email/SMS providers may delay, reject, or fail delivery.

## Verification

Bash syntax checks, ShellCheck, repository test suite, cron execution,
email delivery, Twilio SMS delivery, and EL9 runtime validation: **NOT RUN**.
