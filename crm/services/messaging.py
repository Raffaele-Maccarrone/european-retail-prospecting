"""Provider boundary: an AI provider can implement generate(store, template, config)."""

import re

from django.conf import settings
from django.utils.module_loading import import_string

from crm.models import AppConfig, MessageTemplate

LANGUAGE_BY_COUNTRY = {"PT": "pt", "ES": "es", "IT": "it", "FR": "fr"}
VARIABLES = {"store_name", "city", "sender_name", "company", "signature"}


def validate_placeholders(text):
    unknown = set(re.findall(r"\{\{\s*(\w+)\s*\}\}", text)) - VARIABLES
    if unknown:
        raise ValueError("Campos desconhecidos: " + ", ".join(sorted(unknown)))


class TemplateProvider:
    def generate(self, store, template, config):
        values = {
            "store_name": store.name,
            "city": store.city,
            "sender_name": config.sender_name,
            "company": config.company,
            "signature": config.signature,
        }

        def render(text):
            validate_placeholders(text)
            return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: values[m[1]], text)

        return {"subject": render(template.subject), "body": render(template.body)}


def generate(store, language, channel):
    config, _ = AppConfig.objects.get_or_create(pk=1)
    template = MessageTemplate.objects.get(language=language, channel=channel)
    return import_string(settings.MESSAGE_PROVIDER)().generate(store, template, config)
