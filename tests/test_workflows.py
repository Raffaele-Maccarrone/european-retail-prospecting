import io
import uuid
from unittest.mock import Mock, patch

import pytest
from django.contrib.auth.models import User
from django.core import signing
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, transaction
from openpyxl import load_workbook

from crm.forms import ConfigForm, TemplateForm
from crm.models import Candidate, EmailLog, MessageTemplate, Store
from crm.services import duplicates, gmail, messaging, osm
from crm.services.review import ReviewError, approve

pytestmark = pytest.mark.django_db


@pytest.fixture
def client(client):
    user = User.objects.create_user("local", password="testpassword", is_staff=True)
    client.force_login(user)
    return client


@pytest.fixture
def data():
    return dict(
        name="Store Luz",
        country="IT",
        region="Crotone",
        city="Cotronei",
        address="Via Roma 10",
        postal_code="88836",
        website="https://example.org",
        contact_email="loja@example.org",
        phone="+39 123",
        categories=["religion"],
    )


@pytest.fixture
def store(data):
    return Store.objects.create(**data)


@pytest.fixture
def candidate(data):
    return Candidate.objects.create(external_id="node/1", data=data)


@pytest.mark.parametrize(
    "path", ["/", "/review/", "/discarded/", "/stores/", "/templates/", "/configuration/"]
)
def test_pages_render(client, path):
    call_command("seed_templates")
    assert client.get(path).status_code == 200


def test_authentication_required(client):
    client.logout()
    assert client.get("/stores/").status_code == 302
    assert client.get("/api/stores/").status_code == 403


def test_nonstaff_forbidden(client):
    u = User.objects.create_user("notstaff", password="password")
    client.force_login(u)
    assert client.get("/").status_code == 403


def test_original_constraint(data):
    Store.objects.create(**data, source="osm", external_id="node/1")
    with pytest.raises(IntegrityError), transaction.atomic():
        Store.objects.create(**data, source="osm", external_id="node/1")
    Store.objects.create(**data, source="osm", external_id="way/1")
    Store.objects.create(**data)
    Store.objects.create(**data)
    assert Store.objects.count() == 4


def test_duplicate_rules(data):
    b = {**data, "name": "  STORE   luz  ", "website": "https://www.example.org/"}
    assert set(duplicates.reasons(data, b)) == {"same name", "same website", "same email"}
    assert duplicates.reasons(data, {**b, "city": "Roma"}) == []
    assert duplicates.reasons(data, {**b, "country": "PT"}) == []
    assert duplicates.reasons({**data, "city": ""}, {**b, "city": ""}) == []


def test_review_requires_explicit_duplicate_confirmation(store, candidate, data):
    with pytest.raises(ReviewError):
        approve(candidate.pk, data)
    new = approve(candidate.pk, data, True)
    assert new.pk != store.pk
    assert new.status == "new"
    with pytest.raises(ReviewError):
        approve(candidate.pk, data, True)


def test_candidates_compare_each_other(candidate, data):
    other = Candidate.objects.create(external_id="way/5", data=data)
    found = duplicates.matches(data, exclude_candidate=candidate.pk)
    assert len(found) == 1 and str(other.pk) in found[0]["label"]


def test_discard_and_restore(client, candidate):
    client.post(f"/review/{candidate.pk}/action/", {"action": "discard"})
    candidate.refresh_from_db()
    assert candidate.state == "discarded"
    assert b"Store Luz" not in client.get("/review/").content
    assert b"Store Luz" in client.get("/discarded/").content
    client.post(f"/review/{candidate.pk}/action/", {"action": "restore"})
    candidate.refresh_from_db()
    assert candidate.state == "pending"


def test_repeated_search_does_not_restore_discarded_or_overwrite_saved(data):
    Candidate.objects.create(source="osm", external_id="node/1", data=data, state="discarded")
    saved = Store.objects.create(**data, source="osm", external_id="way/2")
    elements = [
        {"id": 1, "type": "node", "tags": {"name": "Updated", "shop": "religion"}},
        {"id": 2, "type": "way", "tags": {"name": "New name", "shop": "religion"}},
        {"id": 3, "type": "node", "tags": {"shop": "toys"}},
    ]
    with (
        patch.object(osm, "regions", return_value=[{"id": 10, "name": "Crotone"}]),
        patch.object(osm, "query", return_value=elements),
    ):
        osm.discover("IT", 10, 0, ["religion"])
        osm.discover("IT", 10, 0, ["religion"])
    assert Candidate.objects.count() == 3
    assert Candidate.objects.get(external_id="node/1").state == "discarded"
    assert Candidate.objects.get(external_id="way/2").state == "accepted"
    saved.refresh_from_db()
    assert saved.name == "Store Luz"


def test_missing_contacts_and_empty_city_remain_reviewable(data):
    parsed = osm.parse(
        {"tags": {"shop": "religion", "website": "javascript:alert(1)", "email": "invalid"}},
        "IT",
        "Crotone",
        "",
    )
    assert parsed["contact_email"] == parsed["website"] == parsed["city"] == ""
    c = Candidate.objects.create(external_id="node/9", data=parsed)
    s = approve(c.pk, parsed)
    assert s.city == "" and "E-mail" in s.missing


def test_geography_and_categories_validation():
    with (
        patch.object(osm, "regions", return_value=[{"id": 10, "name": "Crotone"}]),
        patch.object(osm, "cities", return_value=[{"id": 20, "name": "Cotronei"}]),
    ):
        with pytest.raises(osm.SearchError):
            osm.discover("IT", 99, 0, ["religion"])
        with pytest.raises(osm.SearchError):
            osm.discover("IT", 10, 99, ["religion"])
        with pytest.raises(osm.SearchError):
            osm.discover("IT", 10, 0, ["injected"])


def test_overpass_remark_no_partial_import():
    cache.clear()
    response = Mock()
    response.json.return_value = {"elements": [{"id": 1}], "remark": "timeout"}
    with patch.object(osm.requests, "post", return_value=response), pytest.raises(osm.SearchError):
        osm.query("test")
    assert not cache.get("osm-busy") and Candidate.objects.count() == 0


def test_overpass_cache():
    cache.clear()
    response = Mock()
    response.json.return_value = {"elements": []}
    with patch.object(osm.requests, "post", return_value=response) as post:
        assert osm.query("cache test") == []
        assert osm.query("cache test") == []
        assert post.call_count == 1


def test_filter_defaults_and_excel(client, store, data):
    Store.objects.create(**{**data, "name": "=1+1", "contact_email": "", "status": "negative"})
    assert client.get("/stores/").context["page"].paginator.count == 2
    assert client.get("/stores/?email=1").context["page"].paginator.count == 1
    response = client.get("/stores/export/?email=1&status=new")
    wb = load_workbook(io.BytesIO(b"".join(response.streaming_content)))
    assert wb["Stores"].max_row == 2 and wb["Stores"]["A2"].value == store.name
    response = client.get("/stores/export/")
    wb = load_workbook(io.BytesIO(b"".join(response.streaming_content)))
    cell = next(row[0] for row in wb["Stores"] if row[0].value == "=1+1")
    assert cell.data_type == "s"


def test_template_updates_do_not_change_history(store):
    call_command("seed_templates")
    template = MessageTemplate.objects.get(language="it", channel="email")
    before = messaging.generate(store, "it", "email")
    log = EmailLog.objects.create(
        store=store,
        recipient=store.contact_email,
        subject=before["subject"],
        body=before["body"],
        language="it",
        status="sent",
    )
    template.body = "Ciao {{store_name}}"
    template.save()
    assert messaging.generate(store, "it", "email")["body"] == "Ciao Store Luz"
    log.refresh_from_db()
    assert log.body == before["body"]
    call_command("seed_templates")
    template.refresh_from_db()
    assert template.body == "Ciao {{store_name}}"


def test_unknown_placeholders_rejected():
    assert not TemplateForm(data={"subject": "Test", "body": "{{unknown}}"}).is_valid()


def test_gmail_send_once_and_status(store):
    token = uuid.uuid4()
    with patch.object(gmail, "deliver", return_value="gmail-1") as send:
        a = gmail.send_once(store, token, store.contact_email, "Test", "Body", "it")
        b = gmail.send_once(store, token, store.contact_email, "Test", "Body", "it")
        assert a.pk == b.pk and send.call_count == 1 and a.status == "sent"
    store.refresh_from_db()
    assert store.status == "contacted"


@pytest.mark.parametrize("status", ["positive", "negative", "contacted"])
def test_sending_does_not_erase_response_status(store, status):
    store.status = status
    store.save()
    with patch.object(gmail, "deliver", return_value="id"):
        gmail.send_once(store, uuid.uuid4(), store.contact_email, "Test", "Body", "it")
    store.refresh_from_db()
    assert store.status == status


def test_unknown_send_outcome_not_retried(store):
    token = uuid.uuid4()
    with patch.object(gmail, "deliver", side_effect=TimeoutError) as send:
        log = gmail.send_once(store, token, store.contact_email, "Test", "Body", "it")
        gmail.send_once(store, token, store.contact_email, "Test", "Body", "it")
        assert log.status == "uncertain" and send.call_count == 1
    store.refresh_from_db()
    assert store.status == "new"


def test_unconnected_gmail_fails_without_status_change(store):
    with patch.object(gmail, "deliver", side_effect=gmail.GmailError("Conecte o Gmail")):
        log = gmail.send_once(store, uuid.uuid4(), store.contact_email, "Test", "Body", "it")
    assert log.status == "failed"
    store.refresh_from_db()
    assert store.status == "new"


def test_compose_get_never_sends_and_local_language(client, store):
    call_command("seed_templates")
    with patch.object(gmail, "deliver") as send:
        response = client.get(f"/stores/{store.pk}/compose/")
        assert response.status_code == 200 and response.context["form"].initial["language"] == "it"
        assert response.context["form"].initial["attach"] is False
        assert send.call_count == 0


def test_signed_send_key_and_csrf(client, store):
    call_command("seed_templates")
    payload = {
        "language": "it",
        "channel": "email",
        "recipient": store.contact_email,
        "subject": "Test",
        "body": "Test",
        "send_key": "invalid",
    }
    with patch.object(gmail, "deliver") as send:
        assert client.post(f"/stores/{store.pk}/compose/", payload).status_code == 200
        assert send.call_count == 0
    from django.test import Client

    secure = Client(enforce_csrf_checks=True)
    secure.force_login(User.objects.get(username="local"))
    assert secure.post(f"/stores/{store.pk}/compose/", payload).status_code == 403


def test_compose_send_confirmed(client, store):
    payload = {
        "language": "it",
        "channel": "email",
        "recipient": store.contact_email,
        "subject": "Test",
        "body": "Test",
        "send_key": signing.dumps({"store": store.pk, "token": str(uuid.uuid4())}, salt="email"),
    }
    with patch.object(gmail, "deliver", return_value="mail-id") as send:
        assert client.post(f"/stores/{store.pk}/compose/", payload).status_code == 302
        client.post(f"/stores/{store.pk}/compose/", payload)
        assert send.call_count == 1


def test_pdf_validation():
    bad = SimpleUploadedFile("catalog.pdf", b"not a pdf", content_type="application/pdf")
    assert not ConfigForm(data={"company": "ZIP"}, files={"catalog": bad}).is_valid()


def test_recovery_get_cannot_mutate(client, candidate):
    assert client.get(f"/review/{candidate.pk}/action/").status_code == 405
    candidate.refresh_from_db()
    assert candidate.state == "pending"


def test_oauth_state_is_required(client):
    assert client.get("/gmail/callback/?code=evil&state=bad").status_code == 400


def test_oauth_start_uses_pkce_and_send_scope(client, settings, tmp_path):
    import json
    from urllib.parse import parse_qs, urlsplit

    settings.PRIVATE_DIR = tmp_path
    (tmp_path / "gmail_client.json").write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": "test.apps.googleusercontent.com",
                    "client_secret": "test-only",
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": ["http://localhost"],
                }
            }
        )
    )
    response = client.post("/gmail/connect/")
    assert response.status_code == 302
    params = parse_qs(urlsplit(response.url).query)
    assert params["scope"] == ["https://www.googleapis.com/auth/gmail.send"]
    assert params["code_challenge_method"] == ["S256"]
    assert params["redirect_uri"] == ["http://127.0.0.1:8000/gmail/callback/"]
    assert client.session["oauth_verifier"]


def test_oauth_expired_state_cannot_exchange_token(client):
    session = client.session
    session["oauth_state"] = "test-state"
    session["oauth_verifier"] = "test-verifier"
    session["oauth_started"] = 1
    session.save()
    with patch("crm.views.Flow.from_client_secrets_file") as flow:
        assert client.get("/gmail/callback/?code=x&state=test-state").status_code == 400
        flow.assert_not_called()


def test_gmail_mime_attachment_and_no_automatic_retries():
    import base64
    from email import policy
    from email.parser import BytesParser

    service = Mock()
    service.users().messages().send().execute.return_value = {"id": "test-mail"}
    with (
        patch.object(gmail, "get_credentials", return_value=Mock()),
        patch.object(gmail, "build", return_value=service),
    ):
        result = gmail.deliver(
            "loja@example.org",
            "Olá · ZIP",
            "Mensagem em português",
            ("catalogo.pdf", b"%PDF-1.4 test"),
        )
    assert result == "test-mail"
    payload = service.users().messages().send.call_args.kwargs["body"]["raw"]
    message = BytesParser(policy=policy.default).parsebytes(base64.urlsafe_b64decode(payload))
    assert message["To"] == "loja@example.org"
    assert message["Subject"] == "Olá · ZIP"
    assert (
        message.get_body(preferencelist=("plain",)).get_content().strip() == "Mensagem em português"
    )
    attachment = next(message.iter_attachments())
    assert attachment.get_filename() == "catalogo.pdf"
    assert attachment.get_payload(decode=True) == b"%PDF-1.4 test"
    service.users().messages().send().execute.assert_called_once_with(num_retries=0)


def test_missing_catalog_blocks_send(client, store):
    payload = {
        "language": "it",
        "channel": "email",
        "recipient": store.contact_email,
        "subject": "Test",
        "body": "Test",
        "attach": "on",
        "send_key": signing.dumps({"store": store.pk, "token": str(uuid.uuid4())}, salt="email"),
    }
    with patch.object(gmail, "deliver") as send:
        response = client.post(f"/stores/{store.pk}/compose/", payload)
        assert response.status_code == 200
        assert "attach" in response.context["form"].errors
        send.assert_not_called()


def test_valid_pdf_upload_and_authenticated_download(client, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    pdf = SimpleUploadedFile("catalogo.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    response = client.post(
        "/configuration/",
        {"sender_name": "Representante", "company": "ZIP", "signature": "ZIP", "catalog": pdf},
    )
    assert response.status_code == 302
    response = client.get("/catalog/")
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"%PDF-1.4 test"
    client.logout()
    assert client.get("/catalog/").status_code == 302


def test_panel_review_edit_compose_and_history(client, candidate, data):
    call_command("seed_templates")
    response = client.get(f"/review/{candidate.pk}/")
    assert response.status_code == 200
    response = client.post(f"/review/{candidate.pk}/", data)
    assert response.status_code == 302
    candidate.refresh_from_db()
    assert candidate.state == "accepted"
    store = candidate.store
    assert client.get(response.url).status_code == 200
    updated = {**data, "status": "positive", "address": "Via Roma 12"}
    assert client.post(f"/stores/{store.pk}/", updated).status_code == 302
    store.refresh_from_db()
    assert store.status == "positive" and store.address == "Via Roma 12"
    response = client.get(f"/stores/{store.pk}/compose/?channel=copy&language=fr")
    assert response.status_code == 200
    assert response.context["form"].initial["channel"] == "copy"
    assert "Bonjour" in response.context["form"].initial["body"]
    assert EmailLog.objects.count() == 0
    log = EmailLog.objects.create(
        store=store,
        recipient=store.contact_email,
        subject="Test",
        body="Historic message",
        language="it",
        status="sent",
    )
    assert b"Historic message" in client.get(f"/stores/{store.pk}/").content
    template = MessageTemplate.objects.get(language="fr", channel="copy")
    assert (
        client.post(
            f"/templates/{template.pk}/", {"subject": "", "body": "Bonjour {{store_name}}"}
        ).status_code
        == 302
    )
    template.refresh_from_db()
    assert template.body == "Bonjour {{store_name}}"
    log.refresh_from_db()
    assert log.body == "Historic message"
