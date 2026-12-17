# Pharmacy Stock Tracker

## The Plan

**1. Who will use it.**
The main user would be a Key Account Manager at a skincare brand who is responsible for managing sales with a major pharmacy chain in Colombia. Someone from outside the company who could test it would be a Commercial Manager at a consumer health company.

**2. What they can do and what they will see.**
The user can select a region and, if needed, a specific city. The tool will show the inventory and sales for each store, how many days of inventory they have, and highlight two important situations: stores that have inventory but are not selling, and stores with good sales but very little stock that might run out soon.

**3. The data behind it.**
I will use two reports that the pharmacy chain sends to the brand every two weeks, covering July 2025 to November 2026. One contains inventory information by store and the other contains sales by store (the November 2026 reports alone cover 978 stores across 106 cities for inventory and 449 stores across 75 cities for sales).

I reviewed both files myself before using them. Since the information is confidential, I will not include the original files in the project. Instead, I will write a Python script to anonymize the data by changing the product, brand, and pharmacy chain names, and removing barcodes, addresses, and prices. The cleaned data will be saved in `db/data/`.
I will also include public population data from DANE to compare sales across cities based on sales per 100,000 inhabitants.

**4. How the data works together.**
The tool will connect inventory and sales using each store's code, and then connect that information with the population data using the city. This will allow us to see the full picture and understand how each store is performing.

**5. How AI will help.**
Based on the region selected, AI will help draft an email that the Key Account Manager can send to the pharmacy chain's buyer. The email will identify specific stores where inventory should be moved or replenished, making it easier to take action based on the data.

## 2. How to use it

**Product:** https://pharmacy-stock-tracker.onrender.com
(The free server sleeps when nobody uses it, so the first load can take up to a minute.)

**Walkthrough video:** https://babson.webex.com/recordingservice/sites/babson/recording/38b1b94552734a0791b25a195fdfcc8b/playback

**For the Key Account Manager:** pick a month and a region (and a city if you want). The app shows, store by store, where the product is sitting still (stock but zero sales) and where it is about to run out, and the slider lets you decide how many days of stock is "too few". Then click the email button and the AI drafts the message to the chain's buyer, or type a quick question about that month and region.

All brand, product, chain and store names are anonymized. The data covers September 2024 to November 2026 (27 months). This is wider than the range in my plan, because more reports were available.

## 3. The person who tried it

**Who:** Emilia Higuera, an MBA classmate at Babson who is not in this course.

**What she did:** She opened the link, chose **May 2026** and **Bogotá**, and moved the slider before leaving it at 15 days to read the data. She saw 292 stores, 855 units in stock, 760 units sold, 56 stores with stuck inventory and 38 at stockout risk. She used both AI buttons: the email draft and a quick question.

**What she asked:** "What does NaN mean?" (in the days of inventory column).

**What she suggested:** an easy way for the Key Account Manager to add the new Excel reports when they arrive.

**What I changed afterward:**
- I added a short explanation under the tables: days of inventory shows NaN when a store sold nothing that month, because you can't divide by zero.
- I made updating the data one command: drop the new Excel files into `db/raw/` and run `uv run python db/refresh.py` ([db/refresh.py](db/refresh.py)). After a push, Render rebuilds the app with the new month.

## 4. How I know these numbers are right

The app shows **Units sold** for the selected month and region, computed with SQL. I recompute the same number in Python with polars, reading the anonymized files directly and not using the SQL query, and compare the two ([app.py, line 347](app.py#L347)).

For **COSTA, November 2026** (City = ALL):
- SQL: **592** units sold
- Python (polars): **592** units sold
- ✅ They match.

You can see this check at the bottom of the app, under "How I know these numbers are right".

## 5. My SQL join and my AI step

**The join** ([app.py, line 79](app.py#L79)) connects three tables: `stores`, `inventory` and `sales`, using **store_id** and **month**.

```sql
SELECT s.store_name, s.city,
       COALESCE(i.units, 0) AS inventory_units,
       COALESCE(v.units, 0) AS units_sold,
       CASE WHEN COALESCE(v.units, 0) > 0
            THEN ROUND(COALESCE(i.units, 0) / (v.units / 30.0), 1)
       END AS days_of_inventory
FROM stores s
LEFT JOIN inventory i ON i.store_id = s.store_id AND i.month = ?
LEFT JOIN sales v     ON v.store_id = s.store_id AND v.month = ?
WHERE s.region = ? AND (? = 'ALL' OR s.city = ?)
  AND (i.units IS NOT NULL OR v.units IS NOT NULL)
```

In my own words: for each store, it puts the stock at the end of the month next to what the store sold that month. Then it calculates how many days the stock will last. With that, the app can mark each store as "Stuck inventory", "Stockout risk" or "OK".

A second join ([app.py, line 148](app.py#L148)) connects `sales` and `stores` with `population` (my real public data from DANE, Colombia's statistics office: [source](https://en.wikipedia.org/wiki/List_of_cities_in_Colombia_by_population)) using **city**, to compare cities fairly by units sold per 100,000 people.

**The AI step** ([app.py, line 263](app.py#L263)) takes the two alert lists and drafts the email that the Key Account Manager sends to the chain's buyer. It sends the model the month, the region, and up to 10 stores from each list, with stock, units sold, days of inventory and a restock deadline. It tells the model to use only those stores and numbers. The email is in Spanish because the buyer is in Colombia.

**Why the product needs it:** the tables tell the manager *what* is wrong, but she still has to write to the chain to fix it. The AI turns the numbers into an email that is ready to send.

A second AI step, **Quick questions** ([app.py, line 285](app.py#L285)), answers a question about the selected month and region using only the data on the page.

If the AI service fails, the app shows a friendly message instead of an error, and the tables and charts keep working ([app.py, line 237](app.py#L237)).

## 6. The verification question

**An AI output I did not accept as-is:** the first version of the email used the city filter value literally. When City was set to ALL, the email said *"la región COSTA (ciudad: ALL)"*. "ALL" is a menu option, not a place, so a real buyer would find it strange.

**How I knew:** I read the email and compared it with the filters on screen.

**What I changed:** the app now describes the area in plain words: "la región COSTA" when the city is ALL, or "Barranquilla (región COSTA)" when a city is chosen. Commit `2537735` ("final: fix how the email names the region").

**How I checked the content:** I compared the email with the tables for COSTA, May 2026. The 10 stores with stuck inventory and their units matched the table exactly (for example, FARMACIA_0701 in Barranquilla, 4 units, 0 sold).

**Another fix:** my coding agent first used a model that the class key does not allow. I caught it by reading the key's rules on Canvas and changed it to `deepseek/deepseek-v4.1-flash-1017`.

## 7. Going further

- **27-month trend chart:** monthly sales vs. stock for the selected region, to see if it is growing and if stock follows sales.
- **From my groupmates' feedback (Dec 15):**
  - a **restock deadline** for each store at risk (`restock_within_days`), which the AI email now includes ("de inmediato" or "en los próximos N días"), suggested by Matla
  - a **Quick questions** box where the manager can ask the AI about the month and region on screen, suggested by Paula
  - a **friendly message** when the AI fails, so the rest of the app still works
- **From my tester:** a one-command data refresh (`db/refresh.py`).
- **Next step I didn't build:** a button to upload the new Excel reports directly in the app. I left it out because the app is public, and uploading real data to a public page is a privacy risk.
