SELECT
    quarantine_reason,
    COUNT(*) AS rejected_count,
    ROUND(SUM(ABS(amount)), 2) AS total_rejected_volume
FROM read_parquet('s3://quarantine/transactions/rejected.parquet/*.parquet')
GROUP BY 1
ORDER BY rejected_count DESC
