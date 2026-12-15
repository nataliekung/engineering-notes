"""A ZMQ REQ sender whose reply is late: what it can still send, and what it reads back.

The receiver (a REP socket in a thread) takes SLOW_S to answer the first message, longer
than the sender's ACK timeout. The sender then tries to send an abort marker.

Usage:
    uv run --with pyzmq python req_relaxed_abort.py
"""

import threading
import time

import zmq

ADDR = "inproc://weights"
ACK_TIMEOUT_MS = 500
SLOW_S = 1.5


def receiver(ctx, log, gap_s):
    sock = ctx.socket(zmq.REP)
    sock.connect(ADDR)
    msg = sock.recv_pyobj()
    time.sleep(SLOW_S)
    sock.send_pyobj({"ack": msg["bucket"]})
    log.append(("receiver", "late ack sent"))
    nxt = sock.recv_pyobj()
    log.append(("receiver", f"next message: {nxt}"))
    time.sleep(gap_s)
    sock.send_pyobj({"abort_ack": True})
    sock.close()


def run(relaxed, correlate, gap_s=0.0):
    ctx = zmq.Context()
    sock = ctx.socket(zmq.REQ)
    sock.setsockopt(zmq.LINGER, 0)
    if relaxed:
        sock.setsockopt(zmq.REQ_RELAXED, 1)
    if correlate:
        sock.setsockopt(zmq.REQ_CORRELATE, 1)
    sock.bind(ADDR)
    log = []
    t = threading.Thread(target=receiver, args=(ctx, log, gap_s), daemon=True)
    t.start()

    sock.send_pyobj({"bucket": 0})
    if sock.poll(ACK_TIMEOUT_MS):
        log.append(("sender", "ack in time"))
    else:
        log.append(("sender", f"no ack within {ACK_TIMEOUT_MS} ms"))
    try:
        sock.send_pyobj({"abort": True}, flags=zmq.NOBLOCK)
        log.append(("sender", "abort sent"))
    except zmq.ZMQError as exc:
        log.append(("sender", f"abort send failed: {exc}"))
        sock.close()
        t.join(SLOW_S + 3)
        log.append(("receiver", "exited" if not t.is_alive() else f"still blocked after {SLOW_S + 3:.1f} s"))
        return log

    start = time.monotonic()
    woke = 0
    deadline = start + 5
    while time.monotonic() < deadline:
        if not sock.poll(int((deadline - time.monotonic()) * 1000)):
            log.append(("sender", "no reply within 5 s"))
            break
        woke += 1
        try:
            reply = sock.recv_pyobj(flags=zmq.NOBLOCK)
            log.append(("sender", f"read {reply} after {time.monotonic() - start:.1f} s, poll woke {woke}x"))
            break
        except zmq.Again:
            log.append(("sender", f"poll woke at {time.monotonic() - start:.1f} s, recv(NOBLOCK) found nothing"))
    t.join(5)
    log.append(("receiver", "exited" if not t.is_alive() else "still blocked"))
    sock.close()
    return log


def main():
    print("zmq", zmq.zmq_version(), "pyzmq", zmq.__version__)
    cases = [
        ("strict REQ", dict(relaxed=False, correlate=False)),
        ("REQ_RELAXED only", dict(relaxed=True, correlate=False)),
        ("REQ_RELAXED + REQ_CORRELATE", dict(relaxed=True, correlate=True)),
        ("REQ_RELAXED + REQ_CORRELATE, 1 s between late ack and abort reply",
         dict(relaxed=True, correlate=True, gap_s=1.0)),
    ]
    for name, kw in cases:
        print(f"\n== {name}")
        for who, line in run(**kw):
            print(f"  {who}: {line}")

    print("\n== SNDTIMEO range")
    sock = zmq.Context.instance().socket(zmq.REQ)
    for ms in (2**31 - 1, 2**31):
        try:
            sock.setsockopt(zmq.SNDTIMEO, ms)
            print(f"  SNDTIMEO={ms}: accepted")
        except (OverflowError, zmq.ZMQError) as exc:
            print(f"  SNDTIMEO={ms}: {type(exc).__name__}: {exc}")
    sock.close()


if __name__ == "__main__":
    main()
