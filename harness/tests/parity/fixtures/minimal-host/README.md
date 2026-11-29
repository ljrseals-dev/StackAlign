# Minimal host fixture

This fixture exists to exercise deterministic command shims and Python golden capture. It is not a clean/pass host and it is not currently comparable to C++ because all six C++ check translation units still emit placeholder evidence gaps.

The command outputs are synthetic snapshots. They do not prove live UFW, nftables, iptables, nginx, or Fail2Ban behavior.
\nThe fixture includes `rootfs/etc/default/ufw` and explicit placeholder directories for absent system configuration/log files. With the runner enabled, these paths are read only from this fixture tree; the runner does not use the host's `/etc` or `/var` contents for these checks.\n