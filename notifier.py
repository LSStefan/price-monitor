"""Trimiterea emailurilor."""

import html
import logging
import os
import smtplib
from email.message import EmailMessage

from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)


def send_email(subject: str, body_html: str) -> bool:
    """Intoarce True doar daca emailul a fost acceptat de server."""
    server = os.getenv("SMTP_SERVER")
    sender = os.getenv("SENDER_EMAIL")
    password = os.getenv("SENDER_PASSWORD")
    receiver = os.getenv("RECEIVER_EMAIL")
    if not all((server, sender, password, receiver)):
        log.warning("Datele SMTP nu sunt configurate. Emailul nu s-a trimis.")
        return False

    message = EmailMessage()
    message["Subject"] = " ".join(subject.split())
    message["From"] = sender
    message["To"] = receiver
    message.set_content(body_html, subtype="html")
    try:
        with smtplib.SMTP(server, int(os.getenv("SMTP_PORT") or 587), timeout=30) as smtp:
            smtp.starttls()
            smtp.login(sender, password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as e:
        log.error("Emailul nu s-a trimis: %s", e)
        return False
    log.info("Email trimis: %s", message["Subject"])
    return True


def send_price_alert(product: str, price: float, store: str, url: str) -> bool:
    return send_email(
        f"[ALERTA PRET] {product}: {price:.2f} RON",
        f"<h2>{html.escape(product)} a ajuns la pretul tinta</h2>"
        f"<p>Pret: <b>{price:.2f} RON</b> la {html.escape(store)}</p>"
        f'<p><a href="{html.escape(url)}">Vezi oferta</a></p>',
    )


def send_failure_alert(product: str, store: str, url: str, error: str) -> bool:
    return send_email(
        f"[PRICE MONITOR] Nu mai pot citi pretul: {product}",
        f"<p>Pretul pentru <b>{html.escape(product)}</b> de la {html.escape(store)} "
        f"nu a putut fi citit la mai multe verificari la rand.</p>"
        f"<p>Ultima eroare: {html.escape(error)}</p>"
        f'<p><a href="{html.escape(url)}">Verifica linkul</a></p>',
    )
