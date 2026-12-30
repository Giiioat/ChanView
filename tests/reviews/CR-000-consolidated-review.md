# ChanView — Consolidated Code Review (CR-000)

> **Single consolidated review record.** This document replaces the earlier CR-000 report, its errata/re-check supplements, the separate review index, protocol, and baseline documents.
>
> **Code under review is fixed at** `889e368749d090220d61fd9807827f2d32dae910`. All commits after that SHA in the previously observed history are review-documentation commits, not Opus source-code changes. They must not be treated as implementation progress.

## 1. Review identity and evidence boundary

| Field | Value |
|---|---|
| Repository | `Giiioat/ChanView` |
| Branch | `develop` |
| Code-under-review commit | `889e368749d090220d61fd9807827f2d32dae910` |
| Review type | Static code/specification review |
| Source-code changes by reviewer | None |
| Tests / market-data replay | Not run |
| Primary specification | `specs/chan108-v1.md` at the reviewed commit |
| Review scope | Single-level structure engine; pen/segment interval semantics; multi-level formal linkage and state; Bar validation; relevant tests |
| Explicitly not reviewed in depth | H2 recursive prototype in `chanview/recursive.py`; full backtest correctness; data-source and UI behavior outside findings below |

### Source files inspected at the exact code commit

| File | Blob SHA |
|---|---|
| `chanview/engine.py` | `b3e83d1e8eeb387d6f18ae9a9c12be1c423ef58b` |
| `chanview/models.py` | `f8b3065ea0a286bc357431fc8d28b47a522858ed` |
| `chanview/multilevel.py` | `6db0b5585382324a6954aa295cce8ef523267501` |
| `chanview/backtest.py` | `f63d2e39b796675bfe0ce661d4016272d6ed9e48` |
| `tests/test_engine.py` | `77bfacb5cbc0290670241b4427935ff4a94ba8d8` |
| `tests/test_v2.py` | `42cce807ad5be30048491e1ea635928031859de7` |
| `specs/chan108-v1.md` | `91f1913a5f06ad7793251ccc858f68cbd825c17b` |

The complete repository tree at the reviewed commit contains two test files: `tests/test_engine.py` and `tests/test_v2.py`. The findings below are static findings against this exact snapshot. No claim is made that a test was executed or that any issue was reproduced at runtime.

## 2. Review method and decision hierarchy

This review distinguishes four kinds of statements:

1. **Specification/source-backed requirement** — stated in the repository specification or supported by the referenced lesson interpretation.
2. **Confirmed project decision** — explicitly agreed during the ChanView design discussion and treated as binding for this implementation.
3. **Engineering assumption** — a provisional implementation choice, not a theory fact.
4. **Unresolved question** — not sufficiently defined to support a definitive defect finding.

A code comment or docstring is evidence of intended implementation behavior, not proof that the behavior correctly implements Chan theory. A test gap is not, by itself, proof of a code defect. A prior review conclusion is not proof that the current code still has the issue; the code commit must be checked.

Each finding below states what is established and what is not. Finding IDs are stable and should be reused for the same underlying issue in later reviews.

## 3. Frozen SEGMENT-V1 project decisions relevant to this review

### 3.1 First-three-pen qualification

- The first three pens of a candidate segment must have a common overlap interval of **positive length**.
- For the three canonical pen intervals:
  `common_low = max(p.low for p in first_three)`
  `common_high = min(p.high for p in first_three)`
- Qualification requires `common_low < common_high`. Boundary contact (`common_low == common_high`) is not overlap.
- A later stable corresponding fractal in the subsequent feature sequence cannot retroactively qualify a candidate whose first three pens fail this condition.
- Failure of a candidate's qualification does not, by itself, establish whether the old segment terminates or continues.
- No blind candidate-window movement such as `start += 2` has been approved. Candidate boundary and pen ownership must be derived, not guessed.

### 3.2 Canonical pen interval and provenance

- The interval of a pen used for SEGMENT-V1 feature-sequence construction must reflect the actual high/low envelope of **all normalized bars covered by that pen**, not merely its two endpoint prices.
- The exact normalized-index coverage convention must be explicitly defined against `Pen.start_norm_idx` and `Pen.end_norm_idx`; do not leave inclusive/exclusive semantics implicit.
- Extreme normalized-bar positions are provenance only; they do not decide whether a segment is established.
- If the same extreme value occurs at multiple normalized-bar positions, preserve all candidate positions. Do not silently choose one.
- CR-001 and CR-007 have separate structural questions but share this interval-source dependency. They must not be implemented with contradictory definitions of `Pen.low/high`.
- Before changing shared `Pen.high/low` behavior, audit all consumers and side effects.

### 3.3 MIDDLE_PEN and transition separation

- In the special Lesson-71 case discussed and provisionally adopted by the project, the first reverse-direction pen that directly breaks the old segment is represented as engineering state `MIDDLE_PEN`.
- It is not assigned to the old segment's feature sequence or the new segment's feature sequence.
- Keep these events distinct: (a) break occurrence, (b) confirmation that the old segment has terminated, and (c) confirmation that a new segment has been established.
- Do not treat one event as automatic proof of another without an explicit rule.

### 3.4 Feature-sequence inclusion

- Inclusion processing within one feature sequence proceeds from left to right.
- Inclusion processing does not cross a turning-point boundary.
- Do not merge elements across separate feature sequences.

## 4. Executive finding summary

| ID | Severity | Assessment | Summary |
|---|---:|---|---|
| CR-001 | P0 | **Confirmed / Open** | Candidate segment's first three pens are not checked for positive-length common overlap. |
| CR-002 | P1 | **Confirmed / Open — narrow scope** | All-unknown/all-forming coarse-level states can leave formal linkage as `True`; mixed-state semantics remain unresolved. |
| CR-003 | P1 | **Needs Verification** | Two third-pen shortcut paths use different index anchors; their exact Lesson-71 premises and transition semantics are not established by current evidence. |
| CR-004 | P2 | **Confirmed / Open** | `Bar.__post_init__` open-price validation is a no-op because of `or True`. |
| CR-005 | P1 | **Suspected / Open** | Higher-center state has no visible end-span check; correctness depends on unresolved lifecycle semantics. |
| CR-006 | P1 | **Coverage Gap / Open** | Focused deterministic tests for key segment qualification and state transitions are missing. |
| CR-007 | P1 | **Confirmed / Open** | Pen and feature-element intervals are endpoint-derived rather than derived from all covered normalized bars; this shares interval semantics with CR-001. |

No finding is marked Fixed or Verified. There is no Opus implementation commit after the reviewed code SHA in the review-documentation history examined for this consolidation.

---

## 5. Detailed findings

### CR-001 — Candidate segment does not enforce first-three-pen positive overlap

**Severity:** P0  
**Assessment:** Confirmed / Open  
**Code:** `chanview/engine.py`, `build_segments()` around lines 203 onward; `validate()` around lines 444–458  
**Specification:** `specs/chan108-v1.md`, §5  
**Confirmed project decision:** §3.1 above

#### Expected behavior

For the first three pens of each candidate segment, calculate the intersection of their canonical price intervals. The candidate qualifies only if the common interval has positive length:

```python
common_low = max(p.low for p in first_three)
common_high = min(p.high for p in first_three)
qualified = common_low < common_high
```

Equality is not sufficient. A later feature-sequence fractal must not establish a candidate that failed this initial qualification.

#### Actual implementation

`build_segments()` starts scanning whenever `start + 2 < n`. It selects the direction and begins processing without checking the first three pens' common interval. The validator checks direction and minimum pen count, but it does not check first-three-pen overlap.

Relevant implementation shape:

```python
n = len(pens)
start = 0
while start + 2 < n:
    d = pens[start].direction
    opp = "down" if d == "up" else "up"
    # scan begins; no first-three common-overlap gate
```

The validator's segment checks similarly do not calculate the first-three common interval.

#### Why this is confirmed

The required qualification is explicit in the specification and confirmed project decisions. The reviewed production builder and validator contain no corresponding qualification check. This is not merely a missing test: the structural gate is absent from the implementation path.

#### Impact

An unqualified candidate can be emitted as a segment and then feed centers, trends, divergence/signals, multi-level analysis, and backtesting. The exact downstream impact depends on the data, but the missing gate is established.

#### Required action / verification

1. First settle and implement the canonical pen interval described in CR-007; CR-001 must use that same interval unless a documented rule proves otherwise.
2. Add deterministic cases for positive overlap, disjoint intervals, and boundary-only contact.
3. Add a case where an unqualified candidate is followed by a stable feature-sequence fractal; it must remain unqualified.
4. Explicitly test that qualification failure does not automatically imply old-segment termination or continuation.
5. Derive the next candidate boundary and pen ownership from the state machine. Do not insert a guessed `start += 2` rule.

### CR-002 — Formal linkage can remain true when all coarse states are unknown/forming

**Severity:** P1  
**Assessment:** Confirmed / Open, narrowly scoped  
**Code:** `chanview/multilevel.py`, `build_formal_linkage()` around lines 219–255

#### Intended contract

The function docstring says: “Unknown/forming does not link.” At minimum, a result must not become formally linked solely because every available coarse level is unknown or forming.

#### Actual implementation

The implementation initializes:

```python
states = []
formal = bool(coarse)
```

For `unknown`, it executes `continue` without changing `formal`. For `forming`, there is no explicit rejection branch. Only a contradictory coarse state sets `formal = False` (with pan-divergence signals separately forced false).

Therefore, if one or more coarse levels are available and all returned states are unknown/forming, and no contradiction is found, `formal` can remain `True`.

#### Scope correction — mixed states are not yet proven defective

Do **not** generalize this finding to every mixed case containing unknown/forming. The current docstring does not unambiguously settle whether:
- every available/required coarse level must provide a usable confirmed state; or
- one confirmed non-contradictory coarse state is sufficient while unknown/forming levels are neutral.

The confirmed defect is limited to the all-unknown/all-forming case. Mixed-state behavior needs an explicit contract.

#### Required action / verification

Add separate tests for all-unknown, all-forming, confirmed-plus-unknown, confirmed-plus-forming, and a contradictory confirmed state. Decide the mixed-state contract explicitly and make implementation, docstring, and tests agree.

### CR-003 — Two third-pen shortcut paths need separate source-rule verification

**Severity:** P1  
**Assessment:** Needs Verification  
**Code:** `chanview/engine.py`, `build_segments()` and `_reverse_confirm()`

#### Evidence

There are two shortcut paths:

1. **Direct path in `build_segments()`:** after a pen-break is detected and `tp = extreme_pen` is selected, the code compares the current reverse pen `pens[k]` with `pens[k+2]`. If the latter extends beyond the former in the reverse direction, it sets `confirmed_at` directly.
2. **Path in `_reverse_confirm()`:** it compares `pens[turn_pen + 1]` with `pens[turn_pen + 3]` and can return `("confirmed", turn_pen + 3)`.

The paths use different index anchors. They may coincide in some cases, but the direct path is anchored at the current break pen `k`, while the helper path is anchored at `turn_pen`. Their premises cannot be assumed identical.

Both paths directly contribute to confirmation of the old segment boundary. Their comments describe the Lesson-71 third-pen rule, but comments alone do not establish the exact theorem premises or whether the shortcut also proves new-segment establishment.

#### What is not established

The current evidence does not prove that either shortcut is necessarily wrong. In particular, the exact counting of the relevant pens, the required direction/ownership sequence, and whether the rule confirms only old-segment termination or also new-segment establishment must be resolved against the source context.

The project decision about `MIDDLE_PEN` must be traced through both paths. Likewise, the first-three-pen qualification must not be silently assumed to be satisfied by either shortcut.

#### Required action / verification

1. Trace every caller and exact pen-index sequence for each path independently.
2. Compare each path with the Lesson-71 context and the project's frozen transition decisions.
3. Establish what each shortcut confirms: old-segment termination, new-segment qualification, or both under additional premises.
4. Test mirrored up/down cases, cases where the two anchors differ, and cases where a break occurs but a new candidate is not yet qualified.
5. Do not remove or retain either shortcut solely based on its comment.

### CR-004 — Bar open-price validation is a no-op

**Severity:** P2  
**Assessment:** Confirmed / Open  
**Code:** `chanview/models.py`, `Bar.__post_init__()`, around lines 16–20

#### Evidence

```python
if not (self.low <= self.open <= self.high or True):
    pass
```

Because `or True` is always true, the negated condition is always false and the body cannot execute. The code does not validate that `open` is within `[low, high]`.

#### Impact and scope

A directly constructed `Bar` can pass this particular model-level check with an open price outside the high/low interval. Other input-cleaning paths may validate some rows, but that does not make this model check effective for all callers.

The intended ownership of OHLC validation should be made consistent across constructors and data cleaning. Do not broaden the fix into unrelated validation policy without defining it.

#### Required action / verification

Replace the no-op with an explicit tested invariant, or remove it if validation is intentionally centralized elsewhere. Test an invalid open below low, above high, and valid boundary values.

### CR-005 — Higher-center state may persist beyond its represented span

**Severity:** P1  
**Assessment:** Suspected / Open  
**Code:** `chanview/multilevel.py`, `level_state_at()`, around lines 196–208

#### Evidence

The function builds `known_centers` using the confirmation time of each center's ending segment. It limits `active_center` to the queried index lying between the first segment's start and last segment's end.

However, `higher` is built only by checking that the higher center's ending segment is confirmed by the queried index:

```python
higher = [
    h for h in analysis.higher_centers
    if h.seg_end < len(analysis.segments)
    and analysis.segments[h.seg_end].confirm_idx <= idx
]
if higher:
    state = "higher_consolidation"
```

There is no visible check that the query index remains within the higher center's represented span.

#### Why this remains suspected

Whether this is a defect depends on the intended lifecycle of `higher_consolidation`: it may be an active state bounded by the center's span, or a persistent historical posture that remains relevant after the span. The current reviewed specification and code comments do not settle this sufficiently.

#### Required action / verification

Define the lifecycle semantics first. Then test queries before, during, and after the higher-center span. Do not add an end-span check until the state contract is decided.

### CR-006 — Focused theorem-level tests for segment qualification and transitions are missing

**Severity:** P1  
**Assessment:** Coverage Gap / Open  
**Files:** `tests/test_engine.py`, `tests/test_v2.py`

The inspected tests cover general segment minimum count/alternation, prefix invariance, feature-sequence normalization, and irregular segment extrema. They do not establish the critical segment state transitions with focused, hand-constructed pen and normalized-bar sequences.

Important missing or insufficiently demonstrated cases:

1. First-three-pen positive common overlap, disjoint intervals, and boundary-only contact.
2. A candidate failing qualification followed by a later feature-sequence fractal.
3. Old-segment damage versus confirmed termination.
4. Old-segment termination versus new-segment establishment.
5. `MIDDLE_PEN` ownership at the turning point.
6. CASE_1 / CASE_2 confirmation and abort paths in both mirrored directions.
7. Pending candidate and prefix behavior before confirmation.
8. A pen whose interior normalized bar extends beyond both endpoint prices.
9. Repeated equal extreme values at multiple normalized-bar positions, preserving all provenance.

The existing `test_g1_irregular_segment_true_extremes` constructs `Pen` objects directly and checks segment extrema relative to the supplied `Pen.high/low`. It does not connect the pen to its covered normalized bars and therefore does not prove that an interior normalized-bar extreme is included in the pen interval.

A coverage gap alone does not prove that every untested behavior is wrong. These tests are needed to establish the stated rules and prevent regressions.

### CR-007 — Pen and feature-element intervals use endpoints, not the covered normalized-bar envelope

**Severity:** P1  
**Assessment:** Confirmed / Open  
**Files:** `chanview/models.py`, `chanview/engine.py`

#### Confirmed project rule

As stated in §3.2, the pen interval used for feature-sequence construction must reflect the actual high/low values of all normalized bars covered by that pen, and repeated extreme positions must be retained as provenance.

#### Actual implementation

In `models.py`, `Pen.high` and `Pen.low` use only the endpoint prices:

```python
@property
def high(self):
    return max(self.start_price, self.end_price)

@property
def low(self):
    return min(self.start_price, self.end_price)
```

`Pen` stores `start_norm_idx` and `end_norm_idx`, but it does not store or derive the full normalized-bar envelope or the complete set of positions attaining each extreme.

In `engine.py`, forward feature elements are created using `_FE(p.high, p.low, k, k)`; the reverse-candidate path in `_reverse_confirm()` also creates feature elements from `p.high/p.low`. Thus both paths receive endpoint-derived intervals.

#### Impact

An interior normalized bar can extend beyond both pen endpoint prices. If so, the interval passed into feature-sequence inclusion processing and fractal detection is too narrow. This can alter inclusion relationships, the standard feature sequence, fractal detection, CASE_1 / CASE_2 classification, and inferred termination points.

#### Dependency with CR-001

CR-001 and CR-007 are distinct findings:
- CR-001 is about the structural qualification decision for the first three pens.
- CR-007 is about the source and representation of each pen's interval.

They share the same underlying interval definition. The first-three-pen overlap check must not be implemented using endpoint-only intervals if the confirmed rule requires the full normalized-bar envelope.

#### Required action / verification

1. Define whether the covered normalized-bar index range includes both endpoint indices, and justify it from pen construction.
2. Derive each pen's high/low from every normalized bar in that covered range.
3. Preserve all normalized-bar indices attaining repeated high/low values as provenance.
4. Use the same canonical interval in CR-001 and both forward/reverse feature-element paths unless a distinct definition is justified by an explicit rule.
5. Audit every consumer before changing `Pen.high/low`, including segment extrema, centers, validation, and rendering.
6. Add tests linking real normalized bars to pen construction, including interior extremes and repeated extremes; then rerun mirrored CASE_1 / CASE_2 tests.

---

## 6. Cross-finding dependencies and implementation order

The findings should not be treated as seven unrelated patches.

### Shared interval dependency: CR-001 and CR-007

Resolve the canonical pen interval first. The interval's normalized-index coverage and provenance representation must be explicit. Then use it consistently for first-three-pen qualification and feature-sequence elements. Audit all downstream consumers before modifying a shared model property.

### State-machine dependency: CR-001, CR-003, and CR-006

Candidate qualification, break occurrence, old-segment termination confirmation, new-segment establishment, and pen ownership must remain distinct. The two third-pen shortcut paths need separate premise checks. Deterministic tests must cover the resulting transitions.

### Multi-level semantic dependency: CR-002 and CR-005

CR-002's all-unknown/all-forming case is confirmed. Its mixed-state contract needs specification. CR-005 cannot be settled until higher-center lifecycle semantics are defined. Do not conflate these two state questions.

### Independent model validation: CR-004

CR-004 is a clear local no-op and can be handled separately after the higher-priority structural definitions are settled.

### Recommended order

1. Define the canonical pen interval and provenance representation (shared prerequisite for CR-001/CR-007).
2. Implement and test CR-001 and CR-007 without introducing an unproven candidate-window advancement rule.
3. Resolve the state-machine semantics and audit both CR-003 shortcut paths; add the corresponding CR-006 tests.
4. Specify and fix CR-002 mixed-state semantics, while retaining the confirmed all-unknown/all-forming defect.
5. Specify CR-005 higher-center lifecycle and then decide whether code changes are needed.
6. Correct CR-004's no-op validation with explicit invariant ownership and tests.
7. Only after these checks, assess downstream centers, signals, multi-level behavior, and backtest impact.

This is a review sequence, not authorization to implement broad refactors.

## 7. Positive observations (not a correctness certification)

The reviewed code has several useful mechanisms:
- Causal signal discovery scans prefixes and records first discovery indices.
- Causal execution schedules pending events for a later execution bar rather than simply filling at the signal bar close.
- Signal chart position, engine confirmation index, and discovery index are represented separately.
- Center construction excludes an unconfirmed tail segment.
- Deterministic tests and a written specification provide a foundation for more rigorous theorem-level fixtures.

These observations do not certify timestamp alignment, point-in-time price series, adjustment-factor correctness, cross-timeframe execution mapping, or full backtest validity.

## 8. Final disposition

The unified review conclusion for code commit `889e368749d090220d61fd9807827f2d32dae910` is:

- **Confirmed:** CR-001, CR-002 (narrowly scoped), CR-004, CR-007.
- **Needs Verification:** CR-003.
- **Suspected:** CR-005.
- **Coverage Gap:** CR-006.

No tests were run. No source code was modified. No finding is marked Fixed/Verified. The H2 recursive prototype and other explicitly excluded areas are not approved by omission.

Any later review must first establish whether there is a new Opus source-code commit. If the code is still at `889e368...`, do not describe later review-documentation commits as code changes. If new code exists, bind the next review to that exact new code SHA and compare it with this consolidated baseline.
