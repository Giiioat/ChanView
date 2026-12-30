# ChanView Review Correction and Independent Self-Review (CR-002)

> Review date: 2026-12-30  
> Repository: `Giiioat/ChanView`  
> Branch: `develop`  
> Code-under-review commit: `0fa5497eac4aa2c3e0df96ca45c066461643771b`  
> Review-artifact HEAD at review start: `732cdddb60fcfc47ad75b16aca2225ef3ab37ec9`  
> Review type: correction of prior reviewer conclusion and independent static self-review.

## 1. Purpose and scope

This report corrects the candidate-advancement conclusion in the immutable report `CR-001-recheck-0fa5497.md`. The old report remains unchanged as historical evidence. This report also reconciles the living Baseline and Index with the already approved project decision and records a separate diagnostic-provenance verification requirement.

This is a documentation/review correction. No product source code was modified. No tests were run in this correction round.

## 2. Evidence re-read

At review start, GitHub reported current `develop` HEAD:

`732cdddb60fcfc47ad75b16aca2225ef3ab37ec9`

This HEAD is a review-documentation commit. The code-under-review remains `0fa5497eac4aa2c3e0df96ca45c066461643771b`; it must not be confused with the review-artifact HEAD.

Re-read:
- `tests/reviews/REVIEW-PROTOCOL.md`
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `tests/reviews/CR-000-consolidated-review.md`
- `tests/reviews/CR-000-response.md`
- `tests/reviews/CR-001-recheck-0fa5497.md`
- `specs/chan108-v1.md`
- `chanview/engine.py`
- `chanview/models.py`
- `tests/test_cr000.py`

## 3. Correction: CR-001 candidate advancement

### 3.1 Prior conclusion

The immutable CR-001 report asserted that unconditional `start += 2` after a failed first-three-pen overlap test could skip an eligible opposite-direction candidate at `start + 1`. It supplied a four-pen sequence whose first window failed and whose shifted window beginning at the intervening pen had positive overlap. It therefore treated that intervening pen as the next eligible candidate start.

### 3.2 Controlling decision and specification evidence

That assertion omitted an already recorded project decision:

- `tests/reviews/CR-000-response.md`, under “用户已裁决（2026-12-30）”, explicitly says that a failed candidate advances by same-direction parity using `start += 2`; the intervening pen is skipped and is not a segment.
- `specs/chan108-v1.md` §5 explicitly states: “候选不合格时按同向奇偶性推进至 `start+2`（跳过的笔不成段）”.
- The same response explains that pen directions strictly alternate, so the next candidate under this approved candidate definition is the same-direction pen at +2.

These are explicit project/engineering decisions, not claims that the original course text states this exact loop operation.

### 3.3 Why the old counterexample does not refute the approved rule

The old four-pen example demonstrates only that a three-pen sliding window beginning at the intervening opposite-direction pen can have positive overlap. It does not demonstrate that this pen is an eligible candidate under the approved SEGMENT-V1 candidate definition.

The old report silently substituted a sliding-window candidate model for the confirmed same-direction candidate-advancement rule. The fact that a shifted mathematical window passes the overlap predicate is insufficient to establish candidate eligibility. The counterexample therefore does not prove that the implementation skips an eligible candidate.

At the reviewed code commit, `build_segments()` checks `_first_three_overlap(pens, start)`; on failure it advances `start += 2` and continues. This is statically consistent with the approved project decision. The old report's criticism of this advancement is not supported.

### 3.4 Corrected disposition

**Withdrawn: the CR-001 report's allegation that `start += 2` skips an eligible `start + 1` candidate.**

This withdrawal corrects the reviewer conclusion; it is not a claim that the entire implementation has passed runtime verification. The positive-overlap gate and the approved advancement rule are present by static inspection. Reviewer-run tests were not executed in this round. Keep runtime verification explicitly outstanding.

The original CR-000 defect (missing positive-length overlap qualification at the historical `889e368...` snapshot) remains a valid historical finding. Later code at `0fa5497...` adds the gate. Do not conflate the historical defect with the incorrect additional allegation introduced by the CR-001 re-review.

## 4. Governance inconsistency corrected

Before this correction, `REVIEW-BASELINE.md` §3.1 and §5 stated that no `start + 2` candidate-advancement rule had been approved / that candidate advancement remained unresolved. Those statements conflicted with both the later explicit user decision in `CR-000-response.md` and the normative specification in `specs/chan108-v1.md` §5.

Under the repository's own precedence rule and the protocol's conflict-resolution requirement, the stale Baseline wording must be corrected. The Baseline now records the approved same-direction `start + 2` rule and explicitly identifies it as a project/engineering decision rather than a verbatim theory rule.

## 5. Other Finding dispositions rechecked

This correction does not claim new runtime evidence for CR-002, CR-003, CR-004, CR-005, or CR-006.

- **CR-002:** prior narrow static assessment retained; runtime verification remains outstanding.
- **CR-003:** remains Needs Verification. Both third-pen shortcut paths still require separate premise, ownership, and mirrored-direction analysis.
- **CR-004:** prior static assessment retained; runtime verification remains outstanding.
- **CR-005:** latest-known-posture implementation remains a static candidate fix; real-analysis regression and runtime verification remain outstanding.
- **CR-006:** Coverage Gap remains open for transition separation, MIDDLE_PEN, mirrored CASE_1/CASE_2, pending prefixes, and deterministic diagnostic/provenance coverage.
- **CR-007:** the endpoint-based `Pen.high/low` plus diagnostic-envelope ruling remains controlling. Do not revive the superseded claim that the envelope must be the canonical structural interval.

### Separate provenance requirement

The Baseline retains the requirement that repeated equal diagnostic extremes preserve all normalized-bar provenance positions. The current `Pen` model stores envelope values (`env_high` / `env_low`) but no list of normalized-bar indices attaining those values; `build_pens()` computes envelope maxima/minima but does not visibly retain all matching positions. This is a separate diagnostic-provenance concern and does not change the approved endpoint-based structural interval.

It should be verified against the intended consumer/API contract and tracked separately from the withdrawn `start + 1` allegation. This correction does not silently expand CR-007 into a structural-interval defect.

## 6. Tests and execution

- Reviewer-run tests: **none**.
- Runtime behavior: not independently verified in this correction round.
- Source-code modifications: **none**.
- Review-document changes: protocol strengthened; Baseline and Index reconciled with the approved candidate rule and this correction.

## 7. Three-pass self-audit

- **Pass A — Rule and scope:** re-read the controlling project decision and normative specification; confirmed that same-direction `start + 2` advancement is explicitly approved.
- **Pass B — Code and execution:** inspected the gate and advancement branch at the bound code commit; confirmed static alignment. No runtime test was run.
- **Pass C — Consistency and falsifiability:** compared the old report with the response, specification, Baseline, Index, and code. The old counterexample is valid only under a different sliding-window candidate model, not the approved candidate definition. The stale Baseline wording was corrected.

## 8. Final disposition

The CR-001 report's criticism of `start += 2` is withdrawn as an incorrect reviewer conclusion. The old report remains immutable and must be read together with this correction. The approved SEGMENT-V1 rule is same-direction candidate advancement by two pens after a failed candidate; the intervening pen is skipped and does not become a segment.

No test or fix is marked Verified by this report. The remaining open findings and runtime-verification limits are preserved in `REVIEW-INDEX.md`.
