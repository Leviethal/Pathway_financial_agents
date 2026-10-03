from rapidfuzz import fuzz


def normalize(value):
    if value is None:
        return ""

    return (
        str(value)
        .lower()
        .strip()
        .replace(".","")
        .replace(",","")
    )


def entity_similarity(
    transaction_name,
    watchlist_name
):

    a=normalize(transaction_name)
    b=normalize(watchlist_name)

    if not a or not b:
        return 0.0

    return fuzz.token_set_ratio(a,b)/100.0


def resolve_entity(
    transaction_name,
    candidates,
    threshold=0.90
):

    best=None
    best_score=0.0

    for candidate in candidates:

        score=entity_similarity(
            transaction_name,
            candidate["entity_name"]
        )

        if score>best_score:
            best_score=score
            best=candidate

    if best_score>=threshold:
        return best,best_score

    return None,best_score