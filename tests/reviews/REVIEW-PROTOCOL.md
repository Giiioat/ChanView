# ChanView Review Protocol

## 1. Purpose and authority

This document defines the repeatable review process for ChanView. The reviewer is independent of the implementation agent. Opus is responsible for implementation and its response report; the reviewer independently assesses repository state and evidence.

The repository is the source of truth. Chat history and assistant memory are continuity aids only.

Keep these categories distinct:
- **Source-backed rule**: supported by cited Chan theory text or an applicable normative specification.
- **Confirmed project decision**: explicitly agreed and recorded in the baseline.
- **Engineering assumption**: provisional implementation choice, not a theory fact.
- **Open question**: unresolved and not a basis for a definitive finding.

Do not silently promote an assumption or open question into a confirmed rule.

## 2. Mandatory pre-review baseline check

Before every review round:

1. Resolve and record the exact current `develop` HEAD SHA.
2. Read this protocol, `REVIEW-BASELINE.md`, `REVIEW-INDEX.md`, the current consolidated review record, relevant prior immutable reports, and matching Opus response reports.
3. Identify the exact code commit under review. It may differ from the commit containing review documentation; record both.
4. Read relevant code at that exact commit, not merely the latest file when reviewing an older snapshot.
5. Compare current code with the prior reviewed snapshot and identify changed files and behavior.
6. Check whether new rules, source passages, tests, counterexamples, or implementation changes affect prior findings.
7. State scope and limitations, including whether tests were run. Static inspection is not runtime verification.

If required evidence cannot be accessed, state what is missing and narrow or pause the review. Do not reconstruct evidence from memory or guess.

## 3. Finding discipline

Finding IDs are stable across rounds. Reuse an ID for the same underlying issue; create a new ID only for a materially distinct issue. Do not silently split, merge, or rename findings.

Every finding should include, as applicable:
- Stable ID, severity, status, and confidence.
- Rule/specification basis with exact section or source passage.
- Exact reviewed code commit, file, symbol, and refreshed line range.
- Execution path showing how the code is reached.
- The rule/implementation mismatch, not merely a suspicious fragment.
- A concrete counterexample, minimal reproduction, or targeted test where feasible.
- What is proven and what remains uncertain.
- Required next action and verification criteria.

Statuses:
- **Confirmed**: evidence establishes a violation of a sufficiently defined rule or a clear defect.
- **Suspected**: credible concern, but a semantic definition or execution fact remains unresolved.
- **Needs Verification**: path or behavior has not been adequately traced or tested.
- **Coverage Gap**: tests do not establish an important boundary; this alone does not prove a defect.
- **Open Question**: the specification or decision itself is unsettled.

A status change requires an explicit evidence delta: new code, rule/source evidence, reproduced counterexample, or corrected analysis. Explain the prior conclusion, new evidence, and reason for change.

## 4. Review and response lifecycle

1. Create one new immutable `CR-XXX-...-review.md` report per review round. Never overwrite or append to a prior round's report.
2. Bind the report to the exact reviewed code commit and record the review-artifact HEAD separately if different.
3. Ask Opus for a matching `CR-XXX-response.md` report answering every finding individually.
4. Opus response statuses may be `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, or `NEEDS_DISCUSSION`. Opus must not mark a finding `VERIFIED`.
5. Opus must provide reasoning, changed files and commit/diff, tests run and results, and evidence for any rejection. “Fixed” without traceable evidence is insufficient.
6. The reviewer independently checks changed code, relevant call paths, and tests. A passing suite does not by itself prove the theory interpretation.
7. Only after independent verification may the reviewer mark a finding Fixed/Verified in the living index.
8. Update `REVIEW-INDEX.md` with report links, reviewed commit, finding status, and next action. Preserve round reports as immutable history.

## 5. Scope and technical rigor

- Trace relevant call paths, including alternate/fast and reverse-direction paths.
- Check direct conditions and the semantics of data feeding them.
- Do not infer correctness from names, comments, docstrings, or one unit test without checking behavior.
- Do not infer theory violations merely from code shape or missing tests.
- Audit all consumers before proposing changes to shared data models.
- For state machines, distinguish event occurrence, confirmation, ownership, and lifecycle.
- For boundary-sensitive logic, check equality, strict/non-strict comparisons, inclusive/exclusive indices, mirrored directions, and incomplete prefixes.
- Keep theory interpretation, engineering policy, and test-coverage findings separate.

## 6. Three-pass self-consistency check

Before publishing, perform three passes:

**Pass A — Rule and scope:** confirm each finding is grounded in the correct rule and that decisions are not mixed with assumptions.

**Pass B — Code and execution:** trace the implementation at the bound commit, including alternate paths, data construction, and downstream consumers.

**Pass C — Consistency and falsifiability:** compare conclusions with the index and prior reports; check contradictions, duplicate findings, unsupported certainty, missing counterexamples, and plausible alternative interpretations.

These passes do not replace tests. State clearly what was and was not executed.

## 7. Review report minimum template

Each report must contain:
- Review ID, date, reviewer, branch, exact code-under-review SHA.
- Review-artifact HEAD SHA, if different.
- Scope and excluded areas.
- Baseline documents and prior reports consulted.
- Code changes since the last reviewed snapshot.
- Findings table with stable IDs and statuses.
- Detailed evidence for each new or materially reassessed finding.
- Tests/commands executed and exact results, or explicit “not run”.
- Conclusion and next actions.
- Evidence delta for any changed prior conclusion.

## 8. Integrity

The reviewer does not implement product/source-code changes as part of a review. Review documentation and the living index may be maintained under this protocol.

Never claim a test passed if it was not run. Never claim a fix is verified based only on an Opus response. Never invent source citations, line numbers, commit IDs, or repository state.
