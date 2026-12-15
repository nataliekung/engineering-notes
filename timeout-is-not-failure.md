# A timeout is not a failure: aborting a receiver that is only slow

When the trainer and vLLM share a node, verl hands new weights to vLLM in buckets over a ZeroMQ REQ/REP pair: the sender sends one bucket's metadata, the receiver loads the bucket and replies, and only then does the sender send the next one. [verl#7366](https://github.com/verl-project/verl/pull/7366) first made that exchange fail instead of hang: the receiver sends its exception back as the reply, and every wait for a reply is bounded, 30 seconds by default. That first round is described in [rl-job-placement-and-weight-transfer.md](rl-job-placement-and-weight-transfer.md).

This post is about the second round, commit `9ec8d77` (2026-12-15 UTC), and the mistake it fixes: treating a receiver that missed the timeout as if it were gone.

## Problem

After round one, a sender that timed out waiting for a reply marked the receiver as gone, the same state used for a receiver that reported an error or never connected. A gone receiver gets no abort message, so the sender raised and closed its socket.

A receiver that misses the timeout is usually not gone. It is still loading a large bucket. When it finishes, it sends the late reply, goes back to the top of its loop and calls `recv` for the next message, which never comes. That loop runs inside vLLM's weight-update RPC (`update_weights_from_ipc`), so the rollout server is stuck in the RPC while the trainer has already raised. The automated reviewer on the PR pointed this out with a probe of the sequence; it was right.

The obvious fix, sending the abort anyway, does not work with a plain REQ socket. REQ enforces strict alternation: after a send it must receive before it can send again. A sender whose reply is overdue cannot send anything:

```
== strict REQ
  sender: no ack within 500 ms
  sender: abort send failed: Operation cannot be accomplished in current state
  receiver: late ack sent
  receiver: still blocked after 4.5 s
```

## Mechanism

**A third state.** A reply timeout now marks the receiver as late, not gone. Gone still means the receiver reported its own error or never accepted the first message, and those get no abort. A late receiver gets one.

**`REQ_RELAXED` and `REQ_CORRELATE`.** `REQ_RELAXED` lets a REQ socket send a new request without receiving the reply to the previous one. That alone is not enough: the late reply to the old request still arrives, and the sender reads it as the answer to the abort. `REQ_CORRELATE` tags each request with an id and drops replies whose id does not match the latest request. With both, the sender sends the abort right away; the receiver finishes its bucket, sends the late reply (dropped on arrival), reads the abort, raises `weight sender aborted the transfer`, and returns from the RPC.

**Wait with `recv(NOBLOCK)`.** With `REQ_CORRELATE`, `poll` reports the socket readable when the stale reply arrives, before the reply is dropped. A blocking `recv` after that `poll` waits for the next message with no bound, which is the hang this change removes. The sender therefore polls with the remaining time, then tries `recv(NOBLOCK)`, and goes back to polling if nothing was there.

**The timeout has an upper limit.** The configured timeout, `rollout.checkpoint_engine.update_weights_ack_timeout_seconds`, is converted to milliseconds and passed to ZMQ's `SNDTIMEO`, which is a signed 32-bit integer. The largest accepted value is 2,147,483,647 ms, about 24.9 days; one more and `setsockopt` raises `OverflowError` at the start of a weight update. The config now rejects values above 2147483.647 seconds when it is constructed, and states the limit next to the field.

## The same idea in vLLM

vLLM's RFC for bounded NCCL weight updates, [vllm#64374](https://github.com/vllm-project/vllm/issues/64374), has the same shape. A deadline that fires says a peer made no progress for some time; it cannot say whether the peer is slow or dead, so what happens after it fires has to be safe for both. In the RFC, detection (a timeout) and recovery (abort, rollback, retry) are separate parts. [My comment there](https://github.com/vllm-project/vllm/issues/64374#issuecomment-6598400007) proposed measuring the deadline from the last progress instead of from the start of the update: the packed broadcast completes one 1 GiB buffer at a time, with two buffers by default, so a deadline reset on each completed buffer bounds one buffer's work for any model size. I [took on](https://github.com/vllm-project/vllm/issues/64374#issuecomment-7635219788) that detection part for the dense NCCL path; there is no PR for it yet.

## Numbers

`repro/req_relaxed_abort.py` runs a REP receiver in a thread that takes 1.5 s to answer the first message, against a sender with a 500 ms timeout. libzmq 4.3.5, with pyzmq 26.4.0 and 27.3.0, same output on both:

```
== REQ_RELAXED only
  sender: read {'ack': 0} after 1.0 s, poll woke 1x

== REQ_RELAXED + REQ_CORRELATE
  sender: read {'abort_ack': True} after 1.0 s, poll woke 1x

== REQ_RELAXED + REQ_CORRELATE, 1 s between late ack and abort reply
  sender: poll woke at 1.0 s, recv(NOBLOCK) found nothing
  sender: read {'abort_ack': True} after 2.0 s, poll woke 2x

== SNDTIMEO range
  SNDTIMEO=2147483647: accepted
  SNDTIMEO=2147483648: OverflowError: value too large to convert to int
```

Times are measured from the moment the abort is sent. With `REQ_RELAXED` alone the sender takes the stale reply for the abort's answer. With both options it reads the right reply. The third case is the reason for `recv(NOBLOCK)`: `poll` woke for a reply that was then dropped, and a blocking `recv` at that point would have waited for the next message.

The PR's new test, `test_cpu_receiver_that_misses_the_ack_timeout_is_aborted_instead_of_left_waiting`, runs a sender and a receiver in two processes over shared memory, with a 5 s timeout and a receiver that holds the first bucket for 6 s:

| | before (`b08f5fe`) | after (`9ec8d77`) |
|---|---|---|
| Sender | `timed out waiting 5000ms for weight receiver acknowledgement (intermediate bucket)` | the same error |
| Sender process exits, from receiver start | 7.8 s | 8.7 s (it waits for the abort's reply) |
| Receiver | still blocked 30 s after the sender exited | raises `weight sender aborted the transfer`, exits with the sender |
| CPU test files for the transfer and its config | 18 passed | 22 passed |

The first three rows come from running the new test's sender and receiver against each commit in a small script, with a 30 s wait on the receiver. The last row is each commit's own two test files.

## Not covered

All of this is CPU and shared memory on macOS; CUDA IPC and a full vLLM run were not exercised. It covers only the colocated path. When the trainer and the rollout replicas are on different GPUs, verl's NCCL, HCCL, delta and NIXL checkpoint engines have the same kind of unbounded waits, on the bucket metadata and on the broadcast; [verl#9260](https://github.com/verl-project/verl/issues/9260) proposes a progress-based deadline and a sender abort there, and has no code yet. The new test gives each process 10 s to exit, and the sender needed 8.7 s in my run. In three runs of the two test files on a loaded laptop the new test hit that limit once; run alone it passed three times out of three. The margin may need widening. The timeout still has to cover the slowest bucket: a receiver that needs longer is aborted, now cleanly instead of being left blocked. As of 2026-12-14 the PR is open and has no human review.
