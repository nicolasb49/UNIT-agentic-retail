"""Warenkorbregeln und simulierte Bestellungen."""

import uuid
from datetime import datetime, timezone

MAX_QUANTITY = 9999


class InvalidCartItem(ValueError):
    """Eine Warenkorbposition verletzt die Artikel- oder Mengenregeln."""


def validate_item(shop, sku, quantity):
    if (
        not isinstance(sku, str)
        or sku not in shop.by_id
        or type(quantity) is not int
        or not 1 <= quantity <= MAX_QUANTITY
    ):
        raise InvalidCartItem("Artikel oder Menge ungültig.")


def add_item(shop, cart, sku, quantity):
    validate_item(shop, sku, quantity)
    line = next((item for item in cart if item["id"] == sku), None)
    if line is None:
        cart.append({"id": sku, "qty": quantity})
        return
    if line["qty"] + quantity > MAX_QUANTITY:
        raise InvalidCartItem(f"Höchstens {MAX_QUANTITY} Stück je Artikel möglich.")
    line["qty"] += quantity


def reset_project(shop, state):
    state.update(messages=[], cart=[], **shop.reset_defaults)


def checkout(shop, state):
    if not state["cart"]:
        return
    items = [dict(**shop.by_id[row["id"]], qty=row["qty"]) for row in state["cart"]]
    total = sum(row["price"] * row["qty"] for row in items)
    order = {
        "id": "WR-" + uuid.uuid4().hex[:8].upper(),
        "created": datetime.now(timezone.utc).isoformat(),
        "items": items,
        "total": total,
    }
    state["orders"].insert(0, order)
    reset_project(shop, state)
