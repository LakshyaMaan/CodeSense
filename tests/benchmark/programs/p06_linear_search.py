"""Linear search algorithm for unsorted sequences."""


def linear_search(items: list[int], target: int) -> int:
    """Return the first index matching target, or -1 when missing."""
    for index, value in enumerate(items):
        if value == target:
            return index
    return -1


if __name__ == "__main__":
    print(linear_search([14, 7, 22, 7, 9], 7))
    print(linear_search([], 7))
