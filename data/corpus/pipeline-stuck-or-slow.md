# Pipeline stuck or running slowly

Applies to: any pipeline, including payments-release when status is `running` for too long.

## Symptoms
A run stays in `running` far beyond its normal duration (compare with the last successful
run), or sits in `queued` with no runner assigned.

## Diagnosis
1. Check runner availability. If all runners are busy, the run waits in the queue; add
   capacity or wait.
2. Look at the last log line. A stage that prints nothing for ten minutes is usually waiting on
   a network call, an interactive prompt, or an external approval.
3. Compare the duration of cached steps with a previous run. A cold dependency cache can make
   a build several times slower.

## Fix
Cancel and rerun if the stage is hung with no output. Do not cancel a stage that is
deploying to production without confirming with the release owner first.
