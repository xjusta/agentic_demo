# Terraform plan failures

Applies to: infra-terraform and any pipeline with a `terraform-plan` stage.

## Symptoms
The `terraform-plan` stage fails with `Error acquiring the state lock`, `Error: Provider
configuration not present`, or a plan that proposes unexpected destroys.

## State lock error
Another run holds the lock, or a previous run crashed and left it behind.
1. Check whether another pipeline run is active. If so, wait for it to finish.
2. If no run is active and the lock is older than one hour, release it with
   `terraform force-unlock <LOCK_ID>`. The lock ID is printed in the error.
3. Never force-unlock while an apply may still be running; that can corrupt state.

## Unexpected destroys in the plan
Do not apply. Compare the plan with the last successful one. Usual causes are a renamed
resource without a `moved` block, or a provider upgrade that changed defaults. Stop and ask
the infrastructure owner for review.

## Fix
Resolve the cause, then rerun the pipeline from the `terraform-plan` stage.
