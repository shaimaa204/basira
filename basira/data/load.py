"""Load the Olist CSV files from data/raw into a DuckDB database.

Run from the project root:
    python -m basira.data.load
"""
import sys

import duckdb

from basira.config import DB_PATH, RAW_DIR, TABLES


def load_all() -> None:
    missing = [name for name in TABLES if not (RAW_DIR / name).exists()]
    if missing:
        print("These files are missing from data/raw:")
        for name in missing:
            print(f"  - {name}")
        print("Unzip olist_ecommerce_data.zip into data/raw and run again.")
        sys.exit(1)

    con = duckdb.connect(str(DB_PATH))
    print(f"Building {DB_PATH.name} ...\n")
    for csv_name, table in TABLES.items():
        path = (RAW_DIR / csv_name).as_posix()
        con.execute(
            f"CREATE OR REPLACE TABLE {table} AS "
            f"SELECT * FROM read_csv_auto('{path}', header=true)"
        )
        rows = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table:<22} {rows:>10,} rows")

    # A ready-made view that joins the main tables, handy for most questions
    con.execute(
        """
        CREATE OR REPLACE VIEW sales AS
        SELECT
            o.order_id,
            o.order_status,
            o.order_purchase_timestamp,
            o.order_delivered_customer_date,
            o.order_estimated_delivery_date,
            c.customer_unique_id,
            c.customer_city,
            c.customer_state,
            i.product_id,
            COALESCE(t.product_category_name_english, p.product_category_name) AS category,
            i.seller_id,
            s.seller_state,
            i.price,
            i.freight_value
        FROM orders o
        JOIN customers c   ON o.customer_id = c.customer_id
        JOIN order_items i ON o.order_id = i.order_id
        LEFT JOIN products p ON i.product_id = p.product_id
        LEFT JOIN category_translation t
               ON p.product_category_name = t.product_category_name
        LEFT JOIN sellers s ON i.seller_id = s.seller_id
        """
    )
    rows = con.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    print(f"\n  view sales             {rows:>10,} rows (orders + items + customers + products + sellers)")
    con.close()
    print("\nDone.")


if __name__ == "__main__":
    load_all()
