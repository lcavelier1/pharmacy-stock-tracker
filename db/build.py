"""Build the DuckDB database from the files in db/data/.

Tables:
    stores      one row per pharmacy (anonymized), with region and city
    inventory   units in stock per store at the end of each month
    sales       units sold per store in each month
    population  DANE 2025 population per city (real public data)

Keys: stores.store_id -> inventory.store_id and sales.store_id
      stores.city     -> population.city

Run from the repository root:  uv run python db/build.py
"""

from pathlib import Path

import duckdb

DB_DIR = Path(__file__).parent
DATA = DB_DIR / "data"
DB_PATH = DB_DIR / "database.duckdb"


def build():
    DB_PATH.unlink(missing_ok=True)
    con = duckdb.connect(str(DB_PATH))

    con.execute("""
        CREATE TABLE stores (
            store_id   INTEGER PRIMARY KEY,
            store_name VARCHAR NOT NULL,
            region     VARCHAR NOT NULL,
            city       VARCHAR NOT NULL
        )""")
    con.execute("""
        CREATE TABLE inventory (
            store_id INTEGER REFERENCES stores(store_id),
            month    VARCHAR NOT NULL,
            units    INTEGER NOT NULL,
            PRIMARY KEY (store_id, month)
        )""")
    con.execute("""
        CREATE TABLE sales (
            store_id INTEGER REFERENCES stores(store_id),
            month    VARCHAR NOT NULL,
            units    INTEGER NOT NULL,
            PRIMARY KEY (store_id, month)
        )""")
    con.execute("""
        CREATE TABLE population (
            city            VARCHAR PRIMARY KEY,
            department      VARCHAR,
            population_2025 INTEGER NOT NULL
        )""")

    con.execute("INSERT INTO stores SELECT store_id, store_name, region, city FROM read_parquet(?)",
                [str(DATA / "stores.parquet")])
    con.execute("INSERT INTO inventory SELECT store_id, month, units FROM read_parquet(?)",
                [str(DATA / "inventory.parquet")])
    con.execute("INSERT INTO sales SELECT store_id, month, units FROM read_parquet(?)",
                [str(DATA / "sales.parquet")])
    con.execute("INSERT INTO population SELECT city, department, population_2025 FROM read_csv(?, header=true)",
                [str(DATA / "population.csv")])

    for table in ["stores", "inventory", "sales", "population"]:
        count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {count} rows")

    matched = con.execute("""
        SELECT COUNT(DISTINCT s.city)
        FROM stores s JOIN population p ON s.city = p.city
    """).fetchone()[0]
    total = con.execute("SELECT COUNT(DISTINCT city) FROM stores").fetchone()[0]
    print(f"Cities with population data: {matched} of {total}")
    con.close()


if __name__ == "__main__":
    build()
