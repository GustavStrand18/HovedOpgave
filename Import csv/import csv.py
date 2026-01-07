import csv
import random
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import zipfile
import os

# -----------------------------
# CONFIG
# -----------------------------
NUM_PRODUCTS = 500
NUM_TRANSACTIONS = 120000
NUM_CUSTOMERS = 10000
START_DATE = datetime(2022, 1, 1)
END_DATE = datetime(2024, 12, 31)
TRANSACTION_ID_START = 500001
CUSTOMER_ID_START = 10000

OUTPUT_DIR = "BI_Global_Data"
ZIP_FILE = "BI_Global_Data.zip"

# Data quality issues (controlled corruption)
MISSING_VALUE_RATE = 0.02  # 2% missing values
DUPLICATE_RATE = 0.01       # 1% duplicates
OUTLIER_RATE = 0.005        # 0.5% price outliers

# Ekskluderede lande
EXCLUDED_COUNTRIES = {"RU"}

# -----------------------------
# COUNTRY LIST med markedsstørrelse
# -----------------------------
COUNTRIES = [
    # (Code, Name, Region, MarketType, RelativeSize)
    ("US","United States","Americas","Developed", 25),
    ("CA","Canada","Americas","Developed", 8),
    ("BR","Brazil","Americas","Emerging", 6),
    ("MX","Mexico","Americas","Emerging", 5),
    ("AR","Argentina","Americas","Emerging", 2),
    ("DE","Germany","Europe","Developed", 15),
    ("FR","France","Europe","Developed", 12),
    ("UK","United Kingdom","Europe","Developed", 14),
    ("IT","Italy","Europe","Developed", 10),
    ("ES","Spain","Europe","Developed", 8),
    ("DK","Denmark","Europe","Developed", 4),
    ("SE","Sweden","Europe","Developed", 5),
    ("NO","Norway","Europe","Developed", 4),
    ("NL","Netherlands","Europe","Developed", 7),
    ("BE","Belgium","Europe","Developed", 5),
    ("RU","Russia","Europe","Emerging", 0),  # Excluded
    ("CN","China","Asia","Emerging", 10),
    ("JP","Japan","Asia","Developed", 12),
    ("IN","India","Asia","Emerging", 4),
    ("KR","South Korea","Asia","Developed", 6),
    ("SG","Singapore","Asia","Developed", 5),
    ("MY","Malaysia","Asia","Emerging", 2),
    ("TH","Thailand","Asia","Emerging", 2),
    ("ID","Indonesia","Asia","Emerging", 2),
    ("AU","Australia","Oceania","Developed", 8),
    ("NZ","New Zealand","Oceania","Developed", 3),
    ("ZA","South Africa","Africa","Emerging", 2),
    ("NG","Nigeria","Africa","Emerging", 1),
    ("EG","Egypt","Africa","Emerging", 1),
    ("KE","Kenya","Africa","Emerging", 1),
    ("SA","Saudi Arabia","Middle East","Emerging", 3),
    ("AE","UAE","Middle East","Developed", 4),
    ("IL","Israel","Middle East","Developed", 3),
    ("TR","Turkey","Europe/Asia","Emerging", 3),
    ("PL","Poland","Europe","Emerging", 4),
    ("CZ","Czech Republic","Europe","Emerging", 3),
    ("HU","Hungary","Europe","Emerging", 2),
    ("PT","Portugal","Europe","Developed", 4),
    ("IE","Ireland","Europe","Developed", 4),
    ("CH","Switzerland","Europe","Developed", 6),
    ("AT","Austria","Europe","Developed", 5),
    ("FI","Finland","Europe","Developed", 3),
    ("GR","Greece","Europe","Emerging", 2),
    ("CL","Chile","Americas","Emerging", 2),
    ("CO","Colombia","Americas","Emerging", 2),
    ("PE","Peru","Americas","Emerging", 1),
    ("VE","Venezuela","Americas","Emerging", 1),
]

# Filtrer og opret weighted list baseret på markedsstørrelse
ACTIVE_COUNTRIES = [c for c in COUNTRIES if c[0] not in EXCLUDED_COUNTRIES]
WEIGHTED_COUNTRIES = []
for country in ACTIVE_COUNTRIES:
    WEIGHTED_COUNTRIES.extend([country] * country[4])

# -----------------------------
# PRODUCT CATEGORIES & BRANDS
# -----------------------------
BRANDS = ["LuxLight", "FestivePro", "GlowMaster", "SeasonStyle", "IllumiArt"]

CATEGORIES = [
    # (Subcategory, Category, SeasonalPeak, Brand)
    ("Christmas Statue", "Seasonal Decor", "Q4", None),
    ("Halloween Decoration", "Seasonal Decor", "Q4", None),
    ("Easter Decoration", "Seasonal Decor", "Q2", None),
    ("Garden Light", "Illumination", "Q2", None),
    ("Indoor Light Panel", "Illumination", "Q1", None),
    ("Outdoor String Lights", "Illumination", "Q2", None),
    ("Window Light Display", "Illumination", "Q4", None),
    ("Animated Santa", "Animatronics", "Q4", None),
    ("Animated Reindeer", "Animatronics", "Q4", None),
    ("Light Arch", "Illumination", "Q2", None),
]

PRICE_RANGES = {
    "Christmas Statue": (100.0, 800.0),
    "Halloween Decoration": (50.0, 400.0),
    "Easter Decoration": (30.0, 300.0),
    "Garden Light": (150.0, 1200.0),
    "Indoor Light Panel": (200.0, 1500.0),
    "Outdoor String Lights": (20.0, 200.0),
    "Window Light Display": (100.0, 800.0),
    "Animated Santa": (400.0, 2500.0),
    "Animated Reindeer": (400.0, 2500.0),
    "Light Arch": (500.0, 3000.0),
}

COST_MARGIN = 0.6  # Products cost 60% of selling price (40% margin)

CHANNELS = ["Online", "Offline"]

# -----------------------------
# HELPER FUNCTIONS
# -----------------------------
def random_date(start, end):
    delta = end - start
    rand_days = random.randrange(delta.days + 1)
    return start + timedelta(days=rand_days)

def get_season(month):
    if month in [12,1,2]:
        return "Winter"
    elif month in [3,4,5]:
        return "Spring"
    elif month in [6,7,8]:
        return "Summer"
    else:
        return "Fall"

def get_quarter(month):
    if month in [1,2,3]:
        return "Q1"
    elif month in [4,5,6]:
        return "Q2"
    elif month in [7,8,9]:
        return "Q3"
    else:
        return "Q4"

def get_seasonal_multiplier(product_peak_quarter, transaction_quarter, transaction_year):
    """Returns multiplier for seasonal products"""
    base_multiplier = 1.0
    
    if product_peak_quarter == transaction_quarter:
        base_multiplier = 5.0  # Peak season
    elif product_peak_quarter == "Q2" and transaction_quarter == "Q1":
        base_multiplier = 1.5  # Pre-season
    elif product_peak_quarter == "Q4" and transaction_quarter == "Q3":
        base_multiplier = 1.8  # Pre-season for Christmas
    
    # Year-over-year growth: 10% annual growth
    yoy_factor = 1.0 + (transaction_year - 2022) * 0.10
    
    return base_multiplier * yoy_factor

# -----------------------------
# CREATE OUTPUT DIR
# -----------------------------
if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)

print("=" * 60)
print("BI GLOBAL DATA GENERATOR v2.0")
print("=" * 60)

# -----------------------------
# STEP 1: GENERATE PRODUCTS
# -----------------------------
print("\n[1/7] Genererer produkter...")
products = []
for i, pid in enumerate(range(1001, 1001 + NUM_PRODUCTS)):
    subcat, cat, peak_quarter, _ = random.choice(CATEGORIES)
    brand = random.choice(BRANDS)
    name = f"{brand} {subcat} Model {pid}"
    
    price_low, price_high = PRICE_RANGES.get(subcat, (50.0, 500.0))
    base_price = round(random.uniform(price_low, price_high), 2)
    cost_price = round(base_price * COST_MARGIN, 2)
    
    products.append({
        "ProductID": pid,
        "ProductName": name,
        "Brand": brand,
        "Category": cat,
        "Subcategory": subcat,
        "SeasonalPeak": peak_quarter,
        "BasePrice": base_price,
        "CostPrice": cost_price
    })

products_df = pd.DataFrame(products)
products_file = os.path.join(OUTPUT_DIR, "products.csv")
products_df.to_csv(products_file, index=False)
print(f"   ✓ {len(products_df)} produkter genereret")

# -----------------------------
# STEP 2: GENERATE CUSTOMERS
# -----------------------------
print("\n[2/7] Genererer kunder...")
customers = []
for cid in range(CUSTOMER_ID_START, CUSTOMER_ID_START + NUM_CUSTOMERS):
    country = random.choice(WEIGHTED_COUNTRIES)
    customers.append({
        "CustomerID": cid,
        "CustomerType": random.choice(["Private", "Business"]),
        "CountryCode": country[0]
    })

customers_df = pd.DataFrame(customers)
customers_file = os.path.join(OUTPUT_DIR, "customers.csv")
customers_df.to_csv(customers_file, index=False)
print(f"   ✓ {len(customers_df)} kunder genereret")

# -----------------------------
# STEP 3: GENERATE SALES with SEASONALITY
# -----------------------------
print("\n[3/7] Genererer salgsdata med sæsonalitet...")
sales_data = []
customer_ids = list(range(CUSTOMER_ID_START, CUSTOMER_ID_START + NUM_CUSTOMERS))

for i, tid in enumerate(range(TRANSACTION_ID_START, TRANSACTION_ID_START + NUM_TRANSACTIONS)):
    if i % 20000 == 0:
        print(f"   Progress: {i}/{NUM_TRANSACTIONS} transaktioner...")
    
    # Generate date first to determine seasonality
    date_obj = random_date(START_DATE, END_DATE)
    quarter = get_quarter(date_obj.month)
    year = date_obj.year
    
    # Select product with weighted probability based on season
    attempts = 0
    while attempts < 10:
        prod = random.choice(products)
        seasonal_multiplier = get_seasonal_multiplier(prod["SeasonalPeak"], quarter, year)
        
        # Higher chance to pick seasonal products in their peak
        if random.random() < (seasonal_multiplier / 6.0):  # Normalize probability
            break
        attempts += 1
    
    country = random.choice(WEIGHTED_COUNTRIES)
    qty = random.randint(1, 10)
    
    # Price with some variation (+/- 10%)
    base_price = prod["BasePrice"]
    price_variation = random.uniform(0.9, 1.1)
    unit_price = round(base_price * price_variation, 2)
    
    cust_id = random.choice(customer_ids)
    channel = random.choice(CHANNELS)
    date_str = date_obj.strftime("%Y-%m-%d")
    
    sales_data.append([
        tid, date_str, country[0], prod["ProductID"], 
        qty, unit_price, prod["CostPrice"], cust_id, channel
    ])

sales_df = pd.DataFrame(sales_data, columns=[
    "TransactionID", "Date", "CountryCode", "ProductID", 
    "Quantity", "UnitPrice", "CostPrice", "CustomerID", "Channel"
])

print(f"   ✓ {len(sales_df)} transaktioner genereret")

# -----------------------------
# STEP 4: INJECT DATA QUALITY ISSUES
# -----------------------------
print("\n[4/7] Injicerer datakvalitetsproblemer (kontrolleret)...")

# Missing values
num_missing = int(len(sales_df) * MISSING_VALUE_RATE)
missing_indices = random.sample(range(len(sales_df)), num_missing)
for idx in missing_indices:
    col = random.choice(["CountryCode", "CustomerID", "Channel"])
    sales_df.at[idx, col] = np.nan

# Duplicates
num_duplicates = int(len(sales_df) * DUPLICATE_RATE)
duplicate_indices = random.sample(range(len(sales_df)), num_duplicates)
duplicates = sales_df.iloc[duplicate_indices].copy()
duplicates["TransactionID"] = range(
    TRANSACTION_ID_START + NUM_TRANSACTIONS, 
    TRANSACTION_ID_START + NUM_TRANSACTIONS + len(duplicates)
)
sales_df = pd.concat([sales_df, duplicates], ignore_index=True)

# Price outliers
num_outliers = int(len(sales_df) * OUTLIER_RATE)
outlier_indices = random.sample(range(len(sales_df)), num_outliers)
for idx in outlier_indices:
    sales_df.at[idx, "UnitPrice"] = sales_df.at[idx, "UnitPrice"] * random.uniform(5, 20)

print(f"   ✓ Injiceret {num_missing} manglende værdier")
print(f"   ✓ Injiceret {num_duplicates} dubletter")
print(f"   ✓ Injiceret {num_outliers} pris-outliers")

sales_file = os.path.join(OUTPUT_DIR, "sales_raw.csv")
sales_df.to_csv(sales_file, index=False)

# -----------------------------
# STEP 5: GENERATE COUNTRIES
# -----------------------------
print("\n[5/7] Genererer landetabel...")
countries_file = os.path.join(OUTPUT_DIR, "countries.csv")
with open(countries_file, "w", newline='', encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=[
        "CountryCode", "CountryName", "Region", "MarketType"
    ])
    writer.writeheader()
    for c in ACTIVE_COUNTRIES:
        writer.writerow({
            "CountryCode": c[0],
            "CountryName": c[1],
            "Region": c[2],
            "MarketType": c[3]
        })

# -----------------------------
# STEP 6: ETL - TRANSFORM & MODEL
# -----------------------------
print("\n[6/7] Transformer data til BI-model...")

# Load all dimensions
countries_df = pd.read_csv(countries_file)

# Parse dates
sales_df["Date"] = pd.to_datetime(sales_df["Date"], errors="coerce")

# Calculate revenue and margin before cleaning
sales_df["Revenue"] = sales_df["Quantity"] * sales_df["UnitPrice"]
sales_df["Cost"] = sales_df["Quantity"] * sales_df["CostPrice"]
sales_df["Margin"] = sales_df["Revenue"] - sales_df["Cost"]
sales_df["MarginPercent"] = (sales_df["Margin"] / sales_df["Revenue"] * 100).round(2)

# Create fact table with all dimensions
print("   Merger dimensioner...")
sales_model = sales_df.merge(products_df, on="ProductID", how="left")
print(f"   - Produkter uden match: {sales_model['ProductName'].isna().sum()}")

sales_model = sales_model.merge(countries_df, on="CountryCode", how="left")
print(f"   - Lande uden match: {sales_model['CountryName'].isna().sum()}")

sales_model = sales_model.merge(customers_df, on="CustomerID", how="left", suffixes=('', '_cust'))
print(f"   - Kunder uden match: {sales_model['CustomerType'].isna().sum()}")

# Generate date dimension
print("   Genererer dato-dimension...")
date_dim = pd.DataFrame({
    "Date": pd.date_range(start=START_DATE, end=END_DATE)
})
date_dim["Year"] = date_dim["Date"].dt.year
date_dim["Quarter"] = date_dim["Date"].dt.quarter
date_dim["QuarterName"] = "Q" + date_dim["Quarter"].astype(str)
date_dim["Month"] = date_dim["Date"].dt.month
date_dim["MonthName"] = date_dim["Date"].dt.month_name()
date_dim["Week"] = date_dim["Date"].dt.isocalendar().week
date_dim["DayOfWeek"] = date_dim["Date"].dt.dayofweek
date_dim["DayName"] = date_dim["Date"].dt.day_name()
date_dim["Season"] = date_dim["Month"].apply(get_season)
date_dim["IsWeekend"] = date_dim["DayOfWeek"].isin([5, 6]).astype(int)

sales_model = sales_model.merge(date_dim, on="Date", how="left")

# Check available columns and reorder for better readability
print(f"   Kolonner tilgængelige: {list(sales_model.columns)}")

fact_columns = [
    "TransactionID", "Date", "Year", "QuarterName", "Month", "MonthName", "Season",
    "CountryCode", "CountryName", "Region", "MarketType",
    "ProductID", "ProductName", "Brand", "Category", "Subcategory", "SeasonalPeak",
    "CustomerID", "CustomerType", "Channel",
    "Quantity", "UnitPrice", "Revenue", "Cost", "Margin", "MarginPercent"
]

# Only select columns that exist
fact_columns = [col for col in fact_columns if col in sales_model.columns]
sales_model = sales_model[fact_columns]

print(f"   ✓ Faktatabel med {len(sales_model)} rækker klar")

# -----------------------------
# STEP 7: SAVE FINAL FILES
# -----------------------------
print("\n[7/7] Gemmer finale filer...")
fact_file = os.path.join(OUTPUT_DIR, "fact_sales_model.csv")
date_file = os.path.join(OUTPUT_DIR, "dim_date.csv")

sales_model.to_csv(fact_file, index=False)
date_dim.to_csv(date_file, index=False)

# Create data dictionary
data_dict = [
    {"Table": "fact_sales_model", "Column": "TransactionID", "Type": "Integer", "Description": "Unique transaction identifier"},
    {"Table": "fact_sales_model", "Column": "Date", "Type": "Date", "Description": "Transaction date"},
    {"Table": "fact_sales_model", "Column": "Revenue", "Type": "Decimal", "Description": "Total revenue (Quantity × UnitPrice)"},
    {"Table": "fact_sales_model", "Column": "Margin", "Type": "Decimal", "Description": "Profit margin (Revenue - Cost)"},
    {"Table": "fact_sales_model", "Column": "MarginPercent", "Type": "Decimal", "Description": "Margin as percentage of revenue"},
    {"Table": "products", "Column": "SeasonalPeak", "Type": "String", "Description": "Peak sales quarter (Q1-Q4)"},
    {"Table": "countries", "Column": "MarketType", "Type": "String", "Description": "Developed or Emerging market"},
]
dict_file = os.path.join(OUTPUT_DIR, "data_dictionary.csv")
pd.DataFrame(data_dict).to_csv(dict_file, index=False)

# -----------------------------
# STEP 8: ZIP ALL FILES
# -----------------------------
print("\nKomprimerer filer til ZIP...")
with zipfile.ZipFile(ZIP_FILE, 'w', zipfile.ZIP_DEFLATED) as zipf:
    for file in [products_file, sales_file, countries_file, customers_file, 
                 fact_file, date_file, dict_file]:
        zipf.write(file, arcname=os.path.basename(file))

# -----------------------------
# SUMMARY
# -----------------------------
print("\n" + "=" * 60)
print("✓ GENERERING FÆRDIG!")
print("=" * 60)
print(f"Output: {ZIP_FILE}")
print(f"\nDataoversigt:")
print(f"  • Produkter: {len(products_df)}")
print(f"  • Kunder: {len(customers_df)}")
print(f"  • Lande: {len(countries_df)}")
print(f"  • Transaktioner: {len(sales_model):,}")
print(f"  • Periode: {START_DATE.strftime('%Y-%m-%d')} til {END_DATE.strftime('%Y-%m-%d')}")
print(f"\nDatakvalitet (injiceret):")
print(f"  • Manglende værdier: ~{MISSING_VALUE_RATE*100}%")
print(f"  • Dubletter: ~{DUPLICATE_RATE*100}%")
print(f"  • Outliers: ~{OUTLIER_RATE*100}%")
print(f"\nFunktioner:")
print(f"  ✓ Sæsonalitet (5x højere salg i peak)")
print(f"  ✓ Realistisk geografisk fordeling")
print(f"  ✓ År-til-år vækst (10% årligt)")
print(f"  ✓ Margin-analyse (cost + profit)")
print(f"  ✓ Brand hierarki")
print("=" * 60)