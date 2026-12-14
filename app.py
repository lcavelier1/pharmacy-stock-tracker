import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Pharmacy Stock Tracker")


@app.cell
def _():
    import os

    import altair as alt
    import duckdb
    import marimo as mo
    import polars as pl
    import requests

    return alt, duckdb, mo, os, pl, requests


@app.cell
def _(duckdb, mo):
    DB_DIR = mo.notebook_dir() / "db"
    con = duckdb.connect(str(DB_DIR / "database.duckdb"), read_only=True)
    return DB_DIR, con


@app.cell
def _(mo):
    mo.md("""
    # Pharmacy Stock Tracker
    **For the Key Account Manager of a skincare brand sold in a Colombian pharmacy chain.**
    Pick a month and a region to see, store by store, where the cream is sitting still
    and where it is about to run out. Then let AI draft the email to the chain's buyer.

    *Store, product and chain names are anonymized. Population: DANE 2025 projections.*
    """)
    return


@app.cell
def _(con, mo):
    months = [r[0] for r in con.execute("SELECT DISTINCT month FROM sales ORDER BY month DESC").fetchall()]
    regions = [r[0] for r in con.execute("SELECT DISTINCT region FROM stores ORDER BY region").fetchall()]

    month_input = mo.ui.dropdown(options=months, value=months[0], label="Month")
    region_input = mo.ui.dropdown(options=regions, value="COSTA", label="Region")
    risk_days_input = mo.ui.slider(start=5, stop=30, step=5, value=15, label="Stockout risk if fewer than (days)")
    return month_input, region_input, risk_days_input


@app.cell
def _(con, mo, region_input):
    cities = [r[0] for r in con.execute(
        "SELECT DISTINCT city FROM stores WHERE region = ? ORDER BY city", [region_input.value]
    ).fetchall()]
    city_input = mo.ui.dropdown(options=["ALL"] + cities, value="ALL", label="City")
    return (city_input,)


@app.cell
def _(city_input, mo, month_input, region_input, risk_days_input):
    mo.hstack([month_input, region_input, city_input, risk_days_input], justify="start", gap=2)
    return


@app.function
def store_status(inventory_units, units_sold, days_of_inventory, risk_days):
    """Classify a store for the selected month."""
    if inventory_units > 0 and units_sold == 0:
        return "Stuck inventory"
    if units_sold > 0 and days_of_inventory is not None and days_of_inventory < risk_days:
        return "Stockout risk"
    return "OK"


@app.cell
def _(city_input, con, month_input, region_input, risk_days_input):
    # SQL JOIN: stores + inventory + sales for the chosen month, region and city
    STORE_QUERY = """
        SELECT s.store_name,
               s.city,
               COALESCE(i.units, 0) AS inventory_units,
               COALESCE(v.units, 0) AS units_sold,
               CASE WHEN COALESCE(v.units, 0) > 0
                    THEN ROUND(COALESCE(i.units, 0) / (v.units / 30.0), 1)
               END AS days_of_inventory
        FROM stores s
        LEFT JOIN inventory i ON i.store_id = s.store_id AND i.month = ?
        LEFT JOIN sales v     ON v.store_id = s.store_id AND v.month = ?
        WHERE s.region = ?
          AND (? = 'ALL' OR s.city = ?)
          AND (i.units IS NOT NULL OR v.units IS NOT NULL)
        ORDER BY s.city, s.store_name
    """

    def get_store_table(month, region, city, risk_days):
        df = con.execute(STORE_QUERY, [month, month, region, city, city]).df()
        df["status"] = [
            store_status(inv, sold, None if d != d else d, risk_days)
            for inv, sold, d in zip(df["inventory_units"], df["units_sold"], df["days_of_inventory"])
        ]
        return df

    stores_df = get_store_table(month_input.value, region_input.value, city_input.value, risk_days_input.value)
    return STORE_QUERY, stores_df


@app.cell
def _(mo, stores_df):
    stuck = stores_df[stores_df["status"] == "Stuck inventory"].sort_values("inventory_units", ascending=False)
    at_risk = stores_df[stores_df["status"] == "Stockout risk"].sort_values("days_of_inventory")

    mo.hstack([
        mo.stat(value=str(len(stores_df)), label="Stores"),
        mo.stat(value=f"{int(stores_df['inventory_units'].sum()):,}", label="Units in stock"),
        mo.stat(value=f"{int(stores_df['units_sold'].sum()):,}", label="Units sold"),
        mo.stat(value=str(len(stuck)), label="Stuck inventory", caption="stock but 0 sales"),
        mo.stat(value=str(len(at_risk)), label="Stockout risk", caption="selling, low stock"),
    ], justify="space-around")
    return at_risk, stuck


@app.cell
def _(at_risk, mo, stores_df, stuck):
    mo.ui.tabs({
        f"Stuck inventory ({len(stuck)})": mo.ui.table(stuck, selection=None, page_size=10),
        f"Stockout risk ({len(at_risk)})": mo.ui.table(at_risk, selection=None, page_size=10),
        f"All stores ({len(stores_df)})": mo.ui.table(stores_df, selection=None, page_size=10),
    })
    return


@app.cell
def _(alt, con, mo, month_input, region_input):
    # SQL JOIN: sales + stores + population (DANE) -> units sold per 100,000 people
    CITY_QUERY = """
        SELECT s.city,
               SUM(v.units) AS units_sold,
               p.population_2025,
               ROUND(SUM(v.units) * 100000.0 / p.population_2025, 1) AS units_per_100k
        FROM sales v
        JOIN stores s          ON s.store_id = v.store_id
        LEFT JOIN population p ON p.city = s.city
        WHERE v.month = ? AND s.region = ?
        GROUP BY s.city, p.population_2025
        ORDER BY units_per_100k DESC NULLS LAST
    """
    city_df = con.execute(CITY_QUERY, [month_input.value, region_input.value]).df()
    with_pop = city_df.dropna(subset=["population_2025"])

    city_chart = (
        alt.Chart(with_pop)
        .mark_bar()
        .encode(
            x=alt.X("units_per_100k:Q", title="Units sold per 100,000 people"),
            y=alt.Y("city:N", sort="-x", title=None),
            tooltip=["city", "units_sold", "population_2025", "units_per_100k"],
        )
        .properties(height=max(120, 28 * len(with_pop)), title="Sales relative to city size")
    )
    mo.vstack([
        mo.md("## Cities compared by size"),
        city_chart if len(with_pop) else mo.md("_No population data for these cities._"),
        mo.md("_Source: DANE 2025 population projections. Cities without DANE data are not charted._"),
    ])
    return (CITY_QUERY,)


@app.cell
def _(alt, con, mo, region_input):
    # Going further: 27-month trend for the region
    trend_df = con.execute("""
        SELECT v.month, SUM(v.units) AS units_sold, SUM(i.units) AS inventory_units
        FROM stores s
        JOIN sales v          ON v.store_id = s.store_id
        LEFT JOIN inventory i ON i.store_id = s.store_id AND i.month = v.month
        WHERE s.region = ?
        GROUP BY v.month
        ORDER BY v.month
    """, [region_input.value]).df()
    trend_long = trend_df.melt("month", var_name="measure", value_name="units")
    trend_chart = (
        alt.Chart(trend_long)
        .mark_line(point=True)
        .encode(
            x=alt.X("month:N", title="Month"),
            y=alt.Y("units:Q", title="Units"),
            color=alt.Color("measure:N", title=None),
            tooltip=["month", "measure", "units"],
        )
        .properties(height=260, title=f"{region_input.value}: monthly sales vs. stock")
    )
    mo.vstack([mo.md("## Trend"), trend_chart])
    return


@app.cell
def _(mo):
    mo.md("## Email to the chain's buyer")
    return


@app.cell
def _(mo):
    ai_button = mo.ui.run_button(label="✉️ Draft the email with AI")
    ai_button
    return (ai_button,)


@app.cell
def _(mo, os, requests):
    MODEL = "deepseek/deepseek-v4.1-flash-1017"  # the only model the class key allows

    def get_api_key():
        """Read the key from the environment (Render) or from the .env file (local)."""
        key = os.environ.get("OPENROUTER_API_KEY")
        env_file = mo.notebook_dir() / ".env"
        if not key and env_file.exists():
            for line in env_file.read_text().splitlines():
                if line.strip().startswith("OPENROUTER_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"')
        return key

    def draft_email(region, city, month, stuck, at_risk):
        """AI step: turn the two alert lists into a ready-to-send email."""
        key = get_api_key()
        if not key:
            return "⚠️ OPENROUTER_API_KEY is not set, so the AI step cannot run."

        def lines(df, cols):
            return "\n".join(
                ", ".join(f"{c}={row[c]}" for c in cols) for _, row in df.head(10).iterrows()
            ) or "(none)"

        # "ALL" is a menu option, not a place: describe the area in plain words
        place = f"la región {region}" if city == "ALL" else f"{city.title()} (región {region})"

        prompt = f"""You are a Key Account Manager at a skincare brand. Write a short, polite email
in Spanish to the buyer of the pharmacy chain about the month {month} in {place}.
Refer to the area exactly as "{place}".

Stores with stock but zero sales (ask to move these units to stores that sell):
{lines(stuck, ["store_name", "city", "inventory_units"])}

Stores selling but with low stock (ask to replenish):
{lines(at_risk, ["store_name", "city", "inventory_units", "units_sold", "days_of_inventory"])}

Rules: use only the stores and numbers above, never invent stores or figures.
Give a subject line, then the body with two short bullet lists. Sign as "Key Account Manager"."""

        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": MODEL, "messages": [{"role": "user", "content": prompt}]},
            timeout=60,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    return (draft_email,)


@app.cell
def _(ai_button, at_risk, city_input, draft_email, mo, month_input, region_input, stuck):
    mo.stop(not ai_button.value, mo.md("_Click the button to draft the email for the stores above._"))
    with mo.status.spinner(title="Writing the email..."):
        email_text = draft_email(region_input.value, city_input.value, month_input.value, stuck, at_risk)
    mo.md(email_text)
    return


@app.cell
def _(DB_DIR, mo, month_input, pl, region_input, stores_df):
    # Check (README section 4): recompute "Units sold" in polars, straight from the files
    sales_pl = pl.read_parquet(DB_DIR / "data" / "sales.parquet")
    stores_pl = pl.read_parquet(DB_DIR / "data" / "stores.parquet")
    python_total = (
        sales_pl.join(stores_pl, on="store_id")
        .filter((pl.col("month") == month_input.value) & (pl.col("region") == region_input.value))
        ["units"].sum()
    )
    sql_total = int(stores_df["units_sold"].sum())
    mo.accordion({
        "How I know these numbers are right": mo.md(
            f"Units sold in {region_input.value}, {month_input.value} (all cities): "
            f"SQL = **{sql_total:,}** · Python/polars = **{python_total:,}** · "
            f"{'✅ match' if sql_total == python_total else '⚠️ select City = ALL to compare'}"
        )
    })
    return


if __name__ == "__main__":
    app.run()
