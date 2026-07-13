"""
register_connectors.py
One-shot script that registers the Debezium PostgreSQL source connector
with Kafka Connect via its REST API.
"""

import os
import sys
import time

import requests

KAFKA_CONNECT_URL = os.getenv("KAFKA_CONNECT_URL", "http://kafka-connect:8083")
APP_POSTGRES_HOST = os.getenv("APP_POSTGRES_HOST", "postgres-app")
APP_POSTGRES_PORT = os.getenv("APP_POSTGRES_PORT", "5432")
APP_POSTGRES_DB   = os.getenv("APP_POSTGRES_DB",   "loandb")
APP_POSTGRES_USER = os.getenv("APP_POSTGRES_USER", "loanuser")
APP_POSTGRES_PASSWORD = os.getenv("APP_POSTGRES_PASSWORD", "loanpass2025")

CONNECTOR_NAME = "debezium-loan-connector"

CONNECTOR_CONFIG = {
    "name": CONNECTOR_NAME,
    "config": {
        "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
        "database.hostname": APP_POSTGRES_HOST,
        "database.port": APP_POSTGRES_PORT,
        "database.user": APP_POSTGRES_USER,
        "database.password": APP_POSTGRES_PASSWORD,
        "database.dbname": APP_POSTGRES_DB,
        "database.server.name": "loandb",
        "plugin.name": "pgoutput",
        "publication.name": "debezium_pub",
        "slot.name": "debezium_slot",
        "table.include.list": (
            "public.branches,"
            "public.customers,"
            "public.loan_officers,"
            "public.loan_applications,"
            "public.loan_accounts,"
            "public.emi_repayments"
        ),
        "topic.prefix": "cdc",
        "key.converter": "org.apache.kafka.connect.json.JsonConverter",
        "value.converter": "org.apache.kafka.connect.json.JsonConverter",
        "key.converter.schemas.enable": "false",
        "value.converter.schemas.enable": "true",
        "decimal.handling.mode": "double",
        "time.precision.mode": "connect",
        "snapshot.mode": "initial",
        "heartbeat.interval.ms": "10000",
        "tombstones.on.delete": "false",
    },
}


def wait_for_connect(max_retries: int = 60, sleep_s: int = 5) -> bool:
    print(f"Waiting for Kafka Connect at {KAFKA_CONNECT_URL} ...")
    for attempt in range(1, max_retries + 1):
        try:
            r = requests.get(f"{KAFKA_CONNECT_URL}/connectors", timeout=5)
            if r.status_code == 200:
                print("Kafka Connect is ready.")
                return True
        except Exception:
            pass
        print(f"  Attempt {attempt}/{max_retries} — not ready, retrying in {sleep_s}s ...")
        time.sleep(sleep_s)
    return False


def connector_exists() -> bool:
    try:
        r = requests.get(
            f"{KAFKA_CONNECT_URL}/connectors/{CONNECTOR_NAME}", timeout=10
        )
        return r.status_code == 200
    except Exception:
        return False


def register_connector() -> bool:
    print(f"Registering connector '{CONNECTOR_NAME}' ...")
    try:
        r = requests.post(
            f"{KAFKA_CONNECT_URL}/connectors",
            json=CONNECTOR_CONFIG,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )
        if r.status_code in (200, 201):
            print(f"Connector registered successfully.")
            print(f"Response: {r.json()}")
            return True
        else:
            print(f"Failed — HTTP {r.status_code}: {r.text}")
            return False
    except Exception as e:
        print(f"Exception during registration: {e}")
        return False


if __name__ == "__main__":
    if not wait_for_connect():
        print("ERROR: Kafka Connect did not become ready in time.")
        sys.exit(1)

    time.sleep(5)  # extra buffer after Connect reports ready

    if connector_exists():
        print(f"Connector '{CONNECTOR_NAME}' already exists — skipping.")
        sys.exit(0)

    if not register_connector():
        sys.exit(1)

    print("Done.")
