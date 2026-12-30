# ChanView Review Index

> Living overview of review reports and Finding status. Review reports are immutable historical records; update this index only when later evidence changes the assessment.

## Governing review documents

- [Review Protocol](REVIEW-PROTOCOL.md) — mandatory process, evidence standards, finding lifecycle, and self-consistency checks.
- [Review Baseline](REVIEW-BASELINE.md) — frozen SEGMENT-V1 decisions, historical CR-000 assessment, and unresolved definitions.

## Review reports

| Review | Reviewer report | Reviewed code commit | Notes |
|---|---|---|---|
| CR-000 | [Consolidated review](CR-000-consolidated-review.md) | `889e368749d090220d61fd9807827f2d32dae910` | Consolidates initial review and all four supplemental re-check/errata records; static review, no tests run. |

## Current Finding status

These statuses reflect the consolidated historical review. They are not claims that Opus has implemented or verified fixes. Recheck current code before changing them.

| Finding | Severity | Status | Scope / next action |
|---|---|---|---|
| CR-001 | P0 | Confirmed / Open | Enforce positive-length common overlap of the candidate segment's first three pens; determine candidate boundary and ownership before implementation. |
| CR-002 | P1 | Confirmed / Open (narrow scope) | All-unknown/all-forming coarse states can incorrectly remain formal. Define and test mixed confirmed + unknown/forming cases separately. |
| CR-003 | P1 | Needs Verification | Audit the shortcut in `build_segments()` and the separate shortcut in `_reverse_confirm()`; distinguish old-segment termination from new-segment establishment. |
| CR-004 | P2 | Confirmed / Open | Correct the ineffective `Bar` open-price validation and define validation ownership. |
| CR-005 | P1 | Suspected / Open | Specify higher-consolidation lifecycle semantics, then test before/during/after the relevant interval. |
| CR-006 | P1 | Coverage Gap / Open | Add deterministic tests for qualification, break/termination/establishment, MIDDLE_PEN, CASE_1/CASE_2, mirrored directions, and pending prefixes. |
| CR-007 | P1 | Confirmed / Open | Use the actual covered normalized-bar envelope for feature-element intervals; audit shared interval semantics with CR-001 and preserve repeated-extreme provenance. |

## Update rules

1. Keep Finding IDs stable across review rounds.
2. Add each new review report as a new immutable record; do not overwrite prior reports.
3. Opus response statuses may be `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, or `NEEDS_DISCUSSION`; Opus must not mark a Finding `VERIFIED`.
4. The reviewer independently checks code and tests before marking a Finding Fixed/Verified here.
5. A changed Finding status must cite the evidence delta and preserve the prior assessment in the relevant report.
6. Keep the code-under-review SHA distinct from the review-documentation HEAD SHA.
7. State validation limits explicitly. Static inspection is not runtime/test verification.
