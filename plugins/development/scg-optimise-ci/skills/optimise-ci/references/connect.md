# Connect GitHub or Azure DevOps to AWS or Azure

Read this when checks should run on machines in your own cloud account. The CI provider
proves who it is with a token that lasts minutes (OpenID Connect). You store no password
and no key, so nobody can steal one.

## Decide first

Most repositories do not need this. Split the checks on the machines you use now, then
audit again. Go on only if the bill that is left pays for the work. The owner must approve
the cost limit, and that the code is stored in that account. Use a test account or
subscription, never the production one.

| Code in | Machines in | Shortest way | Tested by us |
| --- | --- | --- | --- |
| GitHub | AWS | [CodeBuild runner](#github-jobs-on-aws-machines): only `runs-on` changes | No |
| GitHub | AWS, own containers | [Sign in](#github-signs-in-to-aws), then [start all parts](#start-all-parts-from-one-small-job) | Yes |
| GitHub | Azure | [Sign in](#github-signs-in-to-azure), then start all parts | No |
| Azure DevOps | Azure | [Managed pool](#azure-devops-jobs-on-azure-machines): only `pool` changes | No |
| Azure DevOps | AWS | [Sign in](#azure-devops-signs-in-to-aws), then start all parts | No |

The untested ways follow the provider's linked guide, read on 22 December 2026. If a screen
looks different, trust the guide.

## GitHub signs in to AWS

1. Ask GitHub how it names the repository. A newer repository has numbers in its name:

   ```sh
   gh api repos/ORG/REPO/actions/oidc/customization/sub
   ```

   With `"use_immutable_subject":true`, the subject is `sub_claim_prefix` and then
   `:pull_request`, such as `repo:ORG@123/REPO@456:pull_request`. Without it, the subject
   is `repo:ORG/REPO:pull_request`. A push to a branch has `:ref:refs/heads/main` instead.
2. Tell AWS to trust GitHub's tokens. An account needs this once, so look first:

   ```sh
   aws iam list-open-id-connect-providers
   aws iam create-open-id-connect-provider \
     --url https://token.actions.githubusercontent.com --client-id-list sts.amazonaws.com
   ```

3. Save this as `trust.json`. It lets one workflow file of one repository use the role:

   ```json
   {"Version": "2012-10-17", "Statement": [{
     "Effect": "Allow", "Action": "sts:AssumeRoleWithWebIdentity",
     "Principal": {"Federated": "arn:aws:iam::ACCOUNT:oidc-provider/token.actions.githubusercontent.com"},
     "Condition": {
       "StringEquals": {
         "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
         "token.actions.githubusercontent.com:sub": "SUBJECT FROM STEP 1"},
       "StringLike": {
         "token.actions.githubusercontent.com:job_workflow_ref": "ORG/REPO/.github/workflows/ci.yml@refs/pull/*/merge"}}
   }]}
   ```

   For a push to `main`, end the last value with `@refs/heads/main` instead.

4. Create the role, and add only the rights that the job needs:

   ```sh
   aws iam create-role --role-name ci-parts --assume-role-policy-document file://trust.json
   ```

   To start containers, these are enough: `ecs:RunTask` for one task definition in one
   cluster, `iam:PassRole` for the execution role of that task, and reading and writing in
   one folder of a bucket. To see how the containers end and to stop them, add
   `ecs:DescribeTasks` and `ecs:StopTask` in that cluster. To tag them at the start, add
   `ecs:TagResource`, only with the condition `ecs:CreateAction` = `RunTask`.

5. Sign in from the workflow. The job needs both permissions:

   ```yaml
   permissions:
     contents: read
     id-token: write
   steps:
     - uses: aws-actions/configure-aws-credentials@v6
       with:
         role-to-assume: arn:aws:iam::ACCOUNT:role/ci-parts
         aws-region: ap-southeast-2
     - run: aws sts get-caller-identity
   ```

Keep the role and its rights as code, next to the machines. [GitHub's guide](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)

## GitHub jobs on AWS machines

Here AWS starts a new machine for each job, and the split stays as it is. Use this for a
private repository only. In a public one, a pull request from a fork can run its own code
on the machine.

1. In AWS, connect to GitHub with its app (CodeConnections). This needs no personal token.
2. Create a CodeBuild project of the type **Runner project** for the repository. Choose
   the image and the size. Its role needs `codeconnections:GetConnectionToken` and
   `codeconnections:GetConnection`.
3. Change the jobs to `runs-on: codebuild-PROJECT-${{ github.run_id }}-${{ github.run_attempt }}`.
   With a wrong project name, the job waits for a machine that never comes.

AWS rounds each job up to a whole minute. [AWS's guide](https://docs.aws.amazon.com/codebuild/latest/userguide/action-runner.html)

## GitHub signs in to Azure

```sh
az identity create --name ci-parts --resource-group ci
az identity federated-credential create --name pull-requests --identity-name ci-parts \
  --resource-group ci --issuer https://token.actions.githubusercontent.com \
  --subject 'SUBJECT FROM STEP 1 ABOVE' --audiences api://AzureADTokenExchange
```

Write the subject exactly as GitHub does, with `pull_request`. Azure does not warn about a
mistake. Then give the identity a role on the resource group of the machines only. For
Container Apps jobs, `Container Apps Jobs Operator` can start and stop them. It can also
[read their secrets](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets),
so give those jobs none.

```yaml
permissions:
  contents: read
  id-token: write
steps:
  - uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
  - run: az account show
```

These three values are names, not passwords. [Microsoft's guide](https://learn.microsoft.com/en-us/azure/developer/github/connect-from-azure-openid-connect)

## Azure DevOps jobs on Azure machines

1. In the Azure portal, create a **Managed DevOps Pool**. Choose the organisation, the
   region, the size and the largest number of agents. Leave standby agents off: Azure then
   starts a machine for each job. That can take minutes, so measure it.
2. Write `pool: {name: NAME-OF-THE-POOL}` in the pipeline. The first run asks for permission.
3. Buy enough places. These agents count as self-hosted parallel jobs, and one is free. Five
   parts at once need five.

If a job must also sign in to Azure, create a service connection: **Project settings**,
**Service connections**, **Azure Resource Manager**, **App registration (automatic)**,
**Workload identity federation**. Limit it to one resource group. Do not grant access to all
pipelines. Use it as `azureSubscription` in the task `AzureCLI@2`. An older connection can
still use the address `vstoken.dev.azure.com`, which stops on 1 July 2027. Select **Update** on it.
[Microsoft's guide to pools](https://learn.microsoft.com/en-us/azure/devops/managed-devops-pools/overview?view=azure-devops) and
[to connections](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/connect-to-azure?view=azure-devops)

## Azure DevOps signs in to AWS

1. Install the AWS Toolkit from the Visual Studio Marketplace. An organisation owner approves it.
2. In AWS, add the identity provider `https://vstoken.dev.azure.com/ORGANISATION-ID` with the
   audience `api://AzureADTokenExchange`. Then create a role as above. Its two conditions are
   that audience, and the subject `sc://ORGANISATION/PROJECT/CONNECTION-NAME`.
3. In Azure DevOps, create a service connection of the type **AWS** with that name. Tick
   **Use OIDC**, enter the role and leave both keys empty.
4. Use it as `awsCredentials` in the task `AWSShellScript@1`, with `regionName`. Write the
   name itself there, not a variable.

AWS says that the end of the old address on 1 July 2027 does not touch these connections.
[The toolkit's guide](https://github.com/aws/aws-toolkit-azure-devops) and
[AWS's answer](https://github.com/aws/aws-toolkit-azure-devops/issues/614)

## Start all parts from one small job

One small job starts a container for each part, waits, and calls the gate. Azure DevOps then
needs one parallel job for any number of parts, instead of one for each.

1. Start the containers first. They need 20 to 60 seconds, and the job packs the code meanwhile.
   On AWS, use `aws ecs run-task` with [machines at the normal price](#aws-machines-at-the-normal-price).
   Spare capacity (`FARGATE_SPOT`) is cheaper, but a required check must not depend on it. On
   Azure, use `az containerapp job start`, once for each part. Give each start its part number
   (on Azure in the file for `--yaml`).
2. Pack the commit with its Git data, but without the sign-in that a checkout can leave in
   `.git/config` (`persist-credentials: false`). Store it in a private bucket.
3. Give each container two links that expire: one to fetch the code, one to store its results.
   It then needs no rights in the cloud account. It runs `ci_checks.py run --part N --of TOTAL`.
4. When all have stopped, the job fetches the results and runs `ci_checks.py gate`. A container
   that sent nothing is a missing result, so the gate refuses. The job is billed while it
   waits, so give it the smallest machine. If someone cancels the job, stop its containers.

What our own use taught us:

- Keep the old provider as the reserve. Send it only the parts without a verdict: no machine, a
  lost machine or a failed set-up. A failed test is a verdict, and so is a part that reached its
  time limit. Nothing repeats those. The gate asks for one passing result of each part and does
  not care where it ran.
- Prove the reserve before the switch. Stop one machine by hand, then turn the new way off.
- Set three limits: minutes for each container, containers for each month, and a budget alert.
- Look at the account's limit first. On AWS, `aws service-quotas get-service-quota
  --service-code ec2 --quota-code L-1216C47A` shows how many processors may run at once at the
  normal price. For spare capacity, use `fargate` and `L-36FBB829`.
- Store installed packages once for each set of lock files. Put the lists of packages, such as
  `package.json`, in its name too. Otherwise a change that forgets the lock file passes, because
  nothing installs from it any more.
- Only a trusted run of the protected branch writes this store, because every later run trusts it.
  A pull request may read it. With other packages, it installs them for itself alone.
- A task shows its settings, and so its links, to everybody who may describe it. Give the trusted
  run its own folder and its own tag, and let each role see only the tasks with its tag.
- Give each part a name that no other step uses. Our step that stores packages had the name of a
  part, and that part did nothing. Only the missing result showed it.
- If your planner can prove that a part has no work, let the small job report that. No machine
  then starts only to find it out. One changed line of a guide needed one machine instead of nine.
- A repeated run often keeps the results of the first attempt. Then the gate must also read how
  the newest start job ended. Otherwise a part that now fails without a result hides behind its
  older pass.
- If the planner needs installed packages, let it fail without them. Ours silently chose
  every check, and only the higher cost showed it.

### AWS machines at the normal price

ECS Managed Instances starts a machine for a container and stops it afterwards. You choose the
type, so the processor does not change by chance. You pay the normal price and a fee of about 12%.

1. Create a role for the machine and an instance profile with the same name. The name starts with
   `ecsInstanceRole`, because the AWS policy of the second role expects that. It trusts
   `ec2.amazonaws.com` and has `AmazonECSInstanceRolePolicyForManagedInstances`.
2. Create a role for ECS. It trusts `ecs.amazonaws.com` and has
   `AmazonECSInfrastructureRolePolicyForManagedInstances`.
3. Create one provider for each machine size. Save this as `provider.json`. The type `m9g` is
   ARM, so it needs an ARM image. For an x86 image, name an x86 type:

   ```json
   {"infrastructureRoleArn": "ROLE FROM STEP 2",
    "infrastructureOptimization": {"scaleInAfter": 0},
    "propagateTags": "CAPACITY_PROVIDER",
    "instanceLaunchTemplate": {
      "ec2InstanceProfileArn": "PROFILE FROM STEP 1",
      "capacityOptionType": "ON_DEMAND",
      "storageConfiguration": {"storageSizeGiB": 40},
      "networkConfiguration": {"subnets": ["SUBNET IN ZONE A", "SUBNET IN ZONE B"], "securityGroups": ["GROUP WITHOUT INBOUND RULES"]},
      "instanceRequirements": {"vCpuCount": {"min": 4, "max": 4}, "memoryMiB": {"min": 14000},
        "allowedInstanceTypes": ["m9g.xlarge"]}}}
   ```

   ```sh
   aws ecs create-capacity-provider --name ci-4cpu --cluster ci \
     --managed-instances-provider file://provider.json --tags key=Project,value=ci
   ```

4. Register the task definition with `--requires-compatibilities MANAGED_INSTANCES`. Start a part
   with `--capacity-provider-strategy capacityProvider=ci-4cpu,weight=1`.
5. Let the bill show the price of the checks. The provider of step 3 passes its tag to its
   machines. Give the task definition the same tag, and add `--propagate-tags TASK_DEFINITION` to
   each start. The owner of the bill activates the tag once, under **Cost allocation tags**. The
   cost shows about a day later.

At the account's limit, AWS stops a task within seconds. Its reason holds `Unable to launch
instance(s)`. Ask again every 20 seconds, for some minutes, because other parts end all the time.
If a part still has no machine then, stop its task before the reserve starts that part. Five runs
of ours used the whole limit. A sixth run asked again and was as fast as the others.

A machine can take a second container before it stops. Each container starts from the clean image,
so that is fine for your own code. Never run code from outside the team there.
`aws ec2 describe-instances` shows these machines only with `--include-managed-resources`.

## Prove the connection

- The job prints the identity from the last line of the sign-in example.
- The same sign-in from another repository is refused, and so is one from another event, such
  as a push. AWS also refuses another workflow file. Azure compares the subject only, so there
  every workflow of the repository with the same event can sign in.
- The role cannot read production, change itself or start other machines. Try one of each.
- A pull request from a fork gets no token. Do not work around that.
- Write down how to stop and remove everything, and try the stop once.
