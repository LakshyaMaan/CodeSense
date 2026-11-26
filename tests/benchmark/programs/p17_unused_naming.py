"""Benchmark program containing unused imports and naming violations."""

import json
import math


def BadCamelFunction(InputVal):
    """Add 1 to InputVal."""
    UnusedLocalVar = 999
    return InputVal + 1


if __name__ == "__main__":
    print(BadCamelFunction(5))
