# Basira (بصيرة) — AI Data Analyst

A multi-agent AI data analyst for e-commerce. Ask business questions in Arabic or English and Basira writes the SQL and Python, checks its own numbers, and explains the answer with charts and reports.

> Work in progress — Phase 1: data foundation.

## Data

[Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce): about 100k real orders (2016–2018) across 9 related tables. Released by Olist under the MIT license ([github.com/olist/work-at-olist-data](https://github.com/olist/work-at-olist-data)).

## Setup (Windows)

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Put the 9 Olist CSV files in `data\raw`, then build the database:

```bat
python -m basira.data.load
python -m basira.data.schema
```

## Project structure

```text
basira/
├── app/            # Streamlit UI (coming next)
├── basira/
│   ├── agents/     # router, analyst, critic, visualizer, reporter
│   ├── tools/      # sql runner, python sandbox, charts
│   ├── data/       # loading + schema description
│   └── config.py
├── data/raw/       # Olist CSVs (not in git)
├── eval/           # benchmark questions + evaluation
└── tests/
```
