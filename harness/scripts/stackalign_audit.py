#!/usr/bin/env python3
"""
StackAlign host auditor for ljrseals-dev  (READ-ONLY)  —  v2

Run ON the server you administer:   sudo python3 stackalign_audit.py
It only reads files and runs inspection commands (nginx -T, ufw status,
iptables -S, fail2ban-client status/get, find, fail2ban-regex). It changes
nothing, sends nothing off the host, and never reads secrets (.htpasswd and
key files are stat()'d, not opened).

Boundaries — read these before trusting the verdict:
  * "Verified" means the config claims to enforce a control. It does not
    mean the control was observed at runtime. Layer 8 (dynamic testing)
    is a separate protocol and is NOT implemented here.
  * [INSUFFICIENT_EVIDENCE] is the honest answer when a check cannot run.
    It is a gap, not a pass.
  * Evidence is hashed (sha256) but the binary that produced it is not
    provenance-verified. If nginx is not the distro package, `nginx -T`
    is provenance-tier-3, not tier-2. Layer 9 is partial.
  * This script audits configuration. It cannot and does not audit the
    human layer (who reads alerts, who accepts risk). Layer 10 is not a
    script.

v2 fixes over v1:
  * check_vsftpd: xferlog_enable default corrected to vsftpd's true default
    (YES); absent key no longer produces a spurious HIGH contract breach.
  * check_fail2ban: limit_req_log_level check un-deadened; non-error levels
    are now flagged because the stock nginx-limit-req filter matches [error].
  * check_firewall: ok() no longer fires when there is no f2b chain hooked.
  * check_firewall: removed the no-op FTP-control-port block; replaced with
    a real "port 21 open to Anywhere" check.
  * check_filesystem: htpasswd perms check now catches group-write (0o027);
    htpasswd path is parsed from nginx -T instead of hard-coded.
  * check_fail2ban: jail logpath comparison now glob-aware (fnmatch), so a
    correctly-configured glob jail is not flagged as a breach.
  * added --assert-baseline for CI: verdict regression vs a signed report
    exits 3.
"""
import argparse, fnmatch, glob, hashlib, json, os, re, shutil, subprocess, sys, time
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional
from profile_checks import run_profile_checks

SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
VERDICT_RANK = {"Aligned": 0, "Conditionally Aligned": 1, "Misaligned": 2}


# ---------------------------------------------------------------- evidence
class Evidence:
    def __init__(self, outdir: str):
        self.dir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.items: Dict[str, dict] = {}

    def add(self, label: str, text: str, source: str) -> str:
        fn = re.sub(r"[^A-Za-z0-9_.-]", "_", label) + ".txt"
        with open(os.path.join(self.dir, fn), "w") as f:
            f.write(text)
        self.items[label] = {
            "source": source, "file": fn,
            "sha256": hashlib.sha256(text.encode()).hexdigest(),
            "captured": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
        return text


def sh(args: List[str], timeout: int = 30) -> Optional[str]:
    """Run an inspection command without a shell. None = not available."""
    if shutil.which(args[0]) is None:
        return None
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return (p.stdout or "") + (p.stderr or "")
    except Exception as e:  # noqa
        return f"[error: {e}]"


def fixture_system_path(path: str) -> str:
    """Map absolute host configuration paths into a fixture root when opted in.

    Only /etc and /var paths are redirected. Without STACKALIGN_FIXTURE_ROOTFS,
    production behavior is unchanged. Missing fixture files remain missing; the
    adapter never falls back to reading the real host path.
    """
    root = os.environ.get("STACKALIGN_FIXTURE_ROOTFS")
    if not root or not os.path.isabs(path):
        return path
    normalized = os.path.normpath(path)
    if normalized == "/etc" or normalized.startswith("/etc/") or \
            normalized == "/var" or normalized.startswith("/var/"):
        return os.path.join(root, normalized.lstrip("/"))
    return path


def fixture_exists(path: str) -> bool:
    return os.path.exists(fixture_system_path(path))


def fixture_stat(path: str):
    return os.stat(fixture_system_path(path))


def fixture_glob(pattern: str):
    return glob.glob(fixture_system_path(pattern))


def read(path: str) -> Optional[str]:
    try:
        with open(fixture_system_path(path), errors="replace") as f:
            return f.read()
    except Exception:
        return None


# ---------------------------------------------------------------- findings
@dataclass
class Finding:
    id: str
    layer: str
    type: str
    severity: str
    key: str
    evidence: str
    detail: str
    remediation: str
    validate: str


class Report:
    def __init__(self):
        self.findings: List[Finding] = []
        self.insufficient: List[dict] = []
        self.passed: List[str] = []

    def add(self, layer, type_, sev, key, ev, detail, fix, validate):
        self.findings.append(Finding(
            f"F-{len(self.findings)+1:02d}", layer, type_, sev, key, ev, detail, fix, validate))

    def need(self, layer, what, inspect):
        self.insufficient.append({"layer": layer, "missing": what, "inspect": inspect})

    def ok(self, msg):
        self.passed.append(msg)

    def verdict(self) -> str:
        # Arbiter Rules §11: only an evidenced Critical finding is Misaligned.
        # High findings block Aligned but remain Conditionally Aligned.
        if any(f.severity == "critical" for f in self.findings):
            return "Misaligned"
        if self.findings or self.insufficient:
            return "Conditionally Aligned"
        return "Aligned"


# ---------------------------------------------------------------- parsing helpers
def strip_comments(t: str) -> str:
    # strip `#` only at start-of-line or preceded by whitespace, so a `#`
    # inside a quoted value (URL fragment, hash in a path) is preserved.
    return re.sub(r"(?m)(^|\s)#.*$", r"\1", t)


def kv(path: str) -> Optional[Dict[str, str]]:
    t = read(path)
    if t is None:
        return None
    d = {}
    for line in t.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip()
    return d


def yes(d: Dict[str, str], k: str, default=False) -> bool:
    return d.get(k, "YES" if default else "NO").upper() in ("YES", "TRUE", "1", "ON")


def blocks(text: str, header_re: str):
    out = []
    for m in re.finditer(header_re, text):
        i, depth, j = m.end(), 1, m.end()
        while j < len(text) and depth:
            depth += (text[j] == "{") - (text[j] == "}")
            j += 1
        out.append((m, text[i:j - 1]))
    return out


def logpath_matches(configured: str, actual: str) -> bool:
    """Configured may be a Python-list-repr, a space-separated list, or globs."""
    cleaned = configured.strip().strip("[]").replace("'", "").replace('"', "")
    for pat in cleaned.split():
        if pat == actual:
            return True
        if fnmatch.fnmatch(actual, pat):
            return True
        # also allow the jail reading a directory that contains the actual file
        if os.path.dirname(pat) and pat in actual:
            return True
    return False


LOC_RE = r"location\s+(?:(=|~\*?|\^~)\s+)?(\S+)\s*\{"


# ---------------------------------------------------------------- checks
def check_vsftpd(R, E, jails, cfg_path="/etc/vsftpd.conf"):
    v = kv(cfg_path)
    if v is None:
        R.need("vsftpd", "vsftpd.conf not readable (is vsftpd installed? run as root)", cfg_path)
        return None
    E.add("vsftpd.conf", read(cfg_path) or "", cfg_path)

    if yes(v, "anonymous_enable", True):
        R.add("vsftpd", "misalignment", "high", "anonymous_enable", "vsftpd.conf",
              "Anonymous FTP is not disabled (vsftpd default is YES).", "anonymous_enable=NO",
              "grep -E '^anonymous_enable' /etc/vsftpd.conf")
    if not yes(v, "ssl_enable"):
        R.add("vsftpd", "misalignment", "high", "ssl_enable", "vsftpd.conf",
              "TLS is not enabled; credentials travel in clear.",
              "ssl_enable=YES with a real cert",
              "openssl s_client -starttls ftp -connect HOST:21")
    else:
        for k in ("force_local_logins_ssl", "force_local_data_ssl"):
            if not yes(v, k, True):
                R.add("vsftpd", "misalignment", "high", k, "vsftpd.conf",
                      f"{k} is not YES; plaintext fallback allowed.",
                      f"{k}=YES",
                      "attempt a plain `ftp` login from the admin host; it must be refused")
        for k in ("ssl_sslv2", "ssl_sslv3", "ssl_tlsv1", "ssl_tlsv1_1"):
            if yes(v, k, k in ("ssl_tlsv1",)):
                R.add("vsftpd", "misalignment", "medium", k, "vsftpd.conf",
                      f"{k} not disabled; TLS floor is not 1.2.",
                      f"{k}=NO and ssl_tlsv1_2=YES",
                      "openssl s_client -tls1 -starttls ftp -connect HOST:21 (must fail)")
        if "rsa_cert_file" not in v:
            R.add("vsftpd", "unvalidated_assumption", "medium", "rsa_cert_file", "vsftpd.conf",
                  "No rsa_cert_file set; the distro self-signed default cert is in use.",
                  "point rsa_cert_file/rsa_private_key_file at a real certificate",
                  "openssl s_client -starttls ftp -connect HOST:21 | openssl x509 -noout -issuer")
    if not yes(v, "chroot_local_user"):
        R.add("vsftpd", "misalignment", "high", "chroot_local_user", "vsftpd.conf",
              "Local users are not chrooted.", "chroot_local_user=YES",
              "log in and `pwd`/`cd /` must stay inside the jail")
    if yes(v, "allow_writeable_chroot"):
        R.add("vsftpd", "safety_risk", "medium", "allow_writeable_chroot", "vsftpd.conf",
              "Writable chroot root weakens the jail.",
              "allow_writeable_chroot=NO; use a writable subdirectory",
              "ls -ld <user chroot root>")

    # --- log format contract with fail2ban (the headline check)
    # vsftpd defaults: xferlog_enable=YES, xferlog_std_format=NO,
    # vsftpd_log_file=/var/log/vsftpd.log. Absent keys = defaults, not off.
    std = yes(v, "xferlog_std_format")
    xfer = yes(v, "xferlog_enable", True)              # FIX: default True
    dual = yes(v, "dual_log_enable")
    proto = yes(v, "log_ftp_protocol")
    syslog = yes(v, "syslog_enable")
    native_file = v.get("vsftpd_log_file", "/var/log/vsftpd.log")
    native_active = (not syslog) and ((xfer and not std) or dual or proto)
    jl = jails.get("vsftpd")
    if jl is None:
        R.need("fail2ban", "vsftpd jail not found in `fail2ban-client status`",
               "fail2ban-client status; /etc/fail2ban/jail.local")
    else:
        paths = jl.get("logpath", "")
        if syslog:
            R.add("fail2ban->vsftpd", "contract_breach", "high", "vsftpd.conf syslog_enable=YES",
                  "vsftpd.conf",
                  "vsftpd logs to syslog; jail reads files.",
                  "syslog_enable=NO or use a journal-based jail backend",
                  "fail2ban-regex <sample> vsftpd")
        elif not native_active:
            R.add("fail2ban->vsftpd", "contract_breach", "high",
                  "xferlog_std_format / vsftpd_log_file", "vsftpd.conf",
                  "No native-format vsftpd log is written (xferlog_std_format=YES or "
                  "xferlog_enable=NO). xferlog does not record FAIL LOGIN, so the jail "
                  "can never fire (silent failure).",
                  "xferlog_enable=YES, xferlog_std_format=NO, "
                  "vsftpd_log_file=/var/log/vsftpd.log (dual_log_enable optional)",
                  "one failed login, then: fail2ban-regex /var/log/vsftpd.log vsftpd")
        elif not logpath_matches(paths, native_file):       # FIX: glob-aware
            R.add("fail2ban->vsftpd", "contract_breach", "high",
                  f"jail logpath vs vsftpd_log_file={native_file}", "fail2ban.vsftpd",
                  f"Jail reads [{paths.strip()}] but vsftpd writes {native_file}.",
                  "make logpath equal vsftpd_log_file",
                  "fail2ban-client get vsftpd logpath")
        else:
            R.ok(f"vsftpd native log {native_file} matches jail logpath")
            out = sh(["fail2ban-regex", native_file, "vsftpd"], 60) if fixture_exists(native_file) else None
            if out is not None:
                E.add("fail2ban-regex.vsftpd", out, f"fail2ban-regex {native_file} vsftpd")
    return v


def check_nginx(R, E, web_root, ftp_root):
    dump = sh(["nginx", "-T"], 60)
    if dump is None or ("configuration file" not in dump and "server" not in dump):
        R.need("nginx", "`nginx -T` unavailable/failed (run as root)", "nginx -T")
        return None
    E.add("nginx-T", dump, "nginx -T")
    t = strip_comments(dump)
    ftp_real = os.path.realpath(ftp_root)

    protos = re.findall(r"ssl_protocols\s+([^;]+);", t)
    if not protos:
        R.add("nginx-tls", "unvalidated_assumption", "medium", "ssl_protocols", "nginx-T",
              "ssl_protocols not set; TLS floor depends on nginx/OpenSSL defaults.",
              "ssl_protocols TLSv1.2 TLSv1.3;",
              "openssl s_client -tls1_1 -connect HOST:443 (must fail)")
    elif any(re.search(r"TLSv1(\.1)?(\s|$)", p) for p in protos):
        R.add("nginx-tls", "misalignment", "high", "ssl_protocols", "nginx-T",
              "TLS 1.0/1.1 enabled.", "ssl_protocols TLSv1.2 TLSv1.3;",
              "openssl s_client -tls1_1 -connect HOST:443 (must fail)")
    if not re.search(r"Strict-Transport-Security[^;]*always", t, re.I):
        R.add("nginx-tls", "misalignment", "medium",
              "add_header Strict-Transport-Security ... always", "nginx-T",
              "HSTS header absent (or missing `always`); also beware location-level "
              "add_header dropping server-level ones.",
              'add_header Strict-Transport-Security "max-age=31536000" always; '
              "(repeat in any location with its own add_header)",
              "curl -skI https://HOST/ | grep -i strict; "
              "curl -skI https://HOST/pdf/ | grep -i strict")
    if not re.search(r"return\s+30[18]\s+https://", t) and not re.search(
            r"rewrite\s+\S+\s+https://\S+\s+permanent", t):
        R.add("nginx-tls", "misalignment", "medium", "return 301 https://", "nginx-T",
              "No 80->443 redirect found (return 301/308 or rewrite ... permanent).",
              "dedicated :80 server block with return 301",
              "curl -sI http://HOST/")

    locs = blocks(t, LOC_RE)
    ftp_loc = [(m, b) for m, b in locs if re.fullmatch(r"/ftp/?", m.group(2) or "")]
    regex_locs = [m for m, _ in locs if m.group(1) in ("~", "~*")]
    if not ftp_loc:
        R.add("nginx-routing", "misalignment", "high", "location /ftp/", "nginx-T",
              "No explicit /ftp/ deny location found.",
              "location ^~ /ftp/ { deny all; }",
              "curl -skI https://HOST/ftp/x  -> 403/404")
    else:
        m, b = ftp_loc[0]
        if not re.search(r"deny\s+all|return\s+40[34]", b):
            R.add("nginx-routing", "misalignment", "high", "location /ftp/ body", "nginx-T",
                  "/ftp/ location has no deny/return 40x.", "deny all;",
                  "curl -skI https://HOST/ftp/x")
        if m.group(1) != "^~" and regex_locs:
            R.add("nginx-routing", "contract_breach", "high",
                  "location /ftp/ without ^~", "nginx-T",
                  "Regex locations exist and a plain /ftp/ prefix loses to them, so "
                  "/ftp/ may be served by a regex block.",
                  "use `location ^~ /ftp/`",
                  "curl -skI https://HOST/ftp/a.pdf (must be 403/404)")

    for m, b in locs:
        for a in re.findall(r"alias\s+(\S+);", b):
            loc = m.group(2)
            if os.path.realpath(a).startswith(ftp_real) or "ftp" in a.lower():
                R.add("nginx-routing->filesystem", "contract_breach", "high",
                      f"location {loc} alias {a}", "nginx-T",
                      "alias reaches the FTP tree; /ftp/ deny can be bypassed.",
                      "remove alias; keep FTP root out of nginx",
                      f"curl -skI https://HOST{loc}")
            if loc.endswith("/") != a.endswith("/"):
                R.add("nginx-routing", "safety_risk", "high",
                      f"location {loc} alias {a}", "nginx-T",
                      "alias/location trailing-slash mismatch enables path traversal "
                      "(off-by-slash).", "make both end with /",
                      "curl -skI --path-as-is https://HOST%s../etc/passwd" % loc)
    for r in re.findall(r"(?<![\w-])root\s+(\S+);", t):
        rr = os.path.realpath(r)
        if ftp_real == rr or ftp_real.startswith(rr.rstrip("/") + "/"):
            R.add("nginx-routing->filesystem", "contract_breach", "high",
                  f"root {r}", "nginx-T",
                  f"root {r} contains the FTP root {ftp_real}.",
                  "separate roots", "realpath on both roots")
    if re.search(r"autoindex\s+on", t):
        R.add("nginx-routing", "safety_risk", "medium", "autoindex on", "nginx-T",
              "Directory listing enabled.", "autoindex off;",
              "curl -sk https://HOST/<dir>/")

    pdf = [b for m, b in locs if re.fullmatch(r"/pdf/?", m.group(2) or "")]
    if not pdf or not re.search(r"auth_basic\s+[^o]", pdf[0]):
        R.add("nginx-routing", "misalignment", "high", "location /pdf/ auth_basic",
              "nginx-T", "/pdf/ auth not enforced.",
              "auth_basic + auth_basic_user_file",
              "curl -skI https://HOST/pdf/x.pdf -> 401")

    w = [b for m, b in locs if m.group(2) == "/warning.html"]
    if not w or "internal" not in w[0]:
        R.add("nginx-routing", "contract_breach", "low",
              "location = /warning.html internal", "nginx-T",
              "warning page not marked internal (publicly reachable).",
              "add `internal;`",
              "curl -skI https://HOST/warning.html -> 404")
    if not re.search(r"error_page\s+[\d\s]*40[13]", t):
        R.add("nginx-routing", "contract_breach", "low", "error_page 401/403", "nginx-T",
              "No error_page maps denials to the warning page.",
              "error_page 401 403 /warning.html;",
              "curl -ski https://HOST/ftp/")

    zone = re.search(r"limit_req_zone\s+\S+\s+zone=\w+:\S+\s+rate=(\d+)r/([sm])", t)
    burst = re.search(r"limit_req\s+zone=\w+(?:\s+burst=(\d+))?", t)
    facts = {
        "rate": f"{zone.group(1)}r/{zone.group(2)}" if zone else None,
        "burst": (burst.group(1) if burst and burst.group(1)
                  else "0" if burst else None),
        "status": (re.search(r"limit_req_status\s+(\d+)", t) or [None, "503"])[1],
        "level": (re.search(r"limit_req_log_level\s+(\w+)", t) or [None, "error"])[1],
        "error_logs": re.findall(r"error_log\s+(\S+)(?:\s+(\w+))?;", t),
        "limit_conn": bool(re.search(r"limit_conn\s", t)),
        "htpasswd_paths": re.findall(r"auth_basic_user_file\s+(\S+);", t) or
                          ["/etc/nginx/.htpasswd-pdf"],
    }
    if not zone:
        R.add("nginx-routing", "misalignment", "medium", "limit_req_zone", "nginx-T",
              "No request rate limit defined.", "limit_req_zone/limit_req",
              "hey/ab from a throwaway local client; expect 503")
    return facts


def check_fail2ban(R, E, nginx_facts):
    status = sh(["fail2ban-client", "status"])
    jails: Dict[str, dict] = {}
    if status is None or "Jail list" not in status:
        R.need("fail2ban", "fail2ban-client status failed (not running / not root)",
               "systemctl status fail2ban")
        return jails
    E.add("fail2ban-status", status, "fail2ban-client status")
    names = [j.strip() for j in
             re.search(r"Jail list:\s*(.*)", status).group(1).split(",") if j.strip()]
    for j in names:
        d = {}
        for k in ("logpath", "maxretry", "findtime", "bantime", "actions"):
            d[k] = sh(["fail2ban-client", "get", j, k]) or ""
        E.add(f"fail2ban-jail-{j}", json.dumps(d, indent=1),
              f"fail2ban-client get {j} ...")
        jails[j] = d
    for must in ("sshd", "nginx-http-auth", "nginx-limit-req", "vsftpd"):
        if must not in jails:
            R.add("fail2ban",
                  "misalignment",
                  "high" if must in ("sshd", "vsftpd") else "medium",
                  f"jail [{must}]", "fail2ban-status",
                  f"Jail {must} is not running.",
                  "enabled = true in jail.local, then restart",
                  f"fail2ban-client status {must}")

    jl = jails.get("nginx-limit-req")
    if jl and nginx_facts:
        errs = [p for p, _ in nginx_facts["error_logs"]]
        if errs and not any(logpath_matches(jl["logpath"], p) for p in errs):  # FIX: glob
            R.add("nginx-routing->fail2ban", "contract_breach", "high",
                  "[nginx-limit-req] logpath vs error_log",
                  "fail2ban-jail-nginx-limit-req",
                  f"Rejections are written to {errs}; jail reads {jl['logpath'].strip()}.",
                  "logpath = nginx error_log",
                  "fail2ban-regex /var/log/nginx/error.log nginx-limit-req")
        # FIX: the previous condition was unreachable (those are the only
        # values nginx accepts). The real concern is that the stock filter
        # matches [error] lines, so anything else breaks the jail.
        if nginx_facts["level"] != "error":
            R.add("nginx-routing->fail2ban", "contract_breach", "medium",
                  "limit_req_log_level", "nginx-T",
                  f"limit_req_log_level={nginx_facts['level']}; stock nginx-limit-req "
                  "filter expects `[error]` lines — verify the jail fires.",
                  "limit_req_log_level error;",
                  "fail2ban-regex /var/log/nginx/error.log nginx-limit-req")
        if nginx_facts["limit_conn"]:
            R.add("nginx-routing->fail2ban", "observability_gap", "medium",
                  "limit_conn", "nginx-T",
                  "limit_conn rejections ('limiting connections') are not matched by "
                  "the stock nginx-limit-req filter; floods get 503s but no bans.",
                  "add a custom filter or accept in writing",
                  "fail2ban-regex error.log nginx-limit-req")
        try:
            mr = int(jl["maxretry"].strip())
            ft = int(jl["findtime"].strip())
            if nginx_facts["rate"]:
                rate = int(re.match(r"\d+", nginx_facts["rate"]).group())
                per_s = rate if nginx_facts["rate"].endswith("s") else rate / 60
                if per_s * ft < mr:
                    R.add("nginx-routing->fail2ban", "contract_breach", "medium",
                          "maxretry/findtime vs limit_req rate",
                          "fail2ban-jail-nginx-limit-req",
                          f"Even a client at 2x the limit makes ~{per_s:.1f} rejects/s; "
                          f"maxretry={mr} within findtime={ft}s is unreachable.",
                          "lower maxretry or raise findtime",
                          "controlled local burst, then fail2ban-client status nginx-limit-req")
        except Exception:
            R.need("fail2ban",
                   "could not parse maxretry/findtime for nginx-limit-req",
                   "fail2ban-client get nginx-limit-req maxretry")
    return jails


def check_firewall(R, E, jails, v):
    ufw = sh(["ufw", "status", "verbose"])
    if ufw is None:
        R.need("edge-firewall", "ufw not installed/readable", "ufw status verbose")
        return
    E.add("ufw-status", ufw, "ufw status verbose")
    if "Status: active" not in ufw:
        R.add("edge-firewall", "misalignment", "critical", "ufw status", "ufw-status",
              "UFW is not active.", "ufw enable (after allowing 22)",
              "ufw status verbose")
    if not re.search(r"Default:\s*deny \(incoming\)", ufw):
        R.add("edge-firewall", "misalignment", "high", "ufw default incoming",
              "ufw-status", "Default incoming policy is not deny.",
              "ufw default deny incoming", "ufw status verbose")

    # FIX: real check that FTP control port isn't open to the internet.
    for line in ufw.splitlines():
        if re.match(r"^21(/tcp)?\s+", line.strip()) and "ALLOW" in line and "Anywhere" in line:
            R.add("vsftpd->edge-firewall", "contract_breach", "high",
                  "port 21 ALLOW from Anywhere", "ufw-status",
                  "FTP control port is open to the internet.",
                  "ufw delete allow 21/tcp; "
                  "ufw allow from ADMIN_IP to any port 21 proto tcp",
                  "ufw status verbose | grep ':21 '")

    if v:
        lo, hi = v.get("pasv_min_port"), v.get("pasv_max_port")
        if not (lo and hi):
            R.add("vsftpd->edge-firewall", "contract_breach", "medium",
                  "pasv_min_port/pasv_max_port", "vsftpd.conf",
                  "Passive range not fixed; firewall cannot be scoped.",
                  "set pasv_min_port/pasv_max_port",
                  "ss -ltnp | grep vsftpd")
        elif f"{lo}:{hi}" not in ufw and f"{lo}-{hi}" not in ufw:
            R.add("vsftpd->edge-firewall", "contract_breach", "high",
                  f"pasv range {lo}:{hi}", "ufw-status",
                  "No UFW rule for the passive range; passive transfers will fail "
                  "(or someone opened it wider).",
                  f"ufw allow from ADMIN_IP to any port {lo}:{hi} proto tcp",
                  "passive-mode FTPS transfer from admin host")
        if "pasv_address" not in v:
            R.need("vsftpd->NAT",
                   "pasv_address unknown; cannot tell whether NAT/port-forwards match",
                   "router config + /etc/vsftpd.conf")

    ipt = sh(["iptables", "-S", "INPUT"])
    if ipt is None:
        R.need("edge-firewall->fail2ban", "iptables not available",
               "iptables -S INPUT; nft list ruleset")
        return
    E.add("iptables-INPUT", ipt, "iptables -S INPUT")
    lines = [l for l in ipt.splitlines() if l.startswith("-A INPUT")]
    f2b = [i for i, l in enumerate(lines) if "f2b-" in l]
    ufwi = [i for i, l in enumerate(lines) if "ufw-" in l]

    # FIX: previously the else branch fired ok() even when there was no f2b
    # chain at all — a green line on a host with no working bans.
    if jails and not f2b:
        nft = sh(["nft", "list", "ruleset"]) or ""
        if "f2b" not in nft:
            R.add("edge-firewall->fail2ban", "contract_breach", "high",
                  "jail banaction", "iptables-INPUT",
                  "Jails are running but no f2b chain is hooked into INPUT "
                  "(iptables) or nft; bans would not block anything.",
                  "set banaction to match the active backend "
                  "(iptables-multiport or nftables)",
                  "fail2ban-client set sshd banip 203.0.113.9; iptables -S | grep f2b")
    elif f2b:
        if ufwi and min(f2b) > min(ufwi):
            R.add("edge-firewall->fail2ban", "contract_breach", "high",
                  "INPUT rule order", "iptables-INPUT",
                  "f2b jump sits after the UFW chain; ban rules are shadowed.",
                  "put f2b chains first (default iptables-multiport inserts at 1)",
                  "iptables -S INPUT | head")
        else:
            R.ok("f2b chains precede UFW chains in INPUT")

    ufwdef = read("/etc/default/ufw") or ""
    if re.search(r"IPV6\s*=\s*yes", ufwdef, re.I):
        ip6 = sh(["ip6tables", "-S", "INPUT"]) or ""
        if jails and "f2b-" not in ip6:
            R.add("edge-firewall->fail2ban", "observability_gap", "medium",
                  "IPV6=yes in /etc/default/ufw", "iptables-INPUT",
                  "IPv6 is enabled but no f2b ip6 chain found; IPv6 attackers may "
                  "be unbanned.",
                  "allowipv6 / ip6 banaction",
                  "ip6tables -S INPUT | grep f2b")


def check_filesystem(R, E, web_root, ftp_root, nginx_facts):
    if not os.path.isdir(web_root):
        R.need("filesystem", f"web root {web_root} missing", web_root)
        return
    wr, fr = os.path.realpath(web_root), os.path.realpath(ftp_root)
    if not os.path.isdir(fr):
        R.need("filesystem", f"FTP root {ftp_root} missing", ftp_root)
    if fr == wr or fr.startswith(wr + os.sep) or wr.startswith(fr + os.sep):
        R.add("filesystem", "contract_breach", "high",
              "FTP root vs web root", "filesystem",
              f"{fr} and {wr} overlap.",
              "move FTP root outside the web root", "realpath on both")

    # enumerate symlinks; os.walk does not follow symlinked dirs, so nested
    # links under a linked dir are not seen — this is intentional.
    bridges, lines = [], []
    for dp, dns, fns in os.walk(web_root):
        for n in dns + fns:
            p = os.path.join(dp, n)
            if os.path.islink(p):
                tgt = os.path.realpath(p)
                lines.append(f"{p} -> {tgt}")
                if tgt == fr or tgt.startswith(fr + os.sep):
                    bridges.append(p)
    E.add("symlinks", "\n".join(lines) or "(none)", f"os.walk({web_root})")
    for b in bridges:
        R.add("filesystem->nginx-routing", "contract_breach", "high",
              f"symlink {b}", "symlinks",
              "Symlink from web root into FTP tree.",
              "remove it", f"find {web_root} -type l -ls")
    if lines and not bridges:
        R.ok(f"{len(lines)} symlink(s) under web root, none reach FTP root")
    if not lines:
        R.ok("no symlinks under web root")

    # htpasswd perms — parse path from nginx -T, flag group-write as well as
    # world access (0o027), and note if the configured path doesn't exist.
    htp_paths = (nginx_facts or {}).get("htpasswd_paths", ["/etc/nginx/.htpasswd-pdf"])
    for htp in set(htp_paths):
        if not fixture_exists(htp):
            R.need("nginx-routing",
                   f"auth_basic_user_file {htp} does not exist",
                   f"ls -l {htp}")
            continue
        st = fixture_stat(htp)
        if st.st_mode & 0o027:                             # FIX: catch group write too
            R.add("nginx-routing", "safety_risk", "medium", htp, "filesystem",
                  f"mode {oct(st.st_mode & 0o777)} allows group write or world access",
                  "chown root:www-data; chmod 640", f"ls -l {htp}")


def check_observability(R, E):
    for name in ("nginx", "vsftpd", "fail2ban"):
        p = f"/etc/logrotate.d/{name}"
        t = read(p)
        if t is None:
            R.add("observability", "observability_gap", "medium", p, "logrotate",
                  f"No logrotate policy for {name}.", f"add {p}",
                  f"logrotate -d {p}")
            continue
        E.add(f"logrotate-{name}", t, p)
        if name == "nginx" and not re.search(r"postrotate|USR1", t):
            R.add("observability", "observability_gap", "high", f"{p} postrotate",
                  f"logrotate-{name}",
                  "nginx log not reopened after rotation; fail2ban/logging goes to "
                  "a rotated file.",
                  "postrotate: kill -USR1 $(cat /var/run/nginx.pid)",
                  f"logrotate -d {p}")
        m = re.search(r"rotate\s+(\d+)", t)
        if m and int(m.group(1)) < 7:
            R.add("observability", "observability_gap", "low",
                  f"{p} rotate {m.group(1)}", f"logrotate-{name}",
                  "Short retention may be less than your investigation window.",
                  "raise `rotate`", f"logrotate -d {p}")

    jail_files = ["/etc/fail2ban/jail.local"] + \
                 fixture_glob("/etc/fail2ban/jail.d/*.local") + \
                 ["/etc/fail2ban/jail.conf"]
    jl = "".join(read(p) or "" for p in jail_files)
    if not re.search(r"^\s*(action|banaction)\s*=.*(mw|mwl|notify|webhook|sendmail)",
                     jl, re.M | re.I):
        R.need("observability",
               "no alert path found in fail2ban actions; alerting is not provable "
               "from files (jail.conf included in read set)",
               "jail.local/jail.conf `action=`, mail/webhook config, monitoring system")


# ---------------------------------------------------------------- baseline
def assert_baseline(current: dict, baseline_path: str):
    """Compare reports by stable (layer, key) identity and severity.

    An explicitly requested baseline is fail-closed: missing, malformed, or
    unsupported baseline data is a regression-gate failure (exit 3).
    """
    if not os.path.exists(baseline_path):
        return False, [f"baseline not found: {baseline_path}"]
    try:
        with open(baseline_path, encoding="utf-8") as stream:
            base = json.load(stream)
    except Exception as e:
        return False, [f"baseline unreadable: {e}"]
    if not isinstance(base, dict) or not isinstance(base.get("findings"), list):
        return False, ["baseline invalid: expected object with findings[]"]
    if base.get("verdict") not in VERDICT_RANK:
        return False, ["baseline invalid: missing or unknown verdict"]
    if current.get("verdict") not in VERDICT_RANK:
        return False, ["current report invalid: missing or unknown verdict"]
    if not isinstance(current.get("findings"), list):
        return False, ["current report invalid: expected findings[]"]

    regressions = []
    if VERDICT_RANK[current["verdict"]] > VERDICT_RANK[base["verdict"]]:
        regressions.append(
            f"verdict regressed: {base['verdict']} -> {current['verdict']}")

    def index(report):
        result = {}
        for finding in report["findings"]:
            if not isinstance(finding, dict):
                continue
            if finding.get("type") == "insufficient_evidence":
                continue
            identity = (str(finding.get("layer", "")), str(finding.get("key", "")))
            severity = str(finding.get("severity", "unknown")).lower()
            rank = SEV_ORDER.get(severity, len(SEV_ORDER))
            result[identity] = min(rank, result.get(identity, rank))
        return result

    base_findings, current_findings = index(base), index(current)
    for identity, rank in sorted(current_findings.items()):
        previous = base_findings.get(identity)
        if previous is None:
            regressions.append(f"new finding: [{identity[0]}] {identity[1]}")
        elif rank < previous:
            regressions.append(f"severity increased: [{identity[0]}] {identity[1]}")
    for identity, rank in sorted(base_findings.items()):
        if identity not in current_findings:
            severity = next((name for name, value in SEV_ORDER.items()
                             if value == rank), "unknown")
            regressions.append(
                f"resolved since baseline: [{identity[0]}] {identity[1]} ({severity})")

    failed = any(not msg.startswith("resolved since baseline:") for msg in regressions)
    return not failed, regressions

# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Read-only StackAlign audit for ljrseals-dev")
    ap.add_argument("--web-root", default="/var/www/ljrseals-dev")
    ap.add_argument("--ftp-root", default="/srv/ljrseals-dev-ftp")
    ap.add_argument("--vsftpd-conf", default="/etc/vsftpd.conf")
    ap.add_argument("--out", default="stackalign-evidence")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--profile", choices=("baseline", "lemp", "llm"), default="baseline",
                    help="optional Python-only LEMP or LLM inference host profile")
    ap.add_argument("--assert-baseline", metavar="PATH",
                    help="fail (exit 3) if verdict regresses vs a signed report.json")
    a = ap.parse_args()

    if hasattr(os, "geteuid") and os.geteuid() != 0:
        print("WARNING: not root; many checks will report INSUFFICIENT_EVIDENCE.\n",
              file=sys.stderr)

    R, E = Report(), Evidence(a.out)
    nginx_facts = check_nginx(R, E, a.web_root, a.ftp_root)
    jails = check_fail2ban(R, E, nginx_facts)
    v = check_vsftpd(R, E, jails, a.vsftpd_conf)
    check_firewall(R, E, jails, v)
    check_filesystem(R, E, a.web_root, a.ftp_root, nginx_facts)
    check_observability(R, E)
    run_profile_checks(R, E, a.profile, a.web_root, read, sh)

    R.findings.sort(key=lambda f: SEV_ORDER[f.severity])
    with open(os.path.join(a.out, "manifest.json"), "w") as f:
        json.dump(E.items, f, indent=1)

    result = {
        "verdict": R.verdict(),
        "findings": [asdict(f) for f in R.findings],
        "insufficient_evidence": R.insufficient,
        "passed": R.passed,
        "evidence": E.items,
    }
    with open(os.path.join(a.out, "report.json"), "w") as f:
        json.dump(result, f, indent=1)

    baseline_ok, baseline_msgs = (True, [])
    if a.assert_baseline:
        baseline_ok, baseline_msgs = assert_baseline(result, a.assert_baseline)

    if a.json:
        print(json.dumps(result, indent=1))
    else:
        print(f"VERDICT: {R.verdict()}\n")
        for f in R.findings:
            print(f"[{f.severity.upper()}] {f.id} {f.layer} ({f.type})\n"
                  f"  key: {f.key}\n  evidence: {f.evidence}\n"
                  f"  {f.detail}\n  fix: {f.remediation}\n  validate: {f.validate}\n")
        for i in R.insufficient:
            print(f"[INSUFFICIENT_EVIDENCE] {i['layer']}: {i['missing']}  "
                  f"-> inspect: {i['inspect']}")
        if R.passed:
            print("\nPassed: " + "; ".join(R.passed))
        print(f"\nEvidence + sha256 manifest: {a.out}/ (report.json, manifest.json)")

    if a.assert_baseline:
        print("\n--- baseline check ---")
        for m in baseline_msgs:
            print(f"  {m}")
        print(f"  result: {'pass' if baseline_ok else 'FAIL'}")

    if not baseline_ok:
        sys.exit(3)
    sys.exit({"Aligned": 0, "Conditionally Aligned": 1, "Misaligned": 2}[R.verdict()])


if __name__ == "__main__":
    main()
