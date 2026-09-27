import pandas as pd
import mysql.connector

# Read cleaned CSV
df = pd.read_csv("data/cleaned_startups.csv")

# Connect to MySQL
connection = mysql.connector.connect(
    host="localhost",
    user="root",
    password=input("Enter MySQL password: "),
    database="bengaluru_startup_map"
)

cursor = connection.cursor()

sql = """
INSERT INTO startups
(startup_name, sector, founded_year, location, funding_stage,
 funding_amount, website, latitude, longitude)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

data = []

for _, row in df.iterrows():
    data.append((
        row["Startup Name"],
        row["Sector"],
        row["Founded Year"],
        row["Location"],
        row["Funding Stage"],
        row["Funding Amount (₹ Cr)"],
        row["Website"],
        row["Latitude"],
        row["Longitude"]
    ))

cursor.executemany(sql, data)
connection.commit()

print("Data imported successfully!")
print("Rows imported:", cursor.rowcount)

cursor.close()
connection.close()