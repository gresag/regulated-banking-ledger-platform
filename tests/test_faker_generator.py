import re

from src.ingestion.banking_faker_producer import generate_transaction_pairs

DE_IBAN_PATTERN = re.compile(r"^DE[0-9]{20}$")

def test_double_entry_ledger_balanced():
    records = generate_transaction_pairs(num_pairs=50, error_rate=0.0)
    assert len(records) == 100

    total_debits = round(sum(r["amount"] for r in records if r["entry_type"] == "DEBIT"), 2)
    total_credits = round(sum(r["amount"] for r in records if r["entry_type"] == "CREDIT"), 2)

    assert total_debits == total_credits
    assert total_debits > 0

def test_valid_german_iban_format():
    records = generate_transaction_pairs(num_pairs=25, error_rate=0.0)
    for row in records:
        assert DE_IBAN_PATTERN.match(row["iban"]), f"Invalid German IBAN generated: {row['iban']}"
        assert row["currency"] == "EUR"
