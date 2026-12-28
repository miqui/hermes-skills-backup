# ArgoCD Cluster Bootstrapping - Project Structure

Complete directory tree and file organization for the multi-repository GitOps environment.

---

## Skill Structure

```
References/
├── cluster-bootstrapping.md          # Main entry point
└── cluster-bootstrapping/
    ├── summary.md                    # Overview and scope
    ├── workflow.md                   # Step-by-step bootstrap process
    ├── tools.md                      # CLI commands and scripts
    ├── guidance.md                   # Best practices and troubleshooting
    ├── architecture.md               # System architecture deep dive
    ├── project-structure.md          # This file
    └── templates/
        ├── README.md                 # Template usage guide
        ├── cluster-secret.yaml       # Cluster registration secret
        ├── argocd-project.yaml       # RBAC project definition
        ├── applicationset-cluster-generator.yaml
        ├── applicationset-matrix-generator.yaml
        ├── values-base.yaml          # Base Helm values
        ├── values-dev.yaml           # Development values
        ├── values-prd.yaml           # Production values
        ├── external-secret-store.yaml # External Secrets config
        └── bootstrap-script.sh       # Automation script
```

---

## Infrastructure Repository Structure

```
infra-team/
│
├── applicationset/                           # ApplicationSet definitions
│   │
│   ├── kube-addons/                         # Platform components
│   │   ├── cert-manager.yaml                # 📄 Certificate management
│   │   ├── external-secrets.yaml            # 📄 Secret management
│   │   ├── external-dns.yaml                # 📄 DNS automation
│   │   ├── ingress-nginx.yaml               # 📄 Ingress controller
│   │   ├── prometheus-stack.yaml            # 📄 Monitoring
│   │   ├── loki.yaml                        # 📄 Logging
│   │   ├── grafana.yaml                     # 📄 Visualization
│   │   ├── argocd-image-updater.yaml        # 📄 Image automation
│   │   └── kargo.yaml                       # 📄 Progressive delivery
│   │
│   ├── applications/                        # Business applications
│   │   ├── commerce/
│   │   │   ├── api.yaml
│   │   │   ├── web.yaml
│   │   │   └── workers.yaml
│   │   ├── billing/
│   │   │   └── billing-api.yaml
│   │   └── customerportal/
│   │       └── panel-web.yaml
│   │
│   └── master-applicationset.yaml           # 📄 Orchestrator
│
├── argocd-clusters/                         # Cluster registration
│   │
│   │   # Development clusters
│   ├── commerce-dev.yaml                   # 📄 labels: env=dev, node-type=spot
│   ├── billing-dev.yaml                    # 📄 labels: env=dev, node-type=spot
│   ├── search-dev.yaml                     # 📄 labels: env=dev, node-type=spot
│   │
│   │   # Homologation clusters
│   ├── commerce-hlg.yaml                   # 📄 labels: env=hlg, node-type=mixed
│   ├── billing-hlg.yaml                    # 📄 labels: env=hlg, node-type=mixed
│   │
│   │   # Production clusters
│   ├── commerce-prd.yaml                   # 📄 labels: env=prd, node-type=standard
│   ├── billing-prd.yaml                    # 📄 labels: env=prd, node-type=standard
│   │
│   │   # Hub cluster
│   └── commerce-hub.yaml                   # 📄 labels: env=hub, tier=platform
│
├── argocd-projects/                         # RBAC definitions
│   │
│   │   # Platform projects
│   ├── platform.yaml                       # 📄 Platform team project
│   │
│   │   # Cluster-specific projects
│   ├── commerce-dev.yaml                   # 📄 Dev cluster project
│   ├── commerce-hlg.yaml                   # 📄 HLG cluster project
│   ├── commerce-prd.yaml                   # 📄 PRD cluster project
│   ├── billing-dev.yaml
│   ├── billing-hlg.yaml
│   └── billing-prd.yaml
│
├── argocd/                                  # ArgoCD configuration
│   ├── argocd-cm.yaml                      # 📄 ConfigMap
│   ├── argocd-rbac-cm.yaml                 # 📄 RBAC ConfigMap
│   ├── argocd-secret.yaml                  # 📄 ExternalSecret only, never plain values
│   ├── argocd-notifications-cm.yaml        # 📄 Notifications config
│   └── argocd-notifications-secret.yaml    # 📄 ExternalSecret only, never plain values
│
├── applicationset-templates/                # Reusable templates
│   ├── multi-source-helm.yaml              # 📄 Standard multi-source pattern
│   ├── cluster-generator.yaml              # 📄 Cluster generator base
│   ├── matrix-generator.yaml               # 📄 Matrix generator base
│   └── progressive-rollout.yaml            # 📄 Progressive delivery
│
├── helm-charts/                             # Custom Helm charts
│   ├── common/                             # Shared templates
│   │   └── templates/
│   │       ├── _helpers.tpl
│   │       ├── deployment.yaml
│   │       ├── service.yaml
│   │       └── ingress.yaml
│   └── applications/                       # Business app charts
│       ├── commerce-api/
│       │   ├── Chart.yaml
│       │   ├── values.yaml
│       │   └── templates/
│       └── billing-api/
│
└── scripts/                                 # Operational scripts
    ├── bootstrap-cluster.sh                # 📄 Cluster bootstrap
    ├── validate-cluster.sh                 # 📄 Cluster validation
    ├── cleanup-cluster.sh                  # 📄 Cluster removal
    ├── sync-all-apps.sh                    # 📄 Bulk sync
    └── check-health.sh                     # 📄 Health check
```

---

## Values Repository Structure

```
argo-cd-helm-values/
│
└── kube-addons/
    │
    ├── cert-manager/                        # Certificate management
    │   ├── base/
    │   │   └── values.yaml                 # 📄 Base values (all envs)
    │   ├── commerce-dev/
    │   │   └── values.yaml                 # 📄 Dev: spot tolerations
    │   ├── commerce-hlg/
    │   │   └── values.yaml                 # 📄 HLG: 2 replicas
    │   ├── commerce-prd/
    │   │   └── values.yaml                 # 📄 PRD: 3 replicas, HA
    │   ├── billing-dev/
    │   │   └── values.yaml
    │   ├── billing-hlg/
    │   │   └── values.yaml
    │   └── billing-prd/
    │       └── values.yaml
    │
    ├── external-secrets/                    # Secret management
    │   ├── base/
    │   │   └── values.yaml
    │   ├── commerce-dev/
    │   │   └── values.yaml
    │   ├── commerce-hlg/
    │   │   └── values.yaml
    │   └── commerce-prd/
    │       └── values.yaml
    │
    ├── ingress-nginx/                       # Ingress controller
    │   ├── base/
    │   │   └── values.yaml                 # 📄 Metrics, service config
    │   ├── commerce-dev/
    │   │   └── values.yaml                 # 📄 Spot tolerations, 1 replica
    │   ├── commerce-hlg/
    │   │   └── values.yaml                 # 📄 Mixed nodes, 2 replicas
    │   └── commerce-prd/
    │       └── values.yaml                 # 📄 Standard nodes, 3 replicas, PDB
    │
    ├── prometheus-stack/                    # Monitoring
    │   ├── base/
    │   │   └── values.yaml                 # 📄 ServiceMonitors, rules
    │   ├── commerce-dev/
    │   │   └── values.yaml                 # 📄 3d retention, 10Gi storage
    │   ├── commerce-hlg/
    │   │   └── values.yaml                 # 📄 7d retention, 50Gi storage
    │   └── commerce-prd/
    │       └── values.yaml                 # 📄 30d retention, 200Gi storage
    │
    ├── loki/                                # Logging
    │   ├── base/
    │   │   └── values.yaml
    │   ├── commerce-dev/
    │   │   └── values.yaml
    │   ├── commerce-hlg/
    │   │   └── values.yaml
    │   └── commerce-prd/
    │       └── values.yaml
    │
    ├── external-dns/                        # DNS automation
    │   ├── base/
    │   │   └── values.yaml
    │   ├── commerce-dev/
    │   │   └── values.yaml
    │   └── commerce-prd/
    │       └── values.yaml
    │
    ├── grafana/                             # Visualization
    │   ├── base/
    │   │   └── values.yaml
    │   └── commerce-hub/
    │       └── values.yaml
    │
    └── ... (28+ components)
```

---

## Documentation Repository Structure

```
docs/
│
├── argocd/                                  # ArgoCD documentation
│   ├── argocd-architecture.md              # 📄 System architecture
│   ├── argocd-applicationsets.md           # 📄 ApplicationSet guide
│   ├── argocd-multi-source.md              # 📄 Multi-source patterns
│   ├── argocd-rbac.md                      # 📄 RBAC configuration
│   ├── argocd-notifications.md             # 📄 Notification setup
│   └── argocd-troubleshooting.md           # 📄 Common issues
│
├── clusters/                                # Cluster documentation
│   ├── commerce-dev.md                     # 📄 Dev cluster profile
│   ├── commerce-hlg.md                     # 📄 HLG cluster profile
│   ├── commerce-prd.md                     # 📄 PRD cluster profile
│   ├── commerce-hub.md                     # 📄 Hub cluster profile
│   └── cluster-inventory.md                # 📄 Full inventory
│
├── components/                              # Component documentation
│   ├── cert-manager.md                     # 📄 Certificate setup
│   ├── external-secrets.md                 # 📄 Secret management
│   ├── ingress-nginx.md                    # 📄 Ingress configuration
│   ├── prometheus-stack.md                 # 📄 Monitoring setup
│   └── loki.md                             # 📄 Logging setup
│
├── runbooks/                                # Operational runbooks
│   ├── cluster-bootstrap.md                # 📄 Bootstrap procedure
│   ├── cluster-upgrade.md                  # 📄 Upgrade procedure
│   ├── disaster-recovery.md                # 📄 DR procedures
│   └── incident-response.md                # 📄 Incident handling
│
└── getting-started.md                       # 📄 Quick start guide
```

---

## Naming Conventions

### Files
```
Pattern: <resource-type>-<identifier>.yaml

Examples:
  applicationset/kube-addons/ingress-nginx.yaml
  argocd-clusters/commerce-dev.yaml
  argocd-projects/platform.yaml
```

### Directories
```
Pattern: <category>/<subcategory>/<identifier>/

Examples:
  kube-addons/ingress-nginx/commerce-dev/
  applications/commerce/api/
```

### Values Files
```
Pattern: kube-addons/<component>/<cluster>/values.yaml

Examples:
  kube-addons/ingress-nginx/base/values.yaml
  kube-addons/ingress-nginx/commerce-dev/values.yaml
  kube-addons/prometheus-stack/commerce-prd/values.yaml
```
