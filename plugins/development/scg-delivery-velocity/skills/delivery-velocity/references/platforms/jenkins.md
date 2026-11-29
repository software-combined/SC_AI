# Jenkins: deployments

Not re-checked in detail on the authoring date (2026-11-28): the Jenkins guide says to read `<job address>/api/` on your own server for the options your version supports. Do that first.

## Route

Jenkins has no sign-in that a command line tool can reuse without a token. Use, in this order:

1. A Jenkins MCP server or connector, if the client has one.
2. The signed-in browser. A page on the Jenkins address can read the server's JSON API with the session it has.

Never ask for an API token. Use `GET` only: in Jenkins, a `POST` to a job starts a build.

## Delivery

- List jobs: `<base>/api/json?tree=jobs[name,url]`. Folders and multibranch jobs nest: read each folder the same way.
- List a job's builds: `<job>/api/json?tree=allBuilds[number,result,timestamp,duration,url,actions[parameters[name,value],causes[userName,shortDescription]]]`. Ask for `allBuilds`: the plain `builds` list stops at the 100 newest builds. `timestamp` is the start time in milliseconds since 1970, in UTC. Add `duration` to get the finish time.
- Jenkins keeps a limited number of builds for each job. Compare the oldest build kept with the start of the window. If it is newer, set `coveredFrom` in `delivery.json` to that build's date: `merge.py` then shows the earlier weeks as not checked, not as zero.
- A deployment is a build with `result` of `SUCCESS` of a job that deploys. Jenkins has no built-in environment record, so find the environment from evidence:
  - the job's name (`deploy-prod`, `release`);
  - a build parameter such as `ENVIRONMENT`, `ENV` or `TARGET`;
  - a stage name in the `Jenkinsfile`, read from the repository.
  Production found this way is `Inferred`, unless the user confirms it.
- One pipeline build can deploy to several environments in stages. The stage list is at `<build>/wfapi/describe` where the stage view is installed. Count one deployment for each successful deploy stage.
- The trigger is in `causes`: a `userName` means a person started it. A cause that names a source change, a timer or an upstream job is automatic.
- An `input` step that waits for approval marks a manual gate: the approver is in the build's actions.

## Checks and tests

- Pull request checks are builds of a multibranch job's `PR-<number>` branches.
- Test results are at `<build>/testReport/api/json` when the job publishes them.

## Work tracking and code

Jenkins owns neither. Read them from the tracker and the code host. The script leaves out commits made by a `jenkins` robot account.
