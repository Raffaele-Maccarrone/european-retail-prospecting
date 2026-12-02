from django import forms

from crm.models import LANGUAGES, AppConfig, MessageTemplate, Store
from crm.services.geoapify import CATEGORIES
from crm.services.messaging import validate_placeholders


class StoreForm(forms.ModelForm):
    categories = forms.MultipleChoiceField(
        label="Categorias",
        choices=list(CATEGORIES.items()),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = Store
        fields = [
            "name",
            "country",
            "region",
            "city",
            "address",
            "postal_code",
            "website",
            "contact_email",
            "phone",
            "categories",
            "status",
        ]

    def clean_website(self):
        value = self.cleaned_data["website"]
        if value and not value.startswith(("https://", "http://")):
            raise forms.ValidationError("Use um site HTTP ou HTTPS.")
        return value


class ReviewForm(StoreForm):
    confirm_duplicate = forms.BooleanField(
        label="Revisei as possíveis duplicatas e quero cadastrar esta loja separadamente.",
        required=False,
    )

    class Meta(StoreForm.Meta):
        fields = [f for f in StoreForm.Meta.fields if f != "status"]


class TemplateForm(forms.ModelForm):
    class Meta:
        model = MessageTemplate
        fields = ["subject", "body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 14})}

    def clean(self):
        data = super().clean()
        try:
            validate_placeholders(data.get("subject", "") + " " + data.get("body", ""))
        except ValueError as exc:
            raise forms.ValidationError(str(exc))
        return data


class ConfigForm(forms.ModelForm):
    class Meta:
        model = AppConfig
        fields = ["sender_name", "company", "signature", "catalog"]
        widgets = {"catalog": forms.FileInput(attrs={"accept": "application/pdf"})}

    def clean_catalog(self):
        file = self.cleaned_data.get("catalog")
        if file and hasattr(file, "content_type"):
            if file.size > 10 * 1024 * 1024:
                raise forms.ValidationError("O PDF deve ter até 10 MB.")
            if not file.name.lower().endswith(".pdf") or file.read(5) != b"%PDF-":
                raise forms.ValidationError("Selecione um arquivo PDF válido.")
            file.seek(0)
        return file


class ComposeForm(forms.Form):
    language = forms.ChoiceField(label="Idioma", choices=LANGUAGES)
    channel = forms.ChoiceField(
        label="Canal", choices=[("email", "E-mail pelo Gmail"), ("copy", "Copiar para outro canal")]
    )
    recipient = forms.EmailField(label="Destinatário", required=False)
    subject = forms.CharField(label="Assunto", max_length=250, required=False)
    body = forms.CharField(label="Mensagem", widget=forms.Textarea(attrs={"rows": 15}))
    attach = forms.BooleanField(label="Anexar catálogo padrão", required=False)
    send_key = forms.CharField(widget=forms.HiddenInput)

    def clean(self):
        data = super().clean()
        if data.get("channel") == "email":
            if not data.get("recipient"):
                self.add_error("recipient", "Informe o e-mail do destinatário.")
            if not data.get("subject"):
                self.add_error("subject", "Informe o assunto.")
        if "\n" in data.get("subject", "") or "\r" in data.get("subject", ""):
            self.add_error("subject", "O assunto deve ter uma única linha.")
        return data
