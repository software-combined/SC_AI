# Find available access

Start with the request, trusted project context, approved inventory,
checkout and supplied exports. Match the company to its repositories,
services, environments and issue projects. A repository name or template alone never
selects a live account. Skip unrelated tenants and workspaces.

Check the code host, ticket project and each hosting environment
separately. Match the owner's message or invitation to the right account
and project. Check approved email, Slack and Teams records when available.
Record a reported grant separately from a successful read. Try the
command-line tool first. Use another approved route if needed.

| Route | What to check |
| --- | --- |
| Command-line tools | Check the signed-in identity and approved profile. For GitHub or GitLab, match the account and repository. For AWS, match the named profile, account, role and region. For Azure or Microsoft 365, match the organisation, subscription or site. Never print configuration or switch the default account. |
| Plugins or connectors | Check which identity, project and role the connection serves. A disconnected tool tells you nothing about the person's permissions. |
| Chrome or Edge | Use the host's browser tool and the approved tenant's page. Avoid broad tab searches. Read only approved settings and metadata. Record filters and page limits. Skip sensitive screens, downloads, browser storage, history and cookies. |

An explicit request for a particular trusted checkout or supplied export
confirms those read-only inputs. For live systems verify the identity,
role, tenant, environment, read scope and limits. Recheck them after any
route or sign-in change. On a mismatch or uncertainty, stop that route
immediately. Keep unrelated identifiers out of notes. A sign-in alone
grants no scope.

Before each read, match the target to the approved company and project.
On shared services, restrict the query to the approved boundary at the
source. Never list other companies' records to filter them afterwards.
If the tool cannot limit the read, try another authorised route or mark
that source Blocked. Keep separate scope notes for each company.

- **Clear scope.** State what you found and proceed. Reuse existing approval.
- **Unclear scope.** Propose the targets and limits in one question.
  For example, “I found the product repo and two cloud environments.
  May I check the repo and read settings in test and production for this
  company?” Continue the parts already agreed.
- **Missing access.** Try another approved route. If sign-in is essential,
  ask the person to sign in to the named service or reconnect it. Use the
  host's handoff. Never collect login details or grant permissions.
  Recheck the target and resume after sign-in. Keep working on other areas.
- **Nothing accessible.** Ask for the smallest useful input, such as the
  project's name or a sanitised settings export. Do not invent an assessment.

## Explain why a check stopped

Use a safe, relevant read of the named target to verify access. Record
what that read proves. Seeing a repository does not prove you can read
release approvals. Try other authorised routes before asking for help.

- **Not checked yet.** Keep working. Do not report missing access.
- **Sign-in needed.** Name the expired session, disconnected tool or
  wrong account. Use an available approved session or hand off sign-in.
- **Access refused.** Name the read the service refused after you verified
  the account and target. Request only that permission or a safe export.
- **No grant found.** Name the records you searched. Ask the owner to
  confirm the project or grant. Silence cannot prove a refusal.
- **Record missing.** Say which records opened and which item you could
  not find. Check another source. State what remains unknown.
- **Scope unclear.** Identify the specific permission or target that
  needs confirmation. A service error or missing item cannot prove that
  a control failed.

Group checks with the same cause. Never give “blocked by evidence” as
the explanation. For example, “We can read the release list. It does
not show who approved the May release. The release manager can share
the approval record. We can then match it to the build.”
