from urllib.parse import urlsplit

from crm.models import Candidate, Store


def normalized(value):
    return " ".join((value or "").split()).casefold()


def site(value):
    if not value:
        return ""
    parsed = urlsplit(value if "://" in value else "https://" + value)
    host = (parsed.hostname or "").casefold().removeprefix("www.")
    return host + parsed.path.rstrip("/")


def reasons(a, b):
    if (
        not a.get("city")
        or normalized(a.get("city")) != normalized(b.get("city"))
        or a.get("country") != b.get("country")
    ):
        return []
    matches = []
    if normalized(a.get("name")) and normalized(a.get("name")) == normalized(b.get("name")):
        matches.append("mesmo nome")
    if site(a.get("website")) and site(a.get("website")) == site(b.get("website")):
        matches.append("mesmo site")
    if normalized(a.get("contact_email")) and normalized(a.get("contact_email")) == normalized(
        b.get("contact_email")
    ):
        matches.append("mesmo e-mail")
    return matches


def matches(data, exclude_candidate=None, exclude_store=None):
    result = []
    for s in Store.objects.filter(country=data["country"]).exclude(pk=exclude_store):
        why = reasons(
            data,
            {k: getattr(s, k) for k in ["name", "country", "city", "website", "contact_email"]},
        )
        if why:
            result.append({"label": str(s), "reason": ", ".join(why), "store_id": s.pk})
    for c in Candidate.objects.filter(state="pending", data__country=data["country"]).exclude(
        pk=exclude_candidate
    ):
        why = reasons(data, c.data)
        if why:
            result.append(
                {"label": f"{c.data.get('name')} · pendente #{c.pk}", "reason": ", ".join(why)}
            )
    return result
