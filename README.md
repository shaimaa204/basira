# Basira (بصيرة) — AI Data Analyst

A multi-agent AI data analyst for e-commerce. Ask business questions in Arabic or English; Basira writes the SQL, runs it, reviews its own work, and explains the answer using only numbers that come from the data.

**Live demo: [basira-analyst.streamlit.app](https://basira-analyst.streamlit.app)**: ask in Arabic or English (15 questions per visit on the free tier).

## How it works

```text
question ─► Router ─► Analyst ──(SQL error: fix and retry)──► Analyst
                         │
                         ▼
                       Critic ──(rejected: retry with feedback)──► Analyst
                         │ approved
                         ▼
                      Reporter ──(number not in the data: rewrite)──► Reporter ─► answer
```

| Agent | Job |
| --- | --- |
| Router | Detects the language in code (never guessed by the LLM); sends questions about store concepts straight to the Analyst and asks the LLM only about the rest |
| Analyst | Writes DuckDB SQL from the schema, runs it in a sandbox (one SELECT statement, read-only database, no access to files outside it), fixes its own errors |
| Critic | Rule checks in code (empty results, missing delivered filter, 0%/100% percentages, averaging order-level values over item-level rows) + an LLM review of whether the SQL answers the question |
| Analysis | Runs the code-based analyses (insights, root cause, forecast); the LLM only extracts the metric, month and horizon |
| Reporter | Explains the result. Totals, shares and growth are computed in Python and passed in as facts, so the LLM does no arithmetic |
| Grounding check | Every number in the answer must match the result table or the computed facts; otherwise the answer is rewritten |

### A real bug the Critic catches

Asked *"Which state has the longest average delivery time?"*, the first version averaged delivery days over the item-level `sales` view, so orders with many items counted several times. It answered **AP (28.22 days)**. The correct per-order answer is **RR (29.34 days)**. The Critic now rejects that query and the Analyst rewrites it on the `orders` table.

## Beyond questions: insights, root causes, forecasts

The Router recognises three kinds of request that are answered by analysis code instead of a single SQL query. In all three, every number is computed in Python; the LLM only reads the request and writes the explanation, and the grounding check still applies.

| Ask | Example | What runs |
| --- | --- | --- |
| Briefing | `python ask.py --insights` · "What should I know about the store?" | Ten candidate findings computed in code (growth, peak month, concentration, late deliveries vs reviews, slowest states, category movers, repeat customers, freight burden, payments, data coverage). The LLM picks and phrases the top five; any insight with an invented number is dropped. |
| Why did it change? | "Why did revenue drop in June 2018?" · "ليش نزلت المبيعات بشهر 6 سنة 2018؟" | Exact decomposition of the change: volume (number of orders) vs value (average order value), then the segments that contributed most by category, customer state and seller state, plus segments that moved against the trend. |
| Forecast | "Forecast revenue for the next 3 months" | Four candidate models (naive, moving average, exponential smoothing, damped trend) compared by rolling backtest; the best one forecasts, with an approximate 95% range and its backtest error next to the naive baseline. |

Example: June 2018 revenue fell 121,466.83 BRL (-12.4%) vs May. 78% of the fall came from fewer orders and 22% from a lower average order value. By customer state, SP accounts for 69% of the drop.

**Data coverage matters.** The data has very few orders in late 2016 and stops on 2018-10-17, so September and October 2018 look like a collapse. All three analyses use only the run of complete months (2017-01 to 2018-08) and refuse to compare incomplete ones.

**An honest forecast.** The first version used a trend model only. Its backtest on the last 3 months was worse than simply repeating last month (16.7% vs 14.5% error), because it extrapolated 2017's fast growth into a flatter 2018. Model choice now goes through a rolling backtest over four origins: the damped trend wins for revenue (9.6% vs 10.8% naive) and simple smoothing wins for orders (6.5% vs 7.0%). Twenty months are too few to learn yearly seasonality, and the forecast says so.

## Tests

```bat
python -m pytest -q
```

36 tests, none of which call the LLM or need an API key:
- **SQL safety:** only single SELECT queries run, and LLM-written SQL cannot read files on the server (e.g. `read_text('.env')`).
- **Critic rules:** each code check, including the item-level averaging bug described above.
- **Grounding:** number extraction (Arabic digits, "million"/"مليون") and flagging of invented numbers.
- **Analyses:** root cause parts add up, incomplete months are refused, the forecast beats the naive baseline in backtest.

Tests that need the database are skipped until it exists (`python -m basira.data.bootstrap`). GitHub Actions runs `ruff check .` and the full suite on every push and pull request.

## Evaluation

Three question sets, Arabic and English, easy to hard, each with hand-written gold SQL. A question passes when Basira's result contains the gold result.

| Set | Questions | Role |
| --- | --- | --- |
| `eval/benchmark.jsonl` (dev) | 15 | Used while improving Basira |
| `eval/holdout.jsonl` (holdout v1) | 15 | Run once, then used for error analysis |
| `eval/holdout2.jsonl` (holdout v2) | 20 | Never used for tuning: the honest score |

Business definitions shared by the agents and the benchmark:
- Order-based metrics (revenue, orders, payments, reviews, delivery) count only delivered orders.
- "State" means the customer's state unless the question is about sellers.
- Revenue = sum of item prices (freight excluded).

```bat
python -m eval.run_eval --set holdout2
set "BASIRA_NO_CRITIC=1"
python -m eval.run_eval --set holdout2
set "BASIRA_NO_CRITIC="
```

### Results

**Headline (holdout v2, never used for tuning, `gpt-oss-120b`): the Critic raises execution accuracy from 75% to 90%, and on hard questions from 40% to 80%, for 21% more tokens.**

| Date | Model | Set | Without Critic | With Critic |
| --- | --- | --- | --- | --- |
| 2026-11-28 | gpt-oss-120b | holdout v2 (20) | 75.0% (15/20) · hard 40% · 3.0k tokens/q · 11.5 s/q | **90.0% (18/20)** · hard 80% · 3.6k tokens/q · 19.0 s/q |
| 2026-11-26 | gpt-oss-20b | holdout v1 (15) | 86.7% (13/15) · 3.0k tokens/q | 86.7% (13/15) · 4.4k tokens/q |
| 2026-11-26 | gpt-oss-120b | dev (15) | not measured | 100% (15/15) |

On holdout v2 the Critic rejected the first query for two hard questions (category with the best average review, seller state with the longest delivery) and both retries were correct. Without it, three hard or medium questions failed.

The two remaining failures were the same in both runs and were not SQL errors: the Router classified two valid English questions (review score of late orders, days delivered before the estimate) as out of scope, so no query was written. The Router now routes questions that mention store concepts (orders, reviews, delivery, revenue...) straight to the Analyst without an LLM call, and the LLM is only asked about questions with none of those words, with "data" as the default when in doubt. The 90% above was measured before this fix; a new holdout set is needed to measure its effect.

### What the first holdout run taught us

Same accuracy with and without the Critic, but different failures:
- **Critic helped:** without it, the Analyst forgot the delivered-orders filter on "total revenue in 2018". The Critic rejected it and the retry was correct.
- **Critic missed:** a percentage query applied its condition before dividing, so the result was exactly 100%. The LLM reviewer approved it.
- **Benchmark flaw:** "which day has the most delivered orders" was ambiguous (purchase day vs delivery day). The question was reworded.

Changes made after this analysis, all general rather than tuned to one question: two new code checks in the Critic (a percentage of exactly 0% or 100%; a missing delivered-orders filter). All 50 gold queries pass the checks, and the checks still catch the original item-level averaging bug. Because holdout v1 informed these changes, it is no longer a clean test; holdout v2 is.

## Data

[Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce): about 100k real orders (2016–2018) across 9 related tables. Released by Olist under the MIT license ([github.com/olist/work-at-olist-data](https://github.com/olist/work-at-olist-data)).

## Setup (Windows)

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Put your Groq API key in `.env`, put the 9 Olist CSV files in `data\raw`, then:

```bat
python -m basira.data.load
python -m basira.data.schema
python ask.py --trace "Which state has the longest average delivery time?"
```

Web interface:

```bat
streamlit run app/streamlit_app.py
```

The app has a chat in Arabic or English (each answer with a chart, the SQL or method, the computed facts, the agent steps and a CSV download), a briefing tab with the auto-insights, and KPI tiles computed in code. Answers are cached, so a repeated question does not spend the model quota again.

## Run with Docker

```bash
docker build -t basira .
docker run -p 8501:8501 -e GROQ_API_KEY=your_key basira
```

The image downloads the Olist data and builds the database at build time (`python -m basira.data.bootstrap`), so the container starts ready. The live demo runs on Streamlit Community Cloud, deployed straight from this repository: every push to `main` redeploys it, and the data is downloaded and built on first start. (`deploy/huggingface/` holds an alternative Docker Space setup; Hugging Face now requires a paid account for Docker Spaces.) On the public demo each visitor gets 15 questions (`BASIRA_MAX_QUESTIONS`), so the shared free model quota lasts; locally there is no limit, and repeated questions are served from a cache.

## Project structure

```text
basira/
├── ask.py              # command-line interface
├── basira/
│   ├── graph.py        # LangGraph wiring
│   ├── agents/         # router, analyst, critic, reporter
│   ├── insights/       # auto-insights, root cause, forecasting (pure Python)
│   ├── facts.py        # numbers computed in code for the reporter
│   ├── grounding.py    # checks every number in the answer
│   ├── tools/          # sandboxed SQL runner
│   └── data/           # loading + schema description
├── app/                # Streamlit web interface
├── eval/               # benchmark + evaluation runner
├── tests/              # pytest suite (no LLM needed)
└── data/raw/           # Olist CSVs (not in git)
```
