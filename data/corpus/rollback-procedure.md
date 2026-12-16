# Rollback procedure

Applies to: every service deployed through the pipelines.

## When to roll back
Roll back when a release causes elevated error rates, failed health checks, or a broken
critical user path, and a fix is not available within fifteen minutes.

## Steps
1. Announce the rollback in the on-call channel.
2. Roll back the deployment to the previous version:
   `kubectl rollout undo deployment/<name>`.
3. Confirm health checks pass and the error rate returns to normal.
4. Open an incident ticket with the failed version, the time, and the symptom.
5. Do not redeploy the failed version until a fix is merged and the pipeline passes.

## Database changes
If the release included a database migration, do not roll back the application without
checking that the previous version works with the migrated schema. Ask the service owner.
