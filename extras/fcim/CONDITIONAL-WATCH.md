# FCIM conditional watch and alert delivery

**Status: scripts and configuration templates committed; installation and live delivery NOT RUN.**

## Activation

Create `/etc/stackalign/fcim-watch.enabled` only for an NGINX-backed vhost
or microVM where FCIM is intentionally installed and enabled. Remove the
marker when the last applicable workload is removed or FCIM is disabled.
Marker lifecycle remains operator-managed until a verified StackAlign
provisioning hook exists.

## Recipient CLI

Install the scripts under the names expected by the cron watcher and CLI:

```bash
sudo install -d -m 0750 /usr/local/libexec
sudo install -m 0750 extras/fcim/scripts/watch.sh /usr/local/libexec/stackalign-fcim-watch.sh
sudo install -m 0750 extras/fcim/scripts/notify.sh /usr/local/libexec/stackalign-fcim-notify.sh
sudo install -m 0750 extras/fcim/scripts/configure_alerts.sh /usr/local/libexec/stackalign-fcim-alert-config
```

Configure either or both destinations:

```bash
sudo /usr/local/libexec/stackalign-fcim-alert-config --email admin@example.com
sudo /usr/local/libexec/stackalign-fcim-alert-config --phone +15551234567
sudo /usr/local/libexec/stackalign-fcim-alert-config --email admin@example.com --phone +15551234567 --test
```

Phone numbers must use E.164 format. Recipient configuration is written to
`/etc/stackalign/fcim-alerts.conf` with mode 0600. Supplying only one
destination preserves the other configured destination.

### Email

Email delivery uses the host's configured `mailx` or `mail` command and
therefore requires a working local mail transport. The watcher does not
configure SMTP credentials or relay policy.

### SMS

SMS delivery uses the Twilio Messages API. Copy
`extras/fcim/twilio.env.example` to
`/etc/stackalign/fcim-twilio.env`, enter the Twilio Account SID, Auth Token,
and a Twilio-enabled sender number, then set owner root and mode 0600:

```bash
sudo install -d -m 0750 /etc/stackalign
sudo install -m 0600 extras/fcim/config/twilio.env.example /etc/stackalign/fcim-twilio.env
sudoedit /etc/stackalign/fcim-twilio.env
sudo chown root:root /etc/stackalign/fcim-twilio.env
sudo chmod 0600 /etc/stackalign/fcim-twilio.env
```

The credentials file is sourced by the root-run notification helper; it must
be root-owned, non-writable by group/other, and contain only the three
documented variable assignments. Do not pass provider secrets on the CLI or
commit them to Git. SMS also requires outbound HTTPS access to Twilio and an
account permitted to message the destination.

## Delivery behavior

The five-minute cron watcher sends notifications on state transitions:
NGINX missing, invalid configuration, FCIM module missing, FCIM logging
disabled, and recovery to healthy. It records the new state only after
notification delivery succeeds, so a failed delivery is retried on the next
cron run. If both email and SMS are configured, a partial delivery failure
causes a retry and may duplicate the channel that succeeded; this is
intentional at-least-once behavior.

The watcher also writes events to syslog. A missing recipient configuration
or failed transport is itself logged locally.

## Limits and verification

This watcher checks NGINX/FCIM deployment state. It is not continuous HTTP/2
traffic inspection, a per-stream flow-control detector, or a mitigation.
Email and SMS depend on external services and may be delayed or rejected.

Shell syntax checks, cron execution, email delivery, Twilio SMS delivery,
and EL9 runtime validation: **NOT RUN**.
