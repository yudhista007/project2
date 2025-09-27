"""
Streamlit Executive Dashboard - Amazon India (Executive Summary)
Features:
- Total Revenue (last available full year or overall)
- Year-over-Year Growth Rate
- Active Customers
- Average Order Value (AOV)
- Top Performing Categories (fallback to product_id if category missing)
- Revenue trend with annotations
Usage:
  pip install streamlit pandas sqlalchemy mysql-connector-python plotly
  streamlit run streamlit_exec_dashboard.py
"""

import streamlit as st
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

st.set_page_config(layout="wide", page_title="Amazon India — Executive Dashboard")

# -----------------------------
# CONFIG - Change if needed
# -----------------------------
MYSQL_HOST = "localhost"
MYSQL_USER = "root"
MYSQL_PASSWORD = "123456789"
MYSQL_DB = "amazon_india"

# -----------------------------
# DB Connection helper
# -----------------------------
@st.cache_resource(ttl=600)
def get_engine():
    conn_str = f"mysql+mysqlconnector://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}/{MYSQL_DB}"
    return create_engine(conn_str, future=True)

# -----------------------------
# Data loader
# -----------------------------
@st.cache_data(ttl=300)
def load_data(limit_rows=None):
    engine = get_engine()
    # load transactions
    q_txn = "SELECT * FROM raw_transactions_full"
    if limit_rows:
        q_txn = f"{q_txn} LIMIT {limit_rows}"
    tx = pd.read_sql(q_txn, con=engine)
    # load products if exists
    try:
        prod = pd.read_sql("SELECT * FROM raw_products", con=engine)
    except Exception:
        prod = None
    return tx, prod

# -----------------------------
# Utility cleaning helpers
# -----------------------------
def safe_to_numeric(series):
    return pd.to_numeric(series.astype(str).str.replace("₹","").str.replace(",",""), errors="coerce")

def ensure_datetime(df, col='order_date'):
    if col not in df.columns:
        return df
    df[col] = pd.to_datetime(df[col], errors='coerce', dayfirst=True)
    return df

# -----------------------------
# Main app
# -----------------------------
st.title("🏢 Executive Summary — Amazon India (2015-2025)")
st.markdown("Key metrics and revenue trend. Source: `raw_transactions_full` (staging).")

# Load data
with st.spinner("Loading data from MySQL..."):
    df_transactions, df_products = load_data()

# Basic checks
if df_transactions is None or df_transactions.shape[0] == 0:
    st.error("No transactions loaded. Please check DB and table `raw_transactions_full`.")
    st.stop()

# Clean and prepare important fields
df = df_transactions.copy()

# final_amount_inr -> numeric
if "final_amount_inr" in df.columns:
    df["final_amount_inr"] = safe_to_numeric(df["final_amount_inr"])
else:
    st.error("Column 'final_amount_inr' not found.")
    st.stop()

# order_year (fallback if missing)
if "order_year" not in df.columns or df["order_year"].isnull().all():
    df = ensure_datetime(df, "order_date")
    if "order_date" in df.columns:
        df["order_year"] = df["order_date"].dt.year
    else:
        st.error("No order date/year information available.")
        st.stop()
else:
    df["order_year"] = pd.to_numeric(df["order_year"], errors="coerce")

# customer id
if "customer_id" not in df.columns:
    st.error("Missing 'customer_id' column.")
    st.stop()

# AOV uses final_amount_inr and number of orders
df["final_amount_inr"] = df["final_amount_inr"].fillna(0)
df["order_count"] = 1

# Join category if products table exists and contains category
if df_products is not None and "product_id" in df.columns and "product_id" in df_products.columns:
    if "category" in df_products.columns:
        prod_map = df_products[["product_id","category"]].drop_duplicates(subset=["product_id"])
        df = df.merge(prod_map, on="product_id", how="left")
    else:
        # no category in products: leave df as is
        pass

# If category missing anywhere, fallback to product_id as "category"
if "category" not in df.columns or df["category"].isnull().all():
    df["category_fallback"] = df["product_id"].astype(str)
    category_col = "category_fallback"
else:
    category_col = "category"

# KPI calculations (pick last full year if possible)
years = sorted(df["order_year"].dropna().unique())
if len(years) == 0:
    st.error("No valid order_year values found after cleaning.")
    st.stop()

latest_year = int(max(years))
previous_year = latest_year - 1

def compute_kpis(filter_year=None):
    if filter_year is None:
        d = df.copy()
    else:
        d = df[df["order_year"] == filter_year]
    total_revenue = d["final_amount_inr"].sum()
    active_customers = d["customer_id"].nunique()
    aov = (d["final_amount_inr"].sum() / d["order_count"].sum()) if d["order_count"].sum() > 0 else 0
    total_orders = int(d["order_count"].sum())
    return {"revenue": total_revenue, "active_customers": active_customers, "aov": aov, "orders": total_orders}

kpis_latest = compute_kpis(latest_year)
kpis_prev = compute_kpis(previous_year)

# YoY growth (handle zero previous gracefully)
if kpis_prev["revenue"] and kpis_prev["revenue"] > 0:
    yoy_growth = (kpis_latest["revenue"] - kpis_prev["revenue"]) / kpis_prev["revenue"] * 100
else:
    yoy_growth = np.nan

# Layout: top KPI cards
col1, col2, col3, col4, col5 = st.columns(5)
col1.metric(label=f"Total Revenue ({latest_year})", value=f"₹{kpis_latest['revenue']:,.0f}",
            delta=f"{yoy_growth:.1f}% Y/Y" if not pd.isna(yoy_growth) else "N/A")
col2.metric(label="Active Customers", value=f"{kpis_latest['active_customers']:,}",
            delta=f"{kpis_latest['active_customers'] - kpis_prev['active_customers']:,} vs {previous_year}")
col3.metric(label="Average Order Value (AOV)", value=f"₹{kpis_latest['aov']:,.2f}")
col4.metric(label="Total Orders", value=f"{kpis_latest['orders']:,}")
# Top category small table
top_cat = (df[df["order_year"] == latest_year]
           .groupby(category_col)["final_amount_inr"].sum()
           .sort_values(ascending=False).reset_index().head(5))
if top_cat.empty:
    col5.write("Top Categories: No data")
else:
    col5.write("Top categories (rev):")
    col5.dataframe(top_cat.style.format({"final_amount_inr":"₹{:,}"}), height=140)

st.markdown("---")

# Revenue trend chart (yearly)
revenue_yearly = df.groupby("order_year")["final_amount_inr"].sum().reset_index().sort_values("order_year")
fig = go.Figure()
fig.add_trace(go.Scatter(x=revenue_yearly["order_year"], y=revenue_yearly["final_amount_inr"],
                         mode="lines+markers", name="Revenue"))
# Add trend line (linear fit)
z = np.polyfit(revenue_yearly["order_year"].astype(float), revenue_yearly["final_amount_inr"].astype(float), 1)
p = np.poly1d(z)
fig.add_trace(go.Scatter(x=revenue_yearly["order_year"], y=p(revenue_yearly["order_year"]),
                         mode="lines", name="Trend (linear)"))
# Annotate key years (largest pct growth)
revenue_yearly["pct_change"] = revenue_yearly["final_amount_inr"].pct_change()*100
top_growth = revenue_yearly.sort_values("pct_change", ascending=False).head(2)
for _, r in top_growth.iterrows():
    fig.add_annotation(x=r["order_year"], y=r["final_amount_inr"],
                       text=f"{r['pct_change']:.1f}% ↑", showarrow=True, arrowhead=2)

fig.update_layout(title=f"Revenue Trend ({min(revenue_yearly['order_year'])} - {max(revenue_yearly['order_year'])})",
                  xaxis_title="Year", yaxis_title="Revenue (INR)",
                  height=450)
st.plotly_chart(fig, use_container_width=True)

# Revenue break-down by top categories / products (bar)
st.markdown("### Revenue breakdown (Top categories / products)")
top_n = st.slider("Top N categories/products to show", min_value=3, max_value=20, value=8)
grouped = (df[df["order_year"] == latest_year]
           .groupby(category_col)["final_amount_inr"].sum().sort_values(ascending=False).head(top_n).reset_index())
if grouped.empty:
    st.info("No category/product data for latest year.")
else:
    fig2 = px.bar(grouped, x=category_col, y="final_amount_inr", text="final_amount_inr")
    fig2.update_traces(texttemplate="₹%{text:,.0f}", textposition="outside")
    fig2.update_layout(xaxis_tickangle=-45, yaxis_title="Revenue (INR)", height=400)
    st.plotly_chart(fig2, use_container_width=True)

# Data table preview
st.markdown("### Sample Transactions (preview)")
st.dataframe(df.sort_values("order_year", ascending=False).head(200), height=300)

# Export cleaned KPI summary to csv (button)
kpi_summary = pd.DataFrame([
    {"year": latest_year, "revenue": kpis_latest['revenue'], "active_customers": kpis_latest['active_customers'],
     "aov": kpis_latest['aov'], "orders": kpis_latest['orders']},
    {"year": previous_year, "revenue": kpis_prev['revenue'], "active_customers": kpis_prev['active_customers'],
     "aov": kpis_prev['aov'], "orders": kpis_prev['orders']}
])
csv = kpi_summary.to_csv(index=False)
st.download_button("Download KPI summary CSV", data=csv, file_name="kpi_summary.csv", mime="text/csv")

st.markdown("---")
st.caption("Notes: This dashboard uses raw staging tables. For production, use cleaned/typed tables (transactions_clean) and optimized indexes.")
