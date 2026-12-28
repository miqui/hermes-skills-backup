---
name: argocd-application-install
description: Create and manage ArgoCD ApplicationSets for new workloads using a multi-source template pattern. USE WHEN adding a new service to ArgoCD OR creating an ApplicationSet from template OR deploying a new kube-addon OR onboarding a workload to the GitOps platform OR need to know which clusters to target for a service.
---

# ArgoCD App Install

Create ArgoCD ApplicationSets for new workloads following a multi-repository GitOps pattern. Uses the TEMPLATE.yaml of your own repository (not part of this skill) with list generator, multi-source Helm configuration, and Kustomize registration.

## Workflow Routing

| Workflow | Trigger | File |
|----------|---------|------|
| **CreateApplicationSet** | "add service", "new applicationset", "deploy workload", "create appset" | `../Workflows/application-install/CreateApplicationSet.md` |
| **ValidateApplicationSet** | "validate appset", "check applicationset", "verify deployment" | `../Workflows/application-install/ValidateApplicationSet.md` |

## Examples

**Example 1: Add a new monitoring service**
```
User: "Add grafana-oncall to the ArgoCD platform"
-> Invokes CreateApplicationSet workflow
-> Copies TEMPLATE.yaml to grafana-oncall.yaml
-> Replaces placeholders (chart, repo, namespace, component)
-> Creates values files per cluster in argo-cd-helm-values/
-> Registers in kustomization.yaml
-> Runs pre-commit validation
```

**Example 2: Validate an existing ApplicationSet**
```
User: "Validate the robusta applicationset is correct"
-> Invokes ValidateApplicationSet workflow
-> Checks YAML syntax, cluster URLs, values file existence
-> Verifies kustomization.yaml registration
-> Reports any issues found
```

**Example 3: Add service to specific clusters only**
```
User: "Deploy phpmyadmin only to dev clusters"
-> Invokes CreateApplicationSet workflow
-> Removes production/hub clusters from generator list
-> Only includes commerce-dev, billing-dev entries
-> Ensures spot tolerations in dev values
```

## Quick Reference

**Key Paths:**
- Template: `infra-team/applicationset/TEMPLATE.yaml`
- ApplicationSets: `infra-team/applicationset/`
- Values: `argo-cd-helm-values/kube-addons/<service>/<cluster>/values.yaml`
- Kustomization: `infra-team/applicationset/kustomization.yaml`

**Sync Wave Order:** `-10` core infra, `-5` security, `0` default, `5` apps, `10` monitoring.
Waves order ApplicationSets inside the root Application that applies them. They do not order the Applications that the ApplicationSets generate.

**Cluster Details:** [ClusterInventory.md](ClusterInventory.md) (a template to fill in)
