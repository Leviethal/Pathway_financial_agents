from .price import simple_return


def momentum(current: float, previous: float) -> float:
    return simple_return(current, previous)
