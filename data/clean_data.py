import pandas as pd

# Load the synthetic dataset
df = pd.read_csv("startup.txt")

# Remove duplicate rows
df = df.drop_duplicates()

# Remove rows with missing important information
df = df.dropna(subset=[
    "Startup Name",
    "Sector",
    "Location",
    "Funding Stage",
    "Latitude",
    "Longitude"
])

# Clean text columns
text_columns = [
    "Startup Name",
    "Sector",
    "Location",
    "Funding Stage",
    "Website"
]

for column in text_columns:
    df[column] = df[column].astype(str).str.strip()

# Save cleaned dataset
df.to_csv("cleaned_startups.csv", index=False)

print("Data cleaning completed!")
print("Rows after cleaning:", len(df))
print("Columns:", len(df.columns))
print("Cleaned dataset saved as cleaned_startups.csv")