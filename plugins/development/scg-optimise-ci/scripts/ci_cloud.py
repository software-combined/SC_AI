#!/usr/bin/env python3
"""Run the parts of a repository's checks on your own machines in AWS or Azure, and bring back the results.

  ci_cloud.py run --cloud aws --name ci --parts 4 --results results    start all parts, wait, fetch the results
  ci_cloud.py stop --cloud aws --name ci                               stop what a cancelled run left behind

Run it in the checkout, in a small job that is signed in to the cloud. It needs Python 3.9 or later, tar, and
the command aws or az. The name is that of the CloudFormation stack, or of the Azure resource group and the
deployment in it. references/connect.md explains the set-up.

A part that sent its results has a verdict, also when a test failed, and nothing repeats it. A part that sent
nothing (no machine, a lost machine, a failed set-up) goes to the output "missing", so that another provider
can run it. At the end, ci_checks.py gate decides. With --stop-at-failure, the first failed part stops the others.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
from http.client import HTTPException
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import threading
import time
from urllib import parse, request

ASK_AGAIN = 300  # seconds to ask for a machine while the account is at its limit
FULL = ("Unable to launch instance", "ContainerGroupQuotaReached")


class Failed(Exception):
    """The cloud refused."""


class Full(Failed):
    """The account is at its limit. Another part can end at any time, so ask again."""


def call(*words):
    options = ("--output", "json") if words[0] == "aws" else ("--output", "json", "--only-show-errors")
    done = subprocess.run([*words, *options], capture_output=True, encoding="utf-8")
    if done.returncode:  # shows only the answer: the command itself can hold a link
        problem = Full if any(word in done.stderr for word in FULL) else Failed
        raise problem(f"{' '.join(words[:3])}: {done.stderr.strip()[-500:]}")
    return json.loads(done.stdout) if done.stdout.strip() else None


def sign(method, host, key, region, keys, now):
    """A link to S3 for an hour (Signature Version 4). The aws command makes them only for downloads."""
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    scope = f"{stamp[:8]}/{region}/s3/aws4_request"
    query = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{keys['AccessKeyId']}/{scope}",
             "X-Amz-Date": stamp, "X-Amz-Expires": "3600", "X-Amz-SignedHeaders": "host"}
    if keys.get("SessionToken"):
        query["X-Amz-Security-Token"] = keys["SessionToken"]
    query = parse.urlencode(sorted(query.items()), quote_via=parse.quote, safe="")
    asked = "\n".join([method, f"/{key}", query, f"host:{host}", "", "host", "UNSIGNED-PAYLOAD"])
    text = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(asked.encode()).hexdigest()])
    proof = f"AWS4{keys['SecretAccessKey']}".encode()
    for step in (*scope.split("/"), text):
        proof = hmac.new(proof, step.encode(), hashlib.sha256).digest()
    return f"https://{host}/{key}?{query}&X-Amz-Signature={proof.hex()}"


class Aws:
    finished_counts = False

    def __init__(self, name):
        stack = call("aws", "cloudformation", "describe-stacks", "--stack-name", name)["Stacks"][0]
        self.names = {row["OutputKey"]: row["OutputValue"] for row in stack["Outputs"]}
        self.region = stack["StackId"].split(":")[3]
        self.keys = call("aws", "configure", "export-credentials", "--format", "process")

    def link(self, method, key):
        host = f"{self.names['Store']}.s3.{self.region}.amazonaws.com"
        return sign(method, host, key, self.region, self.keys, datetime.now(timezone.utc))

    def ask(self, method, key, data=None):
        return request.Request(self.link(method, key), data, method=method)

    def start(self, run, part, settings):
        words = {"containerOverrides": [{"name": "part", "environment": [
            {"name": name, "value": value} for name, value in settings.items()]}]}
        answer = call("aws", "ecs", "run-task", "--cluster", self.names["Cluster"], "--started-by", run,
                      "--task-definition", self.names["Task"], "--propagate-tags", "TASK_DEFINITION",
                      "--capacity-provider-strategy", f"capacityProvider={self.names['Machines']},weight=1",
                      "--overrides", json.dumps(words))
        if answer["failures"]:
            raise Failed(f"part {part}: {answer['failures'][0].get('reason')}")
        return answer["tasks"][0]["taskArn"]

    def ended(self, machine):
        task = call("aws", "ecs", "describe-tasks", "--cluster", self.names["Cluster"], "--tasks", machine)["tasks"]
        reason = task[0].get("stoppedReason", "") if task else "gone"
        if any(word in reason for word in FULL):
            raise Full(reason)
        return not task or task[0]["lastStatus"] == "STOPPED"

    def stop(self, machine):
        call("aws", "ecs", "stop-task", "--cluster", self.names["Cluster"], "--task", machine)

    def left(self, run):
        return call("aws", "ecs", "list-tasks", "--cluster", self.names["Cluster"], "--started-by", run)["taskArns"]


class Azure:
    finished_counts = True  # a finished container counts against the limit until it is deleted

    def __init__(self, name):
        found = call("az", "deployment", "group", "show", "-g", name, "-n", name, "--query", "properties.outputs")
        self.names = {key: str(row["value"]) for key, row in found.items()}
        self.group = name
        answer = call("az", "account", "get-access-token", "--resource", "https://storage.azure.com/")
        self.token = answer["accessToken"]

    def link(self, method, key):
        end = datetime.now(timezone.utc) + timedelta(hours=1)
        return call("az", "storage", "blob", "generate-sas", "--account-name", self.names["store"], "-c", "runs",
                    "-n", key, "--permissions", "r" if method == "GET" else "cw", "--as-user", "--auth-mode", "login",
                    "--expiry", end.strftime("%Y-%m-%dT%H:%MZ"), "--https-only", "--full-uri")

    def ask(self, method, key, data=None):  # with its own sign-in, because each link needs the slow command
        address = f"https://{self.names['store']}.blob.core.windows.net/runs/{key}"
        return request.Request(address, data, method=method, headers={
            "Authorization": f"Bearer {self.token}", "x-ms-version": "2023-11-03", "x-ms-blob-type": "BlockBlob"})

    def start(self, run, part, settings):
        call("az", "container", "create", "-g", self.group, "-n", f"{run}-{part}", "--image", self.names["image"],
             "--acr-identity", self.names["puller"], "--assign-identity", self.names["puller"], "--os-type", "Linux",
             "--cpu", self.names["processors"], "--memory", self.names["memory"], "--restart-policy", "Never",
             "--no-wait",
             "--secure-environment-variables", *(f"{name}={value}" for name, value in settings.items()))
        return f"{run}-{part}"

    def ended(self, machine):
        state = call("az", "container", "show", "-g", self.group, "-n", machine, "--query",
                     "[provisioningState, containers[0].instanceView.currentState.state]")
        return state[0] == "Failed" or state[1] == "Terminated"

    def stop(self, machine):
        call("az", "container", "delete", "-g", self.group, "-n", machine, "--yes")

    def left(self, run):
        return call("az", "container", "list", "-g", self.group, "--query", f"[?starts_with(name, '{run}-')].name")


def fetch(cloud, key, folder):
    """Unpack the results of a part. False while they are not there."""
    try:
        with request.urlopen(cloud.ask("GET", key), timeout=60) as answer:
            results = io.BytesIO(answer.read())
    except (OSError, HTTPException) as problem:
        if getattr(problem, "code", None) in (401, 403):
            raise Failed(f"the results may not be read: {problem}") from None
        return False  # not there yet, or the network was away for a moment
    with tarfile.open(fileobj=results) as archive:
        archive.extractall(folder, filter="data")
    return True


def pack(cloud, key):
    """Store the checkout with its Git data. The machines are starting meanwhile, and wait for it."""
    code = subprocess.run(["tar", "--use-compress-program", "gzip -1", "-cf", "-", "."], check=True,
                          stdout=subprocess.PIPE, env={**os.environ, "COPYFILE_DISABLE": "1"}).stdout
    request.urlopen(cloud.ask("PUT", key, code), timeout=600).close()


def stop(cloud, machines):
    for machine in machines:
        try:
            cloud.stop(machine)
        except Failed as problem:  # the others must still stop
            print(f"::warning::Stop {machine} by hand: {problem}", flush=True)


def one(cloud, run, part, code, options, halt):
    """Bring one part to its end. True when its results are here."""
    begin, key, folder = time.monotonic(), f"{run}/{part}.tgz", Path(options.results, f"part-{part}")
    end = begin + (options.minutes + 3) * 60

    def say(text):
        print(f"part {part}: {text} after {time.monotonic() - begin:.0f} s", flush=True)

    def wait(machine):
        looks = 0
        while time.monotonic() < end and not halt.wait(options.pause):
            if fetch(cloud, key, folder):
                return True
            looks += 1
            if looks % 5 == 0 and cloud.ended(machine):  # seldom, because it starts the slow command of the cloud
                return fetch(cloud, key, folder)
        return False

    machine, there = None, False
    try:
        settings = {"PART": str(part), "PARTS": str(options.parts), "MINUTES": str(options.minutes),
                    "CODE_URL": code, "RESULT_URL": cloud.link("PUT", key)}
        while True:
            try:
                machine = cloud.start(run, part, settings)
                there = wait(machine)
                break
            except Full as problem:
                if time.monotonic() - begin > ASK_AGAIN or halt.wait(options.pause * 5):
                    raise
                say(f"no machine free, asked again ({str(problem)[:90]})")
        say("results" if there else "ended without results")
        if there and options.stop_at_failure and failure(folder):
            halt.set()
    except (Failed, OSError, tarfile.TarError) as problem:
        say(f"no results: {problem}")
    if machine and (cloud.finished_counts or not there):
        stop(cloud, [machine])
    return there


def failure(folder):
    """The log of a part with a failure, or nothing. start.sh ends such a log with the exit code."""
    log = Path(folder, "log.txt")
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    return text if text.rstrip().rsplit("\n", 1)[-1].startswith("exit ") else ""


def show_failures(folder):
    """Print the whole log of each part with a failure. False when there is none."""
    logs = {part.name: failure(part) for part in sorted(Path(folder).glob("part-*"))}
    for part, text in logs.items():
        if text:
            print(f"::group::{part}: the log\n{text}\n::endgroup::")
    return any(logs.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["run", "stop"])
    parser.add_argument("--cloud", choices=["aws", "azure"], required=True)
    parser.add_argument("--name", default="ci")
    parser.add_argument("--parts", type=int, default=1)
    parser.add_argument("--minutes", type=int, default=10,
                        help="the longest time of the tests of one part. The script itself ends 3 minutes later")
    parser.add_argument("--results", default="results")
    parser.add_argument("--stop-at-failure", action="store_true",
                        help="stop the other parts when one fails. The run is red sooner, but shows only that fault")
    parser.add_argument("--pause", type=float, default=4, help=argparse.SUPPRESS)
    options = parser.parse_args()
    run = "-".join(["run", os.environ.get("GITHUB_RUN_ID") or os.environ.get("BUILD_BUILDID") or str(int(time.time())),
                    os.environ.get("GITHUB_RUN_ATTEMPT") or os.environ.get("SYSTEM_JOBATTEMPT") or "1"])
    make = Aws if options.cloud == "aws" else Azure
    if options.action == "stop":
        cloud = make(options.name)
        return stop(cloud, cloud.left(run))
    if not hasattr(tarfile, "data_filter"):
        sys.exit("This Python cannot unpack files safely. Use a newer version.")
    stored = subprocess.run(["git", "config", "--local", "--list"], capture_output=True, encoding="utf-8").stdout
    if re.search(r"extraheader=|://[^/\s]*:[^/\s]*@", stored, re.IGNORECASE):
        sys.exit("The checkout holds the sign-in to the repository. Check it out with persist-credentials: false.")
    parts = missing = list(range(1, options.parts + 1))
    halt = threading.Event()
    try:
        cloud, code = make(options.name), f"{run}/code.tgz"
        with ThreadPoolExecutor(options.parts) as pool:
            try:
                link = cloud.link("GET", code)
                running = [pool.submit(one, cloud, run, part, link, options, halt) for part in parts]
                pack(cloud, code)
                missing = [part for part, task in zip(parts, running) if not task.result()]
            except BaseException:  # also when somebody cancels the run: no machine may stay behind
                halt.set()
                raise
        if missing:  # the cloud can have started a machine although its answer got lost
            stop(cloud, cloud.left(run))
    except (Failed, OSError, subprocess.CalledProcessError) as problem:
        print(f"::warning::{options.cloud}: {problem}")
    if show_failures(options.results) and options.stop_at_failure:
        missing = []  # the answer is known, so the reserve has nothing to add
    if missing:
        print(f"::warning::No results from {options.cloud} for the parts {missing}. The reserve must run them.")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write(f"missing={json.dumps(missing)}\n")
    elif os.environ.get("TF_BUILD"):
        print(f"##vso[task.setvariable variable=missing;isOutput=true]{json.dumps(missing)}")


if __name__ == "__main__":
    main()
