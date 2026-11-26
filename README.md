# Basira (بصيرة) — AI Data Analyst

A multi-agent AI data analyst for e-commerce. Ask business questions in Arabic or English; Basira writes the SQL, runs it, reviews its own work, and explains the answer using only numbers that come from the data.

> Work in progress — Phase 2: multi-agent graph, Critic, and benchmark.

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
| Router | Detects the language in code (never guessed by the LLM) and whether the question is about the data |
| Analyst | Writes DuckDB SQL from the schema, runs it in a read-only sandbox, fixes its own errors |
| Critic | Rule checks in code (empty results, averaging order-level values over item-level rows) + an LLM review of whether the SQL answers the question |
| Reporter | Explains the result. Totals, shares and growth are computed in Python and passed in as facts, so the LLM does no arithmetic |
| Grounding check | Every number in the answer must match the result table or the computed facts; otherwise the answer is rewritten |

### A real bug the Critic catches

Asked *"Which state has the longest average delivery time?"*, the first version averaged delivery days over the item-level `sales` view, so orders with many items counted several times. It answered **AP (28.22 days)**. The correct per-order answer is **RR (29.34 days)**. The Critic now rejects that query and the Analyst rewrites it on the `orders` table.

## Evaluation

Two question sets, Arabic and English, easy to hard, each with hand-written gold SQL. A question passes when Basira's result contains the gold result.

- `eval/benchmark.jsonl` (dev, 15 questions): used while improving Basira.
- `eval/holdout.jsonl` (holdout, 15 questions): never used for tuning. This is the honest score.

Business definitions shared by the agents and the benchmark:
- Order-based metrics (revenue, orders, payments, reviews, delivery) count only delivered orders.
- "State" means the customer's state unless the question is about sellers.
- Revenue = sum of item prices (freight excluded).

The first benchmark run exposed that four gold queries ignored the delivered-only rule the agents follow. Those gold queries were corrected; the remaining real error (revenue by seller state instead of customer state) led to the "state" rule.

```bat
python -m eval.run_eval
python -m eval.run_eval --set holdout

set "BASIRA_NO_CRITIC=1"
python -m eval.run_eval --set holdout
set "BASIRA_NO_CRITIC="
```

Metrics reported: execution accuracy (overall, by difficulty, by language), SQL errors self-fixed, Critic rejections, ungrounded numbers caught, answer-language accuracy, LLM calls and latency per question.

| Setup | Dev set | Holdout set |
| --- | --- | --- |
| Without Critic | _to be measured_ | _to be measured_ |
| With Critic | 100% (15/15) | _to be measured_ |

Model: `openai/gpt-oss-120b` on Groq. Reasoning effort is `medium` for the Analyst and Critic and `low` elsewhere, to stay inside the free daily token limit.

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
