"""Seed data generator for the datalake.

Sends sample customers, orders, and payments to the FastAPI ingestion
endpoints to populate the Bronze layer with realistic demo data.

Usage:
    python scripts/seed_data.py [--base-url http://localhost:8000] [--customers 20] [--orders 50] [--payments 40]
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from datetime import datetime, timezone

import requests

# ---------------------------------------------------------------------------
# Sample data pools
# ---------------------------------------------------------------------------

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun",
    "Sai", "Reyansh", "Krishna", "Ishaan", "Dhruv",
    "Ananya", "Diya", "Priya", "Kavya", "Saanvi",
    "Meera", "Isha", "Tanvi", "Riya", "Nisha",
    "James", "Emma", "Oliver", "Sophia", "Liam",
    "Mia", "Noah", "Isabella", "Ethan", "Charlotte",
]

LAST_NAMES = [
    "Sharma", "Patel", "Gupta", "Singh", "Kumar",
    "Mehta", "Joshi", "Shah", "Bansal", "Agarwal",
    "Smith", "Johnson", "Williams", "Brown", "Jones",
    "Garcia", "Miller", "Davis", "Rodriguez", "Wilson",
]

DOMAINS = ["gmail.com", "outlook.com", "yahoo.com", "proton.me", "company.io"]

CITIES = [
    "Mumbai", "Delhi", "Bangalore", "Hyderabad", "Chennai",
    "Pune", "Jaipur", "Ahmedabad", "Kolkata", "Lucknow",
    "New York", "San Francisco", "London", "Berlin", "Tokyo",
]

PHONE_PREFIXES = ["+91-98", "+91-99", "+91-70", "+1-555", "+44-20"]

# Must match the product catalog in models.py
PRODUCTS = [
    {"name": "Wireless Bluetooth Headphones", "price": 79.99},
    {"name": "USB-C Fast Charger", "price": 24.99},
    {"name": "Mechanical Keyboard RGB", "price": 129.99},
    {"name": "Ergonomic Mouse", "price": 49.99},
    {"name": "27\" 4K Monitor", "price": 349.99},
    {"name": "Laptop Stand Aluminum", "price": 39.99},
    {"name": "Webcam 1080p HD", "price": 59.99},
    {"name": "Portable SSD 1TB", "price": 89.99},
    {"name": "Smart LED Desk Lamp", "price": 34.99},
    {"name": "Noise Cancelling Earbuds", "price": 149.99},
    {"name": "USB Hub 7-Port", "price": 29.99},
    {"name": "Wireless Charging Pad", "price": 19.99},
    {"name": "Gaming Controller", "price": 59.99},
    {"name": "HDMI Cable 2m", "price": 12.99},
    {"name": "Screen Protector Pack", "price": 9.99},
]

ORDER_STATUSES = ["pending", "confirmed", "shipped", "delivered", "cancelled"]
PAYMENT_METHODS = ["credit_card", "debit_card", "upi", "net_banking", "cash"]
PAYMENT_STATUSES = ["completed", "completed", "completed", "pending", "failed"]  # weighted toward completed


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------

def random_name() -> str:
    return f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"


def random_email(name: str) -> str:
    local = name.lower().replace(" ", ".") + str(random.randint(1, 999))
    return f"{local}@{random.choice(DOMAINS)}"


def random_phone() -> str:
    return f"{random.choice(PHONE_PREFIXES)}{random.randint(10000000, 99999999)}"


def random_address() -> str:
    return f"{random.randint(1, 500)}, {random.choice(['MG Road', 'Park Street', 'Brigade Road', 'Main Street', 'High Street', 'Station Road', 'Ring Road'])}, {random.choice(CITIES)}"


def random_order_items() -> list[dict]:
    count = random.randint(1, 4)
    items = random.sample(PRODUCTS, count)
    return [
        {
            "product_name": item["name"],
            "quantity": random.randint(1, 3),
            "unit_price": item["price"],
        }
        for item in items
    ]


# ---------------------------------------------------------------------------
# Seeding logic
# ---------------------------------------------------------------------------

def seed_customers(base_url: str, count: int) -> list[str]:
    """Create customers and return their IDs."""
    print(f"\n🧑 Seeding {count} customers...")
    customer_ids = []

    for i in range(count):
        name = random_name()
        email = random_email(name)
        data = {
            "name": name,
            "email": email,
            "phone": random_phone(),
            "address": random_address(),
        }

        try:
            resp = requests.post(
                f"{base_url}/customers",
                data=data,
                allow_redirects=False,
                timeout=10,
            )
            if resp.status_code in (200, 303):
                print(f"  ✓ [{i+1}/{count}] {name}")
            else:
                print(f"  ✗ [{i+1}/{count}] {name} — HTTP {resp.status_code}")
        except requests.RequestException as e:
            print(f"  ✗ [{i+1}/{count}] {name} — {e}")

        time.sleep(0.1)

    # Fetch all customer IDs
    try:
        resp = requests.get(f"{base_url}/api/customers", timeout=10)
        if resp.ok:
            customers = resp.json()
            customer_ids = [c["customer_id"] for c in customers]
    except Exception:
        pass

    print(f"  📊 {len(customer_ids)} customers available")
    return customer_ids


def seed_orders(base_url: str, customer_ids: list[str], count: int) -> list[str]:
    """Create orders and return their IDs."""
    print(f"\n📦 Seeding {count} orders...")

    if not customer_ids:
        print("  ⚠️  No customer IDs available — skipping orders")
        return []

    for i in range(count):
        items = random_order_items()
        data = {
            "customer_id": random.choice(customer_ids),
            "status": random.choice(ORDER_STATUSES),
            "items_json": json.dumps(items),
        }

        try:
            resp = requests.post(
                f"{base_url}/orders",
                data=data,
                allow_redirects=False,
                timeout=10,
            )
            total = sum(it["unit_price"] * it["quantity"] for it in items)
            if resp.status_code in (200, 303):
                print(f"  ✓ [{i+1}/{count}] {len(items)} items, ${total:.2f}")
            else:
                print(f"  ✗ [{i+1}/{count}] HTTP {resp.status_code}")
        except requests.RequestException as e:
            print(f"  ✗ [{i+1}/{count}] {e}")

        time.sleep(0.1)

    # Fetch order IDs
    order_ids = []
    try:
        resp = requests.get(f"{base_url}/api/orders", timeout=10)
        if resp.ok:
            orders = resp.json()
            order_ids = [o["order_id"] for o in orders]
    except Exception:
        pass

    print(f"  📊 {len(order_ids)} orders available")
    return order_ids


def seed_payments(base_url: str, order_ids: list[str], count: int) -> None:
    """Create payments against existing orders."""
    print(f"\n💳 Seeding {count} payments...")

    if not order_ids:
        print("  ⚠️  No order IDs available — skipping payments")
        return

    for i in range(count):
        amount = round(random.uniform(10.0, 500.0), 2)
        data = {
            "order_id": random.choice(order_ids),
            "amount": str(amount),
            "payment_method": random.choice(PAYMENT_METHODS),
            "status": random.choice(PAYMENT_STATUSES),
        }

        try:
            resp = requests.post(
                f"{base_url}/payments",
                data=data,
                allow_redirects=False,
                timeout=10,
            )
            if resp.status_code in (200, 303):
                print(f"  ✓ [{i+1}/{count}] ${amount:.2f} via {data['payment_method']}")
            else:
                print(f"  ✗ [{i+1}/{count}] HTTP {resp.status_code}")
        except requests.RequestException as e:
            print(f"  ✗ [{i+1}/{count}] {e}")

        time.sleep(0.1)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the datalake with sample data")
    parser.add_argument("--base-url", default="http://localhost:8000", help="FastAPI base URL")
    parser.add_argument("--customers", type=int, default=20, help="Number of customers")
    parser.add_argument("--orders", type=int, default=50, help="Number of orders")
    parser.add_argument("--payments", type=int, default=40, help="Number of payments")
    args = parser.parse_args()

    print("=" * 50)
    print("🌊 Datalake Seed Data Generator")
    print("=" * 50)
    print(f"Target: {args.base_url}")
    print(f"Customers: {args.customers} | Orders: {args.orders} | Payments: {args.payments}")

    # Check FastAPI is running
    try:
        resp = requests.get(f"{args.base_url}/health", timeout=5)
        if not resp.ok:
            print(f"\n❌ FastAPI health check failed (HTTP {resp.status_code})")
            sys.exit(1)
    except requests.ConnectionError:
        print(f"\n❌ Cannot connect to FastAPI at {args.base_url}")
        print("   Make sure the stack is running: docker-compose up -d")
        sys.exit(1)

    print("\n✅ FastAPI is healthy")

    customer_ids = seed_customers(args.base_url, args.customers)
    order_ids = seed_orders(args.base_url, customer_ids, args.orders)
    seed_payments(args.base_url, order_ids, args.payments)

    print("\n" + "=" * 50)
    print("✅ Seeding complete!")
    print("=" * 50)
    print(f"\n🔗 Open the dashboard: http://localhost:8501")
    print(f"🔗 Open the API forms: {args.base_url}")
    print(f"\n⏳ Wait ~30s for the ETL pipeline to process Bronze → Silver → Gold")


if __name__ == "__main__":
    main()
