"""Basira web interface.

    streamlit run app/streamlit_app.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import os  # noqa: E402

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from charts import answer_chart, monthly_chart  # noqa: E402

st.set_page_config(page_title="Basira · AI Data Analyst", page_icon="🔎", layout="wide")

# Each paragraph takes the direction of its own text: Arabic right-to-left, English left-to-right
st.markdown(
    """
    <style>
    .stMarkdown p, .stMarkdown li, .stChatMessage p, .stChatMessage li { unicode-bidi: plaintext; text-align: start; }
    .basira-sub { color: #666; margin-top: -0.6rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

T = {
    "en": {
        "title": "Basira · بصيرة",
        "sub": "A multi-agent AI data analyst for e-commerce. Ask in Arabic or English.",
        "lang": "Interface language",
        "examples": "Try a question",
        "ask_tab": "Ask", "brief_tab": "Briefing", "how_tab": "How it works",
        "placeholder": "Ask about orders, revenue, customers, delivery, reviews...",
        "thinking": "Basira is analysing...",
        "details": "How Basira got this",
        "steps": "Agent steps", "sql": "SQL", "method": "Method", "facts": "Computed facts",
        "data": "Result table", "download": "Download CSV",
        "warn": "Numbers not found in the data:",
        "brief_btn": "Generate the briefing",
        "brief_note": "Five findings, computed in Python and phrased by the LLM. Any finding with a number that is not in the data is dropped.",
        "trend": "Monthly revenue (delivered orders, complete months)",
        "kpi": ["Revenue (BRL)", "Delivered orders", "Customers", "Avg review (of 5)", "Late deliveries"],
        "error": "Something went wrong",
        "limit": "The free model quota is used up for now. Please try again later.",
        "about": "Built on the Olist dataset: about 100k real orders from a Brazilian online store, 2016-2018.",
        "cap": "This demo allows {n} questions per visit, to share the free model quota. Run it locally for unlimited questions.",
    },
    "ar": {
        "title": "بصيرة · Basira",
        "sub": "محلل بيانات ذكي بفريق من الـ AI agents للتجارة الإلكترونية. اسأل بالعربي أو بالإنجليزي.",
        "lang": "لغة الواجهة",
        "examples": "جرّب سؤال",
        "ask_tab": "اسأل", "brief_tab": "الملخص", "how_tab": "كيف بتشتغل",
        "placeholder": "اسأل عن الطلبات، الإيرادات، الزبائن، التوصيل، التقييمات...",
        "thinking": "بصيرة عم تحلل...",
        "details": "كيف وصلت بصيرة لهاد الجواب",
        "steps": "خطوات الـ agents", "sql": "SQL", "method": "الطريقة", "facts": "الأرقام المحسوبة",
        "data": "جدول النتيجة", "download": "تنزيل CSV",
        "warn": "أرقام مش موجودة بالبيانات:",
        "brief_btn": "اعمل الملخص",
        "brief_note": "خمس ملاحظات محسوبة بـ Python ومكتوبة بالـ LLM. أي ملاحظة فيها رقم مش موجود بالبيانات بتنشال.",
        "trend": "الإيرادات الشهرية (الطلبات المُسلّمة، الأشهر الكاملة)",
        "kpi": ["الإيرادات (BRL)", "طلبات مُسلّمة", "الزبائن", "متوسط التقييم (من 5)", "توصيل متأخر"],
        "error": "صار خطأ",
        "limit": "خلص رصيد الموديل المجاني حالياً. جرّب كمان شوي.",
        "about": "مبني على بيانات Olist: حوالي 100 ألف طلب حقيقي من متجر إلكتروني برازيلي، 2016-2018.",
        "cap": "هاي النسخة التجريبية بتسمح بـ {n} أسئلة لكل زيارة، عشان الرصيد المجاني مشترك. شغّلها على جهازك بدون حد.",
    },
}

EXAMPLES = {
    "en": [
        "Which 5 categories bring the most revenue?",
        "Why did revenue drop in June 2018?",
        "Forecast revenue for the next 3 months",
        "Do late orders get worse review scores?",
    ],
    "ar": [
        "أي ولاية فيها أطول متوسط وقت توصيل؟",
        "ليش نزلت الإيرادات بشهر 2018-06؟",
        "توقعلي عدد الطلبات للشهور الجاية",
        "شو نسبة الزبائن اللي اشتروا أكثر من مرة؟",
    ],
}


# ------------------------------------------------------------------ cached back-end calls

@st.cache_resource(show_spinner="Preparing the data (first run only)...")
def data_ready() -> bool:
    from basira.data.bootstrap import ensure_data
    ensure_data()
    return True


# On the public demo the free model quota is shared, so each visitor gets a few questions.
# 0 (the default) means no limit, for local use.
MAX_QUESTIONS = int(os.getenv("BASIRA_MAX_QUESTIONS", "0"))

@st.cache_data(show_spinner=False)
def kpis() -> dict:
    from basira.insights.common import connect
    con = connect()
    rev, orders, customers = con.execute(
        "SELECT SUM(price), COUNT(DISTINCT order_id), COUNT(DISTINCT customer_unique_id) "
        "FROM sales WHERE order_status = 'delivered'"
    ).fetchone()
    score = con.execute(
        "SELECT AVG(r.review_score) FROM reviews r JOIN orders o USING (order_id) WHERE o.order_status = 'delivered'"
    ).fetchone()[0]
    late = con.execute(
        "SELECT 100.0 * AVG(CASE WHEN order_delivered_customer_date > order_estimated_delivery_date THEN 1 ELSE 0 END) "
        "FROM orders WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL"
    ).fetchone()[0]
    con.close()
    return {"revenue": rev, "orders": orders, "customers": customers, "score": score, "late": late}


@st.cache_data(show_spinner=False)
def months() -> pd.DataFrame:
    from basira.insights.common import complete_months
    return complete_months()


@st.cache_data(show_spinner=False, max_entries=200)
def ask(question: str) -> dict:
    """Answers are cached: the same question never spends the model quota twice."""
    from basira.graph import run
    state = run(question)
    return {k: state.get(k) for k in (
        "intent", "language", "sql", "method", "data", "facts", "answer", "ungrounded", "trace", "meta"
    )}


@st.cache_data(show_spinner=False)
def briefing(language: str) -> list[dict]:
    from basira.insights.auto_insights import write_insights
    return write_insights(language)


def friendly_error(exc: Exception, t: dict) -> str:
    text = str(exc)
    if "429" in text or "rate limit" in text.lower():
        return t["limit"]
    return f"{t['error']}: {type(exc).__name__}"


# ------------------------------------------------------------------ layout

with st.sidebar:
    lang = "ar" if st.radio("Language · اللغة", ["English", "العربية"], horizontal=True) == "العربية" else "en"
    t = T[lang]
    st.markdown(f"**{t['examples']}**")
    for q in EXAMPLES[lang]:
        if st.button(q, width="stretch"):
            st.session_state["pending"] = q
    st.divider()
    st.caption(t["about"])
    st.caption("[GitHub · shaimaa204/basira](https://github.com/shaimaa204/basira)")

data_ready()
st.title(t["title"])
st.markdown(f"<p class='basira-sub'>{t['sub']}</p>", unsafe_allow_html=True)

k = kpis()
cols = st.columns(5)
values = [f"{k['revenue'] / 1e6:.1f}M", f"{k['orders'] / 1e3:.1f}k", f"{k['customers'] / 1e3:.1f}k", f"{k['score']:.2f}", f"{k['late']:.1f}%"]
for col, label, value in zip(cols, t["kpi"], values, strict=True):
    col.metric(label, value)

ask_tab, brief_tab, how_tab = st.tabs([t["ask_tab"], t["brief_tab"], t["how_tab"]])


def render_answer(result: dict) -> None:
    st.markdown(result.get("answer") or "")
    fig = answer_chart(result)
    if fig is not None:
        st.plotly_chart(fig, width="stretch")
    if result.get("ungrounded"):
        st.warning(f"{t['warn']} {', '.join(result['ungrounded'])}")
    with st.expander(t["details"]):
        st.markdown(f"**{t['steps']}**")
        st.code("\n".join(result.get("trace") or []), language="text")
        if result.get("sql"):
            st.markdown(f"**{t['sql']}**")
            st.code(result["sql"], language="sql")
        elif result.get("method"):
            st.markdown(f"**{t['method']}**: {result['method']}")
        if result.get("facts"):
            st.markdown(f"**{t['facts']}**")
            st.markdown("\n".join(f"- {f}" for f in result["facts"]))
        data = result.get("data")
        if data is not None and len(data):
            st.markdown(f"**{t['data']}**")
            st.dataframe(data, width="stretch", hide_index=True)
            st.download_button(t["download"], data.to_csv(index=False).encode("utf-8"),
                               file_name="basira_result.csv", mime="text/csv",
                               key=f"dl-{id(result)}")
        seconds = (result.get("meta") or {}).get("seconds")
        if seconds:
            st.caption(f"{seconds}s")


with ask_tab:
    history = st.session_state.setdefault("history", [])
    for turn in history:
        with st.chat_message("user"):
            st.markdown(turn["question"])
        with st.chat_message("assistant"):
            if "error" in turn:
                st.error(turn["error"])
            else:
                render_answer(turn["result"])

    # The new question is answered, added to the history and the page reruns, so the
    # conversation always reads top to bottom with the input box below it.
    asked = sum(1 for turn in history if "result" in turn)
    if MAX_QUESTIONS and asked >= MAX_QUESTIONS:
        st.info(t["cap"].format(n=MAX_QUESTIONS))
        st.session_state.pop("pending", None)
        question = None
    else:
        question = st.chat_input(t["placeholder"]) or st.session_state.pop("pending", None)
    if question:
        try:
            with st.spinner(t["thinking"]):
                result = ask(question.strip())
            history.append({"question": question, "result": result})
        except Exception as exc:  # show a readable message instead of a stack trace
            history.append({"question": question, "error": friendly_error(exc, t)})
        st.rerun()

with brief_tab:
    st.plotly_chart(monthly_chart(months(), title=t["trend"]), width="stretch")
    st.caption(t["brief_note"])
    if st.button(t["brief_btn"], type="primary"):
        st.session_state[f"brief-{lang}"] = True
    if st.session_state.get(f"brief-{lang}"):
        try:
            with st.spinner(t["thinking"]):
                items = briefing(lang)
            for item in items:
                with st.container(border=True):
                    st.markdown(f"**{item.get('title', '')}**")
                    st.markdown(item.get("text", ""))
        except Exception as exc:
            st.error(friendly_error(exc, t))

with how_tab:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    start = readme.find("## How it works")
    end = readme.find("## Data")
    st.markdown(readme[start:end] if start >= 0 else readme)
