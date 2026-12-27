# ClusterManage Workflow

Manage ArgoCD cluster registrations - add, list, remove, and rotate credentials.

## Kubeconfig Reference

The kubectl commands in this workflow act on the current context, which must be the cluster Argo CD runs in. Check it first:
```bash
kubectl config current-context
# Or name the context explicitly: kubectl --context <argocd-cluster> ...
```

## Quick Commands

| Action | Command |
|--------|---------|
| List clusters | `argocd cluster list` |
| Get cluster | `argocd cluster get <server>` |
| Add cluster | `argocd cluster add <context>` |
| Remove cluster | `argocd cluster rm <server>` |
| Rotate auth | `argocd cluster rotate-auth <server>` |

## List Clusters

```bash
# List all registered clusters
argocd cluster list

# List with specific output
argocd cluster list -o wide
argocd cluster list -o json
argocd cluster list -o yaml

# List cluster server URLs only
argocd cluster list -o server
```

## Get Cluster Details

```bash
# Get cluster details
argocd cluster get <server-url>

# Get as JSON
argocd cluster get <server-url> -o json

# Get by cluster name
argocd cluster get <cluster-name>

# Example
argocd cluster get https://kubernetes.default.svc
argocd cluster get in-cluster
```

## Add Cluster

### From kubeconfig Context

```bash
# Add cluster from current kubeconfig context
argocd cluster add <context-name>

# Add with custom name
argocd cluster add <context-name> --name <friendly-name>

# Add in-cluster (for ArgoCD running in the cluster)
argocd cluster add <context-name> --in-cluster

# Add with specific kubeconfig
argocd cluster add <context-name> --kubeconfig /path/to/kubeconfig

# Add with namespace restrictions
argocd cluster add <context-name> --namespace <namespace>

# Add with labels
argocd cluster add <context-name> --label environment=production --label team=platform
```

### Add Azure AKS Cluster

```bash
# Get AKS credentials first
az aks get-credentials --resource-group <rg-name> --name <cluster-name>

# Add to ArgoCD. This creates an argocd-manager service account with cluster-admin rights
# in the target cluster; use --namespace to limit it to named namespaces.
argocd cluster add <aks-context-name> --name <friendly-name>

# Example
az aks get-credentials --resource-group rg-example --name aks-example-dev
argocd cluster add aks-example-dev --name example-dev --label environment=dev
```

### Add with Service Account

```bash
# Add cluster with existing service account
argocd cluster add <context-name> --service-account argocd-manager

# Create service account in target cluster first
kubectl create serviceaccount argocd-manager -n kube-system
kubectl create clusterrolebinding argocd-manager --clusterrole=cluster-admin --serviceaccount=kube-system:argocd-manager
```

## Set Cluster Properties

```bash
# Set cluster name
argocd cluster set <cluster-name> --name <new-name>

# Set namespace restrictions
argocd cluster set <cluster-name> --namespace <namespace1> --namespace <namespace2>

# Add labels
argocd cluster set <cluster-name> --label environment=production

# Restrict to a project: only possible when adding the cluster
argocd cluster add <context-name> --project <project-name> --upsert
```

## Remove Cluster

```bash
# Remove cluster by server URL
argocd cluster rm <server-url>

# Remove cluster by name
argocd cluster rm <cluster-name>

# Example
argocd cluster rm https://10.0.0.1:6443
argocd cluster rm example-dev
```

## Rotate Cluster Credentials

```bash
# Rotate authentication credentials
argocd cluster rotate-auth <server-url>

# Rotate by cluster name
argocd cluster rotate-auth <cluster-name>
```

## Cluster Secrets (Kubernetes)

### View Cluster Secrets

```bash
# List cluster secrets
kubectl get secrets -n argocd -l argocd.argoproj.io/secret-type=cluster

# Show one cluster secret without its credentials (-o yaml would print the bearer token)
kubectl describe secret -n argocd <cluster-secret-name>
```

### Create Cluster Secret Manually

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: cluster-example-dev
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: example-dev
  server: https://10.0.0.1:6443
  config: |
    {
      "bearerToken": "<token>",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<base64-ca-cert>"
      }
    }
```

### Cluster with Azure Workload Identity

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: cluster-aks-example-dev
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: example-dev
  server: https://aks-example-dev-xxxxx.hcp.eastus.azmk8s.io:443
  config: |
    {
      "execProviderConfig": {
        "command": "argocd-k8s-auth",
        "args": ["azure"],
        "env": {
          "AAD_LOGIN_METHOD": "workloadidentity",
          "AAD_ENVIRONMENT_NAME": "AzurePublicCloud",
          "AZURE_CLIENT_ID": "<client-id>",
          "AZURE_TENANT_ID": "<tenant-id>"
        },
        "apiVersion": "client.authentication.k8s.io/v1beta1"
      },
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<base64-ca-cert>"
      }
    }
```

## Troubleshooting

### Check Cluster Connectivity

```bash
# Test cluster connection
argocd cluster get <server> -o json | jq '.connectionState'

# Check cluster status in ArgoCD
kubectl get applications -A -o json | jq '.items[] | select(.spec.destination.server == "<server>") | .status.health'
```

### Common Issues

```bash
# Certificate issues - fix certificate-authority-data in the kubeconfig, then add the cluster again.
# (--insecure is about the connection to the Argo CD server, not to the target cluster.)
argocd cluster add <context> --upsert

# Token expired - rotate credentials
argocd cluster rotate-auth <server>

# Permission issues - check service account
kubectl auth can-i --list --as=system:serviceaccount:kube-system:argocd-manager
```

### Check ArgoCD Application Controller Logs

```bash
# Check for cluster connection errors
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-application-controller -f | grep -i "cluster"
```
