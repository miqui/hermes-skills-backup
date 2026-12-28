#!/usr/bin/env bash
# =============================================================================
# ArgoCD Cluster Bootstrap Script
# =============================================================================
#
# Generates the GitOps files for a new cluster in two local checkouts:
# - Cluster secret (declarative registration, Azure workload identity)
# - ArgoCD project
# - Values files for each component
#
# It only writes local files. It does not change any cluster, does not call
# ArgoCD, and does not commit or push. Existing files are never overwritten.
#
# Usage:
#   ./bootstrap-script.sh --name <cluster-name> --environment <env> \
#     --region <region> --client-id <id> [options]
#
# Options:
#   --name          Cluster name (required)
#   --environment   Environment: dev|hlg|prd|hub (required)
#   --region        Azure region label (required)
#   --client-id     Client ID of the Azure identity ArgoCD uses (required)
#   --context       kubeconfig context of the cluster (default: aks-<name>)
#   --node-type     Node type: spot|standard|mixed (default: standard)
#   --infra-repo    Path to infra-team repo (default: ./infra-team)
#   --values-repo   Path to values repo (default: ./argo-cd-helm-values)
#   --dry-run       List the files that would be written, write nothing
#   --help          Show this help message
#
# Example:
#   ./bootstrap-script.sh \
#     --name commerce-dev-02 \
#     --environment dev \
#     --region brazilsouth \
#     --client-id 00000000-0000-0000-0000-000000000000 \
#     --node-type spot \
#     --dry-run
#
# =============================================================================

set -euo pipefail

# Default values
NODE_TYPE="standard"
INFRA_REPO="./infra-team"
VALUES_REPO="./argo-cd-helm-values"
DRY_RUN="false"
CLUSTER_NAME=""
ENVIRONMENT=""
REGION=""
CLIENT_ID=""
CONTEXT=""
SERVER_URL=""
CA_DATA=""

CREATED=()
SKIPPED=()

# Components to scaffold
COMPONENTS=(
    "cert-manager"
    "external-secrets"
    "prometheus-stack"
    "loki"
    "external-dns"
)

# -----------------------------------------------------------------------------
# Helper Functions
# -----------------------------------------------------------------------------

log_info()    { printf '[INFO] %s\n' "$1"; }
log_warning() { printf '[WARNING] %s\n' "$1" >&2; }
die()         { printf '[ERROR] %s\n' "$1" >&2; exit 1; }

show_help() {
    sed -n '/^# Usage:/,/^# ====/p' "$0" | sed -e '/^# ====/d' -e 's/^# \{0,1\}//'
}

need_value() {
    [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || die "$1 needs a value"
}

# write_file <path>: writes stdin to a new file. Skips a file that exists.
write_file() {
    local path=$1
    local content
    content=$(cat)

    if [[ -e "$path" ]]; then
        log_warning "Exists, left unchanged: $path"
        SKIPPED+=("$path")
        return 0
    fi
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "[DRY-RUN] Would create: $path"
    else
        mkdir -p "$(dirname "$path")"
        printf '%s\n' "$content" > "$path"
        log_info "Created: $path"
    fi
    CREATED+=("$path")
}

# -----------------------------------------------------------------------------
# Argument Parsing
# -----------------------------------------------------------------------------

while [[ $# -gt 0 ]]; do
    case $1 in
        --name)        need_value "$@"; CLUSTER_NAME="$2"; shift 2 ;;
        --environment) need_value "$@"; ENVIRONMENT="$2"; shift 2 ;;
        --region)      need_value "$@"; REGION="$2"; shift 2 ;;
        --client-id)   need_value "$@"; CLIENT_ID="$2"; shift 2 ;;
        --context)     need_value "$@"; CONTEXT="$2"; shift 2 ;;
        --node-type)   need_value "$@"; NODE_TYPE="$2"; shift 2 ;;
        --infra-repo)  need_value "$@"; INFRA_REPO="$2"; shift 2 ;;
        --values-repo) need_value "$@"; VALUES_REPO="$2"; shift 2 ;;
        --dry-run)     DRY_RUN="true"; shift ;;
        --help|-h)     show_help; exit 0 ;;
        *)             die "Unknown option: $1" ;;
    esac
done

# -----------------------------------------------------------------------------
# Validation
# -----------------------------------------------------------------------------

validate_inputs() {
    [[ -n "$CLUSTER_NAME" ]] || die "--name is required"
    [[ -n "$ENVIRONMENT" ]] || die "--environment is required"
    [[ -n "$REGION" ]] || die "--region is required"
    [[ -n "$CLIENT_ID" ]] || die "--client-id is required"

    # The name is used in file paths and as a Kubernetes object name and label.
    [[ "$CLUSTER_NAME" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$ ]] ||
        die "Invalid name: $CLUSTER_NAME (lowercase letters, digits and '-', at most 63 characters)"
    [[ "$ENVIRONMENT" =~ ^(dev|hlg|prd|hub)$ ]] ||
        die "Invalid environment: $ENVIRONMENT (must be dev|hlg|prd|hub)"
    [[ "$NODE_TYPE" =~ ^(spot|standard|mixed)$ ]] ||
        die "Invalid node-type: $NODE_TYPE (must be spot|standard|mixed)"
    [[ "$REGION" =~ ^[a-z0-9]+$ ]] || die "Invalid region: $REGION"
    [[ "$CLIENT_ID" =~ ^[0-9a-fA-F-]{36}$ ]] || die "Invalid client ID: $CLIENT_ID"

    [[ -d "$INFRA_REPO" ]] || die "Infra repository not found: $INFRA_REPO"
    [[ -d "$VALUES_REPO" ]] || die "Values repository not found: $VALUES_REPO"
}

# -----------------------------------------------------------------------------
# Read API server URL and CA from the local kubeconfig (no cluster access)
# -----------------------------------------------------------------------------

read_cluster_endpoint() {
    local context="${CONTEXT:-aks-${CLUSTER_NAME}}"
    command -v kubectl > /dev/null || die "Required command not found: kubectl"

    kubectl config get-contexts "$context" > /dev/null 2>&1 ||
        die "kubectl context not found: $context (run: az aks get-credentials --resource-group <rg> --name <aks-name>)"

    SERVER_URL=$(kubectl config view --raw --minify --context "$context" \
        -o jsonpath='{.clusters[0].cluster.server}')
    CA_DATA=$(kubectl config view --raw --minify --context "$context" \
        -o jsonpath='{.clusters[0].cluster.certificate-authority-data}')

    [[ "$SERVER_URL" == https://* ]] || die "No https API server URL in context $context"
    [[ -n "$CA_DATA" ]] || die "No certificate-authority-data in context $context"
}

# -----------------------------------------------------------------------------
# Generate Cluster Secret (contains no credentials)
# -----------------------------------------------------------------------------

generate_cluster_secret() {
    write_file "${INFRA_REPO}/argocd-clusters/${CLUSTER_NAME}.yaml" << EOF
apiVersion: v1
kind: Secret
metadata:
  name: ${CLUSTER_NAME}
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
    environment: ${ENVIRONMENT}
    region: ${REGION}
    cluster-name: ${CLUSTER_NAME}
    node-type: ${NODE_TYPE}
    connection-type: internal
    tier: application
type: Opaque
stringData:
  name: ${CLUSTER_NAME}
  server: ${SERVER_URL}
  config: |
    {
      "execProviderConfig": {
        "command": "argocd-k8s-auth",
        "env": {
          "AAD_LOGIN_METHOD": "workloadidentity",
          "AZURE_CLIENT_ID": "${CLIENT_ID}"
        },
        "args": ["azure"],
        "apiVersion": "client.authentication.k8s.io/v1beta1"
      },
      "tlsClientConfig": {
        "insecure": false,
        "caData": "${CA_DATA}"
      }
    }
EOF
}

# -----------------------------------------------------------------------------
# Generate ArgoCD Project
# -----------------------------------------------------------------------------

generate_argocd_project() {
    write_file "${INFRA_REPO}/argocd-projects/${CLUSTER_NAME}.yaml" << EOF
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: ${CLUSTER_NAME}
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  description: "${CLUSTER_NAME} Cluster Project (${ENVIRONMENT})"
  # Replace the first two with your own repositories
  sourceRepos:
    - https://github.com/org/infra-team.git
    - https://github.com/org/argo-cd-helm-values.git
    - https://charts.jetstack.io
    - https://charts.external-secrets.io
    - https://prometheus-community.github.io/helm-charts
    - https://grafana.github.io/helm-charts
    - https://kubernetes-sigs.github.io/external-dns
  # One entry per namespace this project may deploy to
  # (cert-manager and prometheus-stack also place objects in kube-system)
  destinations:
$(for component in "${COMPONENTS[@]}"; do
    printf '    - namespace: %s\n      server: %s\n' "$component" "$SERVER_URL"
done)
  # Cluster-scoped kinds the add-ons above install. Extend when a sync reports
  # that a kind is not permitted in the project.
  clusterResourceWhitelist:
    - group: ''
      kind: Namespace
    - group: apiextensions.k8s.io
      kind: CustomResourceDefinition
    - group: rbac.authorization.k8s.io
      kind: ClusterRole
    - group: rbac.authorization.k8s.io
      kind: ClusterRoleBinding
    - group: admissionregistration.k8s.io
      kind: MutatingWebhookConfiguration
    - group: admissionregistration.k8s.io
      kind: ValidatingWebhookConfiguration
  orphanedResources:
    warn: true
EOF
}

# -----------------------------------------------------------------------------
# Generate Values Files
# -----------------------------------------------------------------------------

values_header() {
    cat << EOF
# $1 values for ${CLUSTER_NAME}
# Environment: ${ENVIRONMENT}
# Region: ${REGION}
EOF
}

spot_values() {
    [[ "$NODE_TYPE" == "spot" ]] || return 0
    cat << EOF

# Spot instance scheduling
tolerations:
  - key: "kubernetes.azure.com/scalesetpriority"
    operator: "Equal"
    value: "spot"
    effect: "NoSchedule"

nodeSelector:
  kubernetes.azure.com/scalesetpriority: spot
EOF
}

# sizing_values <replicas> <cpu req> <memory req> <cpu limit> <memory limit>
sizing_values() {
    cat << EOF

replicaCount: $1

resources:
  requests:
    cpu: $2
    memory: $3
  limits:
    cpu: $4
    memory: $5
EOF
}

ha_values() {
    cat << EOF

# High availability
podDisruptionBudget:
  enabled: true
  minAvailable: 2

affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app.kubernetes.io/name: $1
        topologyKey: kubernetes.io/hostname
EOF
}

component_values() {
    local component=$1
    values_header "$component"

    case "$component" in
        cert-manager|external-secrets)
            # These charts take the settings below at the top level.
            case "$ENVIRONMENT" in
                dev) sizing_values 1 100m 128Mi 500m 512Mi ;;
                prd) sizing_values 3 500m 512Mi 2000m 2Gi
                     ha_values "$component" ;;
                *)   sizing_values 2 250m 256Mi 1000m 1Gi ;;
            esac
            if [[ "$component" == "external-secrets" && "$ENVIRONMENT" != "dev" ]]; then
                printf '\n# Needed when replicaCount is above 1\nleaderElect: true\n'
            fi
            spot_values
            ;;
        *)
            # Helm ignores keys a chart does not know, so nothing is guessed here.
            cat << EOF

# Add overrides here. Key names differ per chart; list them with:
#   helm show values <repo>/<chart>
EOF
            ;;
    esac
}

generate_values_files() {
    local component
    for component in "${COMPONENTS[@]}"; do
        write_file "${VALUES_REPO}/kube-addons/${component}/${CLUSTER_NAME}/values.yaml" \
            < <(component_values "$component")
    done
}

# -----------------------------------------------------------------------------
# Summary
# -----------------------------------------------------------------------------

show_summary() {
    local path
    echo ""
    if [[ "$DRY_RUN" == "true" ]]; then
        echo "DRY RUN for ${CLUSTER_NAME}: no files were written."
        return 0
    fi

    echo "Files created for ${CLUSTER_NAME}: ${#CREATED[@]}, left unchanged: ${#SKIPPED[@]}"
    if [[ ${#CREATED[@]} -gt 0 ]]; then
        for path in "${CREATED[@]}"; do echo "  + $path"; done
    fi
    if [[ ${#SKIPPED[@]} -gt 0 ]]; then
        for path in "${SKIPPED[@]}"; do echo "  = $path"; done
    fi
    cat << EOF

Next Steps (the cluster is not registered yet):
  1. Review the files, replace the example repository URLs in the project.
  2. Give the identity ${CLIENT_ID} access to the cluster API.
  3. In each repository, add only the files listed above, commit them on a
     branch and open a pull request.
  4. After the merge, check: argocd cluster list
EOF
}

# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------

validate_inputs
read_cluster_endpoint
generate_cluster_secret
generate_argocd_project
generate_values_files
show_summary
