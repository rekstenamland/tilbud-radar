# tilbud-radar

> Velg produktene du vil tracke. Få dem på e-post når de er på tilbud.

Et selvkjørende Python-script som søker [eTilbudsavis](https://etilbudsavis.no) (Tjek API) for produktene du faktisk kjøper, sortert etter rabatt, levert som en pen HTML-e-post når du vil ha dem.

Ingen konto. Ingen abonnement. Ingen tracking. Bare deg, en `config.yaml`, og et cron-job.

## Hvorfor

Matvarekjedene konkurrerer hardt om uka — men appene deres er treige, varslene er støy, og du leter alltid på feil dag. tilbud-radar samler det du faktisk vil ha (Friele, Lambi, Gilde, hva som helst) og sender en kort liste rett før du handler.

## Hvem

Folk som handler regelmessig, vet hva de pleier å kjøpe, og er lei av å bla seg gjennom DealAler. Krever 10 minutter Python + en Gmail-konto.

## Eksempel-output

Åpne `examples/sample-output.html` i nettleseren for å se en ekte rapport.

## Quickstart (2 minutter)

```bash
git clone https://github.com/rekstenamland/tilbud-radar.git
cd tilbud-radar
bash setup.sh
```

`setup.sh` spør etter lokasjon og produkter, bygger `config.yaml`, kjører en forhåndsvisning som åpnes direkte i nettleseren — alt interaktivt, ingen manuell redigering.

## Manuelt oppsett

Hvis du heller vil gjøre det selv:

```bash
pip install -r requirements.txt
cp config.example.yaml config.yaml
# Rediger config.yaml (produkter + geo) og .env (Gmail-passord)
```

## Kjør

```bash
python run.py --dry-run       # forhåndsvisning i nettleseren
python run.py                 # send e-post
python run.py --help
```

## Automatiser (macOS launchd)

```bash
# Kjør hver mandag kl 08:00
crontab -e
# Legg til:
0 8 * * 1 cd /path/to/tilbud-radar && /usr/bin/env python run.py
```

eller bruk `launchd` (anbefalt på macOS) — eksempel-plist kommer.

## Konfigurasjon

| Nøkkel | Hva | Default |
|--------|-----|---------|
| `location.lat` / `location.lon` | Koordinater for hjemmebutikk-søk | påkrevd |
| `location.radius_km` | Radius for fysiske butikker | 30 |
| `products[]` | Produkter du vil tracke (se config.example.yaml) | påkrevd |
| `title` | Topptekst i e-posten | `"Tilbudsradar"` |
| `footer` | Bunntekst i e-posten | `"Data fra eTilbudsavis"` |

Per produkt:

| Nøkkel | Hva |
|--------|-----|
| `name` | Vises som overskrift |
| `icon` | Emoji (valgfri) |
| `queries` | Søkestrenger sendt til Tjek API |
| `filter_keywords` | Treff må inneholde MINST ett ord (valgfri) |
| `require_all_keywords` | Treff må inneholde ALLE ord (valgfri) |
| `price_min` / `price_max` | Filtrer etter pris (NOK, valgfri) |
| `require_size_g` | Krev pakkestørrelse i gram (valgfri) |

## Hvilke kjeder?

Søker på tvers av REMA 1000, KIWI, MENY, SPAR, Joker, Bunnpris, Extra, Coop Mega, Coop Marked, Coop Prix, og Obs.

## Lisens

MIT. Fork, modifiser, bruk.

---

Made by [Erlend Reksten Amland](https://rekstenamland.no).
