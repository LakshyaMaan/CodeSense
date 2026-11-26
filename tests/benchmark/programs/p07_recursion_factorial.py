"""Recursive factorial calculation with domain validation."""


def factorial(num: int) -> int:
    """Return n! for non-negative integer num.

    >>> factorial(0)
    1
    >>> factorial(5)
    120
    """
    if not isinstance(num, int) or isinstance(num, bool):
        raise TypeError("num must be an integer")
    if num < 0:
        raise ValueError("num must be non-negative")
    if num <= 1:
        return 1
    return num * factorial(num - 1)


if __name__ == "__main__":
    print(factorial(6))
