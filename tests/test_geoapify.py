from unittest.mock import Mock, patch

import pytest
import requests
from django.contrib.auth.models import User
from django.core.cache import cache

from crm.models import Candidate, SearchRun, Store
from crm.services import geoapify as api
from crm.services.review import approve

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def configuration(settings):
    settings.GEOAPIFY_API_KEY = "test-secret"
    settings.GEOAPIFY_MAX_PAGES = 2
    cache.clear()


def feature(identifier=1, **props):
    return {
        "type": "Feature",
        "properties": {
            "place_id": f"place{identifier}",
            "name": "Giocattoli",
            "country_code": "it",
            "lat": 41.9,
            "lon": 12.5,
            "categories": ["commercial.toy_and_game"],
            "datasource": {"raw": {"osm_id": identifier, "osm_type": "n", "shop": "toys"}},
            **props,
        },
        "geometry": {"type": "Point", "coordinates": [12.5, 41.9]},
    }


def boundary(identifier, level, name="Area"):
    return {
        "type": "Feature",
        "properties": {
            "place_id": identifier,
            "name": name,
            "country_code": "it",
            "datasource": {"raw": {"admin_level": level}},
        },
        "geometry": {"type": "Polygon", "coordinates": [[[12, 41], [13, 41], [13, 42], [12, 41]]]},
    }


def test_api_cache_and_key_is_only_server_side():
    response = Mock(status_code=200)
    response.json.return_value = {"features": [feature()]}
    with patch.object(api.requests, "get", return_value=response) as get:
        assert api.query("v2/places", {"limit": 5}) == [feature()]
        assert api.query("v2/places", {"limit": 5}) == [feature()]
    assert get.call_count == 1
    assert get.call_args.kwargs["params"]["apiKey"] == "test-secret"


@pytest.mark.parametrize("code", [401, 403, 429])
def test_status_errors_are_actionable_and_do_not_leak_key(code):
    with patch.object(api.requests, "get", return_value=Mock(status_code=code)):
        with pytest.raises(api.SearchError) as exc:
            api.query("v2/places", {})
    assert "test-secret" not in str(exc.value)
    assert any(x in str(exc.value).lower() for x in ["key", "quota"])


def test_network_timeout_and_invalid_response(settings):
    with patch.object(api.requests, "get", side_effect=requests.Timeout("URL apiKey=secret")):
        with pytest.raises(api.SearchError, match="timed out") as exc:
            api.query("v2/places", {})
        assert exc.value.__cause__ is None
    response = Mock(status_code=200)
    response.json.return_value = {"features": [None]}
    with patch.object(api.requests, "get", return_value=response):
        with pytest.raises(api.SearchError, match="Invalid"):
            api.query("v2/places", {})
    settings.GEOAPIFY_API_KEY = ""
    with (
        patch.object(api.requests, "get") as get,
        pytest.raises(api.SearchError, match="Set GEOAPIFY"),
    ):
        api.query("v2/places", {})
    get.assert_not_called()


def test_religious_shop_not_church_or_generic_bookstore():
    assert (
        api.classify({"name": "Chiesa Cattolica", "categories": ["religion.place_of_worship"]})
        == []
    )
    assert api.classify({"name": "Libri", "categories": ["commercial.books"]}) == []
    assert "religious_books" in api.classify(
        {"name": "Libreria Cattolica", "categories": ["commercial.books"]}
    )
    assert "religious_gifts" in api.classify(
        {"name": "Souvenirs du sanctuaire", "categories": ["commercial.gift_and_souvenir"]}
    )
    assert api.classify(
        {"datasource": {"raw": {"shop": "religion"}}, "categories": ["commercial"]}
    ) == ["religion"]


def test_parse_contacts_safety_and_coordinates():
    f = feature(
        contact={"email": "bad;valid@example.org", "phone": "+39 1"}, website="javascript:alert(1)"
    )
    parsed = api.parse(f, "IT", "Roma", "")
    assert parsed["website"] == ""
    assert parsed["contact_email"] == "valid@example.org"
    assert parsed["city"] == ""
    assert parsed["latitude"] == 41.9
    c = Candidate.objects.create(source="osm", external_id="node/1", data=parsed)
    payload = {
        k: v for k, v in parsed.items() if k not in ("latitude", "longitude", "geoapify_place_id")
    }
    saved = approve(c.pk, payload)
    assert saved.latitude == 41.9


def test_upgrade_identity_and_discarded_and_approved_preserved():
    old = Candidate.objects.create(
        source="osm", external_id="node/1", state="discarded", data={"name": "Original"}
    )
    saved = Store.objects.create(
        name="Editado", country="IT", source="osm", external_id="node/2", status="positive"
    )
    run = api.import_results([feature(1), feature(2)], "IT", "Roma", "", "id", ["toys"])
    api.import_results([feature(1), feature(2)], "IT", "Roma", "", "id", ["toys"])
    old.refresh_from_db()
    saved.refresh_from_db()
    assert old.state == "discarded" and old.data == {"name": "Original"}
    assert Candidate.objects.count() == 2
    assert Candidate.objects.get(external_id="node/2").state == "accepted"
    assert saved.name == "Editado" and saved.status == "positive" and saved.latitude == 41.9
    assert run.provider == "geoapify" and run.area_ref == "id"


def test_long_provider_ids_fit_database_and_differ_by_source():
    a = api.identity({"place_id": "x" * 300})
    assert a[0] == "geoapify" and len(a[1]) == 64
    assert api.identity({"datasource": {"raw": {"osm_id": 1, "osm_type": "w"}}}) == ("osm", "way/1")


def test_pagination_country_filter_and_warning():
    with patch.object(
        api,
        "query",
        side_effect=[[feature(i) for i in range(100)], [feature(101, country_code="es")]],
    ) as query:
        result, warning = api.search_places("IT", ["toys"], "place:area")
    assert len(result) == 100 and warning == ""
    assert query.call_args.args[1]["offset"] == 100
    with patch.object(api, "query", return_value=[feature(i) for i in range(100)]):
        result, warning = api.search_places("IT", ["toys"], "place:area")
    assert len(result) == 100 and "Partial" in warning


def test_mid_search_error_imports_nothing():
    with (
        patch.object(api, "selected_area", return_value=({"id": "a", "name": "A"}, None)),
        patch.object(
            api, "query", side_effect=[[feature(i) for i in range(100)], api.SearchError("Quota")]
        ),
    ):
        with pytest.raises(api.SearchError):
            api.discover("IT", "a", "", ["toys"])
    assert not SearchRun.objects.exists() and not Candidate.objects.exists()


def test_boundaries_keep_exact_admin_levels_and_mixed_depths():
    with patch.object(
        api,
        "query",
        side_effect=[[boundary("a", 7), boundary("b", 8)], [boundary("c", 8), boundary("d", 9)]],
    ) as query:
        items = api.subdivisions("region", "IT", {"8"})
    assert {r["id"] for r in items} == {"b", "c"}
    assert query.call_args.args[1]["sublevel"] == 2
    assert all(r["geometry"]["type"] == "Polygon" for r in items)


def test_geographic_selection_is_validated():
    with (
        patch.object(api, "regions", return_value=[{"id": "region", "name": "R"}]),
        patch.object(api, "cities", return_value=[{"id": "city", "name": "C"}]),
    ):
        with pytest.raises(api.SearchError):
            api.selected_area("IT", "wrong", "city")
        with pytest.raises(api.SearchError):
            api.selected_area("IT", "region", "wrong")
        assert api.selected_area("IT", "region", "city")[1]["name"] == "C"


def test_routes_use_geoapify_string_ids_and_never_overpass(client):
    client.force_login(User.objects.create_user("geo", is_staff=True))
    with (
        patch.object(
            api, "regions", return_value=[{"id": "long-id", "name": "Area", "geometry": None}]
        ),
        patch("crm.services.osm.requests.post") as overpass,
    ):
        assert client.get("/areas/?country=IT").json()["items"][0]["id"] == "long-id"
        overpass.assert_not_called()
    with patch.object(api, "cities", return_value=[]) as cities:
        assert client.get("/areas/?country=IT&region=long-id").status_code == 200
        cities.assert_called_once_with("IT", "long-id")
    with patch.object(api, "countries", return_value=[]):
        assert client.get("/areas/countries/").status_code == 200
    assert b"test-secret" not in client.get("/").content
    assert b"area-map" in client.get("/").content
    client.logout()
    assert client.get("/areas/countries/").status_code == 302
