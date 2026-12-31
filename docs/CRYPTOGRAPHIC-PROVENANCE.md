# Cryptographic Provenance Verification

**Work order:** STACKALIGN-GOVERNMENT-ACCEPTANCE-COMPLETION-002  
**Provider:** OpenSSL command-line Ed25519 verification, local/offline only  
**Status:** Verification implementation candidate; no production trust anchors are provisioned.

## Security model

A SHA-256 digest establishes that bytes match a digest. It does not establish who published those bytes, whether the publisher was authorized, or whether a claim is true. Authenticity requires a valid digital signature under a trusted key, plus signer identity/role authorization and trust-anchor governance.

The verifier supports Ed25519 only. It invokes the local OpenSSL executable with argument arrays (no shell), bounded execution time, and temporary payload/signature files. It performs no network access, key generation, key import, or host modification. If OpenSSL is unavailable, evidence is missing, or no unique trust anchor matches, the result is not green.

A future provider transition must be explicit: add a separately reviewed algorithm/provider implementation, version and pin its dependency, add positive/negative interoperability fixtures, document cryptographic policy approval, and retain verification of historical attestations. Never silently reinterpret an algorithm identifier or downgrade to an unsigned/hash-only path.

## Attestation format

An attestation JSON object has schema version 1 and these fields:

- `attestation_id`, `signer_id`, `key_id`, `algorithm: "Ed25519"`, and authorized `role`;
- RFC 3339 timezone-aware `issued_at` and `expires_at`;
- `source`: repository in owner/name form and full immutable commit SHA;
- `build`: repository, full immutable commit SHA, workflow path under `.github/workflows/`, and positive Actions run ID;
- `artifact`: repository-relative canonical path and lowercase SHA-256;
- `signature`: base64 Ed25519 signature over the canonical JSON serialization of all fields except `signature`.

Canonical serialization is UTF-8 JSON with sorted keys, compact separators, and no ASCII escaping. The exact canonicalization and field validation are implemented in `scripts/verify_pqc_provenance.py`. The public-key identifier is SHA-256 over the DER SubjectPublicKeyInfo output by OpenSSL.

## Explicit signing operation

`scripts/sign_pqc_attestation.py` signs a prepared unsigned attestation with an operator-supplied Ed25519 private key. It requires the key file to be outside the repository, regular, and owner-readable only (0600 or stricter). It derives the public-key fingerprint and requires an exact match with the attestation `key_id`. It writes a new output file with exclusive-create semantics and refuses to overwrite an existing attestation.

The command never generates, imports, rotates, or stores a key. It does not claim that the signer is trusted; the independent verifier must still match the signer/key/role to the governed trust-anchor set and check revocation and time validity. The signing key must be provisioned and protected by the responsible organization. Encrypted-key/HSM integration is not implemented in this provider.

Example (the unsigned input and private key are supplied by the release process; the key remains outside the repository):

```bash
python3 -I scripts/sign_pqc_attestation.py \
  --root . \
  --input /secure/release/attestation-unsigned.json \
  --private-key /secure/keys/release-ed25519.pem \
  --output evidence/pqc/attestations/release.json
```

A successful signing command means only that the local private key produced a signature over the prepared payload. It does not mean the trust anchor is authorized or the artifact is government-approved.

## Trust anchors, rotation, and revocation

`evidence/pqc/trust-anchors.json` contains an allow-list of public keys, signer identities, authorized roles, and validity intervals. `evidence/pqc/revocations.json` is a separate revocation list. Rotation is performed by a reviewed update that adds the new authorized public key, validates it independently, and retires/revokes the old key according to the governing policy. A revoked key is rejected at and after its effective revocation timestamp.

The repository currently has **zero trust anchors**. This is intentional. Trust anchors must be enrolled and published out of band by an independent authority under dual control, with identity proofing, custody, approval records, rotation, backup, and revocation procedures. A trust-anchor JSON file is policy data; a self-asserted file inside the same repository is not by itself proof of independent governance. No government root or signature is fabricated here.

## Fail-closed results

- `VERIFIED`: signature, signer, role, anchor validity, revocation, timestamp, source/build pinning, and artifact digest all pass.
- `INSUFFICIENT_EVIDENCE`: no attestation or no unique configured trust anchor, or the local provider needed for verification is unavailable.
- `FAILED`: malformed or contradictory evidence, invalid signature, revoked/unauthorized signer, expired/not-yet-valid attestation, unsafe path, or digest mismatch.

Inventory-only validation prints `AUTHENTICITY: INSUFFICIENT_EVIDENCE`; it does not claim a signed provenance result. CLI verification can use `--now` to fix the evaluation time and reproduce the same report. The report records the exact commits, workflow run, artifact digest, and individual checks.

Example (after an independently governed anchor and real signed attestation have been provisioned):

```bash
python3 -I scripts/verify_pqc_provenance.py \
  --root . \
  --attestation evidence/pqc/attestations/release.json \
  --trust-anchors evidence/pqc/trust-anchors.json \
  --revocations evidence/pqc/revocations.json \
  --now 2026-12-30T20:00:00Z \
  --report evidence/pqc/verification-results/release.json
```

Exit codes: 0 = verified; 3 = insufficient evidence; 2 = failed verification or invalid inventory. A successful signature does not prove a build is reproducible, a source is truthful, a cryptographic module is FIPS validated, or a system is government-authorized.
