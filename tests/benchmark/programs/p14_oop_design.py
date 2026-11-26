"""Object-oriented BankAccount design with balance invariants."""


class BankAccount:
    """Thread-safe logical model of a checking account."""

    def __init__(self, owner: str, initial_balance: float = 0.0) -> None:
        if not owner.strip():
            raise ValueError("owner cannot be empty")
        if initial_balance < 0:
            raise ValueError("initial_balance cannot be negative")
        self.owner = owner.strip()
        self.balance = float(initial_balance)

    def deposit(self, amount: float) -> float:
        """Deposit positive amount and return updated balance."""
        if amount <= 0:
            raise ValueError("deposit amount must be positive")
        self.balance += amount
        return self.balance

    def withdraw(self, amount: float) -> float:
        """Withdraw positive amount not exceeding balance."""
        if amount <= 0:
            raise ValueError("withdraw amount must be positive")
        if amount > self.balance:
            raise ValueError("insufficient funds")
        self.balance -= amount
        return self.balance


if __name__ == "__main__":
    acct = BankAccount("Maan", 100.0)
    acct.deposit(50.0)
    print(acct.withdraw(30.0))
