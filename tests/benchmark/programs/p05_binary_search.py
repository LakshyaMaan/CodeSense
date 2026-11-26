"""Reference binary search implementation."""


def binary_search(arr: list[int], target: int) -> int:
    """Return the index of target inside sorted arr, or -1 if absent.

    >>> binary_search([1, 3, 5, 7], 5)
    2
    >>> binary_search([], 5)
    -1
    """
    low = 0
    high = len(arr) - 1
    while low <= high:
        mid = (low + high) // 2
        if arr[mid] == target:
            return mid
        if arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1


if __name__ == "__main__":
    print(binary_search([2, 5, 8, 12, 16], 12))
    print(binary_search([2, 5, 8], 99))
