"""Shared state passed between the agents in the graph."""
from typing import Any, TypedDict

import pandas as pd


class BasiraState(TypedDict, total=False):
    question: str
    language: str              # "ar" or "en", detected by code
    intent: str                # data | why | forecast | insights | out_of_scope
    method: str                # how a non-SQL answer was computed
    analysis_ok: bool

    sql: str
    data: pd.DataFrame | None
    sql_error: str
    sql_attempts: int

    critic_feedback: str
    critic_rounds: int
    approved: bool

    facts: list[str]
    answer: str
    report_attempts: int
    ungrounded: list[str]

    trace: list[str]           # human-readable log of every step
    meta: dict[str, Any]
