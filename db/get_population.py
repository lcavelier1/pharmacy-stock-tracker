"""Download real, public population data for Colombian cities.

Source: DANE (Colombia's national statistics office) 2025 population
projections, as published in the table of Wikipedia's
"List of cities in Colombia by population":
https://en.wikipedia.org/wiki/List_of_cities_in_Colombia_by_population

Saves db/data/population.csv with: city, department, population_2025

Run from the repository root:  uv run python db/get_population.py
"""

import unicodedata
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

URL = "https://en.wikipedia.org/wiki/List_of_cities_in_Colombia_by_population"
OUT = Path(__file__).parent / "data" / "population.csv"


def clean_name(text):
    """'Ibagué' -> 'IBAGUE' (same rule used for the store cities)."""
    text = unicodedata.normalize("NFKD", str(text).strip().upper())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def fetch_tables():
    response = requests.get(URL, headers={"User-Agent": "OIM7510 student project"}, timeout=30)
    response.raise_for_status()
    return pd.read_html(StringIO(response.text), thousands=",")


def main():
    rows = []
    for table in fetch_tables():
        columns = {str(c): c for c in table.columns}
        city_col = next((c for name, c in columns.items() if name.startswith("City")), None)
        dept_col = next((c for name, c in columns.items() if name.startswith("Department")), None)
        pop_col = next((c for name, c in columns.items() if "2025" in name), None)
        if city_col is None or pop_col is None:
            continue  # not a population table
        for _, row in table.iterrows():
            population = pd.to_numeric(str(row[pop_col]).replace(",", ""), errors="coerce")
            if pd.isna(population):
                continue
            rows.append({
                "city": clean_name(row[city_col]),
                "department": row[dept_col] if dept_col is not None else None,
                "population_2025": int(population),
            })

    population = pd.DataFrame(rows).drop_duplicates("city")
    OUT.parent.mkdir(exist_ok=True)
    population.to_csv(OUT, index=False)
    print(f"Saved {len(population)} cities to {OUT}")
    print(population.head())


if __name__ == "__main__":
    main()
