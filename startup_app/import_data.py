"""One-time import: data/startup.txt -> startups table.

Usage:  python import_data.py [path/to/startup.txt]
"""
import sys

import pandas as pd

from app import Startup, app, db

CSV_PATH = sys.argv[1] if len(sys.argv) > 1 else "data/startup.txt"

COLUMNS = {
    "Startup Name": "name",
    "Sector": "sector",
    "Founded Year": "founded_year",
    "Location": "location",
    "Funding Stage": "funding_stage",
    "Funding Amount (₹ Cr)": "funding_amount_cr",
    "Website": "website",
    "Latitude": "latitude",
    "Longitude": "longitude",
}

df = pd.read_csv(CSV_PATH, encoding="utf-8-sig").rename(columns=COLUMNS)[list(COLUMNS.values())]

# --- cleaning ---
df = df.dropna(subset=["name", "latitude", "longitude"])
for col in ("name", "sector", "location", "funding_stage", "website"):
    df[col] = df[col].astype(str).str.strip()
df["funding_amount_cr"] = df["funding_amount_cr"].fillna(0)
df = df.drop_duplicates(subset=["name"])
# keep only points inside a rough Bengaluru bounding box
df = df[df["latitude"].between(12.7, 13.3) & df["longitude"].between(77.3, 77.9)]

with app.app_context():
    db.create_all()
    if Startup.query.count():
        sys.exit("startups table already has data - aborting so nothing is duplicated.")
    db.session.bulk_insert_mappings(Startup, df.to_dict("records"))
    db.session.commit()
    print(f"Imported {len(df)} startups.")
