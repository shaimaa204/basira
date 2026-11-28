# Basira (بصيرة) — AI Data Analyst

A multi-agent AI data analyst for e-commerce. Ask business questions in Arabic or English; Basira writes the SQL, runs it, reviews its own work, and explains the answer using only numbers that come from the data.

> Work in progress — Phase 2 done (multi-agent graph, Critic, grounding, benchmarks). Next: auto-insights, root-cause analysis, forecasting.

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
| Analyst | Writes DuckDB SQL from the schema, runs it in a read-only sandbox, fixes its own errors |
| Critic | Rule checks in code (empty results, missing delivered filter, 0%/100% percentages, averaging order-level values over item-level rows) + an LLM review of whether the SQL answers the question |
| Reporter | Explains the result. Totals, shares and growth are computed in Python and passed in as facts, so the LLM does no arithmetic |
| Grounding check | Every number in the answer must match the result table or the computed facts; otherwise the answer is rewritten |

### A real bug the Critic catches

Asked *"Which state has the longest average delivery time?"*, the first version averaged delivery days over the item-level `sales` view, so orders with many items counted several times. It answered **AP (28.22 days)**. The correct per-order answer is **RR (29.34 days)**. The Critic now rejects that query and the Analyst rewrites it on the `orders` table.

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

## Project structure

```text
basira/
├── ask.py              # command-line interface
├── basira/
│   ├── graph.py        # LangGraph wiring
│   ├── agents/         # router, analyst, critic, reporter
│   ├── facts.py        # numbers computed in code for the reporter
│   ├── grounding.py    # checks every number in the answer
│   ├── tools/          # read-only SQL runner
│   └── data/           # loading + schema description
├── eval/               # benchmark + evaluation runner
└── data/raw/           # Olist CSVs (not in git)
```
