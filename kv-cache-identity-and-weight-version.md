# Reusable KV is only correct for the weights that computed it

vLLM's prefix cache finds reusable KV by block hash. A block's hash is computed from its tokens, its extra keys and the hash of the block before it; the first block chains from a constant, `NONE_HASH`. Nothing in that chain depends on the model weights. Inside one engine that is manageable, because RL frameworks reset the engine's prefix cache around a weight update. It stops being fine when several engines share a KV tier and their weights change at different times, which is the normal state of an RL job that updates its rollout replicas one at a time.

This post covers [vllm#73499](https://github.com/vllm-project/vllm/pull/73499), which puts the weight version at the root of the block-hash chain, the two review rounds that found edge cases in it, and a two-engine run on one H200.

## Problem

Several connectors share KV between engines and key it by block hash: the Mooncake store, the offloading tiers, a P2P tier. Take two engines, A and B, on weights v1. The trainer moves A to v2 first. B, still on v1, serves a prompt and writes its KV to the shared tier. A then serves the same prompt, computes the same block hashes, finds B's blocks, and decodes on KV that v1 computed. The output changes and nothing reports an error.

Clearing the cache around each update does not close this. For the Mooncake store connector the per-engine reset runs `remove_all` on the shared master, so one engine's update wipes every engine's KV. And an engine still on v1 can write the stale blocks back right after the clear. The proposal and this sequence are in [vllm#73201](https://github.com/vllm-project/vllm/issues/73201).

## Mechanism

**The version is part of the hash chain.** The first block of every request chains from `hash((NONE_HASH, "kv_epoch", epoch))` instead of `NONE_HASH`. Every later block hash depends on it, so every connector that keys KV by block hash is separated by weight version without a connector change. Engines on the same version compute identical hashes and keep sharing. With no epoch set, the root is `NONE_HASH` and hashes are exactly what they were. The epoch is not added to the extra keys, so the `extra_keys` field of the `BlockStored` KV event keeps its shape; `BlockStored` gets an optional `kv_epoch` field instead, omitted from the wire when unset.

**While the weights are changing, nothing is shared.** Any call that can change the weights (`start_weight_update`, `start_draft_weight_update`, `update_weights`, `reload_weights`, `reset_weights`, `load_model`, and sleep level 2) first switches the engine to a fresh random epoch. A half-updated engine therefore computes hashes no other engine can match. `set_weight_version(v)` commits `v` as the epoch only once no worker reports an incomplete update and no reload failed partway. This is fail closed: the cost of a mistake is a cache miss, not wrong output.

**Requests follow the epoch.** A request with no computed tokens (waiting, preempted, or hashed by the frontend) is re-hashed under the current epoch before its prefix lookup. A request that already holds KV keeps the hashes of the blocks it has computed and gets no new ones, because blocks it computes after the change are built on KV from before it.

## What review found

**Round one** ([reply](https://github.com/vllm-project/vllm/pull/73499#issuecomment-7635195707), commit `8ce8c6a`, 2026-12-11). Two reviewers found four gaps:

1. *An epoch change in the middle of a chunked prefill.* A prompt is hashed in full when the request is created. After the change the hasher stopped adding hashes, but the hashes already computed for the remaining chunks were still used, so those chunks were cached under v1 although they were computed on new weights reading old KV. That KV is a mix no engine on either version would produce, so it must not be cached under either. The hasher now drops hashes past the computed blocks, and the scheduler applies this to running requests as soon as the epoch changes.
2. *A `reload_weights` that fails partway* does not go through an update session, so no worker reports it as incomplete. A failed reload, reset or model load now marks the weights partial until a reload or a full update succeeds.
3. *A version set before the update completes* used to be dropped. It is now held and committed when the next update session finishes; a new update or reload discards it, since it named other weights.
4. *A draft-model-only update followed by the same version string* would bring back the old root while the draft KV had changed. After a draft update, the version committed before it is not committed again.

The epoch bookkeeping moved out of `EngineCore` into a `KVEpochTracker` that can be tested without an engine.

**Round two** ([reply](https://github.com/vllm-project/vllm/pull/73499#issuecomment-7713451994), commit `5095645`). A third reviewer traced the partial-prefill and connector paths on `8ce8c6a`, with a reproduction for the first case, and found two more:

5. *A version that comes back.* Block 0 is computed under v1, an update starts (random epoch), block 1 is computed on the changing weights, and the version is committed back to v1. Now the request's epoch equals the current one, so it resumed adding hashes, and block 1, mixed KV, was cached as v1. A request that computes KV across an epoch change is now marked (`Request.kv_epoch_mixed`) and gets no new hashes until it is recomputed from scratch, for example after preemption, whatever the epoch is by then.
6. *A connector that sees the frontend's hashes.* `Scheduler.add_request` called `connector.on_new_request` before the request was re-hashed, and the Mooncake store connector starts a prefetch by hash at that point. `add_request` now re-hashes first. The window was narrow, an epoch change between hashing on the input thread and `add_request`, because the request constructor already re-hashes under the epoch at that moment.

The chunked-prefill test fails without the hasher change, and both round-two tests fail on `8ce8c6a`.

## Numbers

Two engines on one H200 (driver 580.178.04, torch 2.14.0+cu132), `Qwen/Qwen3-0.6B`, `gpu_memory_utilization=0.3` each, prefix caching on, sharing an `OffloadingConnector` with one filesystem tier under the same directory. `main` is the wheel for the PR's base `53d09200ea`; the PR run is the same install with the PR's Python files copied over it. Prompts are 512 random token ids, greedy, 16 output tokens. "Hit" is engine A's `num_cached_tokens` for a prompt only engine B has served, so every hit comes from the shared tier. "v2" multiplies every `o_proj.weight` by 1.1 and then sets version `v2`.

1. A and B on v1. B serves P1, then A.
2. A on v2, B on v1. B serves P2, then A; A also serves P2 with a `cache_salt`, which forces a full recompute on A's own weights.
3. B moves to v2. B serves P3, then A.
4. A reloads its checkpoint weights with no version set, B stays on v2. B serves P4, then A, and again with a `cache_salt`.

| step | main | PR |
|---|---|---|
| 1, same version, hit | 512 | 512 |
| 2, mixed versions, hit | 512 | 0 |
| 2, output vs. fresh recompute | tokens differ | logprob difference 0.0 |
| 3, same version again, hit | 512 | 512 |
| 4, after reload, hit | 512 | 0 |
| 4, output vs. fresh recompute | tokens differ | logprob difference 0.0 |

Step 2 on engine A:

```
main, stale KV:  cached 512  tokens [198, 220, 16, 13, 15, 13, 15, 13, 15, 13, 15, 13, 15, 13, 15, 13]
main, recompute: cached 0    tokens [198, 220, 17, 15, 16, 22, 12, 15, 18, 12, 15, 16, 220, 16, 15, 25]
PR:              cached 0    tokens [198, 220, 17, 15, 16, 22, 12, 15, 18, 12, 15, 16, 220, 16, 15, 25]
```

On `main`, A loads all 512 prompt tokens of KV computed under the other weights and produces different tokens. On the PR it misses and matches the recompute. Steps 1 and 3 show that engines on the same version still share. In step 3, A's output on loaded KV matches B's for 15 of 16 tokens on both `main` and the PR, so that one-token difference is not about versions.

**This run was on the first commit, `12ca8a8`. I have not re-run it after either review round.** The review fixes change when hashes are dropped and committed, not how the root is computed, but that is an argument, not a measurement.

Tests, CPU only, macOS, from a source checkout without the compiled extension:

| | |
|---|---|
| `tests/v1/core/test_kv_epoch.py` | 21 passed after round one, 23 after round two |
| Root change reverted | 4 of the new tests fail |
| `tests/v1/core`, `tests/v1/kv_offload`, `tests/v1/engine/test_engine_core.py` | the same 662 tests fail before and after each round (they need a device or the compiled extension); round one passes 7 more, round two 2 more, the new tests |

## What it costs

After every update, KV in the shared tier from the old version misses once; it was never safe to reuse. Nothing is shared while weights change. A component that recomputes block hashes from token ids, such as a prefix-aware router, needs `kv_epoch` from the KV events to derive the first block's parent. Prompts hashed by the frontend chain from `NONE_HASH`, so the engine re-hashes them once a version is set.

## Not covered

The GPU run predates both review rounds. The Rust frontend change that forwards `kv_epoch` over gRPC was not compiled locally. Connectors that key KV by something other than block hashes (LMCache, FlexKV, HF3FS) are not changed. Weights changed through a custom worker method are not detected; the caller sets a version once the weights are in place, which is the existing contract. Another open PR, [vllm#73863](https://github.com/vllm-project/vllm/pull/73863), adds a fast path to the block hasher that chains from `NONE_HASH`; whichever lands second needs the epoch root on that path too. As of 2026-12-14 the PR is open with no approving review.
