# Keeping an RL job's helper actors on its own nodes, and making a stuck weight transfer fail

An RL training job built on verl and Ray is more than a set of GPU workers. Around them it starts small actors: agent-loop and reward-loop workers, a TransferQueue controller and storage units, rollout servers that receive new weights after every training step. On a Ray cluster that runs one job, where those actors land and how long they wait does not matter much. On a cluster shared by several jobs with different images, two things went wrong for me: helper actors landed on nodes that belonged to another job, and a weight transfer whose receiver had failed waited forever.

This post covers the mechanisms I added for both, in verl, TransferQueue and a vLLM RFC, and the numbers that can be reproduced on a laptop.

## Problem 1: helper actors on the wrong nodes

verl's agent-loop and reward-loop managers placed their workers round-robin over every alive node returned by `ray.nodes()`, with a soft `NodeAffinitySchedulingStrategy`. On a shared cluster that list includes nodes started for other jobs, which run other images. A worker placed there fails on import with `ModuleNotFoundError`, and the training step that waits on it fails with it.

A soft affinity does not rescue this. In Ray 2.48 a soft affinity only moves the actor elsewhere when the target node is gone or infeasible; when the node is merely busy, the actor waits for it. So the soft flag protects against a node being scaled down, and in that case the replacement node is chosen without regard to which job it belongs to.

TransferQueue had the same problem one layer down. Its `SimpleStorage` units were spread over all nodes, and its controller and lock managers were named actors in a fixed Ray namespace, `transfer_queue`. Two jobs on one cluster found and shared the same controller, and the first job's shutdown removed the queue the second job was still using.

## Mechanism 1: a resource only the job's nodes advertise

The fix uses a Ray custom resource as a job label. Every node started for the job advertises it, for example `job_a_node: 1`. Every helper actor requests a tiny amount of it, `1e-4`. Ray treats a resource request as a hard constraint, so the actor can only be scheduled on a node that advertises the resource, and the request is small enough that it never limits how many actors fit on a node.

- [verl#7343](https://github.com/verl-project/verl/pull/7343) adds `VERL_LOOP_WORKER_NODE_RESOURCE`. When set, agent-loop and reward-loop workers are restricted to nodes that advertise it, each worker requests `1e-4` of it, and placement prefers the nodes with the most free CPU. Unset, behavior is unchanged. Open, awaiting review.
- [TransferQueue#151](https://github.com/Ascend/TransferQueue/pull/151) applies the same filter to `SimpleStorage` placement. Merged 2026-08-12.
- [TransferQueue#206](https://github.com/Ascend/TransferQueue/pull/206) adds `TQ_RAY_NAMESPACE`, so each job can put its controller, storage actor and lock managers in its own namespace. The default stays `transfer_queue`, because other users rely on attaching to a queue another job created. Merged 2026-10-30.

## Numbers 1

The script in `repro/placement.py` starts a local Ray cluster with three worker nodes, two that advertise `job_a_node` and one that does not, and creates 8 one-CPU actors two ways. Ray 2.48.0, CPU only:

| Placement | Actors on the job's nodes | Actors on the other job's node |
|---|---|---|
| Round-robin over alive nodes, soft affinity | 6 and 5 (two runs) | 2 and 3 |
| Request `1e-4` of `job_a_node` | 8 and 8 | 0 and 0 |

With three nodes, round-robin sends about one actor in three to a node the job does not own; whether it is 2 or 3 of 8 depends on the order `ray.nodes()` returns. On a real cluster each of those would fail on import.

For TransferQueue, two driver processes against one local Ray head (TransferQueue main at 12af06d, Ray 2.57.0, CPU only). Job A puts one key and closes after a few seconds; job B lists keys before and after A closes:

```
== default namespace
job B: kv_list('p') -> {'p': {'k': {}}}
job B after A closed: RuntimeError ... Error in kv_list: Resource temporarily unavailable

== TQ_RAY_NAMESPACE=job-a for A, job-b for B
job B: kv_list('p') -> {}
job B after A closed: kv_list('p') -> {}
```

With the default, B reads A's data and then loses its queue when A shuts down. With a namespace per job, neither sees the other. The full two-process reproduction is in [transferqueue-two-jobs-one-queue.md](transferqueue-two-jobs-one-queue.md).

## Problem 2: a weight transfer with no deadline

After each training step, the trainer sends new weights to the rollout servers. verl's bucketed ZMQ transfer sends the weights in buckets and waits for an acknowledgement after each one. If the receiver failed while initializing, while decoding metadata, or inside its per-bucket callback, no acknowledgement came, and the sender waited with no timeout and no error. The job held its GPUs and logged nothing.

## Mechanism 2: bound every wait, send the error back

[verl#7366](https://github.com/verl-project/verl/pull/7366) makes two changes:

- every acknowledgement wait on the sender is bounded by `rollout.checkpoint_engine.update_weights_ack_timeout_seconds`, default 30 seconds, validated to be positive and finite;
- when the receiver fails, it sends an error acknowledgement that carries its exception, so the sender raises the receiver's actual error instead of a timeout.

Open, awaiting review.

The same gap exists in vLLM's NCCL weight-update path, which RFC [vllm#64374](https://github.com/vllm-project/vllm/issues/64374) proposes to bound with a deadline. The RFC asked what default would be long enough for the largest model. My answer in the thread: measure the deadline from the last progress, not from the start of the round. In the packed broadcast path every wait completes once per buffer, with two 1 GiB buffers by default, so a deadline reset on each completed buffer bounds the work for one buffer (producing it on the trainer, sending it, loading it on the worker), and that does not grow with model size. Two other participants in the thread supported a deadline; I offered to implement the dense NCCL part. There is no PR yet.

## Numbers 2

| | |
|---|---|
| Sender wait on a failed receiver, before | unbounded |
| Sender wait on a failed receiver, after | the receiver's exception, raised at the next acknowledgement |
| Default bound when the receiver disappears | 30 s, configurable |
| Process tests added | 9, covering a clean transfer, receiver failure at init, at decode and in the callback, failure after an intermediate bucket, a receiver that never connects, and peer loss |
| vLLM packed broadcast | 2 buffers of 1 GiB by default, so a progress-based deadline covers 1 GiB at a time for any model size |

## Not covered

The placement repro uses a local CPU cluster, not verl itself; the verl change has its own tests that start three raylets and assert that every worker lands on the two that advertise the resource. The weight-transfer tests use shared memory and were written for Linux. On macOS five of the nine pass and the four shared-memory cases do not finish; I have not rerun them on Linux for this post. CUDA IPC and a full vLLM run were not exercised.
