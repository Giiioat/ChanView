# ChanView Review Index

> Living overview of review reports and Finding status. Review reports are normally immutable historical records; update this index only when later evidence changes the assessment. A correction must disclose any superseded or unsupported conclusion.

## Governing review documents

- [Review Protocol](REVIEW-PROTOCOL.md) — mandatory process, evidence standards, finding lifecycle, and self-audit.
- [Review Baseline](REVIEW-BASELINE.md) — confirmed SEGMENT-V1 decisions and historical assessments. It is not the theory criterion for source-only reviews.

## Review reports

| Review | Reviewer report | Reviewed code commit | Review-artifact HEAD at review start | Notes |
|---|---|---|---|---|
| CR-000 | [Consolidated review](CR-000-consolidated-review.md) | 889e368749d090220d61fd9807827f2d32dae910 | Historical | Consolidates initial review and supplemental re-check/errata records; static review, no reviewer-run tests. |
| CR-001 | [Independent re-review](CR-001-recheck-0fa5497.md) | 0fa5497eac4aa2c3e0df96ca45c066461643771b | 0fa5497eac4aa2c3e0df96ca45c066461643771b | Immutable original report. Its allegation against approved start + 2 advancement is withdrawn; see CR-002 and the consolidated CR-003 report. |
| CR-002 | [Correction and independent self-review](CR-002-correction-and-self-review.md) | 0fa5497eac4aa2c3e0df96ca45c066461643771b | 732cdddb60fcfc47ad75b16aca2225ef3ab37ec9 | Immutable correction record. Its correction is incorporated into CR-003; no tests run. |
| CR-003 | [Consolidated review and correction](CR-003-consolidated-re-review.md) | 0fa5497eac4aa2c3e0df96ca45c066461643771b | d9ecec99a36fb514abd7ebea2c9c03f0c4b946a1 | Consolidates CR-001/CR-002; static reconciliation, no reviewer-run tests. |
| CR-004 | [Original-text-only follow-up review](CR-004-follow-up-review.md) | 7b783402ef808998f59d78e50168c7e1f5fc678e | 99b68c787e78de48775d7e14ea8d55a18e2f9afb | Rewritten at the user's explicit instruction to remove prior project-agreement criteria. Reassesses CR-003 against original Lessons 65/67/71/72 and confirms the initial third-pen shortcut precondition mismatch. Tests not run. |
| CR-005 | [Original-text-only independent follow-up review](CR-005-follow-up-review.md) | 7e122469d6b4c5f304ba65c477ff35d19475779d | 7e122469d6b4c5f304ba65c477ff35d19475779d | CR-003 remains Confirmed: the old threshold did not match Lesson 65's source-defined break relation. Reviewer tests not run. |
| CR-006 | [Original-text-only independent follow-up review](CR-006-follow-up-review.md) | 51d50e8752d782e0e474af5ed5d0ef94331dd56f | 51d50e8752d782e0e474af5ed5d0ef94331dd56f | CR-003 remained Confirmed: Lesson-65 predicate was improved, but Lesson-71 §7 later-boundary outcomes were not handled. |
| CR-007 | [Original-text-only independent follow-up review](CR-007-follow-up-review.md) | ac62ab4e06735bf020bd7d2c5e4a723ea023aae6 | ac62ab4e06735bf020bd7d2c5e4a723ea023aae6 | CR-003 downgraded to Needs Verification: both Lesson-71 §7 outcomes are statically implemented and have mirrored tests; reviewer tests not run. CR-006 coverage gap remains. |
| CR-008 | [Independent re-review and validation attempt](CR-008-follow-up-review.md) | ac62ab4e06735bf020bd7d2c5e4a723ea023aae6 | 0a75a70941c6ab38ddb42c024e1abc00d951f66c | Re-reviewed the same code snapshot under the current protocol. Repository checkout/test execution was blocked by DNS; isolated helper/provenance reproductions ran but are not repository tests. CR-003 and CR-007 remain unverified; CR-006 remains a coverage gap. |
| CR-009 | [Independent follow-up and test verification](CR-009-follow-up-review.md) | ac62ab4e06735bf020bd7d2c5e4a723ea023aae6 | 99fc628529068f93957fb29d9d11822df347fda9 | GitHub Actions hosted runner checked out exact code SHA ac62ab4... and ran the complete suite: 60 passed, 0 failed, 0 skipped. CR-003 and CR-007 upgraded to Verified; CR-006 remains Coverage Gap / Open. |

CR-003 is a stable Finding ID for the third-pen/turning-point state-machine issue, not the review-round number. Review-documentation commits are not implementation progress. Original PDF scans were not inspected; source-text evidence and its limitations are stated in each report.

## Current Finding status

Statuses below reflect the latest evidence, not simply the latest implementation-agent claim. “Runtime unverified” must not be read as “Verified”.

| Finding | Severity | Current assessment | Evidence / next action |
|---|---|---|---|
| CR-001 | P0 | Original missing-overlap-gate defect was addressed; the allegation against approved start + 2 advancement remains withdrawn. gate_skipped serialization is statically wired through _to_json; runtime/API payload remains unverified by reviewer. | Independently run API/serialization tests before claiming runtime exposure. |
| CR-002 | P1 | Confirmed / Open at CR-000; candidate implementation aligns by static inspection, runtime unverified. | Verify all-unknown and mixed-state behavior with deterministic tests and full suite. |
| CR-003 | P1 | **Verified at ac62ab4.** GitHub Actions run 52887767020 checked out this exact code SHA and completed the full suite (60 passed). The Lesson-71 §7 outcome-1/outcome-2 tests run in both directions; static call-path review agrees with the assertions. | Preserve current deterministic branch tests. CR-006's deeper outcome-2 downstream-observability gap remains separately open and must not be conflated with this Finding's verified branch behavior. |
| CR-004 | P2 | Candidate fix aligns by static inspection; runtime unverified. | Independently run targeted Bar/cleaning test and full suite. This Finding ID is distinct from the CR-004 review-round label. |
| CR-005 | P1 | Latest-known-posture decision is recorded; implementation aligns by static inspection, runtime unverified. | Verify with generated real-analysis cases and run tests. |
| CR-006 | P1 | **Coverage Gap / Open.** Outcome-1/outcome-2 tests exist in mirrored directions, but the outcome-2 test only checks abort and final segment list; it does not prove the restored middle pen's effect on standard feature inclusion/fractal confirmation. Equality tests still lack a mirrored direction. The real-data impact report has not been independently recomputed. | Add deterministic observable outcome-2 feature-sequence/fractal tests, mirrored equality tests, and independently reproduce the real-data impact report. |
| CR-007 | P1 | **Verified at ac62ab4.** The complete Actions suite passed, including the deterministic test that calls the actual build_pens() and asserts endpoint interval, diagnostic envelope, and repeated-extreme provenance indices. | Keep endpoint/envelope/provenance semantics separate; this verification is limited to the recorded Finding scope and tested behavior. |

## Correction and update rules

1. Keep Finding IDs stable across review rounds.
2. Add each new review/correction report as a new immutable record. Do not overwrite or append to prior round reports.
3. Opus response statuses may be ACCEPTED, FIXED, REJECTED, PARTIALLY_FIXED, BLOCKED, or NEEDS_DISCUSSION; Opus must not mark a finding VERIFIED.
4. The reviewer independently checks code and tests before marking a finding Fixed/Verified here.
5. A changed Finding status must cite the evidence delta and preserve the prior assessment.
6. Keep the code-under-review SHA distinct from the review-documentation HEAD SHA.
7. State validation limits explicitly. Static inspection is not runtime/test verification.
8. When a prior reviewer conclusion is shown to be wrong, explicitly withdraw it and record why. Do not defend it for consistency's sake.
