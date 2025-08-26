#!/usr/bin/env python3
"""
Clean, analyze, and visualize the scraped data.

Input:
  data/raw/myntra_men_tshirts_raw.csv   (from the scraper)

Outputs:
  data/clean/myntra_men_tshirts_clean.csv
  outputs/figures/1_hist_prices.png
  outputs/figures/2_bar_avg_discount_by_brand.png
  outputs/figures/3_box_price_distribution.png
  outputs/figures/4_scatter_rating_vs_discount.png
  docs/analysis_summary.txt

Run:
    python clean_analyze_visualize.py
"""

import os
import re
import math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

RAW_CSV = os.path.join("data", "raw", "myntra_men_tshirts_raw.csv")
CLEAN_CSV = os.path.join("data", "clean", "myntra_men_tshirts_clean.csv")
FIG_DIR = os.path.join("outputs", "figures")
DOCS_DIR = "docs"

os.makedirs(os.path.dirname(CLEAN_CSV), exist_ok=True)
os.makedirs(FIG_DIR, exist_ok=True)
os.makedirs(DOCS_DIR, exist_ok=True)

def load_raw(path):
    df = pd.read_csv(path)
    return df

def standardize_brand(brand):
    if pd.isna(brand) or not str(brand).strip():
        return np.nan
    b = str(brand).strip()

    # Normalize spacing, case, punctuation
    b_norm = re.sub(r"[\.\-_,]+", " ", b).strip().lower()
    # Common quick fixes (extend this dictionary as needed based on your data)
    fixes = {
        "nike inc": "nike",
        "adidas originals": "adidas",
        "levis": "levi's",
        "us polo assn": "u.s. polo assn.",
        "h m": "h&m",
        "jack jones": "jack & jones",
        "under armour": "under armour",
        "puma": "puma",
    }
    if b_norm in fixes:
        return fixes[b_norm]

    # If brand contains known tokens, map to the token
    tokens = b_norm.split()
    known = {"nike", "adidas", "puma", "levi's", "u.s.", "polo", "assn", "h&m",
             "tommy", "hilfiger", "hrx", "roadster", "uspolo", "u.s. polo assn."}
    for t in tokens:
        if t in known:
            # Rebuild for some cases
            if t == "u.s.":
                return "u.s. polo assn."
            if t == "uspolo":
                return "u.s. polo assn."
            return t if t != "polo" and t != "assn" else "u.s. polo assn."
    # Fallback: title-case cleaned string
    return " ".join(w.capitalize() for w in b_norm.split())

def parse_int(x):
    if pd.isna(x):
        return np.nan
    s = str(x)
    m = re.findall(r"\d+", s.replace(",", ""))
    if not m:
        return np.nan
    try:
        return int("".join(m))
    except:
        return np.nan

def parse_float(x):
    if pd.isna(x):
        return np.nan
    s = str(x)
    m = re.search(r"\d+(\.\d+)?", s)
    if not m:
        return np.nan
    try:
        return float(m.group(0))
    except:
        return np.nan

def compute_discount_pct(mrp, price):
    if pd.isna(mrp) or pd.isna(price) or mrp <= 0:
        return np.nan
    return round(100.0 * (mrp - price) / mrp, 2)

def main():
    # Load
    if not os.path.exists(RAW_CSV):
        raise FileNotFoundError(f"Raw CSV not found at {RAW_CSV}. Run the scraper first.")
    df = load_raw(RAW_CSV)

    # Basic clean
    df["Product URL"] = df["Product URL"].astype(str).str.strip()
    df = df.drop_duplicates(subset=["Product URL"], keep="first")

    # Handle missing values
    df["Product Name"] = df["Product Name"].replace("", np.nan)
    df["Brand"] = df["Brand"].replace("", np.nan)

    # Convert prices/ratings to numeric
    df["MRP"] = df["MRP"].apply(parse_int)
    df["Discounted Price"] = df["Discounted Price"].apply(parse_int)
    df["Rating"] = df["Rating"].apply(parse_float)
    df["Number of Reviews"] = df["Number of Reviews"].apply(parse_int)

    # Standardize brand names
    df["Brand Std"] = df["Brand"].apply(standardize_brand)

    # Compute discount percentage
    df["Discount %"] = df.apply(lambda r: compute_discount_pct(r["MRP"], r["Discounted Price"]), axis=1)

    # Save cleaned
    df.to_csv(CLEAN_CSV, index=False)
    print(f"Saved cleaned data to {CLEAN_CSV} — {len(df)} rows.")

    # ------------------- Analysis -------------------
    lines = []
    def w(line=""):
        print(line)
        lines.append(line)

    w("=== Descriptive Statistics ===")
    for col in ["MRP", "Discounted Price", "Rating"]:
        desc = df[col].describe().to_dict()
        w(f"{col}: " + ", ".join([f"{k}={round(v,2) if isinstance(v,(int,float)) else v}" for k,v in desc.items()]))

    # Brand analysis: Top 5 brands by number of products
    w("\n=== Top 5 Brands by Product Count ===")
    top5 = df["Brand Std"].value_counts().head(5)
    for brand, count in top5.items():
        w(f"{brand}: {count} products")

    # Discount analysis: Which brands give highest average discount (min 5 products for stability)?
    w("\n=== Brands with Highest Average Discount (min 5 products) ===")
    brand_disc = (
        df.groupby("Brand Std")
        .agg(count=("Product URL", "count"), avg_disc=("Discount %", "mean"))
        .query("count >= 5")
        .sort_values("avg_disc", ascending=False)
        .head(10)
    )
    for brand, row in brand_disc.iterrows():
        w(f"{brand}: avg discount {row['avg_disc']:.2f}% (n={int(row['count'])})")

    # Category-specific insights (simple examples):
    w("\n=== Category Insights (T-Shirts) ===")
    if df["Discount %"].notna().any():
        high_disc = df["Discount %"].quantile(0.90)
        w(f"Top 10% discount threshold: {high_disc:.2f}%")
    if df["Rating"].notna().any():
        high_rating = df["Rating"].quantile(0.90)
        w(f"Top 10% rating threshold: {high_rating:.2f} stars")

    with open(os.path.join(DOCS_DIR, "analysis_summary.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # ------------------- Visualizations -------------------
    # 1) Histogram – Distribution of product prices (use Discounted Price)
    plt.figure()
    df["Discounted Price"].dropna().astype(float).plot(kind="hist", bins=30, title="Price Distribution (Discounted Price)")
    plt.xlabel("Price (INR)")
    plt.ylabel("Count")
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "1_hist_prices.png"), dpi=150)
    plt.close()

    # 2) Bar chart – Average discount percentage by brand (Top 10 brands by count)
    top_brands = df["Brand Std"].value_counts().head(10).index
    avg_disc_by_brand = (
        df[df["Brand Std"].isin(top_brands)]
        .groupby("Brand Std")["Discount %"].mean()
        .sort_values(ascending=False)
    )
    plt.figure()
    avg_disc_by_brand.plot(kind="bar", title="Average Discount % by Brand (Top 10 by volume)")
    plt.ylabel("Average Discount (%)")
    plt.xlabel("Brand")
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "2_bar_avg_discount_by_brand.png"), dpi=150)
    plt.close()

    # 3) Box plot – Price distribution across chosen category
    # (Single category; we show the overall price distribution.)
    plt.figure()
    df["Discounted Price"].dropna().astype(float).plot(kind="box", title="Price Distribution (Box Plot)")
    plt.ylabel("Price (INR)")
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "3_box_price_distribution.png"), dpi=150)
    plt.close()

    # 4) Scatter plot – Ratings vs Discount Percentage
    plt.figure()
    scatter_df = df[["Rating", "Discount %"]].dropna()
    plt.scatter(scatter_df["Rating"], scatter_df["Discount %"])
    plt.title("Ratings vs Discount %")
    plt.xlabel("Rating (stars)")
    plt.ylabel("Discount (%)")
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "4_scatter_rating_vs_discount.png"), dpi=150)
    plt.close()

    print(f"Saved figures to {FIG_DIR}")
    print("Wrote analysis summary to docs/analysis_summary.txt")

if __name__ == "__main__":
    main()
