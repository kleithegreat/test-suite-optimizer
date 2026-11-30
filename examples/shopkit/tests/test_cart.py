import pytest

from shopkit.orders import Cart, price_cart
from shopkit.pricing import Coupon


def test_cart_add_merges():
    c = Cart()
    c.add("A1")
    c.add("A1", 2)
    c.add("B2")
    assert c.count() == 4 and len(c.lines) == 2


def test_cart_remove():
    c = Cart()
    c.add("A1")
    c.remove("A1")
    assert c.count() == 0


def test_cart_rejects_bad_qty():
    with pytest.raises(ValueError):
        Cart().add("A1", 0)


def test_price_cart_simple(catalog):
    c = Cart()
    c.add("D4")
    r = price_cart(c, catalog, "NY")
    assert (r.subtotal, r.discount, r.tax, r.total) == (3999, 0, 355, 4354)


def test_price_cart_untaxed_food(catalog):
    c = Cart()
    c.add("A1", 2)
    r = price_cart(c, catalog, "CA")
    assert r.tax == 0 and r.total == 698


def test_price_cart_bulk_and_coupon(catalog):
    c = Cart()
    c.add("B2", 10)
    r = price_cart(c, catalog, "TX", [Coupon("OFF", fixed=100)])
    assert r.discount == 100 + 100  # 5% of 1990 = 99.5 -> 100 (half-even)
    assert r.coupon == "OFF"
