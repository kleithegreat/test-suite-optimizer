import pytest
from shopkit.money import allocate, format_cents, percent_of, round_half_even, to_cents


@pytest.mark.parametrize(
    "s,c", [("1.00", 100), ("0.5", 50), ("12", 1200), ("-3.25", -325), ("1,234.5", 123450), (".07", 7)]
)
def test_to_cents(s, c):
    assert to_cents(s) == c


def test_format_cents():
    assert format_cents(123456) == "$1,234.56"
    assert format_cents(-5) == "-$0.05"
    assert format_cents(100, "€") == "€1.00"


@pytest.mark.parametrize("n,d,q", [(5, 2, 2), (7, 2, 4), (10, 4, 2), (14, 4, 4), (1, 3, 0), (2, 3, 1)])
def test_round_half_even(n, d, q):
    assert round_half_even(n, d) == q


def test_percent_of():
    assert percent_of(10000, 888) == 888
    assert percent_of(199, 725) == 14
    assert percent_of(0, 500) == 0


def test_allocate_preserves_total():
    shares = allocate(1000, [1, 1, 1])
    assert sum(shares) == 1000
    assert shares == [334, 333, 333]


def test_allocate_weighted():
    assert allocate(100, [3, 1]) == [75, 25]


def test_allocate_rejects_zero():
    with pytest.raises(ValueError):
        allocate(10, [0, 0])
