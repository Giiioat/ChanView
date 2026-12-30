# CR-000 Review Errata — Re-check Corrections

> This errata supplements `CR-000-initial-static-review.md`.
> The original report is preserved unchanged. These corrections are part of the same review record and must be read together with CR-000.

## 1. Metadata

| Field | Value |
|---|---|
| Parent review | `CR-000-initial-static-review.md` |
| Repository | `Giiioat/ChanView` |
| Branch checked | `develop` |
| Current HEAD at re-check | `00bbb69793baf7e3653acf6ca02b2fc69b74d6a7` |
| Reviewed code HEAD | `889e368749d090220d61fd9807827f2d32dae910` |
| Re-check type | Static re-check; no code modified; no tests executed |

The current `develop` HEAD is the documentation commit whose parent is the reviewed code HEAD. The relevant source-file blob SHAs remain identical to those recorded in CR-000.

## 2. Correction to CR-002 — Unknown and forming states are both not excluded

The original CR-002 title focuses on the coarse-level `forming` state. That description is incomplete.

In `build_formal_linkage()`:

- `formal` is initialized as `bool(coarse)`;
- an `unknown` state executes `continue` without setting `formal = False`;
- a `forming` state has no explicit rejection branch and, absent a contradiction, also leaves `formal` unchanged.

Therefore, **both `unknown` and `forming` coarse-level states can leave a fine-level signal marked `formal=True`** when at least one coarse level is present and no other state contradicts the signal.

This conflicts with the function docstring: “Unknown/forming does not link.”

Required clarification for Opus:

1. Treat CR-002 as covering both `unknown` and `forming`, not only `forming`.
2. Add independent tests for each state, including cases where all coarse levels are unknown/forming and where they are mixed with a non-contradictory confirmed state.
3. Ensure the final formal-linkage result follows the documented contract. Do not silently reinterpret unknown/forming as neutral evidence.

The finding remains **Confirmed / P1**. This erratum broadens and clarifies its scope; it does not create a new Finding ID.

## 3. Correction to CR-003 — There are two third-pen shortcut paths

The original CR-003 discusses the third-pen shortcut inside `_reverse_confirm()`. The re-check found a second, separate shortcut in `build_segments()` itself.

The direct path is inside the pen-break branch:

- after a pen break is detected and the candidate turn pen is selected;
- it checks `pens[k+2]` against the current reverse pen;
- if the price extension condition succeeds, it sets `confirmed_at` directly.

Only if this direct shortcut does not confirm does execution fall through to `_reverse_confirm()`.

Therefore, the audit requested by CR-003 must cover **both**:

1. the direct third-pen shortcut in `build_segments()`;
2. the third-pen shortcut inside `_reverse_confirm()`.

They must not be assumed to have identical premises merely because both are labelled as the lesson-71 rule. Trace their callers, pen indices, candidate ownership, and confirmation semantics separately.

In particular, verify how the project’s confirmed `MIDDLE_PEN` ownership rule and the first-three-pen positive-overlap qualification apply to each path. Do not assume the first reverse pen automatically belongs to the new segment.

CR-003 remains **Needs Verification / P1**. No conclusion is made here that either shortcut is necessarily wrong.

## 4. Scope clarification — H2 recursive prototype was not reviewed

The reviewed commit `889e3687` added `chanview/recursive.py` and the H2 prototype description in section 12 of `specs/chan108-v1.md`.

Neither `chanview/recursive.py` nor its H2 behavior was included in the CR-000 source snapshot or findings. The original report should therefore **not** be interpreted as a review or endorsement of the H2 recursive prototype.

A future dedicated review should cover, at minimum:

- trend-unit partitioning and segment ownership;
- same-direction link-unit merging;
- center construction from recursive units;
- confirmation-time propagation and tail exclusion;
- index/provenance semantics across recursive levels;
- the validity and limitations of the comparison against production multi-period analysis.

This is a scope clarification, not a claim that the H2 prototype contains a confirmed defect.

## 5. Re-check disposition of the other findings

| Finding | Re-check disposition |
|---|---|
| CR-001 | Main finding remains supported by the inspected implementation and project specification: the builder/validator do not enforce the first-three-pen positive common-overlap qualification. |
| CR-002 | Confirmed; scope corrected to include both `unknown` and `forming`. |
| CR-003 | Still unresolved; scope expanded to include both third-pen shortcut paths. |
| CR-004 | Confirmed; the `or True` expression makes the open-price check a no-op. |
| CR-005 | Remains Suspected; lifecycle semantics must be specified before classifying it as a defect. |
| CR-006 | Coverage-gap finding remains supported by the inspected complete test tree, which contains `tests/test_engine.py` and `tests/test_v2.py`. |

## 6. Validation boundary

This was a static re-check of the report against the GitHub source snapshot. No source code was changed, and no pytest or market-data replay was run. This errata does not mark any finding as fixed or verified.
