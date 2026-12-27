# ArgoCD Cluster Bootstrapping - Tools & Commands

Complete reference for CLI commands, scripts, and automation tools used in cluster bootstrapping.

---

## ArgoCD CLI Reference

### Authentication

```bash
# Login with SSO
argocd login argocd.example.com --sso

# Login with username (prompts for the password, keeps it out of shell history)
argocd login argocd.example.com --username admin

# Use an auth token (no login needed; `argocd login` ignores --auth-token)
export ARGOCD_SERVER=argocd.example.com
export ARGOCD_AUTH_TOKEN=<token>

# Check current context
argocd context

# Logout
argocd logout argocd.example.com
```

### Cluster Management

```bash
# List all clusters
argocd cluster list

# Add cluster by context name. Creates a service account with cluster-admin
# rights on that cluster; restrict it with --namespace where possible
argocd cluster add <context-name> --name <friendly-name>

# Add cluster with specific kubeconfig
argocd cluster add <context-name> \
  --name <friendly-name> \
  --kubeconfig /path/to/kubeconfig

# Get cluster details
argocd cluster get <cluster-name>

# Remove cluster (delete or move its applications first)
argocd cluster rm <cluster-name>

# Rotate cluster credentials
argocd cluster rotate-auth <cluster-name>
```

### Application Management

```bash
# List applications
argocd app list

# Filter by cluster
argocd app list --cluster <cluster-name-or-server-url>

# Filter by project
argocd app list --project <project-name>

# Get application details
argocd app get <app-name>

# Get application manifests
argocd app manifests <app-name>

# Sync application
argocd app sync <app-name>

# See what a prune would delete, then sync with prune
argocd app diff <app-name>
argocd app sync <app-name> --prune

# Force sync: deletes and recreates resources when a patch fails, which means
# downtime. Limit it to the resource that needs it
argocd app sync <app-name> --force --resource <group>:<kind>:<name>

# Sync specific resources
argocd app sync <app-name> --resource <group>:<kind>:<name>

# Diff against live state
argocd app diff <app-name>

# View application history (highest ID = latest deployment)
argocd app history <app-name>

# Rollback application (refused while automated sync is on; runs at once)
argocd app rollback <app-name> <history-id>

# Delete application AND its Kubernetes resources (--cascade is the default)
argocd app delete <app-name>

# Delete only the Application object, keep the resources running
argocd app delete <app-name> --cascade=false
```

### ApplicationSet Management

```bash
# List ApplicationSets
argocd appset list

# Get ApplicationSet details
argocd appset get <appset-name>

# Get ApplicationSet with generator parameters
argocd appset get <appset-name> --show-params

# Create ApplicationSet from file
argocd appset create applicationset.yaml --dry-run -o yaml
argocd appset create applicationset.yaml

# Delete ApplicationSet (also deletes its Applications, and their resources
# when the Applications have the resources finalizer)
argocd appset delete <appset-name>
```

### Project Management

```bash
# List projects
argocd proj list

# Get project details
argocd proj get <project-name>

# Create project
argocd proj create <project-name> \
  --description "Project description" \
  --src <repo-url> \
  --dest <server>,<namespace>

# Add source repository to project
argocd proj add-source <project-name> <repo-url>

# Add destination to project
argocd proj add-destination <project-name> <server> <namespace>

# Remove destination from project
argocd proj remove-destination <project-name> <server> <namespace>

# Allow cluster resource
argocd proj allow-cluster-resource <project-name> <group> <kind>

# Deny cluster resource
argocd proj deny-cluster-resource <project-name> <group> <kind>
```

---

## kubectl Commands for ArgoCD

### Cluster Secrets

```bash
# List cluster secrets
kubectl get secrets -n argocd -l argocd.argoproj.io/secret-type=cluster

# Get cluster secret labels
kubectl get secret <cluster-name> -n argocd --show-labels

# Describe cluster secret (shows key names and sizes, not the credentials that
# `-o yaml` would print)
kubectl describe secret <cluster-name> -n argocd

# Edit cluster secret (use with caution)
kubectl edit secret <cluster-name> -n argocd

# Delete cluster secret (unregisters the cluster; prefer `argocd cluster rm`,
# or remove the file from Git if the secret is managed there)
kubectl delete secret <cluster-name> -n argocd
```

### ArgoCD Resources

```bash
# List all Applications
kubectl get applications -n argocd

# List all ApplicationSets
kubectl get applicationsets -n argocd

# List all AppProjects
kubectl get appprojects -n argocd

# Get Application status
kubectl get application <app-name> -n argocd -o jsonpath='{.status.sync.status}'

# Get Application health
kubectl get application <app-name> -n argocd -o jsonpath='{.status.health.status}'

# Watch Application sync
kubectl get application <app-name> -n argocd -w
```

### Debugging

```bash
# ArgoCD Server logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-server -f

# ArgoCD Repo Server logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-repo-server -f

# ArgoCD Application Controller logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-application-controller -f

# ApplicationSet Controller logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-applicationset-controller -f

# Redis logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-redis -f
```

---

## Bootstrap Scripts

### Full Bootstrap Script

Use [`templates/bootstrap-script.sh`](templates/bootstrap-script.sh). It writes the
cluster secret, the project and the values files into your local checkouts. It does
not contact ArgoCD, change a cluster, commit or push, and it leaves existing files
unchanged.

```bash
# See what would be written
./templates/bootstrap-script.sh \
  --name commerce-dev-02 --environment dev --region brazilsouth \
  --client-id <azure-client-id> --node-type spot \
  --infra-repo ./infra-team --values-repo ./argo-cd-helm-values \
  --dry-run

# Write the files: run the same command without --dry-run
```

### Validation Script

```bash
#!/bin/bash
# validate-cluster.sh - Validate cluster bootstrap

set -euo pipefail

CLUSTER_NAME="${1:-}"

[[ -z "$CLUSTER_NAME" ]] && { echo "Usage: $0 <cluster-name>"; exit 1; }

echo "=== Validating Cluster: $CLUSTER_NAME ==="

# Check 1: Cluster in ArgoCD
echo -n "Checking ArgoCD cluster registration... "
if argocd cluster get "$CLUSTER_NAME" &>/dev/null; then
  echo "PASS"
else
  echo "FAIL"
  exit 1
fi

# Check 2: Cluster connectivity
echo -n "Checking cluster connectivity... "
STATUS=$(argocd cluster get "$CLUSTER_NAME" -o json | jq -r '.connectionState.status')
if [[ "$STATUS" == "Successful" ]]; then
  echo "PASS"
else
  echo "FAIL (Status: $STATUS)"
  exit 1
fi

# Check 3: Cluster secret exists (declarative registration; `argocd cluster add`
# creates a secret with a generated name instead)
echo -n "Checking cluster secret... "
if kubectl get secret "$CLUSTER_NAME" -n argocd &>/dev/null; then
  echo "PASS"
else
  echo "FAIL"
  exit 1
fi

# Check 4: Cluster secret labels
echo -n "Checking cluster secret labels... "
LABELS=$(kubectl get secret "$CLUSTER_NAME" -n argocd -o jsonpath='{.metadata.labels}')
if grep -q "environment" <<< "$LABELS"; then
  echo "PASS"
else
  echo "FAIL (Missing required labels)"
  exit 1
fi

# Check 5: ArgoCD Project exists
echo -n "Checking ArgoCD project... "
if argocd proj get "$CLUSTER_NAME" &>/dev/null; then
  echo "PASS"
else
  echo "FAIL"
  exit 1
fi

# Check 6: Applications synced and healthy
echo -n "Checking applications... "
APPS=$(argocd app list --cluster "$CLUSTER_NAME" -o json)
APP_COUNT=$(jq length <<< "$APPS")
NOT_READY=$(jq '[.[] | select(.status.sync.status != "Synced" or .status.health.status != "Healthy")] | length' <<< "$APPS")
if [[ "$APP_COUNT" -eq 0 ]]; then
  echo "FAIL (No apps found)"
  exit 1
elif [[ "$NOT_READY" -gt 0 ]]; then
  echo "FAIL ($NOT_READY of $APP_COUNT apps not Synced and Healthy)"
  jq -r '.[] | "\(.metadata.name): \(.status.sync.status) / \(.status.health.status)"' <<< "$APPS"
  exit 1
else
  echo "PASS ($APP_COUNT apps)"
fi

echo ""
echo "=== Validation Complete ==="
```

### Cleanup Script

Removes the applications of one cluster, then its registration and project. Without
`--delete` it only lists. If the cluster secret and project are in Git, merge their
removal first, otherwise ArgoCD creates them again. Applications that belong to an
ApplicationSet come back until the cluster no longer matches its generator.

```bash
#!/usr/bin/env bash
# cleanup-cluster.sh - Remove a cluster from ArgoCD
# Usage: cleanup-cluster.sh <cluster-name> [--delete]

set -euo pipefail

CLUSTER_NAME="${1:-}"
MODE="${2:-}"

[[ -n "$CLUSTER_NAME" ]] || { echo "Usage: $0 <cluster-name> [--delete]" >&2; exit 1; }
[[ -z "$MODE" || "$MODE" == "--delete" ]] || { echo "Unknown option: $MODE" >&2; exit 1; }

# Stop here if the name is wrong, so that nothing is deleted by mistake
argocd cluster get "$CLUSTER_NAME" -o json > /dev/null

APPS=$(argocd app list --cluster "$CLUSTER_NAME" -o name)
echo "Applications on $CLUSTER_NAME:"
echo "${APPS:-  (none)}"

if [[ "$MODE" != "--delete" ]]; then
  echo "Nothing deleted. Run again with --delete to remove these applications,"
  echo "their Kubernetes resources, the cluster registration and the project."
  exit 0
fi

read -r -p "Type the cluster name to delete all of the above: " answer
[[ "$answer" == "$CLUSTER_NAME" ]] || { echo "Cancelled." >&2; exit 1; }

if [[ -n "$APPS" ]]; then
  while IFS= read -r app; do
    echo "Deleting application: $app"
    argocd app delete "$app" --cascade --wait --yes < /dev/null
  done <<< "$APPS"
fi

argocd cluster rm "$CLUSTER_NAME" --yes
argocd proj delete "$CLUSTER_NAME"

echo "Done. Still to do by hand: remove the values files from argo-cd-helm-values."
```

---

## Helm Commands

### Repository Management

```bash
# Add common repositories
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add jetstack https://charts.jetstack.io
helm repo add grafana https://grafana.github.io/helm-charts

# Update repositories
helm repo update

# Search for charts
helm search repo <keyword>

# Show chart values
helm show values <chart>
```

### Template Testing

```bash
# Template chart locally
helm template <release-name> <chart> -f values.yaml

# Template with multiple value files
helm template <release-name> <chart> \
  -f base-values.yaml \
  -f env-values.yaml \
  -f cluster-values.yaml

# Validate chart
helm lint <chart-path>

# Diff against deployed release
helm diff upgrade <release-name> <chart> -f values.yaml
```

---

## Azure CLI Commands

### AKS Management

```bash
# Get credentials (your own Entra ID identity; --admin would fetch the shared
# local admin credentials)
az aks get-credentials \
  --resource-group <rg-name> \
  --name <cluster-name>

# List clusters
az aks list --output table

# Show cluster details
az aks show \
  --resource-group <rg-name> \
  --name <cluster-name>

# Get cluster version
az aks show \
  --resource-group <rg-name> \
  --name <cluster-name> \
  --query kubernetesVersion

# The next two change the running cluster. Scaling down evicts pods. A cluster
# upgrade also upgrades the node pools and cannot be undone.
# Scale node pool
az aks nodepool scale \
  --resource-group <rg-name> \
  --cluster-name <cluster-name> \
  --name <nodepool-name> \
  --node-count <count>

# Upgrade cluster
az aks upgrade \
  --resource-group <rg-name> \
  --name <cluster-name> \
  --kubernetes-version <version>
```

### Identity Management

```bash
# Get managed identity
az aks show \
  --resource-group <rg-name> \
  --name <cluster-name> \
  --query identity

# Assign role to managed identity
az role assignment create \
  --assignee <identity-client-id> \
  --role <role-name> \
  --scope <scope>
```

---

## Git Workflow Commands

```bash
# Create feature branch
git checkout -b feat/add-cluster-<cluster-name>

# Stage changes
git add infra-team/argocd-clusters/<cluster-name>.yaml
git add infra-team/argocd-projects/<cluster-name>.yaml

# Commit with conventional message
git commit -m "feat(cluster): add <cluster-name> cluster registration

- Add cluster secret with labels
- Add ArgoCD project
- Configure for <environment> environment"

# Push and create PR
git push origin feat/add-cluster-<cluster-name>

# Run pre-commit hooks
pre-commit run --all-files
```
