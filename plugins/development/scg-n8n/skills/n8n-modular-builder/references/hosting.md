# Host and worker operations

Use the current operations and upgrade runbooks for the verified host.
Check the account, region, instance, service, role and permissions. For
managed AWS hosts, use only the approved AWS Systems Manager procedure.
Never use SSH, encoded scripts, environment dumps or commands carrying
secrets. Look for `Docs/aws-n8n-production.md` and its `run_n8n_ssm`
helper, and `Docs/aws-n8n-safe-update.md` for upgrades. Follow an explicit
handover if ownership moved. The server's `n8n` command belongs to the
host runbook. Keep shared infrastructure in its owning repository.

- Compare the first failure across workflows with recent deployments,
  readiness, worker health, queue depth, runner registration, load, memory,
  storage and redacted logs. A shared timeout suggests a capacity or
  connectivity issue. Check the evidence before recommending a restart.
- Distinguish queue workers, which execute workflows, from task runners,
  which run Code tasks. Check connectivity to the broker and the relevant
  database and queue services. Confirm the topology and versions on the
  host. The [external runner image](https://docs.n8n.io/hosting/configuration/task-runners/)
  must match the n8n image.
- For a restart, upgrade, scaling change or restore, apply the
  [approval and verification steps](release.md). Identify in-flight jobs,
  drain or pause requirements, loss and duplicate risks and the recovery
  point. Before an upgrade, verify a consistent backup, access to the
  necessary encryption material through its custodian, and a tested restore
  path. A previous image alone may leave an incompatible database.
- Use the runbook's exact operation. Verify the running revision,
  readiness, runner registration, queue progress and a normal downstream
  outcome. Check affected records before proposing any replay. A service
  restart grants no permission to retry failed jobs.

For a Compose service, starting an unchanged configuration can leave the
same container running. Compare its start time and identity with the
baseline. Check [readiness](https://docs.n8n.io/hosting/logging-monitoring/monitoring/)
at `/healthz/readiness` where enabled. A reachable process alone proves
neither database readiness nor Code execution. Check each relevant
runner's registration and capacity. Record the outcome in the runbook
where requested.

For a [queue deployment](https://docs.n8n.io/hosting/scaling/queue-mode/),
trace ingress, queue, worker and task runner separately. Check shared
database, broker, encryption configuration and binary storage access
without exposing values. A local file on one container may be inaccessible
to another. For a single process check persistent storage, proxy routing
and external webhook origin. Verify restored data in an isolated environment
with triggers and outbound effects contained. A live restore needs
separate approval.
