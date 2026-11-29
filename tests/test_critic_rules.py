"""The Critic's code-based rule checks (no LLM, no database needed)."""
import pandas as pd

from basira.agents.critic import rule_checks

DELIVERED = "WHERE o.order_status = 'delivered'"


def test_passes_a_correct_query():
    sql = f"SELECT customer_state, AVG(x) FROM orders o {DELIVERED} GROUP BY 1"
    data = pd.DataFrame({"customer_state": ["SP"], "avg_days": [8.3]})
    assert rule_checks(sql, data, "average delivery days by state") == ""


def test_no_data_means_nothing_to_check():
    assert rule_checks("SELECT 1", None) == ""


def test_rejects_empty_result():
    assert "no rows" in rule_checks("SELECT 1", pd.DataFrame({"x": []}))


def test_rejects_all_null_column():
    data = pd.DataFrame({"state": ["SP", "RJ"], "value": [None, None]})
    assert "NULL" in rule_checks("SELECT 1", data)


def test_requires_delivered_filter():
    sql = "SELECT SUM(price) AS revenue FROM sales"
    data = pd.DataFrame({"revenue": [1.0]})
    assert "delivered" in rule_checks(sql, data, "total revenue")


def test_delivered_filter_not_required_when_question_is_about_status():
    sql = "SELECT COUNT(*) AS n FROM orders"
    data = pd.DataFrame({"n": [625]})
    assert rule_checks(sql, data, "how many orders were canceled?") == ""


def test_rejects_degenerate_percentage():
    sql = f"SELECT 100.0 * AVG(1) AS late_pct FROM orders o {DELIVERED} AND late"
    data = pd.DataFrame({"late_pct": [100.0]})
    assert "0% or 100%" in rule_checks(sql, data, "percentage of late orders")


def test_rejects_order_level_average_over_item_level_sales():
    # The real bug from the README: averaging delivery time over item rows.
    sql = (
        "SELECT customer_state, AVG(date_diff('day', order_purchase_timestamp, "
        f"order_delivered_customer_date)) AS d FROM sales s JOIN orders o USING (order_id) {DELIVERED} "
        "GROUP BY 1"
    )
    data = pd.DataFrame({"customer_state": ["AP"], "d": [28.22]})
    assert "order-level" in rule_checks(sql, data, "longest average delivery time by state")


def test_allows_order_level_average_after_deduplicating_sales():
    sql = (
        "WITH per_order AS (SELECT order_id, customer_state, order_purchase_timestamp, "
        "order_delivered_customer_date FROM sales s JOIN orders o USING (order_id) "
        f"{DELIVERED} GROUP BY order_id, customer_state, order_purchase_timestamp, "
        "order_delivered_customer_date) "
        "SELECT customer_state, AVG(date_diff('day', order_purchase_timestamp, "
        "order_delivered_customer_date)) AS d FROM per_order GROUP BY 1"
    )
    data = pd.DataFrame({"customer_state": ["RR"], "d": [29.34]})
    assert rule_checks(sql, data, "longest average delivery time by state") == ""
