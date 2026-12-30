---
name: gcp-cloud-sql-basics
description: "Try out Cloud SQL, plus SQL Server, restores, DR and MCP."
version: 1.0.1
author: Google, adapted by Hermes Agent
license: Apache-2.0
metadata:
  upstream_version: "1.1.2"
  hermes:
    tags: [gcp, cloud-sql, postgres, mysql, sql-server, backups, disaster-recovery, read-pools, mcp, gcloud, iac]
    related_skills: [gcp-cloud-sql, gcp-iam-auth, gcp-networking, gcp-storage-secrets-bigquery]
  source:
    upstream_repo: https://github.com/google/skills
    upstream_commit: a1997c6750fd9130f05c22ec68b7e0afff743cf4
    upstream_skill_path: skills/cloud/cloud-sql-basics
    upstream_license: Apache-2.0
    vendored_snapshot: true
---

# Cloud SQL Basics

> **Hermes notes** (added here; the rest of this file is upstream text)
>
> - **When to use:** trying out Cloud SQL, and topics that `gcp-cloud-sql` leaves out: SQL Server, editions, read pools, language connectors, restores, disaster recovery and the Cloud SQL MCP server. To build or review a production Postgres or MySQL instance, use `gcp-cloud-sql`.
> - **Ask before any command that can lose data or drop connections:** `backups restore`, `instances restart`, `failover`, `switchover`, `promote-replica` and `patch`. Name the instance, say what will happen, and wait for a yes. Upstream adds `--quiet`, which skips gcloud's own warning. Removing it is not enough, because without a terminal gcloud continues anyway.
> - **A restore replaces everything on the target instance**, including its point-in-time recovery logs, and the target's replicas must be deleted first. Prefer restoring to a separate instance, or `gcloud sql instances clone --point-in-time`, and check the data there.
> - **The create examples are for testing only.** Each primary instance gets a public IP and no server-side deletion protection. All except the one in `cli-usage.md` also accept unencrypted connections. An instance costs money until it is deleted, so ask before creating one. Then:
>   - With `gcloud`, add `--ssl-mode=ENCRYPTED_ONLY --deletion-protection`. For private IP only, also add `--network=projects/PROJECT_ID/global/networks/NETWORK --no-assign-ip`; the network needs private services access first (see `gcp-cloud-sql`).
>   - In Terraform, `deletion_protection` only stops Terraform. Also set `deletion_protection_enabled = true` inside `settings`.
> - **Keep passwords off the command line**, where they end up in shell history and the process list. Have the user run this in their own terminal, and let `psql` ask for the password. `gcloud sql users create` has no such option, so prefer an IAM database user.
>
>   ```bash
>   gcloud sql users set-password postgres --instance=INSTANCE_NAME --prompt-for-password
>   ```
>
> - **Correction to `dr-backups.md`, point-in-time recovery:** for MySQL the flag is `--enable-bin-log`, not `--enable-point-in-time-recovery` (in Terraform, `binary_log_enabled = true`). On any engine, turning it on [restarts an existing instance](https://docs.cloud.google.com/sql/docs/mysql/backup-recovery/configure-pitr).
> - **Correction to `dr-backups.md`, regional outage:** upstream describes replica failover but leaves out its command. Without `--failover`, the replica becomes a separate instance and replication ends. Failover [can lose recent data](https://docs.cloud.google.com/sql/docs/postgres/use-advanced-disaster-recovery); `switchover` does not, but the primary must be online. Both need Enterprise Plus and a DR replica set up beforehand. For SQL Server, that is a [cascadable replica](https://docs.cloud.google.com/sql/docs/sqlserver/use-advanced-disaster-recovery), not the flag below.
>
>   ```bash
>   # Beforehand, on MySQL or PostgreSQL:
>   gcloud sql instances patch PRIMARY_NAME --failover-dr-replica-name=DR_REPLICA_NAME
>   # When the primary region is down:
>   gcloud sql instances promote-replica DR_REPLICA_NAME --failover
>   ```
>
> - **SQL Server disaster recovery:** logins created after a replica are [not copied to it](https://docs.cloud.google.com/sql/docs/sqlserver/export-logins), so apps that use them can't connect after a switchover or failover. Follow that page to re-create new logins on the replica regularly, not only in an emergency. Its `--database-flags` step replaces every flag already set, so include the current ones. The exported script contains password hashes, so do not show or commit it.
> - **Correction to `dr-backups.md`, on-demand backups:** they do not always stay until someone deletes them. Unless retained backups are turned on, they are [lost when the instance is deleted](https://docs.cloud.google.com/sql/docs/mysql/backup-recovery/manage-standard-backups). Enhanced on-demand backups also expire under their retention rule. Before deleting an instance, turn on retained backups or take a final backup.
>
>   ```bash
>   gcloud sql instances patch INSTANCE_NAME --retain-backups-on-delete
>   ```
>
> - **Corrections to `iam-security.md`:** `TRUSTED_CLIENT_CERTIFICATE_REQUIRED` [does not apply to SQL Server](https://docs.cloud.google.com/sql/docs/sqlserver/admin-api/rest/v1/instances#DatabaseInstance.SslMode), so use `ENCRYPTED_ONLY` there. `roles/cloudsql.admin` [has no `setIamPolicy` permission](https://docs.cloud.google.com/iam/docs/roles-permissions/cloudsql); in an access review, look for `resourcemanager.projects.setIamPolicy` instead.
> - **MCP server:** connect to the read-only endpoint, `https://sqladmin.googleapis.com/mcp/readonly`, unless the user needs changes. The full endpoint can run any SQL, restore backups and change users, so ask before each of those.
> - **Usage attribution is optional.** The tag tells Google which skill ran a command. Leave it out if the user prefers. It keeps the upstream name, `cloud-sql-basics`.
> - **UNVERIFIED:** no command, SQL or Terraform here was run against a live project. The `gcloud` commands and flags were checked against the help text of gcloud 589.0.0, and the corrections against Google's docs.

Cloud SQL is a fully managed relational database service for MySQL, PostgreSQL,
and SQL Server. It automates time-consuming tasks like patches, updates,
backups, and replicas, while providing high performance and availability for
your applications.

## Attribution

**MUST READ**: Before executing any `gcloud`, REST API, or MCP command, you
MUST read [Usage Attribution](references/attribution.md). For commands executed
directly in the terminal (never in generated scripts, Terraform, or user code),
prefix `gcloud` with
`CLOUDSDK_METRICS_REQUEST_ATTRIBUTION="agent-skills/1.0 (skill:cloud-sql-basics)"`
and append `agent-skills/1.0 (skill:cloud-sql-basics)` to `User-Agent` headers.

## Prerequisites

Ensure you have the necessary IAM permissions to create and manage Cloud SQL
instances. The **Cloud SQL Admin** (`roles/cloudsql.admin`) role provides full
access to Cloud SQL resources.

## Quick Start (PostgreSQL)

1.  **Enable the API:**
    
    ```bash
    gcloud services enable sqladmin.googleapis.com --quiet
    ```

2.  **Create an Instance:**
    
    ```bash
    gcloud sql instances create INSTANCE_NAME \
      --database-version=POSTGRES_18 \
      --edition=ENTERPRISE \
      --cpu=2 \
      --memory=7680MiB \
      --region=REGION \
      --quiet
    ```

3.  **Set a password for the default user:**

    Because this is a Cloud SQL for PostgreSQL instance, the default admin user
    is `postgres`:
    
    ```bash
    gcloud sql users set-password postgres \
      --instance=INSTANCE_NAME --password=PASSWORD \
      --quiet
    ```

4.  **Create a database:**
    
    ```bash
    gcloud sql databases create DATABASE_NAME \
      --instance=INSTANCE_NAME \
      --quiet
    ```

5.  **Get the instance connection name:**

    You need the instance connection name (which is formatted as
    `PROJECT_ID:REGION:INSTANCE_NAME`) to connect using the Cloud SQL Auth
    Proxy. Retrieve it with the following command:
    
    ```bash
    gcloud sql instances describe INSTANCE_NAME \
      --format="value(connectionName)" \
      --quiet
    ```

6.  **Connect to the instance:**

    The Cloud SQL Auth Proxy must be running to be able to connect to the
    instance. In a separate terminal, start the proxy using the connection name:
    
    ```bash
    ./cloud-sql-proxy INSTANCE_CONNECTION_NAME
    ```

    With the proxy running, connect using `psql` in another terminal:
    
    ```bash
    psql "host=127.0.0.1 port=5432 user=postgres dbname=DATABASE_NAME password=PASSWORD sslmode=disable"
    ```

## Reference Directory

-   [Core Concepts](references/core-concepts.md): Cloud SQL editions (Enterprise
    & Enterprise Plus), instance architecture, read pools, high availability (HA),
    and supported database engines.

-   [CLI Usage](references/cli-usage.md): Essential `gcloud sql` commands for
    instance, database, and user management.

-   [Client Libraries & Connectors](references/client-library-usage.md):
    Connecting to Cloud SQL using Python, Java, Node.js, and Go.

-   [MCP Usage](references/mcp-usage.md): Using the Cloud SQL remote MCP
    server and Gemini CLI extension.

-   [Infrastructure as Code](references/iac-usage.md): Terraform
    configuration for instances, databases, and users.

-   [IAM & Security](references/iam-security.md): Predefined roles, SSL/TLS
    certificates, and Auth Proxy configuration.

-   [Disaster Recovery & Backups](references/dr-backups.md): Backup types,
    Point-in-Time Recovery (PITR), replicas, read pools comparison, and Enterprise Plus Advanced DR.

*If you need product information not found in these references, use the
    Developer Knowledge MCP server `search_documents` tool.*
