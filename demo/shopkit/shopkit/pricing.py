"""Discounts, coupons and tax."""

from .money import percent_of

TAX_RATES_BP = {"NY": 888, "CA": 725, "TX": 625, "OR": 0}


def tax_for(state: str, taxable_cents: int) -> int:
    rate = TAX_RATES_BP.get(state)

    if rate is None:
        raise KeyError(f"unknown state {state}")

    return percent_of(taxable_cents, rate)


def bulk_discount(unit_price: int, qty: int) -> int:
    """Per-line discount: 5% off 10+, 10% off 50+."""
    line = unit_price * qty

    if qty >= 50:

        return percent_of(line, 1000)

    if qty >= 10:

        return percent_of(line, 500)

    return 0


class Coupon:
    def __init__(self, code: str, percent_bp: int = 0, fixed: int = 0, minimum: int = 0):
        self.code = code
        self.percent_bp = percent_bp
        self.fixed = fixed
        self.minimum = minimum

    def applies(self, subtotal: int) -> bool:
        return subtotal >= self.minimum

    def discount(self, subtotal: int) -> int:

        if not self.applies(subtotal):

            return 0
        d = percent_of(subtotal, self.percent_bp) + self.fixed

        return min(d, subtotal)


def best_coupon(coupons: list[Coupon], subtotal: int) -> Coupon | None:
    best, best_d = None, 0

    for c in coupons:
        d = c.discount(subtotal)

        if d > best_d:
            best, best_d = c, d

    return best
