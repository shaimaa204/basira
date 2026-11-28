"""Check that every number in the answer comes from the result table or the computed facts."""
import re

import numpy as np
import pandas as pd

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")
NUMBER = re.compile(r"\d{1,3}(?:[ ,  ]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
MULTIPLIERS = {
    "million": 1e6, "مليون": 1e6, "m": 1e6,
    "thousand": 1e3, "ألف": 1e3, "الف": 1e3, "k": 1e3,
    "billion": 1e9, "مليار": 1e9,
}


def extract_numbers(text: str) -> list[tuple[str, float]]:
    text = text.translate(ARABIC_DIGITS)
    found = []
    for m in NUMBER.finditer(text):
        raw = m.group(0)
        value = float(re.sub(r"[ ,  ]", "", raw))
        after = text[m.end(): m.end() + 10].strip().lower()
        for word, mult in MULTIPLIERS.items():
            if after.startswith(word) and (len(word) > 1 or not after[1:2].isalpha()):
                value *= mult
                break
        found.append((raw, value))
    return found


def _allowed_values(df: pd.DataFrame | None, facts: list[str], question: str) -> np.ndarray:
    values = [v for _, v in extract_numbers(" ".join(facts) + " " + question)]
    if df is not None:
        for col in df.columns:
            s = df[col]
            if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
                values.extend(s.dropna().astype(float).abs().tolist())
            else:
                values.extend(v for _, v in extract_numbers(" ".join(map(str, s.head(200)))))
    return np.array(values, dtype=float) if values else np.array([0.0])


def ungrounded_numbers(answer: str, df: pd.DataFrame | None, facts: list[str], question: str) -> list[str]:
    allowed = _allowed_values(df, facts, question)
    bad = []
    for raw, value in extract_numbers(answer):
        if value <= 31 and float(value).is_integer():
            continue  # small counts like "top 5", days of the month
        if 1900 <= value <= 2100 and float(value).is_integer():
            continue  # years
        close = np.isclose(allowed, value, rtol=0.006, atol=0.01)
        if not close.any():
            bad.append(raw)
    return bad
