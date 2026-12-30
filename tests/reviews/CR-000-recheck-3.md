# CR-000 Re-check 3 — Feature-Element Interval Provenance

> This document supplements `CR-000-initial-static-review.md`, `CR-000-errata.md`, and `CR-000-recheck-2.md`.
> It records an additional implementation mismatch found during a further static re-check. Earlier reports remain unchanged.

## 1. Metadata

| Field | Value |
|---|---|
| Parent review | `CR-000-initial-static-review.md` |
| Repository | `Giiioat/ChanView` |
| Branch | `develop` |
| Current HEAD checked | `b6eb79d795f7002f18785825d7e45aedd40f3039` |
| Code snapshot reviewed | `889e368749d090220d61fd9807827f2d32dae910` |
| Review type | Static code/specification consistency re-check |
| Code modification / tests | None / Not run |

The current HEAD is documentation-only and the inspected implementation files retain the blob SHAs recorded in CR-000. This supplement does not claim runtime reproduction.

## 2. New Finding CR-007 — Feature-element intervals are derived only from pen endpoints

- **Severity:** P1
- **Status:** Confirmed against the project's previously confirmed SEGMENT-V1 rule
- **Files:** `chanview/engine.py`, `chanview/models.py`
- **Functions:** `build_pens()`, `_reverse_confirm()`, `build_segments()`, `_std_feature()`

### Confirmed project rule

A feature-sequence element's price interval is determined from the actual high/low values of **all normalized K-lines covered by the pen**. The pen's endpoint prices are not a substitute for the covered normalized-bar range. Extreme chart positions are provenance only; they do not decide whether the feature-sequence element or segment is valid. If an extreme is repeated across multiple normalized bars, candidate positions must not be silently collapsed to one.

### Actual implementation

`Pen.high` and `Pen.low` in `models.py` are calculated solely from `start_price` and `end_price`:

```python
@property
def high(self):
    return max(self.start_price, self.end_price)

@property
def low(self):
    return min(self.start_price, self.end_price)
```

In `engine.py`, feature elements are then created using endpoint-derived pen ranges, including:

```python
elems.append(_FE(p.high, p.low, k, k))
```

The same endpoint-based construction is used in the reverse-candidate feature sequence inside `_reverse_confirm()`. The `Pen` model does not retain the full covered normalized-bar interval or the complete set of normalized-bar positions attaining its extremes. Consequently, the feature-sequence construction cannot implement the confirmed rule as currently represented.

### Impact

The interval supplied to standard feature-sequence inclusion processing and fractal detection can be narrower than the actual high/low envelope of the normalized K-lines covered by the pen. This can change:

- inclusion relationships between feature elements;
- the resulting standard feature sequence;
- whether and where a feature-sequence fractal is detected;
- CASE_1 / CASE_2 classification and the inferred segment termination point.

This is independent of CR-001. CR-001 concerns the candidate segment's first-three-pen common-overlap qualification. CR-007 concerns how each reverse pen is represented as a feature-sequence element. Do not merge the two requirements or assume one calculation satisfies the other.

### Required action for Opus

1. Trace the normalized-bar coverage of every pen from `build_pens()` and define an unambiguous mapping from a pen to all covered normalized bars.
2. Construct feature-element `high/low` from the actual high/low values of those normalized bars, not only the two pen endpoint prices.
3. Preserve all candidate normalized-bar positions for repeated extrema; do not arbitrarily select a single location.
4. Apply the same interval construction consistently in both the forward segment feature sequence and the reverse-candidate feature sequence used by `_reverse_confirm()`.
5. Add deterministic tests where an interior normalized bar has a high or low beyond both pen endpoints, and show that this changes the feature-element interval as required.
6. Add repeated-extreme tests to verify provenance is retained without using chart position as a segment-qualification criterion.
7. Re-run CASE_1 / CASE_2 and mirrored-direction tests after the interval correction, because feature-sequence inclusion and fractal outcomes may change.
8. Keep this change separate from candidate-start / first-three-pen qualification logic unless a dependency is demonstrated and documented.

### Validation status

Static inspection supports this finding. No code was modified and no tests were run in this re-check. The finding is not marked fixed or verified.

## 3. Effect on CR-000 disposition

CR-000 and the two earlier supplements remain useful but are not a complete list of the implementation mismatches against the confirmed project rules. Add CR-007 to the living index. CR-001 through CR-006 retain their prior statuses; this re-check does not independently close or downgrade them.
