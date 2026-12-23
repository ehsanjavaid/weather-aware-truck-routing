"""Place search (Photon, OpenStreetMap data). It allows search-as-you-type; the public Nominatim server does not."""
from django.core.cache import cache

from .http import ServiceError, get_json

URL = "https://photon.komoot.io/api/"
NORTH_AMERICA = "-168,14,-52,72"


def search(query: str) -> list[dict]:
    key = "places:" + query.casefold().encode().hex()[:200]
    if (found := cache.get(key)) is not None:
        return found
    status, body = get_json(URL, {"q": query, "limit": 6, "lang": "en", "bbox": NORTH_AMERICA}, "place search", timeout=10)
    if status != 200:
        raise ServiceError("Place search failed. Try again in a minute.")

    places = {}
    for feature in body.get("features", []):
        info, (lon, lat) = feature["properties"], feature["geometry"]["coordinates"]
        street = " ".join(filter(None, (info.get("housenumber"), info.get("street"))))
        parts = [info.get("name") or street, street, info.get("city") or info.get("county"), info.get("state"), info.get("countrycode")]
        label = ", ".join(dict.fromkeys(p for p in parts if p))
        places.setdefault(label, {"label": label, "lat": lat, "lon": lon})
    found = list(places.values())
    cache.set(key, found, 24 * 3600)
    return found
