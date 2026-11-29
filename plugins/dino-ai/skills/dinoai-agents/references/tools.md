# Tool ids for `tools.list`

Source: https://docs.paradime.io/products/dino-ai/programmable-agents/tools-reference. Use only ids from this page or from that one. Ids marked **writes** change something outside the session: name them to the user when you propose the allow-list.

## Rules that decide what an agent gets

- No `tools` block means every tool. An `allowlist` gives only the listed ids; a `denylist` gives everything except them.
- Nine core tools are always available, whatever the block says: `read_file`, `search_files_and_directories`, `ripgrep_search`, `enter_plan_mode`, `exit_plan_mode`, `load_skill_instructions`, `run_subagent`, `search_paradime_docs`, `get_paradime_doc_page`. Listing them is harmless and the docs' own examples do.
- Explicit-allowlist-only tools are never available unless an `allowlist` names them: `trigger_bolt_schedule_run`, `trigger_bolt_schedule_run_with_overrides`, `retry_bolt_run`, `retry_latest_bolt_schedule_run`, `find_slack_thread`, `attach_session_to_slack_thread`. They are never available to sub-agents started with `run_subagent`.
- `write_file` brings `edit_file` with it, and denying `write_file` removes both. An edit is refused unless the agent read the current file in that run.
- `run_sql_query` brings `get_sql_query_result` and `cancel_sql_query` (Snowflake only).
- `run_terminal_command` brings the four GitLab merge request tools on a workspace whose project uses the GitLab connection, and denying it removes them.
- Sub-agents started with `run_subagent` inherit the parent's tool gating. They get file and warehouse tools only: no terminal, git or SQL.
- An allowlist refuses MCP server tools it does not name. See [external-mcp-servers.md](external-mcp-servers.md).
- Tools for an integration (Jira, Linear, Slack, a warehouse) work only when the workspace has that integration connected.
- GitHub pull request tools and DuckDB tools are Copilot-only and are not agent tools. An agent works with GitHub pull requests through `run_terminal_command` (`gh`), within its `git_writes`.

## Tools that write

| Id | What it changes |
| - | - |
| `write_file`, `edit_file` | Files in the session's checkout of the repository |
| `run_terminal_command` | Runs one command without a shell: dbt, git, gh, glab or az. This is how an agent commits, pushes, opens pull requests and runs dbt against the warehouse. What `gh` and `glab` may do on a pull or merge request follows `git_writes` |
| `run_sql_query` | Executes SQL on the connected warehouse with the Agent environment's connection. The docs do not say it is read-only: what it can change is what that connection's warehouse role allows |
| `cancel_sql_query` | Stops a Snowflake query the session started |
| `open_gitlab_merge_request`, `comment_on_gitlab_merge_request`, `update_gitlab_merge_request`, `commit_through_gitlab_api` | GitLab merge requests and the session's `paradime/<session id>` branch |
| `post_slack_message`, `upload_file_to_slack`, `attach_session_to_slack_thread` | Slack |
| `trigger_bolt_schedule_run`, `trigger_bolt_schedule_run_with_overrides`, `retry_bolt_run`, `retry_latest_bolt_schedule_run` | Start Bolt runs. Overriding commands or branch needs the `_with_overrides` id: an agent that allowlists only `trigger_bolt_schedule_run` and passes commands is refused |
| `create_jira_issue`, `update_jira_issue`, `add_jira_comment`, `add_jira_watchers`, `link_jira_issues`, `attach_slack_file_to_jira_issue` | Jira |
| `create_linear_issue`, `update_linear_issue`, `add_linear_comment` | Linear |
| `create_hubspot_object`, `update_hubspot_object`, `add_hubspot_note` | HubSpot |
| `create_confluence_page`, `update_confluence_page`, `create_confluence_footer_comment`, `create_confluence_inline_comment` | Confluence |
| `invoke_agent` | Starts another agent session, which spends credits and has its own tools |
| `clone_additional_repo` | Clones another repository into the session |

## Read tools by area

**Repository**: `read_file` (up to 2,000 lines per call, `offset` and `limit` to page), `search_files_and_directories`, `ripgrep_search`, `list_accessible_repos`.

**Web and docs**: `execute_web_search`, `extract_url_content`, `search_paradime_docs`, `get_paradime_doc_page`.

**Warehouse SQL**: `run_sql_query`, `get_sql_query_result`. On Snowflake `run_sql_query` waits up to 60 seconds, then returns a `query_id` while the query keeps running; Snowflake stops it after 15 minutes. On other warehouses a query must finish within the 5-minute tool limit.

**Warehouse metadata** (pick the ids for the workspace's warehouse):

| Warehouse | Ids |
| - | - |
| Snowflake | `list_all_snowflake_databases`, `list_all_schemas_in_snowflake_database`, `list_all_tables_in_snowflake_schema`, `list_all_columns_in_snowflake_table`, `get_snowflake_query_performance_stats` |
| BigQuery | `list_all_bigquery_projects_and_datasets`, `list_all_tables_in_bigquery_dataset`, `list_all_columns_in_bigquery_table`, `get_bigquery_query_performance_stats` |
| Redshift | `list_all_redshift_databases`, `list_all_schemas_in_redshift_database`, `list_all_tables_in_redshift_schema`, `list_all_columns_in_redshift_table` |
| Trino | `list_all_trino_databases`, `list_all_schemas_in_trino_database`, `list_all_tables_in_trino_schema`, `list_all_columns_in_trino_table` |
| Databricks | `list_all_databricks_databases`, `list_all_schemas_in_databricks_database`, `list_all_tables_in_databricks_schema`, `list_all_columns_in_databricks_table` |
| SQL Server | `list_all_sqlserver_databases`, `list_all_schemas_in_sqlserver_database`, `list_all_tables_in_sqlserver_schema`, `list_all_columns_in_sqlserver_table` |
| ClickHouse | `list_all_clickhouse_databases`, `list_all_tables_in_clickhouse_database`, `list_all_columns_in_clickhouse_table` |
| Microsoft Fabric | `list_all_fabric_databases`, `list_all_schemas_in_fabric_database`, `list_all_tables_in_fabric_schema`, `list_all_columns_in_fabric_table` |
| MongoDB | `list_mongodb_databases`, `list_mongodb_collections`, `mongodb_collection_schema`, `mongodb_find`, `mongodb_count`, `mongodb_aggregate`, `mongodb_collection_indexes`, `mongodb_db_stats` |

**dbt Discovery** (read-only metadata from Bolt runs' dbt artifacts): `get_all_models`, `get_mart_models`, `get_all_sources`, `get_all_macros`, `get_exposures`, `get_lineage` (model grain), `get_model_health`, `get_model_performance`, `get_node_details`.

**Catalog and lineage**: `search_catalog` (`query`, `limit` default 5, max 25), `get_column_level_lineage` (`upstream_depth`, `downstream_depth`).

**Bolt**: `list_bolt_schedules`, `get_bolt_run_logs`.

**Integrations**: `get_jira_issue`, `list_jira_issues`, `export_jira_issues_to_csv`; `search_hubspot_objects`, `get_hubspot_object`, `list_hubspot_properties`, `list_hubspot_owners`, `get_hubspot_associations`; `get_linear_issue`, `list_linear_issues`; `get_confluence_page`; `search_notion`, `fetch_notion_page`, `get_notion_page_comments`; `search_google_drive_files`; `read_google_doc`; `read_google_sheet`; `find_slack_thread`.

**Orchestration**: `run_subagent`, `notify_parent_session`, `check_delegated_agents`, `load_skill_instructions`.

**Task list and plan mode**: `todo_write`, `todo_read`, `enter_plan_mode`, `exit_plan_mode`.

## Starting sets

| Agent kind | Allow-list |
| - | - |
| Reads the repository only | `read_file`, `search_files_and_directories`, `ripgrep_search` |
| Answers data questions | the above, `run_sql_query`, the `list_all_*` ids for the warehouse |
| Understands the dbt project | the above, `get_lineage`, `get_node_details`, `get_model_health`, `get_exposures` |
| Diagnoses Bolt failures | repository set, `list_bolt_schedules`, `get_bolt_run_logs`, `get_model_health` |
| Reviews pull requests | repository set, `run_terminal_command`, `get_lineage`, `get_exposures`, `run_sql_query`, with `git_writes` comment and edit off |
| Opens fix pull requests | reviewer set plus `write_file` |
| Reports to Slack | add `post_slack_message` and a `slack.channel` |
