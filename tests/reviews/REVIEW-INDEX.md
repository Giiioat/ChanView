# ChanView Review Index

> Living overview of review reports and Finding status. Review reports are immutable historical records; update this index only when later evidence changes the assessment. A correction withdraws an unsupported conclusion without rewriting the original report.

## Governing review documents

- [Review Protocol](REVIEW-PROTOCOL.md) — mandatory process, evidence standards, finding lifecycle, self-audit, and correction procedure.
- [Review Baseline](REVIEW-BASELINE.md) — confirmed SEGMENT-V1 decisions, historical CR-000 assessment, and unresolved definitions.

## Review reports

| Review | Reviewer report | Reviewed code commit | Review-artifact HEAD | Notes |
|---|---|---|---|---|
| CR-000 | [Consolidated review](CR-000-consolidated-review.md) | `889e368749d090220d61fd9807827f2d32dae910` | Historical | Consolidates initial review and supplemental re-check/errata records; static review, no reviewer-run tests. |
| CR-001 | [Independent re-review](CR-001-recheck-0fa5497.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | Immutable original report. Its allegation against approved `start + 2` advancement is withdrawn; see CR-002 and the consolidated CR-003 report. |
| CR-002 | [Correction and independent self-review](CR-002-correction-and-self-review.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `732cdddb60fcfc47ad75b16aca2225ef3ab37ec9` | Immutable correction record. Its correction is incorporated into CR-003; no tests run. |
| CR-003 | [Consolidated re-review and correction](CR-003-consolidated-re-review.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `d9ecec99a36fb514abd7ebea2c9c03f0c4b946a1` | Consolidates CR-001/CR-002; static reconciliation, no reviewer-run tests. |
| CR-004 | [Follow-up review](CR-004-follow-up-review.md) | `7b783402ef808998f59d78e50168c7e1f5fc678e` | `7b783402ef808998f59d78e50168c7e1f5fc678e` | Reviews the implementation response to CR-003. Both shortcut paths are characterized but their Lesson-71 semantics remain open; provenance and gate diagnostics are statically present. No reviewer-run tests; no source changes by reviewer. |

CR-003 is a consolidation/correction of the earlier review work, not a new review of a later implementation commit. CR-004 is the follow-up review bound to `7b783402ef808998f59d78e50168c7e1f5fc678e`. CR-001, CR-002, and CR-003 remain immutable historical records.

## Current Finding status

Statuses below reflect the latest evidence, not simply the latest implementation-agent claim. “Runtime unverified” must not be read as “Verified”.

| Finding | Severity | Current assessment | Evidence / next action |
|---|---|---|---|
| CR-001 | P0 | Original missing-overlap-gate defect was addressed; the allegation against approved `start + 2` advancement remains withdrawn. New `gate_skipped` diagnostic is statically present. **Runtime/API exposure unverified.** | `build_segments(skip_log=)` records candidate start/direction/common interval and `analyze()` stores it on `Analysis.gate_skipped`. Independently run tests and inspect serialization consumers before claiming end-to-end visibility. |
| CR-002 | P1 | Confirmed / Open at CR-000; candidate implementation aligns by static inspection, runtime unverified. | Verify all-unknown and mixed-state behavior with deterministic tests and full suite. |
| CR-003 | P1 | Open / Needs Verification. Path A and Path B are now characterized with mirrored fixtures; their different anchors and confirmation times are demonstrated, but neither is adjudicated as the correct Lesson-71 rule. | Reopen the Lesson-71 source passage; resolve the first-breaking-pen/MIDDLE_PEN counting boundary and the exact old/new segment confirmation semantics before changing either path. |
| CR-004 | P2 | Candidate fix aligns by static inspection; runtime unverified. | Independently run targeted Bar/cleaning test and full suite. |
| CR-005 | P1 | Latest-known-posture decision is recorded; implementation aligns by static inspection, runtime unverified. | Verify with generated real-analysis cases and run tests. |
| CR-006 | P1 | Coverage Gap / Open; this commit adds useful pending/abort, mirrored CASE_1, gate-log, and repeated-low-provenance characterization, but does not close the finding. | Add mirrored CASE_2 coverage, pending downstream center/signal exclusion, repeated interior-high provenance, prefix lifecycle coverage, and direct Path-B/MIDDLE_PEN ownership assertions. |
| CR-007 | P1 | Endpoint-based `Pen.high/low` plus diagnostic envelope remains the approved rule. Provenance fields and population are statically aligned; runtime verification is outstanding. The new fixture proves repeated low indices but not repeated interior high indices. | Run the deterministic `build_pens()` fixture; correct/add an interior-high repeated-extreme fixture. Keep provenance diagnostic-only and audit consumers before claiming end-to-end exposure. |

## Correction and update rules

1. Keep Finding IDs stable across review rounds.
2. Add each new review/correction report as a new immutable record; do not overwrite prior reports.
3. Opus response statuses may be `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, or `NEEDS_DISCUSSION`; Opus must not mark a Finding `VERIFIED`.
4. The reviewer independently checks code and tests before marking a Finding Fixed/Verified here.
5. A changed Finding status must cite the evidence delta and preserve the prior assessment in the relevant immutable report.
6. Keep the code-under-review SHA distinct from the review-documentation HEAD SHA.
7. State validation limits explicitly. Static inspection is not runtime/test verification.
8. When a prior reviewer conclusion is shown to be wrong, explicitly withdraw it in a new immutable correction report; do not edit the old report.
