# hangar-envd: the in-sandbox daemon

hangar-envd is a small daemon hangar starts inside each Docker and Kubernetes sandbox. hangar sends its commands, file reads, file writes and terminals there over HTTP. For an operator: how the daemon gets in, when hangar falls back, and what to check.

Without it, each call goes through `docker exec` or the Kubernetes exec API. A Docker exec costs about 70 ms ([the numbers](envd/performance.md)); a Kubernetes exec is a websocket through the API server and costs more. Agents and hangar make many of these calls: `exec`, `read_file`, `write_file`, terminal operations, `agent_status` long-polls, checkpoint scripts.

E2B sandboxes already have their own daemon (E2B's `envd`), which hangar-envd is modeled on.

- **Code:** the Rust crate in [`envd/`](https://github.com/Sean-Koval/hangar/tree/main/envd) (the daemon) and `src/hangar/envd.py` (hangar's side).
- **Size:** a 2.7 MB static binary (x86_64, musl, LTO, stripped; aarch64 is 2.3 MB). It idles at about 2 MB RSS and peaked at 6 MB during the benchmark.
- **Protocol:** E2B envd's. The stock e2b Python SDK works against it unchanged ([compatibility](envd/e2b.md)).

## How it works

1. **First use.** The first provider call for a sandbox finds no daemon, uses the provider's own exec path, and starts the daemon in the background. Later calls go to the daemon once it answers. `sb.info["envd"]` shows its address and version.
2. **Getting the binary in.** hangar copies it in at start, rather than baking it into images ([why](envd/building.md#why-the-binary-is-copied-in)).
    - Docker: one `put_archive` into `/tmp` (root-owned, so the sandbox user can't swap it) and one exec to start it.
    - Kubernetes: one exec that starts it if it's already in the pod. The first time in a pod, a streamed upload (~3 MB, #53's single-exec upload) comes in between.
3. **Starting it.** `hangar-envd --daemon` binds the port, then detaches: a new session, stdio to `/dev/null` and the log at `/tmp/hangar-envd.log`. So the start exec returns as soon as it listens. It runs as the sandbox user.
4. **Reaching it.** On Docker, the container's IP (Linux hosts), else the port published on `127.0.0.1` (Docker Desktop, where container IPs aren't routable). On Kubernetes, the pod IP. [Details below](#reaching-the-daemon).
5. **Falling back.** The provider's own path is used whenever the daemon can't be ([below](#when-hangar-falls-back)).

Exec results match the providers': the same `timeout --kill-after=5 N bash -lc` wrapper, exit code 124 and the "timed out" note. Each stream keeps its last 256 KiB, with the truncation marker.

### Reaching the daemon

- **Docker.** Containers created before this change have no published port. Sandboxes run on hangar's own network, where containers can't reach each other ([security](security/docker-network.md)). That includes a container attached to it. So a control plane that runs in a container (Docker Compose) can't reach the daemon there, and uses `docker exec`.
- **A shared Docker network.** Pointing `HANGAR_DOCKER_NETWORK` at a network shared with the control plane makes the daemon reachable. It also lets sandboxes reach each other and the control plane (`hangar doctor` warns).
- **Kubernetes.** [`deploy/k8s/envd-network.yaml`](https://github.com/Sean-Koval/hangar/blob/main/deploy/k8s/envd-network.yaml) lets hangar's pods, and only them, reach port 49983. Everything else stays denied by `sandbox-network.yaml`.

### When hangar falls back

hangar uses the provider's own path when:

- there is no binary for the sandbox's CPU, or no reachable address;
- a start failed (then it is not retried for 5 minutes);
- `exec` runs as another user: the daemon is unprivileged, and Docker's root commands keep `docker exec`;
- a write goes under system directories on Docker (they stay root-owned), or the sandbox user can't do a read;
- the daemon refused the call (an error status, or an error before the start event) or never received it (no connection).

A command is an error, not a retry, when its request may have arrived and its answer then broke off or timed out. The same holds when the answer came from something other than the daemon. The command may have run.

A failed transport drops the cached address, so a resumed pod (new IP) is looked up again.

## Settings

<div class="af-table--names" markdown>

| Setting | Default | |
| --- | --- | --- |
| `HANGAR_ENVD` | `auto` | `off` keeps every call on the provider's exec path. |
| `HANGAR_ENVD_DIR` | unset | Directory holding `hangar-envd-x86_64` / `hangar-envd-aarch64`. Unset: `/usr/local/lib/hangar` (the control-plane image), then `envd/dist` in a checkout. |

</div>

## Troubleshooting

- hangar logs `envd: not using a daemon in <sandbox> ... (<why>)` when it falls back, then tries again 5 minutes later.
- Inside the sandbox: `/tmp/hangar-envd.log`, and `ls /tmp/hangar-envd-*` for the binary.
- On GKE, a daemon that starts but never answers usually means the NetworkPolicy isn't applied or the CNI drops the traffic. hangar keeps using exec meanwhile.

## Moved from this page

| Section | Now on |
| --- | --- |
| <span id="numbers"></span>Numbers | [What hangar-envd saves](envd/performance.md) |
| <span id="building"></span>Building | [Building and shipping hangar-envd](envd/building.md) |
| <span id="security"></span>Security | [How hangar-envd is secured](envd/security.md) |
| <span id="e2b-compatibility"></span>E2B compatibility | [hangar-envd and E2B clients](envd/e2b.md) |

## Next

<div class="af-next" markdown>

- [How hangar-envd is secured](envd/security.md) Signed requests, proven answers and the daemon's limits.
- [What hangar-envd saves](envd/performance.md) The Docker benchmark and the Kubernetes estimate.
- [hangar-envd and E2B clients](envd/e2b.md) What the stock e2b SDK can and can't do against it.

</div>
