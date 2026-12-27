"""Verificarea preturilor si decizia de a trimite alerte."""

import logging
import time

from database import ListingFailure, PriceHistory, Product, SentAlert
from notifier import send_failure_alert, send_price_alert
from scraper import scrape_product_price

log = logging.getLogger(__name__)

MAX_FAILURES = 3  # dupa atatea esecuri la rand trimitem un email


def check_prices(
    db,
    get_price=scrape_product_price,
    send_alert=send_price_alert,
    send_failure=send_failure_alert,
    pause=2,
) -> int:
    """Verifica toate produsele si intoarce numarul de linkuri care au dat eroare."""
    products = db.query(Product).order_by(Product.id).all()
    if not products:
        log.info("Nu exista produse de verificat.")
        return 0

    errors = 0
    for product in products:
        offers = []
        for listing in product.listings:
            try:
                price = get_price(listing.url)
            except Exception as e:  # un magazin cazut nu opreste restul verificarilor
                errors += 1
                log.error("%s [%s]: %s", product.name, listing.store_name, e)
                _record_failure(db, product, listing, str(e), send_failure)
            else:
                log.info("%s [%s]: %.2f RON", product.name, listing.store_name, price)
                db.add(PriceHistory(listing_id=listing.id, price=price))
                listing.failure = None
                db.commit()
                offers.append((price, listing))
            time.sleep(pause)  # nu incarcam magazinul cu cereri una dupa alta

        if offers:
            _handle_alert(db, product, offers, send_alert)
    return errors


def _handle_alert(db, product, offers, send_alert):
    price, listing = min(offers, key=lambda offer: offer[0])
    if price <= product.target_price:
        if product.alert is not None:
            log.info("%s: alerta a fost trimisa deja.", product.name)
        elif send_alert(product.name, price, listing.store_name, listing.url):
            # salvam doar daca emailul a plecat; altfel reincercam la verificarea urmatoare
            product.alert = SentAlert()
    elif len(offers) == len(product.listings):
        # stim sigur ca toate preturile sunt peste tinta, deci pregatim o alerta noua
        product.alert = None
    db.commit()


def _record_failure(db, product, listing, error, send_failure):
    if listing.failure is None:
        listing.failure = ListingFailure(count=0, notified=False)
    failure = listing.failure
    failure.count += 1
    if failure.count >= MAX_FAILURES and not failure.notified:
        failure.notified = send_failure(product.name, listing.store_name, listing.url, error)
    db.commit()
