import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from crm.models import MessageTemplate, Store


@pytest.mark.django_db(transaction=True)
def test_english_labels_preserve_existing_business_data():
    executor = MigrationExecutor(connection)
    before = [("crm", "0003_searchrun_area_ref_searchrun_provider_and_more")]
    latest = executor.loader.graph.leaf_nodes()
    try:
        executor.migrate(before)
        apps = executor.loader.project_state(before).apps
        old_store = apps.get_model("crm", "Store")
        old_template = apps.get_model("crm", "MessageTemplate")
        record = old_store.objects.create(
            name="Libreria San Paolo",
            country="IT",
            city="Roma",
            status="positive",
            source="osm",
            external_id="node/999",
            contact_email="test@example.org",
        )
        template = old_template.objects.create(
            language="it",
            channel="email",
            subject="Presentazione",
            body="Buongiorno!",
        )
        MigrationExecutor(connection).migrate(latest)
        saved = Store.objects.get(pk=record.pk)
        assert saved.name == "Libreria San Paolo"
        assert saved.status == "positive" and saved.get_status_display() == "Positive response"
        assert saved.country == "IT" and saved.get_country_display() == "Italy"
        assert saved.contact_email == "test@example.org"
        assert saved.external_id == "node/999"
        assert MessageTemplate.objects.get(pk=template.pk).body == "Buongiorno!"
    finally:
        MigrationExecutor(connection).migrate(latest)
