"""Safety checks for the SQL runner. LLM-written SQL must only read the store tables.

check_safe() tests need nothing; run_sql() tests need the database
(python -m basira.data.bootstrap) and are skipped without it.
"""
import pytest

from basira.config import DB_PATH
from basira.tools.sql_runner import UnsafeQueryError, check_safe, clean_sql, run_sql

needs_db = pytest.mark.skipif(not DB_PATH.exists(), reason="run python -m basira.data.bootstrap first")


def test_clean_sql_strips_fences_and_semicolon():
    assert clean_sql("```sql\nSELECT 1;\n```") == "SELECT 1"
    assert clean_sql("  SELECT 1 ;  ") == "SELECT 1"


@pytest.mark.parametrize("sql", [
    "SELECT COUNT(*) FROM orders",
    "WITH t AS (SELECT 1 AS x) SELECT x FROM t",
    "(SELECT 1)",
])
def test_check_safe_allows_read_queries(sql):
    check_safe(sql)


@pytest.mark.parametrize("sql", [
    "DELETE FROM orders",
    "DROP TABLE orders",
    "SELECT 1; DROP TABLE orders",
    "WITH t AS (SELECT 1) INSERT INTO orders SELECT * FROM t",
    "SELECT * FROM orders; ATTACH 'other.db'",
    "INSTALL httpfs",
    "COPY orders TO 'out.csv'",
    "",
])
def test_check_safe_rejects_writes_and_multiple_statements(sql):
    with pytest.raises(UnsafeQueryError):
        check_safe(sql)


@needs_db
def test_run_sql_reads_tables():
    df = run_sql("SELECT COUNT(*) AS n FROM orders")
    assert df.n.iloc[0] > 0


@needs_db
@pytest.mark.parametrize("sql", [
    "SELECT * FROM read_text('{path}')",
    "SELECT * FROM read_csv('{path}', header = false)",
])
def test_run_sql_cannot_read_server_files(sql, tmp_path):
    secret = tmp_path / "fake.env"
    secret.write_text("GROQ_API_KEY=not_a_real_key\n", encoding="utf-8")
    with pytest.raises(Exception, match="(?i)permission|disabled"):
        run_sql(sql.format(path=secret.as_posix()))
