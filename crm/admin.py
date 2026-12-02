from django.contrib import admin

from .models import AppConfig, Candidate, EmailLog, MessageTemplate, SearchRun, Store


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ["name", "country", "city", "contact_email", "status"]
    search_fields = ["name", "city", "contact_email"]
    list_filter = ["country", "status"]


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = ["store", "recipient", "status", "created_at"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([Candidate, SearchRun, MessageTemplate, AppConfig])
