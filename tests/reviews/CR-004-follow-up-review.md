# ChanView 原文依据代码审查（CR-004 修订版）

> Review date: 2026-12-30  
> Repository: Giiioat/ChanView  
> Branch: develop  
> Code-under-review commit: 7b783402ef808998f59d78e50168c7e1f5fc678e  
> Review-artifact HEAD at review start: 99b68c787e78de48775d7e14ea8d55a18e2f9afb  
> Review type: source-text-based follow-up review of CR-003  
> Review standard: original 《教你炒股票》 text only  
> Source-code changes by reviewer: none  
>
> **Revision notice:** At the user's explicit instruction, this file replaces the previous contents of CR-004. The previous version mixed project agreements and provisional engineering decisions into the review criteria. Those theory judgments are withdrawn. This report does not use the previous baseline, implementation comments, user rulings, or engineering plans as normative theory evidence.

## 1. Scope and conclusion

This review is deliberately narrow. It examines only the two third-pen shortcut paths involved in segment termination:

- chanview/engine.py::_reverse_confirm() (Path A)
- the direct third-pen shortcut inside chanview/engine.py::build_segments() (Path B)
- the characterization fixtures in tests/test_cr003.py

The reviewed implementation is fixed at commit 7b783402ef808998f59d78e50168c7e1f5fc678e. The two later commits visible at review start changed review documentation only; the comparison from the code-under-review commit to the review-artifact HEAD reports only CR-004-follow-up-review.md and REVIEW-INDEX.md, with no product source or test changes.

**Conclusion: CR-003 is no longer merely an unresolved difference between two implementations. The original Lesson-71 text defines the third-pen shortcut as a special case in which the first pen from the turning point itself breaks the prior segment. The current code applies that shortcut without enforcing this precondition in either path. The existing divergence fixture exercises precisely a later-breaking-pen case, yet both shortcuts confirm the old segment by third-pen comparison. This is a source-backed implementation mismatch.**

Finding CR-003 is therefore reassessed from Open / Needs Verification to **Confirmed (P1)** for the over-broad application of the Lesson-71 third-pen shortcut. This conclusion is limited to that mismatch; it does not claim that every other part of segment construction is correct or incorrect.

## 2. Source material checked

The repository's docs/缠论核心笔记-教你炒股票108.md is a secondary summary, not the original course text, and was not used as the normative basis for this finding. The repository search did not locate the original PDF. The following online archives reproduce the original course text; Lesson 71's archive states that it cleans the page wrapper while leaving the body wording unchanged.

1. [Lesson 65 — 再说说分型、笔、线段](https://eczsc.com/originals/65)
2. [Lesson 67 — 线段的划分标准](https://eczsc.com/originals/67)
3. [Lesson 71 — 线段划分标准的再分辨](https://eczsc.com/originals/71)
4. [Lesson 72 — 本 ID 已有课程的再梳理](https://eczsc.com/originals/72), used to verify that Lesson 67's feature-sequence definition is the later precise formulation.
5. [Lesson 71 text archive with readable line structure](https://furleader.cn/chanlun108/lesson-071.html), cross-checked against the Lesson-71 archive above.

**Evidence limitation:** I verified the archived original lesson text, not a scan or the original PDF file itself. The report does not claim PDF-page verification. The source links above are the evidence basis.

## 3. Relevant original-text rules

### 3.1 Lesson 65: initial segment structure and pen-break description

Lesson 65 says a segment has at least three pens and that its first three pens must overlap. It also gives an earlier pen-break description using the endpoint-fractal sequence. This is useful background, but Lesson 67 later supplies the precise feature-sequence termination definition.

Lesson 72 explicitly explains that the earlier formulation was not yet precise and that Lesson 67's feature-sequence definition is the precise basis for subsequent segment division. Therefore, this review does not use the earlier Lesson-65 wording to bypass the Lesson-67 / Lesson-71 conditions.

Source: [Lesson 65](https://eczsc.com/originals/65); [Lesson 72](https://eczsc.com/originals/72).

### 3.2 Lesson 67: the general feature-sequence termination rule

For an upward segment, the feature sequence is formed by the downward pens; for a downward segment, it is formed by the upward pens. Each feature element is treated like a K-line, and inclusion is processed to obtain the standard feature sequence.

The general termination rule requires a fractal in the standard feature sequence:

- Case 1: if the first and second elements of the relevant fractal have no feature-sequence gap, the old segment ends at that fractal extreme.
- Case 2: if they have a gap, the feature sequence starting from the fractal extreme in the opposite direction must itself produce the corresponding fractal before the old segment ends.
- Lesson 67 expressly says that the later feature sequence does not have to close the earlier gap; a fractal in that later sequence is sufficient.

The important point for this review is that the general route is a feature-sequence/fractal test. The third-pen shortcut is not a replacement for this general rule in every case where some later pen breaks the old segment.

Source: [Lesson 67, especially the definition and the two cases](https://eczsc.com/originals/67).

### 3.3 Lesson 71: the third-pen rule has a specific precondition

Lesson 71 distinguishes two situations according to which pen first breaks the old segment:

1. **The earliest breaking pen is not the first pen from the turning point.** The feature-sequence fractal structure can still be established. Lesson 71 explains that a gap exists between the last feature element before the turning point and the first feature element after it; the later breaking pen is not treated as an arbitrary new anchor for the third-pen shortcut. The general Lesson-67 feature-sequence test remains relevant.
2. **The earliest breaking pen is the first pen from the turning point.** This pen is described as an intermediate region: it belongs neither to the previous segment's feature sequence nor to the next segment's feature sequence. If it extends into three pens and the third pen breaks the first pen's ending point, the new segment is established and the old segment ends.

Lesson 71 also discusses the ambiguous case where the third pen remains entirely inside the first pen's range. The eventual outcome depends on which boundary is broken first: breaking the first pen's ending point establishes the new segment; breaking its starting point means the old segment continues and no new segment has appeared.

This is the decisive distinction. The quoted third-pen condition is conditional on **the first pen from the turning point being the pen that breaks the old segment**. It does not authorize re-anchoring the same shortcut at whichever later pen happens to break the old segment.

Sources: [Lesson 71](https://eczsc.com/originals/71), [readable Lesson-71 text, lines 19–51 and 76–81](https://furleader.cn/chanlun108/lesson-071.html).

## 4. Code trace and mismatch

### 4.1 Path A: _reverse_confirm()

At the reviewed commit, Path A:

1. Sets p1 = pens[turn_pen + 1].
2. Sets p3 = pens[turn_pen + 3].
3. If both are reverse-direction pens and the third pen's endpoint breaks the first pen's endpoint, immediately returns ("confirmed", turn_pen + 3).
4. It performs this shortcut before entering the general feature-sequence scan.

The shortcut does not establish that p1 is itself the earliest pen that breaks the old segment. Consequently, it can invoke the Lesson-71 special case even when the first pen after the turning point does not break the old segment and the first breaking pen occurs later.

### 4.2 Path B: direct shortcut in build_segments()

At the reviewed commit, when an opposite-direction pen k breaks the threshold and the candidate turn is tp, Path B:

1. Uses the current breaking pen pens[k] as its first pen.
2. Compares it with pens[k+2].
3. Confirms if the latter endpoint breaks the former endpoint.
4. Does this without requiring k == tp + 1.

This changes the anchor from the first pen after the turning point to any later breaking pen. Lesson 71 does not state this generalized rule.

If Path B does not confirm, the code calls Path A. Thus, even if Path B's later anchor were not taken, Path A can still apply the same special shortcut without checking the first-pen-breaking precondition.

### 4.3 Existing divergence fixture is a concrete counterexample

The fixture _pathb_up() in tests/test_cr003.py uses:

- turning-point pen: turn_pen = 4
- first pen after the turning point: turn_pen + 1 = 5
- earliest breaking pen: k = 7

Pen 5 does not break the old segment's threshold; pen 7 is the first breaking pen. Therefore, this is the Lesson-71 situation where the earliest breaking pen is **not** the first pen from the turning point.

Nevertheless, the current test asserts:

- Path A returns confirmation at pen 7 (confirmation index 79), because pen 7 breaks pen 5's endpoint.
- Path B confirms at pen 9 (confirmation index 99), because it re-anchors the third-pen comparison at pen 7.
- build_segments() uses Path B's later confirmation.

The mirrored fixture exercises the opposite direction and preserves the same behavior.

These tests are characterization tests: they prove what the implementation currently does. They do not prove that either result is supported by the theory. When compared with Lesson 71, the fixture instead demonstrates that both shortcut routes are being used outside the special case's stated precondition. For this input, the code should proceed through the applicable Lesson-67 feature-sequence logic rather than confirm through either third-pen shortcut.

## 5. Finding reassessment

| Finding | Severity | Previous status | Revised status | Evidence delta |
|---|---:|---|---|---|
| CR-003 | P1 | Open / Needs Verification | **Confirmed** | Direct Lesson-71 text distinguishes earliest break at the first post-turn pen from a later breaking pen. The current Path A and Path B shortcuts do not enforce that distinction; the existing turn=4, k=7 fixture demonstrates the out-of-condition confirmation. |

### CR-003 — Third-pen shortcut is applied outside the Lesson-71 special case

**Rule basis:** Original Lesson 71, read together with Lesson 67's general feature-sequence termination rule.

**Mismatch:** Both shortcuts use the third-pen endpoint comparison without first establishing that the first pen from the turning point is the earliest pen that breaks the old segment. Path B additionally treats any later breaking pen k as the first pen of the special three-pen pattern.

**Required correction criterion (theory-level, not an implementation prescription):**

- The Lesson-71 third-pen shortcut may only be used when the first pen from the turning point is itself the earliest pen that breaks the old segment.
- When the earliest breaking pen is later than the first pen from the turning point, do not re-anchor the Lesson-71 third-pen shortcut at that later pen. Apply the relevant Lesson-67 feature-sequence/fractal analysis.
- Preserve the Lesson-71 intermediate-region distinction for the special first-pen-breaking case.
- Do not infer from the occurrence of a pen break alone that the old segment has terminated or that a new segment has been established; apply the relevant confirmation condition.

This finding does not prescribe a particular function signature, state enum, data structure, or candidate-advancement strategy. Those are implementation decisions, not original-text rules.

## 6. Explicit exclusions

The following are not adjudicated in this report and must not be read as accepted theory rules:

- The project's first-three-pen positive-overlap qualification details beyond what is stated in Lesson 65.
- The start + 2 candidate-advancement convention.
- Endpoint-based Pen.high/low, diagnostic envelopes, and provenance indices.
- A structured MIDDLE_PEN engineering state or its exact data-model representation.
- gate_skipped diagnostics.
- Other findings CR-001, CR-002, CR-004, CR-005, CR-006, and CR-007.

They are outside this source-only review's scope. Prior project agreements and provisional rulings were not used to decide CR-003.

## 7. Verification record and limitations

- Exact code-under-review commit: 7b783402ef808998f59d78e50168c7e1f5fc678e.
- Reviewer-run tests: **not run**.
- Exact test command executed by reviewer: **none**.
- The existing tests/test_cr003.py assertions were inspected statically; they were not executed.
- CI evidence: no CI run was independently established.
- Source evidence: archived original Lesson 65, Lesson 67, Lesson 71, and Lesson 72 text was checked. The original PDF scan was not available in the repository or the searched personal files.
- Product/source code modified by reviewer: **none**.
- Review documentation changed: this report and the living review index only.

## 8. Self-audit

### Pass A — Source and rule scope

- Used original lesson text as the theory criterion.
- Treated Lesson 67 as the precise general feature-sequence rule, consistent with Lesson 72's clarification.
- Kept Lesson 71's first-pen-breaking special case separate from the later-breaking-pen situation.
- Did not use the baseline, prior user rulings, code comments, or engineering plans as normative theory evidence.

### Pass B — Code and test trace

- Traced Path A's turn_pen + 1 / turn_pen + 3 comparison.
- Traced Path B's k / k + 2 comparison and its precedence over Path A.
- Inspected the actual _pathb_up() fixture and its assertions, including the mirrored direction.
- Did not execute tests; no runtime claim is made.

### Pass C — Falsifiability and consistency

- The finding would be falsified if the original text authorized re-anchoring the special third-pen rule at any later breaking pen, or authorized its use when the first post-turn pen did not break the old segment. The checked Lesson-71 passage states the opposite distinction.
- The conclusion is limited to the shortcut precondition mismatch; it does not claim the complete Lesson-67 fallback implementation has been proven correct.
- The prior CR-004 report's theory conclusions based on project agreements are withdrawn rather than carried forward.

## 9. Final disposition

**CR-003: Confirmed (P1), source-backed.**

The next implementation response should address the two shortcut paths against the precondition above, add tests distinguishing (a) the first post-turn pen breaking immediately and (b) a later pen being the first breaker, and demonstrate that the latter follows the Lesson-67 feature-sequence route. The reviewer must then independently inspect the changed code and tests before any fix is marked Verified.

No product code was changed and no tests were run in this review.
