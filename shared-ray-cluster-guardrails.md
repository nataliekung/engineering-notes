# Four guardrails for a shared Ray cluster

A Ray cluster on Kubernetes that several teams share fails in a particular way: one job, one spec edit or one queue decision can take capacity or availability away from everyone else, and the person who made the change usually cannot see the effect. Documentation does not help much, because the people who trigger these failures are not the people who read the operator's docs.

I prefer checks that refuse the change at the point where it can still be refused: the API server for spec edits, the scheduler for quota, the store itself for memory. This post covers four such checks I proposed upstream, what each one guards, and the numbers behind them.

## 1. Head memory: bound task events by bytes, not only by count

**Problem.** The GCS keeps a task event for each task, up to `task_events_max_num_task_in_gcs` events (100,000 by default). Each event carries part of the task spec, including the runtime environment, so the memory one event uses is set by the workload. A job that attaches a large configuration to every task through `runtime_env` makes every event large, and the head can run out of memory before the count cap is ever reached. The usual advice is to lower the count cap, which only works if you already know how large one event is, and Ray does not report that.

**Mechanism.** [ray#68075](https://github.com/ray-project/ray/pull/68075) adds a second limit, `task_events_max_num_bytes_in_gcs`, to the dashboard-head store. The store tracks the serialized size of the events it holds and evicts, in its existing priority order, until it is inside both limits. The byte total is exported next to the count. [ray#68076](https://github.com/ray-project/ray/pull/68076) does the same for `GcsTaskManagerStorage`, the default path. Both are open.

**Numbers.** `repro/task_events_memory.py` runs 20,000 trivial tasks on a local Ray 2.48.0 head and measures `gcs_server` resident memory before and after:

| Runtime env per task | Count cap | GCS memory growth | Per task |
|---|---|---|---|
| none | 100,000 (default) | 81 MB | 4.1 KB |
| 20 KB env var | 100,000 (default) | 706 MB | 36.1 KB |
| 20 KB env var | 5,000 | 276 MB | 14.1 KB |

Two runs of each row differed by less than 3%. A 20 KB configuration costs about 36 KB of GCS memory per task. At the default cap of 100,000 events that is about 3.4 GB for one setting in one job. Lowering the count cap to 5,000 reduced the growth to 276 MB, more than the roughly 180 MB that 5,000 events of 36.1 KB would hold, probably because the allocator keeps memory freed by eviction. A count cap can be tuned, but only by someone who measured first. A byte limit says what the operator means.

## 2. Spec edits: reject removing a worker group from a running cluster

**Problem.** Deleting an entry from `RayCluster.spec.workerGroupSpecs` on a running cluster leaves that group's Pods running with nothing managing them. The operator only lists Pods for groups still in the spec, so the removed group's Pods are never scaled or deleted, and the head autoscaler crash-loops ([kuberay#1739](https://github.com/kuberay-project/kuberay/issues/1739)). A default Helm install does not enable the admission webhook, so nothing rejected the edit.

**Mechanism.** [kuberay#5132](https://github.com/kuberay-project/kuberay/pull/5132) adds a CEL transition rule to the RayCluster CRD that rejects removing a worker group. Adding groups, editing them in place and reordering them are still allowed, and removal through a RayService template is still allowed, because a RayService replaces the cluster instead of editing it. A CRD rule runs in the API server, so it protects default installs without a webhook. The longer note on all four KubeRay changes around worker group removal is [kuberay-worker-group-removal.md](kuberay-worker-group-removal.md).

**Numbers.** The rule was only installable with two bounds: `workerGroupSpecs` limited to 100 items and `groupName` to 63 characters. Without them the API server's cost estimate for the rule exceeds its per-expression limit and the CRD fails to install. envtest on Kubernetes 1.29 covers add, modify, reorder, a rejected removal, and an allowed removal through RayService. Open since 2026-08-12.

## 3. Clusters that are already broken: report orphaned Pods

**Problem.** Rejecting new removals does nothing for clusters that already have orphaned Pods. They hold nodes and GPUs and appear nowhere in the RayCluster status.

**Mechanism.** [kuberay#5143](https://github.com/kuberay-project/kuberay/pull/5143) makes the status calculation find Pods whose `ray.io/group` label no longer matches a group in the spec, and report them as an `OrphanedWorkerGroup` condition with the group names and Pod count, plus one warning event per transition into that state. It never deletes or changes the Pods. The condition clears when the group is restored or the Pods are gone.

**Numbers.** 215 lines added, two unit tests, behind the existing `RayClusterStatusConditions` feature gate. Another contributor verified it on a live k3s cluster with seven cases. Open since 2026-08-13.

## 4. Quota: keep it reserved until the cluster is gone

**Problem.** With Kueue managing quota for RayJobs, a RayJob that sets `shutdownAfterJobFinishes: true` and a nonzero `ttlSecondsAfterFinished` keeps its RayCluster and Pods running for the TTL after the job reports Complete or Failed. Kueue finished the Workload as soon as the job reported completion, so the quota was released while the Pods still held their nodes. The next admitted job then found its quota but not its capacity.

**Mechanism.** [kueue#17646](https://github.com/kubernetes-sigs/kueue/pull/17646) adds an alpha feature gate, `RayJobRetainQuotaUntilClusterShutdown`. With it, a finished RayJob is not reported as finished until its shutdown deadline (end time plus TTL, minus a clock skew tolerance) has passed. KubeRay deletes the cluster at that deadline, and the existing RayCluster watch requeues the RayJob, so the quota is released when the Pods go. In MultiKueue the gate is needed on the manager and the workers.

**Numbers.** 30 seconds of clock skew tolerance. The end-to-end specs run a RayJob with a 60 second TTL against the real KubeRay operator and fail if less than 10 seconds of the retention window remain when completion is observed. Open, under review.

## What the four have in common

Each check sits where the mistake is made, not where it is noticed. The memory limit lives in the store, the removal rule in the CRD, the orphan report in the status the operator already writes, the quota retention in the scheduler's notion of "finished". None of them asks a user to learn an invariant. When one fires, it says what happened in the place the user is already looking.

## Not covered

The memory numbers come from a single local head on macOS with one trivial task type; a real head with many task types and actors will differ, and resident memory is a proxy for what the store holds. The KubeRay and Kueue changes are tested with envtest, unit tests and the projects' e2e suites; I did not measure their effect on a production cluster for this post.
