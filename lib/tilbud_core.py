"""tilbud_core — generic deal-search engine for Norwegian grocery chains.

Pure logic — no personal data, no SMTP, no file I/O beyond network.
Both the hub-private wrapper (`scripts/tilbud_report.py`) and the public
plug-and-play version (`rekstenamland/tools/tilbud-radar/run.py`) import
from here.

Usage:
    from lib.tilbud_core import collect_offers, build_html, DEFAULT_DEALER_IDS

    config = {
        "location": {"lat": 60.39, "lon": 5.32, "radius_km": 30},
        "products": [
            {"name": "Friele Kaffe", "icon": "☕",
             "queries": ["friele"], "filter_keywords": ["friele"]},
        ],
    }
    report = {p["name"]: collect_offers(p, config["location"]) for p in config["products"]}
    html = build_html(report, "torsdag 16. april 2026", config["products"])
"""
from __future__ import annotations

import json
import re
import sys
import urllib.parse
import urllib.request
from typing import Iterable, Mapping, MutableMapping, Optional, Union


# Norwegian grocery dealer IDs (Tjek/eTilbudsavis). Public info — safe to hardcode.
DEFAULT_DEALER_IDS = ",".join([
    "faa0Ym",   # REMA 1000
    "257bxm",   # KIWI
    "4333pm",   # MENY
    "c062vm",   # SPAR
    "b3e8Fm",   # Joker
    "5b11sm",   # Bunnpris
    "80742m",   # Extra
    "de79dm",   # Coop Mega
    "68baam",   # Coop Marked
    "f5d5lm",   # Coop Prix
    "51dawm",   # Obs
])


# ── Network ───────────────────────────────────────────────────────────────────

def _fetch_json(url: str, user_agent: str = "tilbud-radar/1.0") -> Union[list, dict]:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def search_offers(
    query: str,
    location: Mapping[str, float],
    dealer_ids: str = DEFAULT_DEALER_IDS,
    limit: int = 20,
) -> list[dict]:
    """Search Tjek API for offers matching `query`.

    `location` must have keys `lat`, `lon`, `radius_km`.
    """
    geo = {
        "r_lat": str(location["lat"]),
        "r_lng": str(location["lon"]),
        "r_radius": str(int(location.get("radius_km", 30) * 1000)),
    }
    params = urllib.parse.urlencode({
        "query": query,
        "dealer_ids": dealer_ids,
        "limit": str(limit),
        **geo,
    })
    url = f"https://squid-api.tjek.com/v2/offers/search?{params}"
    try:
        return _fetch_json(url)  # type: ignore[return-value]
    except Exception as e:
        print(f"  ⚠ Søk feilet for '{query}': {e}", file=sys.stderr)
        return []


# ── Parsing ───────────────────────────────────────────────────────────────────

def parse_offer(offer: dict) -> Optional[dict]:
    """Extract relevant fields from a Tjek offer object."""
    pricing = offer.get("pricing", {})
    price = pricing.get("price")
    pre_price = pricing.get("pre_price")
    if price is None:
        return None

    dealer = offer.get("dealer", {})
    run_till = offer.get("run_till", "")

    discount_pct = None
    saving = None
    if pre_price and pre_price > price:
        discount_pct = round((1 - price / pre_price) * 100)
        saving = round(pre_price - price, 2)

    return {
        "heading": offer.get("heading", "").strip(),
        "description": (offer.get("description") or "").strip(),
        "price": price,
        "pre_price": pre_price,
        "discount_pct": discount_pct,
        "saving": saving,
        "dealer": dealer.get("name", "Ukjent"),
        "run_till": run_till[:10] if run_till else "",
    }


def _offer_text(offer: dict) -> str:
    return (offer.get("heading", "") + " " + (offer.get("description") or "")).lower()


def _matches_filter(offer: dict, keywords: Iterable[str]) -> bool:
    text = _offer_text(offer)
    return any(kw in text for kw in keywords)


def _matches_all(offer: dict, keywords: Iterable[str]) -> bool:
    text = _offer_text(offer)
    return all(kw in text for kw in keywords)


def _matches_size(offer: dict, min_g: int) -> bool:
    text = _offer_text(offer)
    for m in re.finditer(r"(\d+[,.]?\d*)\s*(kg|g)\b", text):
        value, unit = m.group(1), m.group(2)
        grams = float(value.replace(",", ".")) * (1000 if unit == "kg" else 1)
        if grams >= min_g:
            return True
    return False


def collect_offers(
    product: Mapping[str, object],
    location: Mapping[str, float],
    dealer_ids: str = DEFAULT_DEALER_IDS,
) -> list[dict]:
    """Search all queries for a product, deduplicate, sort by discount."""
    seen_ids: set[str] = set()
    results: list[dict] = []

    filter_kw = [k.lower() for k in (product.get("filter_keywords") or [])]  # type: ignore[arg-type]
    require_all = [k.lower() for k in (product.get("require_all_keywords") or [])]  # type: ignore[arg-type]
    price_min = product.get("price_min")
    price_max = product.get("price_max")
    require_size_g = product.get("require_size_g")
    queries = product.get("queries") or []

    for query in queries:  # type: ignore[union-attr]
        raw = search_offers(query, location, dealer_ids)
        for offer in raw:
            oid = offer.get("id", "")
            if oid in seen_ids:
                continue
            seen_ids.add(oid)
            if filter_kw and not _matches_filter(offer, filter_kw):
                continue
            if require_all and not _matches_all(offer, require_all):
                continue
            parsed = parse_offer(offer)
            if not parsed:
                continue
            if price_min is not None and parsed["price"] < price_min:  # type: ignore[operator]
                continue
            if price_max is not None and parsed["price"] > price_max:  # type: ignore[operator]
                continue
            if require_size_g and not _matches_size(offer, int(require_size_g)):  # type: ignore[arg-type]
                continue
            results.append(parsed)

    results.sort(key=lambda o: (-(o["discount_pct"] or 0), o["price"]))
    return results


# ── HTML builder ──────────────────────────────────────────────────────────────

def build_html(
    report: MutableMapping[str, list[dict]],
    date_str: str,
    products: list[Mapping[str, object]],
    title: str = "Tilbudsradar",
    footer: str = "Data fra eTilbudsavis",
) -> str:
    """Build HTML email from product→offers mapping."""
    icon_map = {p["name"]: p.get("icon", "🛍️") for p in products}  # type: ignore[index]

    sections = []
    best_deals: list[tuple[float, str, dict]] = []
    has_any_offers = any(offers for offers in report.values())

    for product_name, offers in report.items():
        icon = icon_map.get(product_name, "🛍️")

        if not offers:
            sections.append(f"""
            <div style="margin-bottom:20px;padding:14px 16px;background:#fafafa;border-radius:10px;border:1px solid #efefef;">
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:0;">
                <span style="font-size:20px;line-height:1;">{icon}</span>
                <span style="font-weight:600;color:#555;font-size:15px;">{product_name}</span>
                <span style="margin-left:auto;font-size:12px;color:#bbb;font-style:italic;">Ingen tilbud</span>
              </div>
            </div>""")
            continue

        rows = []
        for o in offers[:5]:
            price_cell = f"<span style='font-weight:600;color:#1a1a1a;'>{o['price']:.0f} kr</span>"
            badge = ""
            if o["discount_pct"]:
                price_cell = (
                    f"<span style='font-weight:700;color:#15803d;font-size:15px;'>{o['price']:.0f} kr</span> "
                    f"<span style='text-decoration:line-through;color:#aaa;font-size:13px;margin-left:2px;'>"
                    f"{o['pre_price']:.0f} kr</span>"
                )
                badge = (
                    f"<span style='display:inline-block;background:#dcfce7;color:#166534;"
                    f"font-weight:700;padding:2px 8px;border-radius:20px;font-size:12px;"
                    f"margin-left:6px;letter-spacing:0.3px;'>−{o['discount_pct']}%</span>"
                )
                best_deals.append((o["saving"], product_name, o))

            desc = f"<br><span style='color:#999;font-size:12px;'>{o['description']}</span>" if o["description"] else ""
            valid = (
                f"<span style='color:#aaa;font-size:12px;'>t.o.m.&nbsp;{o['run_till']}</span>"
                if o["run_till"] else ""
            )

            rows.append(f"""
              <tr>
                <td style="padding:9px 12px;border-bottom:1px solid #f3f3f3;font-size:13px;color:#555;white-space:nowrap;vertical-align:top;">
                  {o['dealer']}
                </td>
                <td style="padding:9px 12px;border-bottom:1px solid #f3f3f3;font-size:14px;vertical-align:top;">
                  <span style="color:#1a1a1a;">{o['heading']}</span>{desc}
                </td>
                <td style="padding:9px 12px;border-bottom:1px solid #f3f3f3;font-size:14px;white-space:nowrap;vertical-align:top;">
                  {price_cell}{badge}
                </td>
                <td style="padding:9px 12px;border-bottom:1px solid #f3f3f3;vertical-align:top;">
                  {valid}
                </td>
              </tr>""")

        n_discount = sum(1 for o in offers if o["discount_pct"])
        count_badge = ""
        if n_discount:
            count_badge = (
                f"<span style='margin-left:8px;background:#fef9c3;color:#854d0e;"
                f"font-size:11px;font-weight:600;padding:2px 8px;border-radius:20px;'>"
                f"{n_discount} på tilbud</span>"
            )

        sections.append(f"""
        <div style="margin-bottom:20px;border-radius:10px;overflow:hidden;border:1px solid #e8e8e8;">
          <div style="padding:12px 16px;background:#f8f8f8;display:flex;align-items:center;gap:8px;">
            <span style="font-size:20px;line-height:1;">{icon}</span>
            <span style="font-weight:700;color:#1a1a1a;font-size:15px;">{product_name}</span>
            {count_badge}
          </div>
          <table style="width:100%;border-collapse:collapse;background:#fff;">
            <tr style="background:#fafafa;">
              <th style="padding:7px 12px;text-align:left;font-size:12px;color:#999;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;border-bottom:1px solid #efefef;">Butikk</th>
              <th style="padding:7px 12px;text-align:left;font-size:12px;color:#999;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;border-bottom:1px solid #efefef;">Produkt</th>
              <th style="padding:7px 12px;text-align:left;font-size:12px;color:#999;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;border-bottom:1px solid #efefef;">Pris</th>
              <th style="padding:7px 12px;text-align:left;font-size:12px;color:#999;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;border-bottom:1px solid #efefef;">Gyldig</th>
            </tr>
            {''.join(rows)}
          </table>
        </div>""")

    best_section = ""
    if best_deals:
        best_deals.sort(key=lambda x: -x[0])
        top = best_deals[:3]
        items = []
        for saving, pname, o in top:
            items.append(
                f"<li style='margin-bottom:8px;font-size:14px;'>"
                f"<strong style='color:#1a1a1a;'>{o['heading']}</strong>"
                f" <span style='color:#666;'>hos {o['dealer']}</span>"
                f" — spar <strong style='color:#15803d;'>{saving:.0f} kr</strong>"
                f" <span style='color:#999;'>({o['price']:.0f} kr vs. {o['pre_price']:.0f} kr)</span>"
                f"</li>"
            )
        best_section = f"""
        <div style="margin-bottom:24px;padding:16px 20px;background:linear-gradient(135deg,#fffbeb,#fef3c7);border:1px solid #fde68a;border-radius:12px;">
          <div style="font-weight:700;color:#92400e;font-size:16px;margin-bottom:10px;">🏆 Ukens beste kjøp</div>
          <ol style="margin:0;padding-left:20px;color:#1a1a1a;">
            {''.join(items)}
          </ol>
        </div>"""

    total_found = sum(len(v) for v in report.values())
    total_deals = sum(1 for v in report.values() for o in v if o["discount_pct"])
    summary = (
        f"{total_found} produkter funnet · {total_deals} på tilbud"
        if has_any_offers else "Ingen tilbud funnet denne uken"
    )

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',system-ui,sans-serif;max-width:680px;margin:0 auto;padding:24px 16px;background:#f5f5f5;">

  <div style="background:#fff;border-radius:14px;padding:24px;margin-bottom:16px;text-align:center;border:1px solid #e8e8e8;">
    <div style="font-size:32px;margin-bottom:6px;">🛒</div>
    <h1 style="margin:0 0 4px;font-size:24px;font-weight:800;color:#1a1a1a;letter-spacing:-0.5px;">{title}</h1>
    <p style="margin:0;color:#888;font-size:14px;">{date_str}</p>
    <p style="margin:8px 0 0;color:#aaa;font-size:13px;">{summary}</p>
  </div>

  {best_section}
  {''.join(sections)}

  <p style="margin-top:16px;color:#bbb;font-size:12px;text-align:center;">
    {footer}
  </p>
</body></html>"""
