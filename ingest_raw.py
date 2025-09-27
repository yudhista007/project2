import os
import pandas as pd
from sqlalchemy import create_engine, text

# ========================
# CONFIG
# ========================
MYSQL_HOST = "localhost"
MYSQL_USER = "root"
MYSQL_PASSWORD = "123456789"
MYSQL_DB = "amazon_india"

CSV_FILES = {
    # "raw_products": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_products_catalog.csv",
   # "raw_transactions_full": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_complete_2015_2025.csv",
   #  "raw_transactions_2015": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2015.csv",
   #  "raw_transactions_2016": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2016.csv",
    # "raw_transactions_2017": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2017.csv",
    # "raw_transactions_2018": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2018.csv",
    # "raw_transactions_2019": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2019.csv",
    # "raw_transactions_2020": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2020.csv",
    # "raw_transactions_2021": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2021.csv",
    # "raw_transactions_2022": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2022.csv",
    # "raw_transactions_2023": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2023.csv",
    # "raw_transactions_2024": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2024.csv",
     "raw_transactions_2025": "C:/Mystuff/Project2/drive-download-20250913T164348Z-1-001/amazon_india_2025.csv"
}

# ========================
# MYSQL CONNECTION
# ========================
def get_engine():
    conn_str = f"mysql+mysqlconnector://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}/{MYSQL_DB}"
    return create_engine(conn_str, echo=False, future=True)

engine = get_engine()

# ========================
# CREATE TABLES (DDL)
# ========================
DDL_PRODUCTS = """
CREATE TABLE IF NOT EXISTS raw_products (
    product_id            TEXT,
    product_name          TEXT,
    category              TEXT,
    subcategory           TEXT,
    brand                 TEXT,
    base_price_2015       TEXT,
    weight_kg             TEXT,
    rating                TEXT,
    is_prime_eligible     TEXT,
    launch_year           TEXT,
    model                 TEXT
);
"""

DDL_TRANSACTIONS = """
CREATE TABLE IF NOT EXISTS {table_name} (
    transaction_id        TEXT,
    order_date            TEXT,
    customer_id           TEXT,
    product_id            TEXT,
    original_price_inr    TEXT,
    discount_percent      TEXT,
    discounted_price_inr  TEXT,
    quantity              TEXT,
    subtotal_inr          TEXT,
    delivery_charges      TEXT,
    final_amount_inr      TEXT,
    payment_method        TEXT,
    delivery_days         TEXT,
    delivery_type         TEXT,
    is_prime_member       TEXT,
    is_festival_sale      TEXT,
    festival_name         TEXT,
    customer_rating       TEXT,
    return_status         TEXT,
    product_rating        TEXT,
    order_month           TEXT,
    order_year            TEXT,
    order_quarter         TEXT,
    customer_city         TEXT,
    customer_state        TEXT,
    customer_tier         TEXT,
    customer_spending_tier TEXT,
    customer_age_group    TEXT
);
"""

def create_tables():
    with engine.begin() as conn:
        conn.execute(text(DDL_PRODUCTS))
        for table_name in CSV_FILES.keys():
            if table_name != "raw_products":
                conn.execute(text(DDL_TRANSACTIONS.format(table_name=table_name)))
    print("✅ Tables created successfully.")

# ========================
# BULK INSERT CSVs
# ========================
def bulk_insert():
    for table_name, file_path in CSV_FILES.items():
        if not os.path.exists(file_path):
            print(f"⚠️ File not found: {file_path}, skipping...")
            continue

        print(f"📥 Loading {file_path} into {table_name}...")
        try:
            df = pd.read_csv(file_path, dtype=str, low_memory=False)

            # Filter only columns that exist in the DB table
            with engine.begin() as conn:
                db_cols = conn.execute(
                    text(f"SHOW COLUMNS FROM {table_name}")
                ).fetchall()
                db_cols = [col[0] for col in db_cols]

            df = df[[c for c in df.columns if c in db_cols]]

            # Insert into MySQL
            df.to_sql(table_name, con=engine, if_exists='append', index=False, method="multi", chunksize=5000)

            print(f"✅ Inserted {len(df)} rows into {table_name}")

        except Exception as e:
            print(f"❌ Failed to load {file_path}: {e}")

# ========================
# MAIN
# ========================
if __name__ == "__main__":
    create_tables()
    bulk_insert()
