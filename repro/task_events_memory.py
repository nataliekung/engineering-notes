"""GCS resident memory after N finished tasks, with and without a large runtime_env.

Usage:
    uv run --with ray==2.48.0 python task_events_memory.py 0 20000
    uv run --with ray==2.48.0 python task_events_memory.py 20 20000
    RAY_task_events_max_num_task_in_gcs=5000 uv run --with ray==2.48.0 python task_events_memory.py 20 20000
"""

import subprocess
import sys
import time

import ray


def gcs_rss_mb():
    out = subprocess.run(["ps", "-axo", "rss=,command="], capture_output=True, text=True).stdout
    return sum(int(line.split()[0]) for line in out.splitlines() if "gcs_server" in line) / 1024


@ray.remote(num_cpus=1)
def step(i):
    return i


def main(config_kb, tasks):
    ray.init(num_cpus=8, include_dashboard=False)
    env = {"env_vars": {"TRAIN_CONFIG": "x" * (config_kb * 1024)}} if config_kb else {}
    ray.get(step.options(runtime_env=env).remote(0))
    time.sleep(3)
    before = gcs_rss_mb()
    for start in range(0, tasks, 2000):
        ray.get([step.options(runtime_env=env).remote(i) for i in range(start, min(tasks, start + 2000))])
    time.sleep(10)
    after = gcs_rss_mb()
    print(
        f"config_kb={config_kb} tasks={tasks} gcs_rss_before={before:.0f}MB after={after:.0f}MB "
        f"delta={after - before:.0f}MB per_task={(after - before) * 1024 / tasks:.1f}KB"
    )
    ray.shutdown()


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
