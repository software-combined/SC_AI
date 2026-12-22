#!/usr/bin/env python3
"""Save a repository's CI history in one neutral shape, ready for ci_audit.py.

  ci_collect.py github OWNER/REPO --pipeline ci.yml --days 14 --out ci.json
  ci_collect.py azure ORGANISATION/PROJECT --pipeline 90 --days 14 --out ci.json

Read only, with your own access and one request or more for each run. GitHub needs the GitHub CLI (gh).
Azure needs the Azure CLI (az) for a private project only. For another provider, write the same JSON
yourself (references/audit.md describes it).
"""
import argparse
import collections
import concurrent.futures
import datetime
import functools
import itertools
import json
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request


def gh(path):
    result = subprocess.run(["gh", "api", path], capture_output=True, encoding="utf-8")
    if result.returncode:
        raise SystemExit(f"GitHub refused {path.split('?')[0]}: {result.stderr.strip()[:200]}")
    return json.loads(result.stdout)


def pages(path, key=None):
    shown = 0
    for page in itertools.count(1):
        body = gh(f"{path}&per_page=100&page={page}")
        rows = body[key] if key else body
        yield from rows
        shown += len(rows)
        if len(rows) < 100:
            break
    if key and shown < body.get("total_count", 0):  # GitHub shows at most 1,000 runs for one search
        raise SystemExit(f"GitHub shows only {shown} of {body['total_count']} rows for {path}")


def cpus(labels):
    found = re.search(r"(\d+)[ _-]?(?:v?cpu|cores?)", " ".join(labels), re.I)
    return int(found.group(1)) if found else None


def collect_github(repo, workflow, days):
    today = datetime.datetime.now(datetime.timezone.utc).date()
    dates = [str(today - datetime.timedelta(days=back)) for back in range(days, -1, -1)]
    pulls = collections.defaultdict(list)
    for pull in pages(f"repos/{repo}/pulls?state=all&sort=updated&direction=desc"):
        if pull["updated_at"] < dates[0]:
            break
        pulls[branch(pull["head"].get("repo"), pull["head"]["ref"])].append(pull)
    actions = f"repos/{repo}/actions"
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        by_day = pool.map(
            lambda day: list(pages(f"{actions}/workflows/{workflow}/runs?created={day}", "workflow_runs")), dates)
        found = [run for day in by_day for run in day]
        listed = list(pool.map(lambda run: list(pages(f"{actions}/runs/{run['id']}/jobs?filter=all", "jobs")), found))
    runs = [github_run(run, pulls[branch(run.get("head_repository"), run["head_branch"])]) for run in found]
    jobs = [github_job(run["id"], job) for run, rows in zip(found, listed) for job in rows]
    targets = collections.Counter(pull["base"]["ref"] for rows in pulls.values() for pull in rows)
    target = f"&sha={targets.most_common(1)[0][0]}" if targets else ""
    changed = [{"at": row["commit"]["committer"]["date"], "title": row["commit"]["message"].split("\n")[0]}
               for row in pages(f"repos/{repo}/commits?path=.github&since={dates[0]}T00:00:00Z{target}")]
    return {"source": f"github:{repo}:{workflow}", "setup_changes": changed, "runs": runs, "jobs": jobs}


def branch(repository, name):
    """Two copies of a repository can both have a branch with this name."""
    return (repository or {}).get("id"), name


def github_run(run, pulls):
    # Only a pull request run belongs to a change. A push to a long-lived branch does not.
    mine = [p for p in pulls if run["event"].startswith("pull_request") and p["created_at"] <= run["created_at"]]
    change = max(mine, key=lambda pull: pull["created_at"], default=None)
    return {
        "id": run["id"],
        "change": change["number"] if change else run["head_branch"],
        "change_closed": change["closed_at"] if change else None,
        "commit": run["head_sha"],
        "tree": (run["head_commit"] or {}).get("tree_id"),
        "event": run["event"],
        "actor": (run.get("triggering_actor") or run["actor"])["login"],
        "created": run["created_at"],
        "conclusion": run["conclusion"],
    }


def github_job(run_id, job):
    return {
        "run": run_id,
        "attempt": job["run_attempt"],
        "name": job["name"],
        "cpu": cpus(job["labels"]),
        "started": job["started_at"],
        "completed": job["completed_at"],
        "conclusion": job["conclusion"],
        "steps": [{"name": step["name"], "conclusion": step["conclusion"], "started": step["started_at"],
                   "completed": step["completed_at"]} for step in job["steps"]],
    }


def azure_token():
    """The access that you already have through the Azure CLI, asked for only when a project is not public."""
    command = [shutil.which("az") or "az", "account", "get-access-token"]  # on Windows this is az.cmd
    command += ["--resource", "499b84ac-1321-427f-aa17-267ca6975798"]
    try:
        found = subprocess.run([*command, "--query", "accessToken", "-o", "tsv"], capture_output=True, text=True)
    except FileNotFoundError:
        raise SystemExit("This Azure project is not public. Install the Azure CLI and sign in: az login") from None
    if found.returncode:
        raise SystemExit("This Azure project is not public. Sign in first: az login")
    return found.stdout.strip()


class Azure:
    def __init__(self, project):
        self.root, self.token = f"https://dev.azure.com/{urllib.parse.quote(project)}/_apis/", ""

    def get(self, path, **query):
        request = urllib.request.Request(f"{self.root}{path}?{urllib.parse.urlencode({**query, 'api-version': '7.1'})}")
        if self.token:  # never sent on to another site, such as a sign-in page
            request.add_unredirected_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                if answer.status == 204:
                    return {}, None
                if "json" in answer.headers.get("Content-Type", ""):
                    return json.load(answer), answer.headers.get("x-ms-continuationtoken")
        except urllib.error.HTTPError as error:
            if error.code != 401:
                raise SystemExit(f"Azure refused {path}: {error.code} {error.read().decode()[:300]}") from None
        if self.token:
            raise SystemExit(f"Your Azure sign-in cannot read {path}")
        self.token = azure_token()  # Azure sent its sign-in page
        return self.get(path, **query)


def collect_azure(project, pipeline, days):
    azure = Azure(project)
    if not pipeline.isdigit():
        found = azure.get("build/definitions", name=pipeline)[0]["value"]
        if len(found) != 1:
            raise SystemExit(f"{len(found)} pipelines have the name {pipeline}. Use the number from its address.")
        pipeline = str(found[0]["id"])
    since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    builds, more = [], ""
    while more is not None:
        page, more = azure.get("build/builds", definitions=pipeline, minTime=since.strftime("%Y-%m-%dT%H:%M:%SZ"),
                               queryOrder="finishTimeAscending", statusFilter="completed", continuationToken=more,
                               **{"$top": 500})
        builds += page["value"]

    @functools.lru_cache(None)
    def closed(kind, repository, number):
        if kind == "TfsGit":
            return azure.get(f"git/repositories/{repository}/pullrequests/{number}")[0].get("closedDate")
        return gh(f"repos/{repository}/pulls/{number}")["closed_at"] if kind == "GitHub" else None

    def details(build):
        number = re.match(r"refs/pull/(\d+)/", build["sourceBranch"])
        number = int(number.group(1)) if number else None
        code = build["repository"]
        run = azure_run(build, number, closed(code["type"], code["id"], number) if number else None)
        return run, list(azure_jobs(azure, run))

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        both = list(pool.map(details, builds))
    return {"source": f"azure:{project}:{pipeline}", "setup_changes": [], "runs": [run for run, _ in both],
            "jobs": [job for _, jobs in both for job in jobs]}


ENDED = {"succeeded": "success", "succeededWithIssues": "success", "partiallySucceeded": "success",
         "failed": "failure", "canceled": "cancelled", "abandoned": "cancelled", "skipped": "skipped"}


def azure_run(build, number, closed):
    trigger = build.get("triggerInfo") or {}
    return {
        "id": build["id"],
        "change": number or build["sourceBranch"],
        "change_closed": closed,
        "commit": trigger.get("pr.sourceSha") or build["sourceVersion"],
        "tree": None,
        "event": "pull_request" if build["reason"] == "pullRequest" else build["reason"],
        "actor": build["requestedFor"]["displayName"],
        "created": build["queueTime"],
        "conclusion": ENDED.get(build.get("result")),
    }


def azure_jobs(azure, run):
    """Every job with its steps. Azure keeps each earlier attempt in a timeline of its own, and lists the jobs that
    nobody repeated in all of them."""
    wanted, seen = [""], set()
    for timeline in wanted:
        records = azure.get(f"build/builds/{run['id']}/timeline{timeline}")[0].get("records") or []
        wanted += sorted({f"/{old['timelineId']}" for record in records for old in record.get("previousAttempts") or []}
                         - set(wanted))
        for record in records:
            once = record["id"], record["startTime"]
            if record["type"] == "Job" and once not in seen:
                seen.add(once)
                times = azure_times(record)
                if times["conclusion"] == "cancelled" != run["conclusion"]:
                    times["conclusion"] = "timed_out"  # Azure cancels a job that reaches its time limit
                yield {**times, "run": run["id"], "attempt": record["attempt"], "cpu": None,
                       "name": (record.get("identifier") or record["name"]).replace(".__default", ""),
                       "steps": [{**azure_times(step), "name": step["name"]} for step in records
                                 if step["type"] == "Task" and step["parentId"] == record["id"]]}


def azure_times(record):
    return {"started": record["startTime"], "completed": record["finishTime"],
            "conclusion": ENDED.get(record["result"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("provider", choices=("github", "azure"))
    parser.add_argument("project", help="OWNER/REPO, or ORGANISATION/PROJECT")
    parser.add_argument("--pipeline", required=True, help="workflow file, or Azure pipeline name or number")
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--out", required=True)
    options = parser.parse_args()
    collect = {"github": collect_github, "azure": collect_azure}[options.provider]
    history = collect(options.project, options.pipeline, options.days)
    with open(options.out, "w", encoding="utf-8") as target:
        json.dump(history, target)
    print(f"{len(history['runs'])} runs and {len(history['jobs'])} jobs saved")


if __name__ == "__main__":
    main()
