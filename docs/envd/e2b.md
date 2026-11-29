# hangar-envd and E2B clients

For someone pointing an E2B client at [hangar-envd](../envd.md): the protocol the daemon speaks, what was tested with the stock SDK, and what isn't implemented.

## The protocol

The protocol is E2B envd's:

- Connect RPC `process.Process` and `filesystem.Filesystem`, as JSON or binary proto, over HTTP/1.1 or cleartext HTTP/2 on one port;
- `GET/POST /files` and `GET /health`.

## E2B compatibility

Tested with the stock `e2b` 2.56.0 Python SDK pointed at a daemon (`tests/test_envd_e2b_sdk.py`, over HTTP/1.1 and HTTP/2):

- `commands.run` (exit codes, stderr, env, cwd), background commands, `commands.list`/`kill` and `send_stdin`;
- `files.write`/`read`/`list`/`exists`/`get_info`/`make_dir`/`rename`/`remove`, and `files.watch_dir`;
- `pty.create`/`send_stdin`/`resize`;
- a wrong token surfacing as `AuthenticationException`.

Upstream semantics it follows:

- the start event first, and `exitCode`/`exited`/`status`/`error` like Go's `ProcessState`;
- keepalive events, and `Connect-Timeout-Ms` on `Start` bounding the process;
- `Connect` answering for 30 s after an exit, and `stdin` defaulting to on;
- `rm -rf` semantics for `Remove`, and 409 for an existing directory on `MakeDir`;
- inotify event types, `FileMode.Perm()` modes and `FileMode.String()` permissions.

## Not implemented

- gzip on `/files`: uploads with `Content-Encoding: gzip` get 415, and downloads are sent uncompressed, which clients accept;
- pre-signed `/files` URLs, `X-Metadata-*` xattrs, `/files/compose`, `/init` and `/metrics`;
- switching users. Upstream envd runs as root; this one doesn't, by design. What hangar runs as its own user goes through `docker exec` ([the uid split](../steering/uid-split.md)).

Processes inherit the daemon's environment (the sandbox's, as `docker exec` gives) rather than upstream's minimal one.

A hangar API that hands this daemon to E2B clients should report envd version `0.5.7`, the newest whose SDK features are all here.

## hangar's additions

`X-Hangar-Sig`, `GET /info` (version, user, process count; authenticated), `mode=<octal>` on uploads, and `Content-Length` on downloads.

## Next

<div class="af-next" markdown>

- [How hangar-envd is secured](security.md) What `X-Hangar-Sig` signs, and how E2B clients authenticate.
- [The e2b provider and hot resume](../microvm/e2b.md) Running hangar's sandboxes on E2B itself.

</div>
