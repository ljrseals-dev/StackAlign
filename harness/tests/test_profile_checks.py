import unittest

from profile_checks import run_profile_checks


class Report:
    def __init__(self):
        self.findings = []
        self.insufficient = []
        self.passed = []

    def add(self, layer, type_, severity, key, evidence, detail, fix, validate):
        self.findings.append((layer, type_, severity, key, evidence, detail))

    def need(self, layer, missing, inspect):
        self.insufficient.append((layer, missing, inspect))

    def ok(self, message):
        self.passed.append(message)


class Evidence:
    def __init__(self):
        self.items = {}

    def add(self, label, content, source):
        self.items[label] = {"content": content, "source": source}
        return content


class TestLempProfile(unittest.TestCase):
    def setUp(self):
        self.report = Report()
        self.evidence = Evidence()
        self.files = {
            "/etc/php.ini": "expose_php = Off\ndisplay_errors = Off\nopen_basedir = /var/www:/tmp\n",
            "/etc/php-fpm.d/www.conf": "[www]\nlisten.owner = nginx\nlisten.group = nginx\nlisten.mode = 0660\n",
            "/etc/my.cnf": "[mysqld]\nbind-address=127.0.0.1\nlocal_infile=0\n",
        }
        self.nginx = """http {
          limit_req_zone $binary_remote_addr zone=app:10m rate=10r/s;
          server {
            listen 443 ssl;
            ssl_protocols TLSv1.2 TLSv1.3;
            add_header Strict-Transport-Security "max-age=31536000" always;
            add_header X-Content-Type-Options nosniff always;
            add_header X-Frame-Options DENY always;
            add_header Referrer-Policy strict-origin-when-cross-origin always;
            location ~ \\.php$ { fastcgi_pass unix:/run/php-fpm/www.sock; }
            location /api/ { limit_req zone=app; }
          }
        }"""

    def read_file(self, path):
        return self.files.get(path)

    def command(self, argv):
        return self.nginx if argv[:2] == ["nginx", "-T"] else ""

    def test_good_config_still_records_account_inventory_gap(self):
        run_profile_checks(self.report, self.evidence, "lemp", read_fn=self.read_file, sh_fn=self.command)
        self.assertEqual(self.report.findings, [])
        self.assertTrue(any("anonymous database-account inventory" in x[1] for x in self.report.insufficient))
        self.assertIn("profile-nginx-T", self.evidence.items)

    def test_missing_files_are_gaps_not_passes(self):
        run_profile_checks(self.report, self.evidence, "lemp", read_fn=lambda _p: None, sh_fn=lambda _a: None)
        self.assertTrue(any("/etc/php.ini" in x[1] for x in self.report.insufficient))
        self.assertTrue(any("nginx -T" in x[1] for x in self.report.insufficient))


    def test_socket_mode_mismatch_is_high(self):
        self.files["/etc/php-fpm.d/www.conf"] = self.files["/etc/php-fpm.d/www.conf"].replace("0660", "0666")
        run_profile_checks(self.report, self.evidence, "lemp", read_fn=self.read_file, sh_fn=self.command)
        self.assertTrue(any(x[3] == "php-fpm-listen.mode" and x[2] == "high"
                            for x in self.report.findings))

    def test_php_display_errors_enabled_is_high(self):
        self.files["/etc/php.ini"] = self.files["/etc/php.ini"].replace("display_errors = Off", "display_errors = On")
        run_profile_checks(self.report, self.evidence, "lemp", read_fn=self.read_file, sh_fn=self.command)
        self.assertTrue(any(x[3] == "php-display_errors" and x[2] == "high"
                            for x in self.report.findings))

    def test_local_infile_enabled_is_a_finding(self):
        self.files["/etc/my.cnf"] = "[mysqld]\nbind-address=127.0.0.1\nlocal_infile=1\n"
        run_profile_checks(self.report, self.evidence, "lemp", read_fn=self.read_file, sh_fn=self.command)
        self.assertTrue(any(x[3] == "mariadb-local-infile" for x in self.report.findings))

    def test_public_database_bind_is_finding(self):
        self.files["/etc/my.cnf"] = "[mysqld]\nbind-address=0.0.0.0\nlocal_infile=0\n"
        run_profile_checks(self.report, self.evidence, "lemp", read_fn=self.read_file, sh_fn=self.command)
        self.assertTrue(any(x[3] == "mariadb-bind-address" for x in self.report.findings))


class TestLlmProfile(unittest.TestCase):
    def setUp(self):
        self.report = Report()
        self.evidence = Evidence()
        self.files = {
            "/etc/systemd/system/ollama.service": """[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
Environment="OLLAMA_MODELS=/var/lib/ollama/models"
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
""",
            "/etc/logrotate.d/ollama": "/var/log/ollama/*.log {\n daily\n rotate 7\n}\n",
        }
        self.nginx = """server {
 auth_basic "Operators";
 proxy_pass http://127.0.0.1:11434;
}"""
        self.ufw = "Status: active\n443/tcp ALLOW IN Anywhere\n"

    def read_file(self, path):
        return self.files.get(path)

    def command(self, argv):
        if argv[:2] == ["nginx", "-T"]:
            return self.nginx
        if argv[:2] == ["ufw", "status"]:
            return self.ufw
        return ""

    def test_local_service_auth_proxy_and_logrotate(self):
        run_profile_checks(self.report, self.evidence, "llm", read_fn=self.read_file, sh_fn=self.command)
        self.assertFalse(any(x[2] == "critical" for x in self.report.findings))
        self.assertTrue(any("GPU/driver runtime" in x[1] for x in self.report.insufficient))
        self.assertTrue(any("loopback" in x for x in self.report.passed))


    def test_missing_service_and_firewall_evidence_are_gaps(self):
        run_profile_checks(self.report, self.evidence, "llm", read_fn=lambda _p: None, sh_fn=lambda _a: None)
        self.assertTrue(any(x[0] == "llm-systemd" for x in self.report.insufficient))
        self.assertTrue(any(x[0] == "llm-firewall" for x in self.report.insufficient))

    def test_unit_without_hardening_is_a_finding(self):
        self.files["/etc/systemd/system/ollama.service"] = '[Service]\nEnvironment="OLLAMA_HOST=127.0.0.1:11434"\nEnvironment="OLLAMA_MODELS=/var/lib/ollama/models"\n'
        run_profile_checks(self.report, self.evidence, "llm", read_fn=self.read_file, sh_fn=self.command)
        self.assertTrue(any(x[3] == "systemd-hardening" and x[2] == "medium"
                            for x in self.report.findings))

    def test_model_storage_under_web_root_is_a_finding(self):
        self.files["/etc/systemd/system/ollama.service"] = self.files["/etc/systemd/system/ollama.service"].replace("/var/lib/ollama/models", "/var/www/models")
        run_profile_checks(self.report, self.evidence, "llm", read_fn=self.read_file, sh_fn=self.command)
        self.assertTrue(any(x[3] == "model-data-under-web-root" and x[2] == "high"
                            for x in self.report.findings))

    def test_proxy_without_authentication_is_a_finding(self):
        self.nginx = "server { location /api/ { proxy_pass http://127.0.0.1:11434; } }"
        run_profile_checks(self.report, self.evidence, "llm", read_fn=self.read_file, sh_fn=self.command)
        self.assertTrue(any(x[3] == "inference-proxy-auth" and x[2] == "high"
                            for x in self.report.findings))

    def test_public_model_api_allow_rule_is_critical(self):
        self.ufw += "11434/tcp ALLOW IN Anywhere\n"
        run_profile_checks(self.report, self.evidence, "llm", read_fn=self.read_file, sh_fn=self.command)
        self.assertTrue(any(x[3] == "model-api-port-open" and x[2] == "critical"
                            for x in self.report.findings))


if __name__ == "__main__":
    unittest.main()
