import pytest

from shopkit.text import pluralize, slugify, truncate


def test_slugify():
    assert slugify("  Hello, World!  ") == "hello-world"
    assert slugify("Desk Lamp 2000") == "desk-lamp-2000"


@pytest.mark.parametrize("w,n,out", [("item", 1, "item"), ("item", 2, "items"), ("berry", 3, "berries"),
                                     ("day", 2, "days"), ("box", 2, "boxes"), ("brush", 0, "brushes")])
def test_pluralize(w, n, out):
    assert pluralize(w, n) == out


def test_truncate():
    assert truncate("hello", 10) == "hello"
    assert truncate("hello world", 8) == "hello..."
    assert truncate("hello", 2) == ".."
