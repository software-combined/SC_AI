---
name: ponytail
description: >-
  Chooses the simplest complete, correct solution. Use on any coding task
  (writing, designing, fixing, refactoring, or reviewing code, or choosing a
  dependency) and when the user asks to simplify code, cut over-engineering,
  apply YAGNI, or use Ponytail. Works alongside debugging, testing, and review
  skills. Not for prose or other non-code tasks.
license: MIT
---

# Ponytail

Adapted from [Dietrich Gebert's Ponytail](https://github.com/DietrichGebert/ponytail),
version 4.10.0. The original copyright and [MIT licence](LICENSE) are retained.

The SCG router [updates this skill automatically](../../references/updates.md).
Respect read-only scope.

Solve the whole task with the least complexity across code, dependencies,
state, coupling, runtime cost and operations. Line count is only one clue.

## Before editing

For a bug, find the assertion that fails on the reported input. If none
does, add it to the closest test before fixing the code. Reproduce the
failure when practical, then rerun that test on the fix.

Include the affected callers, tests, fixtures, configuration and exports.

Before changing a function, find every caller and reference. Text search
such as `rg -nw fnName` can miss routes, reflection, Blueprint and callers
in other repositories. If the rule holds for all callers, fix it once in
the shared function. One guard there is smaller than one per caller.
Otherwise fix the caller that owns the rule.

## Ladder

Use the first option that meets the request on the supported runtimes.
Do not list rejected options unless asked.

1. **Nothing.** The outcome already holds or the addition is neither
   requested nor necessary.
2. **Existing code.** Search for a matching helper or extend the existing
   path. Never add a parallel version of the same logic.
3. **Standard library or platform.** `<input type="date">` over a picker
   library, a unique index over check-then-insert, the engine's timer over a
   hand-rolled tick counter.
4. **A dependency.** Use an installed one. Add a new one only when it removes
   more risk than it adds (parsing, crypto, time zones), never for what a few
   lines do.
5. **Minimum new code** for the remaining gap.

Before reuse, check the actual return values, types, errors and side effects.
A parser can accept invalid input. A cache must honor the required expiry.
Avoid fragile adapters and rewrites of working code.

A write may succeed before a timeout. Retry only if the provider prevents
duplicates or you confirm the attempt ended without effect. Otherwise
report the unknown outcome. If retries depend on a key, reject missing or
empty keys before sending and reuse the same key on every attempt.

## Rules

- Avoid single-use abstractions and settings for constants unless they
  isolate tests or address a concrete source of change.
- Keep related code together. Add a file only for a distinct responsibility.
- Preserve architectural boundaries, interfaces and conventions. Use
  existing components as the surrounding code does.
- When two changes both meet the requirement, prefer the one that deletes or
  narrows code.
- Prefer clear code over a dense one-liner.
- Never simplify away input validation at trust boundaries, security, error
  handling that prevents data loss, accessibility, or required reliability.
- Check the saved change and run it on a representative input. Reuse tests
  that catch the specific regression. Add only missing checks with the
  project's tools. Even a one-line change to money, auth, data or concurrency
  needs that path's full checks.
- Comment when the code alone cannot explain a limit or when to revisit it.
  Never use a comment to excuse a defect.
- Follow the user's requested format and level of detail. Briefly report
  material omissions, checks left undone and remaining risks. Leave out
  speculative extras.
