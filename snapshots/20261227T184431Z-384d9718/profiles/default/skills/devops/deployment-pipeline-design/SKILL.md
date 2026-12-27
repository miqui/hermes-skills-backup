---
name: deployment-pipeline-design
description: Design pipeline stages, approvals, rollouts, and rollback.
version: 2.0.0
author: Community, revised by Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [ci-cd, pipeline, deployment, architecture, approval-gates, devops]
    related_skills: [cicd-automation-workflow-automate, github-actions-ci, argocd, kubernetes]
---

# Deployment Pipeline Design Skill

Helps choose the stages, approval gates, rollout strategy and rollback for a deployment pipeline. Examples use Kubernetes with GitHub Actions, GitLab CI and Azure Pipelines. For ready-to-use workflow files, use `cicd-automation-workflow-automate`.

## When to Use

- Designing or reviewing the path from merge to production
- Adding an approval gate, a canary or a blue-green release
- Making rollback automatic

Don't use for fixing a single failing CI job.

## Prerequisites

- `kubectl` pointed at the right cluster. Confirm with `kubectl config current-context` before any command that changes something.
- Canary example only: the Argo Rollouts controller and its `kubectl` plugin

## Quick Reference

| Strategy | Use when | Cost | Rollback |
|---|---|---|---|
| Rolling | Default; old and new versions can run together | Low | `rollout undo`, takes minutes |
| Blue-green | You need an instant switch, or versions can't mix | Double capacity during the release | Point the Service back, takes seconds |
| Canary | Risky change, with good metrics | Low | Abort the rollout |
| Feature flag | Release separately from deploy | Flag upkeep | Turn the flag off |

## Procedure

### 1. Order the stages

Build once → test and scan → push → staging → integration tests → approval → production → verify → roll back if verification fails.

Deploy the exact image digest that passed staging. Database changes must work with both the old and new version, or rollback will not.

### 2. Add the approval gate

**GitHub Actions.** The gate is the environment's *required reviewers* setting. The YAML alone gates nothing.

```yaml
production-deploy:
  needs: staging-deploy
  runs-on: ubuntu-latest
  environment:
    name: production
    url: https://app.example.com
  steps:
    - run: ./deploy.sh production
```

**GitLab CI.** `when: manual` waits for a person. (`when: delayed` is only a timer.) Use a protected environment to limit who can start it.

```yaml
deploy:production:
  stage: deploy
  script:
    - ./deploy.sh production
  environment:
    name: production
  rules:
    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH
      when: manual
```

**Azure Pipelines.** Prefer an approval check on the environment. If you need it in YAML, `ManualValidation` runs only in an agentless job, so it can't be a step in a deployment job.

```yaml
- stage: Production
  dependsOn: Staging
  jobs:
    - job: Approve
      pool: server
      timeoutInMinutes: 1440
      steps:
        - task: ManualValidation@1
          inputs:
            notifyUsers: team-leads@example.com
            instructions: Review staging metrics before approving
            onTimeout: reject
    - deployment: Deploy
      dependsOn: Approve
      environment: production
      strategy:
        runOnce:
          deploy:
            steps:
              - script: ./deploy.sh production
```

### 3. Pick the rollout

**Rolling.** Needs a readiness probe. Without one, Kubernetes sends traffic to pods that aren't ready.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
spec:
  replicas: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels: { app: my-app }
  template:
    metadata:
      labels: { app: my-app }
    spec:
      containers:
        - name: app
          image: registry.example.com/my-app@sha256:DIGEST
          readinessProbe:
            httpGet: { path: /health, port: 8080 }
```

**Blue-green.** Traffic follows the Service's *selector*. Relabeling the Service object changes nothing.

```bash
kubectl apply -f green-deployment.yaml
kubectl rollout status deployment/my-app-green --timeout=5m
# Test green through its own Service, then switch traffic:
kubectl patch service my-app -p '{"spec":{"selector":{"app":"my-app","version":"green"}}}'
# Roll back:
kubectl patch service my-app -p '{"spec":{"selector":{"app":"my-app","version":"blue"}}}'
```

**Canary (Argo Rollouts).** Without a traffic router, the weights are approximated by pod count.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: my-app
spec:
  replicas: 10
  selector:
    matchLabels: { app: my-app }
  template:
    metadata:
      labels: { app: my-app }
    spec:
      containers:
        - name: app
          image: registry.example.com/my-app@sha256:DIGEST
  strategy:
    canary:
      steps:
        - setWeight: 10
        - pause: { duration: 5m }
        - setWeight: 50
        - pause: {}   # waits for `promote`
```

```bash
kubectl argo rollouts status my-app     # watch
kubectl argo rollouts promote my-app    # continue past the pause
kubectl argo rollouts abort my-app      # send traffic back to the stable version
```

### 4. Verify, and roll back on failure

```yaml
- run: kubectl apply -f k8s/production/
- run: kubectl rollout status deployment/my-app --timeout=5m
- name: Health check
  run: curl --fail --silent --show-error --retry 10 --retry-all-errors --retry-delay 10 https://app.example.com/health
- name: Roll back
  if: failure()
  run: |
    kubectl rollout undo deployment/my-app
    kubectl rollout status deployment/my-app --timeout=5m
```

Check the error rate as a ratio, and fail when there is no data:

```bash
query='sum(rate(http_requests_total{job="my-app",code=~"5.."}[5m])) / sum(rate(http_requests_total{job="my-app"}[5m]))'
rate=$(curl --fail --silent --get "$PROMETHEUS_URL/api/v1/query" --data-urlencode "query=$query" \
  | jq -er '.data.result[0].value[1]') || { echo "no metrics" >&2; exit 1; }
awk -v r="$rate" 'BEGIN { exit !(r < 0.01) }' || { echo "error rate too high: $rate" >&2; exit 1; }
```

### 5. Track the result

Deployment frequency, lead time for changes, change failure rate, and time to restore service.

## Pitfalls

- **`kubectl argo rollouts promote` right after `apply`** skips the canary's current pause. Never automate it without checking metrics first. `--full` skips every step.
- **Each CI job starts on a clean machine.** An image built in one job isn't in the next unless it is pushed.
- **`rollout undo` with GitOps** is reverted at the next sync. Revert the commit instead.
- **`kubectl rollout undo` does not undo database migrations.**
- **PromQL in a raw URL** breaks because `curl` expands `[]` and `{}`. Use `--data-urlencode`.

## Verification

Release a build that fails its health check to staging. The pipeline must stop before production and staging must return to the previous version.
