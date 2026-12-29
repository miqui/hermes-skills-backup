---
name: terraform-module-library
description: Build and test reusable modules for AWS, Azure, and GCP.
version: 2.0.0
author: Community, revised by Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [terraform, iac, modules, aws, azure, gcp, patterns]
    related_skills: [terraform-infrastructure, terraform-skill, ai-generated-iac-governance, cloud-architect]
---

# Terraform Module Library Skill

Covers how to structure, write, test and version a reusable Terraform module, with a working AWS VPC module as the example. The same structure applies to Azure and GCP, but this skill has no ready-made modules for them. Module code works with Terraform 1.6+ and OpenTofu 1.6+.

## When to Use

- Creating a shared module or cleaning up an existing one
- Adding tests, validation or versioning to a module
- Composing several modules into an environment

Don't use when a maintained registry module already fits. Check `terraform-aws-modules`, `Azure` (Azure Verified Modules) and `terraform-google-modules` first.

## Prerequisites

- `terraform` or `tofu`
- Cloud credentials for `plan` and `apply` only. `validate` and mocked tests need none.

## How to Run

Run through the `terminal` tool, inside the module directory:

```bash
terraform init -backend=false
terraform fmt -check -recursive
terraform validate
terraform test
```

## Quick Reference

```
module-name/
├── main.tf          # resources
├── variables.tf     # typed, described, validated inputs
├── outputs.tf       # what callers need
├── versions.tf      # required_version and required_providers
├── README.md
├── examples/complete/main.tf
└── tests/main.tftest.hcl
```

`references/aws-modules.md` lists what common AWS modules should include.

## Procedure

### 1. Write the module

**versions.tf:**
```hcl
terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 6.0, < 7.0"
    }
  }
}
```

**variables.tf:**
```hcl
variable "name" {
  description = "Name prefix for all resources"
  type        = string
}

variable "cidr_block" {
  description = "IPv4 CIDR block for the VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.cidr_block))
    error_message = "cidr_block must be a valid IPv4 CIDR, such as 10.0.0.0/16."
  }
}

variable "private_subnets" {
  description = "Private subnets, as a map of availability zone to CIDR block"
  type        = map(string)
  default     = {}
}

variable "create_internet_gateway" {
  description = "Attach an internet gateway to the VPC"
  type        = bool
  default     = false
}

variable "tags" {
  description = "Extra tags for all resources"
  type        = map(string)
  default     = {}
}
```

**main.tf:**
```hcl
resource "aws_vpc" "this" {
  cidr_block           = var.cidr_block
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = merge(var.tags, { Name = var.name })
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  availability_zone = each.key
  cidr_block        = each.value

  tags = merge(var.tags, {
    Name = "${var.name}-private-${each.key}"
    Tier = "private"
  })
}

resource "aws_internet_gateway" "this" {
  count = var.create_internet_gateway ? 1 : 0

  vpc_id = aws_vpc.this.id

  tags = merge(var.tags, { Name = "${var.name}-igw" })
}
```

**outputs.tf:**
```hcl
output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Private subnet IDs, by availability zone"
  value       = { for az, subnet in aws_subnet.private : az => subnet.id }
}
```

### 2. Test it

`mock_provider` (Terraform 1.7+, OpenTofu 1.8+) runs without credentials or cost.

**tests/main.tftest.hcl:**
```hcl
mock_provider "aws" {}

variables {
  name            = "test"
  cidr_block      = "10.0.0.0/16"
  private_subnets = { "us-west-2a" = "10.0.1.0/24" }
}

run "creates_subnets" {
  command = plan

  assert {
    condition     = aws_subnet.private["us-west-2a"].cidr_block == "10.0.1.0/24"
    error_message = "Subnet CIDR does not match the input."
  }
}

run "rejects_bad_cidr" {
  command = plan

  variables {
    cidr_block = "not-a-cidr"
  }

  expect_failures = [var.cidr_block]
}
```

Use Terratest, or `command = apply` without the mock, when you must check real infrastructure. Run those in a sandbox account: they create billable resources.

### 3. Use it

```hcl
module "vpc" {
  source = "git::https://github.com/my-org/terraform-modules.git//aws/vpc?ref=v1.2.0"

  name       = "production"
  cidr_block = "10.0.0.0/16"

  private_subnets = {
    "us-west-2a" = "10.0.1.0/24"
    "us-west-2b" = "10.0.2.0/24"
  }
}
```

Pass outputs from one module into the next, for example `subnet_ids = values(module.vpc.private_subnet_ids)`.

### 4. Release it

Tag each release with a semantic version. Renaming a resource, or changing `count` to `for_each`, makes Terraform destroy and recreate it. Add `moved` blocks and check the plan before releasing.

## Pitfalls

- **DynamoDB state locking is deprecated.** Set `use_lockfile = true` in the S3 backend (Terraform 1.10+), and turn on bucket versioning.
- **`count` over a list** shifts every later resource when an item is removed. Use `for_each` with stable keys.
- **Provider blocks belong in the root module**, not in shared modules. Set `default_tags` there.
- **Tag drift:** the same tag in `default_tags` and on a resource can produce a permanent diff.
- **`terraform force-unlock`** can corrupt state if another run is still active. Confirm with the user that none is.

## Verification

`terraform validate && terraform test` passes in the module directory, and `terraform plan` in `examples/complete` shows only the expected resources.
