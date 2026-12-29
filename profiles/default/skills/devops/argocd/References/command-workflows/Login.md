# Login Workflow

Authenticate to an Argo CD server. Replace `argocd.example.com` with your server.

## Cluster Configuration

| Setting | Value |
|---------|-------|
| **kubectl context** | the cluster Argo CD runs in |
| **ArgoCD Server** | `argocd.example.com` |
| **ArgoCD Namespace** | `argocd` |

## Connection Options

| Mode | Server | Command |
|------|--------|---------|
| **Production** | `argocd.example.com` | `argocd login argocd.example.com --sso` |
| **Port-Forward** | `localhost:8080` | `argocd login localhost:8080 --insecure` |

## Steps

### 1. Production Login (SSO)

```bash
# Login with SSO
argocd login argocd.example.com --sso

# Verify login
argocd account get-user-info
```

### 2. Port-Forward Login (Development)

```bash
# Start port-forward in background
kubectl port-forward svc/argocd-server -n argocd 8080:443 &

# Login with insecure flag (self-signed cert)
argocd login localhost:8080 --insecure

# Get initial admin password (if needed)
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d
```

### 3. Token-Based Login

```bash
# No login step: the CLI reads both variables on every command.
# (`argocd login` ignores --auth-token and asks for a username and password.)
export ARGOCD_SERVER=argocd.example.com
export ARGOCD_AUTH_TOKEN=<token>
argocd account get-user-info

# Generate a new token (the account needs the apiKey capability)
argocd account generate-token --account <account> --expires-in 24h
```

## Context Management

```bash
# List available contexts
argocd context

# Switch context
argocd context <context-name>

# Delete context
argocd context <context-name> --delete
```

## Account Management

```bash
# Get current user info
argocd account get-user-info

# List accounts
argocd account list

# Update password
argocd account update-password

# Get account details
argocd account get --account <username>
```

## Logout

```bash
# Logout from current server
argocd logout argocd.example.com

# Relogin (refresh token)
argocd relogin
```

## Troubleshooting

### Certificate Issues
```bash
# Private CA: add the CA certificate to the system trust store.
# `argocd login` has no CA flag, and it ignores the global --server-crt.

# Skip TLS verification (sends your credentials to an unverified server; use only for a local port-forward)
argocd login localhost:8080 --insecure
```

### Connection Issues
```bash
# Check server connectivity
curl -k https://argocd.example.com/api/version

# Check ArgoCD server pod
kubectl get pods -n argocd -l app.kubernetes.io/name=argocd-server
```
