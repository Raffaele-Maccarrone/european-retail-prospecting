"""Geographic validation and great-circle distances; no tracking or geocoding."""

import math

from django.urls import reverse


def coordinates(data):
    try:
        lat = float(data.get("latitude", data.get("lat")))
        lon = float(data.get("longitude", data.get("lon")))
        if (
            not math.isfinite(lat)
            or not math.isfinite(lon)
            or not (-90 <= lat <= 90 and -180 <= lon <= 180)
        ):
            return None, None
        return lat, lon
    except (TypeError, ValueError):
        return None, None


def validate_origin(lat, lon, radius):
    lat, lon = coordinates({"lat": lat, "lon": lon})
    if lat is None:
        raise ValueError("Select a valid point on the map or use your location.")
    try:
        radius = float(radius)
    except (ValueError, TypeError):
        raise ValueError("Enter a radius between 1 and 100 km.")
    if not math.isfinite(radius) or not 1 <= radius <= 100:
        raise ValueError("Enter a radius between 1 and 100 km.")
    return lat, lon, radius


def distance_km(lat1, lon1, lat2, lon2):
    a, b, c, d = map(math.radians, [lat1, lon1, lat2, lon2])
    hav = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(min(1, max(0, hav))))


def map_item(item, candidate=False):
    data = (
        item.data
        if candidate
        else {
            key: getattr(item, key)
            for key in [
                "name",
                "country",
                "city",
                "address",
                "contact_email",
                "latitude",
                "longitude",
            ]
        }
    )
    lat, lon = coordinates(data)
    if lat is None:
        return None
    url = (
        reverse("review", args=[item.pk])
        if candidate and item.state == "pending"
        else (
            reverse("store_detail", args=[item.store_id])
            if candidate and item.store_id
            else (reverse("store_detail", args=[item.pk]) if not candidate else "")
        )
    )
    return {
        "id": item.pk,
        "name": data.get("name", ""),
        "city": data.get("city", ""),
        "address": data.get("address", ""),
        "country": data.get("country", ""),
        "email": data.get("contact_email", ""),
        "lat": lat,
        "lon": lon,
        "url": url,
        "kind": "candidate" if candidate else "store",
    }


def map_items(items, candidate=False):
    return [point for item in items if (point := map_item(item, candidate)) is not None]
