# ChanView Review Index

> Living overview of review reports and Finding status. Review reports are normally immutable historical records; update this index only when later evidence changes the assessment. A correction must disclose any superseded or unsupported conclusion.

## Governing review documents

- [Review Protocol](REVIEW-PROTOCOL.md) — mandatory process, evidence standards, finding lifecycle, self-audit, and correction procedure.
- [Review Baseline](REVIEW-BASELINE.md) — confirmed SEGMENT-V1 decisions, historical CR-000 assessment, and unresolved definitions. It is not the theory criterion for the source-only CR-004 review.

## Review reports

| Review | Reviewer report | Reviewed code commit | Review-artifact HEAD | Notes |
|---|---|---|---|---|
| CR-000 | [Consolidated review](CR-000-consolidated-review.md) | `889e368749d090220d61fd9807827f2d32dae910` | Historical | Consolidates initial review and supplemental re-check/errata records; static review, no reviewer-run tests. |
| CR-001 | [Independent re-review](CR-001-recheck-0fa5497.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | Immutable original report. Its allegation against approved `start + 2` advancement is withdrawn; see CR-002 and the consolidated CR-003 report. |
| CR-002 | [Correction and independent self-review](CR-002-correction-and-self-review.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `732cdddb60fcfc47ad75b16aca2225ef3ab37ec9` | Immutable correction record. Its correction is incorporated into CR-003; no tests run. |
| CR-003 | [Consolidated re-review and correction](CR-003-consolidated-re-review.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `d9ecec99a36fb514abd7ebea2c9c03f0c4b946a1` | Consolidates CR-001/CR-002; static reconciliation, no reviewer-run tests. |
| CR-004 | [Original-text-only follow-up review](CR-004-follow-up-review.md) | `7b783402ef808998f59d78e50168c7e1f5fc678e` | `99b68c787e78de48775d7e14ea8d55a18e2f9afb` | Rewritten at the user's explicit instruction to remove prior project-agreement criteria. Reassesses CR-003 solely against original Lessons 65/67/71/72; confirms the third-pen shortcut precondition mismatch. Tests not run. |

CR-003 is a consolidation/correction of the earlier review work, not a new review of a later implementation commit. CR-004 is bound to code commit `7b783402ef808998f59d78e50168c7e1f5fc678e`; two documentation-only commits followed that code snapshot before this source-only reassessment. The previous contents of CR-004 were replaced at the user's explicit request; their project-agreement-based theory conclusions are withdrawn and must not be relied upon. The original PDF scan was not available; CR-004 cites archived reproductions of the original course text and states this limitation.

## Current Finding status

Statuses below reflect the latest evidence, not simply the latest implementation-agent claim. “Runtime unverified” must not be read as “Verified”.

| Finding | Severity | Current assessment | Evidence / next action |
|---|---|---|---|
| CR-001 | P0 | Original missing-overlap-gate defect was addressed; the allegation against approved `start + 2` advancement remains withdrawn. New `gate_skipped` diagnostic is statically present. **Runtime/API exposure unverified.** | `build_segments(skip_log=)` records candidate start/direction/common interval and `analyze()` stores it on `Analysis.gate_skipped`. Independently run tests and inspect serialization consumers before claiming end-to-end visibility. |
| CR-002 | P1 | Confirmed / Open at CR-000; candidate implementation aligns by static inspection, runtime unverified. | Verify all-unknown and mixed-state behavior with deterministic tests and full suite. |
| CR-003 | P1 | **Confirmed — source-backed mismatch in the Lesson-71 third-pen shortcut precondition.** | Original Lesson 71 limits the special rule to the case where the first pen from the turning point is itself the earliest pen that breaks the old segment. Path A and Path B do not enforce that condition; the existing `turn_pen=4, k=7` fixture exercises a later first break but both shortcuts still confirm by third-pen comparison. Apply Lesson-67 feature-sequence/fractal logic in the later-breaking-pen case. Independent tests remain unrun. See CR-004. |
| CR-004 | P2 | Candidate fix aligns by static inspection; runtime unverified. | Independently run targeted Bar/cleaning test and full suite. This Finding ID is distinct from the CR-004 review-round label. |
| CR-005 | P1 | Latest-known-posture decision is recorded; implementation aligns by static inspection, runtime unverified. | Verify with generated real-analysis cases and run tests. |
| CR-006 | P1 | Coverage Gap / Open; prior characterization coverage remains unverified by reviewer execution. | Add mirrored CASE_2 coverage, pending downstream center/signal exclusion, repeated interior-high provenance, prefix lifecycle coverage, and direct Path-B ownership tests. |
| CR-007 | P1 | Endpoint-based `Pen.high/low` plus diagnostic envelope remains a recorded project decision. Provenance fields and population are statically aligned; runtime verification is outstanding. | Run the deterministic `build_pens()` fixture; correct/add an interior-high repeated-extreme fixture. Keep provenance diagnostic-only and audit consumers before claiming end-to-end exposure. |

## Correction and update rules

1. Keep Finding IDs stable across review rounds.
2. Add each new review/correction report as a new immutable record; do not overwrite prior reports unless the user explicitly instructs a replacement. Any such replacement must be disclosed in the report and index, as done for CR-004.
3. Opus response statuses may be `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, or `NEEDS_DISCUSSION`; Opus must not mark a Finding `VERIFIED`.
4. The reviewer independently checks code and tests before marking a Finding Fixed/Verified here.
5. A changed Finding status must cite the evidence delta and preserve a clear account of the prior assessment.
6. Keep the code-under-review SHA distinct from the review-documentation HEAD SHA.
7. State validation limits explicitly. Static inspection is not runtime/test verification.
8. When a prior reviewer conclusion is shown to be wrong, explicitly withdraw it and record why. Do not preserve a mistaken conclusion merely for historical consistency.
