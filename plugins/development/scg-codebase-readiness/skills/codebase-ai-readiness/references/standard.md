# The standard: an AI-optimised codebase

The goal: a person who is not an engineer can open the repository, ask an agent for a change, and ship it without worry. An engineer is comfortable to let them, because the repository itself stops a bad change.

That needs two things. The agent must find the right files fast, read little, and get a clear pass or fail on its change. And the path to production must be protected and automatic, so nobody needs special knowledge to release safely. This standard describes a repository built for that. It is abstracted from Software Combined repositories that work this way today.

Use the default limits unless a team documents why different thresholds suit the code and enforces them automatically.

**Proportionate, not strict.** The standard rewards structure where it earns its keep. Put an abstraction at a real boundary, such as an external service, storage or a framework, not around every function. A wrapper, factory or interface with one use and no test need is a cost, not a benefit. Level 5 means good practice that a team keeps up without effort, not perfection.

## 1. Structure

**Split by domain, then subdomain, then file.** Code lives under the business area that owns it, for example `packages/payables/src/extraction/`. A task in one area opens those files, not the whole repository.

**A clean root.** The repository root holds only entry files (README, `AGENTS.md`, `CLAUDE.md`, licence), configuration and build files, and top-level folders by purpose. Notes, design documents, scripts and old plans live in their own folders, not loose at the root.

**Clear service and layer boundaries.** Entry points (web, API, worker) do not import each other. Shared packages do not import apps. Pure domain rules do not import the database, HTTP or cloud code. A required check enforces each boundary. A compiler, linker or project rule can supply this check. If adding a forbidden dependency makes the build pass, look for a check that rejects the reference itself. Count partial protection once. Do not require a duplicate tool. Every boundary rule the architecture guide writes down has a check behind it, such as an architecture test or a list of names one project may not use. An agent can miss a written rule, but it cannot merge past a failing check. Old breaches may stay on a baseline, but new ones fail.

**Small files, one job each.**

| Lines in a handwritten source file | Meaning |
|---|---|
| Up to 250 | Fine |
| 251 to 400 | Review: can a part move out? |
| Over 400 | Split it. The check fails |

Check whether each sampled file has one purpose. A cohesive 450-line header can meet a justified and enforced 500-line limit. A waiver alone earns no credit. Flag unrelated responsibilities even below the limit. An old large file may stay on a baseline, but it cannot grow. A script in the repository checks the limits on every change.

## 2. Consistency

**Written rules.** One short rules document covers ownership, dependencies, naming, branches, tests and review. Each rule is one or two sentences.

**The code follows the rules.** Files in different domains have the same shape and naming. A new file can copy the pattern of its nearest neighbour.

**The machine enforces the rules.** One command (for example `pnpm check`) runs lint, type checks, the architecture test, the size check and the build. CI runs the same command, and it is a required check, so a failing change cannot merge. The runtime version is pinned in the repository (for example `.nvmrc`, `.python-version` or `global.json`), so the command behaves the same on every machine and in CI.

**Screens look and work the same everywhere.** One design rules document says how screens stay clear, consistent, aligned and simple for a person who is not technical, and `AGENTS.md` routes screen work to it. One theme holds the colours, spacing and type. Screens reuse shared components (buttons, dialogs, row menus, the page frame) instead of building their own, and a check stops hard-coded colours.

## 3. Documentation

**One entry file routes each task.** `AGENTS.md` at the repository root is short (about 40 lines or fewer). It holds a table: "if the task touches X, read Y". `CLAUDE.md` contains one line that loads `AGENTS.md`. The agent reads only what the task needs.

**Documents are structured like the code.** Guides sit in one documentation folder, grouped by domain and then subdomain, for example `Doc/payables/extraction/`. The folders use the same domain names as the code. Each document has one responsibility: rules, design, testing and operations are separate documents, not sections of one long guide. A short index lists every guide. Each Markdown document is 200 lines or fewer, and a longer guide is split by responsibility.

**The core guides exist where they apply.** Every repository needs the guides marked "Always" in the table below, at the top of its documentation folder. Other guides are needed only when the repository has the part they describe. The names below are defaults. A guide with the same job under another name counts. A guide for a part the repository does not have is a cost and earns no credit.

| Guide | What it covers | Needed when |
|---|---|---|
| `RULES.md` | Where code goes, naming, branches, tests and review | Always |
| `ARCHITECTURE.md` | The domains, their owners and the allowed dependency direction | Always |
| `PATTERNS.md` | The recurring patterns and where each is described | Always |
| `TESTING.md` | Which checks to run and where each test layer lives | Always |
| `API.md` | Naming, errors, paging, idempotency and versioning | The repository defines an interface for other programs: an HTTP endpoint, a proxy, a command line or a file format |
| `DESIGN.md` or `UI-UX.md` | How screens stay clear, consistent and simple | The repository has screens. A document about product decisions, not how screens look and behave, does not count |
| `DATA.md` | The data the repository keeps or exchanges, its shape, where it lives and how long it is kept | The repository stores files, records, events or state, or exchanges data with other systems |
| `DATABASE.md` | Schema ownership, migrations and how to change the schema safely | The repository owns a database or its migrations. A small database may be a section of `DATA.md` |

**Plans are filed like the code and show their status.** Plans sit under `plans/<domain>/<subdomain>/`, with the same domain names as the code. `plans/PLAN_RULES.md` gives one template with a status line (Proposed, In progress, Done or Dropped), and `plans/README.md` lists every plan with its status. A plan's status changes in the same pull request as the work, so anyone can see what is planned, under way or finished.

**Documents are accurate and say each thing once.** Every local link resolves. Commands, paths and limits in the documents match the repository. Each decision has one owning guide; other guides link to it and do not repeat it. Stale text is revised or deleted, not left beside the new text.

## 4. Verification

**CI is fast and scoped.** CI works out what a change touched and runs only the checks that change needs. Independent jobs run in parallel. A newer push cancels the older run. Dependencies are cached. One final job decides pass or fail.

**Tests cover the behaviour and coverage is measured.** Tests sit next to the code or in a clear test folder. Coverage is measured, has a written target, and CI fails below it. Every bug fix adds a test. Coverage alone can mislead, because a test can run every line and check nothing. So every entry point (web, API, worker, command line) has at least one test that uses it the way a real caller would, and CI runs it. Mutation tests, which plant small bugs to see if the tests notice, and property-based tests, which try many generated inputs, are strong evidence on risky code but are not required.

**Checks run before the change leaves the laptop.** Before editing, developers identify allowed dependencies. After the first relevant edit, they build the smallest affected target, including linking where required. The auditor checks existing evidence only. Score boundary coverage under 1.2, the shared command under 2.3 and local enforcement under 4.3. A pre-commit review and a secret scan run on every commit. The same check command runs locally and in CI. The testing guide shows how to run one test or the tests for one area, so an agent can check its change in seconds.

**Anyone can run and see a change.** One documented command starts the app locally with sample data and no real credentials. Each pull request gets a preview, staging link or accessible isolated test build for that revision, so the person who asked for the change can see it working before it merges.

## 5. Safe delivery

**The main branch is protected.** Nobody pushes to the production branch directly. A change arrives through a pull request, the CI gate must pass, and at least one approval is required. Force pushes and deletion are off, and the rules apply to administrators too. If work merges into a shared integration branch first (for example `development`), that branch is protected in the same way. High-risk areas, such as access, money, data migrations and infrastructure, need a named owner's review, for example through a CODEOWNERS file.

**Branches are clean and named the same way.** A written rule gives the naming convention, for example `feat/…`, `fix/…`, `docs/…`. A branch is short-lived and is deleted when it merges. Few branches are open at one time and none is stale.

**Deployment is automatic.** A merge deploys to a staging environment with no manual step. Production is one approved action, not a set of commands that one person knows. Each deployment is recorded and checked after release, for example by a health check that runs after each deploy or an error-reporting tool, and the way to roll back is written down.

**Shipped installers.** Treat the beta channel as staging and the stable channel as production. Inspect evidence for the exact distributed package on each supported platform. Verify clean installation, launch, upgrade with settings preserved, removal and rollback where applicable. Record gaps separately. A green application build cannot prove installer quality. A preview cannot prove automatic delivery or post-release checks.

## 6. Contracts and API

**One shared source for contracts.** Request and response shapes live in one shared place, for example a contracts package with Zod or OpenAPI schemas. Screens, the API and tools import them instead of copying them. The API checks all input against them where it enters.

**Written API conventions, checked automatically.** One guide covers naming, error shape, paging, retries that do not repeat an action (idempotency) and versioning. The API reference is generated from the code or checked against it. A check catches a change that would break existing callers.

**Abstraction where it is needed.** Each external service and store sits behind one adapter at a clear boundary. Business rules do not import framework or vendor code. Nothing is wrapped without a reason.

## 7. Hygiene

This dimension checks that the code stays tidy and current. Security is not scored here; use the dedicated security review for that.

**Clean code and configuration.** Strict typing and lint run with zero warnings. Dead code and copied blocks are found by a tool and removed. Settings live in one config module with an example file, not hard-coded across the code.

**Dependency hygiene.** Committed inputs make dependency restoration reproducible. Check the lockfile or equivalent at the application that restores packages. For shared libraries, check the supported versions and the consuming build. A central version list alone cannot establish the full dependency tree. An update tool such as Dependabot or Renovate opens updates, and the team merges them regularly. Third-party CI actions are pinned to exact versions.
