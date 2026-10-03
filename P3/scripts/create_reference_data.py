import csv
from pathlib import Path

output=Path("data/reference")
output.mkdir(parents=True,exist_ok=True)

countries=["IN","US","GB","SG","AE"]
risk_levels=["low","low","low","medium","high"]

with open(output/"profiles.csv","w",newline="") as f:
    writer=csv.writer(f)
    writer.writerow([
        "account_id",
        "customer_id",
        "customer_name",
        "country",
        "risk_level"
    ])

    for i in range(500):
        writer.writerow([
            f"ACC_{i:05d}",
            f"CUST_{i:05d}",
            f"Customer {i:05d}",
            countries[i%len(countries)],
            risk_levels[i%len(risk_levels)]
        ])

with open(output/"merchants.csv","w",newline="") as f:
    writer=csv.writer(f)
    writer.writerow([
        "merchant_id",
        "merchant_category",
        "merchant_country"
    ])

    categories=["retail","electronics","travel","gaming","crypto"]

    for i in range(100):
        writer.writerow([
            f"MER_{i:04d}",
            categories[i%len(categories)],
            countries[i%len(countries)]
        ])

print("Reference data created.")
