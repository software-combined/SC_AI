# Give coding agents one path to CI

1. Start where agents actually load instructions. Inspect the root and nested
   AGENTS.md files, client instructions, generated mirrors and linked standards.
   Trace commands to manifests, task runners, workflows and required statuses.
   Check working directories, versions, prerequisites and protected triggers.
2. Patch the smallest owning policy and link it from discovery if missing.
   Update mirrors through their source. Resolve stale or conflicting commands.
   Preserve stricter local rules. If complete, show the existing path and make
   no edit. In read-only mode give an exact proposed diff for any gap.
3. Replace the example with actual commands for this repository. Separate fast
   feedback from mandatory local and hosted gates. Include safe setup, scope,
   fallback, evidence, failure handling and the release boundary.

> From the project root, run `python -m unittest tests.test_orders` while
> editing orders. Run `python -m unittest discover -s tests` for shared or
> uncertain changes and before every push. Keep every required CI platform.
> Add only distinct defect checks. Show failure on the bug, success on the fix,
> added time and monthly cost. Verify all production files per unit at 90% or
> the higher local floor through the required coverage job. Batch related edits.
> Diagnose failures before another push. A local pass or green retry cannot
> overrule a failed assertion. Require trusted final-candidate checks and release
> approval before deployment.

4. From a fresh context, give the agent a normal change and a shared change
   with only the repository entry point. Verify it finds the owner, chooses the
   correct commands and stops on incomplete evidence. Run the documented safe
   commands from their stated directories. Check hosted steps against the
   actual workflow and authorised results. Label unavailable checks explicitly.
5. Repeat discovery and the proposed update. Require no second patch or duplicate
   policy. Record the entry point, owner path, commands, results and unresolved
   checks at completion. Do not call untested instructions verified.

Adapt scope to the repository. Keep local-only evidence local. Preserve supported
runtimes in libraries, isolated upgrades and interrupted migrations in databases,
dataset versions and evaluation thresholds in data pipelines, and target state
and authority for infrastructure. Physical checks require a trusted link between
device model, tested build, candidate and outcome. Simulation cannot replace them.
