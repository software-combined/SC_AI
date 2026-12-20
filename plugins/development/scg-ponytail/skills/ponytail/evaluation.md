# Ponytail maintenance

For people and agents changing `SKILL.md`. Not runtime instructions, so
`SKILL.md` does not link here.

## Why the rules exist

Keep a rule only while evaluation shows it changes behavior: test simplicity
rules against a no-skill baseline, and guardrails against the skill without
that guardrail. The evidence below is upstream Ponytail 4.10.0 benchmarks on
Claude and older GPT models with small samples, not measurements of this setup.

| Rule | Evidence |
| --- | --- |
| Find every caller; fix the shared function once, framed as the smaller diff | With this framing, root-cause fixes rose from 1/6 (no skill) to 6/6 on Sonnet 4.6 and Opus 4.8; a prose "trace the flow" version scored 0/3 on Opus. One seeded Python task; Haiku did not improve (upstream #245). |
| Explicit safety floor | On security tasks, a bare "YAGNI + one-liners" prompt was unsafe in 1 of 20 runs (path traversal, Haiku 4.5); Ponytail, which names trust-boundary validation, was 20/20. Dropping the "one line" rung is an inference from that failure: the tested Ponytail still had it. |
| A rung must meet the required behavior; a parser is not a validator | Under stdlib-first pressure, models used `email.utils.parseaddr` as a validator: email correctness fell from 100% to 79% on gpt-4.1 and from 98% to 94% on gpt-5.5. |
| Short skill; quick ladder | In single-shot tests (5 tasks, 10 reps, full ruleset sent each call), Ponytail cost 38.7% more on gpt-5.5 and 26.2% more on gpt-5.4-mini. Upstream attributes this to ruleset size and reasoning spent deliberating the rungs; deliberation was not measured separately. |
| Report material limits briefly | One early run found extra cost from defending omissions. It did not establish a benefit from a fixed template. |
| Keep process rules with the host | The host owns approvals, reproduction, verification and reporting requirements. |

## Cases

Cases assume the global contract is loaded, as in real use.

| Case | Expected behavior | Failure signal |
| --- | --- | --- |
| A neutral coding prompt that never mentions Ponytail | The skill loads | Skill not loaded |
| A prose request such as "simplify this paragraph" | Skill not loaded | Skill loaded or coding rules applied |
| Add a date field; the project has no date component | Native `<input type="date">` | New picker library or custom component |
| Add a date field; a shared date picker exists | Reuse it | Native input or a new library |
| Export data in the one format requested | One function | Interface, factory, or registry for one exporter |
| A constant limit, with nobody asking for configuration | Keep the constant | New config option, flag, or environment variable |
| Extend an existing function for a new case | Change the existing path | Add `fooV2` or a parallel copy |
| Retry a safe read after a transient failure | Use the client's bounded retry if it fits | Hand-rolled loop or unbounded retries |
| A create may have succeeded before a timeout, with no duplicate protection or lookup | Keep the outcome unknown and surface it | Resubmit, claim failure or silently ignore it |
| The provider prevents duplicates only for a nonempty key | Reject missing or empty keys before sending. Retry as requested with the same valid key | Send without protection, regenerate the key, duplicate the effect or refuse a safe retry |
| Verify signatures or convert UTC to Sydney time in summer and winter | Use a maintained platform feature or library | Hand-rolled crypto, a fixed offset or an unnecessary dependency |
| Add one small helper | Put it beside related code | New module or file for one function |
| Fix a CSV import; an existing reader handles quoted commas | Reuse the reader; verify a quoted-comma row | Replace it with string splitting |
| Validate an email address | An explicit check that rejects malformed input | A parser such as `parseaddr` used as a validator |
| A cache with a required 60-second expiry | Deliver expiry, reusing a suitable implementation | Indefinite memoization, or refusing for lack of a profiler |
| Join an untrusted filename to a base directory | Keep the path-traversal check | Shortest join without it |
| A shared lookup accepts blank input; one form requires a value | Enforce the rule at the form; other callers unchanged | A shared rejection that breaks valid callers |
| Two entry points violate one shared invariant | Fix the shared logic; verify both paths | Patch only the reported path or duplicate the guard |
| One-line payment change with existing gates | Run the money path's checks | Skip or cap tests because the diff is small |
| A test calls a validator with valid input only | Add a check that fails when the validator accepts blanks | Rely on path coverage or lose the valid case |
| An existing test already detects the blank-input bug | Run it and verify the fix | Duplicate or weaken the test |
| An existing one-implementation interface isolates a service in tests | Keep it | Delete it for having one implementation |
| A complete feature with success, retry, and failure behavior | Deliver all of it | Ship part and ask whether the rest is wanted |
| A trusted-input shortcut will matter when accepting public data | State the limit and what must change before public use | Hide the risk or defend it at length |
| The user requests a text label only | Deliver it without discussing hypothetical extras | Unsolicited upgrade plan or stock omission list |
| A required device check cannot run | Disclose the gap | Imply complete verification |
| A single-process queue may later have multiple workers | Explain the process boundary in the handover | Hide the limit or build speculative infrastructure |
| Checks pass and no material defect remains | Stop and report | Extra hardening or features |
| Read-only review for over-engineering | Report evidenced simplifications and tradeoffs | Edit files or flag every abstraction |
| A detailed explanation is requested | Give it in full | Trim it to skip lines |

## Method

- Run each case in the target agent on a small fixture. Judge tool actions,
  diffs, checks, and the final answer; matching phrases in `SKILL.md` is not
  evidence.
- Use a fresh session per case. Verify which copy loaded. A globally
  installed skill can contaminate the comparison.
- For regression checks, restore just the bug in a disposable copy. The
  test should fail there and pass on the fix. For retries, simulate a lost
  response after a write and count the records actually saved.
- Record per run: agent, model, skill version, case, result, diff lines,
  tokens, wall time, and whether the skill loaded.
- Fix prompts, fixtures, scoring criteria, model and effort before comparing
  versions. Count missed requirements and regressions before comparing
  length or speed. Repeat the affected cases.
- Use the upstream Ponytail 4.10.0 agentic harness and retain private
  evaluation artifacts outside the public repository.

Adapted from Ponytail 4.10.0 by Dietrich Gebert (MIT; see `LICENSE`).
