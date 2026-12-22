# What to check

Cover every area below. Start with the problems that would hurt most.

Look at results the company already has, such as code scanning, library alerts
and cloud security alerts. Confirm the serious ones and group the rest. Look up
known security holes and end-of-support dates on official public sites. Search
by product and version only. If you cannot go online, use what you know and mark
the issue “Likely”.

## Step 1 · Application code

Read the code itself. Use the version that is live. If you cannot tell, use the
latest main branch and say so once in the report.

Start where requests come in: web pages, APIs, webhooks, uploads, queues and
scheduled jobs. Follow each one to the data it reads or changes. Ask “What
stops the wrong person from doing this?” Then look for a shared control that
already stops it, such as a central permission check, before you report it.

| Area | Problems to look for |
| --- | --- |
| Customer data separation | A user can read or change another customer's records by changing an ID. Searches, exports, reports or jobs do not filter by customer. |
| Admin actions | Role changes, user management, refunds, settings or debug pages have no admin check on the server. |
| Sign-in and sessions | Weak password storage. Sessions, tokens or reset links that never expire. Default signing keys. No limit on sign-in attempts. |
| Untrusted input | User input goes straight into a database query, command, web page, template, file path or outgoing web request. An AI feature can read or do more than its user. |
| Files and uploads | No check on file type, size, name or owner. Stored files that anyone with the link can open. |
| Secrets and private data | Passwords, keys or tokens in the code or its history. Private data in logs, error messages, web addresses or the browser. |
| Integrations | Webhooks that do not check who sent them. Certificate checks turned off. Other websites allowed to act for a signed-in user. |
| Libraries and build | Libraries or runtimes with known security holes or no support. Outside code or build steps without a fixed version. Debug mode in production. Containers that run as root. Pipelines that expose secrets. |

To check a settings file that could hold secrets, list the names only:

```sh
sed -nE 's/^ *(export )?([A-Za-z0-9_.-]+|"[A-Za-z0-9_.-]+") *[=:][^=].*/\2/p' <file>
```

Never open a key file. A scanner that is already installed is fine if it only
reads files, hides secrets and sends nothing out.

## Step 2 · Deployed systems

Read the settings that are live now. Check production first, then every other
environment and region you can reach. A setup file shows the plan, not what is
running. If it is all you have, mark the area “Partly checked” and its issues
“Likely”.

| Area | Problems to look for |
| --- | --- |
| Admin access | Admins or staff without a second sign-in step. Keys on the main owner account. Old, shared or unused accounts and keys. Roles or connected apps with more access than they need. |
| Network exposure | Databases, admin pages or remote access open to the whole internet. |
| Data storage | Public files that should be private. Databases, disks or copies without encryption. Sharing outside the company. |
| Backups and recovery | Backups that fail, are missing, are kept too briefly or can be deleted with the original. No recent test restore. |
| Logging and alerts | Activity logs or threat detection turned off. Alerts that reach nobody. Logs kept too briefly. |
| Updates and support | Systems, databases or runtimes that are out of support or missing security updates. |
| Stored keys and passwords | Secrets kept in plain settings. Keys that never change. Too many people or services that can read them. |
| Release controls | One person can change live code without review. Pipelines with lasting admin keys or more access than they need. |

Give numbers where you can: “33 of 33 backup jobs failed” is better than
“backups fail”. Something public on purpose, such as website images, is fine.

| Platform | Where to look |
| --- | --- |
| AWS | IAM, security groups, S3 public access, RDS, disks, AWS Backup, CloudTrail, GuardDuty, Security Hub and alarm recipients. |
| Azure | Entra ID roles and sign-in rules, network security groups, storage accounts, SQL, backup vaults, Defender for Cloud and activity logs. |
| Google Cloud | IAM, service account keys, firewall rules, storage buckets, Cloud SQL, backups, audit logs and Security Command Center. |
| Microsoft 365 or Google Workspace | Admin roles, second sign-in step, outside sharing, mail forwarding and connected apps. |
| GitHub, GitLab, Bitbucket or Azure DevOps | Admins, branch rules, required reviews, pipeline permissions, secret names and security alerts. |
| Own servers and other hosts | Admin accounts, open services, update levels, disk encryption, backup results and monitoring. |

## Security tickets

If you can reach the issue tracker, look for open and recently closed security
tickets. Check each one against the code or the live setting. A closed ticket is
not proof of a fix.
