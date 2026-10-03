from datetime import datetime,timedelta,timezone
import pathway as pw
from src.schemas import TransactionSchema

BASE_TIME=datetime.now(timezone.utc)

def create_transaction_stream(input_rate=5,nb_rows=None):
    accounts=[f"ACC_{i:04d}" for i in range(100)]
    devices=[f"DEV_{i:03d}" for i in range(30)]
    merchants=[f"MER_{i:03d}" for i in range(50)]
    countries=["IN","US","GB","SG","AE"]
    channels=["card","upi","bank_transfer","crypto"]

    def transaction_id(i): return f"TX_{i:010d}"

    def timestamp(i):
        return (BASE_TIME+timedelta(seconds=i)).strftime("%Y-%m-%dT%H:%M:%S.%f+0000")

    def sender_account(i):
        return accounts[i%len(accounts)]

    def receiver_account(i):

        # Create repeated/cyclic relationships
        # that we will later detect using graph features.
        if i%20 in [0,1,2,3]:
            return accounts[(i+1)%len(accounts)]

        return accounts[(i*7+13)%len(accounts)]

    def amount(i):

        # Inject occasional large transactions.
        if i%37==0:
            return 75000.0+(i%10000)

        if i%19==0:
            return 25000.0+(i%5000)

        return float(
            100+(i*137)%5000
        )

    def currency(i):
        return "INR"

    def transaction_type(i):

        types=[
            "payment",
            "transfer",
            "withdrawal",
            "deposit",
        ]

        return types[
            i%len(types)
        ]

    def channel(i):
        return channels[
            i%len(channels)
        ]

    def merchant_id(i):
        return merchants[
            (i*3)%len(merchants)
        ]

    def sender_country(i):
        return countries[
            i%len(countries)
        ]

    def receiver_country(i):

        # Occasionally create geographic jumps.
        if i%29==0:
            return "AE"

        return countries[
            (i+1)%len(countries)
        ]

    def device_id(i):

        # Shared device pattern.
        if i%23==0:
            return "DEV_SHARED_01"

        return devices[
            (i*5)%len(devices)
        ]

    def ip_address(i):

        # Shared IP pattern.
        if i%17==0:
            return "10.0.0.99"

        return (
            f"10.0.{i%20}.{(i*7)%250}"
        )

    def is_fraud(i):

        # Synthetic labels for evaluation.
        return (
            i%37==0
            or i%53==0
            or i%71==0
        )

    value_generators={

        "transaction_id":
            transaction_id,

        "timestamp":
            timestamp,

        "sender_account_id":
            sender_account,

        "receiver_account_id":
            receiver_account,

        "amount":
            amount,

        "currency":
            currency,

        "transaction_type":
            transaction_type,

        "channel":
            channel,

        "merchant_id":
            merchant_id,

        "sender_country":
            sender_country,

        "receiver_country":
            receiver_country,

        "device_id":
            device_id,

        "ip_address":
            ip_address,

        "is_fraud":
            is_fraud,
    }

    return pw.demo.generate_custom_stream(
        value_generators,
        schema=TransactionSchema,
        nb_rows=nb_rows,
        input_rate=input_rate,
    )