"""Singly linked list data structure."""

from typing import Optional


class ListNode:
    """Single node inside a linked list."""

    def __init__(self, value: int, next_node: Optional["ListNode"] = None) -> None:
        self.value = value
        self.next_node = next_node


class SinglyLinkedList:
    """Minimal singly linked list supporting append and traversal."""

    def __init__(self) -> None:
        self.head: Optional[ListNode] = None

    def append(self, value: int) -> None:
        """Append value to tail of list."""
        node = ListNode(value)
        if self.head is None:
            self.head = node
            return
        cursor = self.head
        while cursor.next_node is not None:
            cursor = cursor.next_node
        cursor.next_node = node

    def to_list(self) -> list[int]:
        """Serialize nodes into a Python list."""
        items: list[int] = []
        cursor = self.head
        while cursor is not None:
            items.append(cursor.value)
            cursor = cursor.next_node
        return items


if __name__ == "__main__":
    linked = SinglyLinkedList()
    for val in (10, 20, 30):
        linked.append(val)
    print(linked.to_list())
