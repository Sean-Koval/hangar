# Building and shipping hangar-envd

For a contributor or an operator building their own image: how the [hangar-envd](../envd.md) binaries are built, and why hangar copies them into sandboxes.

## Building

```bash
envd/build.sh                 # both CPUs into envd/dist/ (rustup; cross builds link with rust-lld, no C toolchain;
                              # on a musl host such as rust:alpine its own target links with the system linker)
ARCHES=x86_64 envd/build.sh   # one
cd envd && cargo test         # unit and in-process HTTP tests
```

`Cargo.lock` pins every dependency and builds use `--locked`.

The control-plane `Dockerfile` builds both binaries in a `rust:1.97-alpine` stage and copies them to `/usr/local/lib/hangar`. So `gcloud builds submit` (deploy/gke) and `docker compose build` need nothing extra. `HANGAR_ENVD_DIR` points hangar at another directory ([settings](../envd.md#settings)).

The main crates:

- axum, hyper and tokio;
- `connectrpc`, the ConnectRPC project's Rust runtime, which passes the Connect conformance suite, with `buffa` messages;
- protos compiled by `protox` (no `protoc`).

## Why the binary is copied in

The binary isn't baked into environment images. So no image is rebuilt, warm pools keep working, and a hangar upgrade ships a new daemon with nothing else to roll. The cost is one upload per pod, in the background.

The alternatives cost more. An init container or a shared volume would need every SandboxTemplate (and so every warm pool) recreated, and an image published per release. Baking would need every environment rebuilt.

## Next

<div class="af-next" markdown>

- [hangar-envd](../envd.md) How the copied binary is started and reached in a sandbox.
- [hangar-envd and E2B clients](e2b.md) The protocol the daemon speaks, and what it leaves out.

</div>
