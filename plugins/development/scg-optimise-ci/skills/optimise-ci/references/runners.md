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
| The same on spare capacity (spot) | Only as an extra, beside a way that works without it | The cloud can refuse or take back a machine at any time |
| Shared pool that scales to zero | Many short jobs that arrive together | Machines that sit idle after each burst |
| Always on | Steady work, day and night | Idle hours, old state, security |
| [A computer you own](local.md) | A small team that reviews all code, and one run at a time is enough | It must stay awake, and tests run as your own account |

Rank by total monthly cost and by wait: machines, storage, network, licences, service
fees and upkeep. Ask who fixes it when it stops at night.

Every large cloud sells the on-demand kind. On AWS, start one virtual machine for each
job. On Azure, use Container Instances, which charge only while a container runs, or Managed
DevOps Pools for Azure Pipelines. Choose the cloud where the team already has accounts, access rules and people who can fix it.
[Connect it](connect.md) without stored keys: the guide has ready files for both.

Azure Pipelines sells places for jobs, not minutes. On 22 December 2026 a place on Microsoft's
machines cost US$40 a month. A place for your own machine cost US$15 and the machine, and one
was free. Use the places that the team already pays for first.

## A required check must always run

While a required check waits for a machine, nobody can merge. So plan it on machines at the
normal price, and compare those prices. Count spare capacity as an extra, never as the base.

- Look for days without any check. An account can stop all work by itself, through a spending
  limit, a failed payment or a pause. In one organisation the provider refused every job for 25
  hours. Ask the owner to set the stop well above the busiest month, with a warning long before
  it. Name who gets that warning.
- Test the busiest moment. We asked one cloud for 45 machines at once at the normal price. All
  came, and the slowest needed 51 seconds.
- A normal start can still fail, though seldom, or reach the limit of the account. Ask again for
  some minutes, and keep the present provider as a reserve. Try that switch before you need it.

## Try ARM machines, and time them

An ARM machine often costs a third less a minute. That says nothing about its speed. We ran the
same nine jobs on two kinds. On the ARM machines of one hosted service, a minute cost 37% less, but
the jobs needed 1.4 to 2 times as long. So a run cost the same and took 60% longer. The newest ARM
machines of a large cloud were faster than our x86 ones, at about half the price of a run.

- Test each part on the processor type that its service uses in production. Keep an x86 run for
  each x86 service.
- A lock list with checksums can lack the ARM file of a package. Find all gaps before the first
  run. In one repository 4 of 32 Python packages lacked it.
- Compare the memory too. A machine with the same number of processors can have less. Node.js
  gives a program 4 GB only from about 15 GB of machine memory, and 2 GB below that. A large type
  check stopped there.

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

Use each machine for one job, then destroy it. For your own code, a clean container for
each job is enough. Give the machine one-time registration, no long-lived keys and only
the network access it needs. Never run untrusted code on a
machine that stays: it can read the next job's secrets or change its result. Keep
deployment credentials away from check machines.

Report a lost machine as lost infrastructure. Start that job again and keep both
records. Never treat a failed test that way.

## Compare fairly

Run the same job from the same commit on each option. Compare time, price for the job
and price for the same work. A bigger machine helps only if the job uses its CPUs. One of
double size costs the same only if it needs half the time. In one test four of nine jobs became 25%
to 35% faster on double size, the other five 5% to 17%, and the run cost 60% more.

On a new cloud, first run each present job unchanged on one machine there. That shows missing
tools, the real speed and the price before you design a new split. In one large repository one
tool was missing. With it, eight of nine jobs passed, and the ninth only missed a speed limit
inside one test.

Compare the results too, commit by commit. Repeat earlier pull requests on the new place, also
the ones that failed. Count the tests, because a green result with fewer tests proves nothing.
Read both logs for each difference before you trust the new place. We repeated 24 pull requests of
nine jobs. Every real fault failed on both sides. In 11 jobs the result differed, and each had
reached a fixed time limit: five times one heavy test on ARM, six times a slow machine of the old
provider. An earlier trial also found missing time zone data, a test that measured a page too
early, and a step that the new place did not run. Fix each cause. Move only when later runs agree.

Machines with one name differ in speed. We saw the same job need twice the time on another
one. Compare options on the same machine, or over at least five runs each in the same hours.

Some services do not let you choose the processor. In one night AWS Fargate gave us six types, and
the same tests took 278 to 472 seconds on machines of one size. Plan for the slowest one, or use
virtual machines of one fixed type. A container can also show another number of processors than
you ordered, and tests use it to set their workers. Print it in the first run. Confirm a tuning
with your own tests: a synthetic benchmark promised us a third, and a real suite gained 3% to 6%.

The gate waits for the slowest part, so one slow machine sets the wait of the whole run. In one
large repository, runs with a slow machine took 9 to 13 minutes and the others 6 to 9. So judge a
machine type by the slowest part of each run, not by the middle one. Smaller parts lose less time
on a slow machine. In our model it did not help to hand back every machine that starts slowly,
because many good ones went back too.

Set the time limit of a single test so high that only a test that hangs reaches it. The usual
five seconds failed healthy tests on a slow machine. The same holds for a wait inside a test and
for the start of a local server. Compare each limit with the slowest good run. More machines also
find unreliable tests, such as one that measures a page before it is ready.

In a model, give each option the same runs, start times and split. Divide the work by the
true length of the sample, or the useful share of a machine comes out too low.

Vendor benchmarks and prices are claims until your own job confirms them. Before
private code goes to a new service, tell the user where code and logs are kept, for how long,
and which security standard the service meets.

Billing changes the best size. With whole-minute rounding, ten 20-second jobs cost ten
minutes. With billing by the second, splitting costs little more than the extra set-up.
