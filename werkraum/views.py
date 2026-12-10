"""HTML für den Shop-Einstieg und die gemeinsame Projektwerkstatt."""

import json
from html import escape
from string import Template

from .config import ROOT
from .shops import SHOPS


def _render(name, **values):
    template = Template((ROOT / "templates" / name).read_text(encoding="utf-8"))
    return template.substitute(values)


def shop_selection():
    links = "\n".join(
        f'<li><a href="{escape(shop.path)}"><strong>{escape(shop.name)}</strong>'
        f'<span>{escape(shop.description)}</span><span class="arrow" aria-hidden="true">→</span></a></li>'
        for shop in SHOPS.values()
    )
    return _render("shop-selection.html", shop_links=links)


def shop_page(shop):
    config = {"name": shop.name, "ideas": shop.ideas, "featuredIds": shop.featured_ids}
    return _render("shop.html", shop_name=escape(shop.name), shop_config=escape(json.dumps(config, ensure_ascii=False)))
