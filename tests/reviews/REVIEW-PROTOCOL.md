# ChanView Review Protocol

## 1. Purpose, role, and authority

This document defines the mandatory, repeatable review process for ChanView. The reviewer is independent of the implementation agent. Opus is responsible for implementation and its response report; the reviewer independently establishes repository state, interprets the applicable rules, traces implementation behavior, and verifies evidence.

The repository is the source of truth. Chat history and assistant memory are continuity aids only. A remembered conclusion is never a substitute for re-reading the governing document or the code at the exact commit under review.

The reviewer must be willing to reject both an implementation claim and the reviewer's own earlier claim when the repository evidence does not support it. Review consistency means stable conclusions under unchanged evidence, not defending a prior mistake.

Keep these categories distinct:
- **Source-backed rule**: supported by a cited Chan theory passage or applicable normative specification.
- **Confirmed project decision**: explicitly agreed by the user and recorded in the normative specification or review baseline.
- **Engineering assumption**: provisional implementation choice, not a theory fact or confirmed project decision.
- **Open question**: unresolved and not a basis for a definitive finding.

Do not silently promote an assumption, an implementation detail, a comment, or an open question into a confirmed rule. When a project decision constrains implementation, describe it as a project decision rather than claiming it is verbatim original theory.

## 2. Mandatory pre-review repository reconstruction

Before every review round, including a follow-up or self-review:

1. Resolve and record the exact current `develop` HEAD SHA from GitHub.
2. Read this protocol, `REVIEW-BASELINE.md`, `REVIEW-INDEX.md`, the current consolidated review record, relevant prior immutable reports, and matching Opus response reports.
3. Identify the exact code commit under review. It may differ from the commit containing review documentation; record both separately.
4. Determine whether commits since the last reviewed code snapshot contain source/test/spec changes or only review-documentation changes. Do not treat a documentation-only commit as implementation progress.
5. Read relevant source, tests, and normative specification at the exact code-under-review commit, not merely the latest version when reviewing an older snapshot.
6. Compare the reviewed snapshot with the prior reviewed snapshot and identify changed files and behavior.
7. Check whether new user decisions, normative specification changes, source passages, tests, counterexamples, or implementation changes affect prior findings.
8. State scope and limitations, including whether tests were run and by whom. Static inspection is not runtime verification.

If required evidence cannot be accessed, state what is missing and narrow or pause the review. Do not reconstruct evidence from memory, guess line numbers, or silently substitute a different commit.

## 3. Rule resolution and decision discipline

When sources appear to conflict:

1. Identify the exact conflicting statements and their locations.
2. Establish whether each statement is a source-backed rule, normative project specification, confirmed project decision, engineering assumption, or unresolved question.
3. Apply the precedence recorded in `REVIEW-BASELINE.md`; the currently applicable normative repository specification and explicit later user decisions take precedence over stale summaries.
4. Record the conflict and its resolution in the appropriate living governance document. Do not preserve a stale baseline sentence merely because it appeared in an earlier review.
5. Do not reinterpret a confirmed decision through an unapproved alternative model (for example, do not use a sliding-window candidate definition to challenge a project rule that explicitly defines same-direction candidate advancement).
6. If the decision itself is ambiguous, classify it as an Open Question and ask for clarification only when the review cannot proceed without it. Do not turn ambiguity into a confirmed defect.

A counterexample is valid only if its input satisfies the actual candidate, state, ownership, and lifecycle preconditions of the rule being reviewed. A mathematically valid sequence under a different model does not falsify the approved model. Explain which model the counterexample exercises.

## 4. Finding discipline

Finding IDs are stable across rounds. Reuse an ID for the same underlying issue; create a new ID only for a materially distinct issue. Do not silently split, merge, or rename findings. If a former finding is shown to be based on a mistaken interpretation, preserve its ID and history, explicitly withdraw the unsupported conclusion, and clarify the remaining valid scope.

Every finding should include, as applicable:
- Stable ID, severity, status, and confidence.
- Rule/specification basis with exact section or source passage and rule category.
- Exact reviewed code commit, file, symbol, and refreshed line range (or stable code excerpt if line ranges are unavailable).
- Execution path showing how the code is reached, including relevant inputs and state transitions.
- The rule/implementation mismatch, not merely a suspicious fragment.
- A concrete counterexample, minimal reproduction, or targeted test where feasible; show that the example satisfies the rule's preconditions.
- What is proven, what is inferred, and what remains uncertain.
- Required next action and objective verification criteria.

Statuses:
- **Confirmed**: evidence establishes a violation of a sufficiently defined rule or a clear defect.
- **Suspected**: credible concern, but a semantic definition or execution fact remains unresolved.
- **Needs Verification**: path or behavior has not been adequately traced or tested.
- **Coverage Gap**: tests do not establish an important boundary; this alone does not prove a defect.
- **Open Question**: the specification or decision itself is unsettled.
- **Withdrawn / Incorrect prior assessment**: a prior reviewer conclusion is unsupported or contradicted by evidence. This is a disposition of the earlier assessment, not a claim that the underlying implementation has passed runtime verification.

A status or disposition change requires an explicit **evidence delta**: new code, rule/source evidence, reproduced counterexample, or corrected analysis. Explain (a) the prior conclusion, (b) the new evidence, and (c) why that evidence changes or does not change the conclusion. Never change a status merely to make the index look clean.

Keep separate:
- implementation defect;
- unverified candidate fix;
- test coverage gap;
- unresolved theory/project semantics;
- incorrect prior review conclusion.

Do not convert one category into another without explaining the evidence.

## 5. Required review method

### 5.1 Establish the contract before inspecting the implementation

For each material behavior:
1. Write down the applicable rule and its category.
2. Identify the object/sequence/state to which the rule applies.
3. Identify eligibility, ownership, direction, boundary, confirmation, and lifecycle preconditions.
4. Separate the intended behavior from the current implementation.
5. Only then inspect whether the implementation conforms.

Do not infer the contract from code comments, variable names, a test fixture, or an implementation agent's explanation alone.

### 5.2 Trace complete execution paths

- Trace relevant call paths, including alternate/fast and reverse-direction paths.
- Check direct conditions and the semantics and provenance of data feeding them.
- Audit all consumers before proposing changes to shared data models.
- For state machines, distinguish event occurrence, candidate eligibility, ownership, confirmation, termination, establishment, and lifecycle.
- For boundary-sensitive logic, check equality, strict/non-strict comparisons, inclusive/exclusive indices, mirrored directions, and incomplete prefixes.
- Do not infer correctness from names, comments, docstrings, or one unit test without checking behavior.
- Do not infer a theory violation merely from code shape or missing tests.

### 5.3 Build an evidence chain for every conclusion

A substantive finding must connect:
**rule → preconditions → input/data construction → call path → branch/state transition → output/consumer → test or counterexample**.

If one link is not established, state that limitation and lower the confidence/status accordingly. Distinguish static facts from runtime observations. A passing test suite does not by itself prove the theory interpretation; a locally reported test result is not reviewer-verified until independently reproduced or supported by inspectable CI evidence.

## 6. Reviewer self-audit and three-pass check

Before publishing any review, perform all three passes below. The reviewer must challenge their own proposed findings, not merely proofread the report.

**Pass A — Rule and scope**
- Confirm each finding is grounded in the correct rule category and the current approved decision.
- Re-read the relevant baseline/specification clauses rather than relying on remembered summaries.
- Check that no engineering assumption or alternative candidate model has been promoted into a rule.
- Confirm the counterexample satisfies the approved rule's preconditions.

**Pass B — Code and execution**
- Re-trace the implementation at the bound commit, including alternate paths, reverse directions, data construction, ownership, and downstream consumers.
- Check whether the cited branch is reachable under the stated preconditions.
- Check the actual test assertions; do not infer coverage from test names or comments.
- Confirm that every claim about execution or test results has direct evidence.

**Pass C — Consistency, falsifiability, and prior-conclusion audit**
- Compare conclusions with the current index, baseline, normative specification, prior immutable reports, and Opus responses.
- Re-examine every prior finding materially touched by this review, including the reviewer's own earlier conclusions.
- Ask what evidence would falsify the proposed finding; test the strongest plausible alternative interpretation.
- Check for contradictions, duplicate findings, unsupported certainty, missing counterexamples, and stale governance text.
- If an earlier reviewer conclusion is wrong, withdraw it explicitly and record the evidence delta. Do not defend it for consistency's sake.

These passes do not replace tests. State clearly what was and was not executed. If a pass cannot be completed due to missing evidence, report that limitation rather than implying completion.

## 7. Review and response lifecycle

1. Create one new immutable `CR-XXX-...-review.md` report per review round. Never overwrite or append to a prior round's report.
2. Bind the report to the exact reviewed code commit and record the review-artifact HEAD separately if different.
3. Ask Opus for a matching `CR-XXX-response.md` report answering every finding individually.
4. Opus response statuses may be `ACCEPTED`, `FIXED`, `REJECTED`, `PARTIALLY_FIXED`, `BLOCKED`, or `NEEDS_DISCUSSION`. Opus must not mark a finding `VERIFIED`.
5. Opus must provide reasoning, changed files and commit/diff, tests run and results, and evidence for any rejection. “Fixed” without traceable evidence is insufficient.
6. The reviewer independently checks changed code, relevant call paths, and tests. Do not rely on the response report as proof.
7. Only after independent verification may the reviewer mark a finding Fixed/Verified in the living index. If tests cannot be run, say so and retain an unverified status.
8. Update `REVIEW-INDEX.md` with report links, reviewed commit, finding status, evidence delta, and next action. Preserve round reports as immutable history.
9. Update `REVIEW-BASELINE.md` only for confirmed project decisions, precedence corrections, or durable evidence-bound clarifications. Do not turn a reviewer's tentative opinion into baseline policy.
10. When correcting a previous report, create a new immutable correction/review record and update the index. Never silently edit the old report.

## 8. Scope and technical rigor

- Keep theory interpretation, engineering policy, implementation correctness, and test-coverage findings separate.
- Preserve stable Finding IDs and historical assessments; explicitly record why a status changes.
- Do not recommend a source-code change until the violated contract and affected consumers are understood.
- Prefer the smallest deterministic reproduction that isolates the disputed behavior.
- For real-data tests, state whether the fixture is guaranteed to exist. A test that returns early when a local cache is absent is not deterministic coverage for that behavior.
- For provenance requirements, distinguish the structural value used by algorithms from diagnostic origin/location metadata. Do not let diagnostic metadata silently affect structural decisions.
- Never claim a full audit when only selected paths or files were inspected.

## 9. Review report minimum template

Each report must contain:
- Review ID, date, reviewer, branch, exact code-under-review SHA.
- Review-artifact HEAD SHA, if different.
- Review type (new review, follow-up, independent re-review, or correction).
- Scope, exclusions, and evidence limitations.
- Baseline documents and prior reports consulted.
- Code changes since the last reviewed snapshot; identify documentation-only commits separately.
- Rule/decision basis and category for each material finding.
- Findings table with stable IDs, severity, status, confidence, and disposition.
- Detailed evidence chain for each new or materially reassessed finding.
- Concrete counterexample/test and its rule preconditions, where feasible.
- Tests/commands executed, executor, exact results, or explicit **not run**.
- Three-pass self-audit completion and any unavailable evidence.
- Conclusion, next actions, and evidence delta for any changed prior conclusion.

## 10. Integrity

The reviewer does not implement product/source-code changes as part of a review. Review documentation and the living index may be maintained under this protocol.

Never claim a test passed if it was not run by the stated actor. Never claim a fix is verified based only on an Opus response. Never invent source citations, line numbers, commit IDs, test output, or repository state. Never hide or silently overwrite an earlier reviewer error. The quality of a review is measured by the traceability and falsifiability of its conclusions, not by the number or severity of findings.


## 11. Remote CI execution when local checkout is unavailable

When the Reviewer cannot obtain a complete local checkout because of network/DNS or execution-environment limitations:

1. Inspect the exact target commit's Git tree for existing workflow definitions and query Actions runs for that exact commit. Do not assume a workflow exists or that an absent run means tests passed.
2. Prefer a GitHub-hosted workflow that accepts an explicit full commit SHA, checks out that SHA, and verifies `git rev-parse HEAD` against the requested value before running tests.
3. For tests or reproductions that inspect prior commits, the workflow must fetch sufficient Git history (normally `fetch-depth: 0`). Confirm any ignored/local data prerequisites separately; a missing fixture is not a passing test.
4. Record the workflow name, run ID, event, target SHA, job/step results, and relevant logs. Read the actual job steps and logs to verify that the stated commands executed. A green run badge alone is insufficient.
5. Use artifacts (for example JUnit XML and reproduction outputs) as supporting evidence, and inspect them when they materially affect a Finding. Preserve failure output as well as success output.
6. Keep remote CI evidence distinct from implementer self-reports. A run is Reviewer-verifiable only after the Reviewer independently inspects its exact SHA, executed steps, and results.
7. If no suitable workflow exists, record tests as not run. The Reviewer may recommend a workflow in review documentation, but must not silently add repository workflow/configuration files or claim execution. Workflow implementation and triggering must be performed by an authorized repository maintainer or implementation agent unless the user explicitly authorizes the Reviewer to do so.
8. A targeted test run verifies only the covered tests; a full suite verifies only the exercised code paths. Neither automatically establishes the correctness of a theoretical interpretation.

For the ChanView-specific workflow proposal and the environment limitation that motivated it, see [CR-015](CR-015-testing-infrastructure.md).

## 12. Automatic CI triggers and review boundary

The repository workflow `.github/workflows/chanview-review-tests.yml` is configured to run on:
- every push to `develop`;
- every pull request targeting `develop`;
- manual `workflow_dispatch` with a required full commit SHA.

For automatic events, both jobs use `github.sha` as the requested commit. For manual runs, they use the supplied `inputs.commit`. Each job checks out that exact SHA with full Git history and verifies `git rev-parse HEAD` before executing.

The workflow runs the focused review tests, the full pytest suite, and the CR-006 before/after reproduction. JUnit XML is uploaded as an artifact even when tests fail, where available.

**CI is an automated test gate, not an independent code/theory review.** A green run does not close Findings, establish theoretical correctness, or replace the review lifecycle in §7. Every material implementation change still requires a separate Reviewer assessment bound to the exact code SHA.

The `develop` branch must have branch protection/rules configured by a repository administrator before these checks become merge-blocking. At minimum, require both job checks from `ChanView Review Tests` (`test` and `cr006-reproduce`) before merging. Until that repository setting is enabled, the workflow reports failures but GitHub does not prevent a direct push or merge. The PR trigger must also be observed on an actual PR before its end-to-end behavior is considered independently exercised.
