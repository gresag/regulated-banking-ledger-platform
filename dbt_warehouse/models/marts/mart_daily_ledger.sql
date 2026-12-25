SELECT
    ledger_date,
    currency,
    COUNT(*) AS total_transfers,
    SUM(debit_amount) AS total_debits,
    SUM(credit_amount) AS total_credits,
    SUM(balance_diff) AS net_variance
FROM {{ ref('int_ledger_entries') }}
GROUP BY 1, 2
ORDER BY 1 DESC
