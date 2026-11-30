import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths
import context
import intents
import prompt_filter
import session_start

ROUTED = {
    "show me revenue by month for 2026": "sql-query",
    "how many customers signed up last week?": "sql-query",
    "select count(*) from analytics.orders": "sql-query",
    "why did the nightly pipeline fail?": "bolt-fix-pipeline",
    "retry the failed bolt run": "bolt-fix-pipeline",
    "create a bolt schedule that runs dbt build every hour": "bolt-create-pipeline",
    "what's the status of our data pipelines": "bolt-pipeline-status",
    "use paradime to list my bolt schedules": "bolt-pipeline-status",
    "what is downstream of stg_orders": "lineage-dependencies",
    "list the tables in the analytics schema in snowflake": "warehouse-metadata",
    "which dbt models failed last night": "discovery-metadata",
    "who owns the model fct_orders": "discovery-metadata",
    "build a streamlit app for churn": "streamlit-app",
    "build a dashboard of sales by region": "claude-dashboard",
    "build a react dashboard for these metrics": "claude-dashboard",
    "make a dashboard artifact of weekly signups": "claude-dashboard",
    "build an html dashboard file of sales by region": "data-visualization",
    "chart revenue by month": "data-visualization",
    "build a react app for our sales data": "react-data-app",
    "create a dinoai agent that checks data quality": "dinoai-agents",
    "build an agent that checks our kpis every monday and posts what changed to slack": "dinoai-agents",
    "create a paradime workspace for the marketing team": "paradime-create-workspace",
    "what is left in the workspace setup status": "paradime-create-workspace",
    "connect claude to paradime": "paradime-connect",
    "every monday, analyse last week's revenue and post the findings in #exec-metrics": "dinoai-agents",
    "have an agent analyse churn and drop it in slack": "dinoai-agents",
    "answer data questions in slack": "dinoai-agents",
    "alert us when signups look off": "dinoai-agents",
    "build a dlt pipeline from stripe": "dlt-ingestion-pipeline",
    "load data from hubspot into snowflake every morning": "dlt-ingestion-pipeline",
    "ingest our postgres orders table into bigquery": "dlt-ingestion-pipeline",
    "replace our fivetran connector for zendesk": "dlt-ingestion-pipeline",
    "run dbt build every night": "bolt-create-pipeline",
    "missing PARADIME_API_ENDPOINT": "paradime-connect",
    "what can paradime do for me": "paradime-router",
}

NOT_ROUTED = [
    "fix the bug in auth.py",
    "write a unit test for the parser",
    "git commit this",
    "refactor this function",
    "add a react component for the login button",
    "set up a new workspace in vscode",
    "build an agent that writes my emails",
    "post this in #general",
    "rename the function get_orders in utils.py",
    "update the README",
    "explain this stack trace",
    "/paradime:sql-query select 1",
    "$sql-query select 1",
    "hello",
    "",
]


class IntentTests(unittest.TestCase):
    def test_data_prompts_reach_the_right_skill(self):
        for prompt, skill in ROUTED.items():
            with self.subTest(prompt=prompt):
                intent = intents.classify(prompt)
                self.assertIsNotNone(intent)
                self.assertEqual(intent.skill, skill)

    def test_local_work_is_left_alone(self):
        for prompt in NOT_ROUTED:
            with self.subTest(prompt=prompt):
                self.assertIsNone(intents.classify(prompt))

    def test_every_routed_skill_exists(self):
        for skill in intents.skills():
            self.assertTrue((_paths.SKILLS / skill / "SKILL.md").is_file(), skill)

    def test_huge_prompt_is_cheap(self):
        self.assertIsNone(intents.classify("lorem ipsum " * 200000))


class HookOutputTests(unittest.TestCase):
    def test_prompt_hook_shape(self):
        output = json.loads(prompt_filter.respond({"prompt": "why did the bolt run fail"}))
        hook = output["hookSpecificOutput"]
        self.assertEqual(hook["hookEventName"], "UserPromptSubmit")
        self.assertIn("paradime:bolt-fix-pipeline", hook["additionalContext"])
        self.assertIn(str(_paths.PLUGIN), hook["additionalContext"])

    def test_prompt_shapes(self):
        for payload in (
            {"message": "why did the bolt run fail"},
            {"prompt": {"content": "why did the bolt run fail"}},
            {"prompt": [{"type": "text", "text": "why did the bolt run fail"}]},
        ):
            self.assertIn("bolt-fix-pipeline", prompt_filter.respond(payload))

    def test_unrelated_and_malformed_input_adds_nothing(self):
        for payload in ({"prompt": "fix the bug in auth.py"}, {}, [], None, "text", {"prompt": 5}):
            self.assertEqual(prompt_filter.respond(payload), "{}")

    def test_routing_can_be_turned_off(self):
        with mock.patch.dict(os.environ, {"DINO_AI_ROUTING": "off"}):
            self.assertEqual(prompt_filter.respond({"prompt": "why did the bolt run fail"}), "{}")
            self.assertEqual(session_start.respond(), "{}")

    def test_session_hook_shapes(self):
        claude = json.loads(session_start.respond("claude"))
        self.assertEqual(claude["hookSpecificOutput"]["hookEventName"], "SessionStart")
        cursor = json.loads(session_start.respond("cursor"))
        self.assertIn("DinoAI Kit root", cursor["additional_context"])

    def test_session_context_reports_the_bundled_mcp_url(self):
        home = Path(tempfile.mkdtemp())
        set_url = context.session_context(env={"CLAUDE_PLUGIN_OPTION_MCP_URL": "https://mcp-x.paradime.io/company/c/mcp"}, home=home)
        self.assertIn("URL set", set_url)
        self.assertNotIn("company/c", set_url)
        self.assertIn("no URL set", context.session_context(env={"CLAUDE_PLUGIN_OPTION_MCP_URL": ""}, home=home))
        self.assertNotIn("Bundled Paradime MCP", context.session_context(env={}, home=home))

    def test_session_context_never_contains_the_key(self):
        home = Path(tempfile.mkdtemp())
        env = {"PARADIME_API_ENDPOINT": "https://api.paradime.io/x", "PARADIME_API_SECRET": "prdm_cmp_topsecret", "PARADIME_WORKSPACE_UID": "w"}
        text = context.session_context(env=env, home=home)
        self.assertIn("configured (account key", text)
        self.assertNotIn("topsecret", text)
        self.assertIn("not configured", context.session_context(env={}, home=home))


def find_bash():
    """The bash hosts run hooks with. On Windows that is Git Bash, not WSL's bash.exe in System32."""
    if os.name != "nt":
        return shutil.which("bash")
    git = shutil.which("git")
    candidates = [Path(git).resolve().parents[1] / "bin" / "bash.exe"] if git else []
    candidates += [Path(os.environ.get(name, "")) / "Git" / "bin" / "bash.exe" for name in ("ProgramFiles", "ProgramW6432")]
    return next((str(path) for path in candidates if path.is_file()), None)


class HookProcessTests(unittest.TestCase):
    """Run the hooks the way a host does: through run_python.sh, JSON on stdin."""

    def run_hook(self, script, stdin, *args):
        bash = find_bash()
        if not bash:
            self.skipTest("Git Bash not found")
        command = [bash, str(_paths.SCRIPTS / "run_python.sh"), str(_paths.SCRIPTS / "router" / script), *args]
        return subprocess.run(command, input=stdin, capture_output=True, text=True, timeout=30)

    def test_prompt_hook(self):
        result = self.run_hook("prompt_filter.py", json.dumps({"prompt": "what is downstream of stg_orders"}))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("lineage-dependencies", json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"])

    def test_prompt_hook_survives_garbage(self):
        result = self.run_hook("prompt_filter.py", "not json")
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "{}"))

    def test_session_hook(self):
        result = self.run_hook("session_start.py", "{}", "cursor")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("additional_context", json.loads(result.stdout))


if __name__ == "__main__":
    unittest.main()
