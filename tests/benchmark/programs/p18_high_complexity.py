"""Benchmark program with intentionally high cyclomatic complexity (CC > 10)."""


def classify_shipping(weight: float, distance: int, express: bool, fragile: bool, member: str, international: bool) -> str:
    """Classify shipping tier across deeply nested conditionals."""
    if weight <= 0 or distance <= 0:
        return "INVALID"
    if international:
        if express:
            if fragile:
                if member == "GOLD":
                    return "INTL_EXPRESS_FRAGILE_GOLD"
                if member == "SILVER":
                    return "INTL_EXPRESS_FRAGILE_SILVER"
                return "INTL_EXPRESS_FRAGILE_STD"
            if weight > 20:
                return "INTL_EXPRESS_HEAVY"
            return "INTL_EXPRESS_STD"
        if weight > 50:
            return "INTL_FREIGHT"
        if distance > 5000:
            return "INTL_LONG_HAUL"
        return "INTL_STANDARD"
    if express:
        if fragile and weight < 10:
            return "DOM_PRIORITY_FRAGILE"
        if member == "GOLD" or distance < 100:
            return "DOM_FAST_GOLD"
        return "DOM_EXPRESS"
    if weight > 30:
        return "DOM_HEAVY"
    return "DOM_STANDARD"


if __name__ == "__main__":
    print(classify_shipping(5.0, 250, True, True, "GOLD", False))
