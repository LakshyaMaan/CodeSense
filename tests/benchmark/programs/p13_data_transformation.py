"""Structured data transformation pipeline."""


def transform_orders(orders: list[dict[str, float | str]]) -> list[dict[str, float | str]]:
    """Filter valid positive orders and compute tax-inclusive totals."""
    transformed: list[dict[str, float | str]] = []
    for order in orders:
        amount = float(order.get("amount", 0.0))
        if amount <= 0:
            continue
        tax = round(amount * 0.1, 2)
        transformed.append({
            "id": str(order.get("id", "unknown")),
            "net": amount,
            "tax": tax,
            "gross": round(amount + tax, 2),
        })
    return transformed


if __name__ == "__main__":
    print(transform_orders([{"id": "ord-1", "amount": 50.0}, {"id": "ord-2", "amount": -5.0}]))
