import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class Store(models.Model):
    class Country(models.TextChoices):
        PORTUGAL = "PT", "Portugal"
        SPAIN = "ES", "Espanha"
        ITALY = "IT", "Itália"
        FRANCE = "FR", "França"

    class Status(models.TextChoices):
        NEW = "new", "Não contatada"
        CONTACTED = "contacted", "Contatada"
        POSITIVE = "positive", "Resposta positiva"
        NEGATIVE = "negative", "Resposta negativa"

    name = models.CharField("Nome", max_length=200)
    country = models.CharField("País", max_length=2, choices=Country.choices)
    region = models.CharField("Província / distrito / departamento", max_length=150, blank=True)
    city = models.CharField("Cidade", max_length=100, blank=True)
    address = models.CharField("Endereço", max_length=255, blank=True)
    postal_code = models.CharField("Código postal", max_length=20, blank=True)
    website = models.URLField("Site", blank=True)
    contact_email = models.EmailField("E-mail", blank=True)
    phone = models.CharField("Telefone", max_length=80, blank=True)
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
        "Situação comercial", max_length=15, choices=Status.choices, default=Status.NEW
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
                ("website", "Site"),
                ("phone", "Telefone"),
                ("address", "Endereço"),
                ("postal_code", "Código postal"),
                ("city", "Cidade"),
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
        PENDING = "pending", "Pendente"
        ACCEPTED = "accepted", "Aprovada"
        DISCARDED = "discarded", "Descartada"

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
                ("website", "Site"),
                ("phone", "Telefone"),
                ("address", "Endereço"),
                ("postal_code", "Código postal"),
                ("city", "Cidade"),
            ]
            if not self.data.get(field)
        ]


LANGUAGES = [
    ("pt", "Português (Portugal)"),
    ("es", "Español"),
    ("it", "Italiano"),
    ("fr", "Français"),
]


class MessageTemplate(models.Model):
    language = models.CharField("Idioma", max_length=2, choices=LANGUAGES)
    channel = models.CharField(
        "Canal", max_length=10, choices=[("email", "E-mail"), ("copy", "Copiar mensagem")]
    )
    subject = models.CharField("Assunto", max_length=250, blank=True)
    body = models.TextField("Texto-base")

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
    sender_name = models.CharField("Seu nome", max_length=150, blank=True)
    company = models.CharField("Empresa / marca", max_length=150, default="ZIP")
    signature = models.TextField("Assinatura", blank=True)
    catalog = models.FileField("Catálogo PDF padrão", upload_to="catalogs/", blank=True)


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
            ("sending", "Enviando / aguardando confirmação"),
            ("sent", "Enviado"),
            ("failed", "Falhou"),
            ("uncertain", "Confirmação pendente"),
        ],
    )
    error = models.TextField(blank=True)
    gmail_id = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
