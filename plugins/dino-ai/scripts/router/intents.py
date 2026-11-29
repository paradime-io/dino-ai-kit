"""Which prompts are data work, and which kit skill handles each kind.

Pure pattern matching: no network, no model call, a few milliseconds. The
prompt hook uses it to tell the host agent to go through Paradime. Hosts
without a prompt hook rely on the skill descriptions instead, so this table
and those descriptions should name the same intents.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Pattern, Tuple


@dataclass(frozen=True)
class Intent:
    skill: str
    summary: str
    patterns: Tuple[Pattern[str], ...]


def _compile(*patterns: str) -> Tuple[Pattern[str], ...]:
    return tuple(re.compile(pattern, re.IGNORECASE) for pattern in patterns)


WAREHOUSES = (
    r"snowflake|bigquery|big\s+query|databricks|redshift|trino|starburst|clickhouse|"
    r"duckdb|motherduck|sql\s+server|microsoft\s+fabric|synapse|athena|postgres(?:ql)?"
)

# Order matters: the first intent that matches names the skill. Specific
# intents come before the general ones they overlap with.
# A dashboard asked for as a file or a hosted app goes to data-visualization or
# react-data-app; any other dashboard is built inside Claude.
NOT_A_FILE = r"^(?![\s\S]*\b(html|static\s+site|file|pdf|self[- ]hosted|host\s+it)\b)"

INTENTS: Tuple[Intent, ...] = (
    Intent(
        "paradime-create-workspace",
        "creating or setting up a Paradime workspace",
        _compile(
            r"\b(create|new|add|set\s?up|onboard|provision|spin\s+up)\b.{0,40}\bparadime\s+workspaces?\b",
            r"\bparadime\b.{0,40}\b(create|new|add|onboard|provision)\b.{0,40}\bworkspaces?\b",
            r"\b(create|new|set\s?up|onboard|provision)\b.{0,40}\bworkspaces?\b.{0,40}\b(in|on|with|for)\s+paradime\b",
            r"\bonboard\b.{0,40}\bteam\b.{0,40}\bparadime\b",
            r"\bsetup\s+status\b.{0,40}\bworkspace\b|\bworkspace\b.{0,40}\bsetup\s+status\b",
        ),
    ),
    Intent(
        "dinoai-agents",
        "building, deploying or running a DinoAI agent",
        _compile(
            r"\bdino\s?ai\s+agents?\b",
            r"\bprogrammable\s+agents?\b",
            r"\.dinoai/agents\b",
            r"\b(build|create|deploy|make|write|trigger|run|schedule)\b.{0,40}\b(data\s+)?agents?\b.{0,40}\b(paradime|dino|dbt|pipeline|warehouse|data\s+quality)\b",
            r"\b(paradime|dino)\b.{0,40}\bagents?\b",
            r"\b(build|create|deploy|make|write|set\s?up)\b.{0,20}\b(an?\s+)?agents?\b.{0,80}\b(kpis?|metrics?|revenue|orders?|signups?|data|warehouse|tables?|models?|sql|quer(y|ies)|dbt|bolt)\b",
            # Analysis delivered to Slack, or on a recurring basis, is an agent's job.
            r"\b(analy[sz](e|is|es)|digest|report|summary|metrics?|kpis?|insights?|findings?|anomal(y|ies))\b.{0,80}\b(slack|#[a-z0-9][a-z0-9_-]*)\b",
            r"\bslack\b.{0,60}\b(analy[sz](e|is)|digest|report|summary|metrics?|kpis?|data\s+questions?)\b",
            r"\b(answer|field|handle)\b.{0,40}\bquestions?\b.{0,40}\b(in|on|from)\s+slack\b",
            r"\bevery\s+(day|morning|week|monday|tuesday|wednesday|thursday|friday|month|night)\b.{0,80}\b(report|digest|summary|analy[sz](e|is)|metrics?|kpis?)\b",
            r"\balert\b.{0,40}\b(when|if)\b.{0,40}\b(metric|kpi|revenue|number|signups?|orders?)\b",
        ),
    ),
    Intent(
        "dlt-ingestion-pipeline",
        "an ingestion pipeline that loads data into the warehouse",
        _compile(
            r"\bdlt(hub)?\b",
            r"\b(ingest(ion)?|extract\s+and\s+load)\b.{0,80}\b(pipeline|data|api|from|into)\b",
            r"\b(load|pull|sync|replicate|copy|land)\b.{0,40}\bfrom\b.{0,40}\b(api|rest\s+api|stripe|hubspot|salesforce|postgres(ql)?|mysql|google\s+sheets?|s3|gcs|notion|airtable|jira|asana|zendesk|shopify)\b.{0,60}\b(into|to)\b",
            r"\breplace\b.{0,30}\b(fivetran|airbyte|stitch)\b",
        ),
    ),
    Intent(
        "paradime-connect",
        "connecting this agent to Paradime",
        _compile(
            r"\b(connect|link|hook\s+up|log\s?in|sign\s+in|authenticate|configure|set\s?up|install)\b.{0,40}\bparadime\b(?!.{0,20}\bworkspaces?\b)",
            r"\bparadime\b.{0,30}\b(mcp|api\s+key|credentials?|login|connection|not\s+connected|401|unauthori[sz]ed)\b",
            r"\bPARADIME_(API_ENDPOINT|API_SECRET|WORKSPACE_UID)\b",
        ),
    ),
    Intent(
        "bolt-fix-pipeline",
        "a failed or broken data pipeline",
        _compile(
            r"\b(fix|debug|diagnose|repair|investigate|troubleshoot|retry|rerun|re-run)\b.{0,60}\b(bolt|pipeline|schedule[sd]?\s+run|dbt\s+(run|build|job)|data\s+job)\b",
            r"\b(bolt|pipeline|dbt\s+(run|build|job)|schedule)\b.{0,60}\b(fail(ed|ing|s|ure)?|broke(n)?|error(ed|s)?|red|crash(ed)?|timed?\s+out)\b",
            r"\bwhy\s+did\b.{0,60}\b(run|pipeline|schedule|job|model|test)\b.{0,30}\bfail",
        ),
    ),
    Intent(
        "bolt-create-pipeline",
        "creating or changing a Bolt pipeline",
        _compile(
            r"\b(create|add|set\s?up|build|make|new|define|configure|schedule)\b.{0,60}\b(bolt|pipeline|dbt\s+(schedule|job)|scheduled\s+(dbt|run)|cron\s+(for|to)\s+(run\s+)?dbt)\b",
            r"\bparadime_schedules\.ya?ml\b",
            r"\bschedule\b.{0,40}\bdbt\s+(run|build|test|seed|snapshot)\b",
            r"\brun\s+dbt\b.{0,40}\b(every|daily|hourly|nightly|weekly|on\s+merge|cron)\b",
        ),
    ),
    Intent(
        "bolt-pipeline-status",
        "the current state of data pipelines",
        _compile(
            r"\bbolt\b",
            r"\b(status|state|health|overview|summary)\b.{0,40}\b(of\s+)?(my\s+|our\s+|the\s+)?(data\s+)?(pipelines?|schedules?|dbt\s+(runs?|jobs?))\b",
            r"\b(pipelines?|schedules?|dbt\s+(runs?|jobs?))\b.{0,40}\b(status|state|health|running|succeed(ed)?|last\s+run|green)\b",
            r"\b(what|which)\b.{0,30}\b(pipelines?|schedules?|jobs?)\b.{0,30}\b(running|failed|ran|late|suspended)\b",
            r"\bdid\b.{0,40}\b(pipeline|schedule|dbt|nightly|job)\b.{0,30}\b(run|finish|succeed|complete)\b",
        ),
    ),
    Intent(
        "lineage-dependencies",
        "lineage and dependencies",
        _compile(
            r"\blineage\b",
            r"\b(upstream|downstream)\b",
            r"\b(impact|blast\s+radius)\b.{0,40}\b(of|if|when)\b.{0,60}\b(model|column|table|source|chang|drop|renam|remov)",
            r"\bwhat\s+(depends\s+on|breaks\s+if|uses|feeds|reads\s+from)\b",
            r"\bdepend(s|ents|enc(y|ies))\b.{0,40}\b(model|table|column|source|dashboard)\b",
        ),
    ),
    Intent(
        "streamlit-app",
        "a Streamlit app built from data",
        _compile(r"\bstreamlit\b"),
    ),
    Intent(
        "claude-dashboard",
        "a dashboard to build inside Claude as an artifact (where the host has no Claude artifacts, "
        "use `react-data-app` or `data-visualization` instead)",
        _compile(
            r"\breact\s+dashboards?\b",
            r"\bdashboards?\b.{0,60}\b(in|inside|within)\s+claude\b",
            r"\bartifacts?\b.{0,40}\b(dashboard|kpis?|metrics?|scorecard)\b",
            r"\b(dashboard|kpis?|metrics?|scorecard)\b.{0,40}\bartifacts?\b",
            NOT_A_FILE
            + r"[\s\S]*\b(dashboard|scorecard|kpi\s+(page|tracker|board)|metrics\s+(page|board))\b.{0,80}\b(data|sql|query|revenue|sales|orders?|customers?|users?|signups?|metrics?|kpis?|warehouse|table|model|by\s+(month|week|day|region|country|segment))\b",
            NOT_A_FILE
            + r"[\s\S]*\b(data|sql|query|revenue|sales|orders?|customers?|users?|signups?|metrics?|kpis?|table|model)\b.{0,80}\b(dashboard|scorecard)\b",
        ),
    ),
    Intent(
        "react-data-app",
        "a React app built from data",
        _compile(
            r"\breact\b.{0,60}\b(data|dashboard|chart|metric|analytics|report|warehouse|sql|table)\b",
            r"\b(data|dashboard|chart|metric|analytics|report)\b.{0,60}\b(react|next\.?js|vite|web\s+app|frontend)\b",
        ),
    ),
    Intent(
        "data-visualization",
        "a chart or dashboard from query results",
        _compile(
            r"\b(dashboard|chart|graph|plot|visuali[sz](e|ation)|histogram|heat\s?map|trend\s?line|kpi\s+tiles?)\b.{0,80}\b(data|sql|query|revenue|sales|orders?|customers?|users?|metric|warehouse|table|model|by\s+(month|week|day|region|country|segment))\b",
            r"\b(data|sql|query|revenue|sales|orders?|customers?|users?|metric|table|model)\b.{0,80}\b(dashboard|chart|graph|plot|visuali[sz](e|ation))\b",
        ),
    ),
    Intent(
        "warehouse-metadata",
        "warehouse metadata",
        _compile(
            r"\b(list|show|what|which|describe|explore|find|get)\b.{0,40}\b(databases?|schemas?|datasets?|tables?|views?|columns?)\b.{0,40}\b(in|of|on|from|do\s+(i|we)\s+have|are\s+(there|in))\b",
            r"\b(describe|schema\s+of|columns?\s+(in|of|on)|data\s+types?\s+(in|of))\b.{0,40}\b(table|view|model|[a-z_]+\.[a-z_]+)",
            r"\binformation_schema\b",
            r"\b(" + WAREHOUSES + r")\b.{0,60}\b(databases?|schemas?|datasets?|tables?|columns?|metadata|catalogs?|query\s+(history|performance|profile))\b",
            r"\b(databases?|schemas?|datasets?|tables?|columns?|metadata)\b.{0,60}\b(" + WAREHOUSES + r")\b",
            r"\bsources\.ya?ml\b.{0,40}\b(generate|create|from)\b|\b(generate|create)\b.{0,40}\bsources\.ya?ml\b",
        ),
    ),
    Intent(
        "discovery-metadata",
        "dbt project metadata",
        _compile(
            r"\b(discovery\s+api|data\s+catalog|paradime\s+catalog)\b",
            r"\b(test\s+coverage|source\s+freshness|data\s+freshness|stale\s+(data|sources?|tables?))\b",
            r"\b(which|what|list|show|find)\b.{0,40}\b(dbt\s+)?(models?|sources?|tests?|exposures?|macros?|metrics?|seeds?|snapshots?)\b.{0,40}\b(fail(ed|ing)?|exist|defined|untested|documented|undocumented|slow(est)?|own(s|ed|er)?|public|contract)",
            r"\bwho\s+owns\b.{0,40}\b(model|table|dataset|dashboard|source)\b",
            r"\bwhat\s+does\b.{0,60}\b(column|model|table|dataset|field)\b.{0,20}\bmean\b",
            r"\b(slowest|longest[- ]running)\b.{0,30}\b(dbt\s+)?models?\b",
        ),
    ),
    Intent(
        "sql-query",
        "a question answered by querying the warehouse",
        _compile(
            r"\b(run|execute|write|draft)\b.{0,30}\b(sql|query|select\s+statement)\b",
            r"\bselect\b[\s\S]{1,200}\bfrom\b\s+[a-z_\"`\[]",
            r"\bquery\b.{0,40}\b(the\s+)?(warehouse|database|table|model|data|" + WAREHOUSES + r")\b",
            r"\b(how\s+many|how\s+much|count\s+of|number\s+of|total|sum\s+of|average|avg|median|top\s+\d+|bottom\s+\d+)\b.{0,80}\b(orders?|customers?|users?|accounts?|revenue|sales|signups?|sessions?|events?|transactions?|invoices?|subscriptions?|rows?|records?)\b",
            r"\b(revenue|sales|orders?|signups?|churn|retention|mrr|arr|gmv|conversion)\b.{0,40}\b(by|per|over|last|this|in)\s+(day|week|month|quarter|year|region|country|segment|channel|product|\d{4})",
            r"\b(profile|sample|preview|peek\s+at|row\s+count\s+of|null\s+rate|distinct\s+values?)\b.{0,60}\b(table|model|column|dataset|[a-z_]+\.[a-z_]+)",
        ),
    ),
    Intent(
        "paradime-router",
        "work in Paradime",
        _compile(
            r"\bparadime\b",
            r"\bdino\s?ai\b",
            r"\b(" + WAREHOUSES + r")\b",
            r"\bdata\s+(warehouse|pipeline|model(l?ing)?|quality|mart|lake(house)?)s?\b",
            r"\bdbt\b.{0,60}\b(model|source|test|run|build|project|prod(uction)?|job|docs|metadata)\b",
            r"\b(analytics|metrics?|kpis?)\b.{0,40}\b(table|model|warehouse|query|sql)\b",
        ),
    ),
)

# Work that is about local code even when a data word appears in it.
LOCAL_PATTERNS = _compile(
    r"\bgit\s+(commit|push|pull|status|log|diff|rebase|merge|stash|checkout|branch)\b",
    r"\b(unit|integration|e2e)\s+tests?\b",
    r"\b(npm|pnpm|yarn|pip|poetry|uv|cargo|brew)\s+(install|add|run|update)\b",
    r"\b(lint|linter|eslint|prettier|ruff|mypy|typecheck|type\s+error)\b",
    r"\b(refactor|rename)\b.{0,40}\b(function|class|variable|component|module|file)\b",
    r"\b(read|open|edit|create|delete)\s+(the|this|a)\s+file\b",
    r"\breact\s+(component|hook|state|props)\b(?!.{0,80}\b(data|dashboard|chart|metric|warehouse)\b)",
)

# The user addressed a skill or command directly; routing would only add noise.
EXPLICIT_PATTERNS = _compile(
    r"^\s*[/$][a-z0-9-]+(:[a-z0-9-]+)?\b",
)

MIN_PROMPT_LENGTH = 8
# A hook that reads megabytes of pasted text would slow every prompt.
MAX_SCANNED_CHARS = 4000


def classify(prompt: str) -> Optional[Intent]:
    """Return the intent for a prompt, or None when it is not data work."""
    if not prompt or len(prompt.strip()) < MIN_PROMPT_LENGTH:
        return None
    text = prompt[:MAX_SCANNED_CHARS]
    if any(pattern.search(text) for pattern in EXPLICIT_PATTERNS):
        return None
    matched = next(
        (intent for intent in INTENTS if any(p.search(text) for p in intent.patterns)), None
    )
    if matched is None:
        return None
    # Naming Paradime or a pipeline outright beats a local-work phrase.
    strong = matched.skill.startswith(("bolt-", "dinoai-")) or re.search(r"\bparadime\b|\bdino\s?ai\b", text, re.I)
    if not strong and any(pattern.search(text) for pattern in LOCAL_PATTERNS):
        return None
    return matched


def skills() -> List[str]:
    return [intent.skill for intent in INTENTS]
