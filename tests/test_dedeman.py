from pathlib import Path

import pytest

from stores.dedeman import get_price

PAGINI = Path(__file__).parent / "pagini"


def citeste(nume):
    return (PAGINI / nume).read_text(encoding="utf-8")


def test_citeste_pretul_de_vanzare():
    assert get_price(citeste("dedeman_simplu.html")) == pytest.approx(165.89)


def test_alege_pretul_pe_pachet_nu_pe_metru_patrat():
    assert get_price(citeste("dedeman_parchet.html")) == pytest.approx(81.50)


def test_pagina_fara_produs_da_eroare():
    with pytest.raises(ValueError):
        get_price(citeste("dedeman_inexistent.html"))
