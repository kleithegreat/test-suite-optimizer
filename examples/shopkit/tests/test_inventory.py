import pytest

from shopkit.inventory import Inventory, OutOfStock


def test_restock_and_available(inventory):
    assert inventory.available("D4") == 5
    inventory.restock("D4", 3)
    assert inventory.available("D4") == 8


def test_restock_rejects_nonpositive():
    with pytest.raises(ValueError):
        Inventory().restock("X", 0)


def test_reserve_reduces_available(inventory):
    inventory.reserve("E5", 10)
    assert inventory.available("E5") == 2


def test_reserve_out_of_stock(inventory):
    with pytest.raises(OutOfStock):
        inventory.reserve("D4", 6)


def test_release(inventory):
    inventory.reserve("C3", 5)
    inventory.release("C3", 10)
    assert inventory.available("C3") == 20


def test_commit(inventory):
    inventory.reserve("A1", 30)
    inventory.commit("A1", 30)
    assert inventory.available("A1") == 70


def test_commit_more_than_reserved(inventory):
    inventory.reserve("A1", 1)
    with pytest.raises(ValueError):
        inventory.commit("A1", 2)


def test_low_stock(inventory):
    inventory.reserve("E5", 9)
    assert inventory.low_stock(6) == ["D4", "E5"]
