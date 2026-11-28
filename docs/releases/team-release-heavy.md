# The team release: steps 10f–10g, the heavy tier and build caches

For the admin upgrading to the [team release](team-release.md) (#75–#117): the new admission policy, the heavy tier, and where build caches are stored.

Earlier parts of step 10 are on [sandbox settings](team-release-environments.md); step 10h and step 11 are on [test results, models and the canary](team-release-models.md).

## 10f. The heavy tier

**Optional** (off until a `heavy` tier is configured; [environments.md](../environments/heavy-tier.md)). It gives Docker inside a VM of the sandbox's own, and the `large` and `xlarge` profiles.

### The admission policy

**Applied by step 5, whether you use the tier or not.** `kubectl apply -k deploy/k8s` now also applies `heavy-policy.yaml`: ValidatingAdmissionPolicies (Kubernetes 1.30 or later). They refuse:

- in `hangar-sandboxes`, privileged containers and added capabilities, unless the pod runs under a Kata runtime class;
- in `hangar-sandboxes`, host namespaces, `hostPath` volumes and `hostPort`, under any runtime;
- cluster-wide, a RuntimeClass named `kata*` whose handler isn't `kata*`.

hangar's own sandbox pods use none of these (heavy ones are privileged under Kata), so nothing changes for them. If anything else runs pods in `hangar-sandboxes`, check them first with `kubectl apply --dry-run=server`.

### The tier

**Required for it:** the heavy pool from step 4, then Kata on it and the tier in `hangar-site` ([gke.md §4a](../gke/microvms.md#4a-the-heavy-tier-optional)). The alternative is E2B or Cube microVMs ([microvm.md](../microvm.md#the-heavy-tier-on-microvms)).

```bash
KATA=1 bash deploy/gke/up.sh     # kata-deploy on the Kata and heavy pools
hangar config set HANGAR_TIERS '{"isolated": ["kubernetes"], "heavy": ["kubernetes"]}'   # keep your other tiers; restart
```

`HANGAR_HEAVY_RUNTIME_CLASS` (`kata-qemu-runtime-rs`) and `HANGAR_HEAVY_NODE_SELECTOR` (`true`) fit that setup.

**On a cluster with GKE's Agent Sandbox add-on (required there):** its policy refuses privileged Kata pods. Run the open-source Agent Sandbox controller instead of the add-on, or put the tier on microVMs (`HANGAR_TIERS='{"heavy": ["e2b"]}'`). [gke.md §4a](../gke/microvms.md#4a-the-heavy-tier-optional) has the trade-offs.

### Which repos get Docker

**Required per repo that asks: deny by default.** A heavy environment (an admin's `heavy: true` or `tier: heavy`) has it. A repo's own `.hangar/environment.yaml` asking for it (`heavy: true`) is only honored where you allow it. Otherwise it runs on the default tier, with the agent told why and how you enable it.

```bash
hangar repo set acme/app --heavy allow       # the repo's file may ask for Docker; `on`: all its sandboxes have it
hangar repo set acme/app --max-profile large # what a job or the repo's file may ask for
```

### Mirror, caps and the check

- **Docker Hub through hangar (optional).** With the remote repository from step 4, set `HANGAR_HEAVY_MIRROR=true` and `HANGAR_HEAVY_MIRROR_UPSTREAM` to terraform's `dockerhub_mirror` output. Heavy sandboxes then pull through hangar's read-only mirror on the gateway. `HANGAR_HEAVY_REGISTRY_MIRRORS='["https://mirror.gcr.io"]'` adds others.
- **Caps (optional).** `HANGAR_HEAVY_PERSON_MAX`: 3 `large` or larger and 1 `xlarge` per person. Work no person owns shares one bucket with the same caps.
- **Cost (optional).** `HANGAR_HEAVY_WARM_POOLS` is off, because a warm heavy node costs ([team-scale.md](../team-scale/heavy-tier.md)).
- **Check it:** `bash scripts/acceptance/gke.sh --only heavy`. It runs a Compose Postgres and a Testcontainers test, and checks that no metadata server is reachable from inside the VM.

## 10g. Build caches

On by default; **`HANGAR_GATEWAY_URL` is required** for them, which every gateway-mode install already sets. Sandboxes reach `/cache` on the gateway's port with its grant.

There is nothing else to do on GKE. Objects go to the session bucket's `caches/` prefix, which hangar's service account can already write ([caches.md](../caches.md)).

- **A bucket of its own (optional):** create one and give hangar's service account `roles/storage.objectAdmin` on it (it writes, reads and evicts). Then run `hangar config set HANGAR_BUILD_CACHE_STORE gs://<bucket>` and restart. Objects are sealed with the vault key, as checkpoints are.
- **Sizes (optional):** `HANGAR_BUILD_CACHE_MAX_GB` (100 in a bucket, 10 on Docker's data volume), `HANGAR_BUILD_CACHE_REPO_MAX_GB` (20) and `HANGAR_BUILD_CACHE_RETENTION_DAYS` (14). Docker's data volume holds the database too, so size it. `hangar status` shows the sizes; `hangar admin caches purge` empties a repo's.
- **Off:** `HANGAR_BUILD_CACHES=false` (restart).

## Next

<div class="af-next" markdown>

- [Steps 10h–11, test results, models and the canary](team-release-models.md) Test reports, model list keys, the harness canary and agent-led setup.
- [The heavy tier](../environments/heavy-tier.md) What a heavy environment gives a sandbox.

</div>
