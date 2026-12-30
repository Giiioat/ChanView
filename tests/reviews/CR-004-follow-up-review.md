# ChanView Follow-up Review (CR-004)

> Review date: 2026-12-30  
> Repository: `Giiioat/ChanView`  
> Branch: `develop`  
> Code-under-review commit: `7b783402ef808998f59d78e50168c7e1f5fc678e`  
> Review-artifact HEAD at review start: `7b783402ef808998f59d78e50168c7e1f5fc678e`  
> Review type: follow-up review of the implementation response to CR-003  
> Source-code changes by reviewer: none

## 1. Scope and conclusion

This review examines commit `7b783402ef808998f59d78e50168c7e1f5fc678e`, the implementation follow-up to the consolidated CR-003 review. The review is bound to the exact commit above. At review start, GitHub's `refs/heads/develop` resolved to the same SHA.

**High-level conclusion:** the commit makes the two third-pen shortcut paths explicitly distinguishable, adds deterministic characterization tests for their current behavior, records skipped overlap-gate candidates in the `Analysis` object, and adds repeated-extreme provenance indices to `Pen`. These are meaningful evidence and observability improvements. They do not settle the Lesson-71 interpretation or prove that either shortcut is the correct rule. No finding is promoted to Fixed/Verified because reviewer-run tests were not executed.

The most important remaining issue is still CR-003: Path A and Path B have different anchors and can produce different confirmation times, while the governing source interpretation and pen-ownership semantics remain unresolved. The new tests lock the implementation's current behavior; they do not prove its theoretical correctness.

## 2. Repository reconstruction

### 2.1 Exact repository state

- Resolved `refs/heads/develop` via GitHub: `7b783402ef808998f59d78e50168c7e1f5fc678e`.
- The latest commit search also returned this SHA as the newest commit.
- Compared `79ff1b5b6ac76ed51b93aad55822f7e878674e1d` to the target: target is one commit ahead, zero commits behind.
- Target commit message: `fix(reviews): CR-003 裁决落地 — 两路第三笔表征/包络溯源/门跳过可见`.

### 2.2 Governing documents and prior records re-read

- `tests/reviews/REVIEW-PROTOCOL.md`
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `tests/reviews/CR-000-consolidated-review.md`
- `tests/reviews/CR-000-response.md`
- `tests/reviews/CR-001-recheck-0fa5497.md`
- `tests/reviews/CR-002-correction-and-self-review.md`
- `tests/reviews/CR-003-consolidated-re-review.md`
- `tests/reviews/CR-003-response.md`
- `specs/chan108-v1.md`

The protocol and baseline remain controlling. In particular:
- SEGMENT-V1's first-three-pen qualification is positive-length common overlap, using endpoint-based `Pen.high/low`.
- Failed candidates advance to the next same-direction candidate at `start + 2`; this is a confirmed project/engineering decision, not a claim of verbatim original theory.
- Endpoint interval, diagnostic envelope, and provenance indices are separate concepts.
- In the Lesson-71 special case, the first reverse-direction pen that directly breaks the old segment is provisionally `MIDDLE_PEN` and is not assigned to either segment's feature sequence.
- Break occurrence, old-segment termination confirmation, and new-segment establishment must remain distinct.
- A response report and its reported local test result are not independent reviewer verification.

### 2.3 Changes since the previous review-artifact HEAD

The previous review-artifact HEAD was `79ff1b5b6ac76ed51b93aad55822f7e878674e1d`. The target is one commit later. The compare result identifies exactly five changed files:

| File | Change |
|---|---:|
| `chanview/engine.py` | +32 / -4 |
| `chanview/models.py` | +6 |
| `specs/chan108-v1.md` | +2 / -1 |
| `tests/reviews/CR-003-response.md` | +118 |
| `tests/test_cr003.py` | +191 |

This commit includes source, model, specification, response-document, and test changes. It is not documentation-only. The response reports 53/53 tests passing via an implementation-side function-style runner; that claim is recorded as Opus/implementation evidence only and was not independently reproduced here.

## 3. Findings summary

Finding IDs are retained from the existing ledger; they are not renumbered or split.

| Finding | Severity | Status after this review | Evidence delta / disposition |
|---|---:|---|---|
| CR-001 | P0 | Candidate implementation; runtime unverified | New `gate_skipped` diagnostic records disqualified candidate starts and common intervals. Static change is present; no reviewer-run execution or external serialization audit. The approved `start + 2` rule is unchanged. |
| CR-002 | P1 | Candidate implementation; runtime unverified | No relevant code change in this commit. Prior static assessment retained. |
| CR-003 | P1 | Open / Needs Verification | Both paths now have explicit anchors and characterization fixtures, including a mirrored divergence fixture. Their different confirmation times are demonstrated by assertions, but the Lesson-71 rule, candidate ownership, and MIDDLE_PEN relationship remain unresolved. |
| CR-004 | P2 | Candidate implementation; runtime unverified | No relevant code change in this commit. Prior static assessment retained. |
| CR-005 | P1 | Candidate implementation; runtime unverified | No relevant code change in this commit. Prior static assessment retained. |
| CR-006 | P1 | Coverage Gap / Open | Coverage improves for pending/abort characterization, CASE_1 in both directions, gate visibility, and repeated low-extreme provenance. CASE_2 mirrored coverage, pending-prefix/downstream exclusion, and stronger MIDDLE_PEN/third-pen ownership assertions remain absent. |
| CR-007 | P1 | Static implementation alignment; runtime/test coverage incomplete | `Pen` now stores all normalized-bar indices attaining each envelope extreme, and `build_pens()` populates them. The deterministic fixture proves repeated low-extreme indices, but does not prove repeated interior high-extreme indices; its second subcase is not an interior-high-extreme case despite its comment. |

No finding is marked Fixed or Verified in this report.

## 4. Detailed reassessment

### 4.1 CR-003 — Path A and Path B are now characterized, not adjudicated

**Rule category:** unresolved theory/project interpretation, constrained by the confirmed project contract in Baseline §3.3.  
**Code:** `chanview/engine.py`, `_reverse_confirm()` and the direct pen-break shortcut inside `build_segments()`.  
**Tests:** `tests/test_cr003.py`, especially `test_cr003_path_b_anchor_first_breaking_pen_diverges()` and `test_cr003_paths_coincide_when_first_reverse_pen_breaks()`.

The code now documents two different anchors:

- **Path A:** `_reverse_confirm(pens, turn_pen, old_dir)` compares `turn_pen + 1` with `turn_pen + 3`.
- **Path B:** the direct pen-break branch compares the first breaking reverse pen `k` with `k + 2`. This branch is evaluated before the fallback call to `_reverse_confirm()`.

The synthetic Path-B divergence fixture uses `turn_pen = 4` and first breaking pen `k = 7`. The test asserts:
- Path A would confirm at pen 7, whose end-confirm index is 79.
- Path B confirms at pen 9, whose end-confirm index is 99.
- `build_segments()` uses the Path-B result (99) in this fixture.
- The fixture is mirrored by price negation for the opposite direction.

The coincidence fixture asserts that when the first reverse pen is also the first breaking pen (`k == turn_pen + 1`), the two routes share the same confirmation index. These assertions are appropriate characterization evidence for the code paths and the current branch precedence.

However, this evidence does **not** establish which anchor the Lesson-71 rule requires. The specification itself records that the anchors are intentionally left unchanged pending source-text review. The Path-B branch counts `k` as the first member of its `k, k+2` comparison, while the baseline's MIDDLE_PEN contract says the first directly breaking reverse pen is not assigned to either segment's feature sequence. Whether this use as a third-pen-rule counting anchor is permitted, or violates the intended ownership boundary, remains an open semantic question. The implementation comment correctly records the tension; it does not resolve it.

The response's original divergence example was corrected: the earlier fixture actually reached a feature-fractal confirmation at pen 5, so it did not isolate Path B. The new `_pathb_up()` fixture is a distinct, more appropriate characterization case. This is a positive correction to the test evidence, not a resolution of the theory question.

**Disposition:** retain CR-003 as Open / Needs Verification. Next evidence required: reopen the relevant Lesson-71 source passage and derive the exact turning-point, first-breaking-pen, counting, and confirmation semantics before changing either anchor. Any resulting implementation change must preserve mirrored tests and explicitly distinguish break occurrence, old-segment termination, and new-segment establishment.

### 4.2 CR-006 — coverage improved but material gaps remain

**Rule category:** test-coverage and lifecycle contract; not by itself proof of an implementation defect.  
**Tests:** `tests/test_cr003.py`.

New coverage inspected:

- A pending/no-confirmation fixture asserts that a detected break without subsequent confirmation leaves the old segment unconfirmed.
- An abort fixture asserts that an old-direction new extreme aborts the reverse confirmation and the old segment remains an unconfirmed tail.
- CASE_1/no-gap feature-fractal behavior is tested in both directions.
- The MIDDLE_PEN characterization asserts that the old segment ends before the first breaking pen and that the next segment's pen range begins at that pen.
- Gate-skip diagnostic visibility is tested with a synthetic disqualified candidate.
- A deterministic `build_pens()` fixture verifies a repeated interior low extreme and both corresponding normalized-bar indices.

These are useful additions, but their actual assertions are narrower than some comments and response wording suggest:

1. The MIDDLE_PEN test checks segment range boundaries. It does not directly inspect feature-sequence element construction or prove the exact ownership semantics of the Path-B third-pen comparison. The implementation path can be traced statically: the breaking branch runs before appending the current pen to the old segment's `elems`; the new segment starts at `tp + 1`. But the Path-B shortcut separately counts `k` as the first item in its direct comparison. The unresolved distinction must remain explicit.
2. The pending fixture checks the segment's `confirmed=False` flag. It does not itself call `build_centers()` or `build_signals()` to prove that the pending segment is excluded from downstream centers/signals. The inspected `build_centers()` code drops an unconfirmed tail before center construction, but downstream signal exclusion is not established by this test.
3. CASE_1 is tested in both directions; a corresponding CASE_2 gap-confirmation fixture in both directions is not present.
4. The envelope fixture proves repeated low-extreme provenance `(2, 3)`, but the high-extreme provenance is only `(0,)` at an endpoint. The second subcase's comment says “interior high exceeding endpoint, repeated”, but its data has interior highs 13.5 below the endpoint high 15; the asserted high index `(3,)` is the endpoint. It therefore does not test repeated interior high provenance.
5. The tests do not provide a complete prefix-by-prefix pending lifecycle proof for the new Path-A/Path-B behavior.

**Disposition:** keep CR-006 as Coverage Gap / Open. The new tests close some previously identified gaps, but not all. Add a mirrored CASE_2 fixture, explicit pending downstream-exclusion assertions, a repeated interior-high provenance fixture, and a direct test that makes the Path-B/MIDDLE_PEN counting distinction observable without presuming its correctness.

### 4.3 CR-007 — provenance fields are added and populated by static inspection

**Rule category:** confirmed project decision in Baseline §3.2 and specification §4.  
**Code:** `chanview/models.py`, `Pen.env_high_norm_idxs` / `env_low_norm_idxs`; `chanview/engine.py`, `build_pens()`.  
**Test:** `test_cr007_build_pens_synthetic_envelope_repeated_extremes()`.

The model adds tuple fields for all normalized-bar indices attaining the diagnostic high and low envelope values. `build_pens()` computes the envelope over the inclusive covered slice and collects every index whose value equals the computed maximum/minimum. The implementation uses endpoint-based `Pen.high/low` separately; the new provenance fields do not feed structural decisions in the inspected path. This matches the approved separation of structural interval, diagnostic envelope, and provenance.

The test's first fixture establishes repeated interior low provenance at indices 2 and 3, while the high extreme is at endpoint index 0. This is valid evidence for repeated-low preservation. The second fixture does not cover an interior high extreme: the endpoint high 15 exceeds the interior highs 13.5. Therefore the symmetric high-provenance branch is supported by static code inspection but not by the claimed test case.

No consumer audit beyond the inspected engine/model/spec path is claimed complete. In particular, the existence of fields on the `Analysis` object does not, by itself, establish that every external/API serialization path exposes them.

**Disposition:** the code change is statically aligned with the project provenance requirement. Keep runtime verification outstanding and retain the specific high-extreme fixture gap under CR-006. Do not treat diagnostic provenance as structural interval data.

### 4.4 CR-001 — skipped-candidate diagnostic

**Rule category:** confirmed SEGMENT-V1 project decision in Baseline §3.1 and specification §5.  
**Code:** `build_segments(pens, skip_log=None)`; `Analysis.gate_skipped`; `analyze()`.

On a failed first-three-overlap gate, the code appends the candidate start, direction, and common interval to the optional `skip_log`. The top-level `analyze()` creates a list, passes it to `build_segments()`, and stores it on the returned `Analysis` object. The candidate advancement itself remains `start += 2`; no change to the approved rule was made.

This improves in-memory diagnostic observability. The new test asserts the expected log entry for one synthetic disqualified candidate and checks that entries from a sample analysis are well-formed. It does not independently run the test or establish how all API/UI serialization paths expose the new field.

**Disposition:** static improvement accepted as an implementation observation; no status upgrade for CR-001. Runtime behavior and downstream exposure remain unverified.

### 4.5 CR-002, CR-004, and CR-005

No relevant source changes for these findings are included in this commit. Their prior assessments remain unchanged. The implementation-side 53-test report does not substitute for independent execution, and no finding is marked Verified.

## 5. Test and execution record

- Reviewer-run tests: **none**.
- Exact test command executed by reviewer: **none**.
- Implementation/Opus report: **53/53 passed** using a local function-style runner, reportedly because pytest was unavailable. This is not independently reproduced evidence.
- CI evidence: no CI run was established in this review.
- Static evidence: exact commit source, test, specification, baseline, protocol, index, and response files were fetched from GitHub.
- Source files modified by reviewer: **none**.

## 6. Three-pass reviewer self-audit

### Pass A — Rule and scope

- Re-read the Protocol, Baseline, current Index, normative specification, CR-000 response, prior immutable reports, and matching CR-003 response.
- Kept the confirmed candidate-advancement and endpoint-interval decisions separate from unresolved Lesson-71 semantics.
- Did not promote implementation comments or characterization tests into theory rules.

### Pass B — Code and execution

- Traced both third-pen shortcut paths and their branch order at the exact target commit.
- Inspected the actual assertions in all ten new test functions.
- Checked the new provenance population and gate-skip logging paths.
- Did not run tests; no runtime verification is claimed.
- Did not claim a complete audit of external/API serialization consumers.

### Pass C — Consistency, falsifiability, and prior-conclusion audit

- Compared this commit against the previous review-artifact HEAD and identified all five changed files.
- Checked the implementation response against the actual code and tests.
- Confirmed the correction of the earlier Path-A fixture, while retaining the semantic question about Path B.
- Challenged the test comments against their data, identifying that the second envelope subcase is not an interior-high-extreme case.
- Preserved stable Finding IDs and did not change status without independent evidence.

## 7. Final disposition and next actions

1. Keep CR-003 Open / Needs Verification until Lesson-71 source semantics and Path-B/MIDDLE_PEN counting are resolved.
2. Keep CR-006 Coverage Gap / Open; add mirrored CASE_2, pending downstream-exclusion, repeated interior-high provenance, and explicit Path-B ownership tests.
3. Keep CR-007 statically aligned but runtime-unverified; run the deterministic provenance tests in a reproducible environment.
4. Keep CR-001's approved `start + 2` candidate advancement unchanged; `gate_skipped` is a useful diagnostic addition, not proof of runtime/API exposure.
5. Independently run the targeted and full test suites and record exact commands/results before changing any Finding to Fixed/Verified.
6. Preserve this report as immutable history and update only the living Index with this evidence delta.

**Final status:** no finding is marked Fixed/Verified; no tests were run by the reviewer; no source code was changed by the reviewer.
