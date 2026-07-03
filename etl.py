"""
Cleans up messy Y&T Paws booking export data and loads it into SQLite,
plus writes two summary reports (monthly revenue, revenue by category).

Run: python etl.py
Needs: pandas
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RAW_CSV = BASE_DIR / "data" / "raw_bookings.csv"
OUTPUT_DIR = BASE_DIR / "output"
CLEAN_CSV = OUTPUT_DIR / "clean_bookings.csv"
DB_PATH = OUTPUT_DIR / "ytpaws_clean.db"
MONTHLY_SUMMARY_CSV = OUTPUT_DIR / "monthly_revenue_summary.csv"
CATEGORY_SUMMARY_CSV = OUTPUT_DIR / "category_revenue_summary.csv"

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("ytpaws_etl")


def extract(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str)
    log.info("read %d rows from %s", len(df), path.name)
    return df


def _parse_amount(value):
    # handles '$65.00', blank strings, and NaN
    if pd.isna(value):
        return None
    cleaned = str(value).strip().replace("$", "")
    if cleaned == "":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_date(value):
    # raw export mixes three date formats, so just try each one
    if pd.isna(value):
        return None
    value = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%b %d, %Y"):
        try:
            return pd.to_datetime(value, format=fmt)
        except ValueError:
            continue
    return pd.to_datetime(value, errors="coerce", dayfirst=True)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    for col in ["customer_name", "pet_name", "service_category", "status"]:
        df[col] = df[col].astype(str).str.strip()
    df["status"] = df["status"].str.title()

    df["amount"] = df["amount"].apply(_parse_amount)
    df["booking_date"] = df["booking_date"].apply(_parse_date)

    before = len(df)
    df = df.drop_duplicates(subset="booking_id", keep="first")
    log.info("dropped %d duplicate booking_id rows", before - len(df))

    missing = df["amount"].isna().sum()
    df["amount"] = df.groupby("service_category")["amount"].transform(lambda s: s.fillna(s.median()))
    log.info("filled %d missing amounts with category median", missing)

    unparsable = df["booking_date"].isna().sum()
    if unparsable:
        log.warning("dropping %d rows with a date I couldn't parse", unparsable)
    df = df.dropna(subset=["booking_date"])

    return df.reset_index(drop=True)


def transform(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["month"] = df["booking_date"].dt.to_period("M").astype(str)
    df["is_paid_status"] = df["status"].isin(["Completed", "Confirmed"])
    return df


def load(df: pd.DataFrame) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    df.to_csv(CLEAN_CSV, index=False)

    conn = sqlite3.connect(DB_PATH)
    df.to_sql("bookings_clean", conn, if_exists="replace", index=False)

    paid = df[df["status"] == "Completed"]

    monthly = (
        paid.groupby("month")["amount"]
        .agg(num_bookings="count", total_revenue="sum")
        .reset_index()
        .sort_values("month")
    )
    monthly.to_csv(MONTHLY_SUMMARY_CSV, index=False)
    monthly.to_sql("monthly_revenue_summary", conn, if_exists="replace", index=False)

    category = (
        paid.groupby("service_category")["amount"]
        .agg(num_bookings="count", total_revenue="sum", avg_revenue="mean")
        .reset_index()
        .sort_values("total_revenue", ascending=False)
    )
    category["avg_revenue"] = category["avg_revenue"].round(2)
    category.to_csv(CATEGORY_SUMMARY_CSV, index=False)
    category.to_sql("category_revenue_summary", conn, if_exists="replace", index=False)

    conn.commit()
    conn.close()
    log.info("wrote clean data + 2 summary reports to output/")


def main():
    raw = extract(RAW_CSV)
    cleaned = clean(raw)
    transformed = transform(cleaned)
    load(transformed)

    print(f"\nraw rows in:  {len(raw)}")
    print(f"clean rows:   {len(transformed)}")
    print(f"completed revenue: ${transformed.loc[transformed['status'] == 'Completed', 'amount'].sum():.2f}")


if __name__ == "__main__":
    main()
