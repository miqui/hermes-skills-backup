# RollbackApp Workflow

**Safely rollback an ArgoCD application to a previous version.**

## When to Use

- Bad deployment caused issues
- Need to revert to known-good state
- Testing rollback procedures

## Prerequisites

- Know the application name
- Have appropriate permissions for rollback

## Workflow Steps

### Step 1: View Deployment History

```bash
# List deployment history
argocd app history <app-name>
```

Output example:
```
SOURCE  https://github.com/org/repo.git
ID      DATE                           REVISION
0       2025-01-11 09:00:00 +0000 UTC  v1.1.0 (789abcd)
1       2025-01-12 15:30:00 +0000 UTC  v1.2.0 (def5678)
2       2025-01-13 10:00:00 +0000 UTC  HEAD (abc1234)
```

- **Highest ID** = most recent deployment (normally what is running now)
- Lower IDs = older deployments. IDs only ever increase, and the oldest entries are dropped once `revisionHistoryLimit` (default 10) is reached, so the list may not start at 0.
- To go back one deployment, use the second-highest ID. Read the ID from the history output each time; never assume a fixed number.

### Step 2: Review Target State (Optional but Recommended)

The rollback command has no dry run, so check what you are reverting to first:

```bash
# Get current app details
argocd app get <app-name>

# Check what manifest the target revision had
argocd app manifests <app-name> --revision <commit-sha>

# Compare the live state with the target revision
argocd app diff <app-name> --revision <commit-sha>
```

### Step 3: Perform Rollback

```bash
# Starts immediately: there is no confirmation prompt, no --yes and no --dry-run
argocd app rollback <app-name> <history-id>

# Give up waiting after 300 seconds (the default is to wait without limit)
argocd app rollback <app-name> <history-id> --timeout 300
```

### Step 4: Verify Rollback Success

```bash
# Check app status
argocd app get <app-name>

# Verify resources are healthy
argocd app resources <app-name> --output tree=detailed

# Check sync status shows the rolled-back revision
argocd app get <app-name> -o json | jq '{revision: .status.sync.revision, health: .status.health.status}'
```

## Important Considerations

### Rollback vs Re-sync

**Rollback** (`argocd app rollback`):
- Deploys a specific historical revision
- App will show OutOfSync (live != Git HEAD)
- Good for emergency recovery

**Re-sync to tag/commit** (`argocd app sync --revision`):
- Syncs to specific Git ref
- Does not change `spec.source.targetRevision`; use `argocd app set <app-name> --revision <ref>` for that
- Also refused while auto-sync is on, unless the ref is the tracked `targetRevision`

```bash
# Sync to specific tag
argocd app sync <app-name> --revision v1.1.0

# Sync to specific commit
argocd app sync <app-name> --revision abc1234
```

### Auto-Sync Warning

Argo CD refuses a rollback while auto-sync is enabled (`rollback cannot be initiated when auto-sync is enabled`). Save the current policy, because turning auto-sync off also drops its prune and self-heal settings:

```bash
# Check sync policy
argocd app get <app-name> -o json | jq '.spec.syncPolicy'

# Disable auto-sync before rollback
argocd app set <app-name> --sync-policy none

# Re-enable only after Git has been fixed, or the bad revision is deployed again.
# Add --auto-prune and --self-heal only if they were set before.
argocd app set <app-name> --sync-policy automated
```

If the Application is itself managed by an ApplicationSet or an app-of-apps parent, the parent can put auto-sync back. Change the policy at the parent, or revert in Git instead.

## Rollback Scenarios

### Scenario 1: Emergency Rollback

```bash
# Find the ID of the last known good deployment (often the second-highest)
argocd app history <app-name>

# Roll back to it
argocd app rollback <app-name> <history-id>

# Verify immediately
argocd app get <app-name>
```

### Scenario 2: Rollback with Auto-Sync

```bash
# 1. Disable auto-sync
argocd app set <app-name> --sync-policy none

# 2. Rollback
argocd app rollback <app-name> <history-id>

# 3. Verify
argocd app get <app-name>

# 4. Fix the issue in Git, then re-enable
argocd app set <app-name> --sync-policy automated
```

### Scenario 3: Multi-Source App Rollback

For apps with multiple sources, you may need to sync specific source revisions:

```bash
# Sync specific revisions per source
argocd app sync <app-name> \
  --revisions <chart-version> --source-positions 1 \
  --revisions <values-commit> --source-positions 2
```

## Post-Rollback Actions

1. **Document the incident** - Note why rollback was needed
2. **Fix forward in Git** - Revert bad changes in the repository
3. **Re-enable auto-sync** - If disabled
4. **Notify team** - Communicate the rollback
