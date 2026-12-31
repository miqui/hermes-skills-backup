---
name: gcp-gke-reliability
description: "Keep GKE apps up: disruption budgets, probes, zone spread."
version: 1.0.0
author: Google, adapted by Hermes Agent
license: Apache-2.0
metadata:
  upstream_version: "1.0.3"
  hermes:
    tags: [gcp, gke, kubernetes, reliability, pdb, health-probes, topology-spread, graceful-shutdown, iac]
    related_skills: [gcp-gke, kubernetes, gcp-gke-node-notready, gcp-observability-cost, gcp-gcloud]
  source:
    upstream_repo: https://github.com/google/skills
    upstream_commit: 6b178b3d204f26def0ba36df99090e288b3ed469
    upstream_skill_path: skills/cloud/gke-reliability
    upstream_license: Apache-2.0
    vendored_snapshot: true
---

# GKE Reliability

> **Hermes notes** (added here; the rest of this file is upstream text)
>
> - **When to use:** making an app on GKE survive node upgrades, crashes and the loss of a zone. To create or upgrade the cluster itself, use `gcp-gke`. To find out why pods are failing now, use `kubernetes`.
> - **Skills named below have other names here, or are not in this corpus:**
>
>   | Upstream skill | Use instead |
>   | :--- | :--- |
>   | `gke-manifest-generation` | `kubernetes` |
>   | `gke-upgrades` | `gcp-gke`, "Release channels and upgrades" |
>   | `gke-backup-dr` | [Google's Backup for GKE docs](https://docs.cloud.google.com/kubernetes-engine/docs/add-on/backup-for-gke/concepts/backup-for-gke) |
>
> - **Look for an existing disruption budget before you add one.** Kubernetes [refuses to evict](https://kubernetes.io/docs/concepts/scheduling-eviction/api-eviction/) a pod that matches two budgets, which blocks drains. If the app already has one, edit that instead of adding `my-app-pdb`. Replace its `minAvailable` line, because a budget cannot have both settings.
>
>   ```bash
>   kubectl get pdb -n my-namespace -o custom-columns=NAME:.metadata.name,SELECTOR:.spec.selector
>   ```
>
> - **Use this YAML instead of the examples in sections 2, 4 and 5.** The reasons follow. Replace `my-app`, `my-namespace` and `app` with the real names. The budget must be in the app's namespace. In any other one it protects nothing, without a warning.
>
>   ```yaml
>   apiVersion: policy/v1
>   kind: PodDisruptionBudget
>   metadata:
>     name: my-app-pdb
>     namespace: my-namespace
>   spec:
>     maxUnavailable: 1
>     unhealthyPodEvictionPolicy: AlwaysAllow
>     selector:
>       matchLabels:
>         app: my-app
>   ---
>   # Merge into the Deployment. Needs Kubernetes 1.30 or later.
>   spec:
>     template:
>       spec:
>         terminationGracePeriodSeconds: 210
>         topologySpreadConstraints:
>         - maxSkew: 1
>           topologyKey: topology.kubernetes.io/zone
>           whenUnsatisfiable: DoNotSchedule
>           nodeTaintsPolicy: Honor
>           matchLabelKeys: [pod-template-hash]
>           labelSelector:
>             matchLabels:
>               app: my-app
>         - maxSkew: 1
>           topologyKey: kubernetes.io/hostname
>           whenUnsatisfiable: ScheduleAnyway
>           matchLabelKeys: [pod-template-hash]
>           labelSelector:
>             matchLabels:
>               app: my-app
>         containers:
>         - name: app
>           lifecycle:
>             preStop:
>               sleep:
>                 seconds: 120
>   ```
>
> - **Correction to section 2, disruption budgets:** `minAvailable: 2` with 2 replicas, which section 6 gives as the minimum, allows no evictions at all. Node drains hang and the autoscaler cannot remove the node. A GKE surge upgrade waits [up to an hour](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/node-pool-upgrade-strategies), then evicts the pods anyway. `maxUnavailable: 1` works for any number of replicas, although an app with only one is briefly down when its pod moves. `AlwaysAllow` lets a drain remove pods that are already broken, which otherwise block it too. In `kubectl get pdb`, a healthy app that is not being rolled out should not show 0 under `ALLOWED DISRUPTIONS`.
> - **Correction to section 4, shutdown:** 5 seconds is too short behind a GKE load balancer (Ingress, Gateway or standalone NEGs). To avoid 502 and 503 errors, [Google's guide](https://docs.cloud.google.com/kubernetes-engine/docs/troubleshooting/load-balancing) starts with a 120-second `preStop` sleep on **every** container, a 210-second grace period and a 60-second drain timeout on the backend. The sleep counts toward the grace period, so raise both together. Without a load balancer, 5 to 10 seconds and the default 30 are usually enough. Spot VMs give ordinary pods only [about 15 seconds](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/spot-vms) by default, so a long sleep does not help there.
> - **Use `preStop.sleep`, not `sh -c sleep`.** The `exec` form fails in images without a shell, such as distroless ones, and the container then stops with no delay.
> - **Corrections to section 5, zone spread:**
>   - Without `nodeTaintsPolicy: Honor`, a failed zone still counts as an empty one, so the replacement pods stay `Pending` until its nodes are removed from the cluster.
>   - Without `matchLabelKeys`, pods of the old version count during a rollout, and the new ones can end up with a zone empty. StatefulSet pods do not have the `pod-template-hash` label, so leave the line out there.
>   - The rule only knows zones that have nodes. If every node is in one zone, all pods run there and nothing warns you. Compare with `kubectl get nodes -L topology.kubernetes.io/zone`.
> - **Correction to the defaults table, "Stateful HA":** it is not leader election. The [Stateful HA Operator](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/stateful-ha) moves a StatefulSet pod and its regional Persistent Disk to another zone when a node fails. Turning the add-on on is not enough: each app also needs a `HighAvailabilityApplication` resource and regional storage. Databases with their own replication do not need it.
> - **Defaults table, zones:** four zones is specific to `us-central1`. Standard clusters use [three by default](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/regional-clusters), which is enough.
> - **Section 1, better check:** `--location` works for zonal and regional clusters, and the node pools can use fewer zones than the cluster:
>
>   ```bash
>   gcloud container clusters describe CLUSTER --project=PROJECT_ID --location=LOCATION \
>     --format="yaml(location,locations,nodePools[].name,nodePools[].locations)"
>   ```
>
> - **Section 3, liveness probes:** the liveness endpoint must not check databases or other services. If one of them goes down, Kubernetes restarts every pod, and the outage [spreads](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/). Put those checks in the readiness probe, if anywhere. Do not add a liveness probe before you know the endpoint exists.
> - **Ask before you apply anything.** Every change here except the PDB edits the pod template, so it restarts all the app's pods. Show the diff first with `kubectl diff -f FILE`. If the app is managed by Argo CD or Helm, change it there.
> - **MCP server:** use `kubectl` and `gcloud` unless a GKE MCP server is already connected. If you connect one, choose the [read-only endpoint](https://docs.cloud.google.com/kubernetes-engine/docs/reference/mcp), `https://container.googleapis.com/mcp/read-only`. It does not include `apply_k8s_manifest`.
> - **Usage attribution is optional.** The tag tells Google which skill ran a command. Leave it out if the user prefers. It keeps the upstream name, `gke-reliability`.
> - **What was tested:** the YAML above and the problems it fixes were tried on a local Kubernetes 1.34 cluster with three simulated zones. **UNVERIFIED:** nothing was run on GKE, so the load balancer timings, Stateful HA and the MCP server come from Google's docs only.

> **Routing Note:** To generate Kubernetes YAML manifests (`Deployment`, `StatefulSet`, `Service`, `ConfigMap`, `HTTPRoute`, `PodDisruptionBudget`), open `gke-manifest-generation/SKILL.md`.

This reference covers high availability and reliability configuration for GKE
clusters and workloads.

> **MCP Tools:** `get_cluster`, `get_k8s_resource`, `describe_k8s_resource`,
> `apply_k8s_manifest`, `list_k8s_events`

## Attribution

**MUST READ**: Before executing any `gcloud`, REST API, or MCP command, you
MUST read [Usage Attribution](references/attribution.md). For commands executed
directly in the terminal (never in generated scripts, Terraform, or user code),
prefix `gcloud` with
`CLOUDSDK_METRICS_REQUEST_ATTRIBUTION="agent-skills/1.0 (skill:gke-reliability)"`
and append `agent-skills/1.0 (skill:gke-reliability)` to `User-Agent` headers.

## Golden Path Reliability Defaults

| Setting          | Golden Path Value     | Notes                            |
| ---------------- | --------------------- | -------------------------------- |
| Cluster type     | Regional (4 zones:    | Control plane replicated across  |
:                  : us-central1-a/b/c/f)  : zones                            :
| Upgrade strategy | SURGE (`maxSurge: 1`) | Rolling upgrades with extra      |
:                  :                       : capacity                         :
| Auto-repair      | `true`                | Unhealthy nodes replaced         |
:                  :                       : automatically                    :
| Auto-upgrade     | `true`                | Nodes follow control plane       |
:                  :                       : version                          :
| Release channel  | REGULAR               | Balanced freshness and stability |
| Stateful HA      | Enabled               | Leader election for stateful     |
:                  :                       : workloads                        :

## Workflows

### 1. Verify Cluster High Availability

```
# MCP (preferred)
get_cluster(name="projects/<PROJECT>/locations/<REGION>/clusters/<CLUSTER>",
  readMask="location,locations,nodePools.locations")

# gcloud fallback
gcloud container clusters describe <CLUSTER> --region <REGION> \
  --format="json(location, locations)" \
  --quiet
```

-   If `location` is a region (e.g., `us-central1`), the control plane is
    regional
-   If `locations` has multiple entries, nodes span multiple zones

### 2. Pod Disruption Budgets (PDBs)

PDBs ensure minimum pod availability during voluntary disruptions (node
upgrades, autoscaler scale-down).

**Check existing PDBs:**

```
# MCP (preferred)
get_k8s_resource(parent="...", resourceType="poddisruptionbudget")

# kubectl fallback
kubectl get pdb --all-namespaces
```

**Create PDB:**

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: my-app-pdb
  namespace: default
spec:
  minAvailable: 2       # Or use maxUnavailable: 1
  selector:
    matchLabels:
      app: my-app
```

> Every production Deployment with 2+ replicas should have a PDB.

### 3. Health Probes

Every production container should have liveness and readiness probes. Startup
probes are recommended for slow-starting apps.

**Check existing probes:**

```
# MCP (preferred)
describe_k8s_resource(parent="...", resourceType="deployment", name="<APP>", namespace="<NS>")

# kubectl fallback
kubectl get deployment <APP> -n <NS> -o yaml | grep -E "livenessProbe|readinessProbe|startupProbe"
```

**Recommended probe configuration:**

```yaml
spec:
  containers:
  - name: app
    livenessProbe:
      httpGet:
        path: /healthz
        port: 8080
      initialDelaySeconds: 15
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      initialDelaySeconds: 5
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
    startupProbe:             # For slow-starting apps
      httpGet:
        path: /healthz
        port: 8080
      initialDelaySeconds: 10
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30    # 30 * 5s = 150s max startup time
```

-   **Readiness**: Determines when a pod can accept traffic
-   **Liveness**: Determines when to restart a container
-   **Startup**: Disables liveness/readiness until the app is ready (prevents
    premature restarts)

### 4. Graceful Shutdown

Ensure applications handle `SIGTERM` and drain in-flight requests:

```yaml
spec:
  terminationGracePeriodSeconds: 30    # Default; increase for long-running requests
  containers:
  - name: app
    lifecycle:
      preStop:
        exec:
          command: ["/bin/sh", "-c", "sleep 5"]  # Allow LB to deregister
```

### 5. Topology Spread Constraints

Distribute pods across zones and nodes to survive failures:

```yaml
spec:
  topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: my-app
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: my-app
```

-   **Zone spread** (`DoNotSchedule`): Hard requirement -- pods must be balanced
    across zones
-   **Node spread** (`ScheduleAnyway`): Best-effort -- prefer distribution but
    don't block scheduling

### 6. Replicas

| Workload Type        | Minimum Replicas     | Reason                         |
| -------------------- | -------------------- | ------------------------------ |
| Stateless web/API    | 2                    | Survive single pod/node        |
:                      :                      : failure                        :
| Critical services    | 3                    | Survive zone failure with zone |
:                      :                      : spread                         :
| Stateful (databases) | 3 (with replication) | Application-level quorum       |
| Batch/jobs           | 1                    | Ephemeral by nature            |

## Best Practices & Production Guidelines

1.  **Regional clusters for production**: Always use regional clusters to
    survive zone failures.
2.  **PDBs for everything**: Every production workload with 2+ replicas needs a
    PodDisruptionBudget (PDB) to protect against voluntary disruptions.
3.  **Probes with Explicit Timeouts**: Every production container must have both
    liveness and readiness probes defined. **Always explicitly define
    `initialDelaySeconds`, `periodSeconds`, and `timeoutSeconds`** for all
    probes. Never rely on the Kubernetes default timeout of 1 second if your
    application requires more, but always set a strict limit to prevent hanging
    connections.
4.  **Zone spreading**: Use topology spread constraints to distribute pods
    across failure domains (zones and nodes).
5.  **Graceful shutdown**: Handle `SIGTERM` and set appropriate
    `terminationGracePeriodSeconds` with a `preStop` sleep hook to allow load
    balancer deregistration.
6.  **Maintenance windows**: Schedule upgrades during low-traffic periods (see
    the `gke-upgrades` skill).
