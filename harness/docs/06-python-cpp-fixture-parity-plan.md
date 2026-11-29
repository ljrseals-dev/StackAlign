# StackAlign Python/C++ Fixture-Parity Test Plan

**Status:** Plan only — no fixture suite is implemented by this document.  
**Scope:** Static Layers 1–7 report parity between `scripts/stackalign_audit.py` (the canonical implementation) and the experimental C++17 auditor.  
**Promotion rule:** The C++ auditor MUST NOT replace, supersede, or be described as equivalent to Python until every required gate in this plan passes in CI.

## 1. Purpose and non-goals

The suite will establish whether both implementations, given the same controlled host-state fixture, produce equivalent normalized findings, evidence gaps, passed checks, and verdicts.

This is behavioral parity, not merely successful compilation. It does not prove runtime enforcement on a real host, production suitability, binary provenance, or the correctness of a contract that neither implementation checks.

Explicitly out of scope:
- Layer 8 dynamic testing and active network/service probing.
- Layer 10 authority, risk acceptance, ownership decisions, and human response.
- Layer 9 provenance attestation beyond fields already emitted by the static auditor; provenance remains partial.
- Treating example findings F-01…F-07 in the contract sheet as findings against a real host.

## 2. Source of truth and normative inputs

The following repository artifacts define the expected contract:
- `docs/01-contract-sheet.md` — Layers 1–7 promises, enforcement, evidence, failure modes, acceptance criteria, and adjacent-layer contracts.
- `docs/02-arbiter-rules.md` — verdict and dispute-resolution rules, especially §11.
- `scripts/stackalign_audit.py` — current canonical executable behavior and report schema.
- `harness.py` — report validation and baseline comparison behavior.
- `PORT_STATUS.md` — known limitations of the experimental C++ implementation.

If implementation behavior conflicts with a normative contract, record a contract defect or implementation defect explicitly. Do not silently redefine expected results to make the two implementations agree.

Verdict contract:
1. Any evidenced open Critical finding → **Misaligned**.
2. With no Critical, any open High/Medium/Low finding or insufficient-evidence item → **Conditionally Aligned**.
3. **Aligned** only when there are no open findings and no evidence gaps.
4. A missing, unreadable, malformed, or unsupported explicitly requested baseline fails closed (baseline/regression exit 3).
5. Finding identity is stable `(layer, key)`; sequential display IDs such as `F-01` are not identity.

## 3. Fixture architecture

### 3.1 One fixture corpus, two runners

Store immutable fixture inputs and expected normalized outputs under a dedicated tree, proposed:

```text
tests/fixtures/parity/
  manifest.json
  schema/
    fixture.schema.json
    normalized-report.schema.json
  layer-01-firewall/
  layer-02-nginx-tls/
  layer-03-nginx-routing/
  layer-04-fail2ban/
  layer-05-vsftpd/
  layer-06-filesystem/
  layer-07-observability/
  cross-layer/
  malformed/
  baselines/
```

Each fixture directory contains:
- `input/`: synthetic config files, command-output snapshots, directory metadata, symlink/mount descriptions, and log samples. No live host paths or secrets.
- `expected.json`: contract-derived expected normalized result.
- `case.json`: stable fixture ID, layer(s), purpose, expected exit/verdict, evidence requirements, and whether the case is a positive, negative, boundary, or malformed-input test.

The same fixture bytes and metadata must be passed to both runners. A fixture must never be rewritten or adapted separately for C++ in a way that changes its meaning.

### 3.2 Hermetic execution

The harness must inject fixture roots and command snapshots through explicit test seams. Tests must not read the developer machine's `/etc`, execute real service commands, require root, contact a network, mutate firewall rules, or depend on installed nginx/Fail2Ban/vsftpd services.

Production defaults remain unchanged. Test seams must be explicit, narrow, and documented. If the current C++ CLI cannot accept deterministic fixture inputs, that is a prerequisite implementation gap, not a reason to skip the test.

### 3.3 Fixture manifest

The manifest records:
- schema version;
- fixture ID and relative path;
- contract layer(s) and acceptance criterion;
- fixture input SHA-256 values;
- expected verdict and expected finding identities;
- runner compatibility/version;
- known unsupported dimensions;
- expected evidence-gap state.

The runner verifies fixture hashes before execution. A mismatch is a test failure.

## 4. Normalized parity contract

Compare semantic content, not incidental formatting.

For each implementation, normalize to:
- `verdict`;
- findings keyed by `(layer, key)`;
- each finding's `type`, `severity`, `detail`, `remediation`, and `validate`;
- evidence references and evidence availability/status;
- insufficient-evidence records keyed by layer and missing item;
- passed-check identities;
- report schema/version where defined;
- exit code.

Display IDs (`F-01`, etc.), timestamps, absolute temporary paths, JSON key order, whitespace, and host-specific evidence hashes are excluded from direct equality. They remain separately validated for uniqueness, determinism where applicable, and integrity.

Rules:
- Duplicate `(layer, key)` identities are a hard failure until the contract defines a legitimate multiplicity model.
- Unknown verdicts, malformed reports, missing required fields, invalid severities, and invalid status vocabulary are failures.
- Do not drop unknown findings or evidence gaps during normalization.
- A missing check is not equivalent to a passing check.
- A finding that one implementation omits is a parity failure even if the overall verdict happens to match.

## 5. Required fixture matrix

Every acceptance criterion in the contract sheet must map to at least one fixture. The initial minimum matrix is below; it is a floor, not a substitute for criterion-by-criterion traceability.

### Layer 1 — edge firewall

- Default inbound deny, approved service allow rules, and source-scoped rules.
- Unapproved public port and broad source range.
- IPv4/IPv6 policy divergence.
- FTP passive range aligned and mismatched with vsftpd.
- Fail2Ban chain absent, present, shadowed, and effective-order cases.
- Missing/unavailable firewall evidence must create an evidence gap, never a pass.

### Layer 2 — nginx TLS termination

- Explicit TLS 1.2/1.3 policy and insecure protocol inclusion.
- Missing protocol declaration/default-dependent configuration.
- Port-80 redirect present, absent, or overridden by another server block.
- Certificate metadata valid, expired, wrong hostname, or unavailable.
- HSTS present with safe scope, unsafe scope, absent, or impossible to assess because hostname inventory is incomplete.
- Include ordering and conflicting directives must be represented; regex-only text matches are not sufficient proof of effective nginx behavior.

### Layer 3 — nginx routing/application boundary

- `/ftp/` explicit denial, absent denial, and URI/location precedence variants.
- `/pdf/` authentication enabled/disabled and password-file path/metadata variants.
- Warning/error route internal-only versus externally reachable configuration.
- Rate-limit directives and log level variants, including the expected Fail2Ban event format.
- Alias/root and alternate location cases that can bypass a superficial deny rule.
- Layer 3 denial must not be reported Verified if Layer 6 separation is Suspect or Unverified.

### Layer 4 — Fail2Ban

- Required jail active/inactive/missing.
- Correct and incorrect filter, backend, logpath, maxretry, findtime, bantime, and banaction.
- Representative nginx and vsftpd log lines that match and do not match the configured filter.
- Glob logpaths and path normalization.
- Missing command output, malformed status output, and unavailable regex tool.
- A static fixture can establish configuration consistency only; it cannot claim a controlled live ban succeeded.

### Layer 5 — vsftpd

- Anonymous access disabled/enabled/defaulted.
- TLS enabled/disabled; local login and data TLS enforcement.
- Deprecated/insecure protocol toggles.
- Local-user chroot and writable-chroot variants.
- Native log mode, xferlog mode, syslog mode, log-file path, and Fail2Ban logpath alignment.
- Passive port range present, absent, malformed, and mismatched with Layer 1.
- Owner decision: FTP required versus not required must remain an explicit open question unless supplied as fixture input.

### Layer 6 — filesystem separation/path resolution

- Separate roots with no cross-root symlinks.
- Symlink from web root into FTP root; dangling link; nested link; path traversal/normalization boundary.
- nginx alias/root targets into FTP storage.
- Bind-mount/path bridge represented in fixture metadata.
- Sensitive password-file ownership and mode boundaries, including group-write.
- Missing root, unreadable metadata, or incomplete symlink inventory must remain Unverified/insufficient evidence.
- A string-level path comparison is not equivalent to canonical path resolution.

### Layer 7 — observability/retention/human response

- Log generation and logrotate/journald retention evidence present, absent, and malformed.
- Rotation configuration that preserves or breaks the configured reader path.
- Alert rule and destination evidence present/absent.
- Synthetic delivery record present/absent.
- Named ownership and response-window evidence present/absent.
- The static auditor must not infer successful alert delivery or human response from the existence of a config file alone.

### Cross-layer cases

- 3→4: nginx event format and level align/mismatch with jail filter.
- 4→1: ban action maps to effective firewall chain; static-only evidence remains explicitly unverified for live enforcement.
- 4→5: vsftpd log producer and jail consumer agree/disagree.
- 5→1: passive port range and source scope agree/disagree.
- 5→6 and 6→3: filesystem roots, symlinks, mounts, aliases, and denial dependencies.
- 7→all: log retention and alert evidence do not get promoted to runtime delivery claims.
- Multiple simultaneous findings across layers; stable identities must survive reordering and unrelated finding insertion.

## 6. Verdict and baseline adversarial fixtures

Required verdict fixtures:
- Critical finding, with and without other findings → Misaligned.
- High-only, Medium-only, Low-only → Conditionally Aligned.
- No findings and no evidence gaps → Aligned.
- No findings but one or more evidence gaps → Conditionally Aligned.
- Resolved/non-open findings according to the arbiter's lifecycle contract.
- Unknown severity/status/verdict → reject malformed report; never silently downgrade.

Required baseline fixtures:
- Valid baseline with no regression.
- New finding.
- Severity increase.
- Worsened overall verdict.
- Finding display IDs reordered while `(layer, key)` remains stable.
- Resolved finding does not become a regression solely because its old display ID disappeared.
- Duplicate stable identity.
- Missing baseline file, unreadable baseline, malformed JSON, wrong top-level type, missing findings array, missing/unknown verdict, unsupported schema/version.
- Empty or truncated current report.
- Baseline path and report path containing spaces and non-ASCII characters.

Both Python and C++ must agree on the regression classification and exit semantics. Baseline failure must fail closed.

## 7. Determinism and robustness

For every fixture:
- Run each implementation at least twice from clean temporary directories.
- Compare normalized outputs from repeated runs.
- Confirm stable finding identities and verdict.
- Confirm no writes outside the designated temporary evidence/output directory.
- Confirm no subprocess/network access occurs in hermetic fixture mode.
- Test malformed, truncated, oversized, and adversarially nested input within documented resource limits.
- Verify JSON escaping for quotes, backslashes, control characters, Unicode, and embedded newlines.
- Verify paths with spaces, glob metacharacters, symlinks, and missing targets.
- Verify timeout enforcement for any subprocess helper. A timeout parameter that is ignored is a hard safety defect; do not expose such a helper as a general command runner.

Evidence timestamps and machine-specific hashes may vary; normalized semantics may not.

## 8. Nginx parser and effective-configuration gate

The current C++ port status identifies regex-based nginx parsing as a known limitation. The parity suite must include:
- nested blocks;
- comments and quoted strings;
- braces and semicolons inside quoted values;
- include expansion and ordering;
- server/location inheritance;
- exact, prefix, regex, and `^~` location precedence;
- duplicate/conflicting directives;
- malformed/unbalanced syntax;
- equivalent effective configurations with different whitespace/comments.

A regex-only implementation cannot pass the effective-configuration gate merely by matching simple fixtures. Either implement a parser/semantic model sufficient for the contract, or explicitly defer those checks and keep C++ non-promotable. No unsupported behavior may be reported as Verified.

## 9. Layer 1–7 evidence-gap closure workstream

Fixture parity does not itself close real-world evidence gaps. Track contract coverage separately with a traceability table:

| Layer | Contract acceptance criterion | Python check | C++ check | Fixture IDs | Evidence class | State |
|---|---|---|---|---|---|---|
| 1 | Each Layer 1 acceptance item | map exact function/field | map exact function/field | assigned during implementation | static / dynamic-required | open |
| 2 | Each Layer 2 acceptance item | map exact function/field | map exact function/field | assigned during implementation | static / dynamic-required | open |
| 3 | Each Layer 3 acceptance item | map exact function/field | map exact function/field | assigned during implementation | static / dynamic-required | open |
| 4 | Each Layer 4 acceptance item | map exact function/field | map exact function/field | assigned during implementation | static / dynamic-required | open |
| 5 | Each Layer 5 acceptance item | map exact function/field | map exact function/field | assigned during implementation | static / dynamic-required | open |
| 6 | Each Layer 6 acceptance item | map exact function/field | map exact function/field | assigned during implementation | static / dynamic-required | open |
| 7 | Each Layer 7 acceptance item | map exact function/field | map exact function/field | assigned during implementation | static / dynamic-required | open |

A criterion is closed only when:
1. its required evidence source is defined;
2. the Python check is mapped and tested, or explicitly marked not statically verifiable;
3. the C++ check is mapped and tested, or explicitly marked unsupported (which blocks parity promotion for that criterion);
4. expected missing-evidence behavior is tested;
5. the evidence class is correctly labeled static versus dynamic-required;
6. the contract owner has resolved any open question that changes expected behavior.

### Known gaps to register before implementation

Based on the current contract and port status, the following are known risks or likely unimplemented dimensions and must be verified against source before assigning closure:
- Full nginx effective configuration semantics, include ordering, inheritance, and location precedence.
- Effective IPv4/IPv6 firewall policy and rule ordering.
- Live listener inventory and controlled packet-filter ban enforcement.
- Actual TLS handshake, certificate hostname/expiry, and HTTP redirect behavior.
- Authenticated/unauthenticated response behavior for protected routes.
- Actual Fail2Ban filter matches against representative runtime logs and controlled ban behavior.
- Negotiated FTP passive port and actual encrypted data-channel behavior.
- Complete realpath, symlink, bind-mount, and alternate-path bridge inventory.
- Log rotation continuity, alert delivery, named recipient, and response timing.
- Owner decision on whether FTP is required and complete hostname inventory for HSTS scope.

These are not silently waived by a matching Python/C++ report. If a criterion requires runtime evidence, both static auditors must report it as a gap and Layer 8 must collect the separate evidence.

## 10. CI design and promotion gates

CI must run on every pull request and on the protected main branch:
1. Schema-validate the manifest and every fixture.
2. Run Python unit tests and the Python fixture runner.
3. Build the C++17 target with warnings enabled.
4. Run C++ fixture runner against the exact same fixture corpus.
5. Normalize both reports and compare each fixture.
6. Run determinism repetitions.
7. Run malformed-input and baseline adversarial suites.
8. Publish per-fixture diffs as CI artifacts; fail on any unexplained mismatch.
9. Verify that all fixture IDs in the manifest were executed by both implementations.

Promotion is blocked if any of the following is true:
- A required fixture is skipped, xfailed, or unsupported without an approved explicit exclusion.
- Any normalized semantic difference remains.
- Any Layer 1–7 acceptance criterion has no traceable fixture or documented evidence-gap behavior.
- C++ reports Verified where Python reports insufficient evidence, or vice versa.
- The C++ implementation cannot safely and deterministically consume the shared fixture format.
- Nginx effective-configuration cases remain handled by a known-inadequate regex-only parser.
- The shell timeout remains unenforced.
- Baseline behavior, verdict semantics, or JSON parsing differ.
- CI is red, missing, or not run.

### Required release record

The promotion PR must record:
- Python commit and C++ commit tested;
- fixture manifest version and SHA-256;
- CI workflow/run IDs and status;
- total fixtures, passed fixtures, failed fixtures, skipped fixtures;
- per-layer coverage counts;
- exact list of exclusions and rationale (must not conceal unsupported contract criteria);
- known residual limitations;
- explicit statement that Layer 8 and Layer 10 are outside the parity claim.

No merge or promotion based only on compilation or a small happy-path sample.

## 11. Implementation sequence

1. Inventory the Python and C++ report schemas and each Layer 1–7 check; produce criterion-to-function traceability.
2. Add test-only fixture injection seams to both implementations without changing production defaults.
3. Define and validate fixture and normalized-report schemas.
4. Implement Python fixture runner and expected-result checks first; Python is the reference behavior, subject to the normative contract.
5. Implement C++ fixture runner over the same input representation.
6. Add the initial positive/negative/boundary matrix layer by layer.
7. Add cross-layer dependency and verdict/baseline adversarial cases.
8. Replace or constrain regex-only nginx parsing; enforce subprocess timeouts.
9. Wire both runners and normalization/diff reporting into CI.
10. Close or explicitly classify every Layer 1–7 evidence gap; obtain owner decisions where needed.
11. Publish parity report and keep PR #3 non-promotable until every gate passes.

## 12. Acceptance checklist

- [ ] Every Layer 1–7 contract acceptance criterion has a traceability row.
- [ ] One shared immutable fixture corpus is used by both runners.
- [ ] Fixture and normalized-report schemas are validated.
- [ ] All required positive, negative, missing-evidence, malformed, and boundary fixtures execute in both languages.
- [ ] Findings match by stable `(layer, key)` identity and all semantic fields match.
- [ ] Verdict and exit-code behavior match the arbiter contract.
- [ ] Baseline failure and regression behavior match and fail closed.
- [ ] Determinism and read-only/hermetic constraints pass.
- [ ] Nginx parser semantic cases pass or C++ promotion remains blocked.
- [ ] Timeout enforcement is tested.
- [ ] CI is green with no skipped required fixtures.
- [ ] Residual evidence gaps and Layer 8/10 boundaries are stated honestly.
- [ ] Promotion decision is recorded separately from this plan.

**Current disposition:** C++ auditor promotion is **BLOCKED**. This plan does not claim fixtures have been created, tests have run, evidence gaps have been closed, or parity has been achieved.
