"""hangar CLI.

Local commands (`serve`, `token create`, `env render`) act on this machine's state.
Fleet commands talk to a running server over its REST API, so the same CLI drives a
laptop instance or a GKE deployment: set HANGAR_URL and HANGAR_TOKEN.
"""

from __future__ import annotations

import contextlib
import json
import os
import shlex
import sys
from pathlib import Path

import httpx
import typer
import yaml

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Fleet manager for coding-agent sandboxes.")
env_app = typer.Typer(no_args_is_help=True, help="Environment templates.")
sb_app = typer.Typer(no_args_is_help=True, help="Sandboxes.")
cred_app = typer.Typer(no_args_is_help=True, help="Credentials (API keys and subscription logins).")
token_app = typer.Typer(no_args_is_help=True, help="API tokens for MCP clients and the dashboard.")
pack_app = typer.Typer(no_args_is_help=True, help="Harness packs: agent CLIs shipped as read-only images.")
job_app = typer.Typer(no_args_is_help=True, help="Jobs: hand work to cloud agents (branch + PR when done).")
app.add_typer(env_app, name="env")
app.add_typer(sb_app, name="sb")
app.add_typer(cred_app, name="cred")
app.add_typer(token_app, name="token")
app.add_typer(pack_app, name="pack")
app.add_typer(job_app, name="job")
session_app = typer.Typer(no_args_is_help=True,
                          help="Sessions: resumable streams of work (conversation + repo state survive the sandbox).")
app.add_typer(session_app, name="session")


def _config_path() -> Path:
    return Path(os.environ.get("HANGAR_CLI_CONFIG", Path.home() / ".hangar" / "cli.json"))


def _saved() -> dict:
    try:
        return json.loads(_config_path().read_text())
    except (OSError, ValueError):
        return {}


def _remote_url() -> str | None:
    """The hangar server this CLI talks to: $HANGAR_URL, else the one saved by `hangar login`."""
    return os.environ.get("HANGAR_URL") or _saved().get("url")


def _client() -> httpx.Client:
    saved = _saved()
    url = _remote_url() or "http://localhost:8787"
    token = os.environ.get("HANGAR_TOKEN") or (saved.get("token") if saved.get("url") == url else None)
    if not token:
        boot = Path(os.environ.get("HANGAR_DATA_DIR", Path.home() / ".hangar")) / "bootstrap-token"
        if boot.exists():
            token = boot.read_text().strip()
    if not token:
        typer.secho("Not logged in: run `hangar login https://<your hangar>` (or set HANGAR_URL and HANGAR_TOKEN)",
                    fg="red", err=True)
        raise typer.Exit(2)
    return httpx.Client(base_url=url, headers={"Authorization": f"Bearer {token}"}, timeout=httpx.Timeout(1800))


@app.command("login")
def login(
    url: str = typer.Argument(..., help="Your hangar, e.g. https://34.8.98.95.sslip.io"),
    token_file: Path | None = typer.Option(None, "--token-file", help="Read the token from a file "
                                           "(e.g. ~/.hangar/gke-admin-token) instead of a prompt."),
    sso: bool = typer.Option(False, "--sso", help="Sign in through the team's identity provider in a browser "
                             "(KAN-294); hangar mints this machine's token."),
    no_browser: bool = typer.Option(False, "--no-browser", help="With --sso: print the sign-in link and ask for "
                                    "the code the page shows, for a machine without a browser."),
    name: str = typer.Option("cli-sso", "--name", help="With --sso: the new token's name."),
):
    """Remember which hangar to use, so other commands work without HANGAR_URL/HANGAR_TOKEN.

    The token is checked against the server, then saved to ~/.hangar/cli.json (mode 600). With --sso the token comes
    from a sign-in at the identity provider instead of a paste."""
    url = url.rstrip("/")
    if sso:
        token = _sso_token(url, no_browser, name)
    else:
        token = (token_file.expanduser().read_text() if token_file
                 else typer.prompt("API token", hide_input=True)).strip()
    try:
        r = httpx.get(f"{url}/api/me", headers={"Authorization": f"Bearer {token}"}, timeout=20)
    except httpx.HTTPError as e:
        typer.secho(f"can't reach {url}: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    if r.status_code != 200:
        typer.secho(f"{url} rejected that token (HTTP {r.status_code})", fg="red", err=True)
        raise typer.Exit(1)
    cfg = _config_path()
    cfg.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(cfg, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"url": url, "token": token}, f)
    os.chmod(cfg, 0o600)
    who = r.json().get("actor") or "ok"
    typer.secho(f"logged in to {url} as {who}; saved to {cfg}", fg="green")


def _sso_token(url: str, no_browser: bool, name: str) -> str:
    """--- KAN-294: a token from `hangar login --sso`. The browser signs in at the provider through hangar, which hands
    a one-use code to a listener on 127.0.0.1 (or shows it, with --no-browser); the code is worth a token only with
    the PKCE verifier this process holds, and the listener takes only a code that carries this run's state."""
    import base64
    import hashlib
    import secrets
    import threading
    import webbrowser
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from urllib.parse import parse_qs, urlencode, urlsplit

    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)
    got: dict[str, str] = {}
    done = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - http.server's name
            u = urlsplit(self.path)
            q = parse_qs(u.query)
            code, back = q.get("code", [""])[0], q.get("state", [""])[0]
            ok = (u.path == "/sso" and code.startswith("hgc_") and secrets.compare_digest(back, state)
                  and not done.is_set())  # one code, from the sign-in this run started
            if ok:
                got["code"] = code
                done.set()
            body = b"Signed in to hangar. You can close this tab." if ok else b"Not a hangar sign-in."
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):  # quiet
            pass

    server = None
    port = 0
    if not no_browser:
        server = HTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
    query = {"cli_port": port, "cli_challenge": challenge} | ({} if no_browser else {"cli_state": state})
    link = f"{url}/auth/sso/login?{urlencode(query)}"
    try:
        if no_browser:
            typer.echo(f"Open this link in a browser and sign in:\n\n    {link}\n")
            got["code"] = typer.prompt("Code from the page").strip()
        else:
            typer.echo(f"Opening your browser to sign in. If it doesn't open, go to:\n\n    {link}\n")
            webbrowser.open(link)
            if not done.wait(300):
                typer.secho("no sign-in within 5 minutes; run hangar login --sso again", fg="red", err=True)
                raise typer.Exit(1)
    finally:
        if server is not None:
            server.shutdown()
    try:
        r = httpx.post(f"{url}/auth/sso/cli/token", json={"code": got["code"], "verifier": verifier, "name": name},
                       timeout=20)
    except httpx.HTTPError as e:
        typer.secho(f"can't reach {url}: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    if r.status_code != 200:
        msg = r.json().get("detail") if r.headers.get("content-type", "").startswith("application/json") else r.text
        typer.secho(f"{url} refused the sign-in: {msg}", fg="red", err=True)
        raise typer.Exit(1)
    got_back = r.json()
    # the person the provider signed in, so a sign-in someone else finished with this run's link shows at once
    typer.echo(f"signed in at the provider as hangar person {got_back.get('person')} ({got_back.get('role')})")
    return got_back["token"]


@app.command("logout")
def logout():
    """Forget the saved hangar URL and token."""
    with contextlib.suppress(FileNotFoundError):
        _config_path().unlink()
    typer.echo("logged out")


def _call(method: str, path: str, **kw):
    with _client() as c:
        r = c.request(method, path, **kw)
    if r.status_code >= 400:
        try:
            msg = r.json().get("error") or r.json().get("detail")
        except Exception:  # noqa: BLE001
            msg = r.text
        typer.secho(f"error {r.status_code}: {msg}", fg="red", err=True)
        raise typer.Exit(1)
    return r.json()


def _print(obj) -> None:
    typer.echo(json.dumps(obj, indent=2, default=str))


# ---------------------------------------------------------------------------- server
@app.command()
def serve(
    host: str | None = typer.Option(None, help="Bind address (default from HANGAR_HOST, 127.0.0.1)."),
    port: int | None = typer.Option(None, help="Port (default 8787)."),
    reload: bool = typer.Option(False, help="Auto-reload on code changes (dev)."),
):
    """Run the control plane: dashboard at /, REST at /api, MCP at /mcp."""
    import logging

    import uvicorn
    from pydantic import ValidationError

    from hangar import logfmt
    from hangar.config import get_settings

    logfmt.configure(logging.INFO)  # --- KAN-556: one record, one log entry, so nothing in one forges another
    try:
        s = get_settings()
    except ValidationError as e:  # --- KAN-74: a removed switch (or any bad HANGAR_* value) names itself and the fix
        for err in e.errors():
            name = "HANGAR_" + "_".join(map(str, err["loc"])).upper()
            msg = (err.get("ctx") or {}).get("error") or f"{name}: {err['msg']}"
            typer.secho(f"hangar can't start: {msg}", fg="red", err=True)
        raise typer.Exit(2) from None
    uvicorn.run("hangar.app:create_app", factory=True, host=host or s.host, port=port or s.port, reload=reload,
                log_level="info", timeout_graceful_shutdown=s.shutdown_grace_seconds,  # --- overnight/sweep
                log_config=None)  # --- KAN-556: uvicorn's lines go through logfmt too


# ---------------------------------------------------------------------------- tokens
@token_app.command("create")
def token_create(name: str = typer.Argument(..., help="Label, e.g. 'codex-laptop'."),
                 scope: list[str] = typer.Option(["admin"], "--scope",
                                                 help="admin (everything), jobs (only /api/jobs, for services), "
                                                      "mcp (only /mcp, for MCP clients), metrics (only GET /metrics, "
                                                      "for a Prometheus scraper). Repeatable."),
                 callback_secret: str | None = typer.Option(
                     None, "--callback-secret",
                     help="jobs tokens: 'webhook' credential that signs this token's job callbacks."),
                 max_cost: float | None = typer.Option(None, "--max-cost", help="jobs tokens: cap on USD per turn."),
                 max_tokens: int | None = typer.Option(None, "--max-tokens",
                                                       help="jobs tokens: cap on tokens per turn."),
                 max_minutes: int | None = typer.Option(None, "--max-minutes",
                                                        help="jobs tokens: cap on minutes per turn."),
                 person: str | None = typer.Option(None, "--person", help="Whose token (admins; default: "
                                                   "yours). --- identity")):
    """Mint an API token (shown once).

    Uses the server's REST API when HANGAR_URL is set, otherwise the local state store.
    """
    cap = _budget(max_minutes, max_tokens, max_cost)
    if _remote_url():
        res = _call("POST", "/api/tokens", json={"name": name, "scopes": scope,
                                                **({"person": person} if person else {}),  # --- identity
                                                **({"callback_secret": callback_secret} if callback_secret else {}),
                                                **({"max_budget": cap} if cap else {})})
        typer.secho(f"token {res['id']} ({res['name']}):", fg="green")
        typer.echo(res["token"])
        return
    from hangar.app import Hangar
    from hangar.auth import SCOPES

    if bad := [x for x in scope if x not in SCOPES]:
        typer.secho(f"unknown scopes {bad}; choose from {list(SCOPES)}", fg="red", err=True)
        raise typer.Exit(2)
    try:
        from hangar import people
        from hangar.models import Budget

        raw, tok = Hangar().auth.create(name, scope, callback_secret=callback_secret,
                                        **({"person": person} if person else {}),  # --- identity
                                        holders=[people.token_person(person)],  # --- KAN-554: minted on the host
                                        **({"max_budget": Budget(**cap)} if cap else {}))
    except ValueError as e:
        typer.secho(str(e), fg="red", err=True)
        raise typer.Exit(2) from e
    typer.secho(f"token {tok.id} ({name}):", fg="green")
    typer.echo(raw)


@token_app.command("list")
def token_list():
    """List API tokens (server REST API when HANGAR_URL is set, otherwise the local state store)."""
    if _remote_url():
        for t in _call("GET", "/api/tokens"):
            typer.echo(f"{t['id']}  {t['name']:24}  person={t.get('person') or 'owner':12} last_used={t['last_used']}")
        return
    from hangar.app import Hangar

    for t in Hangar().auth.list():
        typer.echo(f"{t.id}  {t.name:24}  last_used={t.last_used}")


@token_app.command("revoke")
def token_revoke(token_id: str):
    """Revoke an API token (server REST API when HANGAR_URL is set, otherwise the local state store)."""
    if _remote_url():
        _call("DELETE", f"/api/tokens/{token_id}")
    else:
        from hangar.app import Hangar

        Hangar().auth.revoke(token_id)
    typer.echo(f"revoked {token_id}")


# ---------------------------------------------------------------------------- environments
@env_app.command("list")
def env_list(as_json: bool = typer.Option(False, "--json", help="Print the raw list as JSON.")):
    envs = _call("GET", "/api/environments")
    if as_json:
        _print(envs)
        return
    for e in envs:
        imgs = ", ".join(f"{k}:{v.split(':')[-1]}" for k, v in (e.get("images") or {}).items()) or "not built"
        typer.echo(f"{e['name']:22} {', '.join(e.get('harnesses') or []):34} {imgs}")
        for h, m in (e.get("models") or {}).items():  # --- review #105: what each runs, and its list price
            if m.get("about"):
                typer.echo(f"  {h}: {m['about']}")


@env_app.command("render")
def env_render(name: str, env_dir: Path = typer.Option(Path("envs"), "--dir")):
    """Print the Dockerfile an environment renders to (local, no server needed)."""
    from hangar.envspec import EnvCatalog, render

    spec = EnvCatalog([env_dir]).get(name)
    typer.echo(render(spec).dockerfile)


@env_app.command("migrate-merge")
def env_migrate_merge(
    dry_run: bool = typer.Option(True, "--dry-run", help="Report only (the only mode: nothing is rewritten)."),
    env_dir: list[Path] | None = typer.Option(None, "--env-dir", help="Environment specs (default: HANGAR_ENV_DIRS, "
                                              "else ./envs). Repeatable."),
    data_dir: Path | None = typer.Option(None, "--data-dir", help="Read saved environments from <data>/envs "
                                         "(default: HANGAR_DATA_DIR)."),
    as_json: bool = typer.Option(False, "--json"),
):
    """Which environments resolve differently under the #132 `extends` rules (component lists replace; apt, pip and
    npm union; skills_remove). Local: reads the shipped and saved specs, needs no running hangar. Run it before
    upgrading; an environment that changes rebuilds to a new image tag (docs/upgrading.md)."""
    from hangar.config import Settings
    from hangar.envspec import EnvCatalog, merge_changes

    over: dict = {}
    if env_dir:
        over["env_dirs"] = env_dir
    if data_dir:
        over["data_dir"] = data_dir
    settings = Settings(**over)
    changes = merge_changes(EnvCatalog(settings.env_dirs, save_dir=settings.saved_env_dir))
    if as_json:
        _print(changes)
        return
    if not changes:
        typer.echo("no environment resolves differently under the new merge rules")
        return
    for name, lines in changes.items():
        typer.secho(name, bold=True)
        for line in lines:
            typer.echo(f"  {line}")


@env_app.command("build")
def env_build(name: str, provider: str | None = None, force: bool = False):
    """Build an environment image (streams the build log)."""
    job = _call("POST", f"/api/environments/{name}/build", json={"provider": provider, "force": force})
    with _client() as c, c.stream("GET", f"/api/builds/{job['id']}/stream") as r:
        event = None
        for line in r.iter_lines():
            if line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
                if event == "done":
                    color = "green" if data["state"] == "succeeded" else "red"
                    typer.secho(f"\n{data['state']}: {data.get('image') or data.get('error')}", fg=color)
                    if data["state"] != "succeeded":
                        raise typer.Exit(1)
                else:
                    typer.echo(data)


@env_app.command("publish")
def env_publish(
    name: str,
    provider: str | None = typer.Option(None, help="Provider the image is for (default: server default)."),
    platform: str = typer.Option("linux/amd64", help="Target platform; GKE nodes are amd64 unless you use Arm pools."),
):
    """Build an environment on THIS machine, push it, and register it with the server.

    Use this when the control plane runs in a cluster without a builder: the server renders
    the build context, your docker builds and pushes it, and the server syncs its warm pool.
    """
    import shutil

    if not shutil.which("docker"):
        typer.secho("docker is required for publish", fg="red")
        raise typer.Exit(2)
    with _client() as c:
        r = c.get(f"/api/environments/{name}/context", params={"provider": provider})
        if r.status_code >= 400:
            typer.secho(f"error: {r.text}", fg="red")
            raise typer.Exit(1)
        tag = r.headers["X-Hangar-Image"]
        tar = r.content
    _build_and_push(tag, tar, platform)
    res = _call("POST", f"/api/environments/{name}/images", json={"image": tag, "provider": provider})
    typer.secho(f"registered {res['image']} for {res['provider']}", fg="green")


def _build_and_push(tag: str, tar: bytes, platform: str) -> None:
    import subprocess

    typer.secho(f"building {tag}", fg="cyan")
    has_buildx = subprocess.run(["docker", "buildx", "version"], capture_output=True).returncode == 0
    if has_buildx:
        subprocess.run(["docker", "buildx", "build", "--platform", platform, "-t", tag, "--push", "-"], input=tar,
                       check=True)
    else:  # docker-ce without the buildx plugin: legacy builder, then push
        subprocess.run(["docker", "build", "--platform", platform, "-t", tag, "-"], input=tar, check=True)
        subprocess.run(["docker", "push", tag], check=True)


@pack_app.command("list")
def pack_list(as_json: bool = typer.Option(False, "--json", help="Print the raw list as JSON.")):
    """List harness packs supported by the server."""
    harnesses = _call("GET", "/api/harnesses")
    if as_json:
        _print(harnesses)
        return
    for h in harnesses:
        agent = " agent" if h.get("agent") else ""
        dep = " (deprecated)" if h.get("deprecated") else ""
        # --- images: the locked version, then what each provider's pack reported at build
        got = "  ".join(f"{p}: {v}" for p, v in (h.get("installed") or {}).items())
        typer.echo(f"{h['name']:16} {h.get('version') or 'latest':12}{agent}{dep}{'  ' + got if got else ''}".rstrip())


@pack_app.command("render")
def pack_render(harness: str):
    """Print a harness pack's Dockerfile and install script (local, no server needed)."""
    from hangar.harnesses import get_harness, pack_dockerfile, pack_script

    h = get_harness(harness)
    typer.echo(pack_dockerfile(h) + "\n# packs/" + h.name + ".sh\n" + pack_script(h))


@pack_app.command("build")
def pack_build(harness: list[str], provider: str | None = None, force: bool = False):
    """Build harness packs on the server's builder."""
    for h in harness:
        _print(_call("POST", f"/api/harnesses/{h}/pack", json={"provider": provider, "force": force}))


@pack_app.command("publish")
def pack_publish(
    harness: list[str],
    provider: str | None = typer.Option(None, help="Provider the pack is for (default: server default)."),
    platform: str = typer.Option("linux/amd64", help="Target platform."),
    force: bool = typer.Option(False, "--force", help="Rebuild and push even when the pack's tag already exists. "
                               "The tag then moves; sandboxes keep mounting the digest they started with."),
):
    """Build harness packs on THIS machine, push them, and register them with the server. A pack whose tag already
    exists (CI or an earlier publish built it) is registered as it is, not rebuilt over, unless --force."""
    import shutil

    if not shutil.which("docker"):
        typer.secho("docker is required for publish", fg="red")
        raise typer.Exit(2)
    for h in harness:
        with _client() as c:
            r = c.get(f"/api/harnesses/{h}/context", params={"provider": provider})
            if r.status_code >= 400:
                typer.secho(f"error: {r.text}", fg="red")
                raise typer.Exit(1)
            tag, tar = r.headers["X-Hangar-Image"], r.content
        if not force and _tag_exists(tag):  # --- images: a published tag is never overwritten by accident
            typer.secho(f"{tag} already exists; registering it as it is (--force rebuilds it)", fg="yellow")
        else:
            _build_and_push(tag, tar, platform)
        res = _call("POST", f"/api/harnesses/{h}/images", json={"image": tag, "provider": provider})
        typer.secho(f"registered {res['image']}", fg="green")


def _tag_exists(tag: str) -> bool:
    """--- images: ask the registry (HTTP), else `docker manifest inspect`. When neither can tell, stop: publishing
    blind could overwrite a tag sandboxes mount."""
    import asyncio
    import re
    import subprocess

    from hangar.registry import Registry, RegistryError, is_registry_ref

    why = ""
    if is_registry_ref(tag):
        async def ask() -> bool:
            async with Registry() as reg:
                return await reg.exists(tag)

        try:
            return asyncio.run(ask())
        except RegistryError as e:
            why = str(e)
    p = subprocess.run(["docker", "manifest", "inspect", tag], capture_output=True, text=True)
    if p.returncode == 0:
        return True
    if re.search(r"no such manifest|manifest unknown|not found", p.stderr, re.I):
        return False
    typer.secho(f"can't tell whether {tag} exists ({why or p.stderr.strip()[-300:]}); fix registry access, or pass "
                "--force to publish over it", fg="red", err=True)
    raise typer.Exit(1)


@env_app.command("push")
def env_push(file: Path):
    """Create/update an environment on the server from a YAML file."""
    data = yaml.safe_load(file.read_text())
    _print(_call("PUT", f"/api/environments/{data.get('name') or file.stem}", content=file.read_text()))


# ---------------------------------------------------------------------------- sandboxes
@sb_app.command("ls")
def sb_ls(
    all: bool = typer.Option(False, "--all", "-a"),
    as_json: bool = typer.Option(False, "--json", help="Print the raw list as JSON."),
):
    sandboxes = _call("GET", "/api/sandboxes", params={"include_stopped": all})
    if as_json:
        _print(sandboxes)
        return
    for s in sandboxes:
        typer.echo(f"{s['id']:12} {s['name']:28} {s['state']:9} {s['environment']:18} {s['provider']}")


@sb_app.command("create")
def sb_create(
    environment: str,
    name: str | None = None,
    repo: str | None = None,
    branch: str | None = None,
    work_branch: str | None = None,
    cred: list[str] = typer.Option(None, "--cred", "-c", help="Credential name (repeatable)."),
    provider: str | None = None,
    ttl: int | None = typer.Option(None, help="Minutes until auto-destroy."),
    count: int = 1,
    harness: str | None = typer.Option(None, help="Which of the environment's agents (default: its default)."),
):
    body = {"environment": environment, "name": name, "repo": repo, "branch": branch, "work_branch": work_branch,
            "credentials": cred or None, "provider": provider, "ttl_minutes": ttl, "count": count,
            "harness": harness}
    for s in _call("POST", "/api/sandboxes", json=body):
        typer.echo(f"{s.get('id', 'ERR'):12} {s.get('name') or s.get('error')}")


@sb_app.command("exec")
def sb_exec(sandbox: str, command: list[str], timeout: int = 120):
    """Run a command: one argument is a shell line (`"git status | head"`); several (after `--`) are one command's
    arguments, quoted as given (`-- python3 -c "print('a b')"`)."""
    line = command[0] if len(command) == 1 else shlex.join(command)  # --- deadlines (B3): " ".join lost the quoting
    r = _call("POST", f"/api/sandboxes/{sandbox}/exec", json={"command": line, "timeout": timeout})
    sys.stdout.write(r["stdout"])
    sys.stderr.write(r["stderr"])
    raise typer.Exit(r["exit_code"])


@sb_app.command("agent")
def sb_agent(sandbox: str, prompt: str, harness: str | None = None, model: str | None = None):
    _print(_call("POST", f"/api/sandboxes/{sandbox}/agent", json={"prompt": prompt, "harness": harness,
                                                                  "model": model}))


@sb_app.command("fork")
def sb_fork(sandbox: str, count: int = 1, work_branch_prefix: str | None = None):
    for s in _call("POST", f"/api/sandboxes/{sandbox}/fork",
                   json={"count": count, "work_branch_prefix": work_branch_prefix}):
        typer.echo(f"{s['id']:12} {s['name']}")


@sb_app.command("snapshot")
def sb_snapshot(sandbox: str, label: str | None = None, kind: str = "auto"):
    _print(_call("POST", f"/api/sandboxes/{sandbox}/snapshot", json={"label": label, "kind": kind}))


@sb_app.command("rm")
def sb_rm(sandboxes: list[str]):
    for s in sandboxes:
        r = _call("DELETE", f"/api/sandboxes/{s}")
        typer.echo(f"destroyed {r['id']} ({r['name']})")


@app.command()
def gc(yes: bool = typer.Option(False, "--yes", help="Remove what was found (default: just list).")):
    """List (or remove with --yes) leftover containers no active sandbox owns."""
    found = _call("POST", "/api/gc", params={"delete": yes})
    if not found:
        typer.echo("nothing to clean up")
        return
    for o in found:
        typer.echo(f"{'removed' if yes else 'orphan '}  {o['provider']:10} {o['name']:40} {o['status']}")
    if not yes:
        typer.secho("re-run with --yes to remove (check first if other hangar instances share this engine)",
                    fg="yellow")


# ---------------------------------------------------------------------------- credentials
@cred_app.command("ls")
def cred_ls():
    for c in _call("GET", "/api/credentials"):
        lease = f" leased_to={c['leased_to']}" if c.get("leased_to") else ""
        lease += " control-plane" if c.get("exposure") == "control_plane" else ""  # --- identity
        lease += f" owner={c.get('owner') or c.get('person') or 'team'}"  # --- teamcreds
        typer.echo(f"{c['name']:24} {c['harness']:12} {c['kind']:12}{' exclusive' if c['exclusive'] else ''}{lease}")


@cred_app.command("add")
def cred_add(
    name: str,
    harness: str | None = typer.Option(None, help="claude-code | codex | pi | antigravity | git (or any label); "
                                       "required unless --rotate"),
    kind: str | None = typer.Option(None, help="api_key | oauth_token | auth_file | git_token | ssh_key | generic | "
                                    "github_app (git gateway only); required unless --rotate"),
    value: str | None = typer.Option(None, help="Secret value; omit to read from --file or stdin."),
    file: Path | None = typer.Option(None, help="Read the secret from a file (e.g. ~/.codex/auth.json)."),
    env_var: str | None = typer.Option(None, "--env-var", help="Env var to inject as, overriding the harness "
                                       "default (e.g. OPENAI_API_KEY for a pi credential)."),
    description: str | None = None,
    exposure: str | None = typer.Option(None, "--exposure", help="sandbox | control_plane (default: by its kind "
                                        "and name; --- identity)"),
    person: str | None = typer.Option(None, "--person", help="Admins: whose own credential it is (default: your "
                                      "own; a member's are always their own)."),
    team: bool = typer.Option(False, "--team", help="Admins: a team credential, for jobs no person owns and people "
                              "without their own login: an API key, never a subscription login (docs/team.md)."),
    rotate: bool = typer.Option(False, "--rotate", help="Replace a stored credential's value, keeping its harness and "
                                "kind. Without --value or --file, a shared token (the Jira Automation token) gets a "
                                "new random value, and hangar prints what to update where it is used."),
):
    """Store a credential. Examples:

      hangar cred add claude-api --harness claude-code --kind api_key --file anthropic-key.txt

      hangar cred add codex-api --harness codex --kind api_key --file openai-key.txt

      Subscription logins, for your own interactive sessions only (jobs refuse them; docs/team.md):

      claude setup-token | hangar cred add claude-max --harness claude-code --kind oauth_token

      hangar cred add codex-chatgpt --harness codex --kind auth_file --file ~/.codex/auth.json

      hangar cred add openrouter --harness pi --kind api_key --file ~/.hangar/openrouter-key

      hangar cred add gcp-vertex --harness antigravity --kind generic --file sa-key.json

      hangar cred add claude-team --team --harness claude-code --kind api_key --file team-key.txt

      hangar cred add jira-automation --rotate
    """
    generated = False
    if rotate:
        cur = next((c for c in _call("GET", "/api/credentials") if c["name"] == name), None)
        if cur is None:
            typer.secho(f"no credential '{name}' to rotate; store it first", fg="red", err=True)
            raise typer.Exit(1)
        harness, kind = harness or cur["harness"], kind or cur["kind"]
        if value is None and file is None:
            import secrets as _secrets

            value, generated = _secrets.token_urlsafe(32), True
    if not harness or not kind:
        typer.secho("--harness and --kind are required (or --rotate an existing credential)", fg="red", err=True)
        raise typer.Exit(2)
    secret = value if value is not None else (file.expanduser().read_text() if file else sys.stdin.read())
    if kind == "oauth_token" and harness == "claude-code":
        import re

        m = re.findall(r"sk-ant-oat[0-9A-Za-z_\-]{20,}", secret)
        secret = m[-1] if m else secret.strip()
    c = _call("POST", "/api/credentials", json={"name": name, "harness": harness, "kind": kind, "value": secret,
                                                "description": description, "env_var": env_var,
                                                **({"exposure": exposure} if exposure else {}),  # --- identity
                                                **({"person": person} if person else {}),
                                                **({"team": True} if team else {})})  # --- teamcreds
    typer.secho(f"stored {c['name']} ({c['harness']}/{c['kind']}{', exclusive' if c['exclusive'] else ''}, "
                f"{c.get('owner') or c.get('person') or 'team'})", fg="green")
    if rotate:
        _rotation_steps(name, secret if generated else None)


def _rotation_steps(name: str, token: str | None) -> None:
    """--- automation (#128): where a rotated shared token must be updated. The old value stops working now."""
    try:
        with _client() as c:
            r = c.get("/api/settings/jira")
        jira_cfg = (r.json().get("value") if r.status_code == 200 else None) or {}
    except Exception:  # noqa: BLE001 - a member's token can't read settings: print the Jira steps anyway
        jira_cfg = {}
    if isinstance(jira_cfg, dict) and jira_cfg.get("automation_token_credential") not in (None, name):
        typer.echo(f"rotated {name}; update wherever it is used.")
        return
    typer.echo("")
    if token is not None:
        typer.echo(f"New X-Hangar-Token (shown once):\n\n  {token}\n")
    typer.echo("The old token stops working now. Update the Jira Automation rule:\n"
               "  1. Jira: Settings > System > Global automation (or the project's Automation), open the rule that "
               "sends to /api/hooks/jira.\n"
               "  2. In its 'Send web request' action, set the X-Hangar-Token header to the new token; keep it "
               "marked Hidden.\n"
               "  3. Publish the rule, then move a test issue into the trigger status: its job should start.\n"
               "Prefer the signed admin webhook for issue events (docs/intake.md); then the token can go.")


@cred_app.command("rm")
def cred_rm(name: str):
    _call("DELETE", f"/api/credentials/{name}")
    typer.echo(f"deleted {name}")


# --- identity
@cred_app.command("exposure")
def cred_exposure(name: str, exposure: str = typer.Argument(..., help="sandbox | control_plane | default")):
    """Say where a credential may go. Signing keys, bot tokens and GitHub App keys are always control_plane; the
    GitHub tokens hangar's settings name are control_plane unless marked sandbox (to share one with sandboxes)."""
    c = _call("PUT", f"/api/credentials/{name}/exposure",
              json={"exposure": None if exposure == "default" else exposure})
    typer.echo(f"{c['name']}: {c['exposure']}")


@cred_app.command("owner")
def cred_owner(name: str, person: str = typer.Argument(..., help="A person id, or 'team' for a team credential.")):
    """Make a credential someone's own (it then goes only into their sandboxes, in place of the team's for its
    harness) or a team credential (jobs no person owns, and people without their own, use it). A subscription
    login can't be the team's: team credentials are API keys (docs/team.md#what-the-vendors-allow)."""
    c = _call("PUT", f"/api/credentials/{name}/owner",
              json={"person": None if person in ("team", "shared") else person})  # --- teamcreds: 'shared' too
    typer.echo(f"{c['name']}: {c.get('owner') or c['person'] or 'team'}")


# --- teamcreds
@cred_app.command("migration")
def cred_migration():
    """What the one-time migration did: credentials stored before people became the owner's own (control-plane
    ones stayed the control plane's). Make one a team credential with hangar cred owner NAME team."""
    import time

    r = _call("GET", "/api/credentials/migration")
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(r.get("finished_at") or r.get("started_at") or 0))
    typer.echo(f"{r.get('state')} {when}: made {r.get('to')}'s own: {', '.join(r.get('moved') or []) or 'none'}")
    if r.get("control_plane"):
        typer.echo(f"left to the control plane: {', '.join(r['control_plane'])}")


# ---------------------------------------------------------------------------- jobs
_JOB_DONE = {"succeeded", "failed", "cancelled"}


def _job_line(j: dict) -> str:
    r = j.get("result") or {}
    pr = r.get("pr_url") or ("no PR (result.pr_error)" if r.get("pr_error") else "")  # KAN-339
    reason = f" ({j['reason']})" if j.get("reason") else ""
    return f"{j['id']}  {j['state']:12}{reason:16} {j['title'][:60]:60} {pr}"


def _wait_job(job_id: str) -> dict:
    import time

    seen = 0
    while True:
        j = _call("GET", f"/api/jobs/{job_id}")
        for ev in j["events"][seen:]:
            typer.echo(f"  [{ev['state']}] {ev['message']}")
        seen = len(j["events"])
        if j["state"] in _JOB_DONE or j["state"] == "needs_input":  # workstream E: waiting on an answer
            return j
        time.sleep(5)


@job_app.command("submit")
def job_submit(
    instructions: str = typer.Argument(None, help="What to do. Omit to read from --file or stdin."),
    repo: str | None = typer.Option(None, help="Git URL (default: the environment's repo)."),
    env: str | None = typer.Option(None, "--env", "-e", help="Environment (default: the repo's mapped one)."),
    title: str | None = None,
    harness: str | None = None,
    model: str | None = None,
    base: str | None = typer.Option(None, help="Base branch (default: the repo's default branch)."),
    verify: str | None = typer.Option(None, help="The repo's own check, e.g. 'pytest -q'."),
    deliver: str = typer.Option("draft_pr", help="draft_pr | pr | branch | none"),
    context: list[Path] = typer.Option([], "--context", "-c", help="File to hand the agent (repeatable)."),
    link: list[str] = typer.Option([], "--link", help="URL the agent may read (repeatable)."),
    file: Path | None = typer.Option(None, "--file", "-f", help="Read instructions from a file."),
    timeout: int | None = typer.Option(None, help="Minutes per agent turn."),
    wait: bool = typer.Option(False, "--wait", "-w", help="Follow the job until it finishes."),
    max_cost: float | None = typer.Option(None, "--max-cost", help="Budget: USD per agent turn."),
    max_tokens: int | None = typer.Option(None, "--max-tokens", help="Budget: tokens per agent turn."),
    max_minutes: int | None = typer.Option(None, "--max-minutes", help="Budget: minutes per agent turn."),
    # --- frontdoor: the whole job's budget
    job_max_cost: float | None = typer.Option(None, "--job-max-cost", help="Job budget: USD for all its turns."),
    job_max_turns: int | None = typer.Option(None, "--job-max-turns", help="Job budget: agent turns in all."),
    from_local: bool = typer.Option(False, "--from-local", help="Hand over this checkout's unpushed commits and "
                                    "uncommitted changes (and default --repo/--base from it)."),
    schema: Path | None = typer.Option(None, "--schema", help="JSON Schema file for a structured result."),
    best_of: int | None = typer.Option(None, "--best-of", help="Run N attempts in parallel and deliver the best."),
    judge: bool = typer.Option(False, "--judge", help="With --best-of: an agent compares the passing attempts."),
    sequential: bool = typer.Option(False, "--sequential", help="With --best-of: run attempt 1 alone first; the "
                                    "others start only if it fails verify."),  # --- KAN-231
    # --- overnight/autofix
    verify_in_loop: bool | None = typer.Option(None, "--verify-in-loop/--no-verify-in-loop",
                                               help="Also run --verify inside the agent's turn (default: on)."),
    autofix: str | None = typer.Option(None, "--autofix", help="React to the PR's CI, conflicts and "
                                       "reviews: ci,conflicts,reviews (default), a subset, or off."),
    profile: str | None = typer.Option(None, "--profile", help="--- heavy: standard | large | xlarge: the job's "
                                       "sandbox size, up to what the repo's policy allows (label hangar.profile)."),
    changeset: str | None = typer.Option(None, "--changeset", help="A change-set profile: one agent across its "
                                         "repos, one PR per changed repo (docs/changesets.md); leave --repo out."),
    ticket: str | None = typer.Option(None, "--ticket", help="The ticket it is for, e.g. jira:PAY-412."),
):
    """Submit a job. Example:

      hangar job submit "fix the unicode bug in CSV export" --repo https://github.com/me/app \\
          --env python -c trace.txt --verify "pytest -q" --wait
    """
    import base64 as b64

    local: list[dict] = []
    if from_local:  # workstream E
        local, info = _from_local()
        repo, base = repo or info["repo"], base or info["base_branch"]
    text = instructions or (file.expanduser().read_text() if file else sys.stdin.read())
    items = []
    for pth in context:
        data = pth.expanduser().read_bytes()
        try:
            items.append({"name": pth.name, "kind": "file", "content": data.decode()})
        except UnicodeDecodeError:
            items.append({"name": pth.name, "kind": "file", "content": b64.b64encode(data).decode(),
                          "encoding": "base64"})
    items += [{"name": f"link-{i + 1}", "kind": "url", "url": u} for i, u in enumerate(link)]
    j = _call("POST", "/api/jobs", json={
        "instructions": text, "repo": repo, "environment": env, "title": title, "harness": harness, "model": model,
        "base_branch": base, "verify": verify, "deliver": deliver, "context": items + local, "timeout_minutes": timeout,
        "budget": _budget(max_minutes, max_tokens, max_cost),
        **({"job_budget": {k: v for k, v in (("max_cost_usd", job_max_cost), ("max_turns", job_max_turns))
                           if v is not None}} if job_max_cost or job_max_turns else {}),  # --- frontdoor
        **({"output_schema": _schema(schema)} if schema else {}),
        **({"strategy": "best_of_n", "n": best_of, "judge": judge} if best_of else {}),
        **({"sequential": True} if best_of and sequential else {}),  # --- KAN-231
        **({"verify_in_loop": verify_in_loop} if verify_in_loop is not None else {}),
        **({"autofix": autofix} if autofix else {}),
        **({"labels": {"hangar.profile": profile}} if profile else {}),  # --- heavy
        **({"changeset": changeset} if changeset else {}), **({"ticket": ticket} if ticket else {})})
    typer.secho(f"{j['id']} queued: {j['title']}", fg="green")
    if wait:
        j = _wait_job(j["id"])
        typer.echo(_job_line(j))
        if j.get("usage"):
            typer.echo(f"usage: {_usage_line(j['usage'])}")
        _print_attempts(j)
        if (j.get("result") or {}).get("summary"):
            typer.echo("\n" + j["result"]["summary"])
        _print_exchange(j.get("result") or {}, f"hangar job follow-up {j['id']}")
        raise typer.Exit(0 if j["state"] == "succeeded" else 1)


@job_app.command("list")
def job_list(state: str | None = None, limit: int = 20, as_json: bool = typer.Option(False, "--json"),
             reason: str | None = typer.Option(None, "--reason", help="Only jobs with this reason, e.g. "
                                               "awaiting_capacity (held for review capacity).")):
    params = {k: v for k, v in (("state", state), ("limit", limit), ("reason", reason)) if v is not None}
    jobs = _call("GET", "/api/jobs", params=params)
    if as_json:
        return _print(jobs)
    if not jobs:
        typer.echo("No jobs" + (f" in state '{state}'" if state else "") + (f" with reason '{reason}'" if reason
                                                                             else "") + ".")
    for j in jobs:
        typer.echo(_job_line(j))


@job_app.command("admit")
def job_admit(job_id: str):
    """--- review capacity (#159): let a queued job past the open-agent-PR cap (admin)."""
    j = _call("POST", f"/api/jobs/{job_id}/admit")
    typer.echo(f"{j['id']} admitted; it runs when a job slot is free")


@job_app.command("get")
def job_get(job_id: str, wait: bool = typer.Option(False, "--wait", "-w")):
    _print(_wait_job(job_id) if wait else _call("GET", f"/api/jobs/{job_id}"))


# --- workstream D: forks/best-of-N
def _print_attempts(j: dict) -> None:
    """The attempts of a best-of-N job, one line each."""
    attempts = j.get("attempts") or []
    if attempts:
        typer.echo(f"\nBest of {j.get('n')}:")
    for a in attempts:
        verify = "-" if a.get("verify_exit_code") is None else ("pass" if a["verify_exit_code"] == 0 else "FAIL")
        diff = "-" if a.get("diff_lines") is None else f"{len(a.get('files') or [])} files/{a['diff_lines']} lines"
        flag = "  changed the verify's tests" if a.get("touched_tests") else ""
        mark = "*" if a.get("rank") == 1 else " "
        typer.echo(f" {mark} #{a['index']}  {a.get('outcome') or a['state']:10} verify {verify:5} {diff:20} "
                   f"rank {a.get('rank') or '-'}{flag}")


@job_app.command("attempts")
def job_attempts(job_id: str):
    """The attempts of a best-of-N job (* = delivered)."""
    j = _call("GET", f"/api/jobs/{job_id}")
    if not j.get("attempts"):
        typer.echo(f"{job_id} is not a best-of-N job.")
    _print_attempts(j)


@job_app.command("follow-up")
def job_follow_up(job_id: str, message: str, wait: bool = typer.Option(False, "--wait", "-w"),
                  file: list[Path] = typer.Option([], "--file", help="File to hand the agent (repeatable)."),
                  text: list[str] = typer.Option([], "--text", help="Text to hand the agent (repeatable)."),
                  schema: Path | None = typer.Option(None, "--schema", help="JSON Schema file for a structured "
                                                     "result.")):
    """Continue a finished job in the same sandbox and branch, or answer the agent's question (needs_input)."""
    j = _call("POST", f"/api/jobs/{job_id}/follow-up", json={
        "message": message, "context": _attachments(file, text),
        **({"output_schema": _schema(schema)} if schema else {})})
    typer.secho(f"{j['id']} {j['state']}", fg="green")
    if wait:
        j = _wait_job(job_id)
        typer.echo(_job_line(j))
        _print_exchange(j.get("result") or {}, f"hangar job follow-up {job_id}")


@job_app.command("cancel")
def job_cancel(job_id: str):
    j = _call("POST", f"/api/jobs/{job_id}/cancel")
    typer.echo(f"{j['id']} {j['state']}")


# ---------------------------------------------------------------------------- workstream C: events/usage/budgets
def _budget(max_minutes: int | None, max_tokens: int | None, max_cost: float | None) -> dict | None:
    b = {k: v for k, v in (("max_minutes", max_minutes), ("max_tokens", max_tokens), ("max_cost_usd", max_cost))
         if v is not None}
    return b or None


def _usage_line(u: dict) -> str:
    from hangar.events import usage_line
    from hangar.models import Usage

    return usage_line(Usage.model_validate(u))


# --- overnight/cache: the cost report
def _k(n: int) -> str:
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.1f}k" if n >= 1e3 else str(n)


usage_app = typer.Typer(help="Tokens and cost of agent turns (admin token); `hangar usage export` for chargeback.",
                        invoke_without_command=True, no_args_is_help=False)
app.add_typer(usage_app, name="usage")


@usage_app.callback(invoke_without_command=True)
def usage_report(
    ctx: typer.Context,
    by: str = typer.Option("day", "--by", help="day | model | environment | requester | repo | harness | session | "
                                                 "job | cache_ttl | source"),
    since: str = typer.Option("30d", help="7d, 12h, an ISO date, or epoch seconds."),
    limit: int = typer.Option(50, help="Rows to show (the most expensive first, except by day)."),
    cache: bool = typer.Option(False, "--cache", help="Prompt-cache columns: the share of prompt tokens read from the "
                                                      "cache, 1-hour writes, and what caching saved."),
    as_json: bool = typer.Option(False, "--json", help="The raw /api/usage answer."),
):
    """Tokens and cost of agent turns, grouped (admin token). `hangar usage --by session --cache` shows which
    sessions get the most out of the prompt cache, and which pay for writes they never read back."""
    if ctx.invoked_subcommand is not None:
        return
    r = _call("GET", "/api/usage", params={"group_by": by, "since": since, "limit": limit})
    if as_json:
        return _print(r)
    head = f"{by.upper():32} {'TURNS':>6} {'TOKENS':>8} {'CACHED':>8} {'COST':>10}"
    if cache:
        head = (f"{by.upper():32} {'TURNS':>6} {'HIT':>6} {'READ':>8} {'WRITE':>8} {'1H':>8} {'COST':>10} "
                f"{'SAVED':>10}")
    typer.echo(head)
    for row in [*r["rows"], r["total"]]:
        cost = f"${row['cost_usd']:.2f}" + ("+" if row["unpriced_turns"] else "")
        key = str(row["key"])[:32]
        if cache:
            hit = f"{row['cache_hit_ratio'] * 100:.0f}%" if row.get("cache_hit_ratio") is not None else "-"
            v = row.get("saved_usd") or 0.0
            saved = f"{'-' if v < 0 else ''}${abs(v):.2f}"
            typer.echo(f"{key:32} {row['turns']:>6} {hit:>6} {_k(row['cache_read_tokens']):>8} "
                       f"{_k(row['cache_write_tokens']):>8} {_k(row.get('cache_write_1h_tokens', 0)):>8} {cost:>10} "
                       f"{saved:>10}")
        else:
            typer.echo(f"{key:32} {row['turns']:>6} {_k(row['tokens']):>8} {_k(row['cache_read_tokens']):>8} "
                       f"{cost:>10}")
    if any(row["unpriced_turns"] for row in r["rows"]):
        typer.echo("+ some turns used a model with no known price (HANGAR_MODEL_PRICES); their cost is not counted")


@usage_app.command("export")
def usage_export(
    month: str = typer.Option(..., "--month", help="The calendar month, YYYY-MM (UTC)."),
    by: str = typer.Option("person", "--by", help="person | repo"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Write the CSV here instead of stdout."),
):
    """A month's chargeback CSV, one row per person or repo: tokens, cost, sandbox hours, merged PRs."""
    with _client() as c:
        r = c.get("/api/usage/export", params={"month": month, "by": by})
    if r.status_code >= 400:
        try:
            msg = r.json().get("detail") or r.text
        except Exception:  # noqa: BLE001
            msg = r.text
        typer.secho(f"error {r.status_code}: {msg}", fg="red", err=True)
        raise typer.Exit(1)
    if out is None:
        typer.echo(r.text, nl=False)
    else:
        out.write_text(r.text)
        typer.echo(f"wrote {out}")


def _event_line(e: dict) -> str:
    import time

    when = time.strftime("%H:%M:%S", time.localtime(e["ts"]))
    text = " ".join((e.get("text") or "").split())
    return f"{when}  t{e.get('turn', 0)}  {e['kind']:11} {text[:160]}"


def _follow_events(path: str, done, since: int, follow: bool, as_json: bool) -> None:
    """Print events after `since`; with follow, keep printing until `done()` says the work has settled."""
    import time

    while True:
        res = _call("GET", path, params={"since": since, "limit": 500})
        for e in res["events"]:
            typer.echo(json.dumps(e) if as_json else _event_line(e))
        since = res["next"]
        if not follow or (not res["events"] and done()):
            return
        time.sleep(2)


@job_app.command("events")
def job_events(job_id: str, since: int = typer.Option(0, help="Only events after this seq."),
               follow: bool = typer.Option(False, "--follow", "-f", help="Keep printing until the job finishes."),
               as_json: bool = typer.Option(False, "--json", help="One JSON event per line.")):
    """What the agent did: messages, commands, tool calls, file changes, errors and usage."""
    _follow_events(f"/api/jobs/{job_id}/events",
                   lambda: _call("GET", f"/api/jobs/{job_id}")["state"] in _JOB_DONE, since, follow, as_json)


if __name__ == "__main__":
    app()


# ---------------------------------------------------------------------------- sessions (spec 0010)
_SES_SETTLED = {"idle", "suspended", "failed", "archived"}


def _session_line(x: dict) -> str:
    import time

    age = int(time.time() - (x.get("last_active_at") or time.time()))
    when = f"{age // 86400}d" if age >= 86400 else f"{age // 3600}h" if age >= 3600 else f"{age // 60}m"
    return f"{x['name']:24} {x['state']:10} {when:>4} ago  {x['environment']:14} {x.get('branch', '')}"


def _wait_session(ref: str) -> dict:
    import time

    last = None
    while True:
        x = _call("GET", f"/api/sessions/{ref}")
        msg = f"  [{x['state']}] {x.get('reason') or ''}"
        if msg != last:
            typer.echo(msg)
            last = msg
        if x["state"] in _SES_SETTLED and not x.get("busy"):
            return x
        time.sleep(3)


def _print_summary(x: dict) -> None:
    if x.get("last_summary"):
        typer.echo("\n" + x["last_summary"])
    if x.get("usage"):
        typer.echo(f"\nusage: {_usage_line(x['usage'])}")
    last = (x.get("turns") or [{}])[-1]  # workstream E: result, artifacts, the agent's question
    _print_exchange(last, f"hangar session send {x['name']}")
    if x.get("resume_command") and x.get("sandbox_id"):
        typer.secho(f"\nWork with the agent interactively: hangar sb attach {x['sandbox_id']}  then  "
                    f"{x['resume_command']}", fg="cyan")


@session_app.command("new")
def session_new(
    name: str = typer.Argument(..., help="Short name you'll use to come back to it, e.g. csv-fix."),
    message: str = typer.Argument(None, help="First thing to ask the agent (optional)."),
    env: str | None = typer.Option(None, "--env", "-e", help="Environment (default: the repo's mapped one)."),
    repo: str | None = typer.Option(None, help="Git URL (default: the environment's repo)."),
    base: str | None = typer.Option(None, help="Base branch (default: the repo's default branch)."),
    harness: str | None = None,
    model: str | None = None,
    idle: int | None = typer.Option(None, help="Minutes idle before suspending (0 = never)."),
    wait: bool = typer.Option(False, "--wait", "-w", help="Follow it until the agent finishes."),
    max_cost: float | None = typer.Option(None, "--max-cost", help="Budget: USD per agent turn."),
    max_tokens: int | None = typer.Option(None, "--max-tokens", help="Budget: tokens per agent turn."),
    max_minutes: int | None = typer.Option(None, "--max-minutes", help="Budget: minutes per agent turn."),
    file: list[Path] = typer.Option([], "--file", help="File to hand the agent (repeatable)."),
    text: list[str] = typer.Option([], "--text", help="Text to hand the agent (repeatable)."),
    from_local: bool = typer.Option(False, "--from-local", help="Continue this checkout in the cloud: hand over "
                                    "its unpushed commits and uncommitted changes (and default --repo/--base)."),
    schema: Path | None = typer.Option(None, "--schema", help="JSON Schema file for a structured result."),
    approvals: str | None = typer.Option(None, "--approvals", help="Tool approvals: ask (you answer, see `hangar "
                                         "session approvals`), deny-risky, governed (Tower decides risky calls), "
                                         "or auto (default: the environment's)."),
):
    """Start a session. Example:  hangar session new csv-fix "fix unicode in CSV export" -e hangar-jobs -w

    Continue local work in the cloud:  hangar session new csv-fix "finish this and add tests" --from-local -w"""
    items = _attachments(file, text)  # workstream E
    if from_local:
        if not message:
            typer.secho("--from-local needs a message for the agent", fg="red", err=True)
            raise typer.Exit(2)
        local, info = _from_local()
        items += local
        repo, base = repo or info["repo"], base or info["base_branch"]
    x = _call("POST", "/api/sessions", json={"name": name, "message": message, "environment": env, "repo": repo,
                                              "base_branch": base, "harness": harness, "model": model,
                                              "idle_minutes": idle, "context": items,
                                              "budget": _budget(max_minutes, max_tokens, max_cost),
                                              **({"output_schema": _schema(schema)} if schema else {}),
                                              **({"approvals": approvals} if approvals else {})})
    typer.secho(f"{x['name']} ({x['id']}) {x['state']} on {x['branch']}", fg="green")
    if wait:
        _print_summary(_wait_session(x["id"]))


@session_app.command("list")
def session_list(all_: bool = typer.Option(False, "--all", help="Include archived."),
                 as_json: bool = typer.Option(False, "--json")):
    xs = _call("GET", "/api/sessions", params={"include_archived": all_})
    if as_json:
        return _print(xs)
    if not xs:
        typer.echo("No sessions. Start one with: hangar session new <name> \"<what to do>\" --env <env>")
    for x in xs:
        typer.echo(_session_line(x))


@session_app.command("get")
def session_get(ref: str):
    _print(_call("GET", f"/api/sessions/{ref}"))


@session_app.command("open")
def session_open(ref: str, harness: str | None = None,
                 wait: bool = typer.Option(True, "--wait/--no-wait", help="Wait until the sandbox is ready.")):
    """Boot a sandbox for a session and restore where it left off."""
    x = _call("POST", f"/api/sessions/{ref}/open", json={"harness": harness})
    typer.secho(f"{x['name']} {x['state']}", fg="green")
    if wait:
        x = _wait_session(ref)
        _print_summary(x)


@session_app.command("send")
def session_send(ref: str, message: str, wait: bool = typer.Option(True, "--wait/--no-wait"),
                 file: list[Path] = typer.Option([], "--file", help="File to hand the agent (repeatable)."),
                 text: list[str] = typer.Option([], "--text", help="Text to hand the agent (repeatable)."),
                 schema: Path | None = typer.Option(None, "--schema", help="JSON Schema file for a structured "
                                                    "result.")):
    """Continue a session: the agent resumes its conversation (booting the session first if needed). If the agent
    asked a question, the message answers it."""
    x = _call("POST", f"/api/sessions/{ref}/send", json={
        "message": message, "context": _attachments(file, text),
        **({"output_schema": _schema(schema)} if schema else {})})
    typer.secho(f"{x['name']} {x['state']}", fg="green")
    if wait:
        _print_summary(_wait_session(ref))


@session_app.command("suspend")
def session_suspend(ref: str):
    x = _call("POST", f"/api/sessions/{ref}/suspend")
    typer.echo(f"{x['name']} suspending")


@session_app.command("archive")
def session_archive(ref: str):
    x = _call("POST", f"/api/sessions/{ref}/archive")
    typer.echo(f"{x['name']} {x['state']}")


@session_app.command("events")
def session_events(ref: str, since: int = typer.Option(0, help="Only events after this seq."),
                   follow: bool = typer.Option(False, "--follow", "-f", help="Keep printing until the turn ends."),
                   as_json: bool = typer.Option(False, "--json", help="One JSON event per line.")):
    """What the agent did in this session's turns: messages, commands, file changes, errors and usage."""
    def settled() -> bool:
        x = _call("GET", f"/api/sessions/{ref}")
        return x["state"] in _SES_SETTLED and not x.get("busy")

    _follow_events(f"/api/sessions/{ref}/events", settled, since, follow, as_json)


@session_app.command("fork")
def session_fork(
    ref: str,
    message: str = typer.Argument(None, help="Give every fork this message right away (optional)."),
    n: int = typer.Option(2, "-n", help="How many forks."),
    harness: str | None = typer.Option(None, help="Run the forks with another harness (summary handoff)."),
    name: list[str] = typer.Option([], "--name", help="Name for each fork (repeat n times)."),
    wait: bool = typer.Option(False, "--wait", "-w", help="Wait until every fork is ready (or its turn is done)."),
):
    """Branch a session into N sessions from its latest state. Example:  hangar session fork csv-fix -n 3"""
    x = _call("POST", f"/api/sessions/{ref}/fork", json={"n": n, "message": message, "harness": harness,
                                                         "names": name or None})
    for c in x["forks"]:
        typer.secho(f"{c['name']} ({c['id']}) {c['state']} on {c['branch']}", fg="green")
    if wait:
        for c in x["forks"]:
            typer.echo(f"{c['name']}:")
            _print_summary(_wait_session(c["id"]))


@session_app.command("keep")
def session_keep(ref: str, idle: int = typer.Option(..., "--idle", help="Minutes idle before suspending; 0 = never.")):
    """Change how long a session may sit idle (activity in its sandbox always keeps it up)."""
    x = _call("POST", f"/api/sessions/{ref}/idle", json={"idle_minutes": idle})
    typer.echo(f"{x['name']}: suspends after {x['idle_minutes']} idle minutes" if x["idle_minutes"]
               else f"{x['name']}: stays up until you suspend it")


# ---------------------------------------------------------------------------- workstream E: context exchange
def _attachments(files: list[Path], texts: list[str]) -> list[dict]:
    import base64 as b64

    items: list[dict] = []
    for pth in files:
        data = pth.expanduser().read_bytes()
        try:
            items.append({"name": pth.name, "kind": "file", "content": data.decode()})
        except UnicodeDecodeError:
            items.append({"name": pth.name, "kind": "file", "content": b64.b64encode(data).decode(),
                          "encoding": "base64"})
    items += [{"name": f"note-{i + 1}.md", "kind": "text", "content": t} for i, t in enumerate(texts)]
    return items


def _schema(path: Path) -> dict:
    try:
        return json.loads(path.expanduser().read_text())
    except (OSError, ValueError) as e:
        typer.secho(f"can't read the schema {path}: {e}", fg="red", err=True)
        raise typer.Exit(2) from e


def _from_local() -> tuple[list[dict], dict]:
    from hangar.exchange import ExchangeError, from_local

    try:
        items, info = from_local(Path.cwd())
    except ExchangeError as e:
        typer.secho(str(e), fg="red", err=True)
        raise typer.Exit(2) from e
    parts = [f"{info['commits']} unpushed commit(s)"] if info["commits"] else []
    if info["patch_bytes"]:
        parts.append(f"uncommitted changes ({info['patch_bytes']} bytes)")
    typer.secho(f"handing over {' and '.join(parts) or 'nothing new (the checkout matches the remote)'}"
                + (f" on top of {info['base_branch']}" if info["base_branch"] else ""), fg="cyan")
    return items, info


def _print_exchange(t: dict, answer_cmd: str) -> None:
    if t.get("data") is not None or t.get("result") is not None:
        typer.secho("\nResult:", fg="cyan")
        typer.echo(json.dumps(t.get("data") if "data" in t else t.get("result"), indent=2))
    if t.get("result_error"):
        typer.secho(f"\nNo valid result: {t['result_error']}", fg="yellow")
    if t.get("artifacts"):
        typer.secho("\nArtifacts:", fg="cyan")
        for a in t["artifacts"]:
            typer.echo(f"  turn {a['turn']}  {a['path']}  ({a['size']} bytes)")
    if t.get("question"):
        typer.secho(f"\nThe agent asks:\n{t['question']}", fg="yellow")
        typer.secho(f"\nAnswer with: {answer_cmd} \"<your answer>\"", fg="cyan")


@session_app.command("artifacts")
def session_artifacts(ref: str, get: str | None = typer.Option(None, "--get", help="Download this artifact."),
                      turn: int | None = typer.Option(None, "--turn", help="Which turn's (default: the latest)."),
                      out: Path | None = typer.Option(None, "--out", "-o", help="Where to save (default: its name).")):
    """List the files the agent handed back, or download one with --get PATH."""
    arts = _call("GET", f"/api/sessions/{ref}/artifacts")
    if not get:
        if not arts:
            typer.echo("No artifacts yet.")
        for a in arts:
            typer.echo(f"turn {a['turn']:<3} {a['size']:>10}  {a['path']}")
        return
    match = [a for a in arts if a["path"] == get and (turn is None or a["turn"] == turn)]
    if not match:
        typer.secho(f"no artifact '{get}'" + (f" on turn {turn}" if turn else ""), fg="red", err=True)
        raise typer.Exit(1)
    a = match[-1]
    from urllib.parse import quote

    with _client() as c:
        r = c.get(f"/api/sessions/{ref}/artifacts/{a['turn']}/{quote(a['path'])}")
    if r.status_code >= 400:
        typer.secho(f"error {r.status_code}: {r.text[:300]}", fg="red", err=True)
        raise typer.Exit(1)
    dest = out or Path(Path(a["path"]).name)
    dest.write_bytes(r.content)
    typer.secho(f"saved {dest} ({len(r.content)} bytes)", fg="green")


@session_app.command("patch")
def session_patch(ref: str, out: Path | None = typer.Option(None, "--out", "-o", help="Write the patch here."),
                  max_bytes: int | None = typer.Option(None, "--max-bytes")):
    """The session's work as one patch against its base (commits, uncommitted changes, new files)."""
    p = _call("GET", f"/api/sessions/{ref}/patch", params={"max_bytes": max_bytes} if max_bytes else {})
    if out:
        out.write_text(p["patch"])
        typer.secho(f"wrote {out}: {len(p['files'])} file(s) from {p['source']}"
                    + (" (truncated)" if p["truncated"] else ""), fg="green")
    else:
        sys.stdout.write(p["patch"])
    if p["truncated"]:
        typer.secho("the patch was truncated; use `hangar session pull` for all of it", fg="yellow", err=True)


@session_app.command("pull")
def session_pull(ref: str,
                 checkout: bool = typer.Option(False, "--checkout", help="Switch to the branch and apply the "
                                               "session's uncommitted changes to your working tree."),
                 force: bool = typer.Option(False, "--force", help="Replace a local hangar/<name> branch that has "
                                            "commits the session doesn't."),
                 refresh: bool = typer.Option(True, "--refresh/--no-refresh", help="Checkpoint a running session "
                                              "first, so you get its latest state."),
                 repo_dir: Path = typer.Option(Path("."), "--dir", help="The local clone (default: here).")):
    """Bring a session's work into this clone: its commits on branch hangar/<name> (even if never pushed), and its
    uncommitted changes (applied with --checkout). Your current branch is left alone without --checkout."""
    from hangar.exchange import ExchangeError, pull_into

    x = _call("GET", f"/api/sessions/{ref}")
    if refresh and x.get("sandbox_id"):
        _call("POST", f"/api/sessions/{ref}/checkpoint")
    m = _call("GET", f"/api/sessions/{ref}/pull")
    parts: dict[str, bytes] = {}
    with _client() as c:
        for part in m["parts"]:
            r = c.get(f"/api/sessions/{ref}/pull/{m['checkpoint']}/{part}")
            if r.status_code >= 400:
                typer.secho(f"error {r.status_code} fetching {part}: {r.text[:300]}", fg="red", err=True)
                raise typer.Exit(1)
            parts[part] = r.content
    try:
        notes = pull_into(repo_dir, x["name"], m, parts, checkout=checkout, force=force)
    except ExchangeError as e:
        typer.secho(str(e), fg="red", err=True)
        raise typer.Exit(1) from e
    for n in notes:
        typer.echo(n)
    for w in m.get("warnings") or []:
        typer.secho(f"warning from the checkpoint: {w}", fg="yellow")


@app.command("doctor")
def doctor_cmd(as_json: bool = typer.Option(False, "--json"),
               fix: bool = typer.Option(False, "--fix", help="Offer to apply each safe automatic fix."),
               yes: bool = typer.Option(False, "--yes", "-y", help="With --fix: apply them without asking."),
               local: bool = typer.Option(False, "--local", help="Check this machine instead, before any server: "
                                          "no login, no network needed (`hangar up` runs it first)."),
               port: int | None = typer.Option(None, "--port", help="With --local: the port `hangar up` would use "
                                               "(8787)."),
               env: list[str] = typer.Option([], "--env", "-e", help="With --local: an environment `hangar up` "
                                             "would build, for its harnesses' hosts (repeatable; claude-python).")):
    """Check this hangar for the things that break jobs and sessions, with the fix for each."""
    if local:  # --- KAN-351: no server, no login
        if fix:
            typer.secho("--fix goes with a server's checks, not --local", fg="red", err=True)
            raise typer.Exit(2)
        from hangar.setup_cli import local_checks

        checks = local_checks(port or 8787, env or None)
    elif port is not None or env:
        typer.secho("--port and --env go with --local", fg="red", err=True)
        raise typer.Exit(2)
    else:
        checks = _call("GET", "/api/doctor")
    if as_json:  # --- KAN-351: --local exits 1 on a ✗ with --json too, so a setup script can stop on it
        _print(checks)
        raise typer.Exit(1 if local and any(c["status"] == "fail" for c in checks) else 0)
    marks = {"ok": ("✓", "green"), "warn": ("!", "yellow"), "fail": ("✗", "red")}
    for c in checks:
        mark, color = marks[c["status"]]
        typer.secho(f"{mark} {c['name']}: {c['detail']}", fg=color)
        if c.get("fix"):
            typer.echo(f"    fix: {c['fix']}" + ("   (automatic: hangar doctor --fix)" if c.get("action") else ""))
    if fix:  # --- workstream setup
        from hangar.setup_cli import doctor_fix

        typer.echo("")
        if doctor_fix(checks, yes):
            typer.echo("\nChecking again:")
            checks = _call("GET", "/api/doctor")
            for c in checks:
                if c["status"] != "ok":
                    mark, color = marks[c["status"]]
                    typer.secho(f"{mark} {c['name']}: {c['detail']}", fg=color)
    fails = sum(c["status"] == "fail" for c in checks)
    warns = sum(c["status"] == "warn" for c in checks)
    typer.echo(f"\n{fails} problem(s)" if fails else f"\nno problems; {warns} warning(s) above, each with its fix"
               if warns else "\nall good")
    raise typer.Exit(1 if fails else 0)


# ---------------------------------------------------------------------------- triggers (workstream A)
schedule_app = typer.Typer(no_args_is_help=True, help="Scheduled jobs: submit the same job on a cron schedule.")
app.add_typer(schedule_app, name="schedule")


@job_app.command("approve")
def job_approve(job_id: str):
    """Let a job that is waiting for approval run (it was started by someone outside the trusted list)."""
    j = _call("POST", f"/api/jobs/{job_id}/approve")
    typer.secho(f"{j['id']} {j['state']}", fg="green")


@job_app.command("reject")
def job_reject(job_id: str):
    """Drop a job that is waiting for approval."""
    j = _call("POST", f"/api/jobs/{job_id}/reject")
    typer.echo(f"{j['id']} {j['state']}")


def _schedule_line(x: dict) -> str:
    state = "on" if x["enabled"] else "off"
    nxt = x.get("next_run") or "-"
    return f"{x['name']:24} {state:3} {x['cron']:16} {x['timezone']:18} next {nxt:22} {x.get('last_job_id') or ''}"


@schedule_app.command("create")
def schedule_create(
    name: str = typer.Argument(..., help="Short name, e.g. nightly-deps."),
    instructions: str = typer.Argument(..., help="What the agent should do on each run."),
    cron: str = typer.Option(..., "--cron", help="5 fields: minute hour day month weekday, e.g. '0 9 * * 1-5'."),
    tz: str = typer.Option("UTC", "--tz", help="IANA timezone the cron is in, e.g. America/New_York."),
    repo: str | None = typer.Option(None, help="Git URL (default: the environment's repo)."),
    env: str | None = typer.Option(None, "--env", "-e", help="Environment (default: the repo's mapped one)."),
    title: str | None = None,
    harness: str | None = None,
    model: str | None = None,
    verify: str | None = typer.Option(None, help="The repo's own check, e.g. 'pytest -q'."),
    deliver: str = typer.Option("draft_pr", help="draft_pr | pr | branch | none"),
    allow_overlap: bool = typer.Option(False, "--allow-overlap", help="Run even if the last run is still going."),
    disabled: bool = typer.Option(False, "--disabled", help="Create it switched off."),
):
    """Example:  hangar schedule create deps "update dependencies and fix what breaks" --cron "0 6 * * 1" -e python"""
    job = {k: v for k, v in dict(instructions=instructions, repo=repo, environment=env, title=title, harness=harness,
                                 model=model, verify=verify, deliver=deliver).items() if v is not None}
    x = _call("POST", "/api/schedules", json={"name": name, "cron": cron, "timezone": tz, "job": job,
                                               "allow_overlap": allow_overlap, "enabled": not disabled})
    typer.secho(f"{x['name']} ({x['id']}): next run {x.get('next_run') or '(disabled)'}", fg="green")


@schedule_app.command("list")
def schedule_list(as_json: bool = typer.Option(False, "--json")):
    xs = _call("GET", "/api/schedules")
    if as_json:
        return _print(xs)
    if not xs:
        typer.echo("No schedules.")
    for x in xs:
        typer.echo(_schedule_line(x))


@schedule_app.command("get")
def schedule_get(ref: str):
    _print(_call("GET", f"/api/schedules/{ref}"))


@schedule_app.command("enable")
def schedule_enable(ref: str):
    typer.echo(_schedule_line(_call("PATCH", f"/api/schedules/{ref}", json={"enabled": True})))


@schedule_app.command("disable")
def schedule_disable(ref: str):
    typer.echo(_schedule_line(_call("PATCH", f"/api/schedules/{ref}", json={"enabled": False})))


@schedule_app.command("run")
def schedule_run(ref: str):
    """Submit the schedule's job now (its regular runs are unaffected)."""
    j = _call("POST", f"/api/schedules/{ref}/run")
    typer.secho(f"{j['id']} {j['state']}: {j['title']}", fg="green")


@schedule_app.command("rm")
def schedule_rm(ref: str):
    typer.echo(f"deleted {_call('DELETE', f'/api/schedules/{ref}')['deleted']}")


# ---------------------------------------------------------------------------- frontdoor: per-repo policy (repo_cli.py)
from hangar.repo_cli import repo_app as _repo_app  # noqa: E402

app.add_typer(_repo_app, name="repo")

# ---------------------------------------------------------------------------- change sets (changeset_cli.py)
from hangar.changeset_cli import changeset_app as _changeset_app  # noqa: E402

app.add_typer(_changeset_app, name="changeset")

# ---------------------------------------------------------------------------- #182: the eval budget (eval_cli.py)
from hangar.eval_cli import eval_app as _eval_app  # noqa: E402

app.add_typer(_eval_app, name="eval")

# ---------------------------------------------------------------------------- harness locks (harness_cli.py, #133)
from hangar.harness_cli import harness_app as _harness_app  # noqa: E402

app.add_typer(_harness_app, name="harness")

# ---------------------------------------------------------------------------- envbuilds: repo builds (envbuilds_cli.py)
from hangar import envbuilds_cli as _envbuilds  # noqa: E402

_envbuilds.register(env_app)
_envbuilds.register_sb(sb_app)
from hangar import autoinstall_cli as _autoinstall  # noqa: E402  --- autoinstall: hangar env setup

_autoinstall.register(env_app)
from hangar.localenv import local_app as _local_app  # noqa: E402  --- KAN-472: hangar env local

env_app.add_typer(_local_app, name="local")
# ---------------------------------------------------------------------------- --- landing: hangar inbox (inbox_cli.py)
from hangar import inbox_cli as _inbox  # noqa: E402

_inbox.register(app)
# ---------------------------------------------------------------------------- --- outbox (#163, #189): outbox_cli.py
from hangar import outbox_cli as _outbox  # noqa: E402

_outbox.register(app, session_app)

# ---------------------------------------------------------------------------- --- #168: metrics_cli.py
from hangar import metrics_cli as _metrics  # noqa: E402

_metrics.register(app)

# ---------------------------------------------------------------------------- --- #169: review_cli.py
from hangar import review_cli as _review  # noqa: E402

_review.register(app)

# ---------------------------------------------------------------------------- workstream steer (steer_cli.py)
from hangar import steer_cli as _steer  # noqa: E402

_steer.register(session_app)

# ---------------------------------------------------------------------------- images (images_cli.py)
from hangar.images_cli import images_app as _images_app  # noqa: E402

app.add_typer(_images_app, name="images")

# ---------------------------------------------------------------------------- workstream setup (setup_cli.py)
from hangar import setup_cli as _setup  # noqa: E402

app.command("up")(_setup.up)
app.command("down")(_setup.down)
app.command("connect")(_setup.connect)
app.add_typer(_setup.setup_app, name="setup")
app.add_typer(_setup.config_app, name="config")

# ---------------------------------------------------------------------------- --- identity: people (people_cli.py)
from hangar.people_cli import person_app as _person_app  # noqa: E402

app.add_typer(_person_app, name="person")
from hangar.governance_cli import governance_app as _governance_app  # noqa: E402  --- KAN-33: break-glass

app.add_typer(_governance_app, name="governance")

# ---------------------------------------------------------------------------- --- computer (computer_cli.py)
from hangar import computer_cli as _computer  # noqa: E402

app.add_typer(_computer.requests_app, name="requests")
app.command("screen")(_computer.screen)
# ---------------------------------------------------------------------------- --- ops: power (power_cli.py)
from hangar.power_cli import power_app as _power_app  # noqa: E402

app.add_typer(_power_app, name="power")


# ---------------------------------------------------------------------------- overnight/sweep: database backups
admin_app = typer.Typer(no_args_is_help=True, help="Database backups and restores (docs/gke.md), rotating "
                        "the vault key (docs/security/README.md), and purging a person or exporting a job "
                        "(docs/security/data-handling.md).")
app.add_typer(admin_app, name="admin")


@admin_app.command("backup")
def admin_backup():
    """Back up hangar's database now (encrypted with the vault key, into the session store)."""
    r = _call("POST", "/api/admin/backup")
    typer.secho(f"backed up {r['db_bytes']} bytes as {r['name']} in {r['where']}", fg="green")
    for name in r["pruned"]:
        typer.echo(f"deleted the older {name}")


@admin_app.command("backups")
def admin_backups(as_json: bool = typer.Option(False, "--json")):
    """List the backups, newest first."""
    r = _call("GET", "/api/admin/backups")
    if as_json:
        return _print(r)
    every = f"every {r['every_hours']:g} h" if r["every_hours"] else "not scheduled (HANGAR_BACKUP_HOURS)"
    typer.echo(f"{r['where']}: {every}, newest {r['keep']} kept")
    for b in r["backups"]:
        typer.echo(f"  {b['name']}")


@admin_app.command("restore")
def admin_restore(name: str = typer.Argument(..., help="A backup name from `hangar admin backups`, or latest."),
                  local: bool = typer.Option(False, "--local", help="Stage it from this machine's HANGAR_* "
                                             "environment and data dir, for a hangar that isn't running.")):
    """Stage a backup; the next start of hangar swaps it in and keeps the current database aside."""
    if local:
        import asyncio

        from hangar.backup import BackupError, Backups, backup_store
        from hangar.checkpoints import make_store
        from hangar.config import get_settings
        from hangar.store import Store
        from hangar.vault import Vault

        s = get_settings()
        key_file = s.data_dir / "secret.key"
        if not s.secret_key and not key_file.exists():
            typer.secho("no vault key: set HANGAR_SECRET_KEY to the key the backup was made with", fg="red", err=True)
            raise typer.Exit(1)
        from hangar import keys  # --- review: every key, the key file's retired ones too (older backups)

        vault = Vault(Store(":memory:"), keys.KeyRing(keys.load_keys(s.secret_key, s.data_dir)))

        async def stage() -> dict:
            blobs = backup_store(s, make_store(s.session_store, s.data_dir))  # --- durable: HANGAR_BACKUP_STORE
            try:
                return await Backups(s, vault, blobs).stage(name)
            finally:
                if close := getattr(blobs, "close", None):
                    await close()

        try:
            r = asyncio.run(stage())
        except BackupError as e:
            typer.secho(str(e), fg="red", err=True)
            raise typer.Exit(1) from e
    else:
        r = _call("POST", "/api/admin/restore", json={"name": name})
    typer.secho(f"staged {r['name']} ({r['db_bytes']} bytes). Restart hangar to swap it in "
                "(on GKE: kubectl -n hangar rollout restart deploy/hangar).", fg="green")


# --- durable: rotating the vault key (keys.py, docs/security/vault-key.md#rotating-the-vault-key)
@admin_app.command("rotate-key")
def admin_rotate_key(status: bool = typer.Option(False, "--status", help="Only show where the rotation is."),
                     retire: bool = typer.Option(False, "--retire", help="Retire the old key now that the pass is "
                                                 "done (hangar does it on its own once nothing holds it)."),
                     force: bool = typer.Option(False, "--force", help="With --retire: even with sandboxes from "
                                                "before the rotation still running."),
                     as_json: bool = typer.Option(False, "--json")):
    """Rotate the vault key: re-seal the vault now, re-encrypt checkpoints and backups in the background, then retire
    the old key. With HANGAR_SECRET_KEY, put the new key first there (in Secret Manager, then the hangar Secret) and
    restart hangar before running this; with a key file, this writes the new key."""
    if status:
        r = _call("GET", "/api/admin/rotate-key")
    elif retire:
        r = _call("POST", "/api/admin/rotate-key/retire", params={"force": "true"} if force else None)
    else:
        r = _call("POST", "/api/admin/rotate-key")
    if as_json:
        return _print(r)
    for k in r["keys"]:
        flags = ", ".join(f for f, on in (("encrypts", k["first"]), ("retired", k["retired"])) if on)
        typer.echo(f"key {k['id']}" + (f" ({flags})" if flags else ""))
    rot = r.get("rotation") or {}
    if rot:
        typer.echo(f"rotation {rot.get('old')} -> {rot.get('new')}: {rot.get('phase')}"
                   + (f", {rot['sealed_rows']} database rows re-sealed" if rot.get("sealed_rows") is not None else ""))
        for name, p in (rot.get("passes") or {}).items():
            typer.echo(f"  {name}: {p.get('checked', 0)}/{p.get('objects', '?')} checked, {p.get('rotated', 0)} "
                       f"re-encrypted" + (", done" if p.get("finished") else "")
                       + (f"; can't be read by hangar: {p['unreachable']}" if p.get("unreachable") else ""))
        if rot.get("error"):
            typer.secho(f"  last error: {rot['error']}", fg="yellow")
    for b in r.get("blockers") or []:
        typer.echo(f"  still running from before the rotation: {b}")
    typer.secho(f"next: {r['next']}", fg="green")


# --- KAN-296: data handling (datahandling.py, docs/security/data-handling.md)
@admin_app.command("purge")
def admin_purge(person: str = typer.Option(..., "--person", help="The person's id (`hangar person ls`)."),
                dry_run: bool = typer.Option(False, "--dry-run", help="Only count what would be deleted."),
                yes: bool = typer.Option(False, "--yes", help="Don't ask before deleting."),
                as_json: bool = typer.Option(False, "--json")):
    """Delete everything hangar holds about one person: sessions, jobs, artifacts, outbox records, personal
    credentials, tokens and the person. Their audit entries stay, under a stable pseudonym. Can't be undone."""
    plan = _call("POST", "/api/admin/purge", json={"person": person, "dry_run": True})
    if dry_run or not yes:
        if as_json and dry_run:
            return _print(plan)
        typer.echo(f"{person}: " + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in plan["deleted"].items() if n)
                   + (", the person" if plan["person_record"] else ""))
        if plan["exported_objects"]:
            typer.echo(f"  {len(plan['exported_objects'])} objects already exported to the outbox bucket stay "
                       "there until its retention (listed in --json)")
        if dry_run:
            return
        typer.confirm("Delete all of this? It can't be undone", abort=True)
    r = _call("POST", "/api/admin/purge", json={"person": person})
    if as_json:
        return _print(r)
    typer.secho(f"purged {person}: {r['audit_rows_redacted']} audit entries now name {r['pseudonym']}", fg="green")
    for e in r["errors"]:
        typer.secho(f"  {e}", fg="yellow")


@admin_app.command("export")
def admin_export(job: str = typer.Option(..., "--job", help="The job's id."),
                 out: Path | None = typer.Option(None, "--out",
                                                 help="Where to write it (default ./<job>-export.tar.gz).")):
    """One archive with a job's instructions, context, events, result, artifacts and audit entries, for review."""
    from urllib.parse import quote

    with _client() as c:
        r = c.get(f"/api/admin/export/jobs/{quote(job, safe='')}")
    if r.status_code >= 400:
        typer.secho(f"error {r.status_code}: {r.text[:300]}", fg="red", err=True)
        raise typer.Exit(1)
    dest = out or Path(f"{job}-export.tar.gz")
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # never readable by others, even briefly
    with os.fdopen(fd, "wb") as f:
        f.write(r.content)
    dest.chmod(0o600)  # an existing file keeps its mode through O_CREAT
    typer.secho(f"saved {dest} ({len(r.content)} bytes)", fg="green")


# ---------------------------------------------------------------------------- --- clouddoctor (ops_cli.py)
from hangar import ops_cli as _ops  # noqa: E402

_ops.register(app, admin_app, cred_app)
# ---------------------------------------------------------------------------- --- interfaces (interfaces_cli.py)
from hangar import interfaces_cli as _interfaces  # noqa: E402

_interfaces.register(app, session_app, job_app, env_app)
# ---------------------------------------------------------------------------- --- company-deploy: hangar apply
from hangar import apply_cli as _apply  # noqa: E402

_apply.register(app)
