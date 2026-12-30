# ChanView Independent Re-review (CR-001)

> Review date: 2026-12-30  
> Repository: `Giiioat/ChanView`  
> Branch: `develop`  
> Code-under-review commit: `0fa5497eac4aa2c3e0df96ca45c066461643771b`  
> Review-artifact HEAD at review start: `0fa5497eac4aa2c3e0df96ca45c066461643771b`  
> Prior code baseline: `889e368749d090220d61fd9807827f2d32dae910`  
> Review type: independent static re-review; no source-code changes by reviewer.

## 1. Scope and evidence

The current `develop` HEAD was resolved from the repository commit history as `0fa5497eac4aa2c3e0df96ca45c066461643771b`. The supplied SHA is the current HEAD, not merely an unmerged or historical commit.

Compared with the CR-000 code baseline, GitHub reports 24 commits ahead and these implementation/test/specification changes:

- `chanview/engine.py`
- `chanview/models.py`
- `chanview/multilevel.py`
- `specs/chan108-v1.md`
- new `tests/test_cr000.py`
- new `tests/reviews/CR-000-response.md`
- restored review governance documents and review assets.

The commit message reports 43 tests passing. The response report also describes a local function-style test runner. I did **not** run the tests in this review. GitHub reports no push workflow runs and no combined status checks for this commit, so the claimed local test result is not independently corroborated by repository CI in the evidence available here.

### Required documents re-read

- `tests/reviews/REVIEW-PROTOCOL.md`
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `tests/reviews/CR-000-consolidated-review.md`
- `tests/reviews/CR-000-response.md`
- `specs/chan108-v1.md`

### Reviewed source snapshots

| File | Blob SHA at reviewed commit |
|---|---|
| `chanview/engine.py` | `c83d967868c278dcdc259e7571640599b02585d6` |
| `chanview/models.py` | `8349da85967079fdfd4d81899284b99803300492` |
| `chanview/multilevel.py` | `2fc129b9b5b884e73dd06d84ca88867d5902ba01` |
| `chanview/sources.py` | `a616d47127bb61f4890c6514bd4a95a30ae51761` |
| `specs/chan108-v1.md` | `686616785ce3189c880f490533c9abe358653b33` |
| `tests/test_cr000.py` | `425accbbf8d5177028fab2317146fdcca84024ad` |

## 2. Finding summary

| Finding | Prior status | Re-review assessment | Disposition |
|---|---|---|---|
| CR-001 | Confirmed / Open | Gate implemented, but candidate advancement is not justified and can skip an eligible opposite-direction candidate. | **Open; not fixed** |
| CR-002 | Confirmed / Open, narrow scope | New gate matches the recorded all-unknown/all-forming and mixed-state engineering contract by static inspection. | Candidate fix; runtime verification pending |
| CR-003 | Needs Verification | Both third-pen shortcut paths remain; no new premise/ownership proof or mirrored tests. | **Needs Verification / Open** |
| CR-004 | Confirmed / Open | No-op removed; `clean_bars()` performs OHLC consistency checks as documented. | Candidate fix; runtime verification pending |
| CR-005 | Suspected / Open | Latest-confirmed-posture selection is consistent with the newly recorded lifecycle decision by static inspection. | Candidate fix; runtime verification pending |
| CR-006 | Coverage Gap / Open | New tests cover some CR-000 points, but major transition and mirrored cases remain absent. | **Coverage Gap / Open** |
| CR-007 | Confirmed / Open in CR-000 | The user ruling in the response supersedes the old “full envelope is canonical” premise; endpoint interval plus diagnostic envelope is implemented. | Re-scoped by explicit project ruling; implementation test coverage incomplete |

No Finding is marked Verified in this report. The repository Index is not to mark a fix verified until the relevant tests have been independently run.

## 3. Detailed reassessment

### CR-001 — first-three-pen gate: implemented, but the +2 advancement is unsafe

**Relevant code:** `chanview/engine.py`, `_first_three_overlap()` and `build_segments()`, approximately lines 195–235; `validate()`, approximately lines 475–490.  
**Relevant test:** `tests/test_cr000.py`, CR-001 section.

The helper itself implements the frozen strict-overlap rule correctly for the chosen endpoint interval:

```python
return max(p.low for p in trio) < min(p.high for p in trio)
```

The gate is called before scanning a candidate, and validation checks the same condition for emitted non-gap segments. This addresses the original absence of the qualification check.

However, when the gate fails, the implementation unconditionally executes `start += 2`. The code comment argues that strict alternation means the next same-direction candidate begins at +2. That establishes only that the pen at +2 has the same direction as the pen at the failed start. It does **not** establish that the opposite-direction pen at +1 cannot be the next candidate segment start.

A concrete endpoint-continuous alternating sequence demonstrates the issue:

| Pen | Direction | Start → end | Interval |
|---|---|---:|---:|
| P0 | up | 10 → 20 | [10, 20] |
| P1 | down | 20 → 8 | [8, 20] |
| P2 | up | 8 → 9 | [8, 9] |
| P3 | down | 9 → 7 | [7, 9] |

- Candidate at P0: common interval is empty because `max(low)=10` and `min(high)=9`; it fails.
- Candidate at P1: common interval is `[8, 9]`; it passes the positive-length test.
- The current loop skips P1 and resumes at P2. With only these four pens, it exits without emitting the eligible three-pen tail candidate at P1.

This is not a hypothetical about a random sliding window: after a confirmed segment, the existing algorithm itself starts the next segment at `end_pen + 1`, which is the opposite-direction pen. Therefore parity alone cannot establish that the next candidate after a disqualified initial window must start at +2.

The existing `test_cr001_disqualified_candidate_emits_no_segment_at_start()` only asserts that no segment starts at 0 and that every emitted segment passes the gate. It does not assert that an eligible candidate at start+1 is considered. It can pass while the implementation silently skips that candidate.

**Conclusion:** the positive-overlap predicate is correct, but CR-001 is not fixed end-to-end. Candidate boundary and ownership remain unresolved, consistent with the frozen baseline warning that qualification failure alone does not establish old-segment termination/continuation. Do not mark CR-001 Fixed. The +2 step needs a source-backed or explicitly approved state-transition rule and a deterministic regression test for the +1 case.

### CR-002 — all-unknown/all-forming formal linkage

**Relevant code:** `chanview/multilevel.py`, `build_formal_linkage()`, approximately lines 240–285.  
**Relevant tests:** `tests/test_cr000.py`, CR-002 section.

The new `has_usable` flag is set only for states other than `unknown` and `forming`. If no coarse level provides a usable state, `formal` is forced false. A contradictory confirmed state also forces false. Under the explicit engineering contract recorded in the response and specification, unknown/forming levels are neutral in a mixed set while at least one confirmed non-contradicting level is required.

This matches the agreed narrow contract by static inspection. The tests include all-forming and confirmed-plus-forming cases. They do not include a separate all-unknown fixture, although the branch handles both values identically.

**Conclusion:** implementation appears to address CR-002's confirmed narrow defect. Tests were not run here, so retain the Index's unverified status until execution evidence is independently checked. Do not expand this Finding to claim every mixed-state interpretation is a theory rule; the mixed contract is explicitly an engineering decision.

### CR-003 — third-pen shortcuts

**Relevant code:** `chanview/engine.py`, `_reverse_confirm()` around lines 168–190 and the direct shortcut in `build_segments()` around lines 250–280.

The two paths remain in place. The response acknowledges the different anchors and says a common case may make them coincide, but provides no new source-backed derivation of their premises, pen ownership, or what each path proves. No H3 mirrored tests were added in this commit.

**Conclusion:** no evidence delta sufficient to change CR-003. Keep Needs Verification / Open.

### CR-004 — Bar open-price no-op

**Relevant code:** `chanview/models.py`, `Bar.__post_init__()`, approximately lines 14–30; `chanview/sources.py`, `clean_bars()`, approximately lines 215–250.  
**Relevant test:** `tests/test_cr000.py`, CR-004 section.

The ineffective `or True` expression is removed. The model retains the `high >= low` hard invariant. The reviewed `clean_bars()` path rejects non-finite values, non-positive values, inverted high/low, open above high, close above high, open below low, and close below low. This matches the ownership split stated in the response and specification.

The targeted test constructs an invalid Bar and then verifies that `clean_bars()` removes it. This is a suitable deterministic fixture by inspection.

**Conclusion:** the code change is aligned with the explicit validation-ownership decision. Runtime test execution remains outstanding; do not mark Verified in the Index yet.

### CR-005 — latest-known posture

**Relevant code:** `chanview/multilevel.py`, `level_state_at()`, approximately lines 175–240.  
**Relevant test:** `tests/test_cr000.py`, CR-005 section.

The implementation now chooses the knowable trend entry with the greatest confirmation index, allowing a later confirmed trend/consolidation entry to supersede an earlier `higher_consolidation`. It also retains the most recently confirmed higher-center ID as diagnostic provenance. This matches the latest-known-posture decision recorded in the response and specification. The synthetic test covers pre-confirmation, after higher-center confirmation, and after a later trend confirmation.

The review is limited to the stated lifecycle contract and the visible trend-entry construction. The new test is synthetic; it does not independently establish that every real `trend_types()` output ordering and segment range behaves as assumed. The test was not run.

**Conclusion:** no new static defect identified in the changed selection logic. Keep the historical Finding unverified pending test execution and a real generated-analysis regression case.

### CR-006 — remaining test coverage

The new file adds nine test functions, covering positive/disjoint/tangent overlap, a disqualified start, all-forming and mixed formal linkage, Bar cleaning, latest-known posture, and endpoint/envelope diagnostics.

It does **not** add the previously requested deterministic tests for:
- the +1 eligible candidate after a failed first-three window;
- old-segment break occurrence vs old-segment termination confirmation vs new-segment establishment;
- `MIDDLE_PEN` ownership;
- CASE_1 / CASE_2 mirrored up/down cases;
- pending-prefix behavior;
- repeated equal extreme values and preservation of every provenance position.

In addition, the real-data CR-001, CR-002, and CR-007 tests return early when their local cache files are absent. The CR-007 test does not have a deterministic synthetic `build_pens(norm, fractals)` fixture proving that the envelope is populated from the covered normalized bars when the cache is unavailable.

**Conclusion:** the new tests improve coverage but do not close CR-006. Keep Coverage Gap / Open.

### CR-007 — endpoint interval plus diagnostic envelope

The response records an explicit user ruling that `Pen.high/low` remain endpoint-based and the covered normalized-bar envelope is diagnostic only. This supersedes the prior baseline premise that the full envelope was the canonical feature-element interval. The specification now records the endpoint decision.

The implementation preserves endpoint-derived `high/low`; `build_pens()` computes an envelope over `norm[start_norm_idx:end_norm_idx+1]`; and the feature-element paths continue to consume `p.high/p.low`, not the envelope fields. This is consistent with the new user-approved engineering rule by static inspection.

The new envelope test relies on a local data-cache file and returns early if absent. The synthetic fallback only tests default envelope properties on a manually constructed Pen; it does not exercise `build_pens()` over a synthetic normalized-bar sequence. Thus the diagnostic computation itself lacks a deterministic test in this commit.

**Conclusion:** the old defect interpretation is superseded by the explicit endpoint-plus-diagnostic decision; do not continue describing endpoint-based feature intervals as a current violation of the agreed project rule. However, do not mark the implementation/test path Verified until a deterministic build_pens fixture is added and executed.

## 4. Test and execution record

- Reviewer-run tests: **none**.
- GitHub Actions push runs: none returned for this commit.
- GitHub combined status checks: none returned for this commit.
- Opus-reported result: 43 tests passed using a local function-style runner; not independently reproduced in this review.
- No source files were modified by the reviewer.

## 5. Required next actions

1. Resolve CR-001 candidate ownership before accepting `start += 2`; add a regression where start fails but start+1 passes.
2. Keep CR-003 open until both shortcut paths are separately derived and tested in mirrored directions.
3. Add the missing CR-006 transition, MIDDLE_PEN, CASE_1/CASE_2, and prefix-pending fixtures.
4. Add a deterministic CR-007 `build_pens()` fixture using synthetic normalized bars, including an interior extreme and repeated extreme provenance if provenance remains part of the intended diagnostic contract.
5. Run the complete test suite in a reproducible environment and attach the exact command and output (or CI run) before changing any Finding to Fixed/Verified.

## 6. Final disposition

The submitted commit makes substantial progress, but the first-three-pen gate currently skips a potentially eligible opposite-direction candidate after a failed window. CR-001 therefore remains open. CR-002, CR-004, and CR-005 have plausible code fixes but lack reviewer-run test evidence. CR-003 and CR-006 remain open. CR-007 has been re-scoped by the user's explicit endpoint-plus-diagnostic ruling; its diagnostic calculation still needs deterministic test coverage.

The review is bound to code commit `0fa5497eac4aa2c3e0df96ca45c066461643771b`. No Finding is marked Verified.
