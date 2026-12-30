# ChanView Review Index

> Living overview of review reports and Finding status.
> Individual Review and Response reports are immutable historical records; update this index as later rounds independently verify fixes.

## Governing review documents

- [Review Protocol](REVIEW-PROTOCOL.md) — mandatory process, evidence standards, finding lifecycle, and self-consistency checks.
- [Review Baseline](REVIEW-BASELINE.md) — frozen SEGMENT-V1 decisions, historical CR-000 assessment, and unresolved definitions. Revalidate against current code before each review.

## Review reports

| Review | Reviewer report | Supplemental record | Reviewed code commit | Notes |
|---|---|---|---|---|
| CR-000 | [Initial static review](CR-000-initial-static-review.md) | [First re-check errata](CR-000-errata.md); [Second re-check correction](CR-000-recheck-2.md); [Third re-check finding](CR-000-recheck-3.md); [Fourth re-check clarification](CR-000-recheck-4.md) | `889e368749d090220d61fd9807827f2d32dae910` | Static review; no tests run |

## Current Finding status

These are review assessments, not claims that Opus has implemented or verified fixes.

| Finding | Severity | Current status | Scope / next action |
|---|---|---|---|
| CR-001 | P0 | Confirmed / Open | Enforce positive-length common overlap of the candidate segment's first three pens; derive correct candidate boundary and ownership before implementation. |
| CR-002 | P1 | Confirmed / Open; mixed-state contract needs specification | All-unknown/all-forming coarse states can incorrectly remain formal. Decide and test mixed confirmed + unknown/forming cases. |
| CR-003 | P1 | Needs Verification | Independently audit the direct shortcut in `build_segments()` and the shortcut in `_reverse_confirm()`; distinguish old-segment termination from new-segment establishment. |
| CR-004 | P2 | Confirmed / Open | Replace or remove the no-op Bar open-price check and define validation ownership. |
| CR-005 | P1 | Suspected / Open | Specify whether higher-consolidation state is active-span-only or persistent historical posture, then test before/during/after. |
| CR-006 | P1 | Coverage Gap / Open | Add deterministic tests for qualification, damage/termination/establishment, MIDDLE_PEN, CASE_1/CASE_2, mirrored and pending-prefix cases. |\n| CR-007 | P1 | Confirmed / Open | Feature-element intervals must use the actual covered normalized-bar envelope; audit shared interval semantics with CR-001 first-three-pen qualification and preserve repeated-extreme provenance. |

## Review protocol

1. Each review round receives a new `CR-XXX-...-review.md` report bound to an exact code commit.
2. Opus writes the matching `CR-XXX-response.md`, with per-Finding reasoning, disposition, changed files, diff/commit, and test evidence.
3. Opus may use `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, or `NEEDS_DISCUSSION`; it must not mark a finding `VERIFIED`.
4. The reviewer independently checks the code and tests before changing a Finding to Fixed/Verified in this index.
5. Prior reports are not overwritten. Corrections are added as clearly named supplemental records.
6. Review scope and validation limits must be explicit. Static inspection must not be described as runtime/test verification.

## Validation boundary

CR-000 and its three supplemental re-check documents are static reviews. No project code was changed and no tests were run during those reviews.
