#!/usr/bin/env bash
# tilbud-radar — interaktivt oppsett
# Kjør: bash setup.sh
set -euo pipefail

echo ""
echo "  🛒 tilbud-radar — oppsett"
echo "  ─────────────────────────"
echo ""

# ── Sjekk Python + PyYAML ──────────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
  echo "✗ python3 ikke funnet. Installer Python 3.10+ først."
  exit 1
fi

if ! python3 -c "import yaml" 2>/dev/null; then
  echo "→ Installerer PyYAML..."
  pip3 install --quiet PyYAML
fi

# ── Lokasjon ────────────────────────────────────────────────────────────────
echo "Hvor bor du? Skriv inn koordinater (Google Maps → høyreklikk → kopier)."
echo "Trykk Enter for default: Oslo (59.9139, 10.7522)"
echo ""
read -rp "  Breddegrad (lat): " lat
read -rp "  Lengdegrad (lon): " lon
read -rp "  Radius i km [30]: " radius

lat="${lat:-59.9139}"
lon="${lon:-10.7522}"
radius="${radius:-30}"

# ── Produkter ───────────────────────────────────────────────────────────────
echo ""
echo "Hvilke produkter vil du tracke?"
echo "Skriv hvert produkt på én linje. Tom linje avslutter."
echo "(Eksempler: Friele Kaffe, Pepsi Max brett, Lambi toalettpapir)"
echo ""

products=()
while true; do
  read -rp "  Produkt: " p
  [[ -z "$p" ]] && break
  products+=("$p")
done

if [[ ${#products[@]} -eq 0 ]]; then
  echo ""
  echo "Ingen produkter valgt — bruker eksempel-produkter fra config.example.yaml."
  cp config.example.yaml config.yaml
else
  # Bygg config.yaml
  cat > config.yaml <<YAML
# Generert av setup.sh — rediger fritt
location:
  lat: ${lat}
  lon: ${lon}
  radius_km: ${radius}

title: "Tilbudsradar"
footer: "Data fra eTilbudsavis"

products:
YAML

  for p in "${products[@]}"; do
    # Lag et rimelig søkeord fra produktnavnet
    lower=$(echo "$p" | tr '[:upper:]' '[:lower:]')
    cat >> config.yaml <<YAML
  - name: "${p}"
    queries: ["${lower}"]
YAML
  done
fi

# ── SMTP (valgfritt) ───────────────────────────────────────────────────────
echo ""
echo "Vil du sette opp e-post-utsendelse nå? (du kan gjøre det senere)"
read -rp "  Sett opp SMTP? [y/N]: " setup_smtp

if [[ "$setup_smtp" =~ ^[yYjJ] ]]; then
  read -rp "  Avsender e-post (Gmail): " smtp_sender
  read -rp "  Mottaker e-post: " recipient
  read -rsp "  App-passord (Gmail → App passwords): " smtp_pass
  echo ""
  cat > .env <<ENV
SMTP_SENDER=${smtp_sender}
RECIPIENT_EMAIL=${recipient}
SMTP_PASSWORD=${smtp_pass}
# SMTP_HOST=smtp.gmail.com
# SMTP_PORT=465
ENV
  echo "  ✓ .env lagret"
fi

# ── Kjør dry-run ────────────────────────────────────────────────────────────
echo ""
echo "─────────────────────────────"
echo "✓ Oppsett ferdig! Kjører forhåndsvisning..."
echo ""
python3 run.py --dry-run

echo ""
echo "Neste steg:"
echo "  • Rediger config.yaml for å justere produkter og filtre"
echo "  • Sett opp .env for e-post (se .env.example)"
echo "  • Kjør: python3 run.py"
echo ""
