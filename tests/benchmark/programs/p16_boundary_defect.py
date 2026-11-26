"""Benchmark program containing an intentional off-by-one boundary defect."""


def binary_search_buggy(arr: list[int], target: int) -> int:
    """Return index of target in sorted list arr, or -1 if absent."""
    low = 0
    high = len(arr)  # DEFECT: off-by-one causes IndexError on out-of-range searches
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
    print(binary_search_buggy([2, 5, 8, 12], 99))
