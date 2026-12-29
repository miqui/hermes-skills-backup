# Cluster Inventory

Template for the list of clusters an ArgoCD instance manages. The rows are examples.
Fill it in from `argocd cluster list` and keep the filled-in copy in your own private
repository: API server addresses describe internal infrastructure.

## Cluster Reference Table

| Cluster | URL | Project | Environment | Spot? | Business Unit |
|---------|-----|---------|-------------|-------|---------------|
| `commerce-hub` | `https://kubernetes.default.svc` | `kube-addons` | hub | No | commerce |
| `commerce-dev` | `https://aks-commerce-dev.example.com:443` | `kube-addons` | development | Yes | commerce |
| `commerce-prd` | `https://aks-commerce-prd.example.com:443` | `kube-addons` | production | No | commerce |
| `billing-dev` | `https://aks-billing-dev.example.com:443` | `billing-kube-addons` | development | Yes | billing |
| `billing-prd` | `https://aks-billing-prd.example.com:443` | `billing-kube-addons` | production | No | billing |

## Notes

- **Hub cluster** uses `https://kubernetes.default.svc` because ArgoCD runs in-cluster there
- **Development clusters** in this example use Azure Spot VMs, so workloads need the tolerations below
- **Project naming**: `kube-addons` for the main unit, `<unit>-kube-addons` for other business units
- Record per cluster whether the API server is private, and from which network it is reachable

## Spot Tolerations (Clusters with Spot nodes)

```yaml
tolerations:
  - key: kubernetes.azure.com/scalesetpriority
    operator: Equal
    value: "spot"
    effect: NoSchedule
```
