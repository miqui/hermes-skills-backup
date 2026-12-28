# ArgoCD Image Updater - Troubleshooting Guide

## Diagnostic Commands

### Check Pod Status

```bash
kubectl get pods -n argocd -l app.kubernetes.io/name=argocd-image-updater
kubectl describe pod -n argocd -l app.kubernetes.io/name=argocd-image-updater
```

### View Logs

```bash
# All logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-image-updater -f

# Errors and warnings only
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-image-updater -f | grep -E "(error|warn|ERR|WARN)"

# Last 100 lines
kubectl logs -n argocd deployment/argocd-image-updater-controller --tail=100
```

### Check ImageUpdater CRs

```bash
kubectl get imageupdaters -n argocd
kubectl describe imageupdater <name> -n argocd
kubectl get imageupdater <name> -n argocd -o yaml
```

### Check Application Annotations

Annotations are read only when an `ImageUpdater` selects the Application with `useAnnotations: true`.

```bash
kubectl get applications -n argocd -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.metadata.annotations}{"\n"}{end}'
```

## Common Issues

### Issue: Images Not Updating

**Symptoms:**

- No updates appearing in logs
- Application image stays the same

**Diagnosis:**

```bash
# Check if application is being processed
kubectl logs -n argocd deployment/argocd-image-updater-controller | grep "Processing results"

# Verify application has correct annotations/is referenced by ImageUpdater
kubectl get application <app-name> -n argocd -o yaml | grep -A20 "annotations"
```

**Common Causes & Solutions:**

1. **Application not matched by ImageUpdater**

   ```yaml
   # Verify namePattern matches
   applicationRefs:
     - namePattern: "my-app"  # Must match application name
   ```

2. **Image name mismatch**

   ```yaml
   # Image in application must match imageName in ImageUpdater
   images:
     - alias: "app"
       imageName: "myregistry/myapp"  # Must match exactly
   ```

3. **No new versions available**

   ```bash
   # Check available tags
   kubectl exec -n argocd deployment/argocd-image-updater-controller -- \
     /manager test myregistry/myapp --registries-conf-path /app/config/registries.conf
   ```

### Issue: Registry Authentication Errors

**Symptoms:**

- `unauthorized` or `authentication required` in logs
- `401` or `403` errors

**Diagnosis:**

```bash
# Check if secret exists
kubectl get secret <secret-name> -n argocd

# List the registries it covers without printing the credentials
kubectl get secret <secret-name> -n argocd -o jsonpath='{.data.\.dockerconfigjson}' \
  | base64 -d | jq '.auths | keys'
```

**Solutions:**

1. **Incorrect credentials**

   ```bash
   # Test credentials manually; docker prompts for the password
   docker login myregistry.example.com -u username
   ```

2. **Wrong secret type**

   ```yaml
   # pullsecret: needs a secret of type kubernetes.io/dockerconfigjson
   type: kubernetes.io/dockerconfigjson
   ```

3. **Secret not referenced correctly**

   ```yaml
   credentials: pullsecret:argocd/<secret-name>
   ```

### Issue: Git Write-Back Failing

**Symptoms:**

- Updates detected but not committed
- Git-related errors in logs

**Diagnosis:**

```bash
kubectl logs -n argocd deployment/argocd-image-updater-controller | grep -i git
```

**Common Causes & Solutions:**

1. **SSH key issues**

   ```bash
   # Test the key itself from your workstation; ssh inside the pod does not use the secret
   GIT_SSH_COMMAND='ssh -i deploy_key -o IdentitiesOnly=yes' \
     git ls-remote git@github.com:myorg/myrepo.git
   ```

2. **Branch doesn't exist**

   ```bash
   # Verify branch exists
   git ls-remote --heads origin <branch-name>
   ```

3. **Permission denied**
   - Verify deploy key has write access
   - Check if branch is protected (use pull request mode if it is)
   - Ensure the token can write the repository contents

4. **Merge conflicts**
   - Resolve conflicts manually in Git
   - Image Updater will retry on next cycle

### Issue: Wrong Version Selected

**Symptoms:**

- Unexpected version being deployed
- Older version selected instead of newer

**Diagnosis:**

```bash
# List all tags being considered
kubectl exec -n argocd deployment/argocd-image-updater-controller -- \
  /manager test myregistry/myapp --semver-constraint "1.x"
```

**Solutions:**

1. **Wrong update strategy**

   ```yaml
   # Verify correct strategy for your tagging scheme
   commonUpdateSettings:
     updateStrategy: "semver"  # vs newest-build, digest, calver, alphabetical
   ```

2. **Tag filtering too restrictive/permissive**

   ```yaml
   commonUpdateSettings:
     allowTags: "regexp:^v[0-9]+\\.[0-9]+\\.[0-9]+$"
   ```

3. **Semver constraint mismatch**

   ```yaml
   imageName: "myregistry/app:1.x"  # Constraint in tag
   ```

### Issue: Applications Not Found or Not Writable

**Symptoms:**

- The `ImageUpdater` shows 0 matched applications
- `forbidden` errors in logs

The controller uses the Kubernetes API, not the Argo CD API server, so this is a namespace or RBAC problem.

**Diagnosis:**

```bash
kubectl get imageupdaters -A
kubectl auth can-i patch applications.argoproj.io -n argocd \
  --as=system:serviceaccount:argocd:argocd-image-updater-controller
```

**Solutions:**

1. **Wrong namespace** - an `ImageUpdater` selects Applications in its own namespace only. Create it next to them.
2. **Namespace not watched** - by default the controller watches only its own namespace. Set `watch.namespaces` in the ConfigMap.
3. **Missing RBAC** - each watched namespace needs a Role and RoleBinding for the controller. See `installation.md`.

### Issue: Pod CrashLoopBackOff

**Diagnosis:**

```bash
kubectl describe pod -n argocd -l app.kubernetes.io/name=argocd-image-updater
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-image-updater --previous
```

**Common Causes:**

1. **Missing ConfigMap**

   ```bash
   kubectl get configmap argocd-image-updater-config -n argocd
   ```

2. **Invalid configuration**
   - Check YAML syntax in ConfigMap
   - Validate registries.conf format

3. **RBAC issues**

   ```bash
   kubectl auth can-i get applications -n argocd --as=system:serviceaccount:argocd:argocd-image-updater-controller
   ```

## Debug Mode

Enable debug logging:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-image-updater-config
  namespace: argocd
data:
  log.level: debug
```

Restart the controller afterwards.

## Test Commands

### Test Image Discovery

```bash
kubectl exec -n argocd deployment/argocd-image-updater-controller -- \
  /manager test myregistry/myapp \
    --update-strategy semver \
    --semver-constraint "1.x" \
    --registries-conf-path /app/config/registries.conf
```

### Force Update Check

```bash
kubectl rollout restart deployment argocd-image-updater-controller -n argocd
```

### Manual Application Update

```bash
# Get current image
kubectl get application <app-name> -n argocd -o jsonpath='{.spec.source.helm.parameters}' | jq .

# Check Image Updater status
kubectl logs -n argocd deployment/argocd-image-updater-controller | grep "<app-name>"
```

## Performance Issues

These are settings of the controller, not of the `ImageUpdater` resource. Set them in the `argocd-image-updater-config` ConfigMap (Helm: under `config`) and restart the controller.

### High Memory Usage

```yaml
data:
  max_concurrent_apps: "2"  # Default is 10
```

### Registry Rate Limits

```yaml
# registries.conf, per registry
limit: 10  # Requests per second, default is 20
```

### Too Frequent Updates

```yaml
data:
  interval: 5m  # Default is 2m
```

## Getting Help

1. Check [official documentation](https://argocd-image-updater.readthedocs.io/)
2. Search [GitHub issues](https://github.com/argoproj-labs/argocd-image-updater/issues)
3. Ask in [Argo CD Slack](https://argoproj.github.io/community/join-slack) #argo-cd-image-updater channel
