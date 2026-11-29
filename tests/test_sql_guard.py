import contextlib
import io
import unittest

import _paths  # noqa: F401
import sql_guard


def check(sql, **kwargs):
    return sql_guard.check(sql, env={}, **kwargs)


class ReadOnlyTests(unittest.TestCase):
    def test_select_is_allowed_and_limited(self):
        result = check("select id from analytics.orders")
        self.assertTrue(result["allowed"])
        self.assertTrue(result["read_only"])
        self.assertEqual(result["sql"], "select id from analytics.orders\nLIMIT 100")
        self.assertEqual(result["limit"]["value"], 100)

    def test_write_statements_are_blocked(self):
        for sql in (
            "delete from t",
            "update t set a = 1",
            "insert into t values (1)",
            "drop table t",
            "create or replace table t as select 1",
            "truncate table t",
            "merge into t using s on t.id = s.id when matched then delete",
            "grant select on t to role r",
            "call my_procedure()",
            "copy into t from @stage",
            "use role accountadmin",
            "select * into new_table from t",
            "explain analyze select 1",
        ):
            with self.subTest(sql=sql):
                result = check(sql)
                self.assertFalse(result["allowed"])
                self.assertIsNone(result["sql"])

    def test_write_hidden_in_cte_is_blocked(self):
        result = check("with gone as (delete from t returning *) select * from gone")
        self.assertFalse(result["allowed"])

    def test_write_needs_explicit_allow(self):
        result = check("delete from t where id = 1", allow_write=True)
        self.assertTrue(result["allowed"])
        self.assertFalse(result["read_only"])
        self.assertEqual(result["sql"], "delete from t where id = 1")
        self.assertFalse(result["limit"]["applied"])

    def test_keywords_inside_strings_and_identifiers_are_ignored(self):
        result = check("""select 'please delete; drop this' as note, "update", `insert` from t limit 5""")
        self.assertTrue(result["allowed"])
        self.assertTrue(result["read_only"])

    def test_functions_named_like_write_keywords_are_allowed(self):
        result = check("select replace(a, 'x', 'y'), get(v, 'k') from t limit 5")
        self.assertTrue(result["read_only"])

    def test_metadata_statements_are_read_only(self):
        for sql in ("show tables in schema a.b", "describe table a.b.c", "desc a.b.c"):
            with self.subTest(sql=sql):
                result = check(sql)
                self.assertTrue(result["allowed"])
                self.assertFalse(result["limit"]["applied"])


class SingleStatementTests(unittest.TestCase):
    def test_two_statements_are_blocked(self):
        result = check("select 1; select 2")
        self.assertFalse(result["allowed"])
        self.assertIn("2 statements", result["reasons"][0])

    def test_trailing_semicolon_is_one_statement(self):
        self.assertTrue(check("select 1 from t limit 1;")["allowed"])

    def test_semicolon_in_string_or_comment_does_not_split(self):
        self.assertTrue(check("select 'a;b' from t limit 1 -- note; more")["allowed"])
        self.assertTrue(check("select 1 /* a; b */ from t limit 1")["allowed"])

    def test_empty_input(self):
        self.assertFalse(check("")["allowed"])
        self.assertFalse(check("-- only a comment")["allowed"])


class DialectAmbiguityTests(unittest.TestCase):
    """Text one warehouse reads as a string must not hide a statement from another."""

    def test_backslash_quote(self):
        self.assertFalse(check("select 'a\\'; drop table x; --'")["allowed"])

    def test_hash_comment(self):
        self.assertFalse(check("select 1 # don't\n from t; drop table x")["allowed"])

    def test_dollar_quote(self):
        self.assertFalse(check("select $$ ; drop table x; select $$")["allowed"])

    def test_hash_operator_still_works(self):
        self.assertTrue(check("select a # b from t")["allowed"])


class LimitTests(unittest.TestCase):
    def test_existing_limit_is_kept(self):
        result = check("select a from t limit 50")
        self.assertEqual(result["sql"], "select a from t limit 50")
        self.assertEqual(result["limit"]["value"], 50)
        self.assertFalse(result["limit"]["applied"])

    def test_limit_above_cap_is_lowered(self):
        result = check("  select a from t limit 5000  -- all of it")
        self.assertEqual(result["sql"], "select a from t LIMIT 1000")
        self.assertTrue(result["limit"]["applied"])

    def test_requested_limit_cannot_exceed_cap(self):
        result = check("select a from t", limit=50000)
        self.assertTrue(result["sql"].endswith("LIMIT 1000"))

    def test_limit_in_subquery_does_not_count(self):
        result = check("select a from (select a from t limit 10) q")
        self.assertTrue(result["sql"].endswith("LIMIT 100"))

    def test_fetch_first_and_top_count_as_limits(self):
        self.assertFalse(check("select a from t fetch first 5 rows only")["limit"]["applied"])
        self.assertFalse(check("select top 5 a from t")["limit"]["applied"])

    def test_tsql_gets_no_limit_clause(self):
        result = check("select a from t", dialect="tsql")
        self.assertEqual(result["sql"], "select a from t")
        self.assertTrue(result["warnings"])

    def test_environment_can_lower_but_not_raise_the_cap(self):
        lowered = sql_guard.check("select a from t limit 900", env={"DINO_SQL_MAX_LIMIT": "200"})
        self.assertTrue(lowered["sql"].endswith("LIMIT 200"))
        raised = sql_guard.check("select a from t", limit=5000, env={"DINO_SQL_MAX_LIMIT": "9999"})
        self.assertTrue(raised["sql"].endswith("LIMIT 1000"))

    def test_default_limit_from_environment(self):
        result = sql_guard.check("select a from t", env={"DINO_SQL_DEFAULT_LIMIT": "25"})
        self.assertTrue(result["sql"].endswith("LIMIT 25"))


class LimitArgumentTests(unittest.TestCase):
    """For tools such as the Paradime MCP run_sql_query, which take the limit as an argument."""

    def test_no_limit_clause_is_added(self):
        result = check("select id from analytics.orders", limit=500, limit_argument=True)
        self.assertEqual(result["sql"], "select id from analytics.orders")
        self.assertEqual(result["limit"]["value"], 500)
        self.assertTrue(result["limit"]["argument"])

    def test_own_limit_stays_with_its_order_by(self):
        result = check("select id from t order by id limit 20", limit_argument=True)
        self.assertEqual(result["sql"], "select id from t order by id limit 20")
        self.assertEqual(result["limit"]["value"], 20)

    def test_own_limit_above_cap_is_lowered(self):
        result = check("select id from t limit 5000", limit_argument=True)
        self.assertEqual(result["sql"], "select id from t LIMIT 1000")
        self.assertEqual(result["limit"]["value"], 1000)

    def test_top_and_fetch_stay(self):
        for sql in ("select id from t limit 10 offset 5", "select top 10 id from t"):
            with self.subTest(sql=sql):
                result = check(sql, limit_argument=True)
                self.assertEqual(result["sql"], sql)
                self.assertEqual(result["warnings"], [])

    def test_show_gets_a_limit_and_a_warning(self):
        result = check("show semantic views in account", limit=50, limit_argument=True)
        self.assertTrue(result["allowed"])
        self.assertEqual(result["limit"]["value"], 50)
        self.assertTrue(any("INFORMATION_SCHEMA" in warning for warning in result["warnings"]))

    def test_writes_are_still_blocked(self):
        result = check("delete from t", limit_argument=True)
        self.assertFalse(result["allowed"])


class CommandLineTests(unittest.TestCase):
    def test_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sql_guard.main(["check", "--sql", "select a from t"]), 0)
            self.assertEqual(sql_guard.main(["check", "--sql", "drop table t"]), 1)
            self.assertEqual(sql_guard.main(["check"]), 64)


if __name__ == "__main__":
    unittest.main()
