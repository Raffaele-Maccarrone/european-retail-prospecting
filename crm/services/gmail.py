import base64
import os
from email.message import EmailMessage

from django.conf import settings
from django.db import transaction
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from crm.models import EmailLog, Store

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


class GmailError(Exception):
    pass


def token_path():
    return settings.PRIVATE_DIR / "gmail_token.json"


def save_credentials(credentials):
    path = token_path()
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(credentials.to_json())
    os.replace(tmp, path)


def get_credentials():
    if not token_path().exists():
        raise GmailError("Conecte o Gmail na tela Configurações.")
    credentials = Credentials.from_authorized_user_file(str(token_path()), SCOPES)
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
        save_credentials(credentials)
    if not credentials.valid:
        raise GmailError("Reconecte o Gmail na tela Configurações.")
    return credentials


def deliver(recipient, subject, body, attachment=None):
    credentials = get_credentials()
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    if attachment:
        message.add_attachment(
            attachment[1], maintype="application", subtype="pdf", filename=attachment[0]
        )
    service = build("gmail", "v1", credentials=credentials, cache_discovery=False)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    return (
        service.users().messages().send(userId="me", body={"raw": raw}).execute(num_retries=0)["id"]
    )


def send_once(store, token, recipient, subject, body, language, attachment=None):
    # Commit the unique send intent before calling the external provider.
    log, created = EmailLog.objects.get_or_create(
        token=token,
        defaults={
            "store": store,
            "recipient": recipient,
            "subject": subject,
            "body": body,
            "language": language,
            "attachment_name": attachment[0] if attachment else "",
            "status": "sending",
        },
    )
    if not created:
        return log
    try:
        gmail_id = deliver(recipient, subject, body, attachment)
    except GmailError as exc:
        log.status = "failed"
        log.error = str(exc)
    except HttpError as exc:
        log.status = "failed" if 400 <= exc.resp.status < 500 else "uncertain"
        log.error = (
            f"Gmail retornou HTTP {exc.resp.status}. Confira sua conta antes de tentar novamente."
        )
    except Exception:
        # A timeout may happen after Gmail accepted the message. Never auto-retry.
        log.status = "uncertain"
        log.error = "Não foi possível confirmar o envio. Confira a pasta Enviados do Gmail antes de tentar novamente."
    else:
        log.status = "sent"
        log.gmail_id = gmail_id
    with transaction.atomic():
        log.save()
        if log.status == "sent":
            Store.objects.filter(pk=store.pk, status="new").update(status="contacted")
    return log
