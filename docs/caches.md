# Build caches

hangar keeps two kinds of cache across sandboxes, per repo, so a new sandbox doesn't install and compile everything
from nothing. For the admin who turns them on and operates them. Without caches, a big repo costs minutes of every
job and session, and an agent short on time skips the build and the tests.

The two kinds:

- **[Dependency caches](caches/dependency.md)**: the package managers' caches and the directories they install into.
  That is `~/.npm`, `node_modules`, `~/.cache/uv`, `.venv`, `~/.cargo`, `target`, the Go module and build caches,
  Maven and Gradle. They are restored after the clone, in the background: the sandbox is ready at once, and the agent
  is told the caches are warming.
- **[Remote compile caches](caches/compile.md)**, which hangar serves itself in the protocols the tools already
  speak. Those are sccache's WebDAV backend, Bazel's HTTP remote cache, and the Turborepo remote cache API. Sandboxes
  come with the variables and the `~/.bazelrc` lines that point the tools there. Nothing in the repo has to change.

Both sit on top of [repo builds](environments.md) (#93). A build is an image of the default branch's checkout after
`install`, so a sandbox started from one already has `node_modules`. The caches cover what a build doesn't have:

- whatever lives in `$HOME`;
- a branch whose lockfile has moved on;
- a harness variant or provider that runs without builds;
- compile output.

Who may write what matters most. Members, branches and untrusted repos share this infrastructure,
so a cache written from one sandbox must never feed another person's build. The rules are below; the threat model
is in [security/build-caches.md](security/build-caches.md).

## Turning it on

Caches are on by default (`HANGAR_BUILD_CACHES=true`), and they need the git gateway. Sandboxes reach the caches at
`/cache` on the gateway's port, with the grant the gateway gave them (`hgs_…`), so they need `HANGAR_GATEWAY_URL`.

A sandbox without a grant gets no caches: that is a direct-mode sandbox, or one whose repo isn't on a host the gateway
serves. Jobs and sessions always have a grant when the gateway is configured.

<div class="af-table--names" markdown>

| Setting | Default | |
|---|---|---|
| `HANGAR_BUILD_CACHES` | `true` | Off: no `/cache` routes, nothing restored, no variables set. |
| `HANGAR_BUILD_CACHE_STORE` | the session bucket's `caches/` prefix, else `<data_dir>/caches` | `gs://bucket[/prefix]` or a directory. |
| `HANGAR_BUILD_CACHE_MAX_GB` | 100 in a bucket, 10 on the data volume | All repos together. |
| `HANGAR_BUILD_CACHE_REPO_MAX_GB` | 20 | Per repo. |
| `HANGAR_BUILD_CACHE_RETENTION_DAYS` | 14 | An entry unused this long goes, in the nightly pass. |
| `HANGAR_BUILD_CACHE_PRIVATE_DAYS` | 3 | The same for an entry in a session's private layer. |
| `HANGAR_BUILD_CACHE_PRIVATE_WRITES` | `true` | Off: sessions and jobs only read. |
| `HANGAR_BUILD_CACHE_OBJECT_MAX_MB` | 4096 | The largest single object (a dependency archive, a compile output). |
| `HANGAR_BUILD_CACHE_TRANSFER_MB` | 256 | Cache bytes held in the control plane's memory at once ([what counts](caches/operating.md#the-transfer-budget)). |
| `HANGAR_BUILD_CACHE_WAIT_MINUTES` | 10 | How long a repo build waits for its restore before `install`. |

</div>

On GKE caches go to the session bucket, which hangar's service account can already write. On Docker,
size the data volume for `HANGAR_BUILD_CACHE_MAX_GB`.

## Who writes, who reads

Each repo's caches have layers. No repo reads another's: the grant names one repo, and that repo is the only one
the sandbox can read.

### The shared (trusted) layer, one per environment

Only hangar's own repo builds write it. A repo build runs the `install` of the default branch, or of the branch the
environment names, in a sandbox hangar created for that build.

- hangar's build step saves the dependency caches after a successful `install` (`hangar-cache save`).
- Compile caches written during `install` land there too: an `install` that runs `cargo build` with sccache, for
  example.

The layer belongs to the repo's builds in one environment, and only that environment's sandboxes read it. An
environment's image and `setup` run in its builds before `install`, and members create environments. So a build in
one member's environment never writes what sandboxes of another environment read.

A build with [build secrets](security/credentials.md#build-secrets) has every upload scanned for them from the start
of `install`. It can't store what the scan can't look into (zstd, zip and the like), so its sccache and turbo entries
aren't kept ([security/build-caches.md](security/build-caches.md)).

### A private layer per session (or sandbox) and branch

A session's or job's sandbox reads its own private layer first and the shared layer second. Its writes, from sccache,
Bazel, turbo or `hangar-cache save`, go to its private layer.

Nothing else ever reads that layer: not another session, not another person, and not a build. Nothing is promoted
from it to the shared layer. The layer belongs to the session, so the session's next sandbox (after a suspend, say)
finds what it wrote.

With `HANGAR_BUILD_CACHE_PRIVATE_WRITES=false`, sessions and jobs only read:

- sccache runs with `SCCACHE_WEBDAV_RW_MODE=READ_ONLY`;
- turbo runs with `TURBO_CACHE=local:rw,remote:r`;
- Bazel runs with `--remote_upload_local_results=false`.

### What counts as a build

Agent-led setup's validation sandboxes run an agent-written branch, so they count as untrusted like any session. A
sandbox someone creates with a `hangar.build` label is not a build either. hangar trusts a sandbox as a build only
when the build it names is running, is of the same repo, and created that very sandbox.

## Moved from this page

| Section | Now on |
| --- | --- |
| <span id="dependency-caches"></span>Dependency caches | [Dependency caches](caches/dependency.md) |
| <span id="compile-caches"></span>Compile caches | [Compile caches](caches/compile.md) |
| <span id="storage"></span>Storage | [Operating the build caches](caches/operating.md#storage) |
| <span id="operating-them"></span>Operating them | [Operating the build caches](caches/operating.md#operating-them) |
| <span id="measured"></span>Measured | [Operating the build caches](caches/operating.md#measured) |
| <span id="limits-of-this-version"></span>Limits of this version | [Operating the build caches](caches/operating.md#limits-of-this-version) |

## Next

<div class="af-next" markdown>

- [Dependency caches](caches/dependency.md) What is cached, how it is keyed, and `hangar-cache`.
- [Compile caches](caches/compile.md) How sccache, Bazel and Turborepo reach hangar's remote cache.
- [Operating the build caches](caches/operating.md) Storage, retention, purging and the limits.

</div>
