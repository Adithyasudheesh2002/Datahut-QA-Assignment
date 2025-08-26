#!/usr/bin/env python3
"""
Scrape Myntra (Men's T-Shirts) — beginner-friendly Selenium approach.

IMPORTANT:
- Read and honor robots.txt and the site's Terms before scraping.
- Keep requests gentle: slow scrolling, small page count, random delays.
- This script is for educational use as part of a Data Science internship task.

What it does:
- Opens Myntra Men's T-Shirts listing pages (?p=1,2,3...)
- Scrolls to load products on each page
- Extracts: Product Name, Brand, Category, MRP, Sale Price, Rating, Number of Reviews, Product URL
- Saves CSV to data/raw/myntra_men_tshirts_raw.csv

Usage:
    python scrape_myntra_tshirts.py --pages 20 --min-items 320
"""

import os
import re
import time
import csv
import random
import argparse

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from webdriver_manager.chrome import ChromeDriverManager

# ---------------------------- Config ----------------------------

CATEGORY_NAME = "Men's T-Shirts"
BASE_URL = "https://www.myntra.com/men-tshirts"
OUTPUT_PATH = os.path.join("data", "raw", "myntra_men_tshirts_raw.csv")

# ------------------------- Helpers ------------------------------

def init_driver(headless=True):
    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--window-size=1366,768")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument("--start-maximized")
    chrome_options.add_argument(
        "user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
    )

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    driver.set_page_load_timeout(60)
    return driver

def gentle_sleep(a=1.0, b=2.5):
    time.sleep(random.uniform(a, b))

def scroll_to_bottom(driver, pause=0.7, max_passes=10):
    last_height = driver.execute_script("return document.body.scrollHeight")
    passes = 0
    while passes < max_passes:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(pause)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            passes += 1
        else:
            passes = 0
        last_height = new_height

def safe_text(el):
    try:
        return el.text.strip()
    except Exception:
        return ""

def find_first(el, selectors):
    for sel in selectors:
        try:
            e = el.find_element(By.CSS_SELECTOR, sel)
            return e
        except NoSuchElementException:
            continue
    return None

def to_int(text):
    if text is None:
        return None
    digits = re.findall(r"\d+", str(text).replace(",", ""))
    if not digits:
        return None
    try:
        return int("".join(digits))
    except ValueError:
        return None

def to_float(text):
    if text is None:
        return None
    m = re.search(r"\d+(\.\d+)?", str(text))
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None

def parse_product_card(card):
    href = None
    try:
        a = card.find_element(By.TAG_NAME, "a")
        href = a.get_attribute("href")
    except Exception:
        pass

    brand_el = find_first(card, [
        "h3.product-brand",
        "div.product-productMetaInfo h3",
        "[class*='product-brand']",
    ])
    product_el = find_first(card, [
        "h4.product-product",
        "div.product-productMetaInfo h4",
        "[class*='product-product']",
    ])

    brand = safe_text(brand_el)
    product_name = safe_text(product_el)

    price_now_el = find_first(card, [
        "span.product-discountedPrice",
        "span.product-price",
        "[class*='discountedPrice']",
        "[class*='product-price']",
        "div.product-price span",
    ])
    mrp_el = find_first(card, [
        "span.product-strike",
        "[class*='product-strike']",
        "del",
    ])
    discount_el = find_first(card, [
        "span.product-discountPercentage",
        "[class*='discountPercentage']",
    ])

    price_now = to_int(safe_text(price_now_el))
    mrp = to_int(safe_text(mrp_el)) or price_now
    discount_pct = to_int(safe_text(discount_el))

    rating_el = find_first(card, [
        "div.product-ratingsContainer span",
        "[class*='ratingsContainer'] span",
        "[aria-label*='rating']",
    ])
    rating = to_float(safe_text(rating_el))

    reviews = None
    try:
        ratings_box = find_first(card, [
            "div.product-ratingsContainer",
            "[class*='ratingsContainer']",
        ])
        if ratings_box:
            text = safe_text(ratings_box)
            m = re.search(r"(\d+(\.\d+)?)([kK]?)", text.replace(",", ""))
            if m:
                num = float(m.group(1))
                if m.group(3).lower() == "k":
                    num *= 1000
                reviews = int(num)
    except Exception:
        pass

    return {
        "Product Name": product_name or None,
        "Brand": brand or None,
        "Category": CATEGORY_NAME,
        "MRP": mrp,
        "Discounted Price": price_now,
        "Rating": rating,
        "Number of Reviews": reviews,
        "Product URL": href,
    }

# --------------------------- Main -------------------------------

def main(pages=20, min_items=320, headless=True):
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    driver = init_driver(headless=headless)
    wait = WebDriverWait(driver, 30)

    seen_urls = set()
    rows = []

    try:
        for p in range(1, pages + 1):
            url = f"{BASE_URL}?p={p}"
            print(f"[Page {p}] {url}")
            driver.get(url)
            gentle_sleep(1.5, 3.0)

            try:
                wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "li.product-base, li[class*='product']"))
                )
            except TimeoutException:
                print("  ! Timed out waiting for product grid; continuing")
                continue

            scroll_to_bottom(driver, pause=0.6, max_passes=8)
            gentle_sleep(0.8, 1.6)

            cards = driver.find_elements(By.CSS_SELECTOR, "li.product-base")
            if not cards:
                cards = driver.find_elements(By.CSS_SELECTOR, "li[class*='product']")
            print(f"  Found {len(cards)} cards on page {p}")

            new_count = 0
            for c in cards:
                data = parse_product_card(c)
                url = data.get("Product URL")
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)
                rows.append(data)
                new_count += 1

            print(f"  Added {new_count} new products; total so far: {len(rows)}")
            gentle_sleep(1.0, 2.0)

            if len(rows) >= min_items:
                print(f"Reached desired minimum items ({min_items}). Stopping.")
                break

    finally:
        driver.quit()

    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "Product Name", "Brand", "Category", "MRP", "Discounted Price",
            "Rating", "Number of Reviews", "Product URL"
        ])
        writer.writeheader()
        for r in rows:
            writer.writerow(r)

    print(f"Saved {len(rows)} rows to {OUTPUT_PATH}")
    if len(rows) < min_items:
        print("NOTE: Fewer items than requested were found. You can increase --pages or try again later.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=int, default=20, help="Max number of listing pages to visit")
    parser.add_argument("--min-items", type=int, default=320, help="Stop after collecting at least this many products")
    parser.add_argument("--no-headless", action="store_true", help="Run with a visible browser window")
    args = parser.parse_args()
    main(pages=args.pages, min_items=args.min_items, headless=not args.no_headless)
