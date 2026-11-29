# How hangar-envd is secured

For a security reviewer: what stops a sandbox, or anything on its network, from misusing the [hangar-envd](../envd.md) daemon or passing as it.

The daemon runs inside a sandbox that runs untrusted code, so the trust boundary is hangar's side.

## Requests

- **Deny by default.** Everything but `GET /health` needs authentication.
- **Tokens.** Each sandbox's token is HMAC(vault key, sandbox id): unique per sandbox and never stored. It is the same after a control-plane restart, so a running daemon is found again, not started twice.
- **Signed requests.** hangar never sends the token. Each request carries `X-Hangar-Sig` (`<ms>.<nonce>.<body>.<mac>`), an HMAC with the token.
- **E2B clients** use `X-Access-Token`, compared in constant time.

The HMAC covers the time, a random nonce, the method, the path with its query and the body's SHA-256. For an upload the body field is `chunked`: the body is frames, each carrying an HMAC chained from the request's.

The daemon checks the signature before it reads any of the body, and spends the nonce only then. So a peer without the token gets nothing done, buffered or created, and can't burn nonces or fill the nonce table.

The daemon accepts a signature once, within five minutes of its time either way. hangar's clock and the sandbox's may differ by that much.

The body is then held to what was signed: in memory for RPCs, and frame by frame for uploads. Each frame is checked before it is written, and the file is replaced only after the last. A request that reaches the wrong daemon (say, a reused container IP) can't be replayed, altered, cut short or turned into a token.

## Answers

**Answers prove the token.** Every answer to a signed request carries `X-Hangar-Proof`, an HMAC with the token over the request's signature. hangar refuses answers without it (but a 401).

So whatever else answers at a sandbox's address, such as another sandbox that got its IP, is never taken for its daemon. Its exec results, file contents and "no such file" are all refused, and the address is looked up again. What it does get is that one request.

**Answers are untrusted.** `test_envd.py` runs hangar against a hostile fake daemon.

- Exec output keeps a bounded tail as it streams.
- Reads stop at the caller's limit (64 MiB without one; past that the provider reads the file).
- Connect messages over 4 MiB end the call, and small responses are capped.
- Compressed answers are refused (`Accept-Encoding: identity`, raw reads), and a malformed answer is an error.
- Every call has a deadline (an exec's is its timeout plus 45 s).

## The daemon itself

- **Unprivileged.** The daemon runs as the sandbox user and acts only as that user. That covers processes, files and the `Authorization: Basic` user an E2B client names; any other user is refused.
- **What the token protects.** The token is not a secret from that user, which can read its own processes' memory. It protects against everything outside the sandbox.
- **Process hygiene.** The token is removed from the daemon's environment before anything starts, so commands don't inherit it. Commands get `oom_score_adj` 100, so the OOM killer takes them before the daemon.
- **Paths** resolve like E2B's: `~` and relative paths from the user's home, then cleaned lexically.
- **A panic** unwinds the one request it happened in.

## Limits

| Limit | Value |
| --- | --- |
| Processes at once | 512 |
| Clients attached to one process | 8 |
| Queued output chunks per client | 16 |
| Directory watches | 64 |
| Watched directories per watch | 16,384 |
| Entries per listing | 100,000 |
| Signed request bodies | 8 MiB |
| Upload frames | 4 MiB |
| Paths | 4 KiB, with no NUL |
| Connections | 1,024 in all, 512 from one address |

A slow client slows the process, like a terminal, instead of growing memory. One that takes nothing for a minute is dropped.

## Connections

Anything that can reach the port can connect. On Docker's default bridge, or any network created without `enable_icc=false`, that includes other sandboxes. So the daemon caps connections (above); at the total cap it stops accepting until one closes.

The daemon closes a connection that sends no request, or doesn't finish its headers, for 75 s. That is longer than hangar keeps idle connections (30 s).

A refused HTTP/1.1 request has up to 64 KiB of its body read and dropped (never buffered), for at most 0.5 s before the 401. So the connection stays usable, and a client still writing the body sees the 401 rather than a broken pipe. A larger or slower body gets the 401 with `Connection: close`.

## Next

<div class="af-next" markdown>

- [Sandbox networking on Docker](../security/docker-network.md) Why sandboxes can't reach each other's daemons.
- [The threat model](../security/threat-model.md) Every goal of an attacker in a sandbox.

</div>
