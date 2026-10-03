import pathway as pw

from src.schemas import ProfileSchema,MerchantSchema


def enrich_transactions(
    transactions,
    profiles,
    merchants
):

    result=(
        transactions
        .join(
            profiles,
            transactions.sender_account_id==profiles.account_id,
            how=pw.JoinMode.LEFT
        )
        .select(
            *pw.left,
            customer_id=pw.right.customer_id,
            customer_name=pw.right.customer_name,
            customer_country=pw.right.country,
            customer_risk_level=pw.right.risk_level,
        )
    )

    result=(
        result
        .join(
            merchants,
            result.merchant_id==merchants.merchant_id,
            how=pw.JoinMode.LEFT
        )
        .select(
            *pw.left,
            merchant_category=pw.right.merchant_category,
            merchant_country=pw.right.merchant_country,
        )
    )

    return result