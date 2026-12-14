"""Anonymize the pharmacy chain's monthly reports.

Reads the original Excel files from db/raw/ (never committed to GitHub),
keeps one full-month file per month for inventory and for sales,
removes everything that identifies the brand, the chain or the prices,
and saves three anonymized tables to db/data/:

    stores.parquet     store_id, store_name, region, city
    inventory.parquet  store_id, month, units   (stock at month end)
    sales.parquet      store_id, month, units   (units sold in the month)

Run from the repository root:  uv run python db/anonymize.py
"""

import re
import unicodedata
from pathlib import Path

import pandas as pd

RAW = Path(__file__).parent / "raw"
OUT = Path(__file__).parent / "data"


def clean_name(text):
    """'IBAGUÉ ' -> 'IBAGUE': upper case, no accents, no extra spaces."""
    text = unicodedata.normalize("NFKD", str(text).strip().upper())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    fixes = {"VILLA MARIA": "VILLAMARIA", "BOGOTA D.C.": "BOGOTA", "CENTRO ORIENTE": "CENTRO"}
    return fixes.get(text, text)


def month_from_filename(name):
    """'..._Farma_2026_11_Cierre_(coma).xlsx' -> '2026-11'."""
    match = re.search(r"Farma_(\d{4})_(\d{1,2})", name)
    year, month = match.group(1), int(match.group(2))
    return f"{year}-{month:02d}"


def is_full_month(name):
    """Skip mid-month files: '1Q' (first fortnight) and '_A_' (partial)."""
    return "1Q" not in name and "_A_" not in name


def pick_files(prefix):
    """For each month keep the full-month file with the most rows."""
    best = {}
    for path in sorted(RAW.glob(f"{prefix}*.xlsx")):
        if not is_full_month(path.name):
            continue
        month = month_from_filename(path.name)
        rows = len(pd.read_excel(path))
        if month not in best or rows > best[month][1]:
            best[month] = (path, rows)
    return {month: path for month, (path, rows) in sorted(best.items())}


def load_inventory():
    frames = []
    for month, path in pick_files("Inventario").items():
        df = pd.read_excel(path)
        df = df.rename(columns={
            "codigo_sucursal": "code", "regiong": "region",
            "ciudad": "city", "cant_udm_cedi": "units",
        })
        df["month"] = month
        frames.append(df[["code", "region", "city", "month", "units"]])
    return pd.concat(frames, ignore_index=True)


def load_sales():
    frames = []
    for month, path in pick_files("Rotacion").items():
        df = pd.read_excel(path)
        df = df[df["Canal"] == "Comercial"]  # drop institutional / consignment
        df = df.rename(columns={
            "Sucursal": "code", "regiong": "region",
            "ciudad": "city", "Cantidad_cedi": "units",
        })
        df["month"] = month
        frames.append(df[["code", "region", "city", "month", "units"]])
    return pd.concat(frames, ignore_index=True)


def main():
    inventory = load_inventory()
    sales = load_sales()
    print("Inventory months:", inventory["month"].nunique(),
          "| Sales months:", sales["month"].nunique())

    # One row per store with its latest region and city
    both = pd.concat([inventory, sales]).sort_values("month")
    stores = both.groupby("code").last()[["region", "city"]].reset_index()
    stores = stores[stores["code"] != 0]

    # Replace the chain's store codes with new ids and neutral names
    stores = stores.sort_values("code").reset_index(drop=True)
    stores["store_id"] = range(1, len(stores) + 1)
    stores["store_name"] = [f"FARMACIA_{i:04d}" for i in stores["store_id"]]
    stores["city"] = stores["city"].map(clean_name)
    stores["region"] = stores["region"].map(clean_name)
    new_id = dict(zip(stores["code"], stores["store_id"]))

    def to_store_month(df):
        df = df[df["code"].isin(new_id)].copy()
        df["store_id"] = df["code"].map(new_id)
        return df.groupby(["store_id", "month"], as_index=False)["units"].sum()

    inventory = to_store_month(inventory)
    sales = to_store_month(sales)

    OUT.mkdir(exist_ok=True)
    stores[["store_id", "store_name", "region", "city"]].to_parquet(OUT / "stores.parquet", index=False)
    inventory.to_parquet(OUT / "inventory.parquet", index=False)
    sales.to_parquet(OUT / "sales.parquet", index=False)
    print(f"Saved {len(stores)} stores, {len(inventory)} inventory rows, {len(sales)} sales rows")


if __name__ == "__main__":
    main()
