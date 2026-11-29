# StackAlign Harness — ljrseals-dev

Read-only host auditor and full audit-loop document set for the ljrseals-dev stack
(nginx + vsftpd + fail2ban + UFW + filesystem separation).

This package is the **static half** of the StackAlign loop. It produces machine-readable
findings from configuration, then converts them into defensible narratives under a
ten-layer framework. It does **not** perform dynamic testing (Layer 8) or grant
authority (Layer 10).

## Contents

```
scripts/
  stackalign_audit.py          # v2 read-only auditor (produces report.json)
prompts/
  stackalign_critic.prompt     # Master prompt that turns report.json into narrative
docs/
  01-contract-sheet.md         # Populated Contract Sheet (Layers 1–7)
  02-arbiter-rules.md          # Arbiter dispute-resolution rules
  03-remediation-ledger.md     # Cycle 1 Remediation Ledger (F-01 … F-07)
  04-re-audit-sheet.md         # Cycle 1 → Cycle 2 fill-in-the-blanks sheet
  05-finding-register.md       # Cycle 2 Finding Register template
  layers/
    layer-09-provenance.md     # Layer 9 — Provenance of the Secure Stack
    layer-10-authority.md      # Layer 10 — Authority
  templates/
    (reserved for future cycle templates)
```

## Quick start (on the host you administer)

```bash
# 1. Static audit (must run as root for full evidence)
sudo python3 scripts/stackalign_audit.py --out evidence-cycle-1

# 2. Critic pass — feed evidence-cycle-1/report.json to the prompt in
#    prompts/stackalign_critic.prompt (human or model)

# 3. CI gate (once a baseline has been reviewed and signed)
sudo python3 scripts/stackalign_audit.py \
  --assert-baseline evidence-baseline/report.json
```

Exit codes:

| Code | Meaning |
|------|---------|
| 0    | Aligned |
| 1    | Conditionally Aligned |
| 2    | Misaligned |
| 3    | Regression against baseline (`--assert-baseline`) |

## Regression gate and verdict rules

The arbiter contract in `docs/02-arbiter-rules.md §11` is authoritative:

- Any open Critical finding → **Misaligned** (exit 2).
- With no Critical, any open High, Medium, Low, or insufficient-evidence item → **Conditionally Aligned** (exit 1).
- **Aligned** requires no open findings or evidence gaps (exit 0).
- An explicitly supplied but missing, malformed, or unsupported baseline fails closed (exit 3).
- Baseline findings are matched by stable `(layer, key)` identity, not sequential F-IDs; a new finding, severity increase, or worsened verdict is a regression.

The wrapper is available as `python3 harness.py --assert-baseline evidence-baseline/report.json`.
It runs the unchanged read-only auditor, validates its report, and writes
`regression.json` when a baseline is supplied.

## C++ status

The native C++17 target is a foundation, not a parity implementation. Its host-check
translation units are not yet validated against the Python auditor and must not be
used as an equivalent replacement. The Python auditor remains the canonical
Layers 1–7 implementation. C++ compilation is checked separately in CI; that does
not establish behavioral parity or runtime safety.

## Boundaries (read before trusting any verdict)

- **"Verified" means the config claims to enforce a control.** It does not mean
  the control was observed at runtime. Layer 8 (dynamic testing) is a separate
  protocol and is **not** implemented by the script.
- **[INSUFFICIENT_EVIDENCE] is a gap, not a pass.** A missing check is the
  absence of a measurement, not evidence of correctness.
- **Evidence is hashed (sha256) but the binary that produced it is not
  provenance-verified.** If nginx is not the distro package, `nginx -T` is
  provenance-tier-3, not tier-2. Layer 9 is partial.
- **This script audits configuration.** It cannot and does not audit the human
  layer (who reads alerts, who accepts risk). Layer 10 is not a script.

## Document set order (the closed loop)

1. Master Prompt (`prompts/stackalign_critic.prompt`)
2. Critic narrative (produced from `report.json`)
3. Contract Sheet (`docs/01-contract-sheet.md`)
4. Arbiter Rules (`docs/02-arbiter-rules.md`)
5. Remediation Ledger (`docs/03-remediation-ledger.md`)
6. Re-Audit Sheet (`docs/04-re-audit-sheet.md`)
7. Finding Register (`docs/05-finding-register.md`)
8. Layer 9 — Provenance (`docs/layers/layer-09-provenance.md`)
9. Layer 10 — Authority (`docs/layers/layer-10-authority.md`)

## Status vocabulary (fixed)

- **Verified** — evidence inspected and matches
- **Suspect** — evidence suggests mismatch
- **Unverified** — artifact not yet inspected
- **Open question** — ambiguous, needs owner decision

Nothing else is accepted in the sheets.

## Important honesty note

The example findings F-01 … F-07 in the Contract Sheet and Ledger were derived
from a demonstration configuration dictionary. They illustrate what the harness
catches; they are **not** findings against any real host you administer.
The first real cycle starts when you run the auditor on a live host and fill
Section A of the Re-Audit Sheet with actual artifact references.

## License

Provided as-is for operational use on systems you own or are authorized to audit.
No warranty. Do not run against systems you do not administer.

## LEMP and LLM profiles

The optional Python-only profiles add configuration-file checks without changing
the C++ check modules. Run them with:

```sh
python3 scripts/stackalign_audit.py --profile lemp --out evidence-lemp
python3 scripts/stackalign_audit.py --profile llm --out evidence-llm
```

Fixture layout, capture/review commands, and the explicit evidence boundaries
are documented in [docs/LEMP-LLM-PROFILES.md](docs/LEMP-LLM-PROFILES.md).
