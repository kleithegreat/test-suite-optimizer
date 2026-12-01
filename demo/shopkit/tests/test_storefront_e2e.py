"""End-to-end scenarios: slow, broad, and overlapping with everything else."""

from shopkit import simulated_latency
from shopkit.catalog import Product
from shopkit.money import to_cents
from shopkit.orders import Cart, checkout, split_payment
from shopkit.pricing import Coupon
from shopkit.text import pluralize, slugify, truncate


def test_full_shopping_session(catalog, inventory):
    simulated_latency(0.6)  # browser start-up
    catalog.add(Product("F6", "Fancy Fountain Pen", to_cents("89.99"), "office", {"stationery"}))
    inventory.restock("F6", 3)
    hits = catalog.search("pen")
    assert [p.sku for p in hits] == ["B2", "F6"]
    cart = Cart()

    for p in hits:
        cart.add(p.sku, 2)
    r = checkout(cart, catalog, inventory, "NY", [Coupon("PEN5", fixed=500)])
    text = r.render()
    assert "coupon PEN5" in text and text.endswith(f"total ${r.total // 100:,}.{r.total % 100:02d}")
    assert [slugify(p.name) for p in hits] == ["blue-pen", "fancy-fountain-pen"]


def test_bulk_order_and_split(catalog, inventory):
    simulated_latency(0.6)
    cart = Cart()
    cart.add("B2", 60)
    cart.add("A1", 12)
    r = checkout(cart, catalog, inventory, "CA")
    shares = split_payment(r, [2, 1])
    assert sum(shares) == r.total and shares[0] > shares[1]
    label = f"{cart.count()} {pluralize('item', cart.count())}"
    assert truncate(label, 40) == "72 items"


def test_inventory_exhaustion_flow(catalog, inventory):
    simulated_latency(0.6)
    sold = 0

    for _ in range(10):
        cart = Cart()
        cart.add("E5", 5)
        try:
            checkout(cart, catalog, inventory, "TX")
            sold += 5
        except Exception:
            break
    assert sold == 10 and inventory.low_stock(5) == ["E5"]
