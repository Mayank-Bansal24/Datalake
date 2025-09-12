"""Pydantic models for the e-commerce data ingestion service."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Product Catalog (hardcoded reference data for the order form)
# ---------------------------------------------------------------------------

PRODUCT_CATALOG: list[dict[str, object]] = [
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


# ---------------------------------------------------------------------------
# Domain Models
# ---------------------------------------------------------------------------

class OrderItem(BaseModel):
    """A single line item inside an order."""

    product_name: str
    quantity: int = Field(ge=1)
    unit_price: float = Field(ge=0)


class CustomerCreate(BaseModel):
    """Payload for creating a new customer."""

    name: str
    email: str
    phone: str = ""
    address: str = ""


class Customer(BaseModel):
    """Full customer record as stored in Iceberg."""

    customer_id: str
    name: str
    email: str
    phone: str
    address: str
    created_at: str


class OrderCreate(BaseModel):
    """Payload for creating a new order."""

    customer_id: str
    status: str = "pending"
    items: list[OrderItem] = []


class Order(BaseModel):
    """Full order record as stored in Iceberg."""

    order_id: str
    customer_id: str
    status: str
    total_amount: float
    items_json: str
    created_at: str


class PaymentCreate(BaseModel):
    """Payload for creating a new payment."""

    order_id: str
    amount: float = Field(ge=0)
    payment_method: str = "credit_card"
    status: str = "pending"


class Payment(BaseModel):
    """Full payment record as stored in Iceberg."""

    payment_id: str
    order_id: str
    amount: float
    payment_method: str
    status: str
    created_at: str


class StatsResponse(BaseModel):
    """Summary statistics for the dashboard."""

    total_customers: int = 0
    total_orders: int = 0
    total_payments: int = 0
    total_revenue: float = 0.0
