"""Magazinele suportate. Un magazin nou = un fisier cu get_price + o linie in STORES."""

from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

from stores import dedeman


@dataclass(frozen=True)
class Store:
    name: str
    domain: str
    get_price: Callable[[str], float]


STORES = [
    Store("DEDEMAN", "dedeman.ro", dedeman.get_price),
]


def find_store(url: str) -> Store:
    host = (urlparse(url).hostname or "").lower()
    for store in STORES:
        if host == store.domain or host.endswith("." + store.domain):
            return store
    raise ValueError(f"Magazinul '{host or url}' nu este suportat.")
