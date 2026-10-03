import pathway as pw


class TransactionSchema(pw.Schema):
    transaction_id: str
    event_time_ms: int

    sender_account_id: str
    receiver_account_id: str

    amount: float
    currency: str
    transaction_type: str
    channel: str

    merchant_id: str
    sender_country: str
    receiver_country: str

    device_id: str
    ip_address: str

    is_fraud: bool


class ProfileSchema(pw.Schema):
    account_id: str
    customer_id: str
    customer_name: str
    country: str
    risk_level: str


class MerchantSchema(pw.Schema):
    merchant_id: str
    merchant_category: str
    merchant_country: str


class ScreeningSchema(pw.Schema):
    account_id: str
    party_id: str
    entity_name: str
    screening_status: str
    list_type: str
    list_version: str