"""Bounded Stack and FIFO Queue data structures."""

from collections import deque


class IntStack:
    """LIFO stack for integers."""

    def __init__(self) -> None:
        self._items: list[int] = []

    def push(self, item: int) -> None:
        """Push an element onto the stack."""
        self._items.append(item)

    def pop(self) -> int:
        """Pop and return top element; raise IndexError when empty."""
        if not self._items:
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def __len__(self) -> int:
        return len(self._items)


class IntQueue:
    """FIFO queue backed by collections.deque."""

    def __init__(self) -> None:
        self._items: deque[int] = deque()

    def enqueue(self, item: int) -> None:
        """Enqueue an element at the back."""
        self._items.append(item)

    def dequeue(self) -> int:
        """Dequeue front element; raise IndexError when empty."""
        if not self._items:
            raise IndexError("dequeue from empty queue")
        return self._items.popleft()


if __name__ == "__main__":
    stack = IntStack()
    stack.push(1)
    stack.push(2)
    queue = IntQueue()
    queue.enqueue(10)
    queue.enqueue(20)
    print(stack.pop(), queue.dequeue())
