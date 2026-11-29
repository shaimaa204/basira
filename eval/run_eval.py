"""Run the Basira benchmark and report accuracy, self-correction and grounding metrics.

    python -m eval.run_eval                  (dev set, all questions)
    python -m eval.run_eval q02 q06          (only some)
    python -m eval.run_eval --set holdout    (held-out test set)

A question counts as correct when the agent's result contains the gold result:
every gold column (matched by values, not by name) and, for ranked questions,
the gold rows in the same order at the top of the agent's result.
"""
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from basira import llm
from basira.config import DB_PATH
from basira.graph import run

HERE = Path(__file__).parent
SETS = {
    "dev": HERE / "benchmark.jsonl",      # questions we looked at while improving Basira
    "holdout": HERE / "holdout.jsonl",    # v1: used once for error analysis on 2026-11-26
    "holdout2": HERE / "holdout2.jsonl",  # v2: never used for tuning: the honest score
}
RESULTS_DIR = HERE / "results"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def _num_match(a: np.ndarray, b: np.ndarray) -> bool:
    """Equal within rounding; also accept the same value as a fraction vs a percentage."""
    for scale in (1, 100, 0.01):
        if np.allclose(a * scale, b, rtol=2e-3, atol=0.011):
            return True
    return False


def _column_values(s: pd.Series):
    if pd.api.types.is_bool_dtype(s):
        return None  # booleans can be labelled many ways (true/late/yes); skip them
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float).to_numpy()
    if pd.api.types.is_datetime64_any_dtype(s):
        return s.astype(str).str[:7].to_numpy()  # month level: '2018-01-01' and '2018-01' match
    values = s.astype(str).str.strip().str.lower()
    is_date = values.str.match(r"^\d{4}-\d{2}")
    values = values.where(~is_date, values.str[:7])
    return values.to_numpy()


def results_match(gold: pd.DataFrame, pred: pd.DataFrame | None, ordered: bool) -> bool:
    if pred is None or len(pred) < len(gold):
        return False
    if ordered:
        pred = pred.head(len(gold))
    elif len(pred) != len(gold):
        return False

    pred_cols = [_column_values(pred[c]) for c in pred.columns]
    for gc in gold.columns:
        g = _column_values(gold[gc])
        if g is None:
            continue
        found = False
        for p in pred_cols:
            if p is None or p.dtype.kind != g.dtype.kind and not (p.dtype.kind in "fiu" and g.dtype.kind in "fiu"):
                continue
            gv, pv = (g, p) if ordered else (np.sort(g), np.sort(p))
            if g.dtype.kind in "fiu":
                found = _num_match(pv.astype(float), gv.astype(float))
            else:
                found = bool((gv == pv).all())
            if found:
                break
        if not found:
            return False
    return True


class DailyLimitReached(Exception):
    pass


def _wait_seconds(message: str) -> float:
    """Read 'try again in 1m23.5s' / 'in 12.3s' from a Groq rate-limit message."""
    m = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?", message)
    if not m or not any(m.groups()):
        return 30.0
    h, mnt, s = (float(g) if g else 0.0 for g in m.groups())
    return h * 3600 + mnt * 60 + s


def run_with_rate_limit(question: str, max_waits: int = 3) -> dict:
    """Run one question; wait out per-minute limits, stop the run on daily limits."""
    for _ in range(max_waits + 1):
        try:
            return run(question)
        except Exception as exc:
            msg = str(exc)
            if "429" not in msg and "rate limit" not in msg.lower():
                raise
            if re.search(r"per day|\bTPD\b|\bRPD\b", msg):
                raise DailyLimitReached(msg) from exc
            wait = min(_wait_seconds(msg) + 2, 180)
            print(f"      rate limit: waiting {wait:.0f}s ...")
            time.sleep(wait)
    raise RuntimeError("Still rate-limited after several waits")


def main(ids: list[str], pause: float, qset: str = "dev") -> None:
    questions = [json.loads(line) for line in SETS[qset].read_text(encoding="utf-8").splitlines() if line.strip()]
    if ids:
        questions = [q for q in questions if q["id"] in ids]
    con = duckdb.connect(str(DB_PATH), read_only=True)

    rows, skipped = [], []
    for i, q in enumerate(questions):
        gold = con.execute(q["gold_sql"]).df()
        calls_before = llm.stats["calls"]
        tokens_before = llm.stats["prompt_tokens"] + llm.stats["completion_tokens"]
        start = time.perf_counter()
        try:
            state = run_with_rate_limit(q["question"])
            error = ""
        except DailyLimitReached as exc:
            print(f"\nDaily Groq limit reached at {q['id']}: {str(exc)[:200]}")
            skipped = [x["id"] for x in questions[i:]]
            break
        except Exception as exc:  # a real crash in our code: count it as a failure
            state, error = {}, f"{type(exc).__name__}: {exc}"
        if pause:
            time.sleep(pause)
        trace = state.get("trace", [])
        row = {
            "id": q["id"],
            "lang": q["lang"],
            "difficulty": q["difficulty"],
            "correct": results_match(gold, state.get("data"), q["ordered"]),
            "sql_attempts": state.get("sql_attempts", 0),
            "sql_errors_fixed": sum("failed" in t for t in trace if t.startswith("analyst")),
            "critic_rejections": sum("REJECTED" in t for t in trace),
            "ungrounded_first_draft": any("ungrounded" in t for t in trace if t.startswith("reporter: attempt 1")),
            "ungrounded_final": bool(state.get("ungrounded")),
            "answer_lang_ok": _lang_ok(state.get("answer", ""), q["lang"]),
            "llm_calls": llm.stats["calls"] - calls_before,
            "tokens": llm.stats["prompt_tokens"] + llm.stats["completion_tokens"] - tokens_before,
            "seconds": round(time.perf_counter() - start, 2),
            "sql": state.get("sql", ""),
            "error": error,
        }
        rows.append(row)
        mark = "PASS" if row["correct"] else "FAIL"
        print(f"{q['id']} [{q['lang']}/{q['difficulty']:<6}] {mark}  attempts={row['sql_attempts']} "
              f"critic_rejections={row['critic_rejections']} {row['seconds']}s  {q['question']}")
        if error:
            print(f"      error: {error[:150]}")

    if not rows:
        print("No questions were answered.")
        return
    df = pd.DataFrame(rows)
    mode = "WITHOUT critic" if (os.getenv("BASIRA_NO_CRITIC") or "").strip() == "1" else "with critic"
    print(f"\n=== Summary ({qset} set, {mode}) " + "=" * 24)
    if skipped:
        print(f"INCOMPLETE RUN: {len(skipped)} questions skipped (daily limit). "
              f"Run them later with:\n  python -m eval.run_eval --set {qset} {' '.join(skipped)}\n")
    print(f"Execution accuracy     : {df.correct.mean() * 100:.1f}%  ({df.correct.sum()}/{len(df)})")
    for col in ("difficulty", "lang"):
        print(f"  by {col:<10}: " + ", ".join(f"{k} {v * 100:.0f}%" for k, v in df.groupby(col).correct.mean().items()))
    print(f"SQL errors self-fixed  : {int(df.sql_errors_fixed.sum())}")
    print(f"Critic rejections      : {int(df.critic_rejections.sum())}")
    print(f"Ungrounded 1st drafts  : {int(df.ungrounded_first_draft.sum())} (caught and rewritten)")
    print(f"Ungrounded final       : {int(df.ungrounded_final.sum())}")
    print(f"Answer language correct: {df.answer_lang_ok.mean() * 100:.0f}%")
    print(f"Avg LLM calls / seconds: {df.llm_calls.mean():.1f} / {df.seconds.mean():.1f}s")
    print(f"Avg tokens per question: {df.tokens.mean():,.0f}  (total {df.tokens.sum():,})")

    RESULTS_DIR.mkdir(exist_ok=True)
    tag = "nocritic" if (os.getenv("BASIRA_NO_CRITIC") or "").strip() == "1" else "critic"
    out = RESULTS_DIR / f"run_{datetime.now():%Y%m%d_%H%M%S}_{qset}_{tag}.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\nSaved details to {out}")


def _lang_ok(answer: str, lang: str) -> bool:
    arabic = sum("؀" <= ch <= "ۿ" for ch in answer)
    latin = sum(ch.isascii() and ch.isalpha() for ch in answer)
    return arabic > latin if lang == "ar" else latin > arabic


if __name__ == "__main__":
    args = sys.argv[1:]
    pause = 3.0
    if "--pause" in args:  # seconds to wait between questions, to stay under per-minute limits
        k = args.index("--pause")
        pause = float(args[k + 1])
        args = args[:k] + args[k + 2:]
    qset = "dev"
    if "--set" in args:  # dev (default), holdout or holdout2
        k = args.index("--set")
        qset = args[k + 1]
        args = args[:k] + args[k + 2:]
    main(args, pause, qset)
