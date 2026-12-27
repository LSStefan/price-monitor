import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import main
import monitor
import notifier
import scraper
from database import Base, ListingFailure, PriceHistory, Product, ProductListing, SentAlert
from stores import find_store

URL = "https://www.dedeman.ro/ro/produs/p/1"
URL_2 = "https://www.dedeman.ro/ro/produs/p/2"


@pytest.fixture
def db():
    # implicit o baza temporara, in memorie; in GitHub Actions rulam aceleasi teste si pe PostgreSQL
    engine = create_engine(os.getenv("TEST_DATABASE_URL") or "sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


def adauga(db, *urls, tinta=100.0):
    produs = Product(name="Bormasina", target_price=tinta)
    produs.listings = [ProductListing(store_name="TEST", url=url) for url in urls]
    db.add(produs)
    db.commit()


def verifica(db, preturi, email_ok=True):
    """Ruleaza o verificare cu preturi date de test si intoarce alertele incercate."""
    alerte = []

    def pret(url):
        if isinstance(preturi[url], Exception):
            raise preturi[url]
        return preturi[url]

    def trimite(*date):
        alerte.append(date)
        return email_ok

    monitor.check_prices(db, get_price=pret, send_alert=trimite, send_failure=trimite, pause=0)
    return alerte


def test_recunoaste_doar_magazinele_suportate():
    assert find_store(URL).name == "DEDEMAN"
    for url in ("https://www.emag.ro/x", "https://dedeman.ro.fals.com/x", "text"):
        with pytest.raises(ValueError):
            find_store(url)


def test_nu_acceseaza_un_magazin_nesuportat(monkeypatch):
    monkeypatch.setattr(scraper.requests, "Session", lambda: pytest.fail("nu trebuia accesat"))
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


def test_reincearca_alerta_daca_emailul_nu_a_plecat(db):
    adauga(db, URL)
    assert len(verifica(db, {URL: 90.0}, email_ok=False)) == 1
    assert len(verifica(db, {URL: 90.0})) == 1
    assert verifica(db, {URL: 90.0}) == []


def test_nu_repeta_alerta_dupa_ce_magazinul_ieftin_a_cazut(db):
    adauga(db, URL, URL_2)
    assert len(verifica(db, {URL: 90.0, URL_2: 150.0})) == 1
    assert verifica(db, {URL: ValueError("cazut"), URL_2: 150.0}) == []
    assert verifica(db, {URL: 90.0, URL_2: 150.0}) == []


def test_anunta_o_singura_data_un_link_care_nu_mai_merge(db):
    adauga(db, URL)
    eroare = {URL: ValueError("fara pret")}
    assert verifica(db, eroare) == []
    assert verifica(db, eroare) == []
    assert verifica(db, eroare) == [("Bormasina", "TEST", URL, "fara pret")]
    assert verifica(db, eroare) == []
    verifica(db, {URL: 120.0})
    assert db.query(ListingFailure).count() == 0


def test_stergerea_produsului_sterge_si_datele_lui(db):
    adauga(db, URL, URL_2)
    verifica(db, {URL: 90.0, URL_2: ValueError("cazut")})
    db.delete(db.query(Product).one())
    db.commit()
    for tabel in (ProductListing, PriceHistory, SentAlert, ListingFailure):
        assert db.query(tabel).count() == 0


@pytest.mark.parametrize("erori, cod", [(0, 0), (2, 1)])
def test_codul_de_iesire_arata_daca_au_fost_erori(monkeypatch, erori, cod):
    monkeypatch.setattr(main, "check_prices", lambda db: erori)
    assert main.run_once() == cod


def test_emailul_nu_pleaca_fara_configurare(monkeypatch):
    for nume in ("SMTP_SERVER", "SENDER_EMAIL", "SENDER_PASSWORD", "RECEIVER_EMAIL"):
        monkeypatch.delenv(nume, raising=False)
    monkeypatch.setattr(notifier.smtplib, "SMTP", lambda *a, **k: pytest.fail("nu trebuia trimis"))
    assert notifier.send_price_alert("Masa", 90.0, "DEDEMAN", URL) is False


def test_emailul_contine_oferta_si_neutralizeaza_html(monkeypatch):
    trimise = []

    class ServerFals:
        def __init__(self, *args, **kwargs): ...
        def __enter__(self): return self
        def __exit__(self, *args): ...
        def starttls(self): ...
        def login(self, *args): ...
        def send_message(self, mesaj): trimise.append(mesaj)

    monkeypatch.setattr(notifier.smtplib, "SMTP", ServerFals)
    for nume in ("SMTP_SERVER", "SENDER_EMAIL", "SENDER_PASSWORD", "RECEIVER_EMAIL"):
        monkeypatch.setenv(nume, "test@example.com")
    assert notifier.send_price_alert("Masa <b>", 90.0, "DEDEMAN", URL) is True
    text = trimise[0].get_content()
    assert "90.00 RON" in text and URL in text
    assert "Masa &lt;b&gt;" in text
