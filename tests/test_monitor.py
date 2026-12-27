import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import main
import scraper
from database import Base, PriceHistory, Product, ProductListing
from stores import find_store

URL = "https://www.dedeman.ro/ro/produs/p/1"
URL_2 = "https://www.dedeman.ro/ro/produs/p/2"


@pytest.fixture
def db():
    engine = create_engine("sqlite://")  # baza temporara, doar in memorie
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


def adauga(db, *urls, tinta=100.0):
    produs = Product(name="Bormasina", target_price=tinta)
    produs.listings = [ProductListing(store_name="TEST", url=url) for url in urls]
    db.add(produs)
    db.commit()


def verifica(db, preturi):
    """Ruleaza o verificare cu preturi date de test si intoarce alertele trimise."""
    alerte = []

    def pret(url):
        if isinstance(preturi[url], Exception):
            raise preturi[url]
        return preturi[url]

    main.run_comparator(db, get_price=pret, send_alert=lambda *date: alerte.append(date), pause=0)
    return alerte


def test_recunoaste_doar_magazinele_suportate():
    assert find_store(URL).name == "DEDEMAN"
    for url in ("https://www.emag.ro/x", "https://dedeman.ro.fals.com/x", "text"):
        with pytest.raises(ValueError):
            find_store(url)


def test_nu_acceseaza_un_magazin_nesuportat(monkeypatch):
    monkeypatch.setattr(scraper.requests, "get", lambda *a, **k: pytest.fail("nu trebuia accesat"))
    with pytest.raises(ValueError):
        scraper.scrape_product_price("https://www.emag.ro/x")


def test_salveaza_istoricul_si_alerteaza_sub_tinta(db):
    adauga(db, URL)
    assert verifica(db, {URL: 120.0}) == []
    assert verifica(db, {URL: 90.0}) == [("Bormasina", 90.0, "TEST", URL)]
    assert [h.price for h in db.query(PriceHistory)] == [120.0, 90.0]


def test_nu_repeta_alerta_cat_timp_pretul_ramane_sub_tinta(db):
    adauga(db, URL)
    assert len(verifica(db, {URL: 90.0})) == 1
    assert verifica(db, {URL: 85.0}) == []
    assert verifica(db, {URL: 110.0}) == []
    assert len(verifica(db, {URL: 95.0})) == 1


def test_o_eroare_nu_opreste_restul(db):
    adauga(db, URL, URL_2)
    alerte = verifica(db, {URL: ValueError("fara pret"), URL_2: 80.0})
    assert [a[1] for a in alerte] == [80.0]
    assert db.query(PriceHistory).count() == 1


def test_adauga_produs_cu_tinta_in_format_romanesc(db, monkeypatch):
    raspunsuri = iter(["Masa", "1.299", "https://www.emag.ro/x", URL, ""])
    monkeypatch.setattr("builtins.input", lambda _: next(raspunsuri))
    main.add_product(db)
    produs = db.query(Product).one()
    assert produs.target_price == 1299.0
    assert [(l.store_name, l.url) for l in produs.listings] == [("DEDEMAN", URL)]


def test_nu_salveaza_produs_fara_linkuri(db, monkeypatch):
    raspunsuri = iter(["Masa", "100", ""])
    monkeypatch.setattr("builtins.input", lambda _: next(raspunsuri))
    main.add_product(db)
    assert db.query(Product).count() == 0
