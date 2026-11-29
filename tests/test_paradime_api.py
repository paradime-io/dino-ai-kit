import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401
import paradime_api

ENDPOINT = "https://api.paradime.io/api/v1/abc/graphql"


def empty_home():
    return Path(tempfile.mkdtemp())


class FakeResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode()

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class CredentialTests(unittest.TestCase):
    def test_account_key_from_environment(self):
        env = {
            "PARADIME_API_ENDPOINT": ENDPOINT,
            "PARADIME_API_SECRET": "prdm_cmp_x",
            "PARADIME_WORKSPACE_UID": "ws1",
        }
        credentials = paradime_api.load_credentials(env=env, home=empty_home())
        headers = credentials.headers()
        self.assertEqual(credentials.key_type, "account")
        self.assertEqual(headers["Authorization"], "Bearer prdm_cmp_x")
        self.assertEqual(headers["X-Paradime-Workspace"], "ws1")
        self.assertNotIn("X-API-KEY", headers)

    def test_workspace_override_per_request(self):
        env = {"PARADIME_API_ENDPOINT": ENDPOINT, "PARADIME_API_SECRET": "prdm_cmp_x", "PARADIME_WORKSPACE_UID": "ws1"}
        credentials = paradime_api.load_credentials(env=env, home=empty_home())
        self.assertEqual(credentials.headers("ws2")["X-Paradime-Workspace"], "ws2")

    def test_legacy_key_uses_key_and_secret_headers(self):
        env = {"PARADIME_API_ENDPOINT": ENDPOINT, "PARADIME_API_SECRET": "s", "PARADIME_API_KEY": "k"}
        headers = paradime_api.load_credentials(env=env, home=empty_home()).headers()
        self.assertEqual((headers["X-API-KEY"], headers["X-API-SECRET"]), ("k", "s"))
        self.assertNotIn("Authorization", headers)

    def test_legacy_secret_without_key_is_rejected(self):
        env = {"PARADIME_API_ENDPOINT": ENDPOINT, "PARADIME_API_SECRET": "s"}
        with self.assertRaises(paradime_api.CredentialsError):
            paradime_api.load_credentials(env=env, home=empty_home())

    def test_missing_credentials(self):
        with self.assertRaises(paradime_api.CredentialsError) as raised:
            paradime_api.load_credentials(env={}, home=empty_home())
        self.assertIn("PARADIME_API_ENDPOINT", str(raised.exception))

    def test_credentials_file_written_by_paradime_login(self):
        home = empty_home()
        (home / ".paradime").mkdir()
        (home / ".paradime" / "credentials").write_text(
            f"API_ENDPOINT={ENDPOINT}\nAPI_SECRET=prdm_cmp_file\nWORKSPACE_UID=ws9\n"
        )
        credentials = paradime_api.load_credentials(env={}, home=home)
        self.assertEqual(credentials.api_secret, "prdm_cmp_file")
        self.assertEqual(credentials.workspace_uid, "ws9")
        self.assertEqual(credentials.source, "credentials file")

    def test_environment_wins_over_file(self):
        home = empty_home()
        (home / ".paradime").mkdir()
        (home / ".paradime" / "credentials").write_text(f"API_ENDPOINT={ENDPOINT}\nAPI_SECRET=prdm_wsp_file\n")
        env = {"PARADIME_API_SECRET": "prdm_wsp_env"}
        self.assertEqual(paradime_api.load_credentials(env=env, home=home).api_secret, "prdm_wsp_env")

    def test_key_is_only_sent_to_paradime_over_https(self):
        for endpoint in ("http://api.paradime.io/graphql", "https://example.com/graphql", "https://paradime.io.evil.com/x"):
            with self.subTest(endpoint=endpoint), self.assertRaises(paradime_api.CredentialsError):
                paradime_api.load_credentials(
                    env={"PARADIME_API_ENDPOINT": endpoint, "PARADIME_API_SECRET": "prdm_wsp_x"}, home=empty_home()
                )

    def test_custom_endpoint_needs_opt_in(self):
        env = {
            "PARADIME_API_ENDPOINT": "https://paradime.internal.example/graphql",
            "PARADIME_API_SECRET": "prdm_wsp_x",
            "PARADIME_ALLOW_CUSTOM_ENDPOINT": "1",
        }
        self.assertTrue(paradime_api.load_credentials(env=env, home=empty_home()))


class ExecuteTests(unittest.TestCase):
    credentials = paradime_api.Credentials(api_endpoint=ENDPOINT, api_secret="prdm_wsp_x")

    def test_returns_data(self):
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse({"data": {"a": 1}})) as urlopen:
            self.assertEqual(paradime_api.execute(self.credentials, "query { a }", {"x": 1}), {"a": 1})
        request = urlopen.call_args[0][0]
        self.assertEqual(json.loads(request.data), {"query": "query { a }", "variables": {"x": 1}})
        self.assertEqual(request.get_method(), "POST")

    def test_graphql_errors_raise(self):
        payload = {"errors": [{"message": "nope"}]}
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(payload)):
            with self.assertRaises(paradime_api.GraphQLError) as raised:
                paradime_api.execute(self.credentials, "query { a }")
        self.assertEqual(str(raised.exception), "nope")

    def test_http_error_does_not_leak_the_key(self):
        error = urllib.error.HTTPError(ENDPOINT, 401, "Unauthorized", {}, io.BytesIO(b"denied"))
        with mock.patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaises(paradime_api.TransportError) as raised:
                paradime_api.execute(self.credentials, "query { a }")
        self.assertIn("401", str(raised.exception))
        self.assertNotIn("prdm_wsp_x", str(raised.exception))


class CommandLineTests(unittest.TestCase):
    def test_check_never_prints_the_secret(self):
        env = {"PARADIME_API_ENDPOINT": ENDPOINT, "PARADIME_API_SECRET": "prdm_wsp_topsecret", "HOME": str(empty_home())}
        response = FakeResponse({"data": {"apiKeyIdentity": {"isValid": True, "capabilities": ["self"]}}})
        out = io.StringIO()
        with mock.patch.dict("os.environ", env, clear=True), mock.patch(
            "urllib.request.urlopen", return_value=response
        ), mock.patch("sys.stdout", out), mock.patch.object(Path, "home", return_value=Path(env["HOME"])):
            code = paradime_api.main(["check"])
        self.assertEqual(code, 0)
        self.assertNotIn("topsecret", out.getvalue())
        self.assertTrue(json.loads(out.getvalue())["ok"])

    def test_no_workspace_sends_no_workspace_header(self):
        env = {
            "PARADIME_API_ENDPOINT": ENDPOINT,
            "PARADIME_API_SECRET": "prdm_cmp_x",
            "PARADIME_WORKSPACE_UID": "ws1",
            "HOME": str(empty_home()),
        }
        response = FakeResponse({"data": {"createWorkspace": {"workspace": {"uid": "new"}}}})
        with mock.patch.dict("os.environ", env, clear=True), mock.patch(
            "urllib.request.urlopen", return_value=response
        ) as urlopen, mock.patch("sys.stdout", io.StringIO()), mock.patch.object(
            Path, "home", return_value=Path(env["HOME"])
        ):
            code = paradime_api.main(["graphql", "--no-workspace", "--query", "mutation { a }"])
        self.assertEqual(code, 0)
        headers = {name.lower(): value for name, value in urlopen.call_args[0][0].header_items()}
        self.assertNotIn("x-paradime-workspace", headers)
        self.assertEqual(headers["authorization"], "Bearer prdm_cmp_x")

    def test_no_workspace_and_workspace_together_is_a_usage_error(self):
        env = {"PARADIME_API_ENDPOINT": ENDPOINT, "PARADIME_API_SECRET": "prdm_cmp_x", "HOME": str(empty_home())}
        with mock.patch.dict("os.environ", env, clear=True), mock.patch("sys.stderr", io.StringIO()):
            code = paradime_api.main(["graphql", "--no-workspace", "--workspace", "ws1", "--query", "query { a }"])
        self.assertEqual(code, paradime_api.EXIT_USAGE)

    def test_missing_credentials_exit_code(self):
        home = empty_home()
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch.object(Path, "home", return_value=home), mock.patch(
            "sys.stderr", io.StringIO()
        ):
            self.assertEqual(paradime_api.main(["check"]), paradime_api.EXIT_CREDENTIALS)


if __name__ == "__main__":
    unittest.main()
