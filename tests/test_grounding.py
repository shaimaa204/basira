"""Number grounding: every number in an answer must come from the data or the facts.
No LLM or database needed."""
import pandas as pd

from basira.grounding import extract_numbers, ungrounded_numbers


def values(text: str) -> list[float]:
    return [v for _, v in extract_numbers(text)]


def test_extract_handles_separators_and_decimals():
    assert values("revenue 1,234,567.89 and 12.5%") == [1234567.89, 12.5]


def test_extract_handles_arabic_digits_and_multipliers():
    assert values("الإيرادات ١٫٥ مليون") == [1_500_000.0]
    assert values("about 13.6 million BRL, 2k orders") == [13_600_000.0, 2000.0]


def test_numbers_from_result_table_are_grounded():
    df = pd.DataFrame({"state": ["SP", "RJ"], "revenue": [5_067_633.16, 1_759_651.13]})
    answer = "SP leads with 5,067,633.16 BRL, ahead of RJ (1,759,651.13)."
    assert ungrounded_numbers(answer, df, [], "") == []


def test_rounding_within_tolerance_is_accepted():
    df = pd.DataFrame({"revenue": [13_591_643.70]})
    assert ungrounded_numbers("Revenue was about 13.59 million.", df, [], "") == []


def test_invented_number_is_flagged():
    df = pd.DataFrame({"revenue": [100.0]})
    assert ungrounded_numbers("Revenue was 100 BRL, up 45.7%.", df, [], "") == ["45.7"]


def test_small_counts_and_years_are_ignored():
    df = pd.DataFrame({"x": [999.0]})
    assert ungrounded_numbers("The top 5 states in 2018", df, [], "") == []
