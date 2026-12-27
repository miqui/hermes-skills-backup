# ArgoCD Image Updater - Git Write-Back Configuration

Git write-back commits image updates directly to your Git repository, providing permanent, auditable changes that follow GitOps principles.

## Prerequisites

- Argo CD v2.0+ (for git write-back support)
- Git credentials with write access to the target repository
- SSH key or HTTPS token configured

## Basic Configuration

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: my-image-updater
  namespace: argocd
spec:
  writeBackConfig:
    method: "git"
    gitConfig:
      repository: "git@github.com:myorg/myrepo.git"
      branch: "main"
  applicationRefs:
    - namePattern: "my-app"
      images:
        - alias: "app"
          imageName: "myregistry/app"
```

## Write-Back Targets

### Default: .argocd-source File

Creates/updates `.argocd-source-<appName>.yaml`:

```yaml
writeBackConfig:
  method: "git"
  gitConfig:
    repository: "git@github.com:myorg/myrepo.git"
    branch: "main"
    # writeBackTarget defaults to creating .argocd-source-<appName>.yaml
```

Generated file example:

```yaml
# .argocd-source-my-app.yaml
helm:
  parameters:
    - name: image.tag
      value: "1.2.3"
```

### Kustomization Target

Updates `kustomization.yaml`:

```yaml
writeBackConfig:
  method: "git"
  gitConfig:
    repository: "git@github.com:myorg/myrepo.git"
    branch: "main"
    writeBackTarget: "kustomization"
```

Updates images section:

```yaml
# kustomization.yaml
images:
  - name: myregistry/app
    newTag: "1.2.3"
```

### Helm Values Target

Updates a specific Helm values file:

```yaml
writeBackConfig:
  method: "git"
  gitConfig:
    repository: "git@github.com:myorg/myrepo.git"
    branch: "main"
    writeBackTarget: "helmvalues:./values.yaml"
```

A relative path starts at the Application's source path. A path with a leading `/` starts at the repository root.

Requires manifest targets in image config:

```yaml
images:
  - alias: "app"
    imageName: "myregistry/app"
    manifestTargets:
      helm:
        name: "image.repository"
        tag: "image.tag"
```

## Git Authentication

### SSH Key Authentication

Create a secret with SSH private key:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: git-ssh-key
  namespace: argocd
type: Opaque
stringData:
  insecure: "false"  # Verify the Git host's key (skipped by default)
  # Generate with: ssh-keygen -t ed25519 -C "argocd-image-updater"
  sshPrivateKey: |
    <SSH_PRIVATE_KEY_CONTENT>
```

Credentials are part of the `method` value. There is no `credentials` field:

```yaml
writeBackConfig:
  method: "git:secret:argocd/git-ssh-key"
  gitConfig:
    repository: "git@github.com:myorg/myrepo.git"
    branch: "main"
```

The secret must be in the namespace of the `ImageUpdater` resource.

### HTTPS Token Authentication

Create a secret with username and token:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: git-creds
  namespace: argocd
type: Opaque
stringData:
  username: git
  password: <your-token>
  insecure: "false"  # Verify the server certificate (skipped by default)
```

Reference in ImageUpdater:

```yaml
writeBackConfig:
  method: "git:secret:argocd/git-creds"
  gitConfig:
    repository: "https://github.com/myorg/myrepo.git"
    branch: "main"
```

### Using Argo CD Repository Credentials

If repository is already configured in Argo CD (with write access), plain `git` uses those credentials:

```yaml
writeBackConfig:
  method: "git"  # Same as "git:repocreds"
  gitConfig:
    repository: "git@github.com:myorg/myrepo.git"
    branch: "main"
```

## Commit Configuration

### Custom Commit Message

The message is set once for the whole controller, in the `argocd-image-updater-config` ConfigMap:

```yaml
data:
  git.commit-message-template: |
    chore: update images of {{ .AppName }}

    {{ range .AppChanges -}}
    updates image {{ .Image }} tag '{{ .OldTag }}' to '{{ .NewTag }}'
    {{ end -}}
```

Test a template before using it: `argocd-image-updater template /path/to/file`.

### Available Template Variables

| Variable | Description |
|----------|-------------|
| `.AppName` | Argo CD application name |
| `.AppChanges` | List of changes; use `range` to go through it |
| `.Image` (in a change) | Full image name |
| `.OldTag` (in a change) | Previous tag or digest |
| `.NewTag` (in a change) | New tag or digest |
| `.Labels` (in a change) | Labels of the new image, as a map |

### Commit Author Configuration

Also in the `argocd-image-updater-config` ConfigMap:

```yaml
data:
  git.user: "ArgoCD Image Updater"
  git.email: "image-updater@example.com"
```

## Branch Strategies

### Direct to Main Branch

```yaml
writeBackConfig:
  method: "git"
  gitConfig:
    repository: "git@github.com:myorg/myrepo.git"
    branch: "main"
```

### Feature Branch per Update

Give a base branch and a target branch, separated by a colon. The target can be a template:

```yaml
writeBackConfig:
  method: "git"
  gitConfig:
    branch: "main:image-updater-{{.SHA256}}"
```

### Pull Requests

Use this when the branch is protected or updates need a review. The updater pushes to a branch it names itself and opens a pull request:

```yaml
writeBackConfig:
  method: "git:secret:argocd/git-creds"  # Token or GitHub App; SSH keys do not work here
  gitConfig:
    repository: "https://github.com/myorg/myrepo.git"
    branch: "main"      # Base branch only, no colon
    pullRequest:
      github: {}        # Or gitlab, azuredevops, gitea
```

### Different Branch per Environment

```yaml
# Dev environment
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: dev-updater
  namespace: argocd
spec:
  writeBackConfig:
    method: "git"
    gitConfig:
      branch: "develop"
  applicationRefs:
    - namePattern: "dev-*"
      images:
        - alias: "app"
          imageName: "myregistry/app"
---
# Production environment
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: prod-updater
  namespace: argocd
spec:
  writeBackConfig:
    method: "git"
    gitConfig:
      branch: "main"
  applicationRefs:
    - namePattern: "prod-*"
      images:
        - alias: "app"
          imageName: "myregistry/app"
```

## Complete Example: Helm Application

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: production-updater
  namespace: argocd
spec:
  writeBackConfig:
    method: "git:secret:argocd/git-ssh-key"
    gitConfig:
      repository: "git@github.com:myorg/helm-values.git"
      branch: "main"
      writeBackTarget: "helmvalues:/production/values.yaml"  # Leading / = repository root
  applicationRefs:
    - namePattern: "production-*"
      images:
        - alias: "backend"
          imageName: "myregistry/backend"
          commonUpdateSettings:
            updateStrategy: "semver"
          manifestTargets:
            helm:
              name: "backend.image.repository"
              tag: "backend.image.tag"
        - alias: "frontend"
          imageName: "myregistry/frontend"
          commonUpdateSettings:
            updateStrategy: "semver"
          manifestTargets:
            helm:
              name: "frontend.image.repository"
              tag: "frontend.image.tag"
```

## Troubleshooting Git Write-Back

### Permission Denied

```bash
# Check if secret exists
kubectl get secret git-ssh-key -n argocd

# Check the key names in it (values are not shown)
kubectl describe secret git-ssh-key -n argocd
```

### Branch Not Found

Ensure the branch exists in the remote repository:

```bash
git ls-remote --heads origin main
```

### Commit Not Appearing

Check Image Updater logs:

```bash
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-image-updater | grep -i git
```

### Merge Conflicts

If manual changes conflict:

1. Resolve conflict in Git
2. Image Updater will retry on next cycle
