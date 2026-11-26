"""Basic arithmetic helpers with clear contracts and doctests."""


def add_numbers(left: int, right: int) -> int:
    """Return the sum of two integers.

    >>> add_numbers(2, 3)
    5
    """
    return left + right


def weighted_average(values: list[float], weights: list[float]) -> float:
    """Compute weighted arithmetic mean.

    Raises ValueError if lengths differ or weights sum to zero.
    """
    if len(values) != len(weights) or not values:
        raise ValueError("values and weights must be non-empty and equal length")
    total_weight = sum(weights)
    if total_weight == 0:
        raise ValueError("total weight cannot be zero")
    return sum(v * w for v, w in zip(values, weights)) / total_weight


if __name__ == "__main__":
    print(add_numbers(10, 15))
    print(round(weighted_average([80.0, 90.0], [0.4, 0.6]), 2))
