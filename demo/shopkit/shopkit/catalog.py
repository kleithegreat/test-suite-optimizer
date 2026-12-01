"""Product catalog."""

from dataclasses import dataclass, field


@dataclass
class Product:
    sku: str
    name: str
    price: int  # cents
    category: str = "general"
    tags: set = field(default_factory=set)

    def is_taxable(self) -> bool:
        return self.category not in {"food", "books"}


class Catalog:
    def __init__(self):
        self._items: dict[str, Product] = {}

    def add(self, product: Product) -> None:

        if product.sku in self._items:
            raise KeyError(f"duplicate sku {product.sku}")

        if product.price < 0:
            raise ValueError("price must be non-negative")
        self._items[product.sku] = product

    def get(self, sku: str) -> Product:
        return self._items[sku]

    def search(self, text: str) -> list[Product]:
        text = text.lower()

        return sorted(
            (p for p in self._items.values() if text in p.name.lower() or text in {t.lower() for t in p.tags}),
            key=lambda p: p.sku,
        )

    def by_category(self, category: str) -> list[Product]:
        return [p for p in self._items.values() if p.category == category]

    def price_range(self, low: int, high: int) -> list[Product]:
        return [p for p in self._items.values() if low <= p.price <= high]

    def __len__(self) -> int:
        return len(self._items)
