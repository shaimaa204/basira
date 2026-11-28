"""Router: detects the language (in code) and whether the question needs the data.

Most questions mention something the store obviously has (orders, revenue, reviews...),
so a keyword check routes them to the Analyst without spending an LLM call. Only questions
with none of those words go to the LLM, which is told to say "data" when in doubt: wrongly
refusing a real question is worse than trying to answer an odd one.
"""
import re

from basira.llm import chat_json

ARABIC = re.compile(r"[؀-ۿ]")

DATA_WORDS = re.compile(
    r"\b(?:order|revenue|sales?|sold|sell|customer|client|seller|vendor|product|item|categor|"
    r"review|rating|score|star|deliver|shipping|ship|freight|late|estimated|payment|paid|"
    r"install|price|city|cities|state|month|year|week|day|average|percent|total|how many)|"
    r"طلب|مبيع|إيراد|ايراد|زبون|زبائن|عميل|بائع|منتج|فئة|فئات|تقييم|نجم|توصيل|شحن|"
    r"دفع|سعر|أسعار|مدينة|ولاية|شهر|سنة|يوم|متوسط|نسبة|مجموع|كم ",
    re.IGNORECASE,
)

ROUTER_SYSTEM = """You route questions for an e-commerce data analyst.
The database has orders, order items, customers, payments, reviews, products and sellers
of a Brazilian online store (2016-2018), with purchase, delivery and estimated delivery
dates, prices, freight, payment types and review scores.
Return {"intent": "data"} for anything that could be answered from that data, even partly.
Return {"intent": "out_of_scope"} ONLY for questions clearly unrelated to the store
(weather, general knowledge, writing a poem...). When in doubt, return "data"."""


def detect_language(text: str) -> str:
    """Arabic if the question contains Arabic letters. Done in code, never guessed by the LLM."""
    return "ar" if ARABIC.search(text) else "en"


def route(question: str) -> tuple[str, str]:
    """Return (intent, how_decided)."""
    if DATA_WORDS.search(question):
        return "data", "keywords"
    intent = chat_json(ROUTER_SYSTEM, question).get("intent", "data")
    return (intent if intent in ("data", "out_of_scope") else "data"), "llm"


def router_node(state: dict) -> dict:
    question = state["question"]
    language = detect_language(question)
    intent, how = route(question)
    trace = state.get("trace", []) + [f"router: language={language}, intent={intent} ({how})"]
    return {"language": language, "intent": intent, "trace": trace}
