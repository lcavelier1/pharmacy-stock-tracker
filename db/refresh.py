"""Refresh the app's data with one command.

When the pharmacy chain sends a new month of reports:
  1. Drop the new Inventarios and Rotacion Excel files into db/raw/
  2. Run from the repository root:  uv run python db/refresh.py
  3. Commit db/data/ and push: Render rebuilds the app with the new month.

This runs the two steps that change: anonymize the reports, then rebuild
the database. (Population data does not change, so it is not downloaded again.)
"""

from pathlib import Path

import duckdb

import anonymize
import build


def main():
    print("Step 1 of 2: anonymizing the reports in db/raw/ ...")
    anonymize.main()

    print("\nStep 2 of 2: rebuilding the database ...")
    build.build()

    con = duckdb.connect(str(Path(__file__).parent / "database.duckdb"), read_only=True)
    first, last, months = con.execute(
        "SELECT MIN(month), MAX(month), COUNT(DISTINCT month) FROM sales"
    ).fetchone()
    con.close()
    print(f"\nDone. The app now covers {months} months, from {first} to {last}.")
    print("Next: git add db/data && git commit -m \"data: add new month\" && git push")


if __name__ == "__main__":
    main()
