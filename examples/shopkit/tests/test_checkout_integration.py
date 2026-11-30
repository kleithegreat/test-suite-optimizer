"""Integration tests: go through the (slow) checkout path."""

import pytest

from shopkit import simulated_latency
from shopkit.inventory import OutOfStock
from shopkit.orders import Cart, checkout, split_payment
from shopkit.pricing import Coupon


def test_checkout_commits_stock(catalog, inventory):
    c = Cart()
    c.add("E5", 2)
    r = checkout(c, catalog, inventory, "NY")
    assert inventory.available("E5") == 10
    assert r.total == 2 * 5999 + 1065


def test_checkout_rolls_back_on_out_of_stock(catalog, inventory):
    c = Cart()
    c.add("A1", 5)
    c.add("D4", 99)
    with pytest.raises(OutOfStock):
        checkout(c, catalog, inventory, "CA")
    assert inventory.available("A1") == 100


def test_checkout_rolls_back_on_bad_state(catalog, inventory):
    c = Cart()
    c.add("B2", 3)
    with pytest.raises(KeyError):
        checkout(c, catalog, inventory, "ZZ")
    assert inventory.available("B2") == 500


def test_checkout_with_coupons(catalog, inventory):
    c = Cart()
    c.add("C3")
    c.add("D4")
    coupons = [Coupon("TEN", percent_bp=1000), Coupon("FIVEOFF", fixed=500, minimum=100_000)]
    r = checkout(c, catalog, inventory, "OR", coupons)
    assert r.coupon == "TEN"
    assert r.total == 2499 + 3999 - 650


def test_split_payment(catalog, inventory):
    c = Cart()
    c.add("B2", 3)
    r = checkout(c, catalog, inventory, "TX")
    parts = split_payment(r, [1, 1, 1])
    assert sum(parts) == r.total


def test_low_stock_after_orders(catalog, inventory):
    for _ in range(2):
        c = Cart()
        c.add("D4", 2)
        checkout(c, catalog, inventory, "NY")
    simulated_latency(0.1)
    assert inventory.low_stock(2) == ["D4"]
