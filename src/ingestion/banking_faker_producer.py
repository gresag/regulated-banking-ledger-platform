import json
import os
import random
import uuid
from datetime import datetime, timezone

import boto3
from botocore.client import Config
from faker import Faker

fake = Faker("de_DE")


def generate_transaction_pairs(num_pairs: int = 100, error_rate: float = 0.02) -> list[dict]:
    """Generate paired DEBIT/CREDIT SEPA entries plus intentional ~2% malformed rows."""
    records: list[dict] = []
    now_iso = datetime.now(timezone.utc).isoformat()

    for _ in range(num_pairs):
        tx_id = str(uuid.uuid4())
        amount = round(random.uniform(15.0, 5000.0), 2)
        sender_iban = fake.iban()
        receiver_iban = fake.iban()
        sender_name = fake.name()
        receiver_name = fake.name()

        # Inject ~2% malformed records to verify quarantine isolation
        if random.random() < error_rate:
            if random.choice([True, False]):
                sender_iban = "INVALID_IBAN_123"
            else:
                amount = -50.00

        records.append(
            {
                "tx_id": tx_id,
                "entry_type": "DEBIT",
                "iban": sender_iban,
                "holder_name": sender_name,
                "bic": fake.swift(length=11),
                "amount": amount,
                "currency": "EUR",
                "timestamp": now_iso,
            }
        )
        records.append(
            {
                "tx_id": tx_id,
                "entry_type": "CREDIT",
                "iban": receiver_iban,
                "holder_name": receiver_name,
                "bic": fake.swift(length=11),
                "amount": amount,
                "currency": "EUR",
                "timestamp": now_iso,
            }
        )

    return records


def upload_to_bronze(records: list[dict]) -> str:
    """Upload JSONL batch to MinIO bronze bucket using scoped svc-ingest IAM user."""
    endpoint = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
    access_key = os.getenv("INGEST_ACCESS_KEY", "svc-ingest")
    secret_key = os.getenv("INGEST_SECRET_KEY", "ingest-secret-key-2026")
    region = os.getenv("MINIO_REGION", "eu-central-1")

    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
        config=Config(signature_version="s3v4"),
    )

    today = datetime.now(timezone.utc)
    key = f"transactions/{today:%Y/%m/%d}/batch_{today:%H%M%S}.jsonl"
    payload = "\n".join(json.dumps(row, ensure_ascii=False) for row in records)

    s3.put_object(Bucket="bronze", Key=key, Body=payload.encode("utf-8"))
    print(f"Uploaded {len(records)} ledger entries to s3://bronze/{key}")
    return key


if __name__ == "__main__":
    batch = generate_transaction_pairs(num_pairs=100)
    upload_to_bronze(batch)
