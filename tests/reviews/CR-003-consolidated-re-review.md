# ChanView Consolidated Re-review and Correction (CR-003)

> Review date: 2026-12-30  
> Repository: `Giiioat/ChanView`  
> Branch: `develop`  
> Code-under-review commit: `0fa5497eac4aa2c3e0df96ca45c066461643771b`  
> Review-artifact HEAD at review start: `d9ecec99a36fb514abd7ebea2c9c03f0c4b946a1`  
> Review type: consolidation of CR-001 and CR-002, correction of prior reviewer conclusion, and static reconciliation; not a new implementation review.  
> Source-code changes by reviewer: none.

## 1. Purpose and authority

This report consolidates the two earlier records:

- [CR-001 — Independent re-review](CR-001-recheck-0fa5497.md)
- [CR-002 — Correction and independent self-review](CR-002-correction-and-self-review.md)

It is the single current review record for the review work previously split across those files. The two prior reports remain immutable historical records and are not deleted or edited. Where they conflict, this report gives the reconciled disposition and explicitly identifies the evidence delta.

The repository's current review protocol and baseline govern this report. Chat history and earlier reviewer wording are not authoritative evidence.

## 2. Repository reconstruction and evidence boundary

### 2.1 Repository state

The review-artifact HEAD at the start of this consolidation is recorded as:

`d9ecec99a36fb514abd7ebea2c9c03f0c4b946a1`

The review documentation at this HEAD includes the strengthened review protocol, the corrected baseline, and the index entry recording CR-001/CR-002. The code-under-review remains `0fa5497eac4aa2c3e0df96ca45c066461643771b`. These are separate identities.

The code snapshot reviewed by CR-001/CR-002 is not being silently replaced with the latest repository state. This report consolidates the evidence for that exact code snapshot; it does not claim that a later Opus source-code commit has been reviewed.

### 2.2 Governing and historical records consulted

- `tests/reviews/REVIEW-PROTOCOL.md`
- `tests/reviews/REVIEW-BASELINE.md`
- `tests/reviews/REVIEW-INDEX.md`
- `tests/reviews/CR-000-consolidated-review.md`
- `tests/reviews/CR-000-response.md`
- `tests/reviews/CR-001-recheck-0fa5497.md`
- `tests/reviews/CR-002-correction-and-self-review.md`
- `specs/chan108-v1.md`

The relevant code/test snapshot was inspected at the exact code-under-review commit:

- `chanview/engine.py`
- `chanview/models.py`
- `chanview/multilevel.py`
- `chanview/sources.py`
- `tests/test_cr000.py`

### 2.3 Change classification

The reviewed implementation snapshot `0fa5497...` contains the engine/model/multilevel/source changes, the SEGMENT-V1 specification, and targeted tests described in CR-001. The later commits represented in the CR-002 correction history and the review-artifact HEAD recorded above are governance/review-documentation changes; they are not a new Opus implementation submission.

No claim is made here that the implementation changed after `0fa5497...`.

### 2.4 Test and evidence limits

- Reviewer-run tests for this consolidated review: **none**.
- Runtime behavior: **not independently verified**.
- CR-001 recorded Opus's local report of 43 passing tests, but the reviewer did not reproduce that run. The prior report found no inspectable CI evidence for that result.
- Static code inspection is not runtime verification.
- No source-code files were modified by the reviewer.

## 3. Controlling SEGMENT-V1 rules

The following distinctions control the findings:

1. **Normative project specification:** `specs/chan108-v1.md`.
2. **Confirmed project decisions:** the decisions recorded in the specification, `REVIEW-BASELINE.md`, and the dated user decision in `CR-000-response.md`.
3. **Source-backed theory interpretation:** only where the relevant course passage has been checked.
4. **Engineering assumptions / open questions:** not to be promoted into confirmed theory or project rules.

Material decisions relevant here:

- The first three pens of a candidate segment must have a common interval of positive length: `max(low) < min(high)`. Tangency is insufficient.
- If that candidate fails, advance to the next same-direction candidate at `start + 2`; the intervening pen is skipped and is not itself promoted to a segment candidate. This is an explicitly confirmed SEGMENT-V1 project/engineering decision, not a claim that this exact loop operation is verbatim original Chan theory.
- `Pen.high/low` are endpoint-based structural values. The covered-normalized-bar envelope is diagnostic only and must not feed feature-element construction, segment qualification/extrema, or centers.
- Repeated equal diagnostic extremes must preserve all matching normalized-bar provenance positions. This is separate from the structural endpoint interval.
- Break occurrence, old-segment termination confirmation, and new-segment establishment are separate events. In the specified Lesson-71 special case, the first reverse pen is provisionally `MIDDLE_PEN` and belongs to neither adjacent feature sequence.

## 4. Consolidated finding summary

| Finding | Severity | Reconciled assessment | Evidence boundary / next action |
|---|---:|---|---|
| CR-001 | P0 | Historical missing-overlap-gate defect was addressed in code at `0fa5497...`. The later allegation that approved `start + 2` advancement skips an eligible `start + 1` candidate is **withdrawn as an incorrect reviewer conclusion**. Static alignment; runtime unverified. | The specification §5 and `CR-000-response.md` approve same-direction advancement. Run targeted and full tests before runtime verification. |
| CR-002 | P1 | Historical CR-000 formal-linkage defect remains a historical finding. The candidate implementation at `0fa5497...` aligns with the narrow recorded engineering contract by static inspection; runtime unverified. | Run deterministic all-forming and mixed-state tests and the full suite. |
| CR-003 | P1 | Needs Verification / Open. | Trace both third-pen shortcut paths independently, including premises, ownership, confirmation semantics, and mirrored directions. |
| CR-004 | P2 | Historical no-op validation defect has a candidate static fix at `0fa5497...`; runtime unverified. | Independently run targeted Bar/cleaning tests and the full suite. |
| CR-005 | P1 | Latest-known-posture lifecycle decision is recorded; implementation is a static candidate fix, not runtime verified. | Verify with generated real-analysis cases and run tests. |
| CR-006 | P1 | Coverage Gap / Open. | Add deterministic transition, MIDDLE_PEN, mirrored CASE_1/CASE_2, pending-prefix, and repeated-extreme provenance tests. |
| CR-007 | P1 | The old full-envelope-as-canonical allegation is superseded by the confirmed endpoint-plus-diagnostic rule. Diagnostic envelope computation/provenance remains insufficiently verified. | Add deterministic synthetic `build_pens()` coverage and verify preservation of all repeated-extreme provenance positions. |

No Finding is marked Fixed/Verified by this report.

## 5. Detailed reconciled assessments

### CR-001 — first-three-pen positive-overlap qualification and candidate advancement

**Rule category:** confirmed SEGMENT-V1 project decision, recorded in `specs/chan108-v1.md` §5 and `REVIEW-BASELINE.md` §3.1.  
**Code:** `chanview/engine.py`, `_first_three_overlap()`, `build_segments()`, and `validate()`.  
**Relevant tests:** CR-001 tests in `tests/test_cr000.py`.

#### Established static behavior

At the reviewed code commit:

- `_first_three_overlap()` uses the strict positive-overlap condition `max(p.low) < min(p.high)`.
- `build_segments()` applies this gate before scanning a candidate.
- A failed candidate advances with `start += 2`.
- `validate()` checks the first-three overlap condition for emitted non-gap segments.

This is statically aligned with the approved rule.

#### Correction of the prior reviewer error

CR-001 originally alleged that `start += 2` could skip an eligible opposite-direction candidate at `start + 1`. Its four-pen example showed that a shifted three-pen sliding window beginning at the intervening pen could pass the overlap predicate.

That example did **not** establish that the intervening pen was an eligible candidate under the approved same-direction/parity candidate definition. The report silently substituted a sliding-window candidate model for the confirmed project rule.

The controlling evidence is:

- `CR-000-response.md`, dated 2026-12-30, records the explicit decision to advance a failed candidate by same-direction parity using `start += 2`, with the intervening pen skipped and not made a segment.
- `specs/chan108-v1.md` §5 records the same rule.
- `REVIEW-BASELINE.md` §3.1 now records the decision and its project/engineering status.

**Disposition:** withdraw the allegation that `start += 2` skips an eligible `start + 1` candidate. This is a correction to the reviewer assessment, not a runtime pass.

#### Remaining boundary

The original CR-000 defect was that the first-three positive-overlap qualification was absent at code snapshot `889e368...`. The gate is present in `0fa5497...` by static inspection. Do not conflate that historical defect with the withdrawn candidate-advancement allegation.

The existing tests include deterministic positive-overlap, disjoint, tangency, too-few-pens, and disqualified-start assertions. They do not constitute reviewer-run execution in this report.

### CR-002 — formal linkage with unknown/forming coarse states

**Rule category:** confirmed project engineering contract, not an original-text theorem.  
**Code:** `chanview/multilevel.py`, `build_formal_linkage()`.  
**Tests:** CR-002 tests in `tests/test_cr000.py`.

The narrow contract recorded in the Baseline is:

- If all coarse states are `unknown/forming`, the linkage cannot be formal.
- In a mixed set, confirmed non-contradicting states participate; `unknown/forming` are neutral.

The reviewed implementation and deterministic synthetic tests appear aligned with this contract by static inspection. The tests cover an all-forming coarse level and a confirmed-plus-forming mixed case. No tests were run by the reviewer.

**Disposition:** retain the prior candidate-fix assessment; runtime verification remains outstanding. Do not broaden this conclusion beyond the recorded contract.

### CR-003 — third-pen shortcut paths

The historical review identified two shortcut paths with different index anchors. Neither CR-001 nor CR-002 supplies enough evidence to establish the exact theoretical premises, pen ownership, or the state transition each path proves.

The presence of two paths is not, by itself, proof of a defect. Both paths need independent traces, including reverse-direction/mirrored cases, and a clear distinction among break occurrence, old-segment termination, and new-segment establishment.

**Disposition:** Needs Verification / Open. No evidence delta justifies changing the status.

### CR-004 — Bar open-price validation no-op

**Rule category:** implementation/data-validation contract recorded in the prior response and specification.  
**Code:** `chanview/models.py`, `Bar.__post_init__()`; `chanview/sources.py`, `clean_bars()`.  
**Test:** CR-004 test in `tests/test_cr000.py`.

The ineffective `or True` expression identified at the historical CR-000 snapshot is removed at `0fa5497...`. The model retains the `high >= low` hard invariant; OHLC interval consistency is delegated to `clean_bars()`. The targeted test constructs an invalid Bar and checks that cleaning drops it, by static inspection.

**Disposition:** candidate static fix; runtime verification outstanding. No claim of Verified.

### CR-005 — higher-center / latest-known posture

**Rule category:** confirmed project lifecycle decision, as recorded in the response/specification.  
**Code:** `chanview/multilevel.py`, `level_state_at()`.  
**Test:** CR-005 test in `tests/test_cr000.py`.

The reviewed implementation selects the knowable trend entry with the latest confirmation index, allowing a later confirmed posture to supersede an earlier higher consolidation. The synthetic test covers before confirmation, after higher-center confirmation, and after a later trend confirmation.

The static assessment is limited to the recorded lifecycle contract and the visible trend-entry construction. It does not establish that every generated `trend_types()` output and segment range is correct on real analyses.

**Disposition:** static candidate fix; runtime and generated-real-analysis verification outstanding.

### CR-006 — test coverage gap

The targeted test file adds coverage for overlap qualification, formal-linkage states, Bar cleaning, latest-known posture, and endpoint/envelope diagnostics. Important deterministic cases remain absent or insufficient:

- separation of break occurrence, old-segment termination confirmation, and new-segment establishment;
- `MIDDLE_PEN` ownership and exclusion from both feature sequences;
- mirrored CASE_1 / CASE_2 cases in both directions;
- pending-prefix behavior;
- deterministic synthetic `build_pens()` envelope calculation with an interior extreme;
- repeated equal diagnostic extremes preserving every matching normalized-bar provenance position.

Some real-data tests return early when local cache files are absent; they are not deterministic coverage for the behavior behind those early returns.

**Disposition:** Coverage Gap / Open. This is a test-evidence gap, not proof of an implementation defect.

### CR-007 — endpoint interval, diagnostic envelope, and provenance

**Rule category:** confirmed project decision, recorded in `specs/chan108-v1.md` §4 and `REVIEW-BASELINE.md` §3.2.

The earlier CR-000 report treated the full covered-normalized-bar envelope as the canonical pen interval. That premise was superseded by the explicit user decision that `Pen.high/low` remain endpoint-based and the covered-bar envelope is diagnostic only.

At `0fa5497...`:

- `Pen.high/low` are computed from endpoint prices.
- `Pen.env_high/env_low` store diagnostic envelope values.
- `build_pens()` computes envelope extrema over the covered normalized-bar slice.
- The inspected feature-element path uses endpoint `p.high/p.low`, not the diagnostic envelope.

The reviewed `Pen` model does not expose a collection of all normalized-bar indices attaining the envelope extrema. The reviewed `build_pens()` computes only the envelope values. This is a **separate provenance concern**, not a reason to revive the withdrawn full-envelope-as-canonical interval claim.

The Baseline requires repeated equal diagnostic extremes to preserve all candidate provenance positions. Before asserting a confirmed implementation defect or proposing a shared-model change, audit the intended API/consumer contract and all consumers, as required by the protocol. Existing tests do not deterministically exercise `build_pens()` with repeated equal interior extrema.

**Disposition:** endpoint structural rule is settled; diagnostic computation and complete provenance preservation remain unverified. Keep the test gap in CR-006 and do not misclassify the provenance concern as an endpoint-interval defect.

## 6. Three-pass reviewer self-audit

### Pass A — Rule and scope

- Re-read the current Protocol, Baseline, and normative specification.
- Confirmed that `start + 2` is an approved same-direction candidate advancement decision, not an unapproved heuristic.
- Confirmed that endpoint-based `Pen.high/low` plus diagnostic envelope supersedes the old full-envelope-as-canonical premise.
- Kept project decisions, historical source interpretations, engineering contracts, and open questions distinct.

### Pass B — Code and execution

- Reconciled the reviewed code snapshot and relevant source/test files at `0fa5497...`.
- Checked the overlap gate, candidate advancement branch, validation check, endpoint/envelope model fields, and test fixture intent.
- Did not run tests; no runtime claim is made.
- The full downstream consumer audit required to close the provenance concern is not claimed complete.

### Pass C — Consistency, falsifiability, and prior-conclusion audit

- Compared CR-001's allegation against the controlling project decision and specification.
- Established that its counterexample exercises a different sliding-window candidate model and therefore does not falsify the approved rule.
- Explicitly withdrew the unsupported allegation while preserving CR-001 as immutable history.
- Preserved CR-003 and CR-006 as open/coverage-gap assessments; did not upgrade static candidate fixes to Verified.
- Kept diagnostic provenance separate from endpoint structural semantics.

## 7. Final disposition and next actions

This report replaces the split CR-001/CR-002 presentation as the consolidated current record for that review work. It does not erase the earlier immutable reports and does not claim a new code review beyond the `0fa5497...` snapshot.

Next actions:

1. Keep the CR-001 candidate-advancement allegation withdrawn. Do not add a regression asserting that the skipped opposite-direction pen is a valid candidate unless the approved candidate-ownership rule is changed.
2. Independently derive and test both CR-003 third-pen shortcut paths, including mirrored directions and pen ownership.
3. Add deterministic CR-006 transition, MIDDLE_PEN, mirrored CASE_1/CASE_2, and pending-prefix tests.
4. Audit all consumers of diagnostic envelope/provenance before deciding whether missing provenance positions are an implementation defect or an API/coverage gap.
5. Add a synthetic `build_pens()` test with an interior extreme and repeated equal extreme positions.
6. Run the targeted and full test suites in a reproducible environment and record exact commands/results before any Finding is marked Fixed/Verified.

**Final status:** no Finding is marked Fixed/Verified; no tests were run by the reviewer; no source code was changed.
