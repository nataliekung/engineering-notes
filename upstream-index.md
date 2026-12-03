# Upstream contributions

Status as of 2026-11-02. "Open" means rebased on the current default branch and mergeable, waiting on maintainer review.

## Ray

| item | type | opened | status |
|---|---|---|---|
| [#66073](https://github.com/ray-project/ray/pull/66073) Do not FATAL when an actor is missing its task spec on GCS init | PR, C++ core (GCS) | 2026-09 | merged 2026-09-23; released in ray-2.60.0 (2026-11-04) |
| [#65405](https://github.com/ray-project/ray/pull/65405) Return structured 503 when job logs are unavailable | PR, dashboard jobs | 2026-08-12 | open, approved by three reviewers, rebased on master 2026-10-30 |
| [#65402](https://github.com/ray-project/ray/issues/65402) Logs endpoint returns 500 after a completed job's worker node is removed | issue with two-node repro | 2026-08-11 | open |
| [#68075](https://github.com/ray-project/ray/pull/68075) Bound the task event store by bytes, not only by event count | PR, dashboard-head task event store | 2026-11-11 | open, no review yet (as of 2026-12-02) |
| [#68076](https://github.com/ray-project/ray/pull/68076) Bound the GCS task event store by bytes, not only by event count | PR, C++ core (GCS), stacked on #68075 | 2026-11-11 | open, no review yet (as of 2026-12-02) |

## KubeRay

| item | type | opened | status |
|---|---|---|---|
| [#5132](https://github.com/ray-project/kuberay/pull/5132) Reject worker group removal in default installs | PR, CRD CEL rule | 2026-08-12 | open, no maintainer review |
| [#5143](https://github.com/ray-project/kuberay/pull/5143) Surface orphaned worker group Pods via status condition and event | PR, controller | 2026-08-13 | open, no maintainer review |
| [#5144](https://github.com/ray-project/kuberay/pull/5144) Validate that worker group names are valid label values | PR, validation | 2026-08-13 | open, no maintainer review |
| [#5142](https://github.com/ray-project/kuberay/issues/5142) Safe worker group removal via pre-deletion Ray node draining | proposal | 2026-08-13 | open, one comment |

## verl

| item | type | opened | status |
|---|---|---|---|
| [#7330](https://github.com/verl-project/verl/pull/7330) Finalize nsys capture range in continuous profiling | PR | 2026-08-09 | open |
| [#7343](https://github.com/verl-project/verl/pull/7343) Keep loop workers on the job's node group | PR | 2026-08-10 | open |
| [#7366](https://github.com/verl-project/verl/pull/7366) Surface bucketed receiver failures | PR, weight transfer | 2026-08-12 | open |
| [#7382](https://github.com/verl-project/verl/pull/7382) Fail fast when a rollout server actor is unschedulable | PR, rollout | 2026-08-13 | open |
| [#7399](https://github.com/verl-project/verl/pull/7399) Remove invalid `super().__post_init__()` in `RewardManagerConfig` | PR, config | 2026-08-13 | open |
| [#7405](https://github.com/verl-project/verl/issues/7405) Optional fail-fast detector for degenerate "no learning signal" runs | RFC | 2026-08-14 | open |
| [#8156](https://github.com/verl-project/verl/pull/8156) Create `BaseTool` instances once per trajectory and release them when it ends | PR, tool rollout | 2026-10-08 | open |
| [#8340](https://github.com/verl-project/verl/pull/8340) Size TransferQueue storage units from `trainer.nnodes` | PR, trainer config | 2026-10-22 | open |

## Kueue

| item | type | opened | status |
|---|---|---|---|
| [#17646](https://github.com/kubernetes-sigs/kueue/pull/17646) Keep a RayJob's quota reserved while its RayCluster is retained | PR, RayJob integration, fixes [#16985](https://github.com/kubernetes-sigs/kueue/issues/16985) | 2026-10-22 | open, in review |

## vLLM

| item | type | date | status |
|---|---|---|---|
| [RFC #37003](https://github.com/vllm-project/vllm/issues/37003) Context-Aware KV-Cache Retention API | comment offering a block-level retention prototype (`retention_deadline_ns`, `retain()`, `popleft_evictable()`) as a draft PR | 2026-10-07 | waiting on the RFC authors so the work does not duplicate theirs |

## Added 2026-10-29

| item | type | status |
|---|---|---|
| [Ascend/TransferQueue#206](https://github.com/Ascend/TransferQueue/pull/206) `TQ_RAY_NAMESPACE` to keep concurrent jobs' controllers apart | PR | merged 2026-10-30 |
| [Ascend/TransferQueue#207](https://github.com/Ascend/TransferQueue/issues/207) Make the CPU reservation of the controller and storage units configurable | issue with a local measurement | open |
| [pytorch#202681](https://github.com/pytorch/pytorch/issues/202681) `as_nested_tensor` picks the ragged dim from the data; equal-length inputs get dim 1 | issue with CPU repro | open |
| [pytorch#197765](https://github.com/pytorch/pytorch/issues/197765#issuecomment-6511966004) A pip-only CUDA 13 tree as `CUDA_HOME` for extension builds | comment | open thread |
| [flash-attention#3112](https://github.com/Dao-AILab/flash-attention/pull/3112) Cap the automatic `MAX_JOBS` by the container's cgroup CPU and memory limits | PR | open |
| [verl#8445](https://github.com/verl-project/verl/pull/8445) Correct the legacy trainer deprecation message | PR | closed |
| [verl#8446](https://github.com/verl-project/verl/pull/8446) Install a transformers version vLLM 0.24.0 accepts in `Dockerfile.stable.vllm` | PR | closed |
| [verl#8447](https://github.com/verl-project/verl/issues/8447) `setup.py` extras dropped by `pyproject.toml`; docs still use `.[trtllm]` | issue | open |
| [verl#7899](https://github.com/verl-project/verl/issues/7899#issuecomment-6504217618) TransferQueue write sites of the equal-length mRoPE layout | comment with a run of the packing function | open thread |
| [flashinfer#3634](https://github.com/flashinfer-ai/flashinfer/issues/3634#issuecomment-6504298371) Unset `MAX_JOBS` JIT build in a memory-limited container | comment | open thread |
| [flash-attention#2638](https://github.com/Dao-AILab/flash-attention/issues/2638#issuecomment-6497707174) flash-attn 2.8.3 builds against torch 2.11 and CUDA 13.0 for sm90 | comment | open thread |
