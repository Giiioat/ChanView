# ChanView Review Index

> Living overview of review reports and Finding status. Review reports are normally immutable historical records. The user explicitly requested consolidation of the post-ac62ab4 review documents into one CR-007 report; this exception and the retained evidence are recorded in that report.

## Governing review documents

- [Review Protocol](REVIEW-PROTOCOL.md) — mandatory process, evidence standards, finding lifecycle, and self-audit.
- [Review Baseline](REVIEW-BASELINE.md) — confirmed SEGMENT-V1 decisions and historical assessments. It is not the theory criterion for source-only reviews.

## Review reports

| Review | Reviewer report | Reviewed code commit | Review-artifact HEAD at review start | Notes |
|---|---|---|---|---|
| CR-000 | [Consolidated review](CR-000-consolidated-review.md) | 889e368749d090220d61fd9807827f2d32dae910 | Historical | Consolidates initial review and supplemental re-check/errata records; static review, no reviewer-run tests. |
| CR-001 | P0 | **Verified at 249a4c9.** The synthetic test proves production `analyze()` emits `gate_skipped` without manual injection, then checks `_to_json()` and `/api/analyze` handler response count/detail. The source-fetch boundary is stubbed; real TCP socket behavior is not claimed. | Preserve the deterministic handler-level test; see CR-016 and Actions run 52984163437. |
| CR-002 | P1 | **Verified at 249a4c9.** All-forming, mixed confirmed+forming, forming+unknown, and pinned 30m real-series tests passed; tracked fixture exists and JUnit reports no skips. | Preserve tests for the confirmed engineering contract; see CR-016 / run 52984163437. |
| CR-003 | P1 | **Verified at ac62ab4; regression suite passed again at 249a4c9.** The Lesson-71 §7 outcome-1/outcome-2 branch tests in both directions are included in the 67-test full suite. | Preserve deterministic branch tests. CR-006 was a separate coverage gap and is now closed in CR-016; this does not expand CR-003's original Verified scope. |
| CR-004 | P2 | **Verified at 249a4c9.** Bar hard-invariant and centralized `clean_bars()` validation tests passed with an injected fixed `now`; sorting, keep-last deduplication, invalid-row drops, tail removal, and index reset were exercised. | Keep fixed-clock deterministic tests; see CR-016 / run 52984163437. |
| CR-005 | P1 | **Verified at 249a4c9.** Synthetic latest-known-posture lifecycle and pinned 30m series tests passed, including pre-confirmation visibility, effective confirmation index, and later posture replacement. | Preserve lifecycle assertions and pinned fixture; see CR-016 / run 52984163437. |
| CR-006 | P1 | **Verified at 249a4c9（coverage gap closed）.** Outcome-2 restored-pen standard-feature effect and production-path spy/negative control pass in both directions; equality boundaries include the downward mirror; the exact-SHA CR-006 job independently recomputed before/after sample600, daily and 30m results with `RESULT: MATCH`. | Preserve spy/negative-control, mirrored equality and full-history reproduction. Scope is test coverage and pinned impact reproduction, not a blanket theory proof; see CR-016 / run 52984163437. |
| CR-007 | P1 | **Verified at ac62ab4; regression suite passed again at 249a4c9.** The deterministic `build_pens()` endpoint/envelope/repeated-extreme provenance test remains in the full 67-test suite and passed. | Keep endpoint/envelope/provenance semantics separate; verification remains limited to the recorded Finding scope. |
| CR-010 | [Independent follow-up review](CR-010-follow-up-review.md) | 02f6663aecd53d372b59d16af0a114d81ef26c52 | 02f6663aecd53d372b59d16af0a114d81ef26c52 | Reassesses CR-006 after Opus test/script changes. No product/spec changes; reviewer tests and real-data reproduction not run. CR-006 remains Coverage Gap / Open. CR-008/009 IDs are not reused because those reports were previously removed at the user's request. |
| CR-011 | [Independent follow-up review](CR-011-follow-up-review.md) | 02f6663aecd53d372b59d16af0a114d81ef26c52 | dc903e4a6c2ed706e2d39ae2dc4a5c7531b4d86f | Rechecks CR-006 evidence at the same code SHA. Equality mirror assertions are now present; outcome-2 coverage is improved but lacks direct production-path observation/negative control. Impact script checks only after and requires ignored data_cache inputs. No reviewer-run tests/CI; CR-006 remains Coverage Gap / Open. |
| CR-012 | [Independent follow-up review](CR-012-follow-up-review.md) | 9018ea644807a0c9876d1519008c66a33fad7643 | 9018ea644807a0c9876d1519008c66a33fad7643 | Rechecks Opus spy/negative-control and pinned before/after assets. Source-level gaps are addressed; reviewer could not run tests/reproduction because GitHub clone DNS failed and no Actions run exists. CR-006 remains Coverage Gap / Open pending independent execution. |
| CR-013 | [Independent verification follow-up](CR-013-follow-up-review.md) | 9018ea644807a0c9876d1519008c66a33fad7643 | 1affe8366eee37074094891d0594c46bb9a8441a | Reviewer independently ran CR-003 targeted tests (19 passed), full suite (62 passed), and CR-006 reproduction. Pinned inputs and all after results match; before snapshot could not be recomputed because the supplied ZIP has no Git history. CR-006 remains Open with narrowed residual scope. |
| CR-014 | [Independent follow-up review](CR-014-follow-up-review.md) | 100c6642561d76eafa5eb9e2d2b3f5181c7174da | 100c6642561d76eafa5eb9e2d2b3f5181c7174da | Static review of CR-001/002/004/005 test additions and CR-006 before-reproduction claim. No product/spec changes. Reviewer could not clone or run tests; CR-001 API integration coverage remains incomplete and CR-006 remains Open. |
| CR-015 | [Testing infrastructure follow-up](CR-015-testing-infrastructure.md) | ee5f46b7cd00031ea2eae24644b43b99ccff6566 | ee5f46b7cd00031ea2eae24644b43b99ccff6566 | Defines an exact-commit GitHub Actions workflow proposal and remote-CI evidence rules to bypass Reviewer-container DNS failures. No workflow exists yet; no tests were run and no Finding status changed. |
| CR-014/015 response | [Opus response and implementation](CR-014-CR-015-response.md) | — (test/workflow only; base ee5f46b) | 8c3582373bb361ff4e4ec8b6717495a879ecce9a | Implementer response and test/workflow changes; exact-SHA run 52984163437 was independently inspected by Reviewer in CR-016 (33 focused / 67 full passed; CR-006 `RESULT: MATCH`; JUnit XML inspected). No product/spec changes. |
| CR-016 | [Independent follow-up review and Actions verification](CR-016-follow-up-review.md) | 249a4c9a7b96aca33c6cca5480591ce4ca33766b | 8c3582373bb361ff4e4ec8b6717495a879ecce9a | Independently verified exact-SHA Actions run 52984163437: 33 focused / 67 full passed, 0 failures/errors/skips; CR-006 before/after reproduction `RESULT: MATCH`; CR-001/002/004/005 runtime evidence verified. No product/source/spec changes. |

CR-003 is a stable Finding ID for the third-pen/turning-point state-machine issue, not the review-round number. Review-documentation commits are not implementation progress. Original PDF scans were not inspected; source-text evidence and its limitations are stated in each report. CR-015 records the original remote test-execution proposal; implementation and independent run verification are recorded in the CR-014/015 response and CR-016. The protocol now requires exact-SHA verification and inspection of Actions job steps/logs before CI results can count as Reviewer evidence.

## Current Finding status

Statuses below reflect the latest evidence, not simply the latest implementation-agent claim. “Runtime unverified” must not be read as “Verified”.

| Finding | Severity | Current assessment | Evidence / next action |
|---|---|---|---|
| CR-001 | P0 | **Verified at 249a4c9.** The synthetic test proves production `analyze()` emits `gate_skipped` without manual injection, then checks `_to_json()` and `/api/analyze` handler response count/detail. The source-fetch boundary is stubbed; real TCP socket behavior is not claimed. | Preserve the deterministic handler-level test; see CR-016 and Actions run 52984163437. |
| CR-002 | P1 | **Verified at 249a4c9.** All-forming, mixed confirmed+forming, forming+unknown, and pinned 30m real-series tests passed; tracked fixture exists and JUnit reports no skips. | Preserve tests for the confirmed engineering contract; see CR-016 / run 52984163437. |
| CR-003 | P1 | **Verified at ac62ab4; regression suite passed again at 249a4c9.** The Lesson-71 §7 outcome-1/outcome-2 branch tests in both directions are included in the 67-test full suite. | Preserve deterministic branch tests. CR-006 was a separate coverage gap and is now closed in CR-016; this does not expand CR-003's original Verified scope. |
| CR-004 | P2 | **Verified at 249a4c9.** Bar hard-invariant and centralized `clean_bars()` validation tests passed with an injected fixed `now`; sorting, keep-last deduplication, invalid-row drops, tail removal, and index reset were exercised. | Keep fixed-clock deterministic tests; see CR-016 / run 52984163437. |
| CR-005 | P1 | **Verified at 249a4c9.** Synthetic latest-known-posture lifecycle and pinned 30m series tests passed, including pre-confirmation visibility, effective confirmation index, and later posture replacement. | Preserve lifecycle assertions and pinned fixture; see CR-016 / run 52984163437. |
| CR-006 | P1 | **Verified at 249a4c9（coverage gap closed）.** Outcome-2 restored-pen standard-feature effect and production-path spy/negative control pass in both directions; equality boundaries include the downward mirror; the exact-SHA CR-006 job independently recomputed before/after sample600, daily and 30m results with `RESULT: MATCH`. | Preserve spy/negative-control, mirrored equality and full-history reproduction. Scope is test coverage and pinned impact reproduction, not a blanket theory proof; see CR-016 / run 52984163437. |
| CR-007 | P1 | **Verified at ac62ab4; regression suite passed again at 249a4c9.** The deterministic `build_pens()` endpoint/envelope/repeated-extreme provenance test remains in the full 67-test suite and passed. | Keep endpoint/envelope/provenance semantics separate; verification remains limited to the recorded Finding scope. |

## Correction and update rules

1. Keep Finding IDs stable across review rounds.
2. Add each new review/correction report as a new immutable record. Do not overwrite or append to prior round reports.
3. Opus response statuses may be ACCEPTED, FIXED, REJECTED, PARTIALLY_FIXED, BLOCKED, or NEEDS_DISCUSSION; Opus must not mark a finding VERIFIED.
4. The reviewer independently checks code and tests before marking a finding Fixed/Verified here.
5. A changed Finding status must cite the evidence delta and preserve the prior assessment.
6. Keep the code-under-review SHA distinct from the review-documentation HEAD SHA.
7. State validation limits explicitly. Static inspection is not runtime/test verification.
8. When a prior reviewer conclusion is shown to be wrong, explicitly withdraw it and record why. Do not defend it for consistency's sake.
