from database import init_db, SessionLocal, Product, ProductListing, PriceHistory
from scraper import scrape_product_price, clean_price
from stores import STORES, find_store
import os
import smtplib
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()
SMTP_SERVER = os.getenv("SMTP_SERVER")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SENDER_EMAIL = os.getenv("SENDER_EMAIL")
SENDER_PASSWORD = os.getenv("SENDER_PASSWORD")
RECEIVER_EMAIL = os.getenv("RECEIVER_EMAIL")

def send_email_alert(product_name: str, price: float, store: str, url: str):
    if not SENDER_EMAIL or "emailul_tau" in SENDER_EMAIL:
        print("[AVERTISMENT] Datele SMTP nu sunt configurate. Emailul nu s-a trimis.")
        return
        
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"[ALERTA PRET] {product_name} a scazut la {price:.2f} RON!"
        msg["From"] = SENDER_EMAIL
        msg["To"] = RECEIVER_EMAIL
        
        html_content = f"""
        <html>
          <body style="font-family: Arial, sans-serif; color: #333;">
            <h2>Alerta de pret!</h2>
            <p>Produsul <b>{product_name}</b> a atins pretul tinta!</p>
            <p>Pret gasit: <b style="color: green; font-size: 18px;">{price:.2f} RON</b></p>
            <p>Magazin: <b>{store}</b></p>
            <p><a href="{url}" style="background-color: #007bff; color: white; padding: 10px 15px; text-decoration: none; border-radius: 5px;">Vezi oferta direct pe site</a></p>
          </body>
        </html>
        """
        msg.attach(MIMEText(html_content, "html"))
        
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, RECEIVER_EMAIL, msg.as_string())
            print(f"[SUCCES] Alerta pe email a fost trimisa catre {RECEIVER_EMAIL}!")
    except Exception as e:
        print(f"[EROARE] Nu s-a putut trimite emailul: {e}")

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

def last_price(db, listing) -> float | None:
    entry = (
        db.query(PriceHistory)
        .filter(PriceHistory.listing_id == listing.id)
        .order_by(PriceHistory.id.desc())
        .first()
    )
    return entry.price if entry else None

def should_alert(price: float, target: float, previous: float | None) -> bool:
    """Alerta doar cand pretul coboara sub tinta, nu la fiecare verificare cat timp ramane acolo."""
    return price <= target and (previous is None or previous > target)

def run_comparator(db, get_price=scrape_product_price, send_alert=send_email_alert, pause=2):
    products = db.query(Product).all()
    if not products:
        print("\n[INFO] Nu ai niciun produs in baza de date. Foloseste optiunea 1 mai intai!")
        return

    print(f"\n[START] Verificam {len(products)} produse...\n")
    for product in products:
        print("=" * 60)
        print(f"PRODUS: {product.name} (Tinta: {product.target_price} RON)")
        print("=" * 60)

        current_offers = []
        previous_prices = []
        for listing in product.listings:
            print(f" -> Verificam [{listing.store_name}]...")
            try:
                price = get_price(listing.url)
            except Exception as e:
                print(f"    [EROARE] {listing.store_name}: {e}")
                continue

            previous = last_price(db, listing)
            if previous is not None:
                previous_prices.append(previous)
            db.add(PriceHistory(listing_id=listing.id, price=price))
            db.commit()
            current_offers.append({"store": listing.store_name, "price": price, "url": listing.url})
            print(f"    Pret: {price:.2f} RON")
            time.sleep(pause)  # nu incarcam magazinul cu cereri una dupa alta

        if not current_offers:
            print("\n[EROARE] Nicio oferta nu a putut fi extrasa.\n")
            continue

        best = min(current_offers, key=lambda offer: offer["price"])
        print(f"\n[REZULTAT] Cel mai bun pret: {best['price']:.2f} RON la {best['store']}")
        print(f"           Link: {best['url']}")

        if should_alert(best["price"], product.target_price, min(previous_prices, default=None)):
            print("[ALERTA] Pretul a ajuns la tinta ta!")
            send_alert(product.name, best["price"], best["store"], best["url"])
        elif best["price"] <= product.target_price:
            print("[INFO] Pretul este in continuare sub tinta (alerta a fost declansata deja).")
        else:
            print(f"[INFO] Mai trebuie sa scada cu {best['price'] - product.target_price:.2f} RON pana la tinta.")
        print()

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
    init_db()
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
            run_comparator(db)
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

if __name__ == "__main__":
    main_menu()