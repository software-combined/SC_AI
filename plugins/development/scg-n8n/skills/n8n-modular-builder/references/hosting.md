# Host and worker operations

Use the current operations and upgrade runbooks for the verified host.
Check the account, region, instance, service, role and permissions. For
managed AWS hosts, use the approved AWS Systems Manager procedure. Avoid
SSH, encoded scripts, environment dumps and commands carrying secrets.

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
