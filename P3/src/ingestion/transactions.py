from datetime import datetime,timezone
import os
from pathlib import Path

import pathway as pw

from src.schemas import TransactionSchema


BASE_TIME=int(datetime.now(timezone.utc).timestamp()*1000)


def create_transaction_stream(
    input_rate=20,
    nb_rows=None
):
    accounts=[f"ACC_{i:05d}" for i in range(500)]
    devices=[f"DEV_{i:04d}" for i in range(100)]
    merchants=[f"MER_{i:04d}" for i in range(100)]

    countries=["IN","US","GB","SG","AE"]

    def transaction_id(i):
        return f"TX_{i:010d}"

    def event_time_ms(i):
        return BASE_TIME+i*1000

    def sender(i):
        return accounts[i%len(accounts)]

    def receiver(i):
        if i%25 in [0,1,2,3,4]:
            return accounts[(i+1)%len(accounts)]

        return accounts[(i*17+31)%len(accounts)]

    def amount(i):
        if i%37==0:
            return float(50000+(i%10000))

        if i%19==0:
            return float(20000+(i%5000))

        return float(100+(i*137)%5000)

    def currency(i):
        return "INR"

    def transaction_type(i):
        return ["payment","transfer","withdrawal","deposit"][i%4]

    def channel(i):
        return ["card","upi","bank_transfer","crypto"][i%4]

    def merchant_id(i):
        return merchants[(i*3)%len(merchants)]

    def sender_country(i):
        return countries[i%len(countries)]

    def receiver_country(i):
        if i%29==0:
            return "AE"

        return countries[(i+1)%len(countries)]

    def device_id(i):
        if i%23==0:
            return "DEV_SHARED_0001"

        return devices[(i*5)%len(devices)]

    def ip_address(i):
        if i%17==0:
            return "10.0.0.99"

        return f"10.0.{i%20}.{(i*7)%250}"

    def is_fraud(i):
        return (
            i%37==0
            or i%53==0
            or i%71==0
        )

    value_generators={
        "transaction_id":transaction_id,
        "event_time_ms":event_time_ms,
        "sender_account_id":sender,
        "receiver_account_id":receiver,
        "amount":amount,
        "currency":currency,
        "transaction_type":transaction_type,
        "channel":channel,
        "merchant_id":merchant_id,
        "sender_country":sender_country,
        "receiver_country":receiver_country,
        "device_id":device_id,
        "ip_address":ip_address,
        "is_fraud":is_fraud,
    }

    transactions=pw.demo.generate_custom_stream(
        value_generators=value_generators,
        schema=TransactionSchema,
        nb_rows=nb_rows,
        input_rate=input_rate,
    )

    transactions=transactions.with_columns(
        event_time=(
            pw.this.event_time_ms
            .dt.utc_from_timestamp(unit="ms")
        )
    )

    return transactions


def create_csv_transaction_stream(path=None, mode="streaming"):
    """Read transaction events from a Pathway CSV connector."""
    source = Path(path or os.getenv("TRANSACTION_SOURCE", "data/streams/transactions"))
    if not source.exists():
        raise FileNotFoundError(f"Transaction source does not exist: {source}")
    if source.is_file() and mode == "streaming":
        raise ValueError("Streaming transaction input must be a directory of CSV batches")
    transactions = pw.io.csv.read(str(source), schema=TransactionSchema, mode=mode)
    return transactions.with_columns(
        event_time=pw.this.event_time_ms.dt.utc_from_timestamp(unit="ms")
    )
