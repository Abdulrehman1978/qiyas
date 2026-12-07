"""A small, reproducible Saudi retail dataset for demos and tests."""

from __future__ import annotations

import random
from datetime import date, timedelta

CITIES = [("الرياض", "Riyadh", "الوسطى", "Central"), ("جدة", "Jeddah", "الغربية", "Western"),
          ("مكة المكرمة", "Makkah", "الغربية", "Western"), ("الدمام", "Dammam", "الشرقية", "Eastern"),
          ("الخبر", "Khobar", "الشرقية", "Eastern"), ("المدينة المنورة", "Madinah", "الغربية", "Western"),
          ("أبها", "Abha", "الجنوبية", "Southern")]
CATEGORIES = ["Dates & sweets", "Coffee", "Abayas", "Perfume (oud)", "Electronics"]
CHANNELS = ["App", "Website", "Store"]
METHODS = ["mada", "Apple Pay", "Installments", "Cash on delivery"]


def build(con, seed: int = 7, customers: int = 60, orders: int = 400, arabic: bool = False) -> None:
    """Create customers, orders, order_lines, products and payments in a DuckDB connection."""
    rnd = random.Random(seed)
    con.execute("CREATE OR REPLACE TABLE customers (customer_id INT, city VARCHAR, region VARCHAR)")
    con.execute("CREATE OR REPLACE TABLE products (product_id INT, category VARCHAR, price DECIMAL(10,2))")
    con.execute("CREATE OR REPLACE TABLE orders (order_id INT, customer_id INT, order_date DATE, "
                "channel VARCHAR, shipping_fee DECIMAL(10,2))")
    con.execute("CREATE OR REPLACE TABLE order_lines (line_id INT, order_id INT, product_id INT, "
                "quantity INT, unit_price DECIMAL(10,2))")
    con.execute("CREATE OR REPLACE TABLE payments (payment_id INT, order_id INT, amount DECIMAL(10,2), "
                "method VARCHAR)")
    custs = []
    for c in range(1, customers + 1):
        ar_city, en_city, ar_reg, en_reg = rnd.choice(CITIES)
        custs.append((c, ar_city if arabic else en_city, ar_reg if arabic else en_reg))
    con.executemany("INSERT INTO customers VALUES (?, ?, ?)", custs)
    prods = [(p, CATEGORIES[p % len(CATEGORIES)], round(rnd.uniform(15, 900), 2)) for p in range(1, 41)]
    con.executemany("INSERT INTO products VALUES (?, ?, ?)", prods)
    start = date(2026, 1, 1)
    o_rows, l_rows, p_rows = [], [], []
    line_id = pay_id = 0
    for o in range(1, orders + 1):
        cust = rnd.randint(1, customers)
        when = start + timedelta(days=rnd.randint(0, 180))
        fee = rnd.choice([0, 0, 15, 25, 35])
        o_rows.append((o, cust, when, rnd.choice(CHANNELS), fee))
        total = fee
        for _ in range(rnd.choice([1, 1, 2, 3, 4])):
            line_id += 1
            pid, _, price = rnd.choice(prods)
            qty = rnd.choice([1, 1, 1, 2, 3])
            l_rows.append((line_id, o, pid, qty, price))
            total += qty * price
        method = rnd.choice(METHODS)
        parts = 4 if method == "Installments" else 1
        share = round(total / parts, 2)
        for i in range(parts):
            pay_id += 1
            amount = round(total - share * (parts - 1), 2) if i == parts - 1 else share
            p_rows.append((pay_id, o, amount, method))
    con.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", o_rows)
    con.executemany("INSERT INTO order_lines VALUES (?, ?, ?, ?, ?)", l_rows)
    con.executemany("INSERT INTO payments VALUES (?, ?, ?, ?)", p_rows)
