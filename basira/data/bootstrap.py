"""Make sure the data is ready: download the Olist CSVs if missing, build the database
and the schema description. Safe to run many times; it only does what is missing.

    python -m basira.data.bootstrap

Used by the Docker image and the hosted demo, where there is no manual setup step.
"""
import urllib.request

from basira.config import DB_PATH, RAW_DIR, SCHEMA_PATH, TABLES

# Olist publishes the dataset under the MIT license in this repository
SOURCE = "https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets/"


def download_missing() -> list[str]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    fetched = []
    for name in TABLES:
        target = RAW_DIR / name
        if target.exists() and target.stat().st_size > 0:
            continue
        print(f"downloading {name} ...")
        tmp = target.with_suffix(".part")
        urllib.request.urlretrieve(SOURCE + name, tmp)
        tmp.replace(target)
        fetched.append(name)
    return fetched


def ensure_data() -> None:
    download_missing()
    if not DB_PATH.exists():
        from basira.data.load import load_all
        load_all()
    if not SCHEMA_PATH.exists():
        from basira.data.schema import describe
        SCHEMA_PATH.write_text(describe(), encoding="utf-8")


if __name__ == "__main__":
    ensure_data()
    print("data ready")
