# ArgoCD Image Updater Installation Guide

## Prerequisites

- Kubernetes cluster with Argo CD installed
- kubectl configured to access your cluster
- Argo CD v2.0+ if you use Git write-back

## Installation Methods

### Method 1: Kubernetes Manifests (Recommended for Quick Start)

```bash
# Install in argocd namespace (same as Argo CD)
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj-labs/argocd-image-updater/stable/config/install.yaml
```

### Method 2: Kustomize

Create a `kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: argocd

resources:
  - https://raw.githubusercontent.com/argoproj-labs/argocd-image-updater/stable/config/install.yaml
```

Apply with:

```bash
kubectl apply -k .
```

### Method 3: Helm

```bash
# Add Argo Helm repository
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update

# Install argocd-image-updater
helm install argocd-image-updater argo/argocd-image-updater \
  --namespace argocd \
  --create-namespace
```

#### Helm Values Example

```yaml
# values.yaml
replicaCount: 1

image:
  repository: quay.io/argoprojlabs/argocd-image-updater
  pullPolicy: Always
  tag: ""  # Uses chart appVersion

config:
  # Keys are written to the ConfigMap as they are, so use the flat dotted names
  # Log level (trace, debug, info, warn, error)
  log.level: info

  # Registries configuration
  registries: []
    # - name: Docker Hub
    #   prefix: docker.io
    #   api_url: https://registry-1.docker.io
    #   default: true

serviceAccount:
  create: true

rbac:
  enabled: true
```

### Method 4: Separate Namespace Installation

The manifests bring their own ServiceAccount (`argocd-image-updater-controller`) and namespaced Role. When the controller runs outside the Argo CD namespace it also needs to be told where to look, and a Role there.

> **Security Note:** Avoid granting cluster-wide access to secrets. The Role below is limited to the Argo CD namespace.

```bash
kubectl create namespace argocd-image-updater
kubectl apply -n argocd-image-updater -f https://raw.githubusercontent.com/argoproj-labs/argocd-image-updater/stable/config/install.yaml

# Watch the Argo CD namespace as well
kubectl set env -n argocd-image-updater deployment/argocd-image-updater-controller \
  ARGOCD_NAMESPACE=argocd \
  IMAGE_UPDATER_WATCH_NAMESPACES=argocd-image-updater,argocd

# Allow the controller to work in the Argo CD namespace
kubectl apply -f - <<EOF
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argocd-image-updater-argocd-ns-role
  namespace: argocd
rules:
  - apiGroups: [""]
    resources: ["secrets", "configmaps"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["events"]
    verbs: ["create"]
  - apiGroups: ["argocd-image-updater.argoproj.io"]
    resources: ["imageupdaters"]
    verbs: ["create", "delete", "get", "list", "patch", "update", "watch"]
  - apiGroups: ["argocd-image-updater.argoproj.io"]
    resources: ["imageupdaters/finalizers"]
    verbs: ["update"]
  - apiGroups: ["argocd-image-updater.argoproj.io"]
    resources: ["imageupdaters/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["argoproj.io"]
    resources: ["applications"]
    verbs: ["get", "list", "patch", "update", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argocd-image-updater-argocd-ns-rolebinding
  namespace: argocd
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argocd-image-updater-argocd-ns-role
subjects:
  - kind: ServiceAccount
    name: argocd-image-updater-controller
    namespace: argocd-image-updater
EOF
```

Two more points for this layout:

- `ImageUpdater` resources, and the secrets they name, belong in the Argo CD namespace, next to the Applications.
- `install.yaml` hardcodes `namespace: argocd` in the subjects of the metrics `ClusterRoleBinding` resources. Change them to your namespace if you scrape metrics.

For Applications in further namespaces, add each one to `IMAGE_UPDATER_WATCH_NAMESPACES` and repeat the Role and RoleBinding there.

## Post-Installation Verification

### Check Pod Status

```bash
kubectl get pods -n argocd -l app.kubernetes.io/name=argocd-image-updater
```

Expected output:

```
NAME                                               READY   STATUS    RESTARTS   AGE
argocd-image-updater-controller-xxxxxxxxxx-xxxxx   1/1     Running   0          1m
```

### Check Logs

```bash
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-image-updater -f
```

### Verify CRD Installation

```bash
kubectl get crd imageupdaters.argocd-image-updater.argoproj.io
```

## Configuration

### ConfigMap Configuration

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-image-updater-config
  namespace: argocd
data:
  registries.conf: |
    registries:
      - name: Docker Hub
        prefix: docker.io
        api_url: https://registry-1.docker.io
        default: true
      - name: GitHub Container Registry
        prefix: ghcr.io
        api_url: https://ghcr.io
      - name: Quay
        prefix: quay.io
        api_url: https://quay.io

  # Log level configuration
  log.level: info
```

### Environment Variables

The Deployment fills these from the ConfigMap key in the second column, so set the key rather than the variable.

| Variable | ConfigMap key | Description | Default |
|----------|---------------|-------------|---------|
| `IMAGE_UPDATER_INTERVAL` | `interval` | Time between checks | `2m0s` |
| `IMAGE_UPDATER_WATCH_NAMESPACES` | `watch.namespaces` | Namespaces to watch (comma-separated, or `*`) | the controller's own |
| `ARGOCD_NAMESPACE` | `argocd.namespace` | Namespace where Argo CD is installed | the controller's own |
| `MAX_CONCURRENT_APPS` | `max_concurrent_apps` | Applications processed at once | `10` |
| `IMAGE_UPDATER_LOGLEVEL` | `log.level` | Log level | `info` |

The controller talks to the Kubernetes API, not to the Argo CD API server, so it needs no Argo CD address or token.

## Upgrading

### From Manifests

```bash
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj-labs/argocd-image-updater/stable/config/install.yaml
```

### From Helm

```bash
helm repo update
helm upgrade argocd-image-updater argo/argocd-image-updater -n argocd
```

## Uninstallation

Deleting `install.yaml` also deletes the CRD, and with it every `ImageUpdater` in the cluster. Export them first: `kubectl get imageupdaters -A -o yaml > imageupdaters-backup.yaml`. The Helm chart keeps the CRD by default (`crds.keep: true`).

### Manifests

```bash
kubectl delete -n argocd -f https://raw.githubusercontent.com/argoproj-labs/argocd-image-updater/stable/config/install.yaml
```

### Helm

```bash
helm uninstall argocd-image-updater -n argocd
```

## Troubleshooting Installation

### Pod Not Starting

Check events:

```bash
kubectl describe pod -n argocd -l app.kubernetes.io/name=argocd-image-updater
```

Common issues:

- Missing RBAC permissions
- Unable to reach the Kubernetes API server or a registry
- Missing ConfigMap or Secret

### Applications Not Found

Check that the ServiceAccount can read Applications in the watched namespace:

```bash
kubectl auth can-i list applications.argoproj.io -n argocd \
  --as=system:serviceaccount:argocd:argocd-image-updater-controller
```

### CRD Not Found

Install CRDs manually:

```bash
kubectl apply -f https://raw.githubusercontent.com/argoproj-labs/argocd-image-updater/stable/config/crd/bases/argocd-image-updater.argoproj.io_imageupdaters.yaml
```
