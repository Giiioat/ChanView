# ChanView Review Index

> Living overview of review reports and Finding status. Review reports are normally immutable historical records; update this index only when later evidence changes the assessment. A correction must disclose any superseded or unsupported conclusion.

## Governing review documents

- [Review Protocol](REVIEW-PROTOCOL.md) — mandatory process, evidence standards, finding lifecycle, and self-audit.
- [Review Baseline](REVIEW-BASELINE.md) — confirmed SEGMENT-V1 decisions and historical assessments. It is not the theory criterion for source-only reviews.

## Review reports

| Review | Reviewer report | Reviewed code commit | Review-artifact HEAD at review start | Notes |
|---|---|---|---|---|
| CR-000 | [Consolidated review](CR-000-consolidated-review.md) | `889e368749d090220d61fd9807827f2d32dae910` | Historical | Consolidates initial review and supplemental re-check/errata records; static review, no reviewer-run tests. |
| CR-001 | [Independent re-review](CR-001-recheck-0fa5497.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | Immutable original report. Its allegation against approved `start + 2` advancement is withdrawn; see CR-002 and the consolidated CR-003 report. |
| CR-002 | [Correction and independent self-review](CR-002-correction-and-self-review.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `732cdddb60fcfc47ad75b16aca2225ef3ab37ec9` | Immutable correction record. Its correction is incorporated into CR-003; no tests run. |
| CR-003 | [Consolidated re-review and correction](CR-003-consolidated-re-review.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `d9ecec99a36fb514abd7ebea2c9c03f0c4b946a1` | Consolidates CR-001/CR-002; static reconciliation, no reviewer-run tests. |
| CR-004 | [Original-text-only follow-up review](CR-004-follow-up-review.md) | `7b783402ef808998f59d78e50168c7e1f5fc678e` | `99b68c787e78de48775d7e14ea8d55a18e2f9afb` | Rewritten at the user's explicit instruction to remove prior project-agreement criteria. Reassesses CR-003 against original Lessons 65/67/71/72 and confirms the initial third-pen shortcut precondition mismatch. Tests not run. |
| CR-005 | [Original-text-only independent follow-up review](CR-005-follow-up-review.md) | `7e122469d6b4c5f304ba65c477ff35d19475779d` | `7e122469d6b4c5f304ba65c477ff35d19475779d` | Independently rechecks Opus's CR-004 fix against original Lessons 65/67/71. CR-003 remains Confirmed: the new threshold gate is not equivalent to Lesson 65's pen-break definition; a source-valid counterexample remains. Reviewer tests not run. |

CR-003 is a consolidation/correction of earlier review work. CR-004 is bound to code commit `7b783402ef808998f59d78e50168c7e1f5fc678e`; its prior project-agreement-based theory conclusions were withdrawn when the user requested an original-text-only review. CR-005 reviews Opus's implementation commit `7e122469d6b4c5f304ba65c477ff35d19475779d`. Review-documentation commits are not implementation progress. Original PDF scans were not inspected; CR-004 and CR-005 identify the archived reproductions of the original course text used as evidence.

## Current Finding status

Statuses below reflect the latest evidence, not simply the latest implementation-agent claim. “Runtime unverified” must not be read as “Verified”.

| Finding | Severity | Current assessment | Evidence / next action |
|---|---|---|---|
| CR-001 | P0 | Original missing-overlap-gate defect was addressed; the allegation against approved `start + 2` advancement remains withdrawn. `gate_skipped` serialization is statically wired through `_to_json`; runtime/API payload remains unverified by reviewer. | Independently run API/serialization tests before claiming runtime exposure. |
| CR-002 | P1 | Confirmed / Open at CR-000; candidate implementation aligns by static inspection, runtime unverified. | Verify all-unknown and mixed-state behavior with deterministic tests and full suite. |
| CR-003 | P1 | **Confirmed — still not fixed at 7e122469.** Opus added a first-post-turn-pen gate, but the gate uses the min/max of same-direction pen start prices rather than Lesson 65's source-defined pen-break relation (`d_j <= g_i` / `g_j >= d_i`, with `j >= i+2`). | CR-005 supplies a positive-overlap counterexample where the first post-turn pen is the earliest source-defined breaker and the third pen breaks its endpoint, but the code's threshold gate rejects the first pen and the shortcut is missed. The same misclassification adds the first pen to the old feature sequence and allows inclusion across the turning-point boundary, contrary to Lesson 71 §12. Opus must correct the source-defined break test and add mirrored tests. |
| CR-004 | P2 | Candidate fix aligns by static inspection; runtime unverified. | Independently run targeted Bar/cleaning test and full suite. This Finding ID is distinct from the CR-004 review-round label. |
| CR-005 | P1 | Latest-known-posture decision is recorded; implementation aligns by static inspection, runtime unverified. | Verify with generated real-analysis cases and run tests. |
| CR-006 | P1 | Coverage Gap / Open; additional characterization tests were added in 7e122469, but reviewer execution and all boundary coverage remain outstanding. | Independently run CASE_2, pending-tail, provenance, prefix-lifecycle, and direct middle-pen ownership tests. |
| CR-007 | P1 | Endpoint-based `Pen.high/low` plus diagnostic envelope remains a recorded project decision. Provenance fields and population are statically aligned; runtime verification is outstanding. | Run the deterministic `build_pens()` fixture and audit consumers before claiming end-to-end verification. |

## Correction and update rules

1. Keep Finding IDs stable across review rounds.
2. Add each new review/correction report as a new immutable record. Do not overwrite or append to prior round reports.
3. Opus response statuses may be `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, or `NEEDS_DISCUSSION`; Opus must not mark a Finding `VERIFIED`.
4. The reviewer independently checks code and tests before marking a Finding Fixed/Verified here.
5. A changed Finding status must cite the evidence delta and preserve the prior assessment.
6. Keep the code-under-review SHA distinct from the review-documentation HEAD SHA.
7. State validation limits explicitly. Static inspection is not runtime/test verification.
8. When a prior reviewer conclusion is shown to be wrong, explicitly withdraw it and record why. Do not defend it for consistency's sake.
