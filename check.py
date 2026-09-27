import pandas as pd

# Load the dataset
df = pd.read_csv("startup.txt")

# Display basic information
print("Number of rows:", len(df))
print("Number of columns:", len(df))

print("\nColumn names:")
print(df.columns.tolist())

print("\nFirst 5 rows:")
print(df.head())

print("\nMissing values:")
print(df.isnull().sum())

print("\nData types:")
print(df.dtypes)