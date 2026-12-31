# StackAlign Government Acceptance Evidence

**Work order:** STACKALIGN-GOVERNMENT-ACCEPTANCE-COMPLETION-002  
**Engineering status:** Implementation candidate; CI and independent review pending  
**Certification status:** NOT GOVERNMENT-CERTIFIED

## Purpose and boundaries

This document defines an evidence path for evaluating StackAlign. It does not claim compliance, certification, authorization, or suitability for a particular federal system. StackAlign is an Enterprise Linux administration toolkit; this work adds read-only inventory and provenance verification. It does not configure TLS, SSH, PKI, system cryptography, services, firewalls, or host policy. It does not change backup or recovery behavior.

## Authorities are not interchangeable

| Regime or artifact | What it establishes | What it does not establish |
|---|---|---|
| NIST standards / SP 800 guidance | Technical requirements or recommendations within their stated scope | FIPS module validation, FedRAMP authorization, CMMC status, or an agency ATO |
| FIPS 140-3 / CMVP | Validation of a specific cryptographic module, version, operational environment, and security policy | Validation of StackAlign as a whole or approval of every use of the module |
| CNSA 2.0 | NSA algorithm requirements for applicable National Security Systems and related profiles | General commercial approval, FIPS validation, or FedRAMP authorization |
| FedRAMP | Cloud service authorization package and assessment against the applicable FedRAMP baseline, with an agency authorization or other applicable program decision | A generic software-product certification or an automatic agency ATO for every deployment |
| FISMA | Federal agency information-security program and system-risk-management obligations, including contractor-operated systems on behalf of an agency | A standalone product certificate |
| CMMC | DoD contractor assessment/certification requirements for applicable contract scope and CUI/Federal Contract Information | FISMA authorization, FedRAMP authorization, or general government certification |
| Agency ATO | An Authorizing Official's risk-based authorization for a defined system boundary and operating conditions | A transferable approval for unrelated systems, versions, or environments |

A positive result in one row must never be presented as satisfying another row.

## Evidence matrix

The machine-readable acceptance matrix is `evidence/pqc/acceptance-matrix.json`. Its status values are intentionally conservative. Repository CI can establish only the checks actually run on its exact commit. It cannot establish live-host inventory completeness, FIPS validation, contract applicability, or an ATO.

Required evidence for any external assessment includes:
- defined system boundary, owner, data classification, and operating environment;
- applicable laws, policies, contract clauses, agency overlays, and control baselines;
- exact StackAlign source commit, release artifact digest, build workflow and run;
- software bill of materials and dependency/license review;
- cryptographic inventory with scope, tool versions, observation time, and unknowns;
- independently governed signing identity, trust-anchor custody, revocation, and timestamp policy;
- vulnerability, threat-model, security-test, backup/recovery, incident-response, and operational evidence;
- assessor findings, remediation records, exceptions, and authorization decision.

## Applicable official guidance

- NIST IR 8547 (final, October 2026) describes the transition from quantum-vulnerable public-key algorithms. Its general transition plan deprecates affected public-key algorithms after 2030 and disallows their use under NIST standards/guidelines after 2035. It also describes earlier federal deadlines for high-value assets/high-impact systems under the referenced federal directives: key establishment by 2030 and digital signatures by 2031. Applicability must be checked against the actual system and controlling directive.
- NIST FIPS 203 specifies ML-KEM; FIPS 204 specifies ML-DSA; FIPS 205 specifies SLH-DSA. Publication of an algorithm standard is not validation of a particular cryptographic module.
- NSA CNSA 2.0 applies to National Security Systems within its scope. NSA's published transition schedule and profile requirements must be read directly; do not apply CNSA rules indiscriminately to non-NSS systems.
- CISA's quantum-readiness guidance calls for a cryptographic inventory, dependency awareness, data-sensitivity/retention context, and risk-prioritized migration.
- FISMA, FedRAMP, CMMC, and agency ATO applicability depends on the system, service, contract, data, and authorizing authority.

## Federal acquisition and contractor cybersecurity requirements

Applicability is determined by the solicitation, contract, information type, system boundary, and current clause text. This is an evidence crosswalk, not a legal determination.

- **FAR 52.204-21 / FAR Subpart 4.19:** basic safeguarding requirements for covered contractor information systems handling Federal Contract Information (FCI), when the clause applies. FCI coverage is not interchangeable with CUI handling requirements.
- **DFARS 252.204-7012:** safeguarding covered defense information and cyber incident reporting. Where applicable, the clause references NIST SP 800-171 requirements and imposes additional contract-specific obligations. It also contains specific conditions for external cloud service providers; do not infer that a generic StackAlign installation satisfies them.
- **DFARS 204.7304:** identifies when specified DFARS safeguarding and NIST SP 800-171 assessment provisions/clauses are to be included, subject to the stated exceptions. The contracting officer's actual solicitation and contract remain controlling.
- **NIST SP 800-171 Rev. 3 and SP 800-171A Rev. 3:** security requirements and assessment procedures for nonfederal system components that process, store, or transmit CUI, or protect those components, as applicable through law, policy, or contract.
- **CMMC:** DoD contractor assessment/certification requirements depend on the applicable CMMC rule, contract, CUI/FCI scope, and required assessment level. A NIST control mapping, self-assessment, or StackAlign report is not a CMMC certification.

A procurement review must record the exact clause numbers and revisions in the signed contract, the covered information category, the in-scope contractor system components, required assessment level, cloud service conditions, incident reporting duties, and authorized assessment evidence. Never infer that a NIST-aligned software feature alone satisfies a contract clause.

Official clause and assessment references are in `evidence/pqc/source-register.json`.

## Acceptance gates

1. **Scope:** agency/customer, system boundary, data, environment, owner, and applicability documented.
2. **Inventory:** cryptographic dependencies identified for the declared scope; blind spots and embedded/vendor cryptography recorded.
3. **Policy mapping:** each algorithm/use is mapped to its actual governing standard, profile, contract, and date.
4. **Provenance:** release artifact is signed by an authorized signer under independently governed trust anchors; key rotation/revocation and time validation are tested.
5. **Security assessment:** independent review of source, dependencies, threat model, controls, test evidence, and operational design.
6. **Operational acceptance:** witnessed tests on the exact deployed build/environment, including recovery, interoperability, downgrade resistance, and incident response.
7. **Authorization:** the competent government authority issues the applicable authorization/certification.

No gate is passed by documentation alone. The software project cannot issue its own government certification.

## Current limitations

- No government or agency trust anchor is included. The checked-in trust-anchor list is empty by design.
- No production release attestation is included; the attestations directory contains instructions only.
- No FIPS 140-3 certificate, FedRAMP authorization, CMMC assessment/certification, CNSA approval, or agency ATO has been supplied.
- No live-host discovery or ARM64 qualification is claimed.
- Repository CI is not a substitute for independent cryptographic assessment or formal authorization.
