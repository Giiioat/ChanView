# ChanView Review Baseline

> This is the review baseline, not a replacement for the normative specification or original Chan theory texts. It records project decisions and the current review ledger so later rounds do not silently reinterpret prior agreements.

## 1. Repository and snapshot identity

- Repository: `Giiioat/ChanView`
- Working branch: `develop`
- Baseline prepared against the repository state observed at commit:
  `98f4b5ce866989f47cae3e8ade351e8bcdd1aaaa`
- Code snapshot used by the initial CR-000 static review:
  `889e368749d090220d61fd9807827f2d32dae910`
- These are different identities: the former is the latest observed review-documentation HEAD; the latter is the code snapshot named by the existing CR-000 review record. Do not describe the latter as current HEAD.
- No newer source-code commit was observed in the recent commit list used to prepare this baseline. Re-resolve `develop` HEAD before every subsequent review.

## 2. Normative sources and precedence

Use sources in this order, while preserving the distinction between theory and project decisions:

1. The repository's applicable normative specification (currently referenced in CR-000 as `specs/chan108-v1.md`).
2. Explicitly confirmed project decisions recorded below and in the review history.
3. Original Chan theory course passages cited in the review history.
4. Engineering assumptions, which remain provisional until explicitly approved.

A project decision may constrain the implementation even where the original text requires interpretation. Do not present a project decision as a verbatim statement from the original text.

Relevant original-text references previously checked:
- Lesson 65: segment minimum structure, first-three-pen overlap, and segment break conditions.
- Lesson 67: feature sequence, inclusion processing, gaps, and CASE_1 / CASE_2 termination definitions.
- Lesson 71: handling at a turning point, including the first reverse pen as an intermediate region in the described special case.
- Lessons 77–78: segment break confirmation, A/B/C naming as provisional before break relations are confirmed, and CASE_2 qualifications.
- Lesson 81: the stated comparison condition in examples 5 and 7.

The review history contains the detailed source-specific discussion. Re-open the cited source material and applicable specification when a disputed interpretation is material; this summary is not a substitute for source verification.

## 3. Confirmed SEGMENT-V1 project decisions

### 3.1 First-three-pen qualification

- The first three pens of a candidate segment must have a common overlap interval of positive length.
- Define `common_low = max(p.low for p in first_three)` and `common_high = min(p.high for p in first_three)`.
- Qualification requires `common_low < common_high`. Boundary contact (`common_low == common_high`) is not sufficient.
- If the first three pens fail this qualification, the candidate segment is not eligible to be established, even if a stable corresponding fractal appears in its subsequent feature sequence.
- Failure of a candidate's qualification does not, by itself, prove either that the old segment terminates or that it continues.
- No unconfirmed sliding-window rule such as blindly advancing the candidate start by two pens is approved.

### 3.2 Canonical pen interval and feature-element interval

- A pen's price interval for SEGMENT-V1 feature-sequence construction is derived from the actual high/low values of all normalized bars covered by that pen, not merely from the two endpoint prices.
- The exact covered-index convention (inclusive/exclusive endpoints) must be made explicit and checked against the construction of `Pen.start_norm_idx` and `Pen.end_norm_idx`.
- Extreme normalized-bar positions are provenance only; they do not determine whether a segment is established.
- If the same extreme value occurs on multiple normalized bars, preserve all candidate provenance positions. Do not silently choose one position.
- CR-001 and CR-007 share this underlying interval-source concern: first-three-pen qualification and feature-sequence element construction must not use contradictory definitions of `Pen.low/high`.
- Before changing `Pen.high/low` globally, audit every consumer, including segment extrema, center construction, validation, and rendering. A shared interval correction must be checked for downstream effects.

### 3.3 MIDDLE_PEN and transition separation

- In the special case discussed for Lesson 71, the first reverse-direction pen that directly breaks the old segment is provisionally represented as the engineering state `MIDDLE_PEN`.
- This pen is not assigned to the old segment's feature sequence or the new segment's feature sequence.
- Keep these events distinct: occurrence of a break, confirmation that the old segment has terminated, and confirmation that a new segment has been established.
- Do not treat one event as automatic proof of another without an explicit rule.

### 3.4 Feature-sequence inclusion

- Inclusion processing within a feature sequence proceeds from left to right.
- Inclusion processing does not cross a turning-point boundary.
- Do not apply inclusion processing across separate feature sequences.

## 4. Current Finding ledger

The following is the unified assessment recorded after the three-pass CR-000 review and its supplemental corrections. It is a historical review assessment, not a claim that the current code has been re-reviewed or that any finding has been fixed.

| Finding | Severity | Unified assessment | Evidence boundary / next action |
|---|---|---|---|
| CR-001 | P0 | Confirmed / Open | First-three-pen positive-length common-overlap qualification was not implemented in the reviewed code snapshot. Recheck against current code and the canonical pen interval definition. |
| CR-002 | P1 | Confirmed, narrowly scoped / Open | All-coarse-unknown/all-forming states can remain formal in the reviewed path. Mixed confirmed + unknown/forming combinations need a defined contract; do not generalize the finding beyond its evidence. |
| CR-003 | P1 | Needs Verification | Two third-pen shortcut paths were identified, one in `build_segments()` and one in `_reverse_confirm()`. Presence alone does not prove a theory violation; trace each independently. |
| CR-004 | P2 | Confirmed / Open | `Bar.__post_init__` contains an open-price validation expression made ineffective by `or True`. Recheck current code and intended validation ownership. |
| CR-005 | P1 | Suspected / Open | Higher-center lifecycle semantics are unresolved: active-span-only versus persistent historical posture. Specify semantics before concluding the temporal filter is wrong. |
| CR-006 | P1 | Coverage Gap / Open | Targeted tests are needed for qualification, candidate failure followed by a fractal, old-segment break/termination/new-segment establishment, MIDDLE_PEN, mirrored CASE_1/CASE_2, and pending-prefix behavior. A coverage gap alone is not proof of an implementation defect. |
| CR-007 | P1 | Confirmed / Open | Feature-element interval construction in the reviewed snapshot used pen endpoint-derived bounds rather than the full covered normalized-bar envelope. Recheck current code and shared interval semantics with CR-001. |

No Finding is marked Fixed/Verified in this baseline. Update the living `REVIEW-INDEX.md` only after independently verifying current code and tests, following `REVIEW-PROTOCOL.md`.

## 5. Historical review records

The existing CR-000 record set is:

- `CR-000-initial-static-review.md`
- `CR-000-errata.md`
- `CR-000-recheck-2.md`
- `CR-000-recheck-3.md`
- `CR-000-recheck-4.md`

See `REVIEW-INDEX.md` for links and the current Finding ledger. These reports are immutable historical records and must not be overwritten.

The unified assessment above is the result of a three-pass static review of the same code snapshot. No project tests were run during that review, and no source-code changes were made by the reviewer. Do not infer runtime verification from the number of review passes.

## 6. Known unresolved definitions and cautions

- CR-002 mixed-state semantics: define how confirmed, unknown, and forming coarse levels combine before expanding the finding.
- CR-003 third-pen shortcut semantics: separately trace both code paths and establish the exact theoretical preconditions.
- CR-005 higher-center lifecycle: decide whether a center is active only over a bounded span or persists as historical posture.
- Canonical pen interval: explicitly settle normalized-index coverage and provenance representation, then ensure all consumers use compatible semantics.
- Candidate boundary/ownership after a failed first-three-pen qualification remains unresolved. Do not invent a start-index advancement rule.
- The repository's `chanview/recursive.py` / H2 prototype was not part of the prior CR-000 review. Its omission is not approval.

## 7. Required behavior in future conversations

Before reviewing, follow `REVIEW-PROTOCOL.md` and refresh the current repository state. If this baseline conflicts with a newer approved specification or explicit project decision, do not silently choose one: identify the conflict, cite both sources, and ask for or record a resolution. Never use this baseline to claim that the current implementation still has the historical defects without checking the current code.
