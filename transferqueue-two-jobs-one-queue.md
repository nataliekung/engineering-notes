# Two jobs, one queue: TransferQueue's fixed Ray namespace

TransferQueue moves batches between the stages of an RL trainer (verl's v1 trainer uses it by default). Its controller, its Ray storage actor and its lock managers are Ray named actors. Until [TransferQueue#206](https://github.com/Ascend/TransferQueue/pull/206) they always lived in one fixed namespace, `transfer_queue`. A test that runs one job at a time cannot see what that means. Two jobs on the same Ray cluster share one queue.

## What happens

Named actors are found by `(namespace, name)`. The Ray job namespace of the caller plays no part when the namespace is passed explicitly. So the second job's `tq.init()` finds the first job's controller and attaches to it instead of creating its own. Only the process that created the controller tears it down, which means the first job's `close()` also removes the controller the second job is still using.

[TransferQueue#115](https://github.com/Ascend/TransferQueue/pull/115) made the namespace fixed on purpose: a trainer job can attach to a queue another job created. A fix therefore cannot change the default.

## Reproduction

One local Ray head (`ray start --head --num-cpus 8`), two driver processes. Job A puts one key, then calls `close()` after a few seconds. Job B starts after A's put, lists the keys, waits until A has closed, and lists them again. TransferQueue main at 12af06d, Ray 2.57.0, torch 2.13.0, CPU only:

```
== default namespace
job A: put ('p', 'k')
job B: kv_list('p') -> {'p': {'k': {}}}
job A: close() returned
job B after A closed: RuntimeError [TransferQueueClient_17609]: Error in kv_list: Resource temporarily unavailable

== TQ_RAY_NAMESPACE=job-a for A, job-b for B
job A: put ('p', 'k')
job B: kv_list('p') -> {}
job A: close() returned
job B after A closed: kv_list('p') -> {}
```

With the default, B reads A's data, then loses its queue when A shuts down. With a namespace per job, each job has its own queue and A's shutdown does not reach B.

## The change

[TransferQueue#206](https://github.com/Ascend/TransferQueue/pull/206), merged on 2026-10-30, adds `ray_namespace()`: it returns `TQ_RAY_NAMESPACE`, or `transfer_queue` when the variable is unset or empty. It replaces the literal at the controller, the Ray storage actor and the lock managers, and in the streaming tutorial and the demo recipe that look the controller up by name. The default is unchanged. A job that must stay isolated sets the variable to a per-job value in every process, for example through the job-level `runtime_env` `env_vars`.

The tutorial and demo sites were not in the first version of the PR. An automated review on the PR pointed out that they still used the literal, so they would have missed the controller once the variable was set.

## What generalizes

Any library that creates named actors in a namespace it chooses itself has the same property. The cheap test is the one above: run two copies of a small job against one cluster with different data, and check that neither sees the other's state and that stopping one leaves the other running. It needs two processes, not a large cluster.

I turned that check into a small tool, [ray-isolation-check](https://github.com/nataliekung/ray-isolation-check): it runs a job command twice against one cluster and reports named actors that only one of the two runs created. On TransferQueue's default it reports the shared controller; with a per-run `TQ_RAY_NAMESPACE` it reports nothing.

## Not covered

The reproduction uses the driver process only. Whether `TQ_RAY_NAMESPACE` reaches every actor a training framework creates depends on how that framework passes environment variables to its workers; I did not test that inside verl.
