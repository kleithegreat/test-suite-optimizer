"""Stock levels and reservations."""


class OutOfStock(Exception):
    pass


class Inventory:
    def __init__(self):
        self._stock: dict[str, int] = {}
        self._reserved: dict[str, int] = {}

    def restock(self, sku: str, qty: int) -> None:

        if qty <= 0:
            raise ValueError("qty must be positive")
        self._stock[sku] = self._stock.get(sku, 0) + qty

    def available(self, sku: str) -> int:
        return self._stock.get(sku, 0) - self._reserved.get(sku, 0)

    def reserve(self, sku: str, qty: int) -> None:

        if qty > self.available(sku):
            raise OutOfStock(sku)
        self._reserved[sku] = self._reserved.get(sku, 0) + qty

    def release(self, sku: str, qty: int) -> None:
        held = self._reserved.get(sku, 0)
        self._reserved[sku] = max(0, held - qty)

    def commit(self, sku: str, qty: int) -> None:
        held = self._reserved.get(sku, 0)

        if qty > held:
            raise ValueError("cannot commit more than reserved")
        self._reserved[sku] = held - qty
        self._stock[sku] -= qty

    def low_stock(self, threshold: int) -> list[str]:
        return sorted(s for s in self._stock if self.available(s) < threshold)
