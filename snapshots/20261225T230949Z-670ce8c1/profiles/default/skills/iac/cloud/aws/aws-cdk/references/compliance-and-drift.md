# Compliance and Drift Reference

## Table of Contents

- [Overview](#overview)
- [cdk-nag Setup and Rule Packs](#cdk-nag-setup-and-rule-packs)
  - [Installation](#installation)
  - [Available Rule Packs](#available-rule-packs)
  - [Applying Rule Packs](#applying-rule-packs)
- [Suppression Patterns](#suppression-patterns)
- [Drift Detection](#drift-detection)
  - [cdk drift vs cdk diff](#cdk-drift-vs-cdk-diff)
  - [Running Drift Detection](#running-drift-detection)
- [Drift Resolution Strategies](#drift-resolution-strategies)
- [CI Integration](#ci-integration)
  - [Strict Mode](#strict-mode)
  - [cdk-nag in CI](#cdk-nag-in-ci)
  - [Drift in CI](#drift-in-ci)
  - [Security Scanning Layers](#security-scanning-layers)
  - [Strict Mode Rollout](#strict-mode-rollout)

---

## Overview

CDK applications MUST be scanned for compliance violations before deployment and
monitored for drift after deployment. `cdk-nag` provides synth-time policy
enforcement. `cdk drift` detects runtime configuration changes made outside CDK.

---

## cdk-nag Setup and Rule Packs

### Installation

```bash
npm install cdk-nag      # Python: pip install cdk-nag
```

cdk-nag MUST be wired in before the first deploy to prevent non-compliant
resources from ever reaching production.

The examples here are for **cdk-nag 3.x**, which needs `aws-cdk-lib` ≥ 2.257.0
and is a policy validation plugin, not an Aspect. cdk-nag 2.x used
`Aspects.of(app).add(new Pack())` and `NagSuppressions`; 3.x removed
`NagSuppressions`. See the package's `MIGRATION.md`.

### Available Rule Packs

| Rule Pack               | Use Case                                    |
|-------------------------|---------------------------------------------|
| `AwsSolutionsChecks`    | General AWS best practices                  |
| `HIPAASecurityChecks`   | HIPAA compliance                            |
| `NIST80053R5Checks`     | NIST 800-53 Rev 5 compliance                |
| `PCIDSS321Checks`       | PCI DSS 3.2.1 compliance                    |

cdk-nag has no SOX pack. `NIST80053R5Checks` plus `AwsSolutionsChecks` is a
common starting point, not evidence of SOX compliance.

### Applying Rule Packs

Rule packs are registered as validation plugins:

```typescript
import { App, Validations } from 'aws-cdk-lib';
import { AwsSolutionsChecks, NIST80053R5Checks } from 'cdk-nag';

const app = new App();
Validations.of(app).addPlugins(new AwsSolutionsChecks(app));
// Multiple rule packs MAY be applied:
Validations.of(app).addPlugins(new NIST80053R5Checks(app));
```

```python
from aws_cdk import App, Validations
from cdk_nag import AwsSolutionsChecks

app = App()
Validations.of(app).add_plugins(AwsSolutionsChecks(app))
```

---

## Suppression Patterns

When a finding is intentionally accepted, acknowledge it with
`Validations.of(construct).acknowledge()`, one rule per call. Every
acknowledgment MUST include a documented reason:

```typescript
import { Validations } from 'aws-cdk-lib';

Validations.of($CONSTRUCT).acknowledge({
  id: 'AwsSolutions-S1',
  reason: '$DOCUMENTED_JUSTIFICATION',
});
```

```python
from aws_cdk import Acknowledgment, Validations

Validations.of(bucket).acknowledge(
    Acknowledgment(id="AwsSolutions-S1", reason="$DOCUMENTED_JUSTIFICATION")
)
```

Acknowledging a stack or construct covers everything under it.
Acknowledgments MUST NOT be used to bypass findings without genuine
justification.

---

## Drift Detection

### cdk drift vs cdk diff

- `cdk diff` compares the local CDK app against the **last deployed template**.
  It shows what a new deployment would change.
- `cdk drift` compares the **deployed template** against the **actual live
  resource state**. It shows out-of-band changes made outside CDK.

### Running Drift Detection

Single stack:

```bash
cdk drift $STACK_NAME
```

All stacks:

```bash
cdk drift
```

---

## Drift Resolution Strategies

When drift is detected, resolve it using one of these approaches (in order of
preference):

1. **Revert** — Run `cdk deploy $STACK_NAME --revert-drift` (CDK CLI ≥
   2.1110.0) to bring live resources back to the template. A plain `cdk deploy`
   compares templates only and leaves drift on unchanged resources. Write-only
   properties such as Lambda code, and unsupported resource types, are not
   read from the live resource.

2. **Adopt the change** — If the out-of-band change is desired, update the CDK
   code to match the live state using `Cfn<Resource>PropsMixin` to adopt the drifted
   property values.

3. **Fallback overrides** — If `Cfn<Resource>PropsMixin` is not available for the
   resource type, use `addPropertyOverride` or `node.defaultChild` to set the
   property at the L1 level.

4. **Handle deleted resources** — If a resource was deleted outside CDK,
   remove it from the CDK code or re-import it.

Drift SHOULD be prevented proactively using SCPs (Service Control Policies) that
restrict manual changes to CDK-managed resources.

---

## CI Integration

### Strict Mode

`--strict` MUST be passed on every `cdk synth` and `cdk deploy` in CI. Strict
mode promotes warnings to build failures:

```bash
npx cdk synth --strict
npx cdk deploy $STACK_NAME --strict
```

Pair `--strict` with cdk-nag to catch both CDK warnings and compliance violations.

With `aws-cdk-lib` 2.279.0, any cross-stack reference without an explicit
strength emits a warning, so `--strict` fails until
`@aws-cdk/core:defaultCrossStackReferences` is set (see
[troubleshooting-deployment](troubleshooting-deployment.md#deadly-embrace-cross-stack-reference-deadlock)).

### cdk-nag in CI

cdk-nag MUST be enforced in CI pipelines. Error-level violations fail synth,
with or without `--strict`, and are written to `validation-report.json` in the
cloud assembly.

cdk-nag scans for:

- Over-permissive IAM policies
- Open security groups
- Unencrypted resources
- Missing logging

### Drift in CI

Automate drift detection in CI with the `--fail` flag:

```bash
cdk drift --fail
```

This exits with a non-zero code when drift is detected, failing the pipeline.
A clean result is not proof: CloudFormation checks only explicitly set
properties on supported resource types, skips nested stacks, and cannot read
write-only properties such as Lambda code.

### Security Scanning Layers

1. Wire cdk-nag first as the primary compliance layer.
2. Add Checkov as a second scanning layer for additional coverage.

### Strict Mode Rollout

To adopt `--strict` incrementally on an existing project:

1. Collect current warnings with `cdk synth`.
2. Triage each warning — determine if it is a real issue or acceptable.
3. Fix genuine issues; acknowledge accepted findings with `Validations.of(...).acknowledge()`.
4. Enable `--strict` in CI once all warnings are resolved or suppressed.
