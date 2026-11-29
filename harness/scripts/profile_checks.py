#!/usr/bin/env python3
"""Python-only supplemental profiles for LEMP and LLM inference hosts.

All reads are configuration/file evidence or explicitly allowlisted read-only
inspection commands. This module never probes runtime endpoints, changes host
state, contacts a network service, or attempts remediation.
"""
from __future__ import annotations

import re
from typing import Optional



def _directive(text: str, key: str) -> Optional[str]:
    pattern = re.compile(r"^\s*" + re.escape(key) + r"\s*=\s*(.*?)\s*(?:[;#].*)?$", re.I)
    for line in text.splitlines():
        match = pattern.match(line)
        if match:
            return match.group(1).strip().strip('"').strip("'")
    return None


def _nginx_dump(report, evidence, sh_fn):
    output = sh_fn(["nginx", "-T"])
    if output is None or not output.strip():
        report.need("profile-nginx", "nginx -T configuration evidence is unavailable",
                    "run nginx -T with authorized read-only privileges and retain stderr/stdout")
        return None
    evidence.add("profile-nginx-T", output, "nginx -T")
    if "[error:" in output.lower():
        report.need("profile-nginx", "nginx -T returned an inspection error",
                    "inspect Nginx command availability and configuration read permissions")
        return None
    return output


def _lemp(report, evidence, read_fn, sh_fn):
    nginx = _nginx_dump(report, evidence, sh_fn)
    if nginx is not None:
        tls = re.findall(r"(?im)^\s*ssl_protocols\s+([^;]+);", nginx)
        if not tls:
            report.need("lemp-nginx", "ssl_protocols directive not evidenced",
                        "inspect the effective Nginx TLS server configuration")
        elif re.search(r"\bTLSv?1(?:\.0|\.1)?\b", " ".join(tls), re.I):
            report.add("lemp-nginx", "misalignment", "high", "nginx-legacy-tls",
                       "profile-nginx-T.txt", "TLS 1.0 or TLS 1.1 is enabled in effective configuration",
                       "restrict TLS to TLS 1.2 and TLS 1.3", "review nginx -T after a separately approved change")
        else:
            report.ok("LEMP Nginx TLS protocol directives exclude legacy TLS")

        headers = {
            "hsts": r"(?im)^\s*add_header\s+Strict-Transport-Security\b",
            "nosniff": r"(?im)^\s*add_header\s+X-Content-Type-Options\s+nosniff\b",
            "frame-options": r"(?im)^\s*add_header\s+X-Frame-Options\b",
            "referrer-policy": r"(?im)^\s*add_header\s+Referrer-Policy\b",
        }
        for key, pattern in headers.items():
            if not re.search(pattern, nginx):
                report.add("lemp-nginx", "misalignment", "medium", "nginx-header-" + key,
                           "profile-nginx-T.txt", "expected response security header is not evidenced",
                           "review the site's applicable response-header policy",
                           "inspect the effective Nginx configuration and response policy")

        if not re.search(r"(?im)^\s*location\s+(?:~\s*)?[^{}]*\{\s*(?:[^{}]|\{[^{}]*\})*?fastcgi_pass\s+", nginx):
            report.need("lemp-nginx", "PHP-FPM FastCGI route not established by effective Nginx evidence",
                        "inspect the effective PHP location and upstream socket")
        if "limit_req_zone" not in nginx or not re.search(r"(?im)^\s*limit_req\s+", nginx):
            report.add("lemp-nginx", "misalignment", "medium", "nginx-rate-limits",
                       "profile-nginx-T.txt", "both a rate-limit zone and an applied limit are not evidenced",
                       "define an appropriate limit_req_zone and apply limit_req to intended routes",
                       "review effective Nginx configuration; no traffic test is performed")

    php_ini = read_fn("/etc/php.ini")
    php_pool = read_fn("/etc/php-fpm.d/www.conf")
    if php_ini is None:
        report.need("lemp-php", "/etc/php.ini is unreadable or absent",
                    "inspect PHP configuration file permissions and path")
    else:
        evidence.add("lemp-php-ini", php_ini, "/etc/php.ini")
        expose = _directive(php_ini, "expose_php")
        display = _directive(php_ini, "display_errors")
        basedir = _directive(php_ini, "open_basedir")
        for key, value in (("expose_php", expose), ("display_errors", display)):
            if value is None:
                report.need("lemp-php", key + " is not explicitly configured",
                            "inspect the effective php.ini and pool overrides")
            elif value.lower() not in ("off", "0", "false"):
                report.add("lemp-php", "misalignment", "high", "php-" + key,
                           "lemp-php-ini.txt", key + " is enabled",
                           "set " + key + " = Off in the effective PHP configuration",
                           "inspect effective PHP configuration; do not expose phpinfo")
        if not basedir:
            report.add("lemp-php", "misalignment", "medium", "php-open-basedir",
                       "lemp-php-ini.txt", "open_basedir is not explicitly configured",
                       "define a reviewed per-site open_basedir policy",
                       "inspect effective PHP configuration and application path requirements")
    if php_pool is None:
        report.need("lemp-php-fpm", "/etc/php-fpm.d/www.conf is unreadable or absent",
                    "inspect PHP-FPM pool configuration and permissions")
    else:
        evidence.add("lemp-php-fpm-pool", php_pool, "/etc/php-fpm.d/www.conf")
        expected = {"listen.mode": "0660", "listen.owner": "nginx", "listen.group": "nginx"}
        for key, want in expected.items():
            got = _directive(php_pool, key)
            if got is None:
                report.need("lemp-php-fpm", key + " is not evidenced",
                            "inspect the active PHP-FPM pool and socket ownership policy")
            elif got.lower() != want.lower():
                report.add("lemp-php-fpm", "misalignment", "high", "php-fpm-" + key,
                           "lemp-php-fpm-pool.txt", key + " is " + got + "; expected " + want,
                           "align PHP-FPM socket owner/group/mode with the Nginx worker",
                           "inspect pool configuration and socket metadata on an authorized host")

    db_paths = ("/etc/my.cnf", "/etc/my.cnf.d/server.cnf", "/etc/my.cnf.d/stackalign.cnf")
    db_parts = []
    for path in db_paths:
        content = read_fn(path)
        if content is not None:
            evidence.add("lemp-db-" + path.rsplit("/", 1)[-1], content, path)
            db_parts.append(content)
    if not db_parts:
        report.need("lemp-mariadb", "MySQL/MariaDB server configuration is unreadable or absent",
                    "inspect the active server option files without exposing credentials")
    else:
        db_text = "\n".join(db_parts)
        bind = re.findall(r"(?im)^\s*bind[-_]address\s*=\s*([^#;\s]+)", db_text)
        if not bind:
            report.need("lemp-mariadb", "bind-address is not explicitly evidenced",
                        "inspect effective MySQL/MariaDB server options")
        elif any(v not in ("127.0.0.1", "::1", "localhost") for v in bind):
            report.add("lemp-mariadb", "misalignment", "high", "mariadb-bind-address",
                       "lemp-db-configuration", "a server bind-address is not loopback-only",
                       "bind database TCP only to an approved loopback address",
                       "inspect effective server options and listeners separately")
        local_infile = re.findall(r"(?im)^\s*local[-_]infile\s*=\s*(\S+)", db_text)
        if not local_infile:
            report.need("lemp-mariadb", "local_infile policy is not explicit in configuration evidence",
                        "inspect effective MySQL/MariaDB server options")
        elif any(v.lower() not in ("0", "off", "false") for v in local_infile):
            report.add("lemp-mariadb", "misalignment", "medium", "mariadb-local-infile",
                       "lemp-db-configuration", "local_infile is enabled",
                       "disable local_infile unless a documented workload requires it",
                       "inspect effective server options")
    # Anonymous accounts are rows in the database privilege tables, not a
    # property that can be proved absent from my.cnf option files.
    report.need("lemp-mariadb", "anonymous database-account inventory is not provable from configuration files",
                "perform a separately authorized read-only account inventory; do not infer account absence from my.cnf")


def _llm(report, evidence, web_root, read_fn, sh_fn):
    unit_paths = (
        "/etc/systemd/system/ollama.service",
        "/usr/lib/systemd/system/ollama.service",
        "/etc/systemd/system/vllm.service",
        "/etc/systemd/system/llama-server.service",
    )
    unit = None
    unit_path = None
    for path in unit_paths:
        candidate = read_fn(path)
        if candidate is not None:
            unit, unit_path = candidate, path
            break
    if unit is None:
        report.need("llm-systemd", "no Ollama/vLLM/llama.cpp systemd unit file is readable",
                    "inspect the actual inference service unit path and permissions")
    else:
        evidence.add("llm-systemd-unit", unit, unit_path)
        if re.search(r"(?i)(?:OLLAMA_HOST\s*=\s*[\"']?(?:0\.0\.0\.0|\*):|--host(?:=|\s+)(?:0\.0\.0\.0|\*))", unit):
            report.add("llm-service", "misalignment", "critical", "inference-listener-public-bind",
                       "llm-systemd-unit.txt", "service configuration explicitly binds the inference API to a wildcard address",
                       "bind the inference API to loopback and expose it only through the reviewed reverse proxy",
                       "inspect service configuration; no runtime socket probe is performed")
        elif re.search(r"(?i)(?:OLLAMA_HOST\s*=\s*[\"']?127\.0\.0\.1(?::\d+)?|--host(?:=|\s+)127\.0\.0\.1)", unit):
            report.ok("LLM service configuration explicitly binds to IPv4 loopback")
        else:
            report.need("llm-service", "localhost-only inference bind is not explicit in the unit file",
                        "inspect the service's actual environment and command-line configuration")

        hardening = {
            "NoNewPrivileges": r"(?im)^\s*NoNewPrivileges\s*=\s*true\s*$",
            "PrivateTmp": r"(?im)^\s*PrivateTmp\s*=\s*true\s*$",
            "ProtectSystem": r"(?im)^\s*ProtectSystem\s*=\s*(?:strict|full)\s*$",
            "ProtectHome": r"(?im)^\s*ProtectHome\s*=\s*true\s*$",
        }
        missing = [name for name, pattern in hardening.items() if not re.search(pattern, unit)]
        if missing:
            report.add("llm-systemd", "misalignment", "medium", "systemd-hardening",
                       "llm-systemd-unit.txt", "unit does not evidence: " + ", ".join(missing),
                       "review systemd sandboxing and filesystem access for the inference service",
                       "validate unit semantics with systemd-analyze on an authorized host")

        model_paths = re.findall(r"(?im)^\s*Environment\s*=\s*[\"']?(?:OLLAMA_MODELS|MODEL_DIR)=([^\"'\s]+)", unit)
        model_paths += re.findall(r"(?im)^\s*ExecStart=.*?--model-dir(?:=|\s+)(/[^\s\"']+)", unit)
        if not model_paths and "ollama" in unit_path:
            model_paths = ["/var/lib/ollama"]
        if not model_paths:
            report.need("llm-storage", "model/data directory is not explicit in the unit evidence",
                        "inspect the service's configured model storage path")
        else:
            for path in model_paths:
                normalized = path.rstrip("/")
                if normalized == web_root.rstrip("/") or normalized.startswith(web_root.rstrip("/") + "/") or \
                   normalized == "/var/www" or normalized.startswith("/var/www/"):
                    report.add("llm-storage", "misalignment", "high", "model-data-under-web-root",
                               "llm-systemd-unit.txt", "model/data path is inside a configured web root",
                               "move model/data storage to a private non-web directory",
                               "review canonical paths and symlink resolution on an authorized host")
                else:
                    report.ok("LLM model/data path is configured outside the common web root")

    nginx = _nginx_dump(report, evidence, sh_fn)
    if nginx is not None:
        if "proxy_pass" not in nginx:
            report.need("llm-proxy", "Nginx reverse-proxy upstream for the inference service is not evidenced",
                        "inspect effective Nginx proxy configuration")
        if not re.search(r"(?im)^\s*(?:auth_basic|auth_request)\b", nginx):
            report.add("llm-proxy", "misalignment", "high", "inference-proxy-auth",
                       "profile-nginx-T.txt", "reverse proxy authentication directive is not evidenced",
                       "place the inference route behind an approved server-side authentication gate",
                       "inspect effective Nginx configuration; no request is sent")
        else:
            report.ok("Nginx configuration contains a server-side authentication directive")

    ufw = sh_fn(["ufw", "status", "numbered"])
    if ufw is None or not ufw.strip():
        report.need("llm-firewall", "UFW status evidence is unavailable",
                    "inspect firewall policy using the host's supported read-only firewall interface")
    else:
        evidence.add("llm-ufw-status", ufw, "ufw status numbered")
        exposed = []
        for line in ufw.splitlines():
            if re.search(r"\b(?:11434|8000|8080|5000)\b", line) and re.search(r"\bALLOW\b", line, re.I) and \
               not re.search(r"\b(?:127\.0\.0\.1|::1)\b", line):
                exposed.append(line.strip())
        if exposed:
            report.add("llm-firewall", "misalignment", "critical", "model-api-port-open",
                       "llm-ufw-status.txt", "UFW output contains an allow rule for a common model API port: " + "; ".join(exposed),
                       "remove public ingress to the model API; retain only the authenticated reverse proxy path",
                       "review firewall rules; no packet or service probe is performed")
        else:
            report.ok("UFW output contains no allow rule for the checked model API ports")

    logrotate = None
    logrotate_path = None
    for path in ("/etc/logrotate.d/ollama", "/etc/logrotate.d/vllm", "/etc/logrotate.d/llama-server"):
        candidate = read_fn(path)
        if candidate is not None:
            logrotate, logrotate_path = candidate, path
            break
    if logrotate is None:
        report.need("llm-observability", "inference-service logrotate policy is unreadable or absent",
                    "inspect the service's log destination and matching logrotate policy")
    else:
        evidence.add("llm-logrotate", logrotate, logrotate_path)
        if not re.search(r"(?im)^\s*(?:rotate|daily|weekly|size)\b", logrotate):
            report.need("llm-observability", "logrotate file has no recognizable rotation/retention directive",
                        "review the service logrotate policy")
        else:
            report.ok("LLM logrotate configuration contains a rotation/retention directive")

    report.need("llm-gpu", "GPU/driver runtime state is not audited; only explicitly supplied configuration-file evidence is in scope",
                "perform a separate approved inventory of driver packages and device configuration; no hardware probe is run")


def run_profile_checks(report, evidence, profile: str, web_root: str = "/var/www/ljrseals-dev", read_fn=None, sh_fn=None):
    if profile == "lemp":
        _lemp(report, evidence, read_fn, sh_fn)
    elif profile == "llm":
        _llm(report, evidence, web_root, read_fn, sh_fn)
    elif profile != "baseline":
        raise ValueError("unknown audit profile: " + profile)
