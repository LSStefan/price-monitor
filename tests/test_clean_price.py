import pytest

from scraper import clean_price


@pytest.mark.parametrize(
    "text, asteptat",
    [
        ("349 Lei", 349.0),
        ("349,90 Lei", 349.90),
        ("1.299,99 Lei", 1299.99),
        ("24.99", 24.99),           # punct zecimal
        ("1.299 Lei", 1299.0),      # punct pentru mii
        ("12.499 RON", 12499.0),
        ("1.234.567 Lei", 1234567.0),
    ],
)
def test_transforma_textul_in_pret(text, asteptat):
    assert clean_price(text) == pytest.approx(asteptat)


def test_text_fara_pret_da_eroare():
    with pytest.raises(ValueError):
        clean_price("Indisponibil")
