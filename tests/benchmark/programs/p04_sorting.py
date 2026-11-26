"""Deterministic merge sort implementation."""


def merge_sorted(left: list[int], right: list[int]) -> list[int]:
    """Merge two sorted lists in ascending order."""
    merged: list[int] = []
    idx_l = 0
    idx_r = 0
    while idx_l < len(left) and idx_r < len(right):
        if left[idx_l] <= right[idx_r]:
            merged.append(left[idx_l])
            idx_l += 1
        else:
            merged.append(right[idx_r])
            idx_r += 1
    merged.extend(left[idx_l:])
    merged.extend(right[idx_r:])
    return merged


def merge_sort(items: list[int]) -> list[int]:
    """Return a newly sorted ascending list using merge sort."""
    if len(items) <= 1:
        return list(items)
    mid = len(items) // 2
    return merge_sorted(merge_sort(items[:mid]), merge_sort(items[mid:]))


if __name__ == "__main__":
    print(merge_sort([9, 3, 7, 1, 5, 2]))
