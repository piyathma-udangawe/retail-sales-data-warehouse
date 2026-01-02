import pandas as pd
from pathlib import Path

RAW_FILE = Path("data/raw/online_retail.xlsx")

def extract() -> pd.DataFrame:
    if not RAW_FILE.exists():
        raise FileNotFoundError(f"Raw file not found: {RAW_FILE}")

    df = pd.read_excel(RAW_FILE)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    print(" Extracted rows:", len(df))
    print(" Columns:", df.columns.tolist())
    print(" Sample:")
    print(df.head(3))
    return df

if __name__ == "__main__":
    extract()
