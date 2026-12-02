"""Geoapify discovery and administrative boundaries; credentials stay on the server."""

import hashlib
import json
import time
import unicodedata

import requests
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.views.decorators.debug import sensitive_variables

from crm.models import Candidate, SearchRun, Store
from crm.services.geo import coordinates, distance_km, validate_origin
from crm.services.osm import CATEGORIES, OTHER, RELIGIOUS, SearchError, clean_email, clean_url

__all__ = ["CATEGORIES", "OTHER", "RELIGIOUS", "SearchError"]
BASE = "https://api.geoapify.com/"
LANG = {"PT": "pt", "ES": "es", "IT": "it", "FR": "fr"}
CATEGORY_MAP = {
    "religion": "commercial",
    "religious_books": "commercial.books",
    "religious_gifts": "commercial.gift_and_souvenir",
    "toys": "commercial.toy_and_game",
    "gifts": "commercial.gift_and_souvenir",
    "baby": "commercial.baby_goods",
}
RELIGIOUS_NOTICE = (
    "As categorias religiosas usam indícios no nome e nos dados disponíveis da loja. "
    "A Geoapify não oferece uma categoria específica de comércio religioso; "
    "pode haver lojas não identificadas. Igrejas não são incluídas como lojas."
)


def country_valid(country):
    if country not in Store.Country.values:
        raise SearchError("País inválido.")


@sensitive_variables("key", "params", "response")
def query(path, params, ttl=3600):
    key = settings.GEOAPIFY_API_KEY.strip()
    if not key:
        raise SearchError("Configure GEOAPIFY_API_KEY no arquivo .env e reinicie o programa.")
    digest = hashlib.sha256((key + path + json.dumps(params, sort_keys=True)).encode()).hexdigest()
    cache_key = "geoapify:v1:" + digest
    if ttl:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
    try:
        response = requests.get(BASE + path, params={**params, "apiKey": key}, timeout=(10, 30))
        errors = {
            401: "Chave Geoapify inválida. Confira GEOAPIFY_API_KEY no .env.",
            403: "Geoapify recusou o acesso. Confira as permissões e restrições da chave.",
            429: "Limite da Geoapify atingido. Aguarde a renovação da cota antes de tentar novamente.",
        }
        if response.status_code in errors:
            raise SearchError(errors[response.status_code])
        response.raise_for_status()
        data = response.json()
        features = data.get("features") if isinstance(data, dict) else None
        if not isinstance(features, list) or any(
            not isinstance(f, dict) or not isinstance(f.get("properties"), dict) for f in features
        ):
            raise SearchError("Resposta inválida da Geoapify. Tente novamente mais tarde.")
    except requests.Timeout:
        raise SearchError(
            "A Geoapify demorou para responder. Tente uma área menor ou tente novamente."
        ) from None
    except (requests.RequestException, ValueError):
        # Never expose a requests exception: its URL can contain the API key.
        raise SearchError(
            "Não foi possível consultar a Geoapify. Verifique a conexão e tente novamente."
        ) from None
    if ttl:
        cache.set(cache_key, features, ttl)
    return features


def raw_of(properties):
    return (properties.get("datasource") or {}).get("raw") or {}


def boundary_item(feature):
    p = feature["properties"]
    return {
        "id": p.get("place_id", ""),
        "name": p.get("name") or p.get("city") or p.get("county") or p.get("state") or "Sem nome",
        "geometry": feature.get("geometry"),
    }


def country_boundary(country):
    country_valid(country)
    features = query(
        "v1/geocode/search",
        {
            "text": Store.Country(country).label,
            "type": "country",
            "filter": "countrycode:" + country.lower(),
            "limit": 1,
            "lang": LANG[country],
        },
        604800,
    )
    if not features or not features[0]["properties"].get("place_id"):
        raise SearchError("Não foi possível localizar os limites deste país na Geoapify.")
    place_id = features[0]["properties"]["place_id"]
    boundaries = query(
        "v1/boundaries/part-of",
        {
            "id": place_id,
            "boundaries": "administrative",
            "geometry": "geometry_1000",
            "lang": LANG[country],
        },
        604800,
    )
    for f in boundaries:
        p = f["properties"]
        if (
            str(raw_of(p).get("admin_level")) == "2"
            and p.get("country_code", country).upper() == country
        ):
            return boundary_item(f)
    raise SearchError("O contorno do país não está disponível na Geoapify.")


def countries():
    return [
        {**country_boundary(code), "id": code, "name": label}
        for code, label in Store.Country.choices
    ]


def subdivisions(parent_id, country, levels):
    # Administrative depths differ between countries. Inspect real admin_level tags,
    # rather than assuming that the provider's sublevel is an OSM admin_level.
    result = {}
    for depth in (1, 2, 3):
        features = query(
            "v1/boundaries/consists-of",
            {
                "id": parent_id,
                "boundary": "administrative",
                "sublevel": depth,
                "geometry": "geometry_1000",
                "lang": LANG[country],
            },
            604800,
        )
        for f in features:
            p = f["properties"]
            if str(raw_of(p).get("admin_level")) in levels and p.get("place_id"):
                item = boundary_item(f)
                result[item["id"]] = item
        shallower = any(
            str(raw_of(f["properties"]).get("admin_level", "")).isdigit()
            and int(raw_of(f["properties"])["admin_level"]) < max(map(int, levels))
            for f in features
        )
        if result and not shallower:
            break
        if not features:
            break
    return sorted(result.values(), key=lambda r: r["name"].casefold())


def regions(country):
    return subdivisions(
        country_boundary(country)["id"], country, {"4", "6"} if country == "PT" else {"6"}
    )


def cities(country, region_id):
    country_valid(country)
    if region_id not in {r["id"] for r in regions(country)}:
        raise SearchError("Área não pertence ao país selecionado.")
    return subdivisions(region_id, country, {"7"} if country == "PT" else {"8"})


def selected_area(country, region_id, city_id=""):
    regions_by_id = {r["id"]: r for r in regions(country)}
    if region_id not in regions_by_id:
        raise SearchError("Selecione uma província, distrito ou departamento válido.")
    region = regions_by_id[region_id]
    city = None
    if city_id:
        city = next((c for c in cities(country, region_id) if c["id"] == city_id), None)
        if city is None:
            raise SearchError("Cidade inválida para esta área.")
    return region, city


def classify(p):
    raw = raw_of(p)
    cats = p.get("categories") or []
    shop = raw.get("shop", "")
    text = " ".join(str(x) for x in [p.get("name", ""), raw.get("name", ""), raw.get("books", "")])
    text = "".join(
        c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)
    )
    religious = bool(raw.get("religion")) or any(
        x in text
        for x in (
            "religio",
            "santuari",
            "sanctuair",
            "sanctuar",
            "catholi",
            "catoli",
            "cattoli",
            "christian",
            "cristian",
            "liturg",
            "sacre",
            "sacri",
            "sacra",
            "devocion",
            "devocao",
        )
    )
    retail = bool(shop and shop not in ("no", "vacant", "closed")) or any(
        c == "commercial" or c.startswith("commercial.") for c in cats
    )
    if not retail:
        return []
    found = []
    if shop == "religion" or religious:
        found.append("religion")
    if (shop == "books" or "commercial.books" in cats) and religious:
        found.append("religious_books")
    if shop == "toys" or "commercial.toy_and_game" in cats:
        found.append("toys")
    if shop in ("gift", "souvenir") or "commercial.gift_and_souvenir" in cats:
        found.append("gifts")
        if religious:
            found.append("religious_gifts")
    if shop == "baby_goods" or "commercial.baby_goods" in cats:
        found.append("baby")
    return found


def identity(p):
    raw = raw_of(p)
    kind = {
        "n": "node",
        "w": "way",
        "r": "relation",
        "node": "node",
        "way": "way",
        "relation": "relation",
    }.get(raw.get("osm_type"))
    osm_id = str(raw.get("osm_id", ""))
    if kind and osm_id.isdigit():
        # Same underlying OSM object retains its accepted/discarded state on upgrade.
        return "osm", f"{kind}/{osm_id}"
    if p.get("place_id"):
        return "geoapify", hashlib.sha256(p["place_id"].encode()).hexdigest()
    raise SearchError(
        "A Geoapify retornou uma loja sem identificador. Nenhum resultado foi importado."
    )


def parse(feature, country, region, city):
    p = feature["properties"]
    raw = raw_of(p)
    contact = p.get("contact") or {}
    data = {
        "name": p.get("name") or raw.get("name") or raw.get("brand") or "Loja sem nome na fonte",
        "country": country,
        "region": region,
        "city": p.get("city") or p.get("town") or p.get("village") or raw.get("addr:city") or city,
        "address": raw.get("addr:full")
        or " ".join(
            filter(
                None,
                [
                    p.get("street") or raw.get("addr:street"),
                    p.get("housenumber") or raw.get("addr:housenumber"),
                ],
            )
        ),
        "postal_code": p.get("postcode") or raw.get("addr:postcode", ""),
        "website": clean_url(
            str(
                contact.get("website")
                or p.get("website")
                or raw.get("contact:website")
                or raw.get("website")
                or ""
            )
        ),
        "contact_email": clean_email(
            str(
                contact.get("email")
                or p.get("email")
                or raw.get("contact:email")
                or raw.get("email")
                or ""
            )
        ),
        "phone": contact.get("phone")
        or p.get("phone")
        or raw.get("contact:phone")
        or raw.get("phone")
        or "",
        "categories": classify(p),
        "geoapify_place_id": p.get("place_id", ""),
    }
    for k in (
        "name",
        "region",
        "city",
        "address",
        "postal_code",
        "website",
        "contact_email",
        "phone",
    ):
        data[k] = str(data[k])[: Store._meta.get_field(k).max_length]
    data["latitude"], data["longitude"] = coordinates(p)
    if data["latitude"] is None and (feature.get("geometry") or {}).get("type") == "Point":
        coords = feature["geometry"].get("coordinates", [])
        if len(coords) >= 2:
            data["latitude"], data["longitude"] = coordinates({"lon": coords[0], "lat": coords[1]})
    return data


def search_places(country, categories, spatial_filter, bias=None, nearby=False):
    country_valid(country)
    if not categories or set(categories) - set(CATEGORIES):
        raise SearchError("Selecione categorias válidas.")
    api_categories = set(CATEGORY_MAP[c] for c in categories)
    if "commercial" in api_categories:
        api_categories = {"commercial"}
    params = {
        "categories": ",".join(sorted(api_categories)),
        "filter": spatial_filter,
        "lang": LANG[country],
        "limit": 100,
    }
    if bias:
        params["bias"] = bias
    found = {}
    warnings = (
        [RELIGIOUS_NOTICE]
        if set(categories) & {"religion", "religious_books", "religious_gifts"}
        else []
    )
    started = time.monotonic()
    cap = settings.GEOAPIFY_MAX_PAGES
    for page in range(cap):
        features = query("v2/places", {**params, "offset": page * 100}, ttl=0 if nearby else 3600)
        for f in features:
            p = f["properties"]
            if p.get("country_code", "").upper() != country or not set(classify(p)) & set(
                categories
            ):
                continue
            found[identity(p)] = f
        if len(features) < 100:
            break
        if page == cap - 1 or time.monotonic() - started > 90:
            warnings.append(
                "Busca parcial: limite de páginas ou tempo atingido. Refine por município ou reduza o raio; podem existir outras lojas na área."
            )
            break
    return list(found.values()), " ".join(warnings)


@transaction.atomic
def import_results(features, country, region, city, area_ref, categories, warning=""):
    run = SearchRun.objects.create(
        country=country,
        region=region,
        city=city,
        area_id=0,
        area_ref=area_ref,
        provider="geoapify",
        categories=categories,
        count=len(features),
        warning=warning,
    )
    for feature in features:
        source, external_id = identity(feature["properties"])
        data = parse(feature, country, region, city)
        saved = Store.objects.filter(source=source, external_id=external_id).first()
        if saved and saved.latitude is None and data["latitude"] is not None:
            saved.latitude, saved.longitude = data["latitude"], data["longitude"]
            saved.save(update_fields=["latitude", "longitude"])
        candidate, created = Candidate.objects.get_or_create(
            source=source,
            external_id=external_id,
            defaults={"data": data, "state": "accepted" if saved else "pending", "store": saved},
        )
        if not created and candidate.state == "pending":
            candidate.data = data
            candidate.save(update_fields=["data", "updated_at"])
        candidate.searches.add(run)
    return run


def discover(country, region_id, city_id, categories):
    region, city = selected_area(country, region_id, city_id)
    area = city or region
    features, warning = search_places(country, categories, "place:" + area["id"])
    return import_results(
        features,
        country,
        region["name"],
        city["name"] if city else "",
        area["id"],
        categories,
        warning,
    )


def discover_nearby(country, latitude, longitude, radius, categories):
    try:
        lat, lon, radius = validate_origin(latitude, longitude, radius)
    except ValueError as exc:
        raise SearchError(str(exc)) from None
    features, warning = search_places(
        country,
        categories,
        f"circle:{lon:.7f},{lat:.7f},{radius * 1000:.0f}",
        f"proximity:{lon:.7f},{lat:.7f}",
        nearby=True,
    )
    filtered = []
    for f in features:
        p = parse(f, country, "", "")
        if (
            p["latitude"] is not None
            and distance_km(lat, lon, p["latitude"], p["longitude"]) <= radius
        ):
            filtered.append(f)
    return import_results(filtered, country, "Busca por proximidade", "", "", categories, warning)
