# TroubleshootSync Workflow

**Diagnose and resolve ArgoCD sync failures.**

## When to Use

- Sync operation failed
- App stuck in "Syncing" state
- Resources not deploying as expected
- Mysterious OutOfSync status

## Workflow Steps

### Step 1: Get Sync Operation Details

```bash
# Show sync operation status
argocd app get <app-name> --show-operation

# Get detailed operation state
argocd app get <app-name> -o json | jq '.status.operationState'
```

### Step 2: Identify Failed Resources

```bash
# List resources with their sync status
argocd app resources <app-name> --output tree=detailed

# Filter for problematic resources
argocd app get <app-name> -o json | jq '.status.resources[] | select(.status != "Synced" or .health.status != "Healthy")'
```

### Step 3: Check Sync Result Messages

```bash
# Get sync result with error messages
argocd app get <app-name> -o json | jq '.status.operationState.syncResult'

# Check resource-level messages
argocd app get <app-name> -o json | jq '.status.operationState.syncResult.resources[] | select(.message != null)'
```

### Step 4: Refresh from Git

Sometimes the issue is stale Git state:

```bash
# Hard refresh from Git
argocd app get <app-name> --hard-refresh
```

## Common Sync Issues & Solutions

### Issue 1: "cannot patch ... field is immutable"

**Cause**: Trying to change an immutable field (like Service ClusterIP)

**Solution**:
```bash
# Both options delete and recreate the resource, so expect downtime (and data loss for a PVC).
# Option 1: Let Argo CD delete and recreate this one resource
argocd app sync <app-name> --resource :Service:<name> --force --replace

# Option 2: Delete it yourself and let the sync recreate it
kubectl delete service <name> -n <namespace>
argocd app sync <app-name>
```

### Issue 2: "exceeded quota"

**Cause**: Resource quota exceeded in namespace

**Solution**:
```bash
# Check quotas
kubectl describe resourcequota -n <namespace>

# Either increase quota or reduce resource requests
```

### Issue 3: "webhook denied the request"

**Cause**: Admission webhook rejected the resource

**Solution**:
```bash
# Check webhook configurations
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations

# Review webhook logs
kubectl logs -n <webhook-namespace> -l <webhook-labels>
```

### Issue 4: "context deadline exceeded"

**Cause**: A request to the cluster, the repo server or a webhook timed out. The CLI itself has no default sync timeout; `--timeout` only limits how long the CLI waits

**Solution**:
```bash
# See which call timed out
argocd app get <app-name> --show-operation
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-repo-server --tail=100

# Sync specific resources first
argocd app sync <app-name> --resource :ConfigMap:*
argocd app sync <app-name> --resource :Secret:*
argocd app sync <app-name>
```

### Issue 5: App Stuck in "Progressing"

**Cause**: Usually a Deployment not reaching ready state

**Solution**:
```bash
# Find progressing resources
argocd app get <app-name> -o json | jq '.status.resources[] | select(.health.status == "Progressing")'

# Check pod status
kubectl get pods -n <namespace> -l app.kubernetes.io/instance=<app-name>

# Check events
kubectl get events -n <namespace> --sort-by='.lastTimestamp' | tail -20

# Check pod logs
argocd app logs <app-name>
```

## Force Sync Options (Use Carefully)

```bash
# Force sync - deletes and recreates resources that cannot be patched.
# Name the resource so nothing else is recreated.
argocd app sync <app-name> --force --resource <group>:<kind>:<name>

# Prune - also deletes live resources that are no longer in Git. Check the diff first.
argocd app diff <app-name>
argocd app sync <app-name> --prune

# Skip schema validation (an app setting, not a sync flag)
argocd app set <app-name> --sync-option Validate=false
```

## Resetting App State

If sync is completely stuck:

```bash
# Terminate current operation
argocd app terminate-op <app-name>

# Wait a moment, then try sync again
argocd app sync <app-name>
```
