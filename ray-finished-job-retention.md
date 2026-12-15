# Bounding Ray's finished-job table without breaking detached actors

Ray's GCS keeps a `JobTableData` record for every driver that has ever run, for the life of the cluster. Destroyed actors, dead nodes and dead workers are already bounded by count; finished jobs are not. On a long-running cluster that runs many short drivers, the job table grows with the total number of jobs ever run, and with it the external Redis, the time a GCS restart spends loading the table, and the cost of every `GetAllJobInfo` call, which reads the whole table before applying a limit. [ray#65692](https://github.com/ray-project/ray/issues/65692) proposes a count limit.

This post covers why the first implementation was withdrawn, the two places in the GCS that any retention policy has to respect, the eviction rule I proposed in the issue, and what applying that rule by hand did to a cluster. It is a proposal; there is no PR yet.

## Problem

The issue's author opened [ray#65693](https://github.com/ray-project/ray/pull/65693) with a count limit that evicts the oldest finished jobs and pins records still referenced by live actors. They closed it on 2026-10-22, writing that finished-job metadata can still be needed by detached actors and recovery paths, and that the implementation did not fully protect in-flight creation and GCS failover.

The reason is that a finished job's record is not only history. A detached actor outlives the driver that created it, and the GCS still looks up the creator job's configuration on its behalf. On master at `b803b73f73`, two places make that concrete:

1. `GcsJobManager::GetJobConfig` asserts that the job's configuration is in its cache (`RAY_CHECK` at `src/ray/gcs/gcs_job_manager.cc:475`). The placement group manager calls it to resolve the creator job's namespace (`src/ray/gcs/gcs_server.cc:1039-1041`). If a finished job is evicted while one of its detached actors is alive, and that actor later creates a placement group, the check fails and the GCS process exits.
2. `ClearJobInfos` never removes the cached configuration: the erase at `gcs_job_manager.cc:240` is commented out, with a note that it broke a detached-actor test under GCS fault tolerance. So deleting job records from storage frees GCS memory only after a restart. Eviction has to drop the cached configuration in the same step, and only when nothing can look it up again.

## Mechanism

The rule I [proposed in the issue](https://github.com/ray-project/ray/issues/65692#issuecomment-7725274688): a finished job may be evicted only when

- it ended more than a configurable time ago,
- no actor with that job id is in a state other than `DEAD`, and
- no placement group with that job id is in a state other than `REMOVED`.

The count limit from the issue then applies to the jobs that pass this filter, oldest first. The time condition leaves room for creation that is still in flight when the job ends; the actor and placement group conditions cover the lookup above. Eviction deletes the stored record and the cached configuration together.

I offered to implement the count limit with this filter, with tests for a detached actor that creates a placement group after its job is evicted and for eviction across a GCS restart, and asked the issue's author whether they plan to continue.

## Numbers

Before proposing it, I applied this filter by hand twice to a long-running cluster with a Redis-backed GCS. These figures are the ones in the issue comment:

| | |
|---|---|
| First pass, records removed | 296 |
| After the first pass | the GCS restarted cleanly with 1,198 actors and 154 placement groups of removed jobs still in its tables; a new job that created a placement group and an actor succeeded; job ids continued from the job counter with no reuse |
| Second pass, after a head restart had been OOM-killed repeatedly | 11,445 of 12,179 records removed, about 200 MB in Redis; the head stayed up afterwards |
| `GetAllJobInfo` calls in the first 40 s of that restart | about 200, each reading the whole table |

The last row is the reason I find most convincing for bounding the table at all: the cost of a restart is not only loading the table once, but also every client asking for all of it while the GCS comes back.

## Not covered

This was a manual cleanup against the GCS storage, not code in Ray, and it was not run under Ray's test suite. The first pass shows that the GCS restarts with dead actors and removed placement groups whose job records are gone. It does not exercise the two cases the proposed tests are for: a detached actor that creates a placement group after its job's eviction is considered, and eviction across a GCS restart. The time threshold has no tested default. Ray Jobs API submission metadata lives in InternalKV and is not part of this; the issue covers only core `JobTableData` records. As of 2026-12-15 the issue is open and the scope question to its author is unanswered.
