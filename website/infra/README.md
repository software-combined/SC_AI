# AI website operations

How [ai.softwarecombined.com](https://ai.softwarecombined.com) is hosted,
published and kept up to date.

```mermaid
flowchart LR
  A[Merge to development] --> B{Does it affect<br/>a website section?}
  B -- no --> C[Stop. No cost]
  B -- yes --> D[Website agent<br/>runs once in ECS]
  D -- still accurate --> E[Record the result]
  D -- out of date --> F[Pull request<br/>to development]
  F -- checks pass --> I[Agent merges it]
  F -- checks fail --> J[A maintainer finishes it]
  I --> G[Release merge to main]
  J --> G
  G --> H[Build, check and publish]
```

The website changes only when `main` changes, so it describes released features.
Agent edits merge to `development` without a person checking them, then go live
with the next release merge, which a maintainer makes.

| Part | Where |
|---|---|
| Which source files each section describes | [`website/source-map.json`](../source-map.json) |
| Agent code and its instructions | [`website/agent`](../agent), [`prompt.md`](../agent/prompt.md) |
| Hosting: bucket, CloudFront, certificate, DNS, publisher role | [`site.yaml`](site.yaml) |
| Agent: ECS task, image repository, run records, roles | [`agent.yaml`](agent.yaml) |
| Showing runs in an agents dashboard | [`observer.yaml`](observer.yaml), [`observer/`](../observer) |
| Checks and publishing | [`website.yml`](../../.github/workflows/website.yml) |
| Starting the agent | [`website-agent.yml`](../../.github/workflows/website-agent.yml) |

When you add a website section, add it to the source map. The agent can edit
only the files listed there for a section whose sources changed.

## Set up hosting

You need AWS access to create the stacks and admin access to this repository.
The hosted zone and immutable subject are the same private values the
[router feed](../../docs/release/feed-publishing.md) uses. The AWS account must
already have the GitHub identity provider that the feed uses.

```sh
aws cloudformation deploy --stack-name sc-ai-website --region us-east-1 \
  --template-file website/infra/site.yaml --capabilities CAPABILITY_IAM \
  --parameter-overrides HostedZoneId="$FEED_HOSTED_ZONE_ID" \
    ImmutableSubjectPrefix="$FEED_IMMUTABLE_SUBJECT"
```

1. Save the `PublisherRoleArn` output as the Actions secret `WEBSITE_ROLE`.
2. Set the Actions variable `WEBSITE_PUBLISH_ENABLED` to `true`.
3. Run the **Website** workflow on `main`. It publishes, then checks that the
   live website is the build it uploaded.

## Set up the agent

1. Create a GitHub App owned by the organisation with read and write access to
   **Contents** and **Pull requests**, and read access to **Checks**. Install it on this repository only. The
   organisation blocks pull requests from GitHub Actions, so the agent needs
   its own identity.
2. Save the app's private key as plain text in AWS Secrets Manager in
   `ap-southeast-2`.
3. In Amazon Bedrock, confirm the account can use Claude Opus 5.6. It needs
   30-day data retention, which is an account-wide setting. To leave that off,
   add `Model=global.anthropic.claude-opus-5-5` to the command below.
4. Deploy the stack:

   ```sh
   aws cloudformation deploy --stack-name sc-ai-website-agent --region ap-southeast-2 \
     --template-file website/infra/agent.yaml --capabilities CAPABILITY_IAM \
     --parameter-overrides VpcId="$VPC_ID" SubnetIds="$PUBLIC_SUBNET_IDS" \
       GitHubAppId="$APP_ID" GitHubAppKeyArn="$APP_KEY_ARN" \
       ImmutableSubjectPrefix="$FEED_IMMUTABLE_SUBJECT"
   ```

5. Save the `StarterRoleArn` output as the Actions secret `WEBSITE_AGENT_ROLE`.
6. Push the first image from a `development` checkout. Later changes to
   `website/agent` update it automatically.

   ```sh
   aws ecr get-login-password --region ap-southeast-2 \
     | docker login --username AWS --password-stdin "${IMAGE_REPOSITORY%%/*}"
   docker build --platform linux/amd64 --tag "$IMAGE_REPOSITORY:current" website/agent
   docker push "$IMAGE_REPOSITORY:current"
   ```

7. Set the Actions variable `WEBSITE_AGENT_ENABLED` to `true`.
8. In the **Protect development** ruleset, add the app to the bypass list with
   **For pull requests only**. Without this, its pull requests wait for a
   maintainer.
9. Run the **Website agent** workflow on `development` with an earlier commit
   in **from** to try it.

To pause either workflow, set its variable to `false`. To return to manual
merging, remove the app from the bypass list.

## Show runs in the agents dashboard

The observer is a small read-only service over the run records. A dashboard
that reads the `sc-agents-observation-v2` format can show each run, its result
and whether the last run finished. The observer cannot start the agent, and it
never returns a run's summary or reason. It has no fixed cost beyond its secret.

Deploy it in the account and region of the dashboard's server, after the agent
stack. `OBSERVER_HOST` is the host name that the dashboard is configured to call.

```sh
aws cloudformation package --template-file website/infra/observer.yaml \
  --s3-bucket "$RECORDS_BUCKET" --s3-prefix deploy --output-template-file /tmp/observer.yaml
aws cloudformation deploy --stack-name sc-ai-website-observer --region ap-southeast-2 \
  --template-file /tmp/observer.yaml --capabilities CAPABILITY_IAM \
  --parameter-overrides RecordsBucket="$RECORDS_BUCKET" DomainName="$OBSERVER_HOST" \
    HostedZoneId="$FEED_HOSTED_ZONE_ID"
```

AWS generates the access token. Give the `TokenSecretArn` output to the
dashboard's deployment, never the token itself. Run both commands again after a
change to `website/observer`.

If the dashboard shows the agent as unavailable, read the function's log group.
If it shows **On hold** or **System error**, the run failed: see [Recover](#recover).

## Agent safeguards

- The model can read tracked files, replace text in the listed website files
  and record a decision. It has no shell, network access or credentials.
- Code outside the model signs in to GitHub, and only after the model finishes.
- Edits are refused if they add secrets, email addresses, possible account ids,
  script markup or links to websites the file does not already link to.
- The bypass also exempts the app from required checks, so the agent's code
  enforces them. It merges only its own pull request, only when **Test** and
  **Build and check website** pass on that exact commit, and only when every
  changed file is listed in the source map.
- If any of that fails, the pull request stays open for a maintainer. Later
  edits collect in it, and the agent never overwrites a reviewer's commits.
- The agent never builds or publishes the website, and cannot release to `main`.

## Run records

Each run writes a private JSON record to the `RecordsBucket` output, at
`runs/<start time>-<commit>.json` and `latest.json`:

| Field | Meaning |
|---|---|
| `version` | Record format, currently `1` |
| `agent` | `ai-website-agent` |
| `state` | `running`, `no_change`, `merged`, `needs_review` or `failed` |
| `startedAt`, `finishedAt` | UTC times. `finishedAt` is absent while running |
| `commit` | The commit that started the run |
| `model` | The model the run asked for |
| `sections` | Website sections reviewed |
| `summary` | One sentence on the result, or the reason for a failure |
| `pullRequest` | Link, when `state` is `merged` or `needs_review` |
| `reason` | Why the agent did not merge, when `state` is `needs_review` |

A record that stays `running` for more than 50 minutes means the task was
stopped from outside. Container logs are in the stack's CloudWatch log group.

## Recover

- **The agent failed:** read `latest.json`, fix the cause, then re-run the failed
  job in GitHub Actions. It compares the same commits again.
- **The agent's pull request conflicts:** merge or close it and delete its
  branch, then re-run the job.
- **The website is wrong:** revert the change through a pull request to `main`.
  For speed, re-run the last good **Website** run on `main`. The next
  publication replaces it, so revert as well.
