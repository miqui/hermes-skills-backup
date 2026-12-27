# ArgoCD Image Updater - Authentication Guide

Configure authentication for container registries and Git repositories.

## Registry Authentication

### Docker Hub

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: dockerhub-creds
  namespace: argocd
type: kubernetes.io/dockerconfigjson
stringData:
  .dockerconfigjson: |
    {
      "auths": {
        "https://index.docker.io/v1/": {
          "auth": "<base64(username:password)>"
        }
      }
    }
```

Generate the auth value (base64 encoded credentials):

```bash
# Generate the auth value (single base64 encoding of username:password)
echo -n 'username:password' | base64
# Example output: dXNlcm5hbWU6cGFzc3dvcmQ=
```

> **Note:** The `auth` field requires base64-encoded `username:password`. Using `stringData` instead of `data` means Kubernetes handles the outer encoding automatically, so you only need to base64-encode the credentials once.

Reference in ConfigMap:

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
        credentials: pullsecret:argocd/dockerhub-creds
        default: true
```

### GitHub Container Registry (GHCR)

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: ghcr-creds
  namespace: argocd
type: kubernetes.io/dockerconfigjson
stringData:
  .dockerconfigjson: |
    {
      "auths": {
        "ghcr.io": {
          "auth": "<base64(username:PAT)>"
        }
      }
    }
```

Registry configuration:

```yaml
registries:
  - name: GitHub Container Registry
    prefix: ghcr.io
    api_url: https://ghcr.io
    credentials: pullsecret:argocd/ghcr-creds
```

### Azure Container Registry (ACR)

#### Using Service Principal

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: acr-creds
  namespace: argocd
type: kubernetes.io/dockerconfigjson
stringData:
  .dockerconfigjson: |
    {
      "auths": {
        "myregistry.azurecr.io": {
          "auth": "<base64(SP_APP_ID:SP_PASSWORD)>"
        }
      }
    }
```

#### Using Managed Identity (AKS)

Workload Identity is not picked up automatically. The controller needs a script that exchanges the federated token for an ACR refresh token and prints `00000000-0000-0000-0000-000000000000:<refresh-token>`:

```yaml
registries:
  - name: ACR
    prefix: myregistry.azurecr.io
    api_url: https://myregistry.azurecr.io
    credentials: ext:/app/auth/auth.sh
    credsexpire: 1h
```

The script, the ServiceAccount annotations and the Deployment patch are in the upstream guide: [Configuring Azure Container registry with Workload identity](https://argocd-image-updater.readthedocs.io/en/stable/configuration/registries/).

### Amazon ECR

ECR requires dynamic credential retrieval since tokens expire every 12 hours. Use the external script method:

**Step 1: Create the credential script**

The script must print one line in the form `username:password`. For ECR the username is always `AWS`.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ecr-creds
  namespace: argocd
data:
  ecr-login.sh: |
    #!/bin/sh
    set -e
    token=$(aws ecr get-login-password --region us-east-1)
    echo "AWS:$token"
```

**Step 2: Mount the script into Image Updater deployment**

Patch the argocd-image-updater deployment to mount the script:

```yaml
# Add to deployment spec.template.spec.volumes:
volumes:
  - name: ecr-script
    configMap:
      name: ecr-creds
      defaultMode: 0755  # Make script executable

# Add to deployment spec.template.spec.containers[0].volumeMounts:
volumeMounts:
  - name: ecr-script
    mountPath: /app/config/ecr
    readOnly: true
```

If using Helm, add to values:

```yaml
volumes:
  - name: ecr-script
    configMap:
      name: ecr-creds
      defaultMode: 0755
volumeMounts:
  - name: ecr-script
    mountPath: /app/config/ecr
    readOnly: true
```

The chart can also create and mount the script itself (at `/scripts`) with `authScripts.enabled` and `authScripts.scripts`.

**Step 3: Configure registry to use the script**

```yaml
registries:
  - name: ECR
    prefix: 123456789.dkr.ecr.us-east-1.amazonaws.com
    api_url: https://123456789.dkr.ecr.us-east-1.amazonaws.com
    credentials: ext:/app/config/ecr/ecr-login.sh
    credsexpire: 10h  # Tokens last 12 hours
```

> **Important:** Ensure AWS credentials are available to the pod via IAM Roles for Service Accounts (IRSA) or environment variables.

### Google Container Registry (GCR)

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: gcr-creds
  namespace: argocd
type: kubernetes.io/dockerconfigjson
stringData:
  .dockerconfigjson: |
    {
      "auths": {
        "gcr.io": {
          "auth": "<base64(_json_key:SERVICE_ACCOUNT_JSON)>"
        }
      }
    }
```

### Quay.io

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: quay-creds
  namespace: argocd
type: kubernetes.io/dockerconfigjson
stringData:
  .dockerconfigjson: |
    {
      "auths": {
        "quay.io": {
          "auth": "<base64(username:password)>"
        }
      }
    }
```

## Credential Types

The Image Updater supports multiple credential formats in the ConfigMap `registries.conf`. Choose the appropriate type based on your secret format.

### Pull Secret (Recommended for Docker Registries)

Use this when you have a standard Kubernetes docker-config secret (type `kubernetes.io/dockerconfigjson`). This is the most common approach for registry authentication.

```yaml
credentials: pullsecret:<namespace>/<secret-name>
```

Example:

```yaml
credentials: pullsecret:argocd/dockerhub-creds
```

### Secret Reference

Use this when credentials are stored in a generic Opaque secret rather than in the docker-config JSON format. One key must hold both parts as `username:password`.

```yaml
credentials: secret:<namespace>/<secret-name>#<key>
```

Example:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: registry-creds
  namespace: argocd
type: Opaque
stringData:
  creds: myuser:mytoken
```

```yaml
# Reference in registries.conf:
registries:
  - name: My Registry
    prefix: registry.example.com
    api_url: https://registry.example.com
    credentials: secret:argocd/registry-creds#creds
    credsexpire: 5m  # Optional: credential cache expiration
```

### Environment Variable

Reference credentials from an environment variable set on the Image Updater pod. Its value must be `username:password`:

```yaml
credentials: env:REGISTRY_CREDS
```

### External Script

For dynamic credentials that require runtime generation (like ECR tokens that expire):

```yaml
credentials: ext:/path/to/script
```

The script must be executable, take no arguments, and print one line `username:password` to stdout. See the ECR section above for a complete example.

## ImageUpdater CRD Authentication

### Per-Image Credentials

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: my-updater
  namespace: argocd
spec:
  applicationRefs:
    - namePattern: "my-app"
      images:
        - alias: "app"
          imageName: "myregistry.example.com/app"
          commonUpdateSettings:
            pullSecret: "pullsecret:argocd/registry-creds"
```

`pullSecret` accepts the same formats as `credentials` above. For `secret:` and `pullsecret:`, the namespace must be the namespace of the `ImageUpdater` resource.

### Multiple Registries

The `ImageUpdater` resource has no `registries` field. List registries in `registries.conf` in the `argocd-image-updater-config` ConfigMap:

```yaml
data:
  registries.conf: |
    registries:
      - name: production
        prefix: prod.registry.example.com
        api_url: https://prod.registry.example.com
        credentials: pullsecret:argocd/prod-creds
      - name: development
        prefix: dev.registry.example.com
        api_url: https://dev.registry.example.com
        credentials: pullsecret:argocd/dev-creds
```

Restart the controller after changing this file.

## Git Authentication

Point to one of these secrets in the write-back method: `method: "git:secret:argocd/<secret-name>"`. Plain `method: "git"` reuses the credentials that Argo CD has for the repository.

For SSH and username/password secrets, host key and TLS checks are **skipped** unless the secret also contains `insecure: "false"`. The examples set it. For SSH the Git host must then be listed in `argocd-ssh-known-hosts-cm`.

### SSH Key

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: git-ssh-key
  namespace: argocd
type: Opaque
stringData:
  insecure: "false"  # Verify the Git host's key
  # Generate with: ssh-keygen -t ed25519 -C "argocd-image-updater"
  sshPrivateKey: |
    <SSH_PRIVATE_KEY_CONTENT>
```

### Deploy Key (GitHub)

1. Generate SSH key:

```bash
ssh-keygen -t ed25519 -C "argocd-image-updater" -f deploy_key -N ""
```

2. Add public key as deploy key in GitHub repo settings, with write access

3. Create secret with private key:

```bash
kubectl create secret generic git-ssh-key \
  --from-file=sshPrivateKey=deploy_key \
  --from-literal=insecure=false \
  -n argocd
```

### Personal Access Token (GitHub)

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: github-token
  namespace: argocd
type: Opaque
stringData:
  username: git
  password: <your-github-token>
  insecure: "false"  # Verify the server certificate
```

Use a fine-grained token limited to the one repository, with **Contents: read and write** (and **Pull requests: read and write** for pull request mode). A classic token needs the `repo` scope, which covers every repository the user can reach.

To read images from GHCR, use a separate classic token with only `read:packages`.

### Azure DevOps

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: azure-devops-creds
  namespace: argocd
type: Opaque
stringData:
  username: pat  # Any non-empty value; Azure DevOps ignores it
  password: <your-PAT>
  insecure: "false"
```

## Testing Authentication

### Test Registry Access

```bash
# From Image Updater pod
kubectl exec -n argocd deployment/argocd-image-updater-controller -- \
  /manager test myregistry.example.com/myimage
```

### Test Git Access

Git commands run inside the pod do not use the secret, so they say nothing about it. Test the credentials from your workstation and then read the controller log:

```bash
# SSH deploy key
GIT_SSH_COMMAND='ssh -i deploy_key -o IdentitiesOnly=yes' \
  git ls-remote git@github.com:myorg/myrepo.git

# What the controller did with them
kubectl logs -n argocd deployment/argocd-image-updater-controller | grep -i git
```

`ls-remote` proves read access only. Write access shows with the first push.

## Troubleshooting Authentication

### Registry Authentication Failed

```bash
# Check that the secret exists, its type and key names (values are not shown)
kubectl describe secret dockerhub-creds -n argocd

# List the registries it covers without printing the credentials
kubectl get secret dockerhub-creds -n argocd -o jsonpath='{.data.\.dockerconfigjson}' \
  | base64 -d | jq '.auths | keys'
```

### Git Authentication Failed

```bash
# Check that the secret has the expected key names (values are not shown)
kubectl describe secret git-ssh-key -n argocd

# Known hosts used when insecure is "false"
kubectl exec -n argocd deployment/argocd-image-updater-controller -- \
  ls -la /app/config/ssh/
```

### ECR Token Expired

ECR tokens expire after 12 hours. Use the external script method:

```bash
#!/bin/sh
set -e
token=$(aws ecr get-login-password --region "$AWS_REGION")
echo "AWS:$token"
```

Ensure AWS credentials are available (via IAM role or environment variables).
