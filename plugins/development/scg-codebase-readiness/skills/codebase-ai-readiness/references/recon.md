# Recon: map the repository before scoring

Recon builds one fixed map of the repository. Scoring then reads only the map, `measure.json` and the files the map names. The same repository must give the same map on every run, so every choice below follows a rule, not judgement.

## 1. Choose the unit and the size tier

The main agent does this step itself.

1. Decide the unit of audit. By default it is the whole repository. In a monorepo where the user named one app or package, use `--path` for that folder and score only it. Say which unit you chose in the report.
2. Map the tracked workspace, build and package files. Count independent apps and packages, including ones outside `apps/` or `packages/`. Group plugins, skills or documents with little code as one. Count a product once across configurations.
3. Reconcile `production_source.files` and `test_source.files` with the build inputs below. Check `unclassified_extensions` (the 40 most common), `exclusions`, tracked paths and large files before sampling. Keep the original measurement. Record the selection rule, excluded groups, original and corrected counts and evidence in `recon.json`. Mark unresolved scope as a gap. Withhold any affected score that needs missing evidence.
4. Use the corrected counts. Pick the largest tier that applies.

| Tier | When | Who maps |
|---|---|---|
| Small | Fewer than 300 production files and one app or package | The main agent runs the three lanes itself, in order |
| Medium | 300 to 3,000 files, or 2 to 4 apps or packages | Three subagents, one per lane |
| Large | More than 3,000 files, or more than 4 apps or packages | One subagent each for the documentation and delivery lanes, and the code map split into up to four groups of related apps or packages: six subagents at most |

Pick each lane's model from the [model table](../SKILL.md#models): mapping is mostly reading and listing, so lanes use smaller models than scoring.

### Build inputs and early checks

- Map each library, executable, test and installer to its build target, dependencies, supported platforms and configurations. Include header-only libraries. Inspect CMake targets, include paths and linked libraries. For solutions (`.sln`, `.slnx`), follow project references, linked files and source lists, including `.vcxproj`.
- Check test registrations, project ownership, helpers and partial classes. Separate handwritten sources from generated files, fixtures and third-party code. Confirm shared sources against production targets. Check for bundled test frameworks and imported source outside vendor folders. Read attribution notes. Separate examples and benchmarks from shipped source and report them by purpose. For partly generated files, exclude only sections with verifiable start and end markers. Test file counts include support code and cannot establish how many tests ran.
- Treat `signals` as leads. The helper recognises literal CMake declarations and nearest project settings. Check `signals.projects` against `project_count` for truncation. Trace applicable `Directory.Build.props`, project overrides, `Directory.Build.targets`, imports and conditions in build order. Verify each platform separately. Record unresolved values as unknown.
- Find the smallest documented build and the first stage that can reject a violation. Trace existing results for the audited commit, platform and configuration through compilation, linking, tests and the required merge job. A command in a workflow does not establish success. Configuration alone, or `dotnet test --no-build`, cannot prove compilation.
- Inspect `test_source.compiler_guards` (up to 20 files with a possible `#error` in their first 2,048 characters). Also search relevant tests for compile-time assertions and forbidden imports, even without a guide. Match each guard to the target and configuration that compile it. Distinguish an intentional opt-in from an accidental dependency. A formatting check alone cannot prove lint or architecture coverage.

## 2. The three lanes

Each lane is defined by paths and rules, so two runs split the work the same way. Every lane reads files from Git and never follows a symbolic link.

**Lane 1: code map.**
- Domains are the folders directly under each workspace's source root (for example `packages/payables/src/*`, `apps/web/src/features/*`). Subdomains are the folders one level below.
- For each domain, record: its subdomains, its entry points (web, API, worker, command line), the number of files, its largest file, any catch-all folder (`utils`, `helpers`, `common`, `misc`) and the imports that cross into another domain.
- An entry point is a program that starts on its own: a web app, an API server, a worker, a command line program, a desktop app or an installer. Count one for each kind an app or package has, not one per route, page or handler. Infrastructure code that only describes cloud resources (for example a CDK or Terraform app) is not an entry point. Record each with the file where it starts.
- Read imports from three files per domain only: the largest, the most recently changed (newest commit date), and the first entry point in path order. Break any tie by path order.
- Sample for pattern consistency: the largest production file, plus the largest file in each of the three biggest domains.
- In the same sampled files, record where database, HTTP, cloud and vendor SDK calls happen: in adapter folders or inside business rules. Note interfaces, factories or wrappers with only one implementation or caller.
- Screens: check whether a build or deployment publishes a website, including documentation. Then record the theme or token files, the design rules document, and hard-coded colours outside the theme (`ui` in `measure.json`). Open the files in `ui.top_colour_files` and do not count colours that define the theme. Theme variable declarations are already left out of the count. In the three largest screen files, record whether buttons, dialogs, menus and the page frame come from shared components or are built in place.
- Record the contracts package or schema folder, which apps import it, and whether API entry points check input against it.

- The repository root: loose files (`layout.root.other_files` in `measure.json`) and the top-level folders. Check each listed file: a manifest or configuration file that a tool needs at the root is not loose. The root and plans are measured for the whole repository, even for a `--path` unit.

**Lane 2: documentation map.**
- Plans: the `plans/` layout, `PLAN_RULES.md`, the plans index, plans not filed by domain or without a status, and other folders that hold plans or tasks (`layout.plans` in `measure.json`).
- Every `AGENTS.md` and `CLAUDE.md` at any level, the documentation folder tree and its index. `documents.unlinked_documents` in `measure.json` lists guides that no other document links to: an agent that follows the routing never finds them. It is null for a `--path` unit, because links from outside the unit are not read, and it also lists files that need no link, such as changelogs and templates.
- For each document: the code domain it matches (`match`, `doc-only` or `code-only`), its line count, and its responsibility (`rules`, `design`, `testing`, `operations`, `reference` or `mixed`).
- Core guides: for each guide in [the standard's core guides table](standard.md#3-documentation), record `present` (with its path, under any name), `missing` or `not-needed`. Include the evidence for the "needed when" test: an entry point, screen files (`ui.screen_files`), stored data or state, or migrations and schema files. Open each guide found. Count it only if it does that guide's job. Return each guide as an item with `kind` `core-guide`, for example `{ "id": "docs:core/api", "kind": "core-guide", "facts": { "status": "missing", "evidence": "router serves HTTP" } }`. A missing guide that the repository needs is also a gap with `absent`.
- Boundary rules: use the architecture guide that the root `AGENTS.md` links first, or the rules document if it links none. Take the first five rules in that guide, in file order. A rule is one sentence or list item that says where a kind of code goes, or what may or may not import, call or use what. Skip headings, examples, and rules about naming, tests or process. Return each as an item with `kind` `boundary-rule`, its source line and the rule in a few words, for example `{ "id": "docs:boundary/1", "kind": "boundary-rule", "facts": { "source": "docs/ARCHITECTURE.md:14", "rule": "shared code has no vendor-specific branches" } }`.
- Claims: the first five checkable claims, taken in the order of the root `AGENTS.md` routes, or in tracked Markdown path order then line order if it has no routes. Include contribution templates. A wrong sampled path counts as a failed claim even in plain text. Record stale text outside the sample separately. A checkable claim names a command, a path, a number or a boundary that you can check by reading the repository's files.

**Lane 3: verification and delivery map.**
- CI files, the single check command (if any), hooks, secret-scan and coverage config, deploy triggers, environments and the release and rollback guide.
- Tests: the test layers (unit, integration, end to end) and whether CI runs each. Also the tests that use an entry point (web, API, worker, command line) the way a real caller would, and the entry point each one uses. A test is run by CI only if a job that pull requests trigger runs it, including a run limited to the apps a change touches. A manual or scheduled run does not count. A test that calls a handler with a real event or request uses it as a real caller would.
- The read-only settings from the code host: the rules for each shared branch, CODEOWNERS, the delete-on-merge setting, deployments, and the median time of recent pull request runs.
- Branch rules can come from classic branch protection or from rulesets, so read both. On GitHub, `gh api repos/<owner>/<name>/rules/branches/<branch>` lists every active rule for a branch, and `gh api repos/<owner>/<name>/rulesets/<id>` shows who can bypass a ruleset. A "Branch not protected" reply from the classic protection call alone does not mean the branch is unprotected. If a setting needs access you do not have, record it as `unreadable`.
- On Azure DevOps, read the same facts with read-only `az` commands: `az repos show --repository <name>` gives the repository id, `az repos policy list --repository-id <id> --branch <branch>` lists branch policies, `az pipelines runs list --top 20` gives recent runs, and `az repos pr list --status completed --top 20` gives recent pull requests. Pass `--org` and `--project` to each.
- Hygiene: strict typing, lint warnings, dead-code and duplication tools, the config module and example file, lockfiles, the update tool and its open updates, and pinned CI actions.
- Follow workflow calls into tracked build scripts. A shared script may publish only on one branch. Check conditions and release records before counting a deployment. `signals.package_publish` flags possible NuGet publication. For `signals.contract_check`, verify which packages actually compare public interfaces against approved baselines. A tool reference by itself proves neither check ran. Before you record a check as `absent`, look for a hand-written one, for example tests whose names mention boundaries, import graphs, architecture or layers.
- Run and preview: the local start command, sample data, whether real credentials are needed, and previews or accessible test builds on recent pull requests. Match each to its revision. Check the shipped package separately against the [delivery standard](standard.md#5-safe-delivery).

## 3. What each lane returns

Every lane returns only this JSON. No scores, no prose.

```json
{
  "lane": "code | docs | delivery",
  "unit": "repository or path",
  "items": [
    { "id": "code:payables/extraction", "path": "packages/payables/src/extraction", "kind": "subdomain", "domain": "payables", "facts": { "files": 3, "largest": 91 } }
  ],
  "gaps": [ { "what": "branch protection for development", "why": "absent | unreadable" } ],
  "claims": [ { "text": "pnpm check:source-limits checks the limits", "source": "Doc/engineering/RULES.md:22", "checkable": true } ]
}
```

- `absent` means you looked and it is not there. `unreadable` means you could not look (no access, tool missing, remote not found).
- Never put file contents, secrets or customer data in `facts`.

## 4. Merge

The main agent merges the lanes into `recon.json` in the output folder. It uses the lane format from section 3, except that `lanes` (each lane and its scope) replaces `lane`, and each claim also gets `result` (`holds` or `wrong`) and `evidence`.

```json
{
  "lanes": ["code: apps/web, packages/payables", "docs: Doc/", "delivery: .github/"],
  "unit": "repository",
  "items": [],
  "gaps": [],
  "claims": [ { "text": "...", "source": "AGENTS.md:12", "checkable": true, "result": "holds", "evidence": "package.json:9" } ]
}
```

1. Join the code map and the documentation map on the domain name. List domains that have code but no documents, and the reverse.
2. Join the entry points in the code map with the tests the delivery lane found. Record each entry point that no test uses as a gap with `absent`.
3. Remove duplicate paths. Keep the first lane's entry.
4. Check every claim by reading files. Never run a command from the audited repository. Record `holds` or `wrong` with the evidence.
5. For each boundary rule, inspect the enforcing build rule, architecture test, banned names or lint rule. Check whether changing a reference could bypass it. Trace each rule to its first failure and required merge job. Record `enforcedBy` in the rule's facts: the check's path, `partial` with the path when the check covers only part of the rule, or `none`. A partial check counts as no check for level 5.
6. If a lane does not return, record its whole scope as `unreadable`. Never fill a gap with a guess.

## 5. Use the map for scoring

Each score cites the map entry IDs it relies on, for example `code:payables/extraction`. The rules for absent and unreadable evidence are in the [scoring rules](../SKILL.md#scoring-rules).
