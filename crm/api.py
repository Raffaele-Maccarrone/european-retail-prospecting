from rest_framework import serializers, viewsets

from crm.models import Store


class StoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Store
        fields = "__all__"


class StoreViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only API: approval and mail actions remain explicit UI workflows."""

    queryset = Store.objects.all()
    serializer_class = StoreSerializer
