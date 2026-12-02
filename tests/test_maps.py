import io
import math
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client

from crm.models import Candidate, SearchRun, Store
from crm.services import geo, geoapify, osm
from crm.services.review import approve

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    c = Client()
    c.force_login(User.objects.create_user("maptester", is_staff=True))
    return c


def data(**overrides):
    return {
        "name": "Loja Teste",
        "country": "IT",
        "city": "Roma",
        "categories": ["religion"],
        **overrides,
    }


def params(**overrides):
    return {
        "latitude": 41.9,
        "longitude": 12.5,
        "radius": 10,
        "country": "IT",
        "categories": ["religion"],
        "mode": "saved",
        **overrides,
    }


@pytest.mark.parametrize(
    "lat,lon,radius",
    [
        ("nan", 0, 10),
        (0, "inf", 10),
        (91, 0, 10),
        (0, 181, 10),
        (0, 0, "nan"),
        (0, 0, 0),
        (0, 0, 101),
        ("", 0, 10),
    ],
)
def test_invalid_origins(lat, lon, radius):
    with pytest.raises(ValueError):
        geo.validate_origin(lat, lon, radius)


def test_distance_known_values_and_identical_points():
    assert geo.distance_km(0, 0, 0, 0) == 0
    assert math.isclose(geo.distance_km(0, 0, 0, 1), 111.195, abs_tol=0.01)
    assert math.isclose(geo.distance_km(0, 179.9, 0, -179.9), 22.239, abs_tol=0.01)


@pytest.mark.parametrize(
    "element",
    [
        {"type": "node", "lat": 41.9, "lon": 12.5, "tags": {}},
        {"type": "way", "center": {"lat": 41.9, "lon": 12.5}, "tags": {}},
        {"type": "relation", "center": {"lat": 41.9, "lon": 12.5}, "tags": {}},
    ],
)
def test_parse_position_and_approval_preserve_coordinates(element):
    parsed = osm.parse(element, "IT", "Roma", "Roma")
    assert parsed["latitude"] == 41.9 and parsed["longitude"] == 12.5
    candidate = Candidate.objects.create(external_id="node/40", data=parsed)
    form_data = {
        key: value for key, value in parsed.items() if key not in ["latitude", "longitude"]
    }
    store = approve(candidate.pk, form_data)
    assert store.latitude == 41.9 and store.longitude == 12.5


def test_saved_nearby_sort_filters_and_missing(client):
    near = Store.objects.create(
        **data(name="Perto", latitude=41.901, longitude=12.5, contact_email="a@example.org")
    )
    Store.objects.create(**data(name="Mais longe", latitude=41.92, longitude=12.5))
    Store.objects.create(**data(name="Fora do raio", latitude=45, longitude=12.5))
    Store.objects.create(
        **data(name="Outra categoria", categories=["baby"], latitude=41.9, longitude=12.5)
    )
    Store.objects.create(**data(name="Sem coordenadas"))
    response = client.post("/map/results/", params())
    assert response.status_code == 200
    result = response.json()
    assert [p["name"] for p in result["items"]] == ["Perto", "Mais longe"]
    assert result["missing_coordinates"] == 1
    assert result["items"][0]["url"] == f"/stores/{near.pk}/"
    assert response["Cache-Control"] == "no-store"
    assert len(client.post("/map/results/", params(email="1")).json()["items"]) == 1
    assert SearchRun.objects.count() == 0


def test_new_nearby_uses_area_and_radius_preserves_discarded(client):
    Candidate.objects.create(
        external_id="node/2", data=data(latitude=41.9, longitude=12.5), state="discarded"
    )
    elements = [
        {
            "type": "node",
            "id": i,
            "lat": 41.9 if i < 3 else 50,
            "lon": 12.5,
            "tags": {"name": f"Loja {i}", "shop": "religion"},
        }
        for i in [1, 2, 3]
    ]
    features = [
        {
            "type": "Feature",
            "properties": {
                "name": e["tags"]["name"],
                "country_code": "it",
                "lat": e["lat"],
                "lon": e["lon"],
                "categories": ["commercial"],
                "datasource": {"raw": {"shop": "religion", "osm_type": "n", "osm_id": e["id"]}},
            },
        }
        for e in elements
    ]
    with patch.object(geoapify, "query", return_value=features) as query:
        response = client.post("/map/results/", params(mode="new"))
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert query.call_args.args[1]["filter"] == "circle:12.5000000,41.9000000,10000"
    assert query.call_args.kwargs["ttl"] == 0
    assert Candidate.objects.get(external_id="node/2").state == "discarded"
    assert not Candidate.objects.filter(external_id="node/3").exists()
    assert SearchRun.objects.get().area_id == 0
    assert SearchRun.objects.get().region == "Busca por proximidade"


def test_backfill_exact_ids_preserves_edited_data():
    store = Store.objects.create(
        **data(name="Nome editado", source="osm", external_id="way/123", status="positive")
    )
    c = Candidate.objects.create(
        external_id="way/123", data=data(name="Original"), state="accepted", store=store
    )
    with patch(
        "crm.management.commands.refresh_coordinates.query",
        return_value=[{"properties": {"lat": 41.9, "lon": 12.5}}],
    ) as query:
        call_command("refresh_coordinates", stdout=io.StringIO())
    store.refresh_from_db()
    c.refresh_from_db()
    assert store.latitude == 41.9 and c.data["longitude"] == 12.5
    assert store.name == "Nome editado" and store.status == "positive"
    assert query.call_args.args[1]["osm_id"] == "123"
    assert query.call_args.args[1]["osm_type"] == "w"
    assert c.state == "accepted"


def test_maps_require_auth_and_post_and_csrf(client):
    assert client.get("/map/").status_code == 200
    assert client.get("/map/results/").status_code == 405
    assert client.post("/map/results/", params(latitude="bad")).status_code == 400
    secure = Client(enforce_csrf_checks=True)
    secure.force_login(User.objects.get(username="maptester"))
    assert secure.post("/map/results/", params()).status_code == 403
    client.logout()
    assert client.get("/map/").status_code == 302


def test_map_data_safe_json_and_page_scope(client):
    Store.objects.create(**data(name="<script>alert(1)</script>", latitude=41.9, longitude=12.5))
    response = client.get("/stores/")
    assert response.status_code == 200
    assert len(response.context["map_points"]) == 1
    assert b"\\u003Cscript\\u003E" in response.content
    assert b"<script>alert(1)</script>" not in response.content


@pytest.mark.django_db(transaction=True)
def test_upgrade_preserves_existing_stores():
    executor = MigrationExecutor(connection)
    executor.migrate([("crm", "0001_initial")])
    old = executor.loader.project_state([("crm", "0001_initial")]).apps.get_model("crm", "Store")
    record = old.objects.create(
        name="Loja antiga",
        country="IT",
        city="Roma",
        contact_email="old@example.org",
        status="positive",
    )
    executor = MigrationExecutor(connection)
    executor.migrate([("crm", "0002_store_latitude_store_longitude")])
    saved = Store.objects.get(pk=record.pk)
    assert saved.contact_email == "old@example.org" and saved.status == "positive"
    assert saved.latitude is None and saved.longitude is None
    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())
