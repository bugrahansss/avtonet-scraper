"""Parse Avto.net search result pages and listing (detail) pages.

Avto.net is Slovenia's largest car marketplace. Pages are server-rendered HTML in
windows-1250. Result cards carry title, price, first registration, mileage, fuel,
gearbox and engine; the listing page adds a "basic data" table and equipment lists.

Seller names and phone numbers are never extracted.
"""

from __future__ import annotations

import html as htmllib
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

BASE = "https://www.avto.net"

LISTING_FIELDS = [
    "id",
    "title",
    "price_eur",
    "old_price_eur",
    "financing_price_eur",
    "condition",
    "first_registration",
    "mileage_km",
    "fuel",
    "gearbox",
    "engine_ccm",
    "power_kw",
    "power_hp",
    "promoted",
    "seller_type",
    "dealer_id",
    "image_url",
    "url",
]

DETAIL_FIELDS = [
    "id",
    "title",
    "price_eur",
    "condition",
    "first_registration",
    "production_year",
    "mileage_km",
    "owners",
    "inspection_valid_until",
    "fuel",
    "gearbox",
    "engine_ccm",
    "power_kw",
    "power_hp",
    "body_type",
    "doors",
    "color",
    "interior",
    "location",
    "consumption_l_100km",
    "emission_class",
    "co2_g_km",
    "equipment_count",
    "equipment",
    "url",
]

# Default value of every search field, as the site's own pagination links send them.
# Sending only a few fields gives "error code 005"; sending all of them works.
SEARCH_DEFAULTS = [
    ("znamka", ""), ("model", ""), ("modelID", ""), ("tip", ""), ("znamka2", ""), ("model2", ""),
    ("tip2", ""), ("znamka3", ""), ("model3", ""), ("tip3", ""), ("cenaMin", "0"), ("cenaMax", "999999"),
    ("letnikMin", "0"), ("letnikMax", "2090"), ("bencin", "0"), ("starost2", "999"), ("oblika", "0"),
    ("ccmMin", "0"), ("ccmMax", "99999"), ("mocMin", "0"), ("mocMax", "999999"), ("kmMin", "0"),
    ("kmMax", "9999999"), ("kwMin", "0"), ("kwMax", "999"), ("motortakt", "0"), ("motorvalji", "0"),
    ("lokacija", "0"), ("sirina", "0"), ("dolzina", ""), ("dolzinaMIN", "0"), ("dolzinaMAX", "100"),
    ("nosilnostMIN", "0"), ("nosilnostMAX", "999999"), ("sedezevMIN", "0"), ("sedezevMAX", "9"),
    ("lezisc", ""), ("presek", "0"), ("premer", "0"), ("col", "0"), ("vijakov", "0"), ("EToznaka", "0"),
    ("vozilo", ""), ("airbag", ""), ("barva", ""), ("barvaint", ""), ("doseg", "0"), ("BkType", "0"),
    ("BkOkvir", "0"), ("BkOkvirType", "0"), ("Bk4", "0"), ("EQ1", "1000000000"), ("EQ2", "1000000000"),
    ("EQ3", "1000000000"), ("EQ4", "100000000"), ("EQ5", "1000000000"), ("EQ6", "1000000000"),
    ("EQ7", "1110100120"), ("EQ8", "1010000000"), ("EQ9", "1000000020"), ("EQ10", "1000000000"),
    ("EQ11", "1000000000"), ("EQ12", "122000000"), ("KAT", "1010000000"), ("PIA", ""), ("PIAzero", ""),
    ("PIAOut", ""), ("PSLO", ""), ("akcija", "0"), ("paketgarancije", ""), ("broker", "0"),
    ("prikazkategorije", "0"), ("kategorija", "0"), ("ONLvid", "0"), ("ONLnak", "0"), ("zaloga", "10"),
    ("arhiv", "0"), ("presort", "3"), ("tipsort", "DESC"), ("stran", "1"),
]


def search_url(make: str, model: str = "", page: int = 1, price_min: int = 0, price_max: int = 999999,
               year_min: int = 0, year_max: int = 2090, km_max: int = 9999999) -> str:
    """Full results URL for a make/model search, in the site's own parameter format."""
    values = dict(SEARCH_DEFAULTS)
    values.update({
        "znamka": make, "model": model, "stran": str(page),
        "cenaMin": str(price_min), "cenaMax": str(price_max),
        "letnikMin": str(year_min), "letnikMax": str(year_max), "kmMax": str(km_max),
    })
    return f"{BASE}/Ads/results.asp?" + urlencode([(k, values[k]) for k, _ in SEARCH_DEFAULTS])


def listing_url(listing_id: Any) -> str:
    return f"{BASE}/Ads/details.asp?id={listing_id}"


def fix_text(page: str) -> str:
    """Undo double encoding: UTF-8 bytes that were read as windows-1250 ("ÄŤ" -> "č")."""
    if "Ä" not in page and "Ĺ" not in page:
        return page
    try:
        return page.encode("cp1250").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return page


def _text(fragment: Optional[str]) -> str:
    if not fragment:
        return ""
    fragment = re.sub(r"<!--.*?-->", " ", fragment, flags=re.S)
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def _int(value: Any) -> Optional[int]:
    digits = re.sub(r"[^\d]", "", str(value or ""))
    return int(digits) if digits else None


def _float(value: Any) -> Optional[float]:
    m = re.search(r"\d+(?:[.,]\d+)?", str(value or ""))
    return float(m.group(0).replace(",", ".")) if m else None


def _engine(text: str) -> Dict[str, Optional[int]]:
    ccm = re.search(r"(\d+)\s*ccm", text)
    kw = re.search(r"(\d+)\s*kW", text)
    hp = re.search(r"(\d+)\s*KM", text)
    return {
        "engine_ccm": int(ccm.group(1)) if ccm else None,
        "power_kw": int(kw.group(1)) if kw else None,
        "power_hp": int(hp.group(1)) if hp else None,
    }


def parse_results(page: str) -> List[Dict[str, Any]]:
    """Every listing card on a results page, promoted ("TOP PONUDBA") cards included."""
    page = fix_text(page)
    rows = []
    for card in page.split("GO-Results-Row")[1:]:
        id_match = re.search(r"details\.asp\?id=(\d+)", card)
        if not id_match:
            continue
        listing_id = id_match.group(1)
        title = _text((re.search(r'class="GO-Results-Naziv[^"]*"[^>]*>(.*?)</div>', card, re.S) or [None, ""])[1])
        data = {}
        for label, value in re.findall(r'<td class="[^"]*d-md-block[^"]*">([^<]+)</td>\s*<td[^>]*>(.*?)</td>', card, re.S):
            data[_text(label)] = _text(value)
        regular = re.search(r'Price-TXT-Regular">([^<]+)<', card)
        old = re.search(r'Price-TXT-StaraCena">([^<]+)<', card)
        offer = re.search(r'Price-TXT-AkcijaCena">([^<]+)<', card)
        offer_label = _text((re.search(r'Price-Akcija-TXT">(.*?)</div>', card, re.S) or [None, ""])[1]).upper()
        financing = offer if offer and "FINANC" in offer_label else None
        price = regular or (offer if offer and not financing else None)
        logo = re.search(r'Logo[^"]*"[^>]*>\s*(?:<a [^>]*>\s*)?<img src="([^"]+)"', card)
        dealer = re.search(r"logotipi/(\d+)", logo.group(1)) if logo else None
        image = re.search(r'<img src="(https://images\.avto\.net/[^"]+)"', card)
        row = {
            "id": listing_id,
            "title": title,
            "price_eur": _int(price.group(1)) if price else None,
            "old_price_eur": _int(old.group(1)) if old else None,
            "financing_price_eur": _int(financing.group(1)) if financing else None,
            "condition": "new" if data.get("Starost", "").upper() == "NOVO" else "used",
            "first_registration": _int(data.get("1.registracija")),
            "mileage_km": _int(data.get("Prevoženih")),
            "fuel": data.get("Gorivo", ""),
            "gearbox": data.get("Menjalnik", ""),
            **_engine(data.get("Motor", "")),
            "promoted": "GO-Results-Top-BadgeTop" in card,
            "seller_type": "dealer" if dealer else "private",
            "dealer_id": dealer.group(1) if dealer else "",
            "image_url": image.group(1) if image else "",
            "url": listing_url(listing_id),
        }
        rows.append(row)
    return rows


def page_numbers(page: str) -> List[int]:
    """Page numbers linked from the pagination bar."""
    return sorted({int(n) for n in re.findall(r'stran=(\d+)"', page)})


def parse_listing(page: str, url: str = "") -> Dict[str, Any]:
    """Specs, location and equipment of one listing page."""
    page = fix_text(page)
    if "Osnovni podatki" not in page:
        raise ValueError("Not a listing page (no 'Osnovni podatki' table)")
    table: Dict[str, str] = {}
    for label, value in re.findall(r'<th scope="row" class="font-weight-normal">([^<]+)</th>\s*<td[^>]*>(.*?)</td>', page, re.S):
        table[_text(label).rstrip(":")] = _text(value)
    id_match = re.search(r"mailing\.asp\?ID=(\d+)", page) or re.search(r"details\.asp\?id=(\d+)", url or "")
    title_match = re.search(r"<title>([^<]*)</title>", page)
    title = re.split(r",\s+letnik", _text(title_match.group(1)))[0] if title_match else ""
    price = re.search(r'<p class="h\d font-weight-bold align-middle[^"]*">\s*([\d.]+)\s*€', page)
    first = table.get("Prva registracija", "")
    items = [_text(x) for block in re.findall(r'<ul class="list[^"]*">(.*?)</ul>', page, re.S)
             for x in re.findall(r"<li>(.*?)</li>", block, re.S)]
    items = [x for x in items if x]
    engine = _engine(table.get("Motor", ""))
    return {
        "id": id_match.group(1) if id_match else "",
        "title": title,
        "price_eur": _int(price.group(1)) if price else None,
        "condition": table.get("Starost", ""),
        "first_registration": re.sub(r"\s*/\s*", "/", first),
        "production_year": _int(table.get("Leto proizvodnje")),
        "mileage_km": _int(table.get("Prevoženi km")),
        "owners": _int((re.search(r'>Lastnikov</span>\s*<h5[^>]*>\s*(\d+)', page) or [None, ""])[1]),
        "inspection_valid_until": re.sub(r"\s*/\s*", "/", table.get("Tehnični pregled velja do", "")),
        "fuel": table.get("Gorivo", ""),
        "gearbox": table.get("Menjalnik", ""),
        **engine,
        "body_type": table.get("Oblika", ""),
        "doors": _int(table.get("Št.vrat")),
        "color": table.get("Barva", ""),
        "interior": table.get("Notranjost", ""),
        "location": table.get("Kraj ogleda", ""),
        "consumption_l_100km": _float(table.get("Kombinirana vožnja")),
        "emission_class": table.get("Emisijski razred", ""),
        "co2_g_km": _int(table.get("Emisija CO2")),
        "equipment_count": len(items),
        "equipment": " | ".join(items),
        "url": url or (listing_url(id_match.group(1)) if id_match else ""),
    }
