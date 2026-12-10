"""Registrierte Shops und ihre getrennten Planungsabläufe."""

from .demo import DEMO
from .hornbach import HORNBACH

SHOPS = {shop.slug: shop for shop in (HORNBACH, DEMO)}
