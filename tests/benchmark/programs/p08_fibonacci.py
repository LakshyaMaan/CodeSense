"""Iterative Fibonacci sequence generator."""


def fibonacci(n_index: int) -> int:
    """Return the n_index-th Fibonacci number where F(0)=0 and F(1)=1."""
    if not isinstance(n_index, int) or isinstance(n_index, bool):
        raise TypeError("n_index must be an integer")
    if n_index < 0:
        raise ValueError("n_index must be >= 0")
    if n_index <= 1:
        return n_index
    prev_val, curr_val = 0, 1
    for _ in range(2, n_index + 1):
        prev_val, curr_val = curr_val, prev_val + curr_val
    return curr_val


if __name__ == "__main__":
    print([fibonacci(idx) for idx in range(8)])
