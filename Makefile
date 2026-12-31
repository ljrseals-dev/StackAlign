# Copyright (c) 2026 Lewis James Seals Jr.
# SPDX-License-Identifier: MIT
# Author: Lewis James Seals Jr.
# Repository: https://github.com/ljrseals-dev/StackAlign
SHELL := /bin/bash
SH_FILES := install.sh bin/stackalign bin/stackalign-oracle $(wildcard lib/*.sh) $(wildcard security/*.sh) $(wildcard tests/*.sh) scripts/time-tests.sh scripts/security-lint.sh scripts/honeytrap-trigger.sh scripts/desktop-trigger.sh tests/lib/timing.sh m2b/measure-php-child-rss.sh tests/vm_egress_smoke.sh $(wildcard extras/alerts/scripts/*.sh) $(wildcard extras/fcim/scripts/*.sh)

.PHONY: test test-timed lint security security-host-audit headers pqc-provenance all
all: lint headers test

# Require SPDX, copyright, author, and canonical repository link in every tracked code/config source (first 6 lines).
HDR_FILES := Makefile $(SH_FILES) scripts/validate_llm_plan.py scripts/verify_capability_evidence.py scripts/verify_pqc_provenance.py scripts/sign_pqc_attestation.py tests/test_tune_math.py tests/test_capability_evidence.py tests/test_pqc_provenance.py config/fail2ban/filter.d/stackalign-honeytrap.conf config/fail2ban/jail.d/stackalign-honeytrap.conf config/audit/stackalign-honeytrap.rules config/audit/stackalign-desktop-honeytrap.rules config/audit/plugins.d/stackalign-honeytrap.conf config/audit/plugins.d/stackalign-desktop-honeytrap.conf .github/workflows/ci.yml .github/workflows/pqc-provenance.yml .gitea/workflows/ci.yml vendor/versions.toml templates/nginx/conf.d/00-performance.conf templates/nginx/site-wordpress.conf.tmpl
headers:
	@bad=0; for f in $(HDR_FILES); do \
	  awk 'NR <= 6 { \
	    if (index($$0, "SPDX-License-Identifier: MIT")) spdx=1; \
	    if (index($$0, "Copyright (c) 2026 Lewis James Seals Jr.")) copyright=1; \
	    if (index($$0, "Author: Lewis James Seals Jr.")) author=1; \
	    if (index($$0, "Repository: https://github.com/ljrseals-dev/StackAlign")) repository=1; \
	  } END { exit !(spdx && copyright && author && repository) }' "$$f" \
	    || { echo "missing SPDX/Author header: $$f"; bad=1; }; \
	done; [ $$bad -eq 0 ] && echo "headers: ok ($(words $(HDR_FILES)) files)"

# Runs every suite, keeps going after a failure, fails at the end if any failed.
test:
	@fail=0; \
	for t in tests/test_*.sh; do \
	  echo "=== $$t"; bash "$$t" || { echo "SUITE FAILED: $$t"; fail=1; }; \
	done; \
	echo "=== tests/test_tune_math.py (PROVISIONAL tuner)"; \
	python3 -I tests/test_tune_math.py || { echo "SUITE FAILED: tests/test_tune_math.py"; fail=1; }; \
	echo "=== tests/test_capability_evidence.py"; \
	python3 -I tests/test_capability_evidence.py || { echo "SUITE FAILED: tests/test_capability_evidence.py"; fail=1; }; \
	echo "=== tests/test_pqc_provenance.py"; \
	python3 -I tests/test_pqc_provenance.py || { echo "SUITE FAILED: tests/test_pqc_provenance.py"; fail=1; }; \
	if [ $$fail -ne 0 ]; then echo "RESULT: FAIL"; exit 1; else echo "RESULT: all suites passed"; fi

# Additive timing entry point; the canonical test target above is unchanged.
test-timed:
	@bash ./scripts/time-tests.sh

# Static repository checks only; never performs host remediation.
security:
	@bash ./scripts/security-lint.sh

# Explicit opt-in to read-only audits of the current host. No apply mode exists.
security-host-audit:
	@bash ./security/audit-firewall.sh
	@bash ./security/validate-ssh.sh
	@bash ./security/audit-auditd.sh

# bash -n always; ShellCheck is mandatory in CI and optional for local installs.
lint: security
	@for f in $(SH_FILES); do bash -n "$$f" || exit 1; done; echo "bash -n: ok ($(words $(SH_FILES)) files)"
	@if command -v shellcheck >/dev/null 2>&1; then \
	  shellcheck -x -s bash -S warning $(SH_FILES) && echo "shellcheck: ok"; \
	else echo "shellcheck: NOT INSTALLED, skipped"; fi

# Offline PQC inventory contract check and signed-provenance adversarial suite.
pqc-provenance:
	@python3 -I scripts/verify_pqc_provenance.py --inventory-only
	@python3 -I tests/test_pqc_provenance.py -v
