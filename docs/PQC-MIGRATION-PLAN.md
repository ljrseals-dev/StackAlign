# PQC Migration Plan and Algorithm Applicability

**Work order:** STACKALIGN-GOVERNMENT-ACCEPTANCE-COMPLETION-002  
**Mode:** Discovery and planning only. No production migration or host mutation is implemented.

## Policy interpretation

Map an algorithm to the actual use, parameter set, protocol, system classification, and governing source. Do not turn an example or migration priority into a blanket prohibition. NIST IR 8547 provides a general NIST transition schedule; high-value/high-impact federal systems can have earlier dates under applicable directives. NSA CNSA 2.0 is a separate NSS policy regime. Agency, contract, sector, and product profiles may impose additional requirements.

## Inventory mapping

| Algorithm / family | Use | Policy mapping and migration treatment |
|---|---|---|
| RSA | Signatures, key transport, key establishment | Quantum-vulnerable public-key family. NIST IR 8547 transition schedule applies to covered standardized uses; prioritize by data lifetime, system impact, and controlling policy. |
| DSA | Digital signatures | Legacy quantum-vulnerable signature family. The 2026-12-30 USG follow-up statement calls for immediate mitigation; confirm exact scope and agency applicability. |
| Finite-field Diffie-Hellman | Key establishment | Quantum-vulnerable. Distinguish group/parameter strength and protocol; the USG follow-up specifically identifies deprecated IKE groups 22/23/24 for immediate mitigation. Do not label every DH group identically. |
| P-256 / prime-field ECC | Signatures and ECDH | Quantum-vulnerable. P-256 is specifically identified in the 2026-12-30 USG statement for accelerated PQC migration; map each use to NIST IR 8547 and applicable agency profile. |
| Other prime-field curves | Signatures / key establishment | Assess the exact curve and role against the cited statement and standards. Do not extrapolate a named example into a complete list of prohibited curves. |
| Ed25519 | Signatures | Explicitly identified in the 2026-12-30 USG statement for accelerated migration. Treat as classical public-key signature cryptography, not PQC. |
| X25519 | Key agreement | Quantum-vulnerable elliptic-curve key agreement. Map the exact implementation and protocol to applicable NIST/NSA guidance; do not claim the joint statement names X25519 unless it does. |
| Pairing-based cryptography | Pairing signatures, ZK proofs, application protocols | The USG statement prioritizes elliptic-curve pairing-based cryptography. Identify protocol semantics and dependencies; replacement is protocol-specific. ML-KEM is not a drop-in replacement for pairing-based proof systems. |
| ML-KEM (FIPS 203) | Key encapsulation / key establishment | NIST-standardized PQC mechanism. Select parameter set and protocol integration under current profiles. It is not a digital-signature scheme. |
| ML-DSA (FIPS 204) | Digital signatures | NIST-standardized PQC signature scheme. Assess certificate, firmware, package, identity, and protocol interoperability. |
| SLH-DSA (FIPS 205) | Digital signatures | NIST-standardized stateless hash-based signature scheme. Assess size, performance, and protocol constraints. |

Symmetric cryptography and hash functions require separate security-strength analysis; do not imply that Shor's algorithm affects them in the same way as RSA or ECC.

## Migration workflow

1. **Discover read-only:** collect algorithm, parameter, role, protocol, library/provider and version, key/certificate metadata (never private keys), asset owner, data sensitivity and retention, external exposure, and evidence source.
2. **Map dependencies:** connect applications, endpoints, certificates, HSMs, firmware, package signing, backups, identity, network appliances, vendors, and protocols.
3. **Classify risk:** consider harvest-now-decrypt-later exposure, confidentiality lifetime, system criticality, public exposure, replacement lead time, and the actual governing policy.
4. **Prioritize:** immediately escalate uses explicitly called out for immediate mitigation; prioritize high-value/high-impact and long-lived sensitive data; keep policy-specific exceptions visible.
5. **Assess compatibility:** evaluate approved parameter sets, hybrid modes, certificate and protocol support, hardware, performance, interoperability, and downgrade protections.
6. **Plan rollback:** require an owner-approved rollback design that does not silently re-enable disallowed algorithms or erase evidence. No automatic key replacement.
7. **Authorize deployment:** require a separate, explicit change-control workflow, scope, operator approval, backup/recovery plan, and system-owner authorization. No such migration workflow is enabled by this work order.
8. **Verify after migration:** repeat discovery, test negotiated algorithms and certificate chains, verify no fallback/downgrade, record exact build/configuration and test evidence, and update residual risk.

## Platform qualification

The existing StackAlign priority remains Bash/DNF-first on AlmaLinux 9/10 and Rocky Linux 9/10. The provenance verifier uses Python 3 and a local OpenSSL executable; it makes no network calls. OS-agnostic behavior is intended where practical, but platform claims require CI evidence. ARM64 remains separately qualified and is not inferred from x86_64 CI.
