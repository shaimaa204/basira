"""Router: detects the language (in code) and whether the question needs the data."""
import re

from basira.llm import chat_json

ARABIC = re.compile(r"[؀-ۿ]")

ROUTER_SYSTEM = """You route questions for an e-commerce data analyst.
The database has orders, order items, customers, payments, reviews, products and sellers
of a Brazilian online store (2016-2018).
Return {"intent": "data"} if the question can be answered from that data,
otherwise {"intent": "out_of_scope"}."""


def detect_language(text: str) -> str:
    """Arabic if the question contains Arabic letters. Done in code, never guessed by the LLM."""
    return "ar" if ARABIC.search(text) else "en"


def router_node(state: dict) -> dict:
    question = state["question"]
    language = detect_language(question)
    intent = chat_json(ROUTER_SYSTEM, question).get("intent", "data")
    if intent not in ("data", "out_of_scope"):
        intent = "data"
    trace = state.get("trace", []) + [f"router: language={language}, intent={intent}"]
    return {"language": language, "intent": intent, "trace": trace}
