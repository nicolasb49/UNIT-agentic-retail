"""Gemeinsames Format für Shop-Konfiguration und Sortimentsdaten."""

from dataclasses import dataclass, field
from functools import cached_property
from typing import Callable


@dataclass(frozen=True)
class Shop:
    slug: str
    name: str
    description: str
    groups: dict
    coverage: dict
    planner: Callable
    reset_defaults: dict = field(default_factory=dict)
    ideas: tuple = ()
    featured_ids: tuple = ()

    @property
    def path(self):
        return f"/shops/{self.slug}/"

    @cached_property
    def catalog(self):
        return [
            {"id": sku, "name": name, "price": price, "unit": unit, "category": category}
            for category, rows in self.groups.items()
            for sku, name, price, unit in rows
        ]

    @cached_property
    def by_id(self):
        return {product["id"]: product for product in self.catalog}

    @cached_property
    def catalog_prompt(self):
        return "\n".join(
            category
            + "\n"
            + "\n".join(
                f"{sku}|{name}|{price}|{unit}"
                + (f" [Bedarf in {self.coverage[sku][1]}]" if sku in self.coverage else "")
                for sku, name, price, unit in products
            )
            for category, products in self.groups.items()
        )
