import pytest
from shopkit.catalog import Catalog, Product
from shopkit.inventory import Inventory


@pytest.fixture
def catalog():
    c = Catalog()
    c.add(Product("A1", "Apple Juice", 349, "food", {"drink", "fruit"}))
    c.add(Product("B2", "Blue Pen", 199, "office", {"stationery"}))
    c.add(Product("C3", "Cookbook", 2499, "books", {"kitchen"}))
    c.add(Product("D4", "Desk Lamp", 3999, "home", {"light", "office"}))
    c.add(Product("E5", "Earbuds", 5999, "electronics", {"audio"}))

    return c


@pytest.fixture
def inventory():
    inv = Inventory()

    for sku, qty in [("A1", 100), ("B2", 500), ("C3", 20), ("D4", 5), ("E5", 12)]:
        inv.restock(sku, qty)

    return inv
