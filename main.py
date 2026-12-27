import argparse
import logging
import os
import sys
import time

from database import init_db, SessionLocal, Product, ProductListing
from monitor import check_prices
from scraper import clean_price
from stores import STORES, find_store

log = logging.getLogger("price-monitor")

def add_product(db):
    print("\n--- ADAUGARE PRODUS ---")
    name = input("Introdu numele produsului: ").strip()
    if not name:
        print("[EROARE] Numele nu poate fi gol.")
        return
    try:
        target_price = clean_price(input("Introdu pretul tinta (RON): "))
    except ValueError:
        print("[EROARE] Pret invalid.")
        return

    print(f"Magazine suportate: {', '.join(store.domain for store in STORES)}")
    print("Introdu linkurile produsului (lasa gol si apasa Enter cand ai terminat):")
    listings = []
    while url := input("URL magazin (sau Enter pentru iesire): ").strip():
        try:
            store = find_store(url)
        except ValueError as e:
            print(f"   [EROARE] {e}")
            continue
        listings.append(ProductListing(store_name=store.name, url=url))
        print(f"   [OK] Link adaugat pentru magazinul [{store.name}].")

    if not listings:
        print("[INFO] Produsul nu a fost salvat, pentru ca nu are niciun link.")
        return
    db.add(Product(name=name, target_price=target_price, listings=listings))
    db.commit()
    print(f"[SUCCES] Produsul '{name}' a fost salvat in baza de date!")

def delete_product(db):
    products = db.query(Product).all()
    if not products:
        print("\n[INFO] Baza de date este goala.")
        return
        
    print("\n--- PRODUSE SALVATE ---")
    for p in products:
        print(f"ID: {p.id} | {p.name} (Tinta: {p.target_price} RON) - {len(p.listings)} magazine")
        
    try:
        prod_id = int(input("\nIntrodu ID-ul produsului pe care vrei sa il stergi (sau 0 pt anulare): "))
        if prod_id == 0:
            return
        prod = db.query(Product).filter(Product.id == prod_id).first()
        if prod:
            db.delete(prod)
            db.commit()
            print(f"[SUCCES] Produsul '{prod.name}' a fost sters.")
        else:
            print("[EROARE] ID inexistent.")
    except ValueError:
        print("[EROARE] Introdu un numar valid.")

def view_database(db):
    products = db.query(Product).all()
    if not products:
        print("\n[INFO] Baza de date este goala.")
        return

    print("\n================ CONTINUT BAZA DE DATE ================")
    for p in products:
        print(f"\n[PRODUS ID: {p.id}] {p.name}")
        print(f"  -> Pret Tinta: {p.target_price} RON")
        print(f"  -> Magazine monitorizate ({len(p.listings)}):")
        
        for l in p.listings:
            print(f"     * [{l.store_name}] URL: {l.url}")
            if l.history:
                print("       Istoric preturi:")
                for h in l.history:
                    data_f = h.timestamp.strftime("%Y-%m-%d %H:%M:%S")
                    print(f"         - {h.price:.2f} RON (la {data_f} UTC)")
            else:
                print("       Istoric preturi: Niciun pret inregistrat inca.")
    print("=======================================================")

def main_menu():
    db = SessionLocal()
    
    while True:
        print("\n================ PRICE MONITOR ================")
        print("1. Adauga produs nou")
        print("2. Verifica preturile produselor salvate")
        print("3. Sterge un produs din baza de date")
        print("4. Afiseaza produsele si istoricul preturilor")
        print("0. Iesire")
        print("======================================================")
        
        choice = input("Alege o optiune (0-4): ").strip()
        
        if choice == "1":
            add_product(db)
        elif choice == "2":
            check_prices(db)
        elif choice == "3":
            delete_product(db)
        elif choice == "4":
            view_database(db)
        elif choice == "0":
            print("La revedere!")
            break
        else:
            print("[EROARE] Optiune invalida.")
            
    db.close()

def run_once() -> int:
    """O singura verificare, pentru cron sau systemd. Codul 1 inseamna ca un link a dat eroare."""
    with SessionLocal() as db:
        return 1 if check_prices(db) else 0

def run_forever(hours: float):
    """Verifica preturile la fiecare cateva ore, pana cand programul este oprit."""
    while True:
        try:
            run_once()
        except Exception:
            log.exception("Verificarea a esuat.")
        log.info("Urmatoarea verificare este peste %g ore.", hours)
        time.sleep(hours * 3600)

def check_interval() -> float:
    hours = float(os.getenv("CHECK_INTERVAL_HOURS") or 24)
    if hours < 1:
        raise ValueError("CHECK_INTERVAL_HOURS trebuie sa fie cel putin 1.")
    return hours

def main() -> int:
    parser = argparse.ArgumentParser(description="Urmareste preturi si trimite alerte pe email.")
    parser.add_argument(
        "comanda",
        nargs="?",
        default="meniu",
        choices=["meniu", "verifica", "porneste"],
        help="meniu (implicit), verifica (o singura data) sau porneste (verificare periodica)",
    )
    command = parser.parse_args().comanda
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)

    init_db()
    if command == "verifica":
        return run_once()
    if command == "porneste":
        run_forever(check_interval())
    main_menu()
    return 0

if __name__ == "__main__":
    sys.exit(main())
