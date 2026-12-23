# Other ways to run checks in AWS or Azure

Read this only when [the tested way](connect.md) does not fit. **We tested none of these.** They
follow the provider's linked guide, read on 22 December 2026. If a screen looks different, trust
the guide.

| Code in | Machines in | Way | What changes |
| --- | --- | --- | --- |
| Azure DevOps | Azure or AWS | [One small job](#azure-devops-starts-the-parts) with our script | A new pipeline job |
| Azure DevOps | Azure | [Managed pool](#azure-devops-jobs-on-azure-machines) | Only `pool` |
| GitHub | AWS | [CodeBuild runner](#github-jobs-on-aws-machines) | Only `runs-on` |

With the last two, the provider starts one machine for each job, and the split stays as it is.

## Azure DevOps starts the parts

Set up the machines as in [the tested way](connect.md), but let Azure DevOps sign in. For Azure,
that is a [service connection](#a-connection-from-azure-devops-to-azure). For AWS, it is
[the connection below](#azure-devops-signs-in-to-aws). One small job then needs one parallel job
for any number of parts. In Azure, give the identity of the connection the role `Storage Blob Data
Contributor` on the store, because its usual role cannot write there:

```yaml
- checkout: self
  persistCredentials: false
- task: AzureCLI@2
  name: run
  inputs:
    azureSubscription: NAME-OF-THE-CONNECTION
    scriptType: bash
    scriptLocation: inlineScript
    inlineScript: python3 tools/ci_cloud.py run --cloud azure --name ci --parts 4 --results $(Pipeline.Workspace)/results
- script: python3 tools/ci_checks.py gate --results $(Pipeline.Workspace)/results
```

The script writes the parts without results to the output variable `missing`, for a second job
as the reserve.

## Azure DevOps jobs on Azure machines

1. In the Azure portal, create a **Managed DevOps Pool**. Choose the organisation, the
   region, the size and the largest number of agents. Leave standby agents off: Azure then
   starts a machine for each job. That can take minutes, so measure it.
2. Write `pool: {name: NAME-OF-THE-POOL}` in the pipeline. The first run asks for permission.
3. Buy enough places. These agents count as self-hosted parallel jobs, and one is free. Five
   parts at once need five.

[Microsoft's guide to pools](https://learn.microsoft.com/en-us/azure/devops/managed-devops-pools/overview?view=azure-devops)

## A connection from Azure DevOps to Azure

Create a service connection: **Project settings**, **Service connections**, **Azure Resource
Manager**, **App registration (automatic)**, **Workload identity federation**. Limit it to one
resource group. Do not grant access to all pipelines. Use it as `azureSubscription` in the task
`AzureCLI@2`. An older connection can still use the address `vstoken.dev.azure.com`, which
stops on 1 July 2027. Select **Update** on it.
[Microsoft's guide to connections](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/connect-to-azure?view=azure-devops)

## Azure DevOps signs in to AWS

1. Install the AWS Toolkit from the Visual Studio Marketplace. An organisation owner approves it.
2. In AWS, add the identity provider `https://vstoken.dev.azure.com/ORGANISATION-ID` with the
   audience `api://AzureADTokenExchange`. Then give the role `GitHub` in `aws.yaml` this provider
   instead. Its two conditions are that audience, and the subject
   `sc://ORGANISATION/PROJECT/CONNECTION-NAME`.
3. In Azure DevOps, create a service connection of the type **AWS** with that name. Tick
   **Use OIDC**, enter the role and leave both keys empty.
4. Use it as `awsCredentials` in the task `AWSShellScript@1`, with `regionName`. Write the
   name itself there, not a variable.

AWS says that the end of the old address on 1 July 2027 does not touch these connections.
[The toolkit's guide](https://github.com/aws/aws-toolkit-azure-devops) and
[AWS's answer](https://github.com/aws/aws-toolkit-azure-devops/issues/614)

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
