# DiffManifests Workflow

**Compare live cluster state against desired state in Git.**

## When to Use

- Understanding why an app is OutOfSync
- Reviewing what changes will be applied during sync
- Detecting configuration drift
- Validating changes before deployment

## Workflow Steps

### Step 1: Basic Diff

```bash
# Show diff between live and desired state
argocd app diff <app-name>
```

Output shows:
- `===== group/kind namespace/name ======` starts each changed resource
- Lines starting with `<` (or `-`) are only in the live state and will be removed
- Lines starting with `>` (or `+`) are only in the desired state and will be added

The command exits with 1 when there is a difference and 2 on an error, so do not treat exit code 1 as a failure. Secrets are left out of the diff.

### Step 2: Diff with Local Changes (Pre-commit Review)

```bash
# For Helm/Kustomize apps (server-side generation)
argocd app diff <app-name> --local <repo-root> --server-side-generate

# For plain manifests
argocd app diff <app-name> --local <path-to-manifests>
```

### Step 3: Review Specific Resources

```bash
# Get live manifest for specific resource
argocd app manifests <app-name> --source live | grep -A 50 "kind: Deployment"

# Get desired manifest
argocd app manifests <app-name> | grep -A 50 "kind: Deployment"
```

### Step 4: Check Ignored Differences

Some differences may be intentionally ignored:

```bash
# View ignoreDifferences configuration
argocd app get <app-name> -o json | jq '.spec.ignoreDifferences'
```

## Common Diff Scenarios

### Scenario: Immutable Field Changes

```bash
# Error: cannot change immutable field
# The resource has to be deleted and recreated, which causes downtime
# (and data loss for a PVC). Limit it to the one resource.
argocd app sync <app-name> --force --replace --resource <group>:<kind>:<name>
```

### Scenario: Cluster-Generated Fields

Argo CD already ignores fields such as `metadata.resourceVersion`, `metadata.uid` and `status`. Use `ignoreDifferences` for spec fields that a controller changes:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      jsonPointers:
        - /spec/replicas  # If using HPA
```

## Verifying Changes Before Sync

```bash
# Dry-run to see what would happen
argocd app sync <app-name> --dry-run

# Then actual sync if satisfied
argocd app sync <app-name>
```
