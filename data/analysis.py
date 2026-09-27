import pandas as pd

# Load cleaned dataset
df = pd.read_csv("data/cleaned_startups.csv")

print("===== BENGALURU STARTUP DATA ANALYSIS =====")

# Total startups
print("\nTotal Startups:", len(df))

# Sectors
print("\n----- Startups by Sector -----")
print(df["Sector"].value_counts())

# Funding stages
print("\n----- Startups by Funding Stage -----")
print(df["Funding Stage"].value_counts())

# Locations
print("\n----- Startups by Location -----")
print(df["Location"].value_counts())

# Average funding
print("\nAverage Funding: ₹", round(df["Funding Amount (₹ Cr)"].mean(), 2), "Cr")

# Highest funding
print(
    "Highest Funding: ₹",
    df["Funding Amount (₹ Cr)"].max(),
    "Cr"
)

# Startup with highest funding
highest = df.loc[df["Funding Amount (₹ Cr)"].idxmax()]
print("Highest Funded Startup:", highest["Startup Name"])

# Founding year
print("\n----- Startups by Founded Year -----")
print(df["Founded Year"].value_counts().sort_index())

print("\n===== ANALYSIS COMPLETED =====")