# ChanView Review Index

> Living overview of review reports and Finding status. Review reports are immutable historical records; update this index only when later evidence changes the assessment.

## Governing review documents

- [Review Protocol](REVIEW-PROTOCOL.md) — mandatory process, evidence standards, finding lifecycle, and self-consistency checks.
- [Review Baseline](REVIEW-BASELINE.md) — frozen SEGMENT-V1 decisions, historical CR-000 assessment, and unresolved definitions.

## Review reports

| Review | Reviewer report | Reviewed code commit | Notes |
|---|---|---|---|
| CR-000 | [Consolidated review](CR-000-consolidated-review.md) | `889e368749d090220d61fd9807827f2d32dae910` | Consolidates initial review and all four supplemental re-check/errata records; static review, no tests run. |
| CR-001 | [Independent re-review](CR-001-recheck-0fa5497.md) | `0fa5497eac4aa2c3e0df96ca45c066461643771b` | Static re-review of Opus changes and response; no reviewer-run tests. CR-001 remains open because the +2 skip can miss an eligible start+1 candidate. |

## Current Finding status

Statuses below distinguish historical findings from implementation claims. No fix is marked Verified unless the reviewer independently checks the relevant code and tests.

| Finding | Severity | Status | Scope / next action |
|---|---|---|---|
| CR-001 | P0 | Confirmed / Open — partial implementation | Positive-overlap gate exists, but unconditional `start += 2` can skip an eligible opposite-direction candidate at start+1. Resolve candidate ownership and add a regression before closing. |
| CR-002 | P1 | Confirmed / Open — candidate fix, runtime unverified | The all-unknown/all-forming guard and mixed-state engineering contract match the recorded decision by static inspection. Run targeted and full tests before marking fixed. |
| CR-003 | P1 | Needs Verification / Open | Audit both third-pen shortcut paths independently; establish exact Lesson-71 premises, pen ownership, and old-segment/new-segment confirmation semantics. Add mirrored tests. |
| CR-004 | P2 | Confirmed / Open — candidate fix, runtime unverified | No-op removed; `clean_bars()` owns OHLC consistency checks. Run the targeted test and full suite before marking fixed. |
| CR-005 | P1 | Suspected / Open — lifecycle decision recorded, implementation unverified | Latest-known-posture selection matches the recorded decision by static inspection. Verify with generated real-analysis cases and run tests. |
| CR-006 | P1 | Coverage Gap / Open | New CR-000 tests add partial coverage. Still needed: start+1 candidate, break/termination/establishment separation, MIDDLE_PEN, CASE_1/CASE_2 mirrored cases, pending prefixes, deterministic envelope/provenance tests. |
| CR-007 | P1 | Re-scoped by explicit user ruling; implementation unverified | Endpoint-based `Pen.high/low` is now intentional; envelope is diagnostic only. Add deterministic `build_pens()` coverage for the envelope calculation, then run tests. |

## Update rules

1. Keep Finding IDs stable across review rounds.
2. Add each new review report as a new immutable record; do not overwrite prior reports.
3. Opus response statuses may be `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, or `NEEDS_DISCUSSION`; Opus must not mark a Finding `VERIFIED`.
4. The reviewer independently checks code and tests before marking a Finding Fixed/Verified here.
5. A changed Finding status must cite the evidence delta and preserve the prior assessment in the relevant report.
6. Keep the code-under-review SHA distinct from the review-documentation HEAD SHA.
7. State validation limits explicitly. Static inspection is not runtime/test verification.
