import pytest

from shopkit.pricing import Coupon, best_coupon, bulk_discount, tax_for


def test_tax_for():
    assert tax_for("NY", 10000) == 888
    assert tax_for("OR", 10000) == 0


def test_tax_unknown_state():
    with pytest.raises(KeyError):
        tax_for("ZZ", 1)


@pytest.mark.parametrize("qty,disc", [(1, 0), (9, 0), (10, 50), (49, 245), (50, 500)])
def test_bulk_discount(qty, disc):
    assert bulk_discount(100, qty) == disc


def test_coupon_percent():
    assert Coupon("TEN", percent_bp=1000).discount(5000) == 500


def test_coupon_fixed_and_minimum():
    c = Coupon("FIVE", fixed=500, minimum=2000)
    assert c.discount(1999) == 0
    assert c.discount(2000) == 500


def test_coupon_never_exceeds_subtotal():
    assert Coupon("BIG", fixed=10_000).discount(300) == 300


def test_best_coupon():
    cs = [Coupon("A", percent_bp=500), Coupon("B", fixed=300), Coupon("C", fixed=1000, minimum=50_000)]
    assert best_coupon(cs, 10_000).code == "A"
    assert best_coupon(cs, 4_000).code == "B"
    assert best_coupon([], 100) is None
