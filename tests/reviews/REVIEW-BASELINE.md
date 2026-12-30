# ChanView Review Baseline

> This baseline records confirmed project decisions, precedence, and the historical CR-000 assessment. It is not a replacement for the normative specification or original Chan theory texts. Revalidate all historical findings against current code before treating them as current defects.

## 1. Repository and snapshot identity

- Repository: `Giiioat/ChanView`
- Working branch: `develop`
- CR-000 code-under-review snapshot: `889e368749d090220d61fd9807827f2d32dae910`
- Consolidated review report: [CR-000 consolidated review](CR-000-consolidated-review.md)
- The code snapshot and review-documentation HEAD are different identities. Resolve the current `develop` HEAD before every review; never infer it from this baseline.
- The subsequent review-documentation commits observed through `732cdddb60fcfc47ad75b16aca2225ef3ab37ec9` did not constitute a new Opus source-code submission. Recheck commit contents on every later review.

## 2. Normative sources and precedence

Use sources in this order, while preserving the distinction between theory and project decisions:

1. Applicable normative repository specification (currently `specs/chan108-v1.md`).
2. Explicitly confirmed later project decisions recorded in the specification, this baseline, or a dated user-decision record such as `CR-000-response.md`.
3. Original Chan theory course passages, after reopening and checking the cited source material.
4. Engineering assumptions, which remain provisional until explicitly approved.

A later explicit project decision may resolve an implementation ambiguity. Do not present a project decision as a verbatim statement from the original text. If this baseline conflicts with a newer approved specification or explicit user decision, the newer approved decision governs; update this baseline and record the evidence delta rather than preserving stale wording.

Relevant original-text references previously discussed:
- Lesson 65: segment minimum structure, first-three-pen overlap, and segment break conditions.
- Lesson 67: feature sequence, inclusion processing, gaps, and CASE_1 / CASE_2 termination definitions.
- Lesson 71: turning-point handling, including the first reverse pen as an intermediate region in the described special case.
- Lessons 77–78: segment break confirmation, provisional A/B/C naming, and CASE_2 qualifications.
- Lesson 81: comparison conditions in examples 5 and 7.

Reopen source material and the applicable specification when a disputed interpretation is material. This summary is not a substitute for source verification.

## 3. Confirmed SEGMENT-V1 project decisions

### 3.1 First-three-pen qualification and candidate advancement

- The first three pens of a candidate segment must have a common overlap interval of positive length.
- Define `common_low = max(p.low for p in first_three)` and `common_high = min(p.high for p in first_three)`.
- Qualification requires `common_low < common_high`. Boundary contact (`common_low == common_high`) is not sufficient.
- If the first three pens fail this qualification, that candidate segment is not eligible to be established, even if a stable corresponding fractal appears in its subsequent feature sequence.
- Failure of a candidate's qualification does not by itself prove that the old segment terminates or continues.
- **Candidate advancement is explicitly decided:** when a candidate fails the first-three-pen qualification, advance to the next same-direction candidate at `start + 2`; the skipped intervening pen is not itself promoted to a segment candidate. This is the approved same-direction/parity candidate rule recorded in `specs/chan108-v1.md` §5 and `CR-000-response.md` (2026-12-30). It is not an unapproved arbitrary sliding-window heuristic.
- A counterexample using the intervening opposite-direction pen as a candidate does not refute this project rule unless a separately approved rule changes candidate ownership/eligibility.
- This advancement rule is a confirmed project/engineering decision for SEGMENT-V1; do not claim it is a verbatim theorem from the original course text.

### 3.2 Canonical pen interval, diagnostic envelope, and provenance

- `Pen.high/low` remain endpoint-based: the extrema of the two fractal endpoint prices. This is the approved CR-007 project decision, recorded in `specs/chan108-v1.md` §4 and `CR-000-response.md`.
- The envelope over all normalized bars covered by the pen is stored separately as diagnostic information only. It must not feed feature-element construction, segment qualification/extrema, centers, or rendering semantics that use the endpoint interval.
- Extreme normalized-bar positions are provenance only; they do not determine whether a segment is established.
- If the same diagnostic extreme value occurs on multiple normalized bars, preserve all candidate provenance positions. This provenance requirement does not change endpoint-based structural values.
- Keep structural interval values, diagnostic envelope values, and provenance locations as distinct concepts. Audit all consumers before changing shared data models.
- The current reviewed `Pen` shape stores envelope values but does not, by itself, prove that all matching normalized-bar positions are retained. Treat complete repeated-extreme provenance preservation as an implementation requirement to verify separately; do not conflate it with the endpoint/envelope interval ruling.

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
| CR-001 | P0 | Confirmed / Open at CR-000 snapshot | First-three-pen positive-length common-overlap qualification was absent in the reviewed snapshot. Later code added the gate and the approved same-direction `start + 2` advancement; see the subsequent correction record. |
| CR-002 | P1 | Confirmed, narrowly scoped / Open at CR-000 snapshot | All-coarse-unknown/all-forming states can remain formal in the reviewed path. Mixed-state semantics remain an explicit engineering contract; do not generalize beyond evidence. |
| CR-003 | P1 | Needs Verification | Two third-pen shortcut paths were identified. Trace each independently; presence alone does not prove a theory violation. |
| CR-004 | P2 | Confirmed / Open at CR-000 snapshot | `Bar.__post_init__` contained an ineffective open-price validation expression. Later code removed the no-op and centralized OHLC interval consistency in `clean_bars()`; runtime verification remains separate. |
| CR-005 | P1 | Suspected / Open at CR-000 snapshot | Higher-center lifecycle semantics were later decided as latest-known posture. Independently verify implementation and tests before marking verified. |
| CR-006 | P1 | Coverage Gap / Open | Targeted tests are needed for qualification, transition separation, MIDDLE_PEN, mirrored CASE_1/CASE_2, pending-prefix behavior, and provenance preservation. Coverage gap alone does not prove a defect. |
| CR-007 | P1 | Re-scoped by explicit project ruling | Endpoint-based `Pen.high/low` is intentional; envelope is diagnostic only. Do not retain the old full-envelope-as-canonical conclusion. Verify diagnostic population and provenance separately. |

No finding is marked Fixed/Verified by this historical ledger. Only independent verification under `REVIEW-PROTOCOL.md` can justify that transition.

## 5. Unresolved definitions and cautions

- CR-002 mixed-state semantics: the approved narrow contract is that all coarse levels being `unknown/forming` cannot be formal; in mixed sets, confirmed non-contradicting levels participate while `unknown/forming` are neutral. This is an engineering contract, not an original-text theorem.
- CR-003 third-pen shortcut semantics: separately trace both code paths and establish exact theoretical preconditions.
- CR-006 coverage: add deterministic transition, MIDDLE_PEN, mirrored CASE_1/CASE_2, pending-prefix, and repeated-extreme provenance tests.
- Repeated-extreme provenance: confirm whether all normalized-bar indices attaining the diagnostic envelope extrema are represented and preserved. The endpoint interval decision does not waive this requirement.
- `chanview/recursive.py` / H2 prototype was not deeply reviewed in CR-000. Its omission is not approval.

## 6. Required behavior

Before reviewing, follow `REVIEW-PROTOCOL.md` and refresh repository state. Keep code-under-review SHA distinct from review-artifact HEAD SHA. If this baseline conflicts with a newer approved specification or explicit project decision, identify both sources, apply the precedence in §2, and update the living baseline with an explicit evidence delta. Never use this baseline to claim historical defects remain in current implementation without checking current code.
