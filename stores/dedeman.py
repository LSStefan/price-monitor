"""Citeste pretul dintr-o pagina de produs Dedeman."""

from bs4 import BeautifulSoup

# ">" = direct in oferta; mai adanc sunt pretul vechi si pretul pe unitate (ex: pe metru patrat)
SELECTOR_PRET = '[itemprop="offers"] > meta[itemprop="price"]'


def get_price(html: str) -> float:
    """
    Intoarce pretul de vanzare al produsului, in lei.

    Arunca ValueError daca pagina nu contine un pret (de exemplu, produsul nu mai exista).
    """
    soup = BeautifulSoup(html, "html.parser")
    element = soup.select_one(SELECTOR_PRET)
    if element is None:
        raise ValueError("Pagina nu contine un pret Dedeman.")
    return float(element["content"])
