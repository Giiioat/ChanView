# ChanView 自动测试触发机制落地记录（CR-018）

- Record ID：CR-018
- 日期：2026-12-31
- Repository：`Giiioat/ChanView`
- Branch：`develop`
- Workflow change commit：`385671316d104dde46ab7d3fa91354b8e9e878d1`
- First automatic push run：`52987375115`
- Run URL：https://github.com/Giiioat/ChanView/actions/runs/52987375115
- Scope：CI/test infrastructure only
- Product source/spec changes：none

## 1. Objective

Remove the manual-only trigger limitation from the existing exact-SHA review test workflow, while preserving manual execution against any supplied full commit SHA.

## 2. Implemented workflow behavior

Updated `.github/workflows/chanview-review-tests.yml`:

1. `push` to `develop` automatically starts the workflow.
2. `pull_request` targeting `develop` automatically starts the workflow.
3. `workflow_dispatch` remains available and still requires a full commit SHA.
4. For automatic events, checkout and SHA verification use `github.sha`; for manual runs they use `inputs.commit`.
5. Both jobs retain `fetch-depth: 0` and independently verify `git rev-parse HEAD`.
6. The `test` job runs focused tests, the full pytest suite and uploads JUnit XML.
7. The `cr006-reproduce` job independently reproduces the pinned before/after impact.

No `chanview/` product implementation or `specs/` normative file was changed.

## 3. First automatic execution evidence

The workflow change commit itself triggered the workflow through the `push` event:

- Run ID: `52987375115`
- Event: `push`
- Branch: `develop`
- Run head SHA: `385671316d104dde46ab7d3fa91354b8e9e878d1`
- Status/conclusion: `completed / success`
- Runner Python: `3.11.18`
- pytest: `9.2.0`

Both jobs checked out and verified the exact run SHA.

### Test job

- Job ID: `164061103391`
- Focused command: `python -m pytest -q --junitxml=results-focused.xml tests/test_cr000.py tests/test_cr003.py`
- Result: **33 passed in 0.43s**
- Full command: `python -m pytest -q --junitxml=results-full.xml`
- Result: **67 passed in 2.02s**
- Artifact: `chanview-review-test-results`
- Artifact ID: `18337919419`
- Size: 2,662 bytes
- SHA-256: `3495977fc7619ab5f51cd81d5e31554579607b4c616251ffbac712b179498427`

### CR-006 reproduction job

- Job ID: `164061103675`
- Executed `python3 tests/reviews/assets/reproduce_cr006_impact.py`
- Both pinned CSV hashes matched.
- AFTER sample600/daily/30m matched saved after assets.
- BEFORE sample600/daily/30m matched saved before assets.
- Final output: **`RESULT: MATCH`**.

The run's job steps and logs were independently inspected by the Reviewer.

## 4. What is now automatic, and what is not

| Capability | Status |
|---|---|
| Automatic tests on push to develop | **Implemented and exercised** |
| Automatic tests on PR targeting develop | Implemented; actual PR event still needs an end-to-end observation |
| Manual exact-SHA test run | Preserved in workflow; existing workflow_dispatch path remains configured |
| Exact-SHA checkout and verification | Exercised on automatic push |
| Focused + full tests + CR-006 reproduction | Exercised successfully |
| JUnit artifact archival | Exercised successfully |
| Independent theory/code Review | **Still a separate Reviewer task; not automated by CI** |
| Merge blocking via required checks | **Not enabled**; branch protection was reported disabled at rollout |

## 5. Required repository-owner action

A repository administrator should enable branch protection or a ruleset for `develop` and require both checks from `ChanView Review Tests`:

- `test`
- `cr006-reproduce`

Until this setting is enabled, CI failures are visible but do not prevent direct pushes or merges. The Reviewer did not change branch-protection settings.

## 6. Review boundary

A green CI run proves only that the configured tests and reproduction script passed at the checked SHA. It does not prove Chan theory interpretation, close any Finding by itself, or replace the mandatory exact-SHA independent review, immutable CR report, and Finding lifecycle defined in `REVIEW-PROTOCOL.md`.

This record documents the workflow rollout and its first automatic execution. It is not a product-code review and creates no new product Finding.
