from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from crm import views
from crm.api import StoreViewSet

router = DefaultRouter()
router.register("stores", StoreViewSet)
urlpatterns = [
    path("map/", views.nearby, name="nearby"),
    path("map/results/", views.nearby_results, name="nearby_results"),
    path("admin/", admin.site.urls),
    path(
        "accounts/login/",
        auth.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("accounts/logout/", auth.LogoutView.as_view(), name="logout"),
    path("", views.search, name="search"),
    path("areas/countries/", views.country_areas, name="country_areas"),
    path("areas/", views.areas, name="areas"),
    path("review/", views.candidates, name="candidates"),
    path("discarded/", views.candidates, {"discarded": True}, name="discarded"),
    path("review/<int:pk>/", views.review, name="review"),
    path("review/<int:pk>/action/", views.candidate_action, name="candidate_action"),
    path("stores/", views.stores, name="stores"),
    path("stores/export/", views.export, name="export"),
    path("stores/<int:pk>/", views.store_detail, name="store_detail"),
    path("stores/<int:pk>/compose/", views.compose, name="compose"),
    path("templates/", views.templates, name="templates"),
    path("templates/<int:pk>/", views.templates, name="template_edit"),
    path("configuration/", views.configuration, name="configuration"),
    path("catalog/", views.catalog, name="catalog"),
    path("gmail/connect/", views.gmail_connect, name="gmail_connect"),
    path("gmail/callback/", views.gmail_callback, name="gmail_callback"),
    path("gmail/disconnect/", views.gmail_disconnect, name="gmail_disconnect"),
    path("api/", include(router.urls)),
]
