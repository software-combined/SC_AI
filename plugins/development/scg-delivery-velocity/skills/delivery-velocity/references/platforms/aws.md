# AWS: CodePipeline, CodeDeploy, ECS and Lambda

Checked on 2026-11-28: command names and flags against AWS CLI 2.38.5. Pass `--profile` and `--region` on every command when the session has more than one.

## Route

`aws sts get-caller-identity --query Arn` shows the sign-in. It also shows the account number: never copy that number into an output. Then make one small read, such as `aws codepipeline list-pipelines --query 'pipelines[].name'`.

Teams often keep production in its own account. One sign-in may see only the test account. Ask the user which profile reaches production, and record an account you cannot read as `unreadable`.

Use only `list`, `get`, `describe`, `batch-get` and `lookup` commands.

## Delivery

Use the first source that the team's deployments pass through. Do not count the same deployment from two sources.

| Source | Read |
|---|---|
| CodePipeline | `aws codepipeline list-pipeline-executions --pipeline-name '<name>' --max-items 500`: each has `status`, `startTime`, `lastUpdateTime`, `trigger` and `sourceRevisions`. For the stage that deploys: `aws codepipeline list-action-executions --pipeline-name '<name>' --filter pipelineExecutionId=<id>`. |
| CodeDeploy | `aws deploy list-deployments --application-name '<app>' --deployment-group-name '<group>' --include-only-statuses Succeeded --create-time-range start=<start>,end=<end>`, then `aws deploy batch-get-deployments --deployment-ids <ids>` for `completeTime`, `creator` and the revision. |
| ECS services | `aws ecs list-service-deployments --cluster '<cluster>' --service '<service>' --created-at after=<start>,before=<end>`, then `aws ecs describe-service-deployments` for the status and times. |
| Lambda | `aws lambda list-versions-by-function --function-name '<name>'`: each published version has `LastModified`. `aws lambda list-aliases` shows which version an alias such as `prod` points to. |
| Anything else | CloudTrail keeps 90 days of management events: `aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventName,AttributeValue=<event> --start-time <start> --end-time <end>`, for example the event `UpdateService` for ECS. Each event names who made the call. |

- An older CLI may lack `list-service-deployments`. Check with `aws ecs help`.
- A history can be shorter than the window: CloudTrail's event lookup covers 90 days, and CodePipeline keeps executions for a limited time. If the source does not reach the start of the window, set `coveredFrom` in `delivery.json` to its first day. `merge.py` then shows the earlier weeks as not checked, not as zero.
- Production is `Verified` when the user names the account, pipeline stage or deployment group. A name such as `prod` on a stage, group, cluster or alias is `Inferred`.
- A pipeline execution that deploys to a test stage and then a production stage gives one record for each stage that succeeded.
- The trigger is in the execution's `trigger`: `StartPipelineExecution` is a person, and a source change or a schedule is automatic. A manual approval action marks a manual gate, and its summary names the approver.
- CodeDeploy's `creator` names a kind of starter, such as `user`, `autoscaling` or `codeDeployRollback`. It is not a person's name, so never copy it into `by`. Use it for the trigger only: `user` is manual. Find the person from the pipeline execution or from CloudTrail.
- A CodeDeploy deployment with a rollback, or one created by a rollback, marks a failed production deployment.

## Work tracking and code

AWS owns neither for most teams. For a repository in CodeCommit, clone it with the user's own Git sign-in and use `code_stats.py`.
