"""Bounded provider operations. Never propagate provider bodies or request URLs."""

import json
import re
from typing import Any
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

CENTRES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.076, 72.8777),
    "Delhi": (28.6315, 77.2167),
}


class ProviderError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def download(url: str) -> bytes:
    req = Request(url, headers={"User-Agent": "SceneAssessment/1.0 (noncommercial cinema demo)"})
    with build_opener(NoRedirect).open(req, timeout=12) as response:
        data = response.read(1_000_001)
        if len(data) > 1_000_000:
            raise ProviderError("Response too large")
        return data


def read(url: str) -> dict[str, Any]:
    try:
        data = json.loads(download(url))
        if isinstance(data, dict):
            return data
    except HTTPError as e:
        raise ProviderError(f"Provider HTTP {e.code}") from None
    except (OSError, ValueError):
        raise ProviderError("Network, timeout or invalid provider JSON") from None
    raise ProviderError("Invalid response")


def normalize(data: dict[str, Any]) -> dict[str, Any]:
    if data.get("Response") != "True":
        message = str(data.get("Error", "")).lower()
        for word, reason in [
            ("limit", "Quota exhausted"),
            ("key", "Invalid credentials"),
            ("not found", "Movie not found"),
        ]:
            if word in message:
                raise ProviderError(reason)
        raise ProviderError("Movie lookup failed")
    fields = {
        "imdbID": "id",
        "Released": "released",
        "Rated": "certificate",
        "imdbRating": "rating",
        "imdbVotes": "votes",
        "Metascore": "metascore",
        "BoxOffice": "box_office",
    }
    for label in "Title Year Genre Plot Director Writer Actors Language Country Awards".split():
        fields[label] = label.lower()
    result: dict[str, Any] = {
        key: value.strip()
        for field, key in fields.items()
        if isinstance(value := data.get(field), str) and value.strip() not in ("", "N/A")
    }
    if (
        data.get("Type") != "movie"
        or not re.fullmatch(r"tt\d{7,10}", result.get("id", ""))
        or not result.get("title")
        or len(result["title"]) > 160
    ):
        raise ProviderError("Invalid movie metadata")
    if match := re.fullmatch(r"(\d{1,3}) min", str(data.get("Runtime"))):
        result["runtime"] = int(match[1])
    poster = str(data.get("Poster"))
    if (
        re.fullmatch(
            r"https://(?:m\.media-amazon\.com|ia\.media-imdb\.com)/images/[a-zA-Z0-9/@.,_%+-]+",
            poster,
        )
        and len(poster) <= 2048
    ):
        result["poster"] = poster
    ratings = data.get("Ratings")
    if isinstance(ratings, list):
        for score in ratings:
            if (
                isinstance(score, dict)
                and score.get("Source") == "Rotten Tomatoes"
                and re.fullmatch(r"\d{1,3}%", str(score.get("Value")))
            ):
                result["tomatoes"] = score["Value"]
    return result


def lookup(query: str, key: str) -> dict[str, Any]:
    if key.startswith(("http://", "https://")):
        parts = urlsplit(key)
        key = (
            parse_qs(parts.query).get("apikey", [""])[0]
            if parts.hostname in ("www.omdbapi.com", "omdbapi.com")
            else ""
        )
    if not key:
        raise ProviderError("OMDb is not configured")
    field = "i" if re.fullmatch(r"tt\d{7,10}", query) else "t"
    params = urlencode({"apikey": key, field: query, "type": "movie", "plot": "full"})
    result = normalize(read("https://www.omdbapi.com/?" + params))
    if field == "i" and result["id"] != query:
        raise ProviderError("Movie identifier mismatch")
    return result


def cinemas(city: str, elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if city not in CENTRES:
        raise ValueError("Unsupported city")
    lat, lon = CENTRES[city]
    result: dict[str, dict[str, Any]] = {}
    seen = set()
    for el in elements:
        if not isinstance(el, dict):
            continue
        tags = el.get("tags")
        point = el.get("center", el)
        if (
            not isinstance(tags, dict)
            or not isinstance(point, dict)
            or tags.get("amenity") != "cinema"
        ):
            continue
        name = tags.get("name:en") or tags.get("name")
        if not isinstance(name, str) or not name.strip() or len(name) > 160:
            continue
        if el.get("type") not in ("way", "node", "relation") or type(el.get("id")) is not int:
            continue
        try:
            y, x = float(point["lat"]), float(point["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (abs(lat - y) < 0.14 and abs(lon - x) < 0.14):
            continue
        fingerprint = (name.strip().casefold(), round(y, 3), round(x, 3))
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        key = f"osm:{el['type']}:{el['id']}"
        result[key] = dict(
            id=key,
            name=name.strip(),
            lat=y,
            lon=x,
            city=city,
            source="OpenStreetMap",
            brand=tags.get("brand") or tags.get("operator"),
            address=", ".join(
                str(tags["addr:" + k])
                for k in ("housenumber", "street", "suburb", "postcode")
                if tags.get("addr:" + k)
            )
            or None,
        )
    return list(result.values())
