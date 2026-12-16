# Deployment failures

Applies to: deploy-web and any pipeline with a `deploy` stage.

## Symptoms
The `deploy` stage fails, often with `ImagePullBackOff`, `CrashLoopBackOff`, or a rollout that
times out with `deployment exceeded its progress deadline`.

## Diagnosis
1. `kubectl rollout status deployment/<name>` shows whether the rollout is stuck.
2. `kubectl describe pod <pod>` shows pull errors and failed probes in the Events section.
3. `ImagePullBackOff`: the image tag does not exist in the registry, or the pull secret
   expired. Confirm the tag was pushed by the build stage.
4. `CrashLoopBackOff`: read `kubectl logs <pod> --previous`. Usual causes are a missing
   environment variable or config map, or a failing readiness probe.

## Rollback
If production is affected, roll back first and investigate second:
`kubectl rollout undo deployment/<name>`. Confirm the previous version serves traffic, then
notify the on-call channel.

## Fix
Correct the manifest or config, then rerun only the `deploy` stage.
