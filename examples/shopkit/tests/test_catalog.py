import pytest

from shopkit.catalog import Catalog, Product


def test_add_and_get(catalog):
    assert catalog.get("B2").name == "Blue Pen"
    assert len(catalog) == 5


def test_duplicate_sku(catalog):
    with pytest.raises(KeyError):
        catalog.add(Product("A1", "Dup", 1))


def test_negative_price():
    with pytest.raises(ValueError):
        Catalog().add(Product("Z", "Bad", -1))


def test_search_name(catalog):
    assert [p.sku for p in catalog.search("pen")] == ["B2"]


def test_search_tag(catalog):
    assert [p.sku for p in catalog.search("OFFICE")] == ["D4"]


def test_by_category(catalog):
    assert [p.sku for p in catalog.by_category("books")] == ["C3"]


def test_price_range(catalog):
    assert sorted(p.sku for p in catalog.price_range(200, 4000)) == ["A1", "C3", "D4"]


@pytest.mark.parametrize("cat,taxable", [("food", False), ("books", False), ("home", True)])
def test_is_taxable(cat, taxable):
    assert Product("X", "x", 1, cat).is_taxable() is taxable
