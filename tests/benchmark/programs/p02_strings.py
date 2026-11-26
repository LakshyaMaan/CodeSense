"""String manipulation and word-counting utilities."""

import re


def normalize_slug(text: str) -> str:
    """Convert arbitrary text into a lowercase hyphenated slug."""
    if not isinstance(text, str):
        raise TypeError("text must be str")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower())
    return cleaned.strip("-")


def is_palindrome(text: str) -> bool:
    """Return True if alphanumeric characters form a palindrome."""
    chars = [ch.lower() for ch in text if ch.isalnum()]
    return chars == chars[::-1]


if __name__ == "__main__":
    print(normalize_slug("CodeSense Benchmark v1!"))
    print(is_palindrome("A man, a plan, a canal: Panama"))
