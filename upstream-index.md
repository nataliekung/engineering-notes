# Upstream contributions

Status as of 2026-12-14, from the GitHub API. "Open" means not merged and not closed. "No human review" means no review and no comment from anyone but me and the bots.

## Ray

| item | type | opened | status |
|---|---|---|---|
| [#66073](https://github.com/ray-project/ray/pull/66073) Do not FATAL when an actor is missing its task spec on GCS init | PR, C++ core (GCS) | 2026-09 | merged 2026-09-23; released in ray-2.60.0 (2026-11-04) |
| [#65405](https://github.com/ray-project/ray/pull/65405) Return structured 503 when job logs are unavailable | PR, dashboard jobs | 2026-08-12 | open, approved by three reviewers (2026-08-13, 2026-08-14, 2026-10-22), not merged |
| [#65402](https://github.com/ray-project/ray/issues/65402) Logs endpoint returns 500 after a completed job's worker node is removed | issue with two-node repro | 2026-08-11 | open |
| [#68075](https://github.com/ray-project/ray/pull/68075) Bound the task event store by bytes, not only by event count | PR, dashboard-head task event store | 2026-11-11 | open, no human review |
| [#68076](https://github.com/ray-project/ray/pull/68076) Bound the GCS task event store by bytes, not only by event count | PR, C++ core (GCS), stacked on #68075 | 2026-11-11 | open as a draft, no human review |
| [#65692](https://github.com/ray-project/ray/issues/65692#issuecomment-7725274688) Bounded retention for finished driver job metadata | comment: two GCS constraints, an eviction filter, two manual cleanups, and an offer to implement; see [ray-finished-job-retention.md](ray-finished-job-retention.md) | 2026-12-15 | issue open; no reply yet |

## KubeRay

The repository moved from `ray-project/kuberay` to `kuberay-project/kuberay`; old links redirect.

| item | type | opened | status |
|---|---|---|---|
| [#5132](https://github.com/kuberay-project/kuberay/pull/5132) Reject worker group removal in default installs | PR, CRD CEL rule | 2026-08-12 | open; first maintainer review 2026-12-14, addressed the same day |
| [#5143](https://github.com/kuberay-project/kuberay/pull/5143) Surface orphaned worker group Pods via status condition and event | PR, controller | 2026-08-13 | open; first maintainer review 2026-12-14, addressed the same day |
| [#5144](https://github.com/kuberay-project/kuberay/pull/5144) Validate that worker group names are valid label values | PR, validation | 2026-08-13 | open, no human review |
| [#5142](https://github.com/kuberay-project/kuberay/issues/5142) Safe worker group removal via pre-deletion Ray node draining | proposal | 2026-08-13 | open, one comment |

## verl

| item | type | opened | status |
|---|---|---|---|
| [#7330](https://github.com/verl-project/verl/pull/7330) Finalize nsys capture range in continuous profiling | PR | 2026-08-09 | open, no human review |
| [#7343](https://github.com/verl-project/verl/pull/7343) Keep loop workers on the job's node group | PR | 2026-08-10 | open, no human review |
| [#7366](https://github.com/verl-project/verl/pull/7366) Surface bucketed receiver failures | PR, weight transfer | 2026-08-12 | open, no human review; second round (abort a receiver that is only late) pushed 2026-12-15 UTC, see [timeout-is-not-failure.md](timeout-is-not-failure.md) |
| [#7382](https://github.com/verl-project/verl/pull/7382) Fail fast when a rollout server actor is unschedulable | PR, rollout | 2026-08-13 | open, no human review |
| [#7399](https://github.com/verl-project/verl/pull/7399) Remove invalid `super().__post_init__()` in `RewardManagerConfig` | PR, config | 2026-08-13 | open, no human review |
| [#7405](https://github.com/verl-project/verl/issues/7405) Optional fail-fast detector for degenerate "no learning signal" runs | RFC | 2026-08-14 | open; implemented as draft PR [#9266](https://github.com/verl-project/verl/pull/9266) (2026-12-15) |
| [#8156](https://github.com/verl-project/verl/pull/8156) Create `BaseTool` instances once per trajectory and release them when it ends | PR, tool rollout | 2026-10-08 | open, no human review |
| [#8340](https://github.com/verl-project/verl/pull/8340) Size TransferQueue storage units from `trainer.nnodes` | PR, trainer config | 2026-10-22 | open, one comment from another contributor, no review |
| [#9010](https://github.com/verl-project/verl/issues/9010) A standalone teacher is idle about 90% of the step in v1 sync on-policy distillation; why was colocate mode removed? | issue with step-phase timings and an offer to add an opt-in colocate mode | 2026-12-03 | open, no replies |
| [#9260](https://github.com/verl-project/verl/issues/9260) Unbounded waits in NCCL/HCCL/delta/NIXL weight sync: one side's failure hangs the other | issue with code references and a proposal (progress-based deadline, sender abort, bounded collective wait), offering a PR for the NCCL engine first | 2026-12-15 | open, no replies; NCCL part filed as draft PR [#9265](https://github.com/verl-project/verl/pull/9265) (2026-12-15) |

## verl hardware plugin (Neuron)

The AWS team stages Neuron changes in a fork's `neuron-staging` branch and upstreams them monthly. At their request, both PRs below are also open against that branch.

| item | type | opened | status |
|---|---|---|---|
| [#230](https://github.com/verl-project/verl-hardware-plugin/pull/230) LoRA adapters on the TorchTitan actor with adapter-only sync to the vLLM-Neuron rollout | PR, weight sync | 2026-12-08 | open; changes requested 2026-12-15 for a CPU test fixture |
| [#233](https://github.com/verl-project/verl-hardware-plugin/pull/233) Sync NIXL weights between trainer and rollout on separate hosts | PR, weight sync | 2026-12-08 | open, no review; CPU tests only, no two-host hardware run yet |
| [staging #17](https://github.com/amazon-contributing/upstream-to-verl-hardware-plugin/pull/17) #230 against `neuron-staging` | PR | 2026-12-14 | open, no review |
| [staging #18](https://github.com/amazon-contributing/upstream-to-verl-hardware-plugin/pull/18) #233 against `neuron-staging` | PR | 2026-12-14 | open, no review |

## Kueue

| item | type | opened | status |
|---|---|---|---|
| [#17646](https://github.com/kubernetes-sigs/kueue/pull/17646) Keep a RayJob's quota reserved while its RayCluster is retained | PR, RayJob integration, fixes [#16985](https://github.com/kubernetes-sigs/kueue/issues/16985) | 2026-10-22 | open; received `lgtm` on 2026-11-19 and 2026-12-07, each removed by a later push (last on 2026-12-13); waiting for a new `lgtm` and approval |

## vLLM

| item | type | date | status |
|---|---|---|---|
| [#73499](https://github.com/vllm-project/vllm/pull/73499) Key reusable KV by weight version, implementing RFC [#73201](https://github.com/vllm-project/vllm/issues/73201) | PR, core (prefix cache, engine) | 2026-12-11 | open; two review rounds addressed (replies 2026-12-11 and 2026-12-14), no approval yet; see [kv-cache-identity-and-weight-version.md](kv-cache-identity-and-weight-version.md) |
| [RFC #64374](https://github.com/vllm-project/vllm/issues/64374) Bounded, retryable NCCL weight updates | comments proposing a progress-based deadline (2026-11-03, 2026-11-05) and [taking on part 1](https://github.com/vllm-project/vllm/issues/64374#issuecomment-7635219788), the dense NCCL timeout (2026-12-11) | 2026-11-03 | RFC open; part 1 filed as draft PR [#74561](https://github.com/vllm-project/vllm/pull/74561) (2026-12-15) |
| [#57625](https://github.com/vllm-project/vllm/pull/57625#issuecomment-7725282695) Cap default build parallelism by available memory in `setup.py` (another contributor's PR) | comment: the cap reads host `sysconf` and `sched_getaffinity`, so a build in a container still sees every host core and the host's free memory; a runner measurement of the gap, and an offer to apply the cgroup cap from flash-attention#3112 | 2026-12-15 | PR open; no reply yet |
| [RFC #37003](https://github.com/vllm-project/vllm/issues/37003) Context-Aware KV-Cache Retention API | comment offering a block-level retention prototype (`retention_deadline_ns`, `retain()`, `popleft_evictable()`) as a draft PR | 2026-10-07 | no PR from me; another contributor's [#38514](https://github.com/vllm-project/vllm/pull/38514) implements the RFC's `kv.retain` and is open |

## SGLang

| item | type | date | status |
|---|---|---|---|
| [#58360](https://github.com/sgl-project/sglang/pull/58360) Fail closed after an online weight load fails part-way, part 1 of [#56830](https://github.com/sgl-project/sglang/issues/56830) | PR, draft (weight updater, scheduler session) | 2026-12-15 | open, draft; no human review yet |

## Added 2026-10-29

| item | type | status |
|---|---|---|
| [Ascend/TransferQueue#206](https://github.com/Ascend/TransferQueue/pull/206) `TQ_RAY_NAMESPACE` to keep concurrent jobs' controllers apart | PR | merged 2026-10-30 |
| [Ascend/TransferQueue#207](https://github.com/Ascend/TransferQueue/issues/207) Make the CPU reservation of the controller and storage units configurable | issue with a local measurement | closed as completed |
| [pytorch#202681](https://github.com/pytorch/pytorch/issues/202681) `as_nested_tensor` picks the ragged dim from the data; equal-length inputs get dim 1 | issue with CPU repro | open |
| [pytorch#197765](https://github.com/pytorch/pytorch/issues/197765#issuecomment-6511966004) A pip-only CUDA 13 tree as `CUDA_HOME` for extension builds | comment | open thread |
| [flash-attention#3112](https://github.com/Dao-AILab/flash-attention/pull/3112) Cap the automatic `MAX_JOBS` by the container's cgroup CPU and memory limits | PR | open, no human review |
| [verl#8445](https://github.com/verl-project/verl/pull/8445) Correct the legacy trainer deprecation message | PR | closed |
| [verl#8446](https://github.com/verl-project/verl/pull/8446) Install a transformers version vLLM 0.24.0 accepts in `Dockerfile.stable.vllm` | PR | closed |
| [verl#8447](https://github.com/verl-project/verl/issues/8447) `setup.py` extras dropped by `pyproject.toml`; docs still use `.[trtllm]` | issue | closed as completed |
| [verl#7899](https://github.com/verl-project/verl/issues/7899#issuecomment-6504217618) TransferQueue write sites of the equal-length mRoPE layout | comment with a run of the packing function | issue closed as completed |
| [flashinfer#3634](https://github.com/flashinfer-ai/flashinfer/issues/3634#issuecomment-6504298371) Unset `MAX_JOBS` JIT build in a memory-limited container | comment | open thread |
| [flash-attention#2638](https://github.com/Dao-AILab/flash-attention/issues/2638#issuecomment-6497707174) flash-attn 2.8.3 builds against torch 2.11 and CUDA 13.0 for sm90 | comment | open thread |
