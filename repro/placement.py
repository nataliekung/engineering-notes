"""Where do helper actors land on a Ray cluster that also has another job's node?

Usage (macOS needs RAY_ENABLE_WINDOWS_OR_OSX_CLUSTER=1):
    uv run --with ray==2.48.0 python placement.py round_robin
    uv run --with ray==2.48.0 python placement.py job_resource
"""

import collections
import sys

import ray
from ray.cluster_utils import Cluster
from ray.util.scheduling_strategies import NodeAffinitySchedulingStrategy

JOB_RESOURCE = "job_a_node"
WORKERS = 8


@ray.remote(num_cpus=1)
class Worker:
    def node(self):
        return ray.get_runtime_context().get_node_id()


def round_robin():
    alive = [n["NodeID"] for n in ray.nodes() if n["Alive"] and n["Resources"].get("CPU", 0) > 0]
    return [
        Worker.options(scheduling_strategy=NodeAffinitySchedulingStrategy(alive[i % len(alive)], soft=True)).remote()
        for i in range(WORKERS)
    ]


def job_resource():
    return [Worker.options(resources={JOB_RESOURCE: 1e-4}).remote() for _ in range(WORKERS)]


def main(strategy):
    cluster = Cluster(initialize_head=True, head_node_args={"num_cpus": 0})
    job_nodes = [cluster.add_node(num_cpus=4, resources={JOB_RESOURCE: 1}) for _ in range(2)]
    other = cluster.add_node(num_cpus=4)
    ray.init(address=cluster.address)
    cluster.wait_for_nodes()
    label = {n.node_id: f"job-{i}" for i, n in enumerate(job_nodes)}
    label[other.node_id] = "other job"
    workers = strategy()
    nodes = ray.get([w.node.remote() for w in workers], timeout=120)
    print(strategy.__name__, dict(sorted(collections.Counter(label[n] for n in nodes).items())))
    ray.shutdown()
    cluster.shutdown()


if __name__ == "__main__":
    main({"round_robin": round_robin, "job_resource": job_resource}[sys.argv[1]])
