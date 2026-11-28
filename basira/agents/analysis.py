"""Analysis agent: runs the code-based analyses (root cause, forecast, insights).

The LLM is only used to read the request (which metric, which month, how far ahead).
All numbers come from the modules in basira/insights.
"""
import re

from basira.insights.auto_insights import write_insights
from basira.insights.common import data_window
from basira.insights.forecast import forecast
from basira.insights.root_cause import explain_change
from basira.llm import chat_json

PARSE_SYSTEM = """Extract the parameters of an analytics request about an e-commerce store.
Complete data covers {first} to {last}. Months are written YYYY-MM.
Return {{"metric": "revenue" or "orders",
         "period": "YYYY-MM" or null (the month the user asks about; null if not stated),
         "compare": "previous_month" or "same_month_last_year",
         "horizon": number of months to forecast (default 3, max 6)}}
"metric" is "orders" only if the user talks about number of orders; otherwise "revenue"."""

YEAR_MONTH = re.compile(r"(20\d\d)-(0[1-9]|1[0-2])")


def parse_request(question: str) -> dict:
    w = data_window()
    params = chat_json(PARSE_SYSTEM.format(first=w["first_complete_month"], last=w["last_complete_month"]), question)
    explicit = YEAR_MONTH.search(question)
    if explicit:  # a date written in the question always wins over the LLM's reading
        params["period"] = explicit.group(0)
    period = params.get("period")
    if period and not YEAR_MONTH.fullmatch(str(period)):
        params["period"] = None
    params["metric"] = params.get("metric") if params.get("metric") in ("revenue", "orders") else "revenue"
    try:
        params["horizon"] = int(params.get("horizon") or 3)
    except (TypeError, ValueError):
        params["horizon"] = 3
    return params


def analysis_node(state: dict) -> dict:
    intent, question = state["intent"], state["question"]
    trace = list(state.get("trace", []))

    if intent == "insights":
        items = write_insights(state.get("language", "en"))
        lines = [f"{i + 1}. **{it.get('title', '')}**: {it.get('text', '')}" for i, it in enumerate(items)]
        trace.append(f"analysis: insights, {len(items)} kept after grounding check")
        return {
            "answer": "\n".join(lines),
            "facts": [f for it in items for f in it["facts"]],
            "method": "auto-insights: candidate findings computed in Python, ranked and phrased by the LLM",
            "ungrounded": [],
            "trace": trace,
        }

    params = parse_request(question)
    if intent == "why":
        res = explain_change(params["metric"], params.get("period"), params.get("compare", "previous_month"))
        trace.append(f"analysis: root cause {res.metric} {res.period} vs {res.baseline or '-'} ({'ok' if res.ok else 'refused'})")
        return {
            "data": res.table if res.ok else None,
            "facts": res.facts,
            "method": f"root cause analysis of {res.metric}, {res.period} vs {res.baseline}: "
                      "volume vs value split and segment contributions, computed in Python",
            "analysis_ok": res.ok,
            "trace": trace,
        }

    res = forecast(params["metric"], params["horizon"])
    trace.append(f"analysis: forecast {res.metric}, model={res.model}, backtest MAPE {res.mape_model:.1f}% (naive {res.mape_naive:.1f}%)")
    return {
        "data": res.table,
        "facts": res.facts,
        "method": f"forecast of monthly {res.metric}: model chosen by rolling backtest, computed in Python",
        "analysis_ok": True,
        "trace": trace,
    }
