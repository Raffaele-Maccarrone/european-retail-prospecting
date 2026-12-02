"""Explicit Overpass searches; no geocoder, scraping or automatic background crawl."""

import hashlib

import requests
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.db import transaction

from crm.models import Candidate, SearchRun, Store
from crm.services.geo import coordinates, distance_km, validate_origin

CATEGORIES = {
    "religion": "Artigos religiosos",
    "religious_books": "Livrarias religiosas",
    "religious_gifts": "Lembranças religiosas / santuários",
    "toys": "Brinquedos e pelúcias",
    "gifts": "Presentes e lembranças",
    "baby": "Produtos para bebês",
}
RELIGIOUS = ["religion", "religious_books", "religious_gifts", "toys", "gifts"]
OTHER = ["toys", "gifts", "baby"]
SELECTORS = {
    "religion": ['["shop"="religion"]'],
    "religious_books": [
        '["shop"="books"]["religion"]',
        '["shop"="books"]["books"~"religion|christian|catholic",i]',
    ],
    "religious_gifts": [
        '["shop"~"^(gift|souvenir)$"]["religion"]',
        '["shop"~"^(gift|souvenir)$"]["name"~"religios|santuari|sanctuair|sanctuar",i]',
    ],
    "toys": ['["shop"="toys"]'],
    "gifts": ['["shop"~"^(gift|souvenir)$"]'],
    "baby": ['["shop"="baby_goods"]'],
}


class SearchError(Exception):
    pass


def query(text, ttl=3600):
    key = "osm:" + hashlib.sha256(text.encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    if not cache.add("osm-busy", True, timeout=115):
        raise SearchError("Já existe uma consulta em andamento. Aguarde e tente novamente.")
    try:
        response = requests.post(
            settings.OVERPASS_URL,
            data={"data": text},
            headers={"User-Agent": settings.OSM_USER_AGENT},
            timeout=(10, 100),
        )
        response.raise_for_status()
        result = response.json()
        if result.get("remark"):
            raise SearchError(
                "O OpenStreetMap interrompeu a consulta. Tente novamente mais tarde ou escolha uma cidade menor."
            )
        elements = result.get("elements")
        if not isinstance(elements, list):
            raise SearchError("Resposta inválida da fonte de dados.")
        cache.set(key, elements, ttl)
        return elements
    except (requests.RequestException, ValueError) as exc:
        raise SearchError(
            "Não foi possível consultar o OpenStreetMap. Verifique a conexão ou tente novamente mais tarde."
        ) from exc
    finally:
        cache.delete("osm-busy")


def regions(country):
    if country not in Store.Country.values:
        raise SearchError("País inválido.")
    # Autonomous Portuguese regions are included alongside mainland districts.
    extra = (
        'rel(area.c)["boundary"="administrative"]["admin_level"="4"];' if country == "PT" else ""
    )
    text = f'[out:json][timeout:90];area["ISO3166-1"="{country}"]["admin_level"="2"]->.c;(rel(area.c)["boundary"="administrative"]["admin_level"="6"];{extra});out tags;'
    return sorted(
        [
            {"id": e["id"], "name": e.get("tags", {}).get("name", "Sem nome")}
            for e in query(text, 86400)
        ],
        key=lambda x: x["name"],
    )


def cities(country, region_id):
    allowed = {x["id"] for x in regions(country)}
    if region_id not in allowed:
        raise SearchError("Área não pertence ao país selecionado.")
    level = 7 if country == "PT" else 8
    text = f'[out:json][timeout:90];area({3600000000 + region_id})->.a;rel(area.a)["boundary"="administrative"]["admin_level"="{level}"];out tags;'
    return sorted(
        [
            {"id": e["id"], "name": e.get("tags", {}).get("name", "Sem nome")}
            for e in query(text, 86400)
        ],
        key=lambda x: x["name"],
    )


def classify(t):
    shop = t.get("shop", "")
    result = []
    if shop == "religion":
        result.append("religion")
    if shop == "books":
        result.append("religious_books")
    if shop == "toys":
        result.append("toys")
    if shop in ("gift", "souvenir"):
        result.append("gifts")
        if t.get("religion") or any(
            s in t.get("name", "").lower()
            for s in ["religios", "santuari", "sanctuair", "sanctuar"]
        ):
            result.append("religious_gifts")
    if shop == "baby_goods":
        result.append("baby")
    return result


def clean_email(value):
    for part in value.replace(",", ";").split(";"):
        part = part.strip().removeprefix("mailto:")
        try:
            validate_email(part)
            return part
        except ValidationError:
            pass
    return ""


def clean_url(value):
    value = value.strip()
    if value and "://" not in value:
        value = "https://" + value
    try:
        URLValidator(schemes=["http", "https"])(value)
        return value
    except ValidationError:
        return ""


def parse(e, country, region, city):
    t = e.get("tags", {})
    data = {
        "name": t.get("name") or t.get("brand") or "Loja sem nome no OSM",
        "country": country,
        "region": region,
        "city": t.get("addr:city") or t.get("addr:town") or t.get("addr:village") or city,
        "address": t.get("addr:full")
        or " ".join(filter(None, [t.get("addr:street"), t.get("addr:housenumber")])),
        "postal_code": t.get("addr:postcode", ""),
        "website": clean_url(t.get("contact:website") or t.get("website", "")),
        "contact_email": clean_email(t.get("contact:email") or t.get("email", "")),
        "phone": t.get("contact:phone") or t.get("phone", ""),
        "categories": classify(t),
    }
    for key in [
        "name",
        "region",
        "city",
        "address",
        "postal_code",
        "website",
        "contact_email",
        "phone",
    ]:
        data[key] = data[key][: Store._meta.get_field(key).max_length]
    data["latitude"], data["longitude"] = coordinates(e.get("center") or e)
    return data


def discover(country, region_id, city_id, categories):
    if not categories or set(categories) - set(CATEGORIES):
        raise SearchError("Selecione categorias válidas.")
    rs = {r["id"]: r["name"] for r in regions(country)}
    if region_id not in rs:
        raise SearchError("Área inválida.")
    city = ""
    if city_id:
        cs = {c["id"]: c["name"] for c in cities(country, region_id)}
        if city_id not in cs:
            raise SearchError("Cidade inválida para esta área.")
        city = cs[city_id]
    area = 3600000000 + (city_id or region_id)
    selectors = "".join(f"nwr(area.a){s};" for category in categories for s in SELECTORS[category])
    elements = query(f"[out:json][timeout:90];area({area})->.a;({selectors});out center;")
    return import_results(elements, country, rs[region_id], city, area, categories)


@transaction.atomic
def import_results(elements, country, region, city, area, categories):
    run = SearchRun.objects.create(
        country=country,
        region=region,
        city=city,
        area_id=area,
        categories=categories,
        count=len(elements),
    )
    for e in elements:
        if e.get("type") not in ["node", "way", "relation"]:
            continue
        external_id = f"{e['type']}/{e['id']}"
        data = parse(e, country, region, city)
        saved = Store.objects.filter(source="osm", external_id=external_id).first()
        if saved and saved.latitude is None and data["latitude"] is not None:
            # Enrich only missing position; preserve approved contacts and status.
            saved.latitude, saved.longitude = data["latitude"], data["longitude"]
            saved.save(update_fields=["latitude", "longitude"])
        candidate, created = Candidate.objects.get_or_create(
            source="osm",
            external_id=external_id,
            defaults={"data": data, "state": "accepted" if saved else "pending", "store": saved},
        )
        if not created and candidate.state == "pending":
            candidate.data = data
            candidate.save(update_fields=["data", "updated_at"])
        candidate.searches.add(run)
    return run


def discover_nearby(country, latitude, longitude, radius, categories):
    try:
        latitude, longitude, radius = validate_origin(latitude, longitude, radius)
    except ValueError as exc:
        raise SearchError(str(exc)) from exc
    if country not in Store.Country.values or not categories or set(categories) - set(CATEGORIES):
        raise SearchError("Selecione um país e categorias válidos.")
    selectors = "".join(
        f"nwr(area.c)(around:{radius * 1000:.0f},{latitude:.7f},{longitude:.7f}){s};"
        for category in categories
        for s in SELECTORS[category]
    )
    text = f'[out:json][timeout:90];area["ISO3166-1"="{country}"]["admin_level"="2"]->.c;({selectors});out center;'
    elements = query(text)
    # Overpass can match the edge of a large way outside its representative centre.
    filtered = []
    for e in elements:
        lat, lon = coordinates(e.get("center") or e)
        if lat is not None and distance_km(latitude, longitude, lat, lon) <= radius:
            filtered.append(e)
    # Origin is deliberately not persisted in SearchRun or any user profile.
    return import_results(filtered, country, "Busca por proximidade", "", 0, categories)
