import json
import os
from datetime import datetime, timezone

import boto3
from botocore.client import Config
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

DE_IBAN_REGEX = r"^DE[0-9]{20}$"


def build_spark_session() -> SparkSession:
    """Create a SparkSession configured for local MinIO S3A access."""
    endpoint = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
    access_key = os.getenv("ETL_ACCESS_KEY", "svc-spark-etl")
    secret_key = os.getenv("ETL_SECRET_KEY", "spark-etl-secret-key-2026")

    return (
        SparkSession.builder.appName("RegulatedBankingSilverPIIMasking")
        .config(
            "spark.jars.packages",
            "org.apache.hadoop:hadoop-aws:3.3.4,com.amazonaws:aws-java-sdk-bundle:1.12.262",
        )
        .config("spark.hadoop.fs.s3a.endpoint", endpoint)
        .config("spark.hadoop.fs.s3a.access.key", access_key)
        .config("spark.hadoop.fs.s3a.secret.key", secret_key)
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
        .getOrCreate()
    )


def apply_compliance_rules(df: DataFrame, salt: str) -> tuple[DataFrame, DataFrame]:
    """Split valid rows (DSGVO salted SHA-256 masked) from invalid rows (quarantine)."""
    flagged = df.withColumn(
        "quarantine_reason",
        F.when(~F.col("iban").rlike(DE_IBAN_REGEX), F.lit("INVALID_DE_IBAN"))
        .when(F.col("amount") <= 0, F.lit("NON_POSITIVE_AMOUNT"))
        .otherwise(F.lit(None)),
    )

    quarantine_df = flagged.filter(F.col("quarantine_reason").isNotNull())

    silver_df = (
        flagged.filter(F.col("quarantine_reason").isNull())
        .drop("quarantine_reason")
        .withColumn("iban_hash", F.sha2(F.concat(F.lit(salt), F.col("iban")), 256))
        .withColumn("holder_hash", F.sha2(F.concat(F.lit(salt), F.col("holder_name")), 256))
        .drop("iban", "holder_name")
    )

    return silver_df, quarantine_df


def write_audit_log(valid_count: int, quarantine_count: int) -> None:
    """Write immutable run summary to WORM-locked audit-logs bucket."""
    endpoint = os.getenv("MINIO_ENDPOINT", "http://localhost:9000")
    access_key = os.getenv("ETL_ACCESS_KEY", "svc-spark-etl")
    secret_key = os.getenv("ETL_SECRET_KEY", "spark-etl-secret-key-2026")
    region = os.getenv("MINIO_REGION", "eu-central-1")

    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
        config=Config(signature_version="s3v4"),
    )

    now = datetime.now(timezone.utc)
    audit_payload = {
        "job": "silver_pii_masking",
        "timestamp_utc": now.isoformat(),
        "region": region,
        "valid_records_written": valid_count,
        "quarantined_records_written": quarantine_count,
    }

    key = f"etl/silver_masking_run_{now:%Y%m%d_%H%M%S}.json"
    s3.put_object(
        Bucket="audit-logs",
        Key=key,
        Body=json.dumps(audit_payload, indent=2).encode("utf-8"),
    )


def run_job() -> None:
    salt = os.getenv("PII_HASH_SALT", "dsgvo-frankfurt-salt-2026")
    spark = build_spark_session()

    raw_df = spark.read.json("s3a://bronze/transactions/*/*/*/*.jsonl")
    silver_df, quarantine_df = apply_compliance_rules(raw_df, salt=salt)

    valid_count = silver_df.count()
    quarantine_count = quarantine_df.count()

    silver_df.write.mode("overwrite").parquet("s3a://silver/transactions/masked.parquet")
    if quarantine_count > 0:
        quarantine_df.write.mode("overwrite").parquet("s3a://quarantine/transactions/rejected.parquet")

    write_audit_log(valid_count=valid_count, quarantine_count=quarantine_count)
    print(f"Silver records: {valid_count} | Quarantined records: {quarantine_count}")
    spark.stop()


if __name__ == "__main__":
    run_job()
