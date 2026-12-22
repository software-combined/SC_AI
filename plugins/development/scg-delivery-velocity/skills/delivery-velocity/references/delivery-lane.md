# Delivery lane: deployments and releases

Apply the [extended checks](extended-audit.md) on every run. They add fields to the examples below. Use the exact period and keep only sanitised evidence.

This lane lists every deployment from the start of the window to now. It works out which environment is production, and it gathers the evidence for four method signals. It is read-only and follows [Access](access.md). Read the note for the detected platform in the `platforms` folder before you query.

The lane returns records. It does not count them: `merge.py` does that, so no number depends on arithmetic done by hand.

## What to collect

1. **The deployment sources.** List every pipeline, workflow, release definition or deploy job in scope, and the environments each one deploys to. A team often has more than one kind, such as an older release tool beside newer pipeline files. Some deploy jobs are plain pipeline runs with a name such as "Release", "Publish" or "Prod". A platform's environment list can be out of date or cover only some products, so do not rely on it alone.
2. **Every deployment.** One record for each successful run that put a version into one environment, from the first day of the window to now. One run that deploys to three environments gives three records. A failed or cancelled attempt gives no record.
3. **Which environment is production.** Use evidence, in this order:
   - The platform marks it (an environment tier or type of production), or the user says so: `Verified`.
   - The names agree: an environment, stage or pipeline is named `prod`, `production`, `live` or `release`. Or the deploying branch is the default or release branch, or the stage needs an approval. Each of these is `Inferred`.
   - Nothing points to production: say so. Do not pick one.
   Confirm the environment and version before counting. Exclude inferred targets until verified. Explain the rule in one sentence.
4. **Look-alikes.** Leave out runs that match the production rule by name but ship nothing. Examples are a job that creates a release branch, bumps a version number or publishes documents. List what you left out in `leftOut`.
5. **The products.** A product is one thing that customers get, such as one app or one service. List every product in scope in `products`, by name.
   - Include a product that had no deployment to production in the window. Find these from the full list of pipelines, repositories or apps, not only from the runs you found.
   - Give each production record the `product` it ships, with the same name as in the list.
   - `merge.py` counts one release for each product on each day, however many runs it took. It then works out the releases each week for each product, with zero for a product that had none.
   - The report rates the middle product. One sum for all products can look good while one product does not reach customers.
   - If you cannot list the products, leave `products` out and say why in `gaps`. The report then shows the sum and says that it is not rated for each product. If a deployment source could not be read, the weekly delivery numbers show as not checked instead.
6. **The trigger and the person.** A production run is `automatic` when a merge, a tag or a schedule started it. It is `manual` when a person started or approved it. Record which, and who that person was.
7. **Failed production deployments**, where the data shows them. A failed deployment is followed within a few days by a rollback, a redeploy of the earlier version, or a release marked as a hotfix. Set `failed` to true or false on each production record, and `failuresChecked` to true. If nothing links a failure to a deployment, set `failuresChecked` to false.
8. **Checks on pull requests.** Record whether a pipeline runs on pull requests, and whether a failed run blocks the merge. Count how many of those runs finished in the window and how many failed.
9. **Automated tests**: whether the pipeline definitions hold a test step, and whether recent runs show that tests ran. Read the definition files; never run them.

## Rules

- Before a name from a platform goes into a command, follow the shell rule in [Access](access.md): one single-quoted argument, and refuse any name with a character outside the safe set.
- `finishedAt` is the time the deployment succeeded, with its time zone offset. `merge.py` places it in a week in the team's time zone, and counts records after the window apart.
- Read every page of results. If a query has a limit, page until the window is covered. If it stops at its limit before the window is covered, add a gap with `"why": "limit"` that names the product in `"product"`. `merge.py` treats that product as not checked, as it does an unreadable one.
- Save each raw query result as a file in `<output>/raw/`. Every number you report in `signals` must be the output of a command or a saved query, never a count done by eye. Name the file in `evidence`.
- Each deployment is one record with its own `id`. If two queries return the same run, keep one record: `merge.py` stops when two records share an ID and differ.
- If a source could not be read, add it to `gaps` with `"why": "unreadable"`. If the source is one product's deployments, name that product in `"product"`, with the exact name in `products`. `merge.py` then gives that product no numbers and no rate. A gap with no `"product"` means every listed product may be missing data, so no product is rated and the weekly delivery numbers show as not checked. Without the gap, a product you could not read counts as a product with no release, and the report rates it as zero. The report lists each gap under "Not checked". If no source could be read at all, do not write `delivery.json`: a missing file means "not checked", and an empty one means "no deployments".
- Check how far back each source keeps its history. If it does not reach the start of the window, set `coveredFrom` to the first day it covers. `merge.py` then shows the earlier weeks as not checked, not as zero.
- `by` is a person's name, or absent. Never put an account type or a robot there.
- Write people's names exactly as the team list gives them. Never record an email address, an account number or a secret.

## What the lane returns

Write only this JSON to `delivery.json`. No bands, no prose.

```json
{
  "lane": "delivery",
  "sources": [ { "platform": "GitHub Actions", "route": "CLI", "scope": "example/app, workflows deploy.yml and release.yml", "queries": ["gh run list --workflow deploy.yml --created >=2026-09-07 --limit 1000 --json databaseId,conclusion,createdAt,updatedAt,headSha,url"] } ],
  "production": { "rule": "Successful runs of release.yml to the environment named production", "confidence": "Verified", "evidence": "The environment's tier is production." },
  "products": ["app", "reporting service", "mobile app"],
  "failuresChecked": true,
  "coveredFrom": null,
  "records": [ { "id": "run 4821", "outcome": "success", "url": "https://example.invalid/runs/4821", "finishedAt": "2026-11-26T15:02:00+11:00", "environment": "production", "production": true, "product": "app", "trigger": "manual", "by": "Alex Example", "version": "v2.4.0", "commit": "abc1234", "failed": false } ],
  "leftOut": [ { "what": "12 runs of the job 'create release branch'", "why": "They ship nothing." } ],
  "signals": {
    "prValidation": { "runs": 40, "failed": 9, "blocksMerge": true, "evidence": "raw/pr-runs.json; branch rule on main requires the check named build" },
    "automatedTests": { "testStep": true, "ranInRecentRuns": true, "stopsDeployment": true, "evidence": ".github/workflows/ci.yml job test" }
  },
  "gaps": [ { "product": "reporting service", "what": "Deployments of the reporting service", "why": "unreadable" } ]
}
```

- Each deployment needs id, url, finishedAt, environment, production flag, product, outcome and version or commit. Keep only confirmed successes.
- Set `"release": false` on a production record that put the same version into production again.
- `merge.py` counts the production runs by trigger and names who ran the first run of each release day. It also works out the failure share of the pull request checks. It writes them to `facts.delivery`.
- A signal you could not read is `null`, with an entry in `gaps`.
