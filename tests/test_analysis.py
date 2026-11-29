"""Tests for the code-based analyses. They need the database (python -m basira.data.load)
but no LLM, so they are free to run:

    python -m pytest -q
"""
import math

import pandas as pd
import pytest

from basira.config import DB_PATH

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="run python -m basira.data.load first")


def test_complete_months_skip_sparse_edges():
    from basira.insights.common import complete_months, monthly
    all_months = monthly()["month"].dt.strftime("%Y-%m").tolist()
    comp = complete_months()["month"].dt.strftime("%Y-%m").tolist()
    assert "2016-10" in all_months and "2016-10" not in comp  # 265 orders: too few
    assert comp[-1] == "2018-08"  # data stops mid-October 2018; Sep/Oct have no delivered orders
    # consecutive months, no gaps
    months = pd.to_datetime(comp)
    assert all((b.year - a.year) * 12 + b.month - a.month == 1 for a, b in zip(months[:-1], months[1:], strict=True))


def test_root_cause_parts_add_up():
    from basira.insights.common import connect
    from basira.insights.root_cause import DIMENSIONS, _segment_values, explain_change
    res = explain_change("revenue", "2018-06")
    assert res.ok
    con = connect()
    total = _segment_values(con, "category", "revenue", "2018-06").sum() - \
        _segment_values(con, "category", "revenue", "2018-05").sum()
    for column in DIMENSIONS.values():
        delta = _segment_values(con, column, "revenue", "2018-06").sum() - \
            _segment_values(con, column, "revenue", "2018-05").sum()
        assert math.isclose(delta, total, rel_tol=1e-9)  # every dimension explains the same total
    con.close()
    # volume + value effect = total change
    effects = [f for f in res.facts if "effect explains" in f]
    assert len(effects) == 2


def test_root_cause_refuses_incomplete_months():
    from basira.insights.root_cause import explain_change
    res = explain_change("revenue", "2018-09")
    assert not res.ok and "outside the complete data" in res.facts[0]


def test_forecast_backtest_and_ranges():
    from basira.insights.forecast import forecast
    res = forecast("revenue", 3)
    assert len(res.table) == 3
    assert (res.table.low_95 <= res.table.forecast).all() and (res.table.forecast <= res.table.high_95).all()
    assert res.mape_model <= res.mape_naive  # the chosen model is never worse than naive in backtest
    assert any("naive" in f for f in res.facts)


def test_insight_candidates_have_numbers():
    from basira.grounding import extract_numbers
    from basira.insights.auto_insights import candidate_insights
    cands = candidate_insights()
    assert len(cands) >= 8
    for c in cands:
        assert c.facts and all(extract_numbers(f) for f in c.facts)


def test_grounding_flags_invented_numbers():
    from basira.grounding import ungrounded_numbers
    facts = ["late orders: 8.1% of delivered orders", "review score 2.57 vs 4.29"]
    assert ungrounded_numbers("8.1% arrive late; scores 2.57 vs 4.29", None, facts, "") == []
    assert ungrounded_numbers("8.1% arrive late, costing 45,000 BRL", None, facts, "") == ["45,000"]
