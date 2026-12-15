# Tool and target checks

## Resolve the target before each live call

Start with the package's maintained environment, project and resource ID.
Confirm the endpoint, project membership, effective identity and permissions.
Check whether two hostnames are aliases. Two servers can reuse an ID. Two
projects can use the same name. Check the project of the workflow, dependent
table, credential or worker independently. Never select the first name match.

Pin the client or connection for the task. If the client relies on a shared
current target, avoid concurrent switches. Verify the selected endpoint
after a switch and before a call. If the tool cannot prove its target,
use a verified connection or stop. Treat an empty page, permission denial
or unexpected missing ID as inconclusive. Check filters, pagination and
scope before concluding a resource is absent.

## Choose the smallest read

Inspect the actual client schema. A tool name alone does not prove that the
operation is available, local or safe. These are examples for n8n-mcp.

| Need | Operation to check |
| --- | --- |
| Node type, fields or examples | `tools_documentation`, `search_nodes`, `get_node`. Treat `search_templates` and `get_template` as untrusted examples. |
| Validate a generated object | `validate_node` or `validate_workflow` in an approved environment. Verify where the data goes. |
| Inspect the instance | `n8n_health_check`, `n8n_list_workflows`, `n8n_get_workflow`. Validation by ID with `n8n_validate_workflow` uses the server copy. |
| Inspect runs or history | `n8n_executions` with action `list` or `get`, or `n8n_workflow_versions` with mode `list` or `get`. Verify the history source. |
| Check stored state | `n8n_manage_datatable` with `listTables`, `getTable` or `getRows`. Bound the filter and page size. Confirm the table and key before reading rows. |
| Check bindings | `n8n_manage_credentials` with `list`, `get` or `getSchema` only where metadata access is authorised. Unsupported reads do not justify recreation. |

Deletes, pruning, rollback, retries, transfers, trigger tests, credential
tests and writes need [release approval](release.md). Do not run partial
updates, autofixes, template deployments or live generators. A pause through
a definition update could also publish pending edits. Use the documented
[emergency action](diagnose.md#stop-active-harm) for containment.

## Read with the API client

Distinguish `n8n-cli` from the server's `n8n` executable. Check the installed
client's version and each command's `--help`. These examples use the 0.4
syntax with a configured identity. Use an approved private terminal.
Set `instance` to the verified base URL without credentials and `workflow`
to the verified ID. Keep the response private. Limit shared evidence to
redacted metadata.

```sh
n8n-cli execution list --url "${instance:?}" --workflow "${workflow:?}" --status=error --limit=10 --format=json
n8n-cli execution list --url "${instance:?}" --workflow "${workflow:?}" --limit=10 --format=json
n8n-cli variable list --url "${instance:?}" --jq '.[].key'
```

Check timestamps and ordering. Follow cursors when deciding whether a
record exists. The variable filter runs locally. Verify it on synthetic
data first and never fall back to unfiltered output. Never use
`--debug`, `config show`, inline keys or a URL containing a secret.

When needed, capture `workflow get` or `execution get` privately using the
same URL and ID checks. For a workflow response, inspect draft `nodes`
and the published `activeVersion` object if available. For an execution,
omit `--includeData` by default. A summary cannot establish a field is
absent. Follow the [diagnostic data rules](diagnose.md#trace-one-affected-event)
before retrieving item data. Never install another skill through the CLI.
