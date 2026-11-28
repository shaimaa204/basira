"""The Basira agent graph.

    router -> analyst -(error, retry)-> analyst          (questions answered with SQL)
                      -> critic -(rejected, retry)-> analyst
                                -> reporter -(ungrounded numbers, retry)-> reporter -> END
           -> analysis -> reporter                     (why / forecast: computed in Python)
           -> analysis -> END                          (insights: grounded inside the module)
"""
import os
import time

from langgraph.graph import END, START, StateGraph

from basira.agents.analysis import analysis_node
from basira.agents.analyst import MAX_SQL_ATTEMPTS, analyst_node
from basira.agents.critic import MAX_CRITIC_ROUNDS, critic_node
from basira.agents.reporter import MAX_REPORT_ATTEMPTS, reporter_node
from basira.agents.router import router_node
from basira.state import BasiraState


def after_router(state: BasiraState) -> str:
    intent = state.get("intent")
    if intent == "data":
        return "analyst"
    if intent in ("why", "forecast", "insights"):
        return "analysis"
    return "reporter"


def after_analysis(state: BasiraState) -> str:
    return END if state.get("intent") == "insights" else "reporter"


def critic_enabled() -> bool:
    """Set BASIRA_NO_CRITIC=1 to switch the Critic off (used to measure its effect)."""
    return os.getenv("BASIRA_NO_CRITIC", "0").strip() != "1"


def after_analyst(state: BasiraState) -> str:
    if state.get("sql_error"):
        return "analyst" if state.get("sql_attempts", 0) < MAX_SQL_ATTEMPTS else "reporter"
    return "critic" if critic_enabled() else "reporter"


def after_critic(state: BasiraState) -> str:
    if state.get("approved"):
        return "reporter"
    if state.get("critic_rounds", 0) < MAX_CRITIC_ROUNDS and state.get("sql_attempts", 0) < MAX_SQL_ATTEMPTS + MAX_CRITIC_ROUNDS:
        return "analyst"
    return "reporter"  # out of retries: report the best result we have, flagged in the trace


def after_reporter(state: BasiraState) -> str:
    if state.get("ungrounded") and state.get("report_attempts", 0) < MAX_REPORT_ATTEMPTS:
        return "reporter"
    return END


def build_graph():
    g = StateGraph(BasiraState)
    g.add_node("router", router_node)
    g.add_node("analyst", analyst_node)
    g.add_node("critic", critic_node)
    g.add_node("reporter", reporter_node)
    g.add_node("analysis", analysis_node)

    g.add_edge(START, "router")
    g.add_conditional_edges("router", after_router, ["analyst", "analysis", "reporter"])
    g.add_conditional_edges("analysis", after_analysis, ["reporter", END])
    g.add_conditional_edges("analyst", after_analyst, ["analyst", "critic", "reporter"])
    g.add_conditional_edges("critic", after_critic, ["analyst", "reporter"])
    g.add_conditional_edges("reporter", after_reporter, ["reporter", END])
    return g.compile()


_graph = None


def run(question: str) -> BasiraState:
    global _graph
    if _graph is None:
        _graph = build_graph()
    start = time.perf_counter()
    state = _graph.invoke({"question": question, "trace": []}, {"recursion_limit": 25})
    state["meta"] = {"seconds": round(time.perf_counter() - start, 2)}
    return state
