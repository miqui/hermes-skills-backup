# ArgoCD Cluster Bootstrapping - Summary

## Purpose

This skill provides a complete framework for bootstrapping new Kubernetes clusters into a multi-repository GitOps environment managed by ArgoCD. It covers the entire lifecycle from cluster provisioning through production deployment.

## Scope

### In Scope
- AKS cluster registration with ArgoCD
- Cluster secret creation with proper labels
- ArgoCD Project setup for RBAC
- ApplicationSet configuration for new clusters
- Multi-source Helm value management
- Environment-specific configurations (dev/hlg/prd)
- Troubleshooting connectivity and sync issues

### Out of Scope
- Underlying Azure infrastructure provisioning (see Terraform modules)
- ArgoCD server installation (assumes existing hub)
- Application code deployment (handled by separate ApplicationSets)

## Architecture Pattern

This implementation uses a **multi-repository GitOps pattern**:

```
┌──────────────────────┐     ┌──────────────────────┐
│   infra-team/        │     │ argo-cd-helm-values/ │
│   (Infrastructure)   │     │ (Environment Values) │
│                      │     │                      │
│ - ApplicationSets    │     │ - Per-cluster values │
│ - Cluster secrets    │     │ - Sensitive configs  │
│ - Project definitions│     │ - Feature flags      │
│ - Base Helm values   │     │                      │
└──────────┬───────────┘     └──────────┬───────────┘
           │                            │
           └──────────┬─────────────────┘
                      ▼
              ┌───────────────┐
              │   ArgoCD      │
              │ Multi-Source  │
              │  Application  │
              └───────────────┘
```

## Success Criteria

A cluster is fully bootstrapped when:
- [ ] Cluster appears in ArgoCD UI as "Connected"
- [ ] Cluster secret exists with correct labels
- [ ] ArgoCD Project grants appropriate permissions
- [ ] At least one ApplicationSet targets the cluster
- [ ] Test application syncs successfully
- [ ] Monitoring and logging are operational

## Related Skills

- `argocd` - Everyday application, project and repository work
- `kubernetes` - Cluster inspection and troubleshooting
- `argo-workflows` - Running jobs and pipelines on Kubernetes
