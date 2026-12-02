import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class Store(models.Model):
    class Country(models.TextChoices):
        PORTUGAL = "PT", "Portugal"
        SPAIN = "ES", "Spain"
        ITALY = "IT", "Italy"
        FRANCE = "FR", "France"

    class Status(models.TextChoices):
        NEW = "new", "Not contacted"
        CONTACTED = "contacted", "Contacted"
        POSITIVE = "positive", "Positive response"
        NEGATIVE = "negative", "Negative response"

    name = models.CharField("Name", max_length=200)
    country = models.CharField("Country", max_length=2, choices=Country.choices)
    region = models.CharField("Province / district / department", max_length=150, blank=True)
    city = models.CharField("City", max_length=100, blank=True)
    address = models.CharField("Address", max_length=255, blank=True)
    postal_code = models.CharField("Postal code", max_length=20, blank=True)
    website = models.URLField("Website", blank=True)
    contact_email = models.EmailField("E-mail", blank=True)
    phone = models.CharField("Phone", max_length=80, blank=True)
    categories = models.JSONField(default=list, blank=True)
    latitude = models.FloatField(
        "Latitude",
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.FloatField(
        "Longitude",
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    source = models.CharField(max_length=30, blank=True)
    external_id = models.CharField(max_length=100, blank=True)
    status = models.CharField(
        "Contact status", max_length=15, choices=Status.choices, default=Status.NEW
    )

    class Meta:
        ordering = ["name", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"],
                condition=(~Q(source="") & ~Q(external_id="")),
                name="unique_store_external_id",
            )
        ]

    def __str__(self):
        return f"{self.name} - {self.city}"

    @property
    def missing(self):
        return [
            label
            for field, label in [
                ("contact_email", "E-mail"),
                ("website", "Website"),
                ("phone", "Phone"),
                ("address", "Address"),
                ("postal_code", "Postal code"),
                ("city", "City"),
            ]
            if not getattr(self, field)
        ]


class SearchRun(models.Model):
    country = models.CharField(max_length=2, choices=Store.Country.choices)
    region = models.CharField(max_length=150)
    city = models.CharField(max_length=100, blank=True)
    area_id = models.BigIntegerField()
    area_ref = models.TextField(blank=True)
    provider = models.CharField(max_length=30, default="osm")
    warning = models.TextField(blank=True)
    categories = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    count = models.PositiveIntegerField(default=0)


class Candidate(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Approved"
        DISCARDED = "discarded", "Discarded"

    source = models.CharField(max_length=30, default="osm")
    external_id = models.CharField(max_length=100)
    data = models.JSONField()
    searches = models.ManyToManyField(SearchRun, related_name="candidates")
    state = models.CharField(max_length=12, choices=State.choices, default=State.PENDING)
    store = models.ForeignKey(Store, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"], name="unique_candidate_source"
            )
        ]
        ordering = ["-pk"]

    @property
    def missing(self):
        return [
            label
            for field, label in [
                ("contact_email", "E-mail"),
                ("website", "Website"),
                ("phone", "Phone"),
                ("address", "Address"),
                ("postal_code", "Postal code"),
                ("city", "City"),
            ]
            if not self.data.get(field)
        ]


LANGUAGES = [
    ("pt", "Portuguese (Portugal)"),
    ("es", "Spanish"),
    ("it", "Italian"),
    ("fr", "French"),
]


class MessageTemplate(models.Model):
    language = models.CharField("Language", max_length=2, choices=LANGUAGES)
    channel = models.CharField(
        "Channel", max_length=10, choices=[("email", "E-mail"), ("copy", "Copy message")]
    )
    subject = models.CharField("Subject", max_length=250, blank=True)
    body = models.TextField("Template body")

    class Meta:
        ordering = ["language", "channel"]
        constraints = [
            models.UniqueConstraint(
                fields=["language", "channel"], name="unique_template_language_channel"
            )
        ]

    def __str__(self):
        return f"{self.get_language_display()} · {self.get_channel_display()}"


class AppConfig(models.Model):
    sender_name = models.CharField("Your name", max_length=150, blank=True)
    company = models.CharField("Company / brand", max_length=150, default="ZIP")
    signature = models.TextField("Signature", blank=True)
    catalog = models.FileField("Default PDF catalog", upload_to="catalogs/", blank=True)


class EmailLog(models.Model):
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="emails")
    recipient = models.EmailField()
    subject = models.CharField(max_length=250)
    body = models.TextField()
    language = models.CharField(max_length=2, choices=LANGUAGES)
    attachment_name = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=12,
        choices=[
            ("sending", "Sending / awaiting confirmation"),
            ("sent", "Sent"),
            ("failed", "Failed"),
            ("uncertain", "Confirmation pending"),
        ],
    )
    error = models.TextField(blank=True)
    gmail_id = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
