"""Reporter: explains the approved result using only numbers from the table or computed facts."""
from basira.facts import compute_facts
from basira.grounding import ungrounded_numbers
from basira.llm import chat

MAX_REPORT_ATTEMPTS = 2
PREVIEW_ROWS = 30

LANG_RULE = {
    "ar": "Write the whole answer in Arabic. Currency: ريال برازيلي (BRL).",
    "en": "Write the whole answer in English. Currency: Brazilian Real (BRL).",
}

REPORTER_SYSTEM = """You are Basira, an AI data analyst explaining a result to a business user.
{lang_rule}
- Lead with the direct answer in one sentence, then up to 3 short bullet points of insight.
- If the result is a single value or a single row, answer in one or two sentences with no
  bullet points. Never pad: do not restate the number, the row count or the SQL filters.
- Use ONLY numbers that appear in the result table or in the computed facts. Copy them exactly
  (you may round to fewer decimals). Do NOT do any arithmetic yourself: no sums, differences,
  ratios or percentages unless they are already in the facts.
- Do not claim anything the data does not show (for example about categories or periods
  that are not in the result).
- Keep codes (state codes, category names) as they appear in the data."""

INTENT_HINT = {
    "why": (
        "This is a root cause analysis. Explain: (1) the total change, (2) whether it came mostly "
        "from the number of orders (volume) or from the order value, (3) the two or three segments "
        "that contributed most, and one that moved against the trend if any. Call them "
        "contributions, not proven causes, and end with what to check next. If the facts say the "
        "analysis cannot be done, explain why in one or two sentences."
    ),
    "forecast": (
        "This is a forecast. Give the forecast for each month with its range, then how reliable it "
        "is using the backtest facts (chosen model and its error vs the naive baseline), then the "
        "limitation in one sentence."
    ),
}

OUT_OF_SCOPE = {
    "ar": "هاد السؤال برّا البيانات اللي عندي. بقدر أجاوب عن الطلبات والمبيعات والزبائن والتقييمات والشحن والبائعين بالمتجر.",
    "en": "That question is outside the data I have. I can answer questions about orders, sales, customers, reviews, delivery and sellers of the store.",
}
FAILED = {
    "ar": "ما قدرت أوصل لجواب موثوق لهاد السؤال. جرّب تصيغه بطريقة ثانية أو تكون أوضح بالفترة أو المقياس.",
    "en": "I could not reach a reliable answer to this question. Try rephrasing it or being more specific about the period or metric.",
}


def reporter_node(state: dict) -> dict:
    lang = state.get("language", "en")
    trace = list(state.get("trace", []))

    if state.get("intent") == "out_of_scope":
        trace.append("reporter: out of scope")
        return {"answer": OUT_OF_SCOPE[lang], "trace": trace, "ungrounded": []}
    intent = state.get("intent", "data")
    data = state.get("data")
    if data is None and not (intent in INTENT_HINT and state.get("facts")):
        trace.append("reporter: no usable result")
        return {"answer": FAILED[lang], "trace": trace, "ungrounded": []}

    facts = state.get("facts") or compute_facts(data)
    attempts = state.get("report_attempts", 0) + 1
    how = f"SQL used:\n{state['sql']}" if state.get("sql") else f"Method: {state.get('method', '')}"
    table = (
        f"Result ({len(data)} rows, first {PREVIEW_ROWS} shown):\n{data.head(PREVIEW_ROWS).to_markdown(index=False)}\n\n"
        if data is not None and len(data) else ""
    )
    prompt = (
        f"Question: {state['question']}\n\n{how}\n\n{table}"
        "Computed facts (already correct, use them instead of calculating):\n- "
        + "\n- ".join(facts)
    )
    if intent in INTENT_HINT:
        prompt += f"\n\nHow to answer: {INTENT_HINT[intent]}"
    if state.get("ungrounded"):
        prompt += (
            "\n\nYour previous answer used numbers that are not in the result or the facts: "
            f"{', '.join(state['ungrounded'])}. Rewrite it using only allowed numbers."
        )

    answer = chat(REPORTER_SYSTEM.format(lang_rule=LANG_RULE[lang]), prompt)
    bad = ungrounded_numbers(answer, data, facts, state["question"])
    trace.append(
        f"reporter: attempt {attempts}, "
        + ("all numbers grounded" if not bad else f"ungrounded numbers: {bad}")
    )
    return {
        "answer": answer,
        "facts": facts,
        "report_attempts": attempts,
        "ungrounded": bad,
        "trace": trace,
    }
