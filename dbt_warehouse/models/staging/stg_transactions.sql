SELECT
    tx_id,
    UPPER(TRIM(entry_type)) AS entry_type,
    iban_hash,
    holder_hash,
    bic,
    CAST(amount AS DECIMAL(18, 2)) AS amount,
    currency,
    CAST(timestamp AS TIMESTAMP) AS event_timestamp,
    CAST(timestamp AS DATE) AS ledger_date
FROM read_parquet('s3://silver/transactions/masked.parquet/*.parquet')
