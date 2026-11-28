# Operating the build caches

For the admin running [build caches](../caches.md): how entries are stored and evicted, what to look at and purge, and what this version doesn't do.

## Storage

- **Content-addressed and encrypted.** Each object is split into 8 MiB chunks. A chunk is named by the SHA-256 of its plaintext. It is sealed with the vault key (Fernet, as checkpoints are) before it is stored, under its repo's own prefix. Equal chunks within a repo are stored once. Equal chunks in two repos are two objects.
- **Checked on every read.** Each chunk must decrypt with a vault key and hash to its name, and the whole object must hash to its entry's digest. A chunk that fails is a miss, and the entry is dropped. A stream already under way is cut short, which every client treats as a failed fetch.
- **Checked again in the sandbox.** `hangar-cache` checks the archive's SHA-256 against the digest hangar sent before it extracts anything.
- **The index** is `caches.db` on the data volume, apart from hangar's database. Compile caches write many small entries, which don't belong in the state database or its backups. If the index is lost, the caches are lost, and the nightly sweep deletes the objects nothing names any more.
- **Retention.** A write can take a repo over `HANGAR_BUILD_CACHE_REPO_MAX_GB`, or all repos over `HANGAR_BUILD_CACHE_MAX_GB`. Entries are then evicted down to 90%: private layers' first, then the least recently used. The nightly pass (`HANGAR_DOCTOR_SCHEDULE`) drops entries past their retention and sweeps leftover objects.
- **Key rotation.** A retired vault key makes the entries it sealed unreadable. They turn into misses and are dropped. Caches are rebuilt by the next build, so a rotation doesn't re-encrypt them.

### The transfer budget

`HANGAR_BUILD_CACHE_TRANSFER_MB` (256) bounds the cache bytes held in the control plane's memory at once:

- what uploads buffer and seal: up to four times a chunk each, or four times their length when it is smaller;
- the chunks downloads haven't sent yet.

Requests past it wait; an upload that sends nothing for 60 s is cut off.

## Operating them

`hangar status` shows the caches' size against the caps, and the biggest repos (shared and private bytes, last use). It also shows, since the last start, the hits, misses, writes, read-only refusals and integrity failures. The same is in `GET /api/status` and the `hangar://status` resource. Admins also have:

```
hangar admin caches ls                          # the same, on its own
hangar admin caches purge acme/app              # every entry of a repo (audited)
hangar admin caches purge acme/app --layer private
hangar admin caches purge --all
```

REST: `GET /api/caches`, `DELETE /api/caches?repo=&layer=` (`all=true` for every repo). Writes to dependency caches are audited (`cache.write`). Compile cache writes are only counted, since there are thousands per build.

If you suspect a shared layer was poisoned, purge the repo. The next build writes it again.

## Measured

`tests/test_buildcache.py::test_bench_npm_install_cold_and_warm` (run it with `HANGAR_CACHE_BENCH=1`) installs a fixture project, `tests/fixtures/cache-bench`, on the fake provider through a real gateway. The project is express, eslint, typescript and lodash: 162 packages.

It first runs in a repo build's sandbox with no caches: `npm ci`, then hangar saves `~/.npm` and `node_modules`. It then runs in a session's sandbox, which restores and has its dependencies before running anything. Three runs on a 2-vCPU machine with a fast registry connection:

| | cold (no caches) | warm |
|---|---|---|
| Dependencies usable | `npm ci`: 3.9 s, 4.7 s, 5.0 s | restore 0.9 s, 1.0 s, 1.3 s (`node_modules` back; nothing to install) |
| `npm ci` anyway | the same | 2.6 s, 3.1 s, 3.1 s (from `~/.npm`, nothing fetched) |
| Saving (in the build) | 1.2 to 1.4 s, 17 MB compressed | |

The gain grows with the registry's distance and the size of the tree. It is largest for compiled output (`target`, the Go build cache, sccache, Bazel and turbo), where warm means not compiling at all. Those weren't measured here, since this machine runs no Cargo builds.

## Limits of this version

- Caches need the gateway: there are none for direct-mode sandboxes.
- The C and C++ compilers aren't wrapped with sccache (only rustc is). Gradle's and ccache's HTTP caches aren't wired up, although the WebDAV endpoint speaks their protocol.
- Only lockfiles in the checkout's root are keyed. A monorepo's nested lockfiles share the root's key, and the fallback covers the rest.
- A restore runs once, after the clone. A sandbox whose lockfile changes mid-session restores nothing new. Its package manager fetches the difference, and `hangar-cache save` keeps it for the session's next sandbox.

## Next

<div class="af-next" markdown>

- [Build caches as shared infrastructure](../security/build-caches.md) Shared dependency and compile caches as a trust boundary.
- [The vault key ring](../security/vault-key.md) Where the key that seals cache chunks lives, and how to rotate it.

</div>
