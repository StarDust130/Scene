from unittest.mock import Mock

import pytest

from scene_api import providers as p


def test_movie_fields():
    data = {
        "Title": "Interstellar",
        "imdbID": "tt0816692",
        "Type": "movie",
        "Response": "True",
        "Plot": "N/A",
        "Runtime": "169 min",
        "Poster": "https://evil.example/a.jpg",
        "Ratings": [{"Source": "Rotten Tomatoes", "Value": "73%"}],
    }
    result = p.normalize(data)
    assert result["runtime"] == 169 and result["tomatoes"] == "73%"
    assert "plot" not in result and "poster" not in result
    assert "poster" in p.normalize(
        {**data, "Poster": "https://m.media-amazon.com/images/M/A_CR0,0,380,562_.jpg"}
    )
    assert p.normalize({**data, "Poster": "https://m.media-amazon.com/images/M/A.jpg"})[
        "poster"
    ].endswith("A.jpg")


@pytest.mark.parametrize(
    "answer",
    [
        b"not json",
        b"{}",
        b'{"Response":"False","Error":"Invalid API key!"}',
        b'{"Response":"False","Error":"Request limit reached!"}',
        b'{"Response":"False","Error":"Movie not found!"}',
        TimeoutError(),
    ],
)
def test_errors(answer: bytes | Exception, monkeypatch: pytest.MonkeyPatch):
    fetch = Mock(side_effect=answer if isinstance(answer, Exception) else None, return_value=answer)
    monkeypatch.setattr(p, "download", fetch)
    with pytest.raises(p.ProviderError) as error:
        p.lookup("Interstellar", "redacted-test-value")
    assert "redacted-test-value" not in str(error.value)
    assert fetch.call_count == 1


def test_cinema_parse():
    features = [
        {
            "type": kind,
            "id": 123,
            "center": {"lat": 12.978, "lon": 77.59},
            "tags": {"name": "Theatre", "amenity": "cinema"},
        }
        for kind in ["way", "relation"]
    ]
    features.append(
        {
            "type": "node",
            "id": 124,
            "lat": 12.99,
            "lon": 77.6,
            "tags": {"name": "Hall", "amenity": "cinema"},
        }
    )
    parsed = p.cinemas("Bengaluru", features + features)
    assert len(parsed) == 2 and parsed[0]["source"] == "OpenStreetMap"
    with pytest.raises(ValueError):
        p.cinemas("Elsewhere", [])


def test_activation_example_url_only_supplies_key(monkeypatch):
    from scene_api import providers

    calls = []

    def read(url):
        calls.append(url)
        return {"Type": "movie", "Response": "True", "Title": "Example", "imdbID": "tt21357150"}

    monkeypatch.setattr(providers, "read", read)
    providers.lookup("tt21357150", "http://www.omdbapi.com/?i=tt3896198&apikey=example")
    assert calls == ["https://www.omdbapi.com/?apikey=example&i=tt21357150&type=movie&plot=full"]


def test_indian_release_overrides_global_date_and_unconfirmed_runtime():
    from scene_api.catalogue import localize

    details = localize({"id": "tt21357150", "released": "18 Dec 2026", "runtime": 165})
    assert details["india"] == "2026-12-17"
    assert "runtime" not in details and "released" not in details
    assert details["writer"] == "Stephen McFeely, Michael Waldron"
    assert localize({"id": "tt37524290"})["runtime"] == 170


def test_curated_poster_wins_over_omdb_refresh():
    from scene_api.catalogue import localize

    stored = localize({"id": "tt38840418", "poster": "https://example.com/portrait.jpg"})
    refreshed = localize({"id": "tt38840418", "poster": "https://example.com/still.jpg"})
    assert stored["poster"] == refreshed["poster"]
    assert stored["poster_source"].startswith("https://")
    assert "Mohammed Zeeshan Ayyub" in refreshed["actors"]
