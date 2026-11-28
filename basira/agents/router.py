"""Router: detects the language (in code) and what kind of request this is.

Intents:
- forecast      "forecast revenue for the next 3 months"      -> forecasting module
- why           "why did revenue drop in June 2018?"         -> root cause analysis
- insights      "what should I know about my store?"         -> auto-insights briefing
- data          any other question about the store           -> SQL analyst
- out_of_scope  clearly unrelated (weather, poems...)

Keyword rules decide almost every question for free. Only questions that match nothing
go to the LLM, which is told to say "data" when in doubt: wrongly refusing a real
question is worse than trying to answer an odd one.
"""
import re

from basira.llm import chat_json

ARABIC = re.compile(r"[؀-ۿ]")

FORECAST_WORDS = re.compile(
    r"forecast|predict|projection|next (?:month|quarter|year|\d+ months)|coming months|"
    r"توقع|تنبؤ|تنبأ|الشهر الجاي|الشهور الجاية|الأشهر الجاية|الاشهر الجاية|الأشهر القادمة|المستقبل",
    re.IGNORECASE,
)
WHY_WORDS = re.compile(r"\bwhy\b|what caused|reason|ليش|لماذا|ليه|سبب|أسباب|اسباب", re.IGNORECASE)
CHANGE_WORDS = re.compile(
    r"drop|fell|fall|decline|decreas|increas|rise|rose|grew|grow|jump|spike|change|go up|go down|went up|went down|"
    r"نزل|انخفض|ارتفع|زاد|زادت|قل|قلت|تغير|هبط|هبوط|صعد|طلع|نقص",
    re.IGNORECASE,
)
INSIGHT_WORDS = re.compile(
    r"insight|overview|summary|summari[sz]e|highlights|key findings|what should i know|brief me|"
    r"ملاحظات|ملخص|لخص|لخّص|نظرة عامة|أهم النتائج|اهم النتائج|شو لازم أعرف|شو لازم اعرف",
    re.IGNORECASE,
)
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
    if FORECAST_WORDS.search(question):
        return "forecast", "keywords"
    if WHY_WORDS.search(question) and CHANGE_WORDS.search(question):
        return "why", "keywords"
    if INSIGHT_WORDS.search(question):
        return "insights", "keywords"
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
