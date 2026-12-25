WITH debits AS (
    SELECT
        tx_id,
        ledger_date,
        currency,
        iban_hash AS sender_iban_hash,
        amount AS debit_amount
    FROM {{ ref('stg_transactions') }}
    WHERE entry_type = 'DEBIT'
),

credits AS (
    SELECT
        tx_id,
        iban_hash AS receiver_iban_hash,
        amount AS credit_amount
    FROM {{ ref('stg_transactions') }}
    WHERE entry_type = 'CREDIT'
)

SELECT
    COALESCE(d.tx_id, c.tx_id) AS tx_id,
    d.ledger_date,
    d.currency,
    d.sender_iban_hash,
    c.receiver_iban_hash,
    COALESCE(d.debit_amount, 0.00) AS debit_amount,
    COALESCE(c.credit_amount, 0.00) AS credit_amount,
    COALESCE(d.debit_amount, 0.00) - COALESCE(c.credit_amount, 0.00) AS balance_diff
FROM debits d
FULL OUTER JOIN credits c
    ON d.tx_id = c.tx_id
