"""Fixed-point money arithmetic (amounts are integer cents)."""


def to_cents(amount: str) -> int:
    amount = amount.strip().replace(",", "")
    negative = amount.startswith("-")

    if negative:
        amount = amount[1:]

    if "." in amount:
        whole, frac = amount.split(".", 1)
        frac = (frac + "00")[:2]
    else:
        whole, frac = amount, "00"
    cents = int(whole or "0") * 100 + int(frac)

    return -cents if negative else cents


def format_cents(cents: int, symbol: str = "$") -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    whole, frac = divmod(cents, 100)

    return f"{sign}{symbol}{whole:,}.{frac:02d}"


def round_half_even(numerator: int, denominator: int) -> int:
    q, r = divmod(numerator, denominator)
    twice = 2 * r

    if twice > denominator or (twice == denominator and q % 2 == 1):
        q += 1

    return q


def percent_of(cents: int, basis_points: int) -> int:
    """basis_points / 10000 of an amount, rounded half-to-even."""

    return round_half_even(cents * basis_points, 10_000)


def allocate(cents: int, ratios: list[int]) -> list[int]:
    """Split an amount proportionally without losing a cent."""
    total = sum(ratios)

    if total <= 0:
        raise ValueError("ratios must sum to a positive number")
    shares = [cents * r // total for r in ratios]
    remainder = cents - sum(shares)

    for i in range(remainder):
        shares[i % len(shares)] += 1

    return shares
