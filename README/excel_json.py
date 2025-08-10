import pandas as pd
import json

# ✅ Raw string path to handle backslashes
file_path = r"C:\Users\laksh\OneDrive\Desktop\SmartDeliver\README\Railway_Codes.xlsx"

# Load Excel
df = pd.read_excel(file_path)

# Standardize column headers
df = df.rename(columns=lambda x: x.strip().upper())

# Select required columns
df = df[['STATION CODE', 'STATION NAME']]

# Convert values to uppercase
df['STATION CODE'] = df['STATION CODE'].astype(str).str.upper()
df['STATION NAME'] = df['STATION NAME'].astype(str).str.upper()

# Convert to JSON
station_list = df.to_dict(orient='records')

# Save the output
with open('stations.json', 'w', encoding='utf-8') as f:
    json.dump(station_list, f, indent=4)

print("✅ JSON saved as 'stations.json'")
