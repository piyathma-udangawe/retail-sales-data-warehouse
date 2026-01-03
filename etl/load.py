# etl/load.py
# -------------------------------------------------------
# Retail Sales Data Warehouse - LOAD (PostgreSQL)
# Loads: dim_date, dim_customer, dim_product, fact_sales
# Fixes: NA -> int conversion, column name mismatches, mapping ids -> surrogate keys
# -------------------------------------------------------

import os
import logging
from pathlib import Path
from typing import Dict, Any

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

# Reduce noisy SQL logs
logging.getLogger("sqlalchemy.engine").setLevel(logging.ERROR)

# -------------------------
# Config
# -------------------------
load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "retail_dw")
DB_USER = os.getenv("DB_USER", os.getenv("USER", "postgres"))
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

PROCESSED_DIR = Path("data/processed")

# -------------------------
# Engine
# -------------------------
def get_engine() -> Engine:
    url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    return create_engine(url, echo=False, hide_parameters=True)


# -------------------------
# Helpers
# -------------------------
def clean_cols(df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def ensure_col(df: pd.DataFrame, col: str, default: Any) -> None:
    if col not in df.columns:
        df[col] = default


def safe_int(s) -> pd.Series:
    # Pandas nullable integer: keeps <NA>
    return pd.to_numeric(s, errors="coerce").astype("Int64")


def safe_float(s) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def read_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, low_memory=False)
    return clean_cols(df)


def fetch_map(engine: Engine, sql: str) -> Dict[Any, Any]:
    with engine.connect() as conn:
        rows = conn.execute(text(sql)).fetchall()
    return {r[0]: r[1] for r in rows}


def load_df(table_name: str, df: pd.DataFrame, engine: Engine, chunksize: int = 5000) -> None:
    df.to_sql(
        table_name,
        engine,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=chunksize,
    )
    print(f"✅ Loaded {len(df):,} rows into {table_name}")


# -------------------------
# Build Dimensions
# -------------------------
def build_dim_date(path: Path) -> pd.DataFrame:
    df = read_csv(path)

    # Expected schema columns (as per your schema.sql)
    expected = [
        "date_key",
        "full_date",
        "year",
        "quarter",
        "month",
        "month_name",
        "day",
        "day_name",
        "week_of_year",
    ]
    for c in expected:
        ensure_col(df, c, None)

    # Types
    df["date_key"] = safe_int(df["date_key"])
    df["year"] = safe_int(df["year"])
    df["quarter"] = safe_int(df["quarter"])
    df["month"] = safe_int(df["month"])
    df["day"] = safe_int(df["day"])
    df["week_of_year"] = safe_int(df["week_of_year"])
    df["full_date"] = pd.to_datetime(df["full_date"], errors="coerce").dt.date

    df = df.dropna(subset=["date_key", "full_date"])
    df["date_key"] = df["date_key"].astype(int)
    df["year"] = df["year"].astype(int)
    df["quarter"] = df["quarter"].astype(int)
    df["month"] = df["month"].astype(int)
    df["day"] = df["day"].astype(int)
    df["week_of_year"] = df["week_of_year"].astype(int)

    df["month_name"] = df["month_name"].fillna("Unknown").astype(str)
    df["day_name"] = df["day_name"].fillna("Unknown").astype(str)

    df = df[expected].drop_duplicates(subset=["date_key"]).sort_values("date_key")
    return df


def build_dim_customer(path: Path) -> pd.DataFrame:
    df = read_csv(path)

    # Accept multiple possible names
    rename = {
        "customername": "customer_name",
        "name": "customer_name",
        "cust_name": "customer_name",
        "custid": "customer_id",
        "customerid": "customer_id",
        "cust_id": "customer_id",
    }
    df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})

    # Drop surrogate key column if present in CSV (DB generates it)
    for k in ["customer_key", "cust_key"]:
        if k in df.columns:
            df = df.drop(columns=[k])

    for c in ["customer_id", "customer_name", "city", "country"]:
        ensure_col(df, c, None)

    df["customer_id"] = df["customer_id"].astype(str)
    df["customer_name"] = df["customer_name"].fillna("Unknown").astype(str)
    df["city"] = df["city"].fillna("Unknown").astype(str)
    df["country"] = df["country"].fillna("Unknown").astype(str)

    df = df.dropna(subset=["customer_id"])
    df = df.drop_duplicates(subset=["customer_id"])

    return df[["customer_id", "customer_name", "city", "country"]]


def build_dim_product(path: Path) -> pd.DataFrame:
    df = read_csv(path)

    rename = {
        "productname": "product_name",
        "name": "product_name",
        "prod_name": "product_name",
        "productid": "product_id",
        "prodid": "product_id",
        "prod_id": "product_id",
        "unitprice": "unit_price",
        "price": "unit_price",
    }
    df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})

    # Drop surrogate key column if present in CSV (DB generates it)
    for k in ["product_key", "prod_key"]:
        if k in df.columns:
            df = df.drop(columns=[k])

    for c in ["product_id", "product_name", "category", "brand", "unit_price"]:
        ensure_col(df, c, None)

    df["product_id"] = df["product_id"].astype(str)
    df["product_name"] = df["product_name"].fillna("Unknown").astype(str)
    df["category"] = df["category"].fillna("Unknown").astype(str)
    df["brand"] = df["brand"].fillna("Unknown").astype(str)

    df["unit_price"] = safe_float(df["unit_price"]).fillna(0.0)

    df = df.dropna(subset=["product_id"])
    df = df.drop_duplicates(subset=["product_id"])

    # Ensure numeric for NUMERIC(12,2)
    df["unit_price"] = df["unit_price"].astype(float)

    return df[["product_id", "product_name", "category", "brand", "unit_price"]]


# -------------------------
# Build Fact
# -------------------------
def build_fact_sales(path: Path, engine: Engine) -> pd.DataFrame:
    df = read_csv(path)

    # Common name mismatches from your screenshots
    rename = {
        "invoice_no": "order_id",
        "invoice": "order_id",
        "orderid": "order_id",
        "total_sales": "sales_amount",
        "total": "sales_amount",
        "amount": "sales_amount",
        "qty": "quantity",
    }
    df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})

    # Ensure columns exist
    for c in ["order_id", "date_key", "customer_id", "product_id", "quantity", "sales_amount"]:
        ensure_col(df, c, None)

    # Clean types
    df["order_id"] = df["order_id"].astype(str)

    df["date_key"] = safe_int(df["date_key"])
    df["quantity"] = safe_int(df["quantity"]).fillna(0)
    df["sales_amount"] = safe_float(df["sales_amount"]).fillna(0.0)

    # Map customer_id/product_id -> surrogate keys
    cust_map = fetch_map(engine, "SELECT customer_id, customer_key FROM dim_customer;")
    prod_map = fetch_map(engine, "SELECT product_id, product_key FROM dim_product;")

    df["customer_id"] = df["customer_id"].astype(str)
    df["product_id"] = df["product_id"].astype(str)

    df["customer_key"] = df["customer_id"].map(cust_map)
    df["product_key"] = df["product_id"].map(prod_map)

    # ✅ Drop rows that failed mapping BEFORE casting to int (fixes your NA error)
    df = df.dropna(subset=["date_key", "customer_key", "product_key", "order_id"])

    # Business constraints
    df = df[df["quantity"] > 0]
    df = df[df["sales_amount"] >= 0]

    # Final casts (safe now because NA rows removed)
    df["date_key"] = df["date_key"].astype(int)
    df["customer_key"] = safe_int(df["customer_key"]).astype(int)
    df["product_key"] = safe_int(df["product_key"]).astype(int)
    df["quantity"] = df["quantity"].astype(int)
    df["sales_amount"] = df["sales_amount"].astype(float)

    return df[["order_id", "date_key", "product_key", "customer_key", "quantity", "sales_amount"]]


# -------------------------
# Validate
# -------------------------
def validate_counts(engine: Engine) -> None:
    q = """
    SELECT
      (SELECT COUNT(*) FROM dim_date)     AS dim_date,
      (SELECT COUNT(*) FROM dim_customer) AS dim_customer,
      (SELECT COUNT(*) FROM dim_product)  AS dim_product,
      (SELECT COUNT(*) FROM fact_sales)   AS fact_sales;
    """
    with engine.connect() as conn:
        row = conn.execute(text(q)).mappings().first()
    print("📊 Row counts:", dict(row))


# -------------------------
# Main
# -------------------------
def main() -> None:
    engine = get_engine()

    # 1) Clear tables (FK-safe) + reset serials
    with engine.begin() as conn:
        conn.execute(
            text("TRUNCATE fact_sales, dim_customer, dim_product, dim_date RESTART IDENTITY CASCADE;")
        )
    print("✅ Tables cleared")

    # 2) Build dimension dataframes
    dim_date = build_dim_date(PROCESSED_DIR / "dim_date.csv")
    dim_customer = build_dim_customer(PROCESSED_DIR / "dim_customer.csv")
    dim_product = build_dim_product(PROCESSED_DIR / "dim_product.csv")

    # 3) Load dimensions (dims first)
    load_df("dim_date", dim_date, engine, chunksize=5000)
    load_df("dim_customer", dim_customer, engine, chunksize=5000)
    load_df("dim_product", dim_product, engine, chunksize=5000)

    # 4) Build + load fact (after dims exist so mapping works)
    fact_sales = build_fact_sales(PROCESSED_DIR / "fact_sales.csv", engine)
    load_df("fact_sales", fact_sales, engine, chunksize=20000)

    # 5) Validate
    validate_counts(engine)
    print("\n✅✅ DATA WAREHOUSE LOAD COMPLETE ✅✅")


if __name__ == "__main__":
    main()
