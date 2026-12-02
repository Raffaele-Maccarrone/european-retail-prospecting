from django.conf import settings

from crm.models import Candidate, Store


def navigation(request):
    if not request.user.is_authenticated:
        return {}
    return {
        "map_config": {"tile_url": settings.MAP_TILE_URL},
        "pending_count": Candidate.objects.filter(state="pending").count(),
        "saved_count": Store.objects.count(),
    }
