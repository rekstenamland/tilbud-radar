#!/usr/bin/env python3
"""tilbud-radar — Velg produktene du vil tracke. Få dem på e-post når de er på tilbud.

Søker eTilbudsavis (Tjek API) for valgte produkter på tvers av norske
matvarekjeder. Bygger en HTML-rapport sortert etter rabatt og sender via
SMTP — eller skriver til stdout med `--dry-run`.

Kjør:
  python run.py                    # send e-post
  python run.py --dry-run          # skriv HTML, ikke send
  python run.py --config min.yaml  # bruk annen config-fil
"""
from __future__ import annotations

import argparse
import os
import smtplib
import sys
import tempfile
import webbrowser
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Mapping

import yaml

from lib.tilbud_core import build_html, collect_offers

DAYS_NO = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]
MONTHS_NO = ["", "januar", "februar", "mars", "april", "mai", "juni",
             "juli", "august", "september", "oktober", "november", "desember"]


def load_config(path: Path) -> dict:
    if not path.exists():
        print(
            f"✗ Fant ikke {path}. Kopier config.example.yaml til config.yaml og rediger.",
            file=sys.stderr,
        )
        sys.exit(1)
    with path.open() as f:
        return yaml.safe_load(f)


def env(name: str, required: bool = True) -> str:
    val = os.environ.get(name, "").strip()
    if not val and required:
        print(f"✗ Miljøvariabel {name} mangler. Se .env.example.", file=sys.stderr)
        sys.exit(1)
    return val


def send_email(subject: str, html: str, sender: str, recipient: str, password: str,
               smtp_host: str, smtp_port: int) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    msg.attach(MIMEText("Se HTML-versjon i e-postklienten.", "plain"))
    msg.attach(MIMEText(html, "html"))
    with smtplib.SMTP_SSL(smtp_host, smtp_port) as srv:
        srv.login(sender, password)
        srv.sendmail(sender, recipient, msg.as_string())
    print(f"✓ Tilbudsrapport sendt til {recipient}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Tilbudsradar — produkter på tilbud i din region.")
    parser.add_argument("--dry-run", action="store_true", help="Skriv HTML til stdout, ikke send.")
    parser.add_argument(
        "--config", type=Path, default=Path(__file__).parent / "config.yaml",
        help="Sti til config.yaml (default: ./config.yaml)",
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    location: Mapping[str, float] = cfg["location"]
    products: list[dict] = cfg["products"]
    title: str = cfg.get("title", "Tilbudsradar")
    footer: str = cfg.get("footer", "Data fra eTilbudsavis")

    now = datetime.now(timezone.utc) + timedelta(hours=2)  # Oslo time
    weekday = DAYS_NO[now.weekday()]
    date_str = f"{weekday} {now.day}. {MONTHS_NO[now.month]} {now.year}"

    print(f"Tilbudsradar — {date_str}")
    print(f"Søker i {len(products)} produktkategorier...\n")

    report: dict[str, list[dict]] = {}
    for product in products:
        print(f"  🔍 {product['name']}...")
        offers = collect_offers(product, location)
        report[product["name"]] = offers
        n_with_discount = sum(1 for o in offers if o["discount_pct"])
        print(f"     → {len(offers)} treff, {n_with_discount} med rabatt")

    html = build_html(report, date_str, products, title=title, footer=footer)
    subject = f"🛒 {title} – {now.day}. {MONTHS_NO[now.month]}"

    if args.dry_run:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8")
        tmp.write(html)
        tmp.close()
        print(f"\n✓ Forhåndsvisning lagret: {tmp.name}")
        webbrowser.open(f"file://{tmp.name}")
        print("  Åpnet i nettleseren. Kjør uten --dry-run for å sende e-post.")
        return

    sender = env("SMTP_SENDER")
    recipient = env("RECIPIENT_EMAIL")
    password = env("SMTP_PASSWORD")
    smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "465").strip())

    send_email(subject, html, sender, recipient, password, smtp_host, smtp_port)


if __name__ == "__main__":
    main()
