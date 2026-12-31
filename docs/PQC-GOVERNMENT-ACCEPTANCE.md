# PQC Government Acceptance Strategy — Historical Foundation

This document records the initial proposal delivered by PR #125. Its metadata-only validator did not implement cryptographic signatures.

The follow-up implementation and current acceptance boundaries are documented in:
- [Government acceptance evidence](GOVERNMENT-ACCEPTANCE.md)
- [PQC migration plan](PQC-MIGRATION-PLAN.md)
- [Cryptographic provenance verification](CRYPTOGRAPHIC-PROVENANCE.md)
- [Security assurance boundaries](SECURITY-ASSURANCE.md)
- Machine-readable matrix: `evidence/pqc/acceptance-matrix.json`

Do not treat this historical document as the current implementation specification. The current verifier uses Ed25519 via local OpenSSL, and the trust-anchor set is intentionally empty until independent governance provisions real keys. No signed attestations or government certification records are fabricated.
