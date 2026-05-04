#!/usr/bin/env python3
"""Extrator Google Places Text Search v1 -- salva CSV em prospects/."""
import csv, datetime, io, os, re, sys, time
from pathlib import Path
import requests
from dotenv import load_dotenv

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")
API_KEY = os.getenv("GOOGLE_PLACES_API_KEY", "").strip()
if not API_KEY:
    print("Erro: GOOGLE_PLACES_API_KEY nao definida no .env")
    sys.exit(1)

query = " ".join(sys.argv[1:]).strip()
if not query:
    print('Uso: python extrator.py "corretor de seguros recife"')
    sys.exit(1)

PROSPECTS_DIR = BASE / "prospects"
PROSPECTS_DIR.mkdir(exist_ok=True)

today = datetime.date.today().isoformat()
slug = re.sub(r"[^\w]+", "_", query.lower()).strip("_")[:60]
out_csv = PROSPECTS_DIR / f"{today}_{slug}.csv"

ENDPOINT = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = (
    "places.displayName,places.formattedAddress,"
    "places.nationalPhoneNumber,places.internationalPhoneNumber,"
    "places.websiteUri,places.rating,places.userRatingCount,"
    "places.googleMapsUri,places.photos,places.primaryTypeDisplayName,"
    "places.reviews,places.types,"
    "nextPageToken"
)
HEADERS = {
    "Content-Type": "application/json",
    "X-Goog-Api-Key": API_KEY,
    "X-Goog-FieldMask": FIELD_MASK,
}


def is_celular(phone_e164: str) -> bool:
    """Numero movel brasileiro: +55 + DDD(2) + 9XXXXXXXX(9 digitos)."""
    digits = re.sub(r"\D", "", phone_e164 or "")
    return len(digits) == 13 and digits.startswith("55") and digits[4] == "9"


def calc_recencia_dias(reviews: list) -> int | None:
    if not reviews:
        return None
    newest = reviews[0].get("publishTime", "")
    if not newest:
        return None
    try:
        dt = datetime.datetime.fromisoformat(newest.replace("Z", "+00:00"))
        return (datetime.datetime.now(datetime.timezone.utc) - dt).days
    except Exception:
        return None


def fetch_page(text_query: str, page_token: str | None = None) -> dict:
    body: dict = {
        "textQuery": text_query,
        "languageCode": "pt-BR",
        "regionCode": "BR",
        "maxResultCount": 20,
    }
    if page_token:
        body["pageToken"] = page_token
    r = requests.post(ENDPOINT, headers=HEADERS, json=body, timeout=20)
    r.raise_for_status()
    return r.json()


places: list[dict] = []
page_token = None
MAX_PAGES = 3

print(f'Query: "{query}"')
for page_num in range(MAX_PAGES):
    try:
        data = fetch_page(query, page_token)
    except Exception as e:
        print(f"  [erro] pagina {page_num + 1}: {e}")
        break
    batch = data.get("places") or []
    places.extend(batch)
    page_token = data.get("nextPageToken")
    print(f"  Pagina {page_num + 1}: {len(batch)} lugares  (acumulado: {len(places)})")
    if not page_token:
        break
    time.sleep(1.2)

FIELDNAMES = [
    "nome", "telefone", "whatsapp", "celular",
    "site", "endereco", "score", "nota", "avaliacoes",
    "nrl", "recencia_dias", "maps", "fotos", "categoria",
]

rows = []
for p in places:
    phone_local = p.get("nationalPhoneNumber", "")
    phone_intl = p.get("internationalPhoneNumber", "")
    wa_digits = re.sub(r"\D", "", phone_intl or phone_local)
    if wa_digits and not wa_digits.startswith("55"):
        wa_digits = "55" + wa_digits
    wa_e164 = "+" + wa_digits if wa_digits else ""

    rating = p.get("rating")
    nrl = round(float(rating), 1) if rating is not None else 5.0
    reviews = p.get("reviews") or []
    rec_dias = calc_recencia_dias(reviews)

    rows.append({
        "nome": (p.get("displayName") or {}).get("text", ""),
        "telefone": phone_local,
        "whatsapp": wa_e164,
        "celular": "Sim" if is_celular(wa_e164) else "Nao",
        "site": p.get("websiteUri", ""),
        "endereco": p.get("formattedAddress", ""),
        "score": rating if rating is not None else "",
        "nota": rating if rating is not None else "",
        "avaliacoes": p.get("userRatingCount", 0),
        "nrl": nrl,
        "recencia_dias": rec_dias if rec_dias is not None else "",
        "maps": p.get("googleMapsUri", ""),
        "fotos": len(p.get("photos") or []),
        "categoria": (p.get("primaryTypeDisplayName") or {}).get("text", ""),
    })

with out_csv.open("w", encoding="utf-8-sig", newline="") as fh:
    writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
    writer.writeheader()
    writer.writerows(rows)

print(f"\nTotal: {len(rows)} resultados")
print(f"Salvo: {out_csv}")
