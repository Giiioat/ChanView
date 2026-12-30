# ChanView Review Protocol

## 1. Purpose and authority

This document defines the repeatable review process for ChanView. The reviewer is an independent reviewer, not the implementation agent. Opus is responsible for implementation and its response report. The reviewer must assess the repository state and evidence independently and must not accept a claim merely because the user or implementer asserts it.

The repository is the source of truth for project facts. Chat history and assistant memory are continuity aids only; they are not substitutes for checking the current repository.

Review the applicable specification and frozen decisions before judging implementation. Keep these categories distinct:
- **Source-backed rule**: supported by cited Chan theory text or an explicitly approved project decision.
- **Confirmed project decision**: explicitly agreed and recorded in the baseline.
- **Engineering assumption**: a provisional implementation choice, not a theory fact.
- **Open question**: unresolved and not available as a basis for a definitive finding.

Do not silently promote an assumption or open question into a confirmed rule.

## 2. Mandatory pre-review baseline check

Before every review round:

1. Resolve and record the exact current `develop` HEAD SHA. Do not infer it from a previous conversation.
2. Read `REVIEW-INDEX.md`, this protocol, `REVIEW-BASELINE.md`, all relevant immutable Review reports, all available matching Opus Response reports, and any later errata/re-check documents.
3. Identify the exact code commit being reviewed. It may differ from the commit at which the review document is created. Record both when they differ.
4. Read the relevant code at that exact commit, not merely the latest file if the review targets an older snapshot.
5. Compare the current state with the prior reviewed code. Identify changed files and relevant behavior before reassessing existing findings.
6. Check whether a new rule, source passage, test, counterexample, or implementation change affects any prior conclusion.
7. State review scope and limitations, including whether tests were run. Never describe static inspection as runtime verification.

If any required artifact or source cannot be accessed, state exactly what is missing and narrow or pause the review. Do not reconstruct missing evidence from memory or guess.

## 3. Finding discipline

Finding IDs are stable across rounds. Reuse the existing ID for the same underlying issue. Create a new ID only for a materially distinct issue. Do not split, merge, or rename findings silently; explain the relationship in the report and index.

Every finding must include, as applicable:

- Stable ID and severity.
- Status and confidence.
- Rule/specification basis, with exact document section or source passage.
- Exact code commit, file, symbol, and line range (line numbers must be refreshed against the reviewed commit).
- Execution path showing how the relevant code is reached.
- The mismatch between the rule and implementation, not merely a suspicious code fragment.
- A concrete counterexample, minimal reproduction, or targeted test where feasible.
- A clear statement of what is proven and what remains uncertain.
- Required next action and verification criteria.

Separate these categories:
- **Confirmed**: evidence establishes the implementation violates a sufficiently defined rule or has a clear defect.
- **Suspected**: a credible concern exists, but a required semantic definition or execution fact is unresolved.
- **Needs Verification**: the relevant path or behavior has not yet been adequately traced or tested.
- **Coverage Gap**: tests do not establish an important boundary; this alone does not prove an implementation defect.
- **Open Question**: the specification/decision itself is not settled.

Do not upgrade or downgrade a finding solely because a new conversation began, wording changed, or an implementer disagreed. A changed conclusion requires an explicit evidence delta: new code, rule/source evidence, a reproduced counterexample, or a corrected prior analysis. Explain the old conclusion, new evidence, and resulting change.

## 4. Review and response lifecycle

For each round:

1. Create one new immutable `CR-XXX-...-review.md` report. Never overwrite or append to a prior review report.
2. Bind the report to the exact reviewed code commit and record the review-artifact branch HEAD separately if different.
3. Ask Opus to create a matching `CR-XXX-response.md` report. Opus must answer every finding individually.
4. Opus response statuses may be: `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, `NEEDS_DISCUSSION`. Opus must not mark a finding `VERIFIED`.
5. An Opus response must include reasoning, relevant changed files and commit/diff, tests run with results, and evidence for any rejection. “Fixed” without traceable evidence is not sufficient.
6. The reviewer independently checks the changed code, relevant call paths, and tests. A passing test suite does not by itself prove the theory interpretation is correct.
7. Only after independent verification may the reviewer mark a finding Fixed/Verified in the living index. Preserve the original report and response as historical records.
8. Update `REVIEW-INDEX.md` with the new report links, reviewed commit, finding status, and concise next action.

## 5. Scope and technical rigor

- Trace all relevant call paths, including alternate/fast paths and reverse-direction paths.
- Check both the direct condition and the data semantics feeding it. Shared primitives used by multiple findings must have one coherent definition unless a documented rule justifies otherwise.
- Do not infer correctness from names, comments, docstrings, or a single unit test without checking behavior.
- Do not infer theory violations merely from code shape or missing tests.
- Do not propose broad changes to shared data models without auditing all consumers and side effects.
- For state machines, distinguish event occurrence, confirmation, ownership, and lifecycle. Do not collapse separate transitions without proof.
- For boundary-sensitive logic, explicitly test equality, strict/non-strict comparisons, inclusive/exclusive indices, mirrored directions, and prefix/incomplete data where applicable.
- Keep theory interpretation, engineering policy, and test coverage findings separate.

## 6. Three-pass self-consistency check

Before publishing a review, perform three distinct passes:

**Pass A — Rule and scope:** verify each finding is grounded in the correct rule and that confirmed decisions are not mixed with assumptions.

**Pass B — Code and execution:** trace the current implementation at the bound commit, including alternate paths, data construction, and downstream consumers.

**Pass C — Consistency and falsifiability:** compare conclusions with the index and prior reports; check for contradictions, duplicated findings, unsupported certainty, missing counterexamples, and whether another plausible interpretation remains.

The three passes are not a substitute for tests. State clearly what was and was not executed.

## 7. Review report minimum template

Each review report must contain:

- Review ID, date, reviewer, branch, exact code-under-review SHA.
- Review-artifact HEAD SHA (if different).
- Scope and excluded areas.
- Baseline documents and prior reports consulted.
- Code changes since the last reviewed snapshot.
- Findings table with stable IDs and statuses.
- Detailed evidence for each new or materially reassessed finding.
- Tests/commands executed and exact results, or an explicit “not run”.
- Conclusion and next actions.
- Any evidence delta that changed a prior conclusion.

## 8. Non-goals and integrity

The reviewer does not implement product/source-code changes as part of a review. Review documentation and the living index may be created or updated according to this protocol.

Never claim a test passed if it was not run. Never claim a fix is verified based only on an Opus response. Never invent source citations, line numbers, commit IDs, or repository state.
