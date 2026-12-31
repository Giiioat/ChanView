# ChanView Review Index

> Living overview of review reports and Finding status. Review reports are normally immutable historical records. The user explicitly requested consolidation of the post-ac62ab4 review documents into one CR-007 report; this exception and the retained evidence are recorded in that report.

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
| CR-007 | [Consolidated independent review](CR-007-follow-up-review.md) | ac62ab4e06735bf020bd7d2c5e4a723ea023aae6 | ac62ab4e06735bf020bd7d2c5e4a723ea023aae6 | 唯一保留的本轮审查报告。合并目标 SHA 的静态复核与 Actions 完整测试证据：CR-003、CR-007 Verified；CR-006 Coverage Gap / Open。按用户明确要求，将后续重复报告整理进本文件，并从当前目录移除 CR-008、CR-009 独立文件。|
| CR-010 | [Independent follow-up review](CR-010-follow-up-review.md) | 02f6663aecd53d372b59d16af0a114d81ef26c52 | 02f6663aecd53d372b59d16af0a114d81ef26c52 | Reassesses CR-006 after Opus test/script changes. No product/spec changes; reviewer tests and real-data reproduction not run. CR-006 remains Coverage Gap / Open. CR-008/009 IDs are not reused because those reports were previously removed at the user's request. |
| CR-011 | [Independent follow-up review](CR-011-follow-up-review.md) | 02f6663aecd53d372b59d16af0a114d81ef26c52 | dc903e4a6c2ed706e2d39ae2dc4a5c7531b4d86f | Rechecks CR-006 evidence at the same code SHA. Equality mirror assertions are now present; outcome-2 coverage is improved but lacks direct production-path observation/negative control. Impact script checks only after and requires ignored data_cache inputs. No reviewer-run tests/CI; CR-006 remains Coverage Gap / Open. |
| CR-012 | [Independent follow-up review](CR-012-follow-up-review.md) | 9018ea644807a0c9876d1519008c66a33fad7643 | 9018ea644807a0c9876d1519008c66a33fad7643 | Rechecks Opus spy/negative-control and pinned before/after assets. Source-level gaps are addressed; reviewer could not run tests/reproduction because GitHub clone DNS failed and no Actions run exists. CR-006 remains Coverage Gap / Open pending independent execution. |
| CR-013 | [Independent verification follow-up](CR-013-follow-up-review.md) | 9018ea644807a0c9876d1519008c66a33fad7643 | 1affe8366eee37074094891d0594c46bb9a8441a | Reviewer independently ran CR-003 targeted tests (19 passed), full suite (62 passed), and CR-006 reproduction. Pinned inputs and all after results match; before snapshot could not be recomputed because the supplied ZIP has no Git history. CR-006 remains Open with narrowed residual scope. |
| CR-014 | [Independent follow-up review](CR-014-follow-up-review.md) | 100c6642561d76eafa5eb9e2d2b3f5181c7174da | 100c6642561d76eafa5eb9e2d2b3f5181c7174da | Static review of CR-001/002/004/005 test additions and CR-006 before-reproduction claim. No product/spec changes. Reviewer could not clone or run tests; CR-001 API integration coverage remains incomplete and CR-006 remains Open. |
| CR-015 | [Testing infrastructure follow-up](CR-015-testing-infrastructure.md) | ee5f46b7cd00031ea2eae24644b43b99ccff6566 | ee5f46b7cd00031ea2eae24644b43b99ccff6566 | Defines an exact-commit GitHub Actions workflow proposal and remote-CI evidence rules to bypass Reviewer-container DNS failures. No workflow exists yet; no tests were run and no Finding status changed. |
| CR-014/015 response | [Opus response and implementation](CR-014-CR-015-response.md) | — (test/workflow only; base ee5f46b) | 8ab6d1bb6e669ec58c72a6e002795e6bec301883 | Implementer report (not Verified): CR-001 true `analyze()→_to_json()→HTTP handler` chain test without manual injection; CR-004 tests use fixed `now`; `.github/workflows/chanview-review-tests.yml` added as exact-SHA manual workflow (focused+full pytest with JUnit artifacts, separate CR-006 reproduce job). Local runs: 67/67 and CR-006 `RESULT: MATCH`; workflow then triggered at exact SHA `249a4c9a7b96aca33c6cca5480591ce4ca33766b` — run 52984163437 success (both jobs, all steps). Reviewer must still read steps/logs/JUnit XML per CR-015 §4 before upgrading. |

CR-003 is a stable Finding ID for the third-pen/turning-point state-machine issue, not the review-round number. Review-documentation commits are not implementation progress. Original PDF scans were not inspected; source-text evidence and its limitations are stated in each report. CR-015 records a proposed remote test-execution path only; it does not constitute a test run or a status upgrade. The protocol now requires exact-SHA verification and inspection of Actions job steps/logs before CI results can count as Reviewer evidence.

## Current Finding status

Statuses below reflect the latest evidence, not simply the latest implementation-agent claim. “Runtime unverified” must not be read as “Verified”.

| Finding | Severity | Current assessment | Evidence / next action |
|---|---|---|---|
| CR-001 | P0 | Original missing-overlap-gate defect was addressed; the allegation against approved start + 2 advancement remains withdrawn. Implementer now reports a true-chain test (CR-014-CR-015-response): synthetic bars make production `analyze()` itself emit `gate_skipped` (no manual assignment), carried through `_to_json()` and the real `server.H` handler. Reviewer verification still pending. | Reviewer to run the chain test at an exact SHA via the new Actions workflow (or a complete checkout) and confirm the handler-level assertions. See CR-014 response. |
| CR-002 | P1 | Implementation and new forming+unknown test align statically with the approved all-unknown/forming and mixed-state engineering contract. Runtime unverified by Reviewer. | Independently run deterministic CR-002 tests and full suite. See CR-014. |
| CR-003 | P1 | **Verified at ac62ab4.** GitHub Actions run 52887767020 checked out this exact code SHA and completed the full suite (60 passed). The Lesson-71 §7 outcome-1/outcome-2 tests run in both directions; static call-path review agrees with the assertions. | Preserve current deterministic branch tests. CR-006's deeper outcome-2 downstream-observability gap remains separately open and must not be conflated with this Finding's verified branch behavior. |
| CR-004 | P2 | Candidate fix and clean_bars boundary tests align statically with the approved validation ownership. Implementer updated the tests to pass a fixed `now` (no real-clock dependence) per CR-014; runtime unverified by Reviewer. | Independently run targeted Bar/cleaning test and full suite at an exact SHA via the new Actions workflow. See CR-014 response. |
| CR-005 | P1 | Latest-known-posture implementation and added pinned-series lifecycle assertions align statically with the user-confirmed decision; runtime unverified by Reviewer. | Independently run real-series and synthetic lifecycle tests. See CR-014. |
| CR-006 | P1 | **Coverage Gap / Open（生产路径 spy/负对照与 after 已由 CR-013 Reviewer 独立运行；before 旧快照复算仍仅有实现方自报）.** Implementer re-ran the full-history before/after reproduction locally (`RESULT: MATCH`, exit 0) and added a dedicated `cr006-reproduce` Actions job per CR-015; no Actions run exists for the target SHA yet. | Trigger the exact-SHA workflow, then have the Reviewer read the run steps/logs; or re-run in a complete checkout containing `51d50e8...`. Do not treat the implementer report as independent verification. See CR-014 response. |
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
