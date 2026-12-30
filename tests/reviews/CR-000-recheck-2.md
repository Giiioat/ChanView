# CR-000 Re-check 2 — Semantic Correction

> This document supplements CR-000 and CR-000-errata.md.
> It corrects an overstatement in the first errata. Neither earlier document is overwritten.

## 1. Metadata

| Field | Value |
|---|---|
| Parent review | `CR-000-initial-static-review.md` |
| Previous errata | `CR-000-errata.md` |
| Repository | `Giiioat/ChanView` |
| Branch | `develop` |
| Current HEAD checked | `a8d98923f7c420cf92179aeaafaa74b37238e6df` |
| Code snapshot reviewed | `889e368749d090220d61fd9807827f2d32dae910` |
| Review type | Static document/code consistency re-check |
| Code modification / tests | None / Not run |

The current HEAD is a documentation-only descendant of the reviewed code snapshot. The relevant source code remains unchanged.

## 2. Correction to the CR-002 clarification in the first errata

The first errata correctly identified that the implementation can return `formal=True` when all available coarser levels are `unknown` or `forming`. However, it went too far by treating every mixed case containing an `unknown/forming` state as necessarily invalid.

### What the code establishes

In `build_formal_linkage()`:

- `formal` starts as `bool(coarse)`;
- `unknown` executes `continue`;
- `forming` is not explicitly rejected;
- only a contradictory coarse state sets `formal=False` (with pan-divergence signals separately forced false).

Consequently, if at least one coarser level is available and all its returned states are `unknown/forming`, the current code can leave `formal=True`. That is inconsistent with the docstring statement “Unknown/forming does not link.”

### What is not established

The current docstring does not fully specify the mixed case where one coarser level has a confirmed, non-contradictory state and another is `unknown/forming`.

Two possible contracts are materially different:

1. **All-required-level contract:** every available/required coarser level must provide a usable confirmed state; any `unknown/forming` makes the result non-formal.
2. **Positive-evidence contract:** at least one usable confirmed coarser state is sufficient, unknown/forming levels are neutral, and no known level may contradict.

The existing phrase “every coarser level's knowable state does not contradict it” plus “Unknown/forming does not link” does not unambiguously select one contract.

### Corrected instruction for Opus

1. Keep CR-002 as a confirmed defect for the all-`unknown/forming` case.
2. Do not automatically reject every mixed case until the intended formal-linkage contract is explicitly decided.
3. Add separate tests for:
   - all coarse levels unknown;
   - all coarse levels forming;
   - one confirmed non-contradictory level plus one unknown;
   - one confirmed non-contradictory level plus one forming;
   - any contradictory confirmed level.
4. Document the chosen mixed-state contract and make code/tests agree with it.

The CR-002 status remains **Confirmed / P1**, but its confirmed scope is narrowed to the all-unknown/forming case. The mixed-state behavior is **Needs Specification**, not a confirmed defect.

## 3. CR-003 re-check status

The first errata's identification of two separate third-pen shortcut paths is supported by the code:

- a direct shortcut in `build_segments()` in the pen-break branch, using the current reverse pen and `pens[k+2]`;
- a shortcut in `_reverse_confirm()`, using `pens[turn_pen+1]` and `pens[turn_pen+3]`.

They are distinct code paths with different index anchors. The review should require separate tracing and tests; it should not treat one path's premises as automatically proving the other's correctness.

No new conclusion is made about whether either path violates the source rule. CR-003 remains **Needs Verification / P1**.

## 4. Remaining review status

| Finding | Current assessment |
|---|---|
| CR-001 | Confirmed: no first-three-pen positive common-overlap qualification is enforced in the inspected builder/validator. |
| CR-002 | Confirmed for all-unknown/all-forming coarse states; mixed-state contract needs specification. |
| CR-003 | Needs Verification: two distinct third-pen shortcut paths require separate analysis. |
| CR-004 | Confirmed: `or True` makes the Bar open-price condition a no-op. |
| CR-005 | Suspected: higher-center lifecycle semantics are not specified enough to classify the missing span check as a defect. |
| CR-006 | Coverage Gap: focused theorem-level segment state-machine tests are missing from the inspected test files. |

## 5. Validation boundary

This is a static re-check only. No source code was modified, and no tests or market-data replay were run. No finding is marked fixed or verified.
