# Find available access

Start with the request, trusted project context, approved inventory,
checkout and supplied exports. Match the company to likely repositories,
services and environments. A repository name or template alone never
selects a live account. Skip unrelated tenants and workspaces.

For each source, use the first suitable read-only route. Stop looking
once it gives enough evidence. Only use tools the host actually offers.

| Route | What to check |
| --- | --- |
| Existing plugins or connectors | Look for a scoped reader for the source, build service or cloud. Check which project and role it serves. |
| Signed-in command-line tools | Check for trusted tools such as Git, GitHub CLI, GitLab CLI, AWS CLI, Azure CLI, Google Cloud CLI or kubectl. Use only safe identity fields and the approved context. Never dump configuration or change profiles. |
| Chrome or Edge | Use the host's browser tool and the approved tenant's page. Avoid broad tab searches. Read only approved settings. Record filters and page limits. Skip sensitive screens, downloads, browser storage, history and cookies. |

An explicit request for a particular trusted checkout or supplied export
confirms those read-only inputs. For live systems verify the identity,
role, tenant, environment, read scope and limits. Recheck them after any
route or sign-in change. On a mismatch or uncertainty, stop that route
immediately. Keep unrelated identifiers out of notes. A sign-in alone
grants no scope.

- **Clear scope.** State what you found and proceed. Reuse existing approval.
- **Unclear scope.** Propose the targets and limits in one question.
  For example, “I found the product repo and two cloud environments.
  May I check the repo and read settings in test and production for this
  company?” Use [bounded defaults](evidence.md) unless narrowed.
- **Missing access.** Try another approved route. If sign-in is essential,
  ask the person to sign in to the named service or reconnect it. Use the
  host's handoff. Never collect login details or grant permissions.
  Recheck the target and resume after sign-in. Keep working on other areas.
- **Nothing accessible.** Ask for the smallest useful input, such as the
  project's name or a sanitised settings export. Do not invent an assessment.
