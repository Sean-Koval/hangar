# Compile caches

How sccache, Bazel and Turborepo in a sandbox reach the remote caches hangar serves, for whoever debugs a build that isn't hitting one. Part of [build caches](../caches.md).

All three are served on the gateway's port under `/cache`, with the sandbox's grant as the credential. An environment that maps one of these variables itself (in `env:` or `secrets:`) keeps its own.

## sccache

sccache uses its WebDAV backend. The sandbox gets `SCCACHE_WEBDAV_ENDPOINT=<gateway>/cache/sccache/` and `SCCACHE_WEBDAV_TOKEN=<grant>` (bearer), plus `SCCACHE_WEBDAV_RW_MODE=READ_ONLY` when it may not write.

sccache's WebDAV backend is opendal's `webdav` service. By default it checks for parent directories with `PROPFIND` and creates them with `MKCOL` before a `PUT`. hangar answers both: keys are flat, so every directory exists. Reads are `GET` and `HEAD`, and `DELETE`, `MOVE` and `COPY` are refused.

`RUSTC_WRAPPER` points at `~/.hangar/bin/hangar-rustc-wrapper`. It runs rustc through sccache when the image has `sccache`, and runs rustc directly when it doesn't. So a sandbox without sccache builds as before.

## Bazel

Bazel uses its HTTP caching protocol: `GET` and `PUT` under `/ac/` (action results) and `/cas/` (outputs, named by their SHA-256). hangar adds a block to `~/.bazelrc`, Bazel's home rc file, which Bazel reads after the workspace's `.bazelrc`:

```
# >>> hangar build caches (docs/caches.md)
build --remote_cache=http://hangar:<grant>@<gateway>/cache/bazel
build --remote_upload_local_results=false      # only when the sandbox may not write
# <<< hangar build caches
```

The rest of the file is kept. A `PUT` to `/cas/<sha256>` whose body doesn't hash to its name is refused.

## Turborepo

Turborepo uses the remote cache API (`/v8/artifacts/...`). The sandbox gets `TURBO_API=<gateway>/cache/turbo`, `TURBO_TOKEN=<grant>` and `TURBO_TEAM=hangar`. The team is ignored, since the grant decides the repo. When the sandbox may not write, it also gets `TURBO_REMOTE_CACHE_READ_ONLY=1` and `TURBO_CACHE=local:rw,remote:r`.

hangar serves:

- `GET`/`HEAD`/`PUT /v8/artifacts/{hash}`, with `x-artifact-duration` and `x-artifact-tag`, so signed artifacts verify;
- `POST /v8/artifacts` (the query);
- `GET /v8/artifacts/status` and `POST /v8/artifacts/events`.

Turborepo's artifact signatures (`TURBO_REMOTE_CACHE_SIGNATURE_KEY`) work through hangar unchanged: the tag is stored and returned.

## What this was checked against

These were checked on 2026-10-15 against the tools' own documentation:

- sccache's `docs/Webdav.md` (0.17.0), and opendal's `webdav` service page;
- bazel.build's remote caching and bazelrc pages;
- turborepo.dev's remote cache OpenAPI spec and system environment variables page.

## Next

<div class="af-next" markdown>

- [Operating the build caches](operating.md) How entries are stored, checked, evicted and purged.
- [Build caches](../caches.md#who-writes-who-reads) Which sandboxes may write, and which only read.

</div>
