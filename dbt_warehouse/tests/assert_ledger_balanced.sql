-- BaFin MaRisk Double-Entry Reconciliation Gate
-- Fails the dbt build if total_debits != total_credits across any ledger date
SELECT
    ledger_date,
    currency,
    total_debits,
    total_credits,
    net_variance
FROM {{ ref('mart_daily_ledger') }}
WHERE total_debits != total_credits
   OR net_variance != 0
