import pandas as pd
from pathlib import Path

RAW_FILE = Path("data/raw/online_retail.xlsx")
OUT_DIR = Path("data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def transform() -> dict:
    # Load
    df = pd.read_excel(RAW_FILE)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    # ---- Basic cleaning ----
    # remove rows with missing important fields
    df = df.dropna(subset=["invoiceno", "stockcode", "description", "invoicedate", "quantity", "unitprice", "country"])

    # customerid can be missing in this dataset, keep for now but we’ll drop for customer dimension
    # remove cancellations (InvoiceNo starts with 'C')
    df = df[~df["invoiceno"].astype(str).str.startswith("C")]

    # remove negative or zero values
    df = df[(df["quantity"] > 0) & (df["unitprice"] > 0)]

    # create total_sales
    df["total_sales"] = df["quantity"] * df["unitprice"]

    # create date column
    df["invoice_date"] = pd.to_datetime(df["invoicedate"]).dt.date

    print("✅ Cleaned rows:", len(df))

    # ---- DIMENSIONS ----
    # dim_date
    date_df = pd.DataFrame({"full_date": pd.to_datetime(df["invoice_date"].unique())})
    date_df["date_key"] = date_df["full_date"].dt.strftime("%Y%m%d").astype(int)
    date_df["year"] = date_df["full_date"].dt.year
    date_df["quarter"] = date_df["full_date"].dt.quarter
    date_df["month"] = date_df["full_date"].dt.month
    date_df["month_name"] = date_df["full_date"].dt.strftime("%B")
    date_df["day"] = date_df["full_date"].dt.day
    date_df["day_name"] = date_df["full_date"].dt.strftime("%A")
    date_df["week_of_year"] = date_df["full_date"].dt.isocalendar().week.astype(int)
    date_df = date_df[["date_key","full_date","year","quarter","month","month_name","day","day_name","week_of_year"]]
    date_df = date_df.sort_values("date_key")

    # dim_customer (only rows with customerid)
    customer_df = df.dropna(subset=["customerid"]).copy()
    customer_df["customerid"] = customer_df["customerid"].astype(int)
    dim_customer = customer_df[["customerid", "country"]].drop_duplicates()
    dim_customer = dim_customer.rename(columns={"customerid": "customer_key"})

    # dim_product
    dim_product = df[["stockcode", "description"]].drop_duplicates()
    dim_product = dim_product.rename(columns={"stockcode": "product_key", "description": "product_name"})

    # ---- FACT TABLE ----
    # make date_key for joining
    df["date_key"] = pd.to_datetime(df["invoice_date"]).dt.strftime("%Y%m%d").astype(int)

    # customer_key
    df["customer_key"] = df["customerid"]
    # some are NaN -> keep as null in fact
    # product_key
    df["product_key"] = df["stockcode"]

    fact_sales = df[[
        "invoiceno",
        "date_key",
        "customer_key",
        "product_key",
        "quantity",
        "unitprice",
        "total_sales",
        "country"
    ]].copy()

    fact_sales = fact_sales.rename(columns={"invoiceno": "invoice_no"})

    # ---- SAVE OUTPUTS ----
    date_path = OUT_DIR / "dim_date.csv"
    customer_path = OUT_DIR / "dim_customer.csv"
    product_path = OUT_DIR / "dim_product.csv"
    fact_path = OUT_DIR / "fact_sales.csv"

    date_df.to_csv(date_path, index=False)
    dim_customer.to_csv(customer_path, index=False)
    dim_product.to_csv(product_path, index=False)
    fact_sales.to_csv(fact_path, index=False)

    print(" Saved:", date_path)
    print(" Saved:", customer_path)
    print(" Saved:", product_path)
    print(" Saved:", fact_path)

    return {
        "dim_date": date_df,
        "dim_customer": dim_customer,
        "dim_product": dim_product,
        "fact_sales": fact_sales,
    }

if __name__ == "__main__":
    transform()
