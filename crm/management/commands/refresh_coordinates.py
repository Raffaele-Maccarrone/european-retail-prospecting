"""Fill missing coordinates by exact OSM ID; never geocode names or addresses."""

import re

from django.core.management.base import BaseCommand, CommandError

from crm.models import Candidate, Store
from crm.services.geo import coordinates
from crm.services.geoapify import SearchError, query


class Command(BaseCommand):
    help = (
        "Completa coordenadas ausentes de até 100 objetos OSM existentes, preservando outros dados."
    )

    def handle(self, *args, **options):
        keys = set(
            Store.objects.filter(source="osm", latitude__isnull=True).values_list(
                "external_id", flat=True
            )
        )
        keys.update(
            c.external_id
            for c in Candidate.objects.filter(source="osm")
            if coordinates(c.data)[0] is None
        )
        ids = sorted(k for k in keys if re.fullmatch(r"(node|way|relation)/[0-9]+", k))[:100]
        if not ids:
            self.stdout.write("Nenhum identificador OSM pendente.")
            return
        elements = []
        try:
            for identifier in ids:
                kind, osm_id = identifier.split("/")
                features = query(
                    "v2/place-details",
                    {
                        "osm_id": osm_id,
                        "osm_type": kind[0],
                        "features": "details",
                    },
                )
                if features:
                    elements.append({"key": identifier, **features[0]["properties"]})
        except SearchError as exc:
            raise CommandError(str(exc)) from None
        count = 0
        for e in elements:
            lat, lon = coordinates(e)
            if lat is None:
                continue
            key = e["key"]
            Store.objects.filter(source="osm", external_id=key, latitude__isnull=True).update(
                latitude=lat, longitude=lon
            )
            for c in Candidate.objects.filter(source="osm", external_id=key):
                if coordinates(c.data)[0] is None:
                    c.data = {**c.data, "latitude": lat, "longitude": lon}
                    c.save(update_fields=["data"])
            count += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Coordenadas obtidas para {count} de {len(ids)} objetos consultados. Outros dados preservados."
            )
        )
