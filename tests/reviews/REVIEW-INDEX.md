# ChanView Review Index

> Living overview of review reports and Finding status. Review reports are immutable historical records; update this index only when later evidence changes the assessment. A correction withdraws an unsupported conclusion without rewriting the original report.

## Governing review documents

- [Review Protocol](REVIEW-PROTOCOL.md) — mandatory process, evidence standards, finding lifecycle, self-audit, and correction procedure.
- [Review Baseline](REVIEW-BASELINE.md) — confirmed SEGMENT-V1 decisions, historical CR-000 assessment, and unresolved definitions.

## Review reports

| Review | Reviewer report | Reviewed code commit | Review-artifact HEAD | Notes |
|---|---|---|---|---|
| CR-000 | [Consolidated review](CR-000-consolidated-review.md) | `889e368749d090220d61fd9807827f2d32dae910` | Historical | Consolidates initial review and supplemental re-check/errata records; static review, no reviewer-run tests. |
| CR-001 | [Independent re-review](CR-001-recheck-0fa5497.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | Immutable original report. Its claim that the approved `start + 2` advancement skips an eligible `start + 1` candidate is withdrawn by CR-002; see correction report. |
| CR-002 | [Correction and independent self-review](CR-002-correction-and-self-review.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | `732cdddb60fcfc47ad75b16aca2225ef3ab37ec9` | Corrects CR-001's candidate-advancement interpretation; identifies stale Baseline wording and a separate provenance verification requirement. Static review; no tests run. |

## Current Finding status

Statuses below reflect the latest evidence, not simply the latest implementation-agent claim. “Runtime unverified” must not be read as “Verified”.

| Finding | Severity | Current assessment | Evidence / next action |
|---|---|---|---|
| CR-001 | P0 | Original missing-overlap-gate defect was addressed in the later code; the CR-001 report's additional allegation against `start + 2` is withdrawn as an incorrect review conclusion. **Static alignment; runtime not independently verified here.** | `specs/chan108-v1.md` §5 and `CR-000-response.md` explicitly approve same-direction advancement to `start + 2`. Run the targeted and full test suites before claiming runtime verification. |
| CR-002 | P1 | Confirmed / Open at CR-000; candidate implementation aligns by static inspection, runtime unverified. | Verify all-unknown and mixed-state behavior with deterministic tests and full suite. |
| CR-003 | P1 | Needs Verification / Open. | Audit both third-pen shortcut paths independently; establish exact Lesson-71 premises, pen ownership, and old/new segment confirmation semantics. Add mirrored tests. |
| CR-004 | P2 | Candidate fix aligns by static inspection; runtime unverified. | Independently run targeted Bar/cleaning test and full suite. |
| CR-005 | P1 | Latest-known-posture decision is recorded; implementation aligns by static inspection, runtime unverified. | Verify with generated real-analysis cases and run tests. |
| CR-006 | P1 | Coverage Gap / Open. | Add deterministic tests for break/termination/establishment separation, MIDDLE_PEN, CASE_1/CASE_2 mirrored cases, pending prefixes, and preservation of every repeated diagnostic-extreme provenance position. |
| CR-007 | P1 | Endpoint-based `Pen.high/low` plus diagnostic envelope is the approved rule; old full-envelope-as-canonical allegation is superseded. Diagnostic computation has not been independently runtime-verified. | Add/run a deterministic synthetic `build_pens()` fixture for an interior extreme and repeated equal extrema. Preserve all matching provenance positions per Baseline §3.2. |

## Correction and update rules

1. Keep Finding IDs stable across review rounds.
2. Add each new review/correction report as a new immutable record; do not overwrite prior reports.
3. Opus response statuses may be `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, or `NEEDS_DISCUSSION`; Opus must not mark a Finding `VERIFIED`.
4. The reviewer independently checks code and tests before marking a Finding Fixed/Verified here.
5. A changed Finding status must cite the evidence delta and preserve the prior assessment in the relevant immutable report.
6. Keep the code-under-review SHA distinct from the review-documentation HEAD SHA.
7. State validation limits explicitly. Static inspection is not runtime/test verification.
8. When a prior reviewer conclusion is shown to be wrong, explicitly withdraw it in a new immutable correction report; do not edit the old report.
