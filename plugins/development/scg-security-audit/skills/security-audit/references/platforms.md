# Work with the team's platforms

## Identify the parts before choosing tools

Start inside the confirmed project. Use supplied inventories, pinned file
names and safe sections of manifests, build definitions and deployment
records. Never print remote URLs, environment files or variable values.
Use the host's existing approved connection for each source. Do not require
a specific vendor, command line, login or repository layout.

Keep one row per component and environment in the private scope notes.
Include the repository and revision, runtime, build system, release
identity, hosting boundary and evidence status. Use aliases. Separate
known facts from clues. A library for a cloud service can be present even
when the application runs elsewhere. A single product can span several
repositories, identity providers, clouds and on-premises installations.

## Source and release controls

Read only relevant, approved settings. For each release path compare the
rules that actually apply to its branch or tag with a redacted record of
a recent release. Check who can change, approve and deploy, which checks
must pass and who has exceptions. A checkout alone cannot prove host rules.

| Platform | Useful evidence |
| --- | --- |
| GitHub | Rulesets and branch protection, required reviews and checks, Actions permissions, environments and deployment approvals. |
| Bitbucket Cloud or Data Center | Project and repository permissions, branch restrictions, merge checks, and the actual build and deployment service. Check Pipelines only where used. |
| GitLab | Group and project settings, protected branches and tags, merge approvals, runner scope and protected environments. |
| Azure DevOps | Azure Repos branch policies, build validation, pipeline identities, service connections and environment approvals. |
| Other or self-hosted | Equivalent server access policy, release approval, build agent scope and artifact provenance. Record the edition and edition-specific limits. |

For distributed builds, trace the approved revision through the builder
and artifact digest to each environment. A missing link is a deployment
gap. Never assume the source host also runs the pipeline.

## Follow the technology in use

- For each deployable unit, identify its runtime and dependency manifests.
  Examples include .NET project files, Java or Kotlin builds, JavaScript
  lock files, Python project metadata, Go modules and PHP Composer files.
  Use pinned versions and existing support or advisory evidence. Skip
  package installation and build commands.
- For web, API and mobile clients, compare client checks with server
  permissions. Include background jobs, webhooks and queues where used.
  For desktop or packaged products include signing and update trust.
  Separate vendor controls from customer-managed deployment settings.
- Treat Terraform, Bicep, CloudFormation, Helm and equivalent declarations
  as intended settings. Compare against approved deployed metadata.
  Skip state files, parameter values, secret resources and build logs.

## Hosting and data controls

Apply [Phase 2](posture.md) to each authorised boundary independently.
Record inherited policy, local settings, exceptions and effective access.
Keep global and regional coverage separate. Use only the relevant rows.

| Platform | Boundary and evidence to compare |
| --- | --- |
| AWS | Organisation, account and region. Compare group policy and IAM roles with resource policies, S3 Block Public Access settings, encryption, audit delivery and backup coverage. |
| Microsoft Azure | Tenant, management group, subscription and resource group. Compare Entra roles, managed identities, role assignments and Azure Policy exceptions with storage account and Blob container access, network restrictions, diagnostics and recovery records. |
| Google Cloud (GCP) | Organisation, folder, project and location. Compare inherited policies, IAM grants and service accounts with Cloud Storage public access prevention, bucket access rules, audit coverage and recovery records. |
| Kubernetes, hosted platforms and edge services | Organisation, cluster, namespace or site. Compare workload identity, access roles, network policy, release settings, audit records and the provider's share of recovery responsibility. |
| Private data centre, virtual machines or customer sites | Directory, host group and network zone. Compare admin groups, service accounts, segmentation, patch inventory, monitoring and restore evidence. Separate customer-managed gaps. |

Storage checks cover settings only across all platforms. Never read files,
list object names, fetch log bodies or request secret values. Use an existing
redacted discovery summary for content coverage and state its limits.

## When access differs

For example, a Bitbucket repository may build a service in Azure Pipelines
and deploy to both Azure and Google Cloud. If only the repository and an
Azure settings export are approved, review those now. Mark pipeline rules,
the deployed revision and Google Cloud coverage separately as unknown.
Request only the smallest missing evidence if it changes a decision.
Never infer the state of one environment from another.
