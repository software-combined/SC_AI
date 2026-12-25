# Run the checks on your own machines in AWS or Azure

Read this when the checks should run in your own cloud account. The code, the pull requests and
the CI provider stay as they are. One small job signs in to the cloud, starts a machine for each
part, waits, and fetches the results. [`ci_cloud.py`](../../../scripts/ci_cloud.py) does this the
same way in both clouds. The sign-in uses a token that lasts minutes (OpenID Connect). You store
no password and no key, so nobody can steal one.

## Decide first

Most repositories do not need this. [Split the checks](split.md) on the machines you use now,
then audit again. Go on if the bill that is left pays for the work.

The set-up works in any account or subscription, so the user chooses one. Tell them what a month
will cost, and that a copy of the code stays there for seven days. An account of its own keeps
the machines, their bill and their limit apart from other systems, but nothing here needs one.
In a shared account the checks use the same processor limit as your other systems, so leave room.

Choose the cloud where your team already works. We ran the same 4,581 tests on two machines in
each, in Sydney on 23 December 2026. The second run used the times that the first one measured:

| | AWS | Azure |
| --- | --- | --- |
| Service | ECS Managed Instances | Container Instances |
| Machine | `m9g.xlarge`: ARM, 4 processors, 16 GB | x86, 4 processors, 8 GB |
| Price of one machine for an hour | US$0.284 | US$0.237 |
| All results back, first and second run | 101 s and 84 s | 215 s and 131 s |
| Price of a run | US$0.02 | US$0.02 |
| Fixed cost | A few cents a month | US$5 a month for the image store |
| Speed | You choose the type. All machines were within 3% | The machine is shared. One needed 1.4 times as long for the same tests |

Azure's Container Apps jobs were as fast as Container Instances, but cost 2.5 times as much for
an hour. If a tool of yours has no ARM version, set `MachineType` to an x86 type and
`Architecture=X86_64` in AWS. For Azure DevOps, read [other ways](connect-other.md).

These prices are for the machines only. In AWS, the change log of the account (AWS Config) can
cost more than the machines.
[Count it](#count-the-change-log-before-you-trust-the-price) before you decide.

## Set it up

Work in a branch. Your present checks stay required until step 6.

1. **Split the checks.** Follow [the split guide](split.md) until `gate` passes on your present
   machines. Then copy [`ci_cloud.py`](../../../scripts/ci_cloud.py) into `tools/`. Into a folder
   `ci/`, copy [`Dockerfile`](../assets/cloud/Dockerfile), [`start.sh`](../assets/cloud/start.sh)
   and either [`aws.yaml`](../assets/cloud/aws.yaml) or [`azure.bicep`](../assets/cloud/azure.bicep).
2. **Ask GitHub how it names the repository.** A newer repository has numbers in its name:

   ```sh
   gh api repos/ORG/REPO/actions/oidc/customization/sub
   ```

   With `"use_immutable_subject":true`, the SUBJECT below is `sub_claim_prefix` and then
   `:pull_request`, such as `repo:ORG@123/REPO@456:pull_request`. Without it, it is
   `repo:ORG/REPO:pull_request`. Neither cloud warns about a mistake here.
3. **Create the machines.** All of it is one stack or one resource group, so step 8 can remove it.
   First look if a stack or resource group named `ci` exists already. These commands would change
   it, and step 8 would delete it. If so, use another name in every command and in `ci-cloud.yml`.

   In AWS, the account needs GitHub's identity provider once, so look first. The third command
   lists the subnets that give a machine a public address. Take two or three in one network (VPC).
   Nothing can connect to the machines, but they must reach AWS and GitHub:

   ```sh
   aws iam list-open-id-connect-providers
   aws iam create-open-id-connect-provider \
     --url https://token.actions.githubusercontent.com --client-id-list sts.amazonaws.com
   aws ec2 describe-subnets --filters Name=map-public-ip-on-launch,Values=true \
     --query "Subnets[].[VpcId,SubnetId,AvailabilityZone]" --output text
   aws cloudformation deploy --stack-name ci --template-file ci/aws.yaml \
     --capabilities CAPABILITY_NAMED_IAM --parameter-overrides Subject=SUBJECT \
     "Workflow=ORG/REPO/.github/workflows/ci-cloud.yml@refs/pull/*/merge" \
     Vpc=VPC Subnets=SUBNET-IN-ZONE-A,SUBNET-IN-ZONE-B
   aws cloudformation describe-stacks --stack-name ci --query "Stacks[0].Outputs"
   ```

   In Azure, the subscription needs the first line once:

   ```sh
   az provider register --namespace Microsoft.ContainerInstance --wait
   az group create -n ci -l australiaeast
   az deployment group create -g ci -n ci --template-file ci/azure.bicep \
     --parameters subject=SUBJECT --query properties.outputs
   ```

4. **Build the image.** Add every tool that your tests use to `ci/Dockerfile`. The cloud builds
   it, so you need no Docker. STORE and `image` are in the outputs of step 3:

   ```sh
   cd ci && zip image.zip Dockerfile start.sh                  # AWS
   aws s3 cp image.zip s3://STORE/image.zip
   aws codebuild start-build --project-name ci-image

   az acr build -r NAME-BEFORE-THE-FIRST-DOT-IN-IMAGE -t ci:1 ci  # Azure
   ```

5. **Compare.** Put [`ci-cloud.yml`](../assets/cloud/ci-cloud.yml) into `.github/workflows/` with
   this name, because AWS trusts only this file. Set the repository variable `CI_ROLE` (AWS), or
   `CI_CLIENT_ID`, `CI_TENANT_ID` and `CI_SUBSCRIPTION_ID` (Azure), to the values in the outputs,
   such as `gh variable set CI_ROLE --body ROLE`. They are names, not secrets. If your present
   checks have a job `gate`, give the new one another name for now.

   In the first run, `cloud` must be green and `reserve` skipped. Otherwise only the reserve ran.
   Let it run beside your present checks for some days. Compare the failed tests, the skipped tests
   and the wait. Then learn the times again (`gate --learn`), because the machines are new.
6. **Switch.** First prove the reserve: stop one machine during a run, then set the repository
   variable `CI_CLOUD` to `off` for another run. Both runs must end green. Then make `gate` the
   required check. The variable stays your switch back.
7. **Watch the bill.** Each machine has the tag `Project`. In AWS, the owner of the bill activates
   that tag once, under **Cost allocation tags**. In Azure, open **Cost analysis** for the resource
   group. The cost shows about a day later. Read the cost of the whole account first, then the part
   with your tag, because the change log has no tag. Set a budget alert that reaches a person.
8. **Remove it** when you no longer need it:

   ```sh
   aws s3 rm s3://STORE --recursive && aws cloudformation delete-stack --stack-name ci  # AWS
   az group delete -n ci                                                                # Azure
   ```

## Count the change log before you trust the price

AWS Config can record every change of every resource, at a price for each entry. A check that
starts its own machine changes many resources: the machine, its disk, its network card, the fleet
that started it, and the result of each rule that looks at them. In one account we counted 10 to 15
entries for each machine in December 2026. They cost more than the machine, which lived for about
five minutes. The entries carry no cost tag. Tools that check each change, such as Security Hub,
add their own price.

1. Run `aws configservice describe-configuration-recorders`. Look for a recorder that records all
   types at every change.
2. Run all checks once. Then count the entries in CloudWatch: namespace `AWS/Config`, metric
   `ConfigurationItemsRecorded`, by resource type. Multiply by the price of an entry.

If they cost too much, ask the person who owns the security settings. In that account three changes
cut the entries of a full run from about 130 to 6:

- Record EC2 instances, volumes and network interfaces once a day. A resource that lives for less
  than a day then makes no entry, unless it runs at the minute of the daily record.
- Leave `AWS::EC2::EC2Fleet` out, if no rule uses it. A fleet is only the order to start a machine.
  With the daily setting we still paid one entry for each of them, at four times the normal price.
- Do not record `AWS::Config::ResourceCompliance`, if only Security Hub uses the rule results.
  [AWS recommends this](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-setup-prereqs.html).
  This change needs the strategy `EXCLUSION_BY_RESOURCE_TYPES`, which ignores the option for global
  types. In a region that did not record the global IAM types, exclude them by name.

Count again after the next daily record. We counted too early and missed those entries for a day.

Tell that person what it costs in safety. The history no longer shows machines that live for less
than a day, and a finding on another machine can come up to a day later. CloudTrail still records
each start. Keep security groups at every change, because an open port must show at once.

We did not measure this in Azure. Look for the same effect in the bill of the whole subscription.

## Build an image that behaves like your present machines

- A test that finds a tool missing often skips itself, and nothing turns red. Ours lacked
  PowerShell, and 17 tests did not run. The number of allowed skips in `ci-checks.json` found it.
  Tests for Windows or a Mac need such a machine, so give them a job of their own.
- The tests run as a normal user, as on most hosted machines. Some tests of ours need that. But
  that user cannot save compiled Python files, so a test that starts Python often took three
  times as long. The ready file compiles them in the image.
- A test with a hidden time limit can fail on a slower disk. Ours gave 32 writes 3 seconds. Take
  the limit out of the test instead of buying a faster machine.
- Store installed packages once for each set of lock files. Put the lists of packages, such as
  `package.json`, in its name too. Otherwise a change that forgets the lock file passes, because
  nothing installs from it any more. Only a trusted run of the protected branch writes this store.

## Know the limits

- The script asks again for five minutes while the account is at its limit, because other parts
  end all the time. So look at the limit first. AWS counts processors that run at once:
  `aws service-quotas get-service-quota --service-code ec2 --quota-code L-1216C47A`. Azure gave us
  only 10 processors at first. `az rest --method get --url` shows yours with the address
  `https://management.azure.com/subscriptions/{subscriptionId}/providers/Microsoft.ContainerInstance/locations/australiaeast/usages?api-version=2023-05-01`.
  There a finished container counts until it is deleted, so the script deletes it.
- Use the normal price. Spare capacity (Spot) is cheaper, but a required check must not depend on it.
- A part that sent results has its verdict, also when a test failed. Nothing repeats it. Only a
  part that sent nothing goes to the reserve: no machine, a lost machine or a failed set-up.
- Every part runs to its end, so a red run shows all faults. With `--stop-at-failure` the first
  failed part stops the others and nothing goes to the reserve. The run is red sooner and costs
  less, but it shows one fault. [Count your red runs](fixes.md#1-stop-runs-nobody-needs) to choose.
- The store is private, and the links to it expire after an hour. The tests have no rights outside
  this set-up. In AWS they can reach the role of their machine, so at most they can join this
  cluster, read the image and write the log. In Azure they can use the identity that reads the image.
- If your planner can prove that a part has no work, start no machine for it. One changed line of a
  guide needed one machine in our largest repository instead of nine.
- To repeat a red run, choose **Re-run all jobs**. GitHub then drops the old results. The job `cloud`
  itself is green, so a repeat of only the failed jobs reads the same results again.

## Prove the connection

- The same sign-in from another repository is refused, and so is one from another event, such as a
  push. AWS also refuses another workflow file. Azure compares the subject only, so there every
  workflow of the repository with the same event can sign in.
- The role cannot read production or change itself. In AWS it can start only this one task. In Azure
  it can start any container, but only in this resource group. Try one of each.
- A pull request from a fork gets no token, so its parts go to the reserve. Do not work around that.
