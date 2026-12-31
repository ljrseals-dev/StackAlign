# Post-Quantum Cryptography Government Acceptance Strategy

**Work order:** STACKALIGN-PQC-GOVERNMENT-ACCEPTANCE-001  
**Status:** Proposal and inventory tooling; not a federal authorization or compliance determination  
**Baseline:** main at b5bf0703b36c44004041253b04fe5a472b5c9fca

## Executive objective

Give public-sector owners, integrators, and assessors a defensible way to discover cryptographic dependencies, prioritize migration, prove provenance, and report residual risk without claiming that an algorithm has been practically broken or that StackAlign is an accredited cryptographic product.

StackAlign is an experimental Enterprise Linux administration and audit project. This work adds read-only inventory and evidence tooling only. It does not change TLS, SSH, PKI, kernel, firewall, application, backup, or host cryptographic configuration.

## Policy baseline and source hierarchy

1. The December 30, 2026 US Government follow-up joint statement is the current accelerated-priority input for this work. It identifies DSA, deprecated Diffie-Hellman groups (including IKE groups 22, 23, 24), elliptic-curve pairing-based cryptography, and prime-field elliptic curves other than P-384/P-521 (examples include P-256 and Ed25519) for accelerated PQC migration. It says DSA, deprecated DH groups, and pairing-based cryptography are the most vulnerable and should be mitigated immediately.
2. NIST IR 8547 (final, October 2026) remains the baseline transition publication. Its general schedule deprecates quantum-vulnerable public-key algorithms after 2030 and disallows them under NIST standards/guidelines after 2035, while high-value/high-impact federal systems have earlier deadlines under the referenced executive and OMB directives.
3. National Security Systems must follow applicable NSA/CNSA guidance, not infer that commercial NIST transition guidance alone is sufficient.
4. Contract clauses, agency policy, system categorization, sector rules, and later application-specific guidance may impose earlier or additional requirements. The inventory must record the controlling authority for each deployment.

Official references:
- NIST, USG Follow-Up Joint Statement on Post Quantum Cryptography, 2026-12-30: https://www.nist.gov/news-events/news/2026/12/usg-follow-joint-statement-post-quantum-cryptography
- NIST IR 8547 final: https://csrc.nist.gov/pubs/ir/8547/final
- NSA CNSA Suite: https://www.nsa.gov/Resources/CNSA-Suite/
- NIST FIPS 203 (ML-KEM): https://csrc.nist.gov/pubs/fips/203/final
- NIST FIPS 204 (ML-DSA): https://csrc.nist.gov/pubs/fips/204/final
- NIST FIPS 205 (SLH-DSA): https://csrc.nist.gov/pubs/fips/205/final

The source register intentionally starts in REFERENCE_ONLY state. No official PDF or web response has been represented as a locally captured, hashed source artifact. A source becomes CONTENT_HASHED only after the exact bytes are acquired, stored in the evidence package, hashed, and independently checked.

## Technical interpretation and guardrails

- The government statement is migration and mitigation guidance; it is not evidence that an internet-wide practical break has occurred.
- Do not describe P-256, Ed25519, X25519, secp256k1, BN254, or BLS12-381 as already cracked.
- Ed25519 is explicitly named in the statement. X25519 and secp256k1 require implementation- and use-specific mapping to the authoritative curve guidance; do not silently treat them as separately named examples.
- Pairing-based systems such as BN254 and BLS12-381 require protocol-specific analysis. ML-KEM/ML-DSA are not drop-in replacements for pairing-based zero-knowledge proof systems.
- RSA is also quantum-vulnerable public-key cryptography. Do not label RSA-2048 quantum-safe. NIST IR 8547 includes RSA in its transition schedule.
- AES-256 and SHA-256 are not broken by Shor's algorithm in the same manner as RSA/ECC. Quantum search/collision considerations still require security-category and use-specific analysis; do not claim blanket immunity.
- Do not use raw key sizes as a substitute for NIST security categories, approved parameter sets, protocol context, or agency-specific policy.

## Intervention workstreams

### A. Establish an authoritative cryptographic inventory

Discover algorithms at rest and in transit, including:
- TLS libraries, cipher suites, certificate keys, signing keys, and key exchange;
- SSH host/user keys and KEX configuration;
- IPsec/IKE groups and VPN appliances;
- code signing, package signing, boot/firmware signing, HSMs, smart cards, and PKI;
- databases, backups, message queues, service meshes, APIs, identity providers, and secrets managers;
- application-level cryptography, blockchain clients, rollups, proof systems, wallets, and smart contracts where in scope.

Record algorithm, parameter/curve/group, purpose, protocol, provider/library and exact version, key owner, asset owner, data sensitivity/retention, exposure, dependency path, replacement constraints, source evidence, and last observed date. Discovery is read-only. Never export private keys or secrets.

### B. Prioritize by risk, not a blanket shutdown

Priority 0: DSA, deprecated DH groups identified by the joint statement, and pairing-based cryptography protecting sensitive/high-value systems. Mitigate exposure immediately with approved configuration changes, compensating controls, segmentation, or layered protection under the system owner's change process.

Priority 1: P-256 and Ed25519 in sensitive systems and exposed trust infrastructure. Plan accelerated transition according to the applicable NIST/NSA/agency profile. Identify certificate, identity, protocol, and device dependencies before changing production.

Priority 2: other quantum-vulnerable public-key cryptography, including RSA and other elliptic-curve/DH uses, according to the controlling standard and system risk. Include harvest-now-decrypt-later exposure and data confidentiality lifetime.

Priority 3: symmetric and hash primitives. Evaluate security category, key/digest size, protocol construction, and migration needs. Do not equate "not immediately listed" with "permanently safe."

### C. Map replacements without inventing interoperability

- Key establishment: evaluate FIPS 203 ML-KEM and approved hybrid protocol profiles. Select parameters and protocol modes under current NIST/NSA/application guidance.
- Signatures: evaluate FIPS 204 ML-DSA and FIPS 205 SLH-DSA, plus approved stateful hash-based signatures only where their operational constraints are acceptable.
- NSS: apply CNSA 2.0 and applicable NSA profiles.
- Pairing-based ZK/proof systems: require protocol redesign or independently reviewed PQ-resistant proof constructions. No automatic algorithm substitution.
- Preserve crypto-agility: explicit algorithm identifiers, versioned policy, downgrade resistance, migration telemetry, dual-stack transition where approved, and rollback plans that do not silently re-enable disallowed algorithms.

### D. Evidence and provenance

Every claim must be tied to:
- immutable repository commit or external artifact digest;
- source authority, title, publication date, canonical URL, retrieval time;
- exact file path and SHA-256 for locally captured artifacts;
- inventory observation date, scanner/tool version, scope, and limitations;
- CI run ID and exact commit for automated verification;
- named test environment and operator authorization for host verification;
- reviewer identity and decision record.

SHA-256 content hashes prove byte identity, not source authenticity or truth. A hash-only record is not a digital signature. Government acceptance requires an independently governed trust-root/signature process, validated cryptographic modules where required, key custody, timestamping, revocation, and assessor review. This PR does not claim to implement those missing controls.

## Government acceptance pathway

1. **Sponsor and scope:** identify the agency/system owner, authorizing official, system security officer, privacy/data owner, acquisition lead, and cryptographic engineering lead. Define whether the system is NSS, FISMA federal, contractor-operated, critical infrastructure, or commercial.
2. **Authority mapping:** create a control/requirement crosswalk to the exact applicable NIST, NSA/CNSA, OMB, EO, agency, contract, and sector requirements. Have agency counsel/compliance staff confirm applicability.
3. **Pilot:** run read-only discovery on a representative non-production environment. No automatic remediation or key export.
4. **Risk acceptance:** deliver prioritized findings, long-lived data exposure, dependency maps, compensating controls, owners, deadlines, cost, and exceptions.
5. **Migration design:** approve target algorithms, protocol profiles, crypto module/FIPS validation requirements, hybrid interoperability, identity/certificate lifecycle, rollback, and supply-chain updates.
6. **Independent assessment:** third-party review of inventory completeness, provenance, code, threat model, cryptographic implementation, and migration tests.
7. **Operational acceptance:** run witnessed test cases, interoperability, performance, failover, downgrade, key rotation, revocation, recovery, and incident exercises.
8. **Authorization:** agency AO/Authorizing Official and designated authorities make the authorization decision. StackAlign can provide evidence; it cannot grant ATO, FIPS validation, FedRAMP authorization, or CNSA approval.

## Acceptance gates

- G0 — source claims are traceable; no unsupported deadlines or break claims.
- G1 — inventory is complete for the declared scope, with explicit unknowns.
- G2 — every finding has an owner, severity rationale, source references, and target date or documented exception.
- G3 — migration design uses approved algorithms/profiles and has interoperability and rollback evidence.
- G4 — independent assessment findings are closed or formally accepted by the responsible authority.
- G5 — witnessed operational evidence exists for the exact deployed build and environment.
- G6 — authorization is issued by the competent government authority.

No gate is passed by documentation alone. No HOST_VERIFIED, CI_VERIFIED, FIPS_VALIDATED, ATO, or CNSA_APPROVED status may be inferred from a source citation or a green GitHub check.

## StackAlign implementation boundary

This PR adds:
- a structured algorithm/dependency inventory;
- a government source register;
- a strict standard-library validator for inventory and provenance metadata;
- adversarial tests and a Makefile test entry;
- this acceptance and intervention strategy.

It does not:
- scan or alter live cryptographic configurations;
- migrate TLS/SSH/PKI or application keys;
- generate, import, or rotate keys;
- claim FIPS validation or government authorization;
- establish cryptographic signatures for source documents;
- alter StackAlign's existing backup, recovery, TLS, or host administration behavior.

**Delivery state:** WRITTEN — implementation and CI verification must be evaluated on the PR head. Real-host discovery and government acceptance are NOT RUN.
