# Unit test failures in CI

Applies to: build-api, any pipeline with a `unit-tests` stage.

## Symptoms
The `unit-tests` stage exits non-zero. The log ends with `FAILED` lines or a test runner
summary such as `3 failed, 120 passed`.

## Diagnosis
1. Open the failed stage log and find the first failing test, not the last. Later failures are
   often a cascade from the first.
2. Check whether the same test failed on the previous run. If it passed on rerun with no code
   change, it is a flaky test (see "Flaky tests" below).
3. Check recent changes to the dependency lockfile. An unpinned transitive dependency that
   changed version is a common cause of sudden failures on an unchanged commit.

## Flaky tests
Rerun the stage once. If it passes, open a ticket labelled `flaky-test` with the test name and
do not block the release. If it fails twice, treat it as a real failure.

## Fix
Fix the test or the code. Never skip a failing test without a ticket. Rerun the pipeline from
the `unit-tests` stage only, not from the beginning.
