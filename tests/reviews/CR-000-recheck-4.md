# CR-000 Re-check 4 — CR-007 Scope and CR-001 Dependency Correction

> This supplement follows CR-000 and re-checks 1–3. It does not overwrite earlier records.
> It narrows an over-broad statement in CR-007 and makes an implementation dependency explicit.

## 1. Metadata

| Field | Value |
|---|---|
| Parent review | CR-000 |
| Repository / branch | Giiioat/ChanView / develop |
| Current HEAD checked | `68ab939c905ddc77f11840972a789b7af540c30c` |
| Reviewed code snapshot | `889e368749d090220d61fd9807827f2d32dae910` |
| Review type | Static consistency re-check |
| Code modification / tests | None / Not run |

The source implementation blob SHAs remain those recorded in CR-000. The current HEAD includes documentation-only review records.

## 2. Correction to CR-007 — Do not treat it as wholly independent of CR-001

CR-007 correctly identifies that `Pen.high` / `Pen.low` are endpoint-derived in `models.py`, while the confirmed SEGMENT-V1 rule requires the feature-element interval to reflect the actual high/low envelope of the normalized bars covered by the pen.

However, CR-007's statement that this is independent of CR-001 is too strong.

CR-001 proposes calculating the first-three-pen common overlap using `p.low` and `p.high`. Those properties are also endpoint-derived. Therefore, if the confirmed pen-interval rule applies to the intervals used for the first-three-pen qualification (which Opus must explicitly verify against the agreed rule definition), the same representation defect can affect both:
- feature-sequence element intervals (CR-007); and
- the first-three-pen common-overlap qualification (CR-001).

**Required correction:** keep CR-001 and CR-007 as separate Findings because they concern different structural decisions, but require Opus to audit their shared interval source and avoid implementing two inconsistent definitions of a pen's price interval.

## 3. Required implementation clarification

The existing `Pen` stores `start_norm_idx` and `end_norm_idx`, but its `high` and `low` properties only use `start_price` and `end_price`. A robust implementation should explicitly define:

1. Whether the normalized-bar span is inclusive of both endpoint normalized indices.
2. How the actual normalized-bar high/low envelope is computed over that span.
3. How duplicate extrema at multiple normalized-bar indices are retained as provenance.
4. Whether the resulting interval is the single canonical pen interval used by both CR-001 qualification and CR-007 feature-element construction, or whether the two rules intentionally require distinct intervals. Any distinction must be justified from the confirmed rules, not invented for convenience.

Do not assume that changing `Pen.high/low` globally is automatically safe: inspect every consumer of those properties, including segment extrema, center construction, validation, and rendering. If a separate explicit interval is required, name and document it clearly.

## 4. Test coverage clarification

The existing `test_g1_irregular_segment_true_extremes` checks segment-level extrema against the extrema of the supplied `Pen.high/low` values. It does not establish that an individual pen interval includes interior normalized bars, because the test constructs `Pen` objects directly and supplies no corresponding normalized-bar sequence.

Required tests should connect actual normalized bars to pen construction and then assert:
- an interior normalized bar extends beyond both endpoint prices;
- the pen/feature-element interval reflects that interior extreme;
- repeated equal extrema preserve all normalized-bar provenance positions;
- first-three-pen qualification uses the intended interval definition;
- mirrored up/down cases behave consistently.

## 5. Disposition

- CR-001 remains Confirmed / Open, but its implementation guidance must not assume endpoint-derived `Pen.low/high` is the correct interval source.
- CR-007 remains Confirmed / Open, with the dependency correction above.
- No new Finding ID is created by this clarification.
- No source code was modified and no tests were run.
