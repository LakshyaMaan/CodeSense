"""List and dictionary aggregation operations."""


def group_scores_by_category(records: list[tuple[str, int]]) -> dict[str, list[int]]:
    """Group integer scores keyed by category name."""
    grouped: dict[str, list[int]] = {}
    for category, score in records:
        grouped.setdefault(category, []).append(score)
    return grouped


def deduplicate_preserving_order(items: list[str]) -> list[str]:
    """Return unique items preserving first-seen order."""
    seen: set[str] = set()
    output: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            output.append(item)
    return output


if __name__ == "__main__":
    print(group_scores_by_category([("ast", 90), ("pylint", 85), ("ast", 95)]))
    print(deduplicate_preserving_order(["a", "b", "a", "c"]))
