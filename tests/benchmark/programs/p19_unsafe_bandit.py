"""Benchmark program containing intentionally unsafe patterns for Bandit & AST."""

import hashlib
import subprocess


def weak_digest(data: str) -> str:
    """Generate MD5 hash digest."""
    return hashlib.md5(data.encode("utf-8")).hexdigest()


def run_echo(message: str) -> int:
    """Invoke shell command insecurely."""
    res = subprocess.run(f"echo {message}", shell=True, check=False)
    return res.returncode


def unsafe_eval(expr: str):
    """Evaluate dynamic expression directly."""
    return eval(expr)


if __name__ == "__main__":
    print(weak_digest("codesense"))
    print(unsafe_eval("2 + 3"))
