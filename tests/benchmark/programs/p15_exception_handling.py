"""Explicit exception handling and safe integer parsing."""


def parse_positive_int(raw_value: str) -> int:
    """Parse positive integer text strictly without silent fallbacks."""
    if not isinstance(raw_value, str):
        raise TypeError("raw_value must be str")
    stripped = raw_value.strip()
    if not stripped:
        raise ValueError("raw_value cannot be empty")
    parsed = int(stripped)
    if parsed <= 0:
        raise ValueError("integer must be positive")
    return parsed


def safe_divide(numerator: float, denominator: float) -> float:
    """Divide numerator by denominator, raising ValueError on zero."""
    if denominator == 0:
        raise ValueError("denominator cannot be zero")
    return numerator / denominator


if __name__ == "__main__":
    print(parse_positive_int("42"), safe_divide(10.0, 2.0))
