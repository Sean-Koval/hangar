# What hangar-envd saves

What a sandbox call costs through [hangar-envd](../envd.md) and through the provider's own exec: measured on Docker, estimated for Kubernetes.

## Docker, measured

The same sandbox and the same provider calls, before (`docker exec`) and after (hangar-envd). The numbers are from `scripts/bench/sandbox.py --phases envd --runs 10` on a 2-vCPU VM, with the sandbox limited to 1 CPU (`bench/results/2026-10-13-envd-docker.json`).

| Call | docker exec p50 / p95 | hangar-envd p50 / p95 |
| --- | --- | --- |
| `exec("true")` (`timeout … bash -lc true`) | 73.6 / 87.8 ms | **7.4 / 8.3 ms** |
| write 64 KiB | 4.4 / 7.6 ms | 2.0 / 5.3 ms |
| read 64 KiB | 5.1 / 6.4 ms | 1.3 / 1.7 ms |
| write 1 MiB | 6.0 / 8.3 ms | 5.3 / 6.2 ms |
| read 1 MiB | 7.6 / 12.4 ms | 3.6 / 5.1 ms |
| write 16 MiB | 22.2 / 31.9 ms | 48.0 / 53.8 ms |
| read 16 MiB | 43.9 / 64.2 ms | 35.6 / 47.4 ms |
| 1000 execs, 50 at a time (wall time) | 32.7 s | **5.4 s** |
| PTY echo (a keystroke into `cat` and back) | 0.6 / 1.7 ms | 1.6 / 2.8 ms |

**The remaining 7 ms per `exec`** is mostly `bash -l` reading the login profile. Starting `/bin/true` directly takes 3.0 ms p50 / 4.1 ms p95 (local loopback). Upstream E2B envd, measured the same way, takes 4.4 / 6.9 ms. The burst is CPU-bound inside the 1-CPU sandbox.

**Terminal keystrokes** are a little slower than a raw Docker socket and still well under human perception.

## Why large writes are slower

Large writes are slower than `docker cp` because every byte is authenticated. hangar signs an upload frame by frame as it sends it, and the daemon checks each frame before writing it. That costs about 13 ms per 16 MiB on each side (SHA-256 with SHA-NI), and the daemon's share runs inside the sandbox's CPU limit.

Signing as it goes, rather than hashing the whole body before sending it, made 16 MiB writes about 10% faster. Side by side in a 1-CPU sandbox: 54 vs 60 ms p50 at 16 MiB, and 4.7 vs 5.9 ms at 1 MiB.

An unsigned upload would take about 20 ms. Writes that size are rare (workspace restores).

## Kubernetes, estimated

**This is an estimate, not a measurement: there was no cluster to measure on.**

Without the daemon, each provider call opens a new pods/exec websocket, with TLS and authentication at the API server. The API server proxies it to the kubelet, which asks the container runtime to exec into the sandbox. File transfers ride base64 through the same socket. That is tens to hundreds of milliseconds per call, and it grows with API-server load.

With hangar-envd a call is one request on a kept-alive connection from the control-plane pod to the sandbox pod's IP. That is an in-cluster hop, well under a millisecond, plus starting the process inside the sandbox.

So expect a Kubernetes `exec` to cost about what the Docker column above shows. Expect more under gVisor, whose fork and exec are slower than runc's. Expect `agent_status` long-polls to stop holding API-server connections and control-plane threads.

## Next

<div class="af-next" markdown>

- [hangar-envd](../envd.md) How the daemon gets into a sandbox, and when hangar falls back to exec.
- [How hangar-envd is secured](security.md) What signing each request and upload frame protects.

</div>
