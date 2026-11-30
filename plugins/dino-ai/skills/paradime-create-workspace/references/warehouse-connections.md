# Warehouse connections for a new workspace

Sources: the Administration API pages "Warehouse connections" and "Conventions" (secrets), the Python SDK page "Connections" (adapter inputs), the Admin CLI page (`paradime admin connections`), and the guide "Onboard a workspace with the API".

These are Paradime's own connections to the warehouse: the ones Bolt, DinoAI agents and the Code IDE use. Setting them up is the one step of a new workspace that needs a warehouse secret (a password, private key, token or service account file). The agent never sees that secret: it does not ask for it, read it from a file, write it, or put it in a command it runs.

## Scopes

| `scope` | Used by | `environmentSlug` | Needs a secret |
| - | - | - | - |
| `DEVELOPMENT_SHARED` | The Code IDE: only what every developer shares, such as the Snowflake account or the BigQuery location | leave it out | No. Each developer enters their own credentials when they first open the Code IDE |
| `SCHEDULER` | Bolt runs of one Bolt environment | required: a slug from `ListEnvironments.graphql` | Yes, a service user's |
| `AGENT` | DinoAI agent runs of one agent environment | required | Yes, a service user's |
| `COST` | Radar cost tracking (BigQuery, Firebolt, Redshift, Snowflake) | leave it out | Yes |

`SCHEDULER` and `AGENT` need `name`, `targetName` (the dbt target name) and `threads`. `DEVELOPMENT_SHARED` needs `name` and `targetName`, and refuses `threads` and every per-user field.

## Adapter fields

Set exactly one adapter block. The names below are the Python SDK's, which the CLI `--config` file accepts as written (it also takes camel case, and `schema` for `schema_name`). GraphQL uses camel case, as in the Snowflake example the docs give (`useKeyPairAuth`, `privateKey`, `schema`); for another adapter, check its input type on the `createWarehouseConnection` reference page before sending it through GraphQL.

| Adapter block | Settings | Secrets (write-only) |
| - | - | - |
| `snowflake` | `account`, `role`, `database`, `warehouse`, `schema_name`, `username`, `use_key_pair_auth`, `use_sso`, `client_id` | `password`, `private_key`, `private_key_passphrase`, `client_secret`, `profile` |
| `bigquery` | `connection_type` (`OAUTH` or `SERVICE_ACCOUNT`), `location`, `dataset_name`, `execution_project`, `project_id`, `client_id`, `cost_gcs_bucket_name`, `cost_project_ids` | `service_account_json`, `client_secret`, `profile` |
| `databricks` | `host`, `http_path`, `catalog`, `schema_name` | `token`, `profile` |
| `redshift` | `host_name`, `port` (as text: `'5439'`), `database`, `schema_name`, `username` | `password`, `profile` |
| `duckdb` | `connection_type` (`MOTHERDUCK` or `DUCKDB`), `schema_name` | `profile` |
| `firebolt` | `host_name`, `account_name`, `database`, `engine_name`, `schema_name`, `username` | `password`, `profile` |
| `profile_connection` | `warehouse_type` (`TRINO`, `SQL_SERVER`, `CLICKHOUSE` or `FABRIC`), `schema_name` | `profile` (a dbt profile) |

The API names which fields a connection needs: a missing one fails with `VALIDATION_FAILED` and `extensions.field` names it. A Snowflake `SCHEDULER` or `AGENT` connection cannot use SSO.

`DEVELOPMENT_SHARED` refuses these per-user fields:

| Adapter | Per-user fields |
| - | - |
| Snowflake | `role`, `database`, `warehouse`, `schema_name`, `username`, `password`, `private_key`, `private_key_passphrase`, `profile` |
| BigQuery | `dataset_name`, `profile` |
| Databricks | `schema_name`, `token`, `profile` |
| Redshift | `database`, `schema_name`, `username`, `password`, `profile` |
| DuckDB | `schema_name`, `profile` |
| Firebolt | `account_name`, `database`, `engine_name`, `schema_name`, `username`, `password`, `profile` |
| Profile | `schema_name` |

## Three ways to get the secret to Paradime

Pick with the user, in this order.

**1. A secret-manager reference.** Every secret input also takes a reference to a secret in AWS Secrets Manager, Azure Key Vault or GCP Secret Manager in place of the value, for example `"privateKey": "arn:aws:secretsmanager:us-east-1:123456789012:secret:paradime/bolt-key-AbCdEf"`. The account must have that secret manager set up in Paradime first (Integrations, **External secret managers admin**). A reference is not a secret, so the agent can write the whole input and run `CreateWarehouseConnection.graphql` itself, after the user approves it.

**2. The user runs the Paradime CLI in their own terminal.** The CLI reads secrets only from a `--config` file or standard input, never from an option. The agent writes a config file with every setting and no secret, and the exact command; the user adds the secret to the file and runs the command. The agent does not open the file after the user has edited it.

```yaml
# snowflake-prod.yml, written by the agent. The user adds the privateKey block.
snowflake:
  account: acme-xy12345
  role: TRANSFORMER
  database: ANALYTICS
  warehouse: TRANSFORMING
  schema: DBT_PROD
  username: PARADIME_BOLT
  useKeyPairAuth: true
  # privateKey: |
  #   (the user pastes the PEM private key here, indented under privateKey)
```

```bash
paradime admin connections create --workspace <workspace uid> --scope scheduler \
  --environment <bolt environment slug> --config snowflake-prod.yml \
  --name "Snowflake production" --target prod --threads 8
```

The CLI needs `pip install --upgrade paradime-io` and the same `PARADIME_API_ENDPOINT` and `PARADIME_API_SECRET` as the kit. Paradime tests the connection before saving; `CONNECTION_TEST_FAILED` means nothing was saved and the message gives the warehouse's reason. Tell the user to delete the file afterwards (it holds the secret) and not to commit it. In Claude Code the user can run the command with a leading `!`, so its output (which shows no secret) lands in the conversation.

**3. The Paradime app.** **Settings → Connections**, pick the environment, choose the warehouse and enter the credentials. This is also the route on plans without the Enterprise Administration API.

After any route, list the connections (`ListWarehouseConnections.graphql`) and read the setup status to confirm the environment now has one. Reads never return a secret, only `has…` fields such as `hasPrivateKey`.

## Before the first connection

- **Network access.** Paradime connects from a fixed IP address per data region. If the warehouse has an IP allow list or firewall, the user's warehouse admin allows the address for the company's region (eu-central-1 `18.198.76.50`, eu-west-1 `3.248.153.24`, eu-west-2 `3.8.231.109`, us-east-1 `52.4.225.182`, per the docs at the time of writing; the region is under the Workspace settings).
- **Service users.** Bolt and DinoAI agents run as service users the warehouse admin creates, with a role that can do only what those runs should do. Give agents a narrower role than Bolt where possible: an agent environment can point at a read-mostly role.
