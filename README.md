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

## How to use it

1. Open this folder in a terminal.
2. `uv sync`
3. `uv run marimo run <your-notebook>.py`, with the path to your notebook in place of `<your-notebook>.py`, angle brackets included.
