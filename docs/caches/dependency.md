# Dependency caches

What hangar's [build caches](../caches.md) keep for each package manager, and how an entry is keyed and restored. Agents and people check on it with `hangar-cache` in the sandbox.

## What is cached

<div class="af-table--names" markdown>

| Kind | What | Keyed by |
|---|---|---|
| `npm` | `~/.npm` | `package-lock.json`, `npm-shrinkwrap.json` |
| `pnpm` | `~/.local/share/pnpm/store` | `pnpm-lock.yaml` |
| `yarn` | `~/.cache/yarn`, `~/.yarn/berry/cache` | `yarn.lock` |
| `node_modules` | `node_modules` in the checkout | any of the Node lockfiles, and `node --version` |
| `uv` | `~/.cache/uv` (`UV_CACHE_DIR`) | `uv.lock` |
| `pip` | `~/.cache/pip` (`PIP_CACHE_DIR`) | `requirements.txt`, `poetry.lock`, `Pipfile.lock` |
| `venv` | `.venv` in the checkout | the Python lockfiles, and `python3 --version` |
| `cargo` | `~/.cargo/registry`, `~/.cargo/git` | `Cargo.lock` |
| `cargo-target` | `target` in the checkout | `Cargo.lock`, and `rustc --version` |
| `go-mod` | `~/go/pkg/mod` (`GOMODCACHE`) | `go.sum` |
| `go-build` | `~/.cache/go-build` (`GOCACHE`) | `go.sum`, and `go version` |
| `maven` | `~/.m2/repository` | `pom.xml` |
| `gradle` | `~/.gradle/caches`, `~/.gradle/wrapper` | the Gradle wrapper properties, lockfile and build scripts |

</div>

## Keys

- **Keys.** A key is `<toolchain>/<lockfile digest>`. The digest covers the git blob ids of the kind's lockfiles in the checkout's root.
- **The toolchain** is the version line of the tool that built the files, when the files depend on it. Those are `node_modules`, `.venv`, `target` and the Go build cache. It is `any` when they don't.
- **Fallback.** As with `restore-keys` in GitHub Actions, a restore takes the exact key first. If that misses, it takes the newest entry with the same toolchain: its private layer first, then the shared layer. A lockfile that changed still gets most of what it needs, and the package manager fetches the rest.
- **Entries are immutable.** A second save under the same key is refused (409). A new lockfile makes a new key.

## The restore

- **In the background.** After the clone, hangar runs `hangar-cache restore` in the sandbox with `nohup` and moves on, without waiting for it. The agent's instructions say the caches are being restored.
- **Nothing is overwritten.** Archives are extracted with `--skip-old-files`, so whatever the sandbox already has wins.
- **Checkout directories.** A directory in the checkout (`node_modules`, `.venv`, `target`) is restored only when git ignores it, so the agent's diff stays its own. It is not restored at all when the sandbox started from a repo build, whose image already has it.
- **Repo builds** wait for their restore before `install` (up to `HANGAR_BUILD_CACHE_WAIT_MINUTES`), since both write the same directories. They save after `install`. The build's log (`hangar env builds`) says what was restored and what was saved.

## In the sandbox

```
hangar-cache status            # state: warming | warm | interrupted | off, and each kind's result
hangar-cache wait [SECONDS]    # block until the restore is done
hangar-cache save [KIND...]    # save the caches as they are now (to your private layer)
hangar-cache kinds             # the kinds this repo has, and their keys
```

`hangar-cache wait` blocks until the caches are done, and returns at once when they are. `hangar-cache status` says what each kind got: `hit`, `partial` (a fallback key), `miss`, `skip`, or `error`.

## Next

<div class="af-next" markdown>

- [Compile caches](compile.md) The remote caches for sccache, Bazel and Turborepo.
- [Build caches](../caches.md#who-writes-who-reads) Which layer a sandbox reads, and which it may write.

</div>
