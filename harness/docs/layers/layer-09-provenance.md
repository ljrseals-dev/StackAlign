# Layer 9 — Provenance of the Secure Stack (ljrseals-dev)

What this layer answers: for every artifact in the stack — OS, services, configs, secrets, certificates, and the audit documents themselves — where did it come from, who put it there, can I prove it is what it claims to be, and is that proof still valid today?

What it does not answer: whether the artifact is good. Provenance is about origin and integrity, not quality. A faithfully-provenanced misconfiguration is still a misconfiguration — that is Layer 8's job and the static audit's job. Layer 9 answers a different question: can I trust the evidence I am auditing?

Position in the loop: Layers 1–7 audit configs. Layer 8 tests behaviour. Layer 9 establishes that the configs, binaries, and evidence being audited actually came from where everyone assumes. Without Layer 9, every prior finding rests on an unexamined assumption: that the file on disk is the file that was intended.

---

## Part 1 — Provenance object model

Every artifact is a provenance unit (U). A unit is not "a file" — it is a file at a point in time, acquired a particular way, with a particular proof. The same path re-acquired after an upgrade is a new unit, not an edit to the old one. Units are never overwritten; they are superseded.

Unit classes, mapped to the stack:

| Class | Covers | Typical trust root |
|-------|--------|--------------------|
| U-BASE | OS image / provider base image | cloud provider image digest or signed base image |
| U-PKG | nginx, vsftpd, fail2ban, ufw, openssl, logrotate | distro package signing key |
| U-CFG | /etc/nginx/*, /etc/fail2ban/*, /etc/vsftpd.conf, ufw rule set | version control + review record |
| U-SEC | .htpasswd-pdf, TLS private keys, any API key | secrets store or offline record |
| U-CERT | TLS certificate chain | issuing CA |
| U-DOC | the audit document set (Master Prompt … Layer 8) | versioned doc + hash |
| U-EVD | every evidence item in the register (tier 0–3) | collection record + hash at capture |

Rule P1: no artifact enters the audit without a unit ID. An artifact with no unit is treated as unprovenanced, and any finding that relies on it is flagged [UNPROVENANCED] — which caps its severity at Medium until provenance is established.

---

## Part 2 — Provenance record schema

Every unit carries this record. Blank fields are not allowed; write n/a — reason.

```
Unit ID:            U-<class>-<nnn>
Artifact:           path / name / image digest
Class:              U-BASE | U-PKG | U-CFG | U-SEC | U-CERT | U-DOC | U-EVD
Origin:             where it came from (repo, registry, CA, author, host)
Trust root:         what makes the origin credible (key, CA, digest, review)
Acquisition:        method + timestamp + who acquired it
Integrity proof:    hash / signature / chain — and the algorithm
Custodian:          who holds it now
Change authority:   who is allowed to replace it
Currency check:     how and when validity is re-confirmed
Supersedes:         prior unit ID, or "none"
Status:             Verified | Unverified | Contested | Superseded | Revoked
Flags:              [UNPROVENANCED] / [STALE] / [KEY-UNVERIFIED] / none
```

Rule P2: the integrity proof must be recomputable by an independent auditor. A hash that only the custodian can check is a claim, not a proof.

---

## Part 3 — Origins and trust roots per class

| Class | Legitimate origin | Trust root | Minimum proof | Verification cadence |
|-------|-------------------|------------|---------------|----------------------|
| U-BASE | provider image catalogue or signed base | provider image digest / signed manifest | digest pinned at build; manifest signed | every rebuild |
| U-PKG | distro repos (main/security) | distro archive key | package signature + repo pin | every upgrade; monthly key check |
| U-CFG | version-controlled repo | commit + reviewer | commit hash + review approval | every change; weekly drift check |
| U-SEC | secrets store or sealed offline record | store's access log / sealed envelope | access record + rotation log; never a copy in the audit pack | quarterly rotation check |
| U-CERT | ACME issuer or named CA | CA chain | full chain + issuance log | 30 days before expiry; on issuance |
| U-DOC | versioned document store | doc version + hash | versioned hash manifest | every cycle |
| U-EVD | collected during an authorized window | collection record (scope-doc line) | hash at capture + hash at review | every review |

Rule P3: a U-PKG whose origin is not a distro repo (a hand-compiled binary, a downloaded tarball, a vendor script) is Verified only with a signature and a named review record. Otherwise Unverified — regardless of how well it works.

Rule P4: a U-SEC never appears in the audit pack in plaintext. The unit records existence, custodian, rotation date, and access record — never the secret itself. An audit pack that contains a secret is itself a finding.

---

## Part 4 — Chain of custody for evidence (U-EVD)

The audit's own evidence must be provable, or the whole register is hearsay. Every evidence item — tier 0 through 3 — is a unit with custody:

```
U-EVD-nnn
  collected by:       (name)
  collected at:       (timestamp)
  from:               (host + artifact + scope-doc line, for tier 0)
  hash at capture:    (algorithm + value)
  reviewed by:        (name)
  hash at review:     (must equal capture hash, or a documented diff)
  stored at:          (location, access-controlled)
  retention:          (per data rules in scope doc)
```

Rule P5: if the hash at review differs from the hash at capture, the evidence is Contested and every finding relying on it carries [CONTESTED] per Arbiter §5. A silent diff is not permitted.

Rule P6: evidence retention follows the Part 7 data-minimisation rule from Layer 8. Provenance records outlive the evidence they describe — the record is retained, the raw fragment is minimised or destroyed on schedule.

---

## Part 5 — Provenance decay

Provenance is not a fact; it is a statement with a half-life. Every unit decays:

| Decay trigger | Effect | Re-attestation required |
|---------------|--------|-------------------------|
| Package upgrade | U-PKG superseded | new unit; old → Superseded |
| Config edit | U-CFG superseded | new unit + review approval |
| Cert renewal | U-CERT superseded | new unit; old → Superseded |
| Key rotation | U-SEC new unit | old → Revoked (not just superseded) |
| Distro key expiry | every U-PKG from that repo → [KEY-UNVERIFIED] | re-pin + re-verify |
| Document version bump | U-DOC superseded | new hash in manifest |
| Time since last attestation > cadence | [STALE] | re-attestation |
| Host rebuild | all units on host → Superseded | new host = new unit set |

Rule P7: a [STALE] unit does not invalidate prior findings, but it does cap confidence. Any finding whose evidence rests on a [STALE] unit is flagged and re-verified before the cycle closes.

Rule P8: Superseded and Revoked are different. Superseded means "replaced, intact history." Revoked means "must not be trusted, including its history." A rotated secret is Revoked; an upgraded package is Superseded. Conflating them erases the audit trail.

---

## Part 6 — Attestation

Two attestation levels, both text artifacts:

**Level A — Self-attestation (per unit).** The custodian records the Part 2 schema and signs it. Sufficient for U-CFG and U-DOC when the custodian is independent of the change author.

**Level B — Independent attestation (per class, per cycle).** A second party recomputes the integrity proof and confirms the origin against the trust root. Required for:

- U-BASE (digest check)
- U-PKG where P3 applies (signature + review)
- U-SEC rotation records
- U-CERT chain
- Every U-EVD used to close a High or Critical finding

Rule P9: the attester must not be the change author, the custodian, or the Arbiter. If the team is one person, the attestation is recorded as single-party, and every finding that rests on it carries [SINGLE-PARTY-ATTESTATION] — visible, not fatal, but honest.

---

## Part 7 — Drift detection

Provenance is preserved by checking, not by intending.

| Check | Frequency | What it catches | Artifact produced |
|-------|-----------|-----------------|-------------------|
| Config drift vs repo | weekly | hand-edits that bypass review | drift report |
| Package set vs lockfile/manifest | on every upgrade + monthly | unexpected installed packages | manifest diff |
| Cert chain vs CA | monthly + pre-expiry | mis-issued or swapped certs | chain record |
| Secrets rotation vs schedule | quarterly | overdue rotation | rotation report |
| Host image digest vs pinned | every rebuild | base image substitution | digest comparison |
| Evidence hash re-check | at each review | tampered or drifted evidence | hash record |

Rule P10: a drift check that finds nothing still produces an artifact — an empty result is evidence too. Undocumented "no drift" is indistinguishable from "not checked."

---

## Part 8 — Handoff to the register

Layer 9 does not create security findings; it conditions them.

- A finding resting on an Unverified unit is capped at Medium and flagged [UNPROVENANCED].
- A finding resting on [STALE] or [KEY-UNVERIFIED] units is flagged and held for re-verification.
- A [CONTESTED] evidence hash downgrades the finding one severity step (Arbiter §5).
- A unit found Revoked that was still in use is itself a finding: "control relied on a revoked artifact" — typically High, because it means the control was running on trust that had already been withdrawn.
- Provenance units get their own IDs (U-…) and are registered alongside F-, X-, Q-, C-. No unit sits outside the register.

---

## Part 9 — Integrity checks (run before the cycle closes)

| Check | Pass condition | Result |
|-------|----------------|--------|
| Every artifact has a unit ID | no [UNPROVENANCED] in the evidence chain |  |
| Every unit has a recomputable proof | no custodian-only claims |  |
| Trust roots verified | no [KEY-UNVERIFIED] |  |
| No secret in the audit pack | plaintext sweep clean |  |
| Evidence hashes match capture | no undocumented diffs |  |
| Superseded vs Revoked applied correctly | no revoked artifact still in use |  |
| Attestation independence recorded | single-party flagged where true |  |
| Drift checks produced artifacts | no "no drift" without a record |  |

A failed check blocks the cycle verdict from being Aligned. Record the failure and the fix:

---

## Part 10 — Sign-off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| Provenance custodian |  |  |  |
| Independent attester (Level B; must differ from custodian, author, and Arbiter) |  |  |  |
| Arbiter |  |  |  |
| System owner |  |  |  |

Units registered: ___ · Verified: ___ · Unverified: ___ · Stale: ___ · Revoked: ___
Attestation level achieved: A / B / single-party
Drift checks this cycle: ___ · Drift found: ___

---

## The honest boundary of this layer

Layer 9 proves that the things being audited came from where they claim and are intact as recorded. It does not prove the origin itself was trustworthy — a perfectly signed package from a compromised repository is a perfectly provenanced compromise. It does not prove the human layer: who approved the config, whether they were awake, whether the review was real. And it does not survive a rebuild that forgets to carry the unit set forward — which is why P7 exists.

What it does do is remove the largest silent assumption in every prior layer: that the file you audited is the file that is running, that the binary is the binary the distro shipped, and that the evidence in the register is the evidence that was collected. Without that, a Verified contract is a verified claim about an unverified artifact.
