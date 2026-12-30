# ChanView Review Baseline

> This baseline records confirmed project decisions and the historical CR-000 assessment. It is not a replacement for the normative specification or original Chan theory texts. Revalidate all historical findings against current code before treating them as current defects.

## 1. Repository and snapshot identity

- Repository: `Giiioat/ChanView`
- Working branch: `develop`
- CR-000 code-under-review snapshot: `889e368749d090220d61fd9807827f2d32dae910`
- Consolidated review report: [CR-000 consolidated review](CR-000-consolidated-review.md)
- The code snapshot and review-documentation HEAD are different identities. Resolve the current `develop` HEAD before every review; never infer it from this baseline.
- The commits after the code snapshot identified in the consolidated review were review-documentation changes, not Opus source-code changes, as observed at that review time.

## 2. Normative sources and precedence

Use sources in this order, while preserving the distinction between theory and project decisions:

1. Applicable normative repository specification (currently `specs/chan108-v1.md`).
2. Explicitly confirmed project decisions recorded below.
3. Original Chan theory course passages, after reopening and checking the cited source material.
4. Engineering assumptions, which remain provisional until explicitly approved.

A project decision may constrain implementation where the original text requires interpretation. Do not present a project decision as a verbatim statement from the original text.

Relevant original-text references previously discussed:
- Lesson 65: segment minimum structure, first-three-pen overlap, and segment break conditions.
- Lesson 67: feature sequence, inclusion processing, gaps, and CASE_1 / CASE_2 termination definitions.
- Lesson 71: turning-point handling, including the first reverse pen as an intermediate region in the described special case.
- Lessons 77–78: segment break confirmation, provisional A/B/C naming, and CASE_2 qualifications.
- Lesson 81: comparison conditions in examples 5 and 7.

Reopen source material and the applicable specification when a disputed interpretation is material. This summary is not a substitute for source verification.

## 3. Confirmed SEGMENT-V1 project decisions

### 3.1 First-three-pen qualification

- The first three pens of a candidate segment must have a common overlap interval of positive length.
- Define `common_low = max(p.low for p in first_three)` and `common_high = min(p.high for p in first_three)`.
- Qualification requires `common_low < common_high`. Boundary contact (`common_low == common_high`) is not sufficient.
- If the first three pens fail this qualification, the candidate segment is not eligible to be established, even if a stable corresponding fractal appears in its subsequent feature sequence.
- Failure of a candidate's qualification does not by itself prove that the old segment terminates or continues.
- No unconfirmed sliding-window rule such as blindly advancing the candidate start by two pens is approved.

### 3.2 Canonical pen interval and feature-element interval

- A pen's price interval for SEGMENT-V1 feature-sequence construction is derived from actual high/low values of all normalized bars covered by that pen, not merely its endpoint prices.
- The exact covered-index convention (inclusive/exclusive endpoints) must be explicit and checked against `Pen.start_norm_idx` and `Pen.end_norm_idx`.
- Extreme normalized-bar positions are provenance only; they do not determine whether a segment is established.
- If the same extreme value occurs on multiple normalized bars, preserve all candidate provenance positions.
- CR-001 and CR-007 share an interval-source concern: qualification and feature-element construction must not use contradictory definitions of `Pen.low/high`.
- Before changing `Pen.high/low` globally, audit all consumers, including segment extrema, center construction, validation, and rendering.

### 3.3 MIDDLE_PEN and transition separation

- In the special case discussed for Lesson 71, the first reverse-direction pen that directly breaks the old segment is provisionally represented as the engineering state `MIDDLE_PEN`.
- This pen is not assigned to the old segment's or new segment's feature sequence.
- Keep separate: occurrence of a break, confirmation that the old segment has terminated, and confirmation that a new segment has been established.
- Do not treat one event as automatic proof of another without an explicit rule.

### 3.4 Feature-sequence inclusion

- Inclusion processing within a feature sequence proceeds from left to right.
- Inclusion processing does not cross a turning-point boundary.
- Do not apply inclusion processing across separate feature sequences.

## 4. Historical CR-000 Finding ledger

The following is the unified historical assessment in `CR-000-consolidated-review.md`. It is not a claim that current code has been re-reviewed or that any finding has been fixed.

| Finding | Severity | Historical assessment | Evidence boundary / next action |
|---|---|---|---|
| CR-001 | P0 | Confirmed / Open | First-three-pen positive-length common-overlap qualification was absent in the reviewed snapshot. Recheck against current code and canonical pen interval. |
| CR-002 | P1 | Confirmed, narrowly scoped / Open | All-coarse-unknown/all-forming states can remain formal in the reviewed path. Mixed-state semantics remain undefined; do not generalize beyond evidence. |
| CR-003 | P1 | Needs Verification | Two third-pen shortcut paths were identified. Trace each independently; presence alone does not prove a theory violation. |
| CR-004 | P2 | Confirmed / Open | `Bar.__post_init__` contained an ineffective open-price validation expression. Recheck current code and validation ownership. |
| CR-005 | P1 | Suspected / Open | Higher-center lifecycle semantics remain unresolved: active-span-only versus persistent historical posture. |
| CR-006 | P1 | Coverage Gap / Open | Targeted tests are needed for qualification, transition separation, MIDDLE_PEN, mirrored CASE_1/CASE_2, and pending-prefix behavior. Coverage gap alone does not prove a defect. |
| CR-007 | P1 | Confirmed / Open | Feature-element intervals used endpoint-derived bounds in the reviewed snapshot. Recheck current code and shared interval semantics with CR-001. |

No finding is marked Fixed/Verified by this historical assessment. Only independent verification under `REVIEW-PROTOCOL.md` can justify that transition.

## 5. Unresolved definitions and cautions

- CR-002 mixed-state semantics: define how confirmed, unknown, and forming coarse levels combine.
- CR-003 third-pen shortcut semantics: separately trace both code paths and establish exact theoretical preconditions.
- CR-005 higher-center lifecycle: decide whether a center is active only over a bounded span or persists as historical posture.
- Canonical pen interval: settle normalized-index coverage and provenance representation, then ensure consumers use compatible semantics.
- Candidate boundary/ownership after failed first-three-pen qualification remains unresolved. Do not invent a start-index advancement rule.
- `chanview/recursive.py` / H2 prototype was not deeply reviewed in CR-000. Its omission is not approval.

## 6. Required behavior

Before reviewing, follow `REVIEW-PROTOCOL.md` and refresh repository state. If this baseline conflicts with a newer approved specification or explicit project decision, identify both sources and resolve the conflict explicitly. Never use this baseline to claim historical defects remain in current implementation without checking current code.
