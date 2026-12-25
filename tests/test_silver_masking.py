import pytest
from pyspark.sql import SparkSession

from src.spark_jobs.silver_pii_masking import apply_compliance_rules


@pytest.fixture(scope="module")
def spark():
    session = (
        SparkSession.builder.master("local[1]")
        .appName("TestSilverPIIMasking")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_zero_raw_pii_leaks_into_silver(spark):
    sample_data = [
        {
            "tx_id": "tx-001",
            "entry_type": "DEBIT",
            "iban": "DE89370400440532013000",
            "holder_name": "Lukas Mueller",
            "bic": "COBADEFFXXX",
            "amount": 250.00,
            "currency": "EUR",
            "timestamp": "2026-12-25T10:00:00Z",
        },
        {
            "tx_id": "tx-002",
            "entry_type": "DEBIT",
            "iban": "INVALID_IBAN",
            "holder_name": "Anna Schmidt",
            "bic": "DEUTDEFFXXX",
            "amount": 100.00,
            "currency": "EUR",
            "timestamp": "2026-12-25T10:01:00Z",
        },
    ]

    df = spark.createDataFrame(sample_data)
    silver_df, quarantine_df = apply_compliance_rules(df, salt="test-salt-2026")

    assert silver_df.count() == 1
    assert quarantine_df.count() == 1

    # Verify raw PII columns are completely dropped from Silver
    assert "iban" not in silver_df.columns
    assert "holder_name" not in silver_df.columns
    assert "iban_hash" in silver_df.columns
    assert "holder_hash" in silver_df.columns

    # Verify quarantined row has explicit rejection reason
    quarantine_row = quarantine_df.collect()[0]
    assert quarantine_row["quarantine_reason"] == "INVALID_DE_IBAN"