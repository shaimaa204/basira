"""Describe the database schema in a compact text form for the LLM.

The agent reads data/schema.md so it knows the tables, columns, types
and a few example values before it writes any SQL.

Run from the project root:
    python -m basira.data.schema
"""
import duckdb

from basira.config import DB_PATH, SCHEMA_PATH

SAMPLE_VALUES = 3


def describe() -> str:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    objects = con.execute(
        "SELECT table_name, table_type FROM information_schema.tables "
        "WHERE table_schema = 'main' ORDER BY table_type, table_name"
    ).fetchall()

    lines = ["# Basira database schema", ""]
    for name, kind in objects:
        rows = con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        label = "view" if kind == "VIEW" else "table"
        lines.append(f"## {name} ({label}, {rows:,} rows)")
        cols = con.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = ? ORDER BY ordinal_position",
            [name],
        ).fetchall()
        for col, dtype in cols:
            # IDs and zip codes are long random strings: examples waste tokens and teach nothing
            if col.endswith("_id") or "zip_code" in col or dtype in ("DOUBLE", "BIGINT") and name == "geolocation":
                lines.append(f"- {col} ({dtype})")
                continue
            samples = con.execute(
                f'SELECT DISTINCT "{col}" FROM "{name}" '
                f'WHERE "{col}" IS NOT NULL LIMIT {SAMPLE_VALUES}'
            ).fetchall()
            examples = ", ".join(str(s[0])[:40] for s in samples)
            lines.append(f"- {col} ({dtype}) e.g. {examples}")
        lines.append("")
    con.close()
    return "\n".join(lines)


if __name__ == "__main__":
    text = describe()
    SCHEMA_PATH.write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved to {SCHEMA_PATH}")
