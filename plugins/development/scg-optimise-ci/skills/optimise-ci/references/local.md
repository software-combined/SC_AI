# Run the required tests on a computer you own

The tests of a pull request run on your own Mac or Linux computer. GitHub blocks the merge until
that exact commit has passed. You pay with electricity and a busy computer, not with runner minutes.
The bundled [`ci_local.py`](../../../scripts/ci_local.py) does this for any language. It needs
Python 3.9 or later, Git, and GitHub's command `gh`, signed in. It never merges, releases, starts
a paid runner or changes a GitHub setting.

## Do not use it when

- **People from outside contribute.** The tests run as your own user account. They can read your
  files, keys and sign-ins, so run only code that somebody you trust has reviewed.
- **The computer sleeps or is often off.** Then nobody can merge.
- **Several people need results at once.** Each user account of the computer runs one at a time.
- **The computer cannot do the check**, such as a Windows test on a Mac. Keep that check on a hosted
  runner. GitHub can require both.

## Set it up

1. Check that GitHub can block a merge. For a private repository, branch rules need a paid plan.
2. Save `ci-local.json` in the top folder. Merge it into the default branch like any other change:

   ```json
   {"branch": "main", "check": "local tests", "run": ["npm", "test"], "minutes": 60}
   ```

3. The owner of the computer opens a clone of the repository and switches the tool on:
   `python3 <plugin-root>/scripts/ci_local.py on`. Use the script from the plugin, not a copy in the
   repository, which a pull request could change.
4. Run it once on a small pull request, with the commands below.
5. In GitHub, open **Settings**, **Rules** and add a rule for the branch. Choose **Require status checks
   to pass before merging** and add the name from `check`. Also choose **Require branches to be up to
   date before merging**. Without it, a pass still counts after the branch has moved.
6. Open a pull request with a test that fails. Confirm that GitHub blocks it. Only then decide
   which paid checks this one replaces.

| Setting | Meaning |
| --- | --- |
| `branch` | The protected branch. If it is not the default branch, save the file on both. The default branch names it, and the settings come from the protected branch itself. |
| `check` | The name that GitHub shows and requires. |
| `run` | The command, as a list of words. Install packages here too, because each run starts in an empty copy: `["sh", "-c", "npm ci && npm test"]`. |
| `minutes` | The time limit. The default is 60. |
| `keep` | Names of environment variables that the tests need, such as `["JAVA_HOME"]`. Others are removed. Names of GitHub and cloud sign-ins are refused. |
| `history` | `true` fetches the whole history. Otherwise only the newest commit is there. |
| `notes` | Your own text. |

An exit code does not show skipped tests. If the repository has the [check runner](split.md), let it
prove each test. Its results go beside the fresh copy:

```json
{"branch": "main", "check": "local tests", "run": ["sh", "-c",
 "python3 tools/ci_checks.py run --part 1 --of 1 --results ../r; python3 tools/ci_checks.py gate --results ../r"]}
```

## For AI agents

No command asks a question. Start them in a clone of the repository, in this order:

```sh
python3 <plugin-root>/scripts/ci_local.py status
python3 <plugin-root>/scripts/ci_local.py list
python3 <plugin-root>/scripts/ci_local.py plan 12
python3 <plugin-root>/scripts/ci_local.py run 12 <full commit>
python3 <plugin-root>/scripts/ci_local.py wait 12 <full commit>
```

- **Never use `on`.** The switch is the owner's emergency stop. If `status` says that the tool is off,
  stop and tell the owner. Do not switch it on, and do not look for a way around it.
- `plan` starts nothing and names the full commit. Review the code of that commit before `run`. The
  commit that you give is your statement that you reviewed it.
- `run` waits for the result. If your own time limit ends it, the tests go on. Use `wait` with the same
  number and commit, as often as you need.
- Exit code 0 from `run` or `wait` means that GitHub shows a pass for that commit now. Exit code 2 means
  no pass. The last line says why, and what to do next. For the other commands, 0 only means "shown".
- After a failure, repair the cause and push. A test that later passes on the same commit is
  [unreliable](regression.md#handle-an-unreliable-test), not fixed.

## What it checks

It refuses a draft, a fork, a conflict, another target branch, a commit that is no longer the
newest, and a branch that does not contain the newest target commit. So the tested files are the
files after the merge. The tests run in a fresh copy without your GitHub and cloud settings. Then
it checks everything again. If the pull request or the target moved, or somebody used `off`, it
reports nothing. `off` also stops the tests. A later `on` does not bring that run back.

If the answer to a report is lost, it looks at GitHub and never sends the report again blindly. A pass
for the same commit and target does not run twice.

## What it removes

Each run has one folder of its own. It holds the fresh copy and a temporary folder for the tests, to
which `TMPDIR`, `TMP` and `TEMP` point. The run removes it all when it ends: after a pass, a failure,
the time limit, `off` or a normal stop signal. After a forced end, such as `kill -9` or a power cut,
the next run removes it first. If that fails, the log says so, the result of the tests stays the
same, and the next run tries again.

These files stay:

- **The logs** of the newest 20 or so runs, in `~/.local/state/ci-local`. They explain a failure.
- **Download caches in your home folder**, such as those of npm, pip and Gradle. They save time. Put
  a cache there too if the next run must find it.
- **Files that the tests put somewhere else.** Some programs ignore `TMPDIR`, such as Java, and
  `mktemp` on a Mac. Name the folder for them: `-Djava.io.tmpdir="$TMPDIR"` or
  `mktemp "$TMPDIR/x.XXXXXX"`.

**If the repository has its own local runner instead of this script**, look for the same leak. First
measure what old runs left in the temporary folder, such as the cache of a test tool. Then give each
run its own temporary folder and cache folder inside its checkout, and delete them together with it.
Keep their paths short, because macOS limits the path of a socket to about 104 characters.

## What it cannot do

- **Stop a dishonest colleague.** Anybody with write access can post the same status by hand. This
  stops accidents. For a shared or sensitive repository, make a small GitHub App of your own (checks:
  write, pull requests: read) that sends the result, and choose it as the only source of the required
  check. This script does not include that App.
- **Judge the tests.** A pull request cannot change the command, but it can change the tests and the
  scripts that the command starts. Look at those first in the review.
- **Hide your computer.** It removes sign-ins from the environment only. A program that searches your
  files or your key store can still find them.
- **Stop its tests after a forced end.** If somebody ends its process with `kill -9`, the tests go on.
  They report nothing, but end them before the next run. That run removes their folder even while they
  use it, and what they write later can stay.
- **Fetch Git submodules.** The command must do that, without your sign-in.
