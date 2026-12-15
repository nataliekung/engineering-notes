# How CUDA extension builds pick their parallelism inside a container

Compiling a CUDA extension runs many `nvcc` processes at once, and each one can take several GB. Inside a container, the tools that choose how many to run mostly look at the host, not at the container's limits. A pod with a memory limit on a large host can be killed by its own build. This note lists what each tool actually reads, as of the source on 2026-11-02.

## What each tool reads

| tool | CPU count | memory | override |
|---|---|---|---|
| ninja default `-j` | `GetProcessorCount()` + 2 (2 or 3 on one or two CPUs) | not considered | `-j` |
| ninja 1.12.1 | reads cgroup v1 CPU quota only | | |
| ninja 1.13.0 and later (PyPI `ninja` is 1.13.2) | also reads cgroup v2 `cpu.max` | | |
| `torch.utils.cpp_extension` | leaves it to ninja | not considered | `MAX_JOBS` |
| FlashInfer JIT (`flashinfer/jit/cpp_ext.py`) | leaves it to ninja | not considered | `MAX_JOBS` |
| vLLM `setup.py` | `os.sched_getaffinity(0)`, else `os.cpu_count()` | not considered | `MAX_JOBS`, `NVCC_THREADS` |
| flash-attn `setup.py` | `os.cpu_count() // 2` | `psutil.virtual_memory().available`, 5 GB per nvcc thread | `MAX_JOBS`, `NVCC_THREADS` |

Sources: [ninja.cc `GuessParallelism`](https://github.com/ninja-build/ninja/blob/master/src/ninja.cc), [util.cc](https://github.com/ninja-build/ninja/blob/master/src/util.cc) at the v1.12.1 and v1.13.0 tags, [cpp_extension.py `_get_num_workers`](https://github.com/pytorch/pytorch/blob/main/torch/utils/cpp_extension.py), [FlashInfer cpp_ext.py `_get_num_workers`](https://github.com/flashinfer-ai/flashinfer/blob/main/flashinfer/jit/cpp_ext.py), [vLLM setup.py](https://github.com/vllm-project/vllm/blob/main/setup.py), [flash-attn setup.py](https://github.com/Dao-AILab/flash-attention/blob/main/setup.py).

Three things follow from the table:

- `os.cpu_count()` and `sched_getaffinity` ignore a CPU quota. A pod limited to 16 CPUs on a 192-CPU host sees 192.
- `psutil.virtual_memory()` reports the host's memory inside a container ([psutil#2100](https://github.com/giampaolo/psutil/issues/2100), open since 2022). So the one tool that budgets memory, flash-attn, budgets against the host.
- Nothing in the table reads the cgroup memory limit. Recent ninja respects a CPU quota, but a pod with only a memory limit, or a quota on cgroup v1 with an older ninja, still gets one job per host CPU.

## When it bites

The worst case is a JIT build that starts at runtime, not at image build time. vLLM's GDN prefill backend on Hopper defaults to FlashInfer's kernel, which FlashInfer JIT-compiles at engine start when the kernel is not already in its JIT cache. If `MAX_JOBS` is unset, ninja picks the job count, and on a large host that can be close to two hundred parallel `nvcc` processes inside one serving or rollout container. The fixes being discussed for FlashInfer are in [flashinfer#3634](https://github.com/flashinfer-ai/flashinfer/issues/3634); of the three open PRs there, [#3665](https://github.com/flashinfer-ai/flashinfer/pull/3665) reads the cgroup memory limit.

For flash-attn I opened [flash-attention#3112](https://github.com/Dao-AILab/flash-attention/pull/3112): the automatic `MAX_JOBS` takes the cgroup v2 or v1 CPU quota and memory limit into account, and nothing changes without cgroup files. Against fake cgroup trees, a pod with a 16-CPU quota and a 33 GiB limit on a 192-CPU host with 1.4 TiB free goes from `MAX_JOBS=70` to `MAX_JOBS=1` with `NVCC_THREADS=4`.

vLLM has an open PR, [vllm#57625](https://github.com/vllm-project/vllm/pull/57625), that caps its default build parallelism by available memory. It reads `sysconf` and `os.sched_getaffinity(0)`, which describe the host, so unless the container pins CPUs, a build inside it sizes itself from every host core and the host's free memory. In [a comment there](https://github.com/vllm-project/vllm/pull/57625#issuecomment-7725282695) I measured the gap on a 4-CPU runner, in a container started with `--cpus=2 --memory=4g`: `os.cpu_count()` and psutil report 4 CPUs and 14.6 GiB, the cgroup files 2 CPUs and 4.0 GiB. I suggested applying the same cgroup cap there.

## What to do today

- Set `MAX_JOBS` (and `NVCC_THREADS` where the build reads it) explicitly in every image and every runtime environment that may compile, including the serving container, not only the build stage.
- Size it from the container's limits: `cpu.max` and `memory.max` under `/sys/fs/cgroup` on cgroup v2.
- Where a backend compiles at start-up and a prebuilt alternative exists, prefer the prebuilt one in memory-limited pods.

## Not covered

I read the sources; I did not measure peak memory per `nvcc` process. The 5 GB per thread figure is flash-attn's own estimate. Which ninja version a given environment uses depends on how it was installed.
