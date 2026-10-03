from scripts.generate_data import FIELDS, transaction_row


def test_generated_transaction_matches_schema_and_contains_fraud_cases():
    rows = [transaction_row(i, 1_800_000_000_000) for i in range(3)]
    assert list(rows[0]) == FIELDS
    assert rows[0]["is_fraud"] == "true"
    assert rows[1]["transaction_id"] == "TX_0000000001"
    assert rows[0]["amount"] >= 50000
