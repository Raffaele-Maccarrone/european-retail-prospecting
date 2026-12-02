from django.db import transaction

from crm.models import Candidate, Store

from .duplicates import matches


class ReviewError(Exception):
    pass


@transaction.atomic
def approve(candidate_id, data, confirm_duplicate=False):
    candidate = Candidate.objects.select_for_update().get(pk=candidate_id)
    if candidate.state != "pending":
        raise ReviewError("Este resultado já foi revisado.")
    if Store.objects.filter(source=candidate.source, external_id=candidate.external_id).exists():
        raise ReviewError("Esta origem e identificador já estão cadastrados.")
    if matches(data, exclude_candidate=candidate.pk) and not confirm_duplicate:
        raise ReviewError(
            "Confira as possíveis duplicatas e confirme que deseja cadastrar uma loja separada."
        )
    data = dict(data)
    for field in ("latitude", "longitude"):
        data[field] = candidate.data.get(field)
    store = Store(**data, source=candidate.source, external_id=candidate.external_id)
    store.full_clean()
    store.save()
    candidate.store = store
    candidate.data = data
    candidate.state = "accepted"
    candidate.save()
    return store
