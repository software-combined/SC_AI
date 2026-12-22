# Choose the machines

Do this after you stop, remove and split work. A cheaper machine makes waste cheaper,
but it is still waste.

## Read the demand first

The audit report gives the average CPUs in use, the busy level, the peak and the idle
share. Then use one test:

> An always-on machine pays only if its useful share is higher than its price for each
> CPU-minute divided by the on-demand price for each CPU-minute.

Example: demand averages 10 CPUs and needs 50 at busy times. A 50-CPU machine does
useful work 20% of the time. It pays only if its CPU-minute costs less than one fifth
of the on-demand price. From the same price list it cannot win, apart from start-up
time and minimum charges. A smaller machine is cheaper, but work then queues: model
that wait before you choose it.

| Option | Choose it when | Watch for |
| --- | --- | --- |
| Hosted runners | Volume is low, or nobody can maintain machines | Price for each minute, rounding up |
| Fresh machine for each job, on demand | Demand has peaks and long idle gaps | Start-up time, limits on machine count |
| The same on spare capacity (spot) | Checks can start again safely | Interruptions. Allow several machine types and fall back to the normal price |
| Shared pool that scales to zero | Many short jobs that arrive together | Machines that sit idle after each burst |
| Always on | Steady work, day and night | Idle hours, old state, security |

Rank by total monthly cost and by wait: machines, storage, network, licences, service
fees and upkeep. Ask who fixes it when it stops at night.

Every large cloud sells the on-demand kind. On AWS, start one virtual machine for each
job. On Azure, use Container Apps jobs, which run GitHub or Azure Pipelines agents and
charge only while a job runs, or Managed DevOps Pools for Azure Pipelines. Choose the
cloud where the team already has accounts, access rules and people who can fix it.

## Start fast from a pinned image

Build one image that already holds the language runtimes, system packages, browsers
and downloaded dependencies. Then a job fetches only the code.

- Name the image by its digest. Rebuild it when a lock file or tool version changes,
  and on a schedule for security updates.
- Install from the lock file as usual. A stale image must be slower, never different.
- Define the image, network, permissions and limits as code, in the same review
  process as the application.
- Check how the service starts a container. Some download the whole image for every
  job, which removes the gain. Measure the first and a later start.
- Confirm from logs that checks really start containers before you pay for that ability.

## Keep it safe

Use each machine for one job, then destroy it. Give it one-time registration, no
long-lived keys and only the network access it needs. Never run untrusted code on a
machine that stays: it can read the next job's secrets or change its result. Keep
deployment credentials away from check machines.

Report a lost machine as lost infrastructure. Start that job again and keep both
records. Never treat a failed test that way.

## Compare fairly

Run the same job from the same commit on each option. Compare time, price for the job
and price for the same work. A bigger machine helps only if the job uses its CPUs.

In a model, give each option the same runs, start times and split. Divide the work by the
true length of the sample, or the useful share of a machine comes out too low.

Vendor benchmarks and prices are claims until your own job confirms them. Before
private code goes to a new service, get the owner's approval. Check where code and logs
are kept, for how long, and which security standard the service meets.

Billing changes the best size. With whole-minute rounding, ten 20-second jobs cost ten
minutes. With billing by the second, splitting costs little more than the extra set-up.
