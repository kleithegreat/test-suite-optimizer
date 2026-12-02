"""Shopping cart and checkout -- the integration layer."""

from dataclasses import dataclass, field

from . import simulated_latency
from .catalog import Catalog
from .inventory import Inventory
from .money import allocate, format_cents
from .pricing import Coupon, best_coupon, bulk_discount, tax_for


@dataclass
class Line:
    sku: str
    qty: int


@dataclass
class Cart:
    lines: list[Line] = field(default_factory=list)

    def add(self, sku: str, qty: int = 1) -> None:

        if qty <= 0:
            raise ValueError("qty must be positive")

        for line in self.lines:

            if line.sku == sku:
                line.qty += qty

                return
        self.lines.append(Line(sku, qty))

    def remove(self, sku: str) -> None:
        self.lines = [ln for ln in self.lines if ln.sku != sku]

    def count(self) -> int:
        return sum(ln.qty for ln in self.lines)


@dataclass
class Receipt:
    subtotal: int
    discount: int
    tax: int
    total: int
    coupon: str | None

    def render(self) -> str:
        rows = [
            f"subtotal {format_cents(self.subtotal)}",
            f"discount -{format_cents(self.discount)}",
            f"tax {format_cents(self.tax)}",
            f"total {format_cents(self.total)}",
        ]

        if self.coupon:
            rows.insert(2, f"coupon {self.coupon}")

        return "\n".join(rows)


def price_cart(cart: Cart, catalog: Catalog, state: str, coupons: list[Coupon] = ()) -> Receipt:
    subtotal = taxable = discount = 0

    for ln in cart.lines:
        p = catalog.get(ln.sku)
        line_total = p.price * ln.qty
        line_disc = bulk_discount(p.price, ln.qty)
        subtotal += line_total
        discount += line_disc

        if p.is_taxable():
            taxable += line_total - line_disc
    coupon = best_coupon(list(coupons), subtotal - discount)

    if coupon is not None:
        c = coupon.discount(subtotal - discount)
        discount += c
        taxable = max(0, taxable - c)
    tax = tax_for(state, taxable)

    return Receipt(subtotal, discount, tax, subtotal - discount + tax, coupon.code if coupon else None)


def checkout(cart: Cart, catalog: Catalog, inventory: Inventory, state: str, coupons=()) -> Receipt:
    simulated_latency(0.15)  # payment gateway round trip
    reserved = []
    try:

        for ln in cart.lines:
            inventory.reserve(ln.sku, ln.qty)
            reserved.append(ln)
        receipt = price_cart(cart, catalog, state, coupons)
    except Exception:

        for ln in reserved:
            inventory.release(ln.sku, ln.qty)
        raise

    for ln in cart.lines:
        inventory.commit(ln.sku, ln.qty)

    return receipt


def split_payment(receipt: Receipt, ratios: list[int]) -> list[int]:
    simulated_latency(0.05)

    return allocate(receipt.total, ratios)
