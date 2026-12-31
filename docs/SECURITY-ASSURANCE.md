# StackAlign Security Assurance Boundaries

**Work order:** STACKALIGN-GOVERNMENT-ACCEPTANCE-COMPLETION-002

## Claims and evidence

Security assurance is limited to the exact code revision, workflow run, platform, fixtures, and test outcomes recorded. A successful unit test or GitHub Actions run does not prove absence of vulnerabilities or formal acceptance.

| Claim | Required evidence | Current boundary |
|---|---|---|
| Artifact integrity | SHA-256 over safely opened regular file | Implemented in PQC verifier; digest is not authenticity |
| Publisher authenticity | Valid signature under independently governed trusted key | Ed25519 verification implemented; no production trust anchors or attestations |
| Signer authorization | Explicit signer identity and role allow-list | Implemented; production identity enrollment not configured |
| Revocation | Independently maintained revocation record and effective time | Implemented; operational publication process not configured |
| Time validity | Timezone-aware issued/expiry values and explicit verification clock | Implemented; no trusted timestamp authority integration |
| Source/build provenance | Full immutable source and build commit IDs plus workflow/run ID | Schema and checks implemented; no build attestation generated here |
| Reproducible report | Fixed verification time and canonical JSON report | Supported by `--now`; byte-for-byte CI fixture evidence remains to be recorded |
| Offline operation | No network APIs or URL fetch in verifier | Implementation uses local filesystem and OpenSSL only |
| Host safety | No automatic cryptographic migration or host mutation | Migration remains read-only/planning-only |
| Backup/recovery safety | Existing backup code untouched and regression suite green | Must be confirmed on exact final PR head |

## Threats addressed by tests

The test suite covers valid offline Ed25519 verification, forged signatures, signer mismatch, revoked keys, expired attestations, trust-anchor substitution, artifact tampering, path traversal, symlink artifacts, duplicate JSON keys, and Windows-style absolute paths. It also exercises metadata validation and missing trust anchors.

The CI matrix is intended to run the same fixtures on Ubuntu and Enterprise Linux 9/10 family containers. CI execution on a platform is not equivalent to a physical host deployment test. ARM64 is separately qualified.

## Operational constraints

- No telemetry, network fetches, silent downgrade, automatic key replacement, or unapproved host changes.
- No private keys or secrets are collected by inventory.
- Trust-anchor and revocation updates require independent governance and review.
- A missing signature or trust root cannot produce a green verification status.
- Existing backup/recovery behavior is protected; this work does not modify its implementation.
- Any future deploy/apply workflow requires a separate explicit authorization design and work order.

## Outstanding independent review

An independent reviewer must examine canonicalization, OpenSSL provider behavior across supported versions, key enrollment/rotation/revocation governance, time-source assumptions, filesystem race resistance, report handling, CI coverage, and backup/recovery regression evidence. This document is not that review and does not claim the review has occurred.
