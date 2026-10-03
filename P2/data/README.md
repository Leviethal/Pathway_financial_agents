# Big Synthetic Fraud Dataset

This package is designed for the `fraud-engine` project.

## Scale

- Transactions: 200,000
- Customers: 5,000
- Merchants: 2,500
- Devices: 9,000
- Fraud labels: 14,956
- Legitimate labels: 185,044

## Main drop-in files

Copy these four files into `fraud-engine/data/`:

```text
transactions.jsonl
labels.jsonl
profiles.json
screening.json
```

Then run:

```bash
python app.py --mode batch --reset-output
```

or use the smaller `sample_live/` files for a live demo.

## Fraud scenarios

{
  "NORMAL": 179991,
  "CARD_TESTING": 1973,
  "LEGIT_NOVEL": 5053,
  "VELOCITY_BURST": 2795,
  "ACCOUNT_TAKEOVER": 3609,
  "MERCHANT_ABUSE": 1021,
  "IMPOSSIBLE_TRAVEL": 1646,
  "BLACKLISTED_COUNTERPARTY": 1155,
  "SANCTIONS_HIT": 789,
  "MULE_RING": 1968
}

## Additional architecture feeds

- `watchlist_updates.jsonl`
- `profile_updates.jsonl`
- `consortium_patterns.jsonl`
- `merchants.json`
- `devices.json`
- `ground_truth_cases.jsonl`

These are synthetic and intended for development/testing only.
