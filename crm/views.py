import io
import secrets
import time
import uuid
from functools import wraps
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Q
from django.http import FileResponse, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST
from google_auth_oauthlib.flow import Flow
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from crm.forms import ComposeForm, ConfigForm, ReviewForm, StoreForm, TemplateForm
from crm.models import AppConfig, Candidate, MessageTemplate, SearchRun, Store
from crm.services import duplicates, geo, geoapify, gmail, messaging
from crm.services.review import ReviewError, approve


def staff(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            return HttpResponseForbidden("Acesso restrito ao usuário local autorizado.")
        return view(request, *args, **kwargs)

    return wrapped


def config():
    return AppConfig.objects.get_or_create(pk=1)[0]


@staff
def search(request):
    if request.method == "POST":
        try:
            run = geoapify.discover(
                request.POST.get("country", ""),
                request.POST.get("region", ""),
                request.POST.get("city", ""),
                request.POST.getlist("categories"),
            )
        except (geoapify.SearchError, ValueError) as exc:
            messages.error(request, str(exc))
        else:
            if run.warning:
                messages.warning(request, run.warning)
            messages.success(
                request,
                f"Busca concluída: {run.count} resultados da fonte. Aprovados e descartados não voltam à fila.",
            )
            return redirect(reverse("candidates") + f"?run={run.pk}")
    return render(
        request,
        "crm/search.html",
        {
            "countries": Store.Country.choices,
            "categories": geoapify.CATEGORIES.items(),
            "religious": geoapify.RELIGIOUS,
            "recent": SearchRun.objects.order_by("-created_at")[:8],
        },
    )


@staff
@require_GET
def areas(request):
    try:
        country = request.GET.get("country", "")
        items = (
            geoapify.cities(country, request.GET["region"])
            if request.GET.get("region")
            else geoapify.regions(country)
        )
        return JsonResponse({"items": items})
    except (geoapify.SearchError, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)


@staff
def candidates(request, discarded=False):
    selected_run = None
    qs = Candidate.objects.filter(state="discarded" if discarded else "pending")
    if request.GET.get("email") == "1":
        qs = qs.exclude(data__contact_email="")
    if request.GET.get("q"):
        qs = qs.filter(
            Q(data__name__icontains=request.GET["q"]) | Q(data__city__icontains=request.GET["q"])
        )
    if request.GET.get("country"):
        qs = qs.filter(data__country=request.GET["country"])
    if request.GET.get("run", "").isdigit():
        qs = qs.filter(searches__id=int(request.GET["run"]))
        selected_run = SearchRun.objects.filter(pk=int(request.GET["run"])).first()
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    rows = []
    for item in page:
        rows.append(
            {
                "item": item,
                "duplicates": duplicates.matches(item.data, exclude_candidate=item.pk)
                if not discarded
                else [],
            }
        )
    return render(
        request,
        "crm/candidates.html",
        {
            "rows": rows,
            "selected_run": selected_run,
            "page": page,
            "discarded": discarded,
            "countries": Store.Country.choices,
            "map_points": geo.map_items(page, True),
            "map_missing": sum(geo.map_item(c, True) is None for c in page),
        },
    )


@staff
@require_POST
def candidate_action(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk)
    action = request.POST.get("action")
    if action == "discard" and candidate.state == "pending":
        Candidate.objects.filter(pk=pk, state="pending").update(state="discarded")
        messages.success(request, "Resultado descartado.")
    elif action == "restore" and candidate.state == "discarded":
        Candidate.objects.filter(pk=pk, state="discarded").update(state="pending")
        messages.success(request, "Resultado recuperado para revisão.")
    return redirect("discarded" if action == "restore" else "candidates")


@staff
def review(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, state="pending")
    form = ReviewForm(request.POST or None, initial=candidate.data)
    found = duplicates.matches(candidate.data, exclude_candidate=pk)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data.copy()
        confirmed = data.pop("confirm_duplicate", False)
        found = duplicates.matches(data, exclude_candidate=pk)
        try:
            store = approve(pk, data, confirmed)
        except (ReviewError, IntegrityError) as exc:
            form.add_error(
                None,
                str(exc)
                if isinstance(exc, ReviewError)
                else "Esta loja já foi cadastrada pela mesma origem.",
            )
        else:
            messages.success(request, "Loja aprovada e cadastrada.")
            return redirect("store_detail", pk=store.pk)
    return render(
        request, "crm/review.html", {"form": form, "candidate": candidate, "duplicates": found}
    )


def filtered_stores(request):
    qs = Store.objects.all()
    if request.GET.get("email") == "1":
        qs = qs.exclude(contact_email="")
    if request.GET.get("q"):
        qs = qs.filter(
            Q(name__icontains=request.GET["q"])
            | Q(city__icontains=request.GET["q"])
            | Q(region__icontains=request.GET["q"])
        )
    if request.GET.get("status"):
        qs = qs.filter(status=request.GET["status"])
    if request.GET.get("country"):
        qs = qs.filter(country=request.GET["country"])
    return qs


@staff
def stores(request):
    qs = filtered_stores(request)
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    return render(
        request,
        "crm/stores.html",
        {
            "page": page,
            "map_points": geo.map_items(page),
            "map_missing": sum(geo.map_item(s) is None for s in page),
            "countries": Store.Country.choices,
            "statuses": Store.Status.choices,
        },
    )


@staff
def store_detail(request, pk):
    store = get_object_or_404(Store, pk=pk)
    form = StoreForm(request.POST or None, instance=store)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Dados atualizados.")
        return redirect("store_detail", pk=pk)
    return render(
        request,
        "crm/store_detail.html",
        {
            "store": store,
            "map_points": geo.map_items([store]),
            "map_missing": int(geo.map_item(store) is None),
            "form": form,
            "logs": store.emails.all(),
            "duplicates": duplicates.matches(
                {
                    k: getattr(store, k)
                    for k in ["name", "country", "city", "website", "contact_email"]
                },
                exclude_store=store.pk,
            ),
        },
    )


@staff
def export(request):
    wb = Workbook()
    ws = wb.active
    ws.title = "Lojas"
    ws.append(
        [
            "Nome",
            "País",
            "Área",
            "Cidade",
            "Endereço",
            "Código postal",
            "Site",
            "E-mail",
            "Telefone",
            "Categorias",
            "Situação",
            "Origem",
            "ID externo",
        ]
    )
    for store in filtered_stores(request):
        values = [
            store.name,
            store.get_country_display(),
            store.region,
            store.city,
            store.address,
            store.postal_code,
            store.website,
            store.contact_email,
            store.phone,
            ", ".join(geoapify.CATEGORIES.get(c, c) for c in store.categories),
            store.get_status_display(),
            store.source,
            store.external_id,
        ]
        ws.append(values)
        # Force external content to text: formula injection must not execute in Excel.
        for cell in ws[ws.max_row]:
            cell.data_type = "s"
    for cell in ws[1]:
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="233B54")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(
            55, max(16, max(len(str(c.value or "")) for c in col) + 2)
        )
    source = wb.create_sheet("Fonte")
    source.append(["API de busca", "Geoapify · https://www.geoapify.com/"])
    source.append(["Dados de origem", "OpenStreetMap contributors · ODbL"])
    source.append(["Licença", "https://www.openstreetmap.org/copyright"])
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename="lojas-prospeccao.xlsx")


@staff
def templates(request, pk=None):
    item = get_object_or_404(MessageTemplate, pk=pk) if pk else None
    form = TemplateForm(request.POST or None, instance=item) if item else None
    if item and request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Texto-base salvo para as próximas mensagens.")
        return redirect("templates")
    return render(
        request,
        "crm/templates.html",
        {"items": MessageTemplate.objects.all(), "form": form, "item": item},
    )


@staff
def configuration(request):
    cfg = config()
    form = ConfigForm(request.POST or None, request.FILES or None, instance=cfg)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Configurações salvas.")
        return redirect("configuration")
    return render(
        request,
        "crm/configuration.html",
        {
            "form": form,
            "gmail_connected": gmail.token_path().exists(),
            "credentials_ready": (settings.PRIVATE_DIR / "gmail_client.json").exists(),
            "has_catalog": bool(cfg.catalog),
        },
    )


@staff
def catalog(request):
    cfg = config()
    if not cfg.catalog:
        return HttpResponse("Nenhum catálogo configurado.", status=404)
    return FileResponse(
        cfg.catalog.open("rb"),
        content_type="application/pdf",
        as_attachment=True,
        filename=Path(cfg.catalog.name).name,
    )


@staff
@require_POST
def gmail_connect(request):
    path = settings.PRIVATE_DIR / "gmail_client.json"
    if not path.exists():
        messages.error(
            request,
            "Coloque o arquivo OAuth do Google em .private/gmail_client.json. Consulte o guia de instalação.",
        )
        return redirect("configuration")
    # Callback host is fixed, not derived from an untrusted request Host header.
    try:
        flow = Flow.from_client_secrets_file(
            str(path),
            scopes=gmail.SCOPES,
            redirect_uri="http://127.0.0.1:8000/gmail/callback/",
            autogenerate_code_verifier=True,
        )
        url, state = flow.authorization_url(access_type="offline", prompt="consent")
    except (ValueError, KeyError, OSError):
        messages.error(
            request,
            "Arquivo de credenciais inválido. Baixe o JSON OAuth de aplicativo para computador no Google Cloud.",
        )
        return redirect("configuration")
    request.session["oauth_started"] = time.time()
    request.session["oauth_state"] = state
    request.session["oauth_verifier"] = flow.code_verifier
    return redirect(url)


@staff
@require_GET
def gmail_callback(request):
    state = request.session.pop("oauth_state", "")
    verifier = request.session.pop("oauth_verifier", "")
    started = request.session.pop("oauth_started", 0)
    if (
        not state
        or time.time() - started > 600
        or not secrets.compare_digest(state, request.GET.get("state", ""))
    ):
        return HttpResponse("Autorização inválida. Inicie a conexão novamente.", status=400)
    if request.GET.get("error") or not request.GET.get("code"):
        messages.error(request, "Autorização do Gmail cancelada.")
        return redirect("configuration")
    try:
        flow = Flow.from_client_secrets_file(
            str(settings.PRIVATE_DIR / "gmail_client.json"),
            scopes=gmail.SCOPES,
            redirect_uri="http://127.0.0.1:8000/gmail/callback/",
            code_verifier=verifier,
        )
        flow.fetch_token(code=request.GET["code"])
        gmail.save_credentials(flow.credentials)
    except Exception:
        messages.error(
            request, "Não foi possível conectar o Gmail. Confira as credenciais e tente novamente."
        )
    else:
        messages.success(request, "Gmail conectado para envio.")
    return redirect("configuration")


@staff
@require_POST
def gmail_disconnect(request):
    gmail.token_path().unlink(missing_ok=True)
    messages.success(
        request,
        "A conexão local foi removida. Você também pode revogar o acesso nas permissões da sua conta Google.",
    )
    return redirect("configuration")


@staff
def compose(request, pk):
    store = get_object_or_404(Store, pk=pk)
    language = request.GET.get("language", messaging.LANGUAGE_BY_COUNTRY[store.country])
    if language not in messaging.LANGUAGE_BY_COUNTRY.values():
        language = "pt"
    channel = request.GET.get("channel", "email" if store.contact_email else "copy")
    if channel not in ["email", "copy"]:
        channel = "copy"
    if request.method == "POST":
        form = ComposeForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            if data["channel"] != "email":
                form.add_error(None, "Use Copiar mensagem para enviar fora do programa.")
            else:
                try:
                    intent = signing.loads(data["send_key"], salt="email", max_age=86400)
                    if intent["store"] != store.pk:
                        raise signing.BadSignature()
                except (signing.BadSignature, KeyError):
                    form.add_error(None, "Formulário expirado. Abra uma nova mensagem.")
                else:
                    attachment = None
                    cfg = config()
                    if data["attach"]:
                        if not cfg.catalog:
                            form.add_error("attach", "Carregue um catálogo nas Configurações.")
                        else:
                            try:
                                with cfg.catalog.open("rb") as f:
                                    attachment = (Path(cfg.catalog.name).name, f.read())
                            except OSError:
                                form.add_error(
                                    "attach", "Catálogo indisponível. Carregue o arquivo novamente."
                                )
                    if not form.errors:
                        log = gmail.send_once(
                            store,
                            intent["token"],
                            data["recipient"],
                            data["subject"],
                            data["body"],
                            data["language"],
                            attachment,
                        )
                        if log.status == "sent":
                            messages.success(request, "E-mail enviado. O histórico foi atualizado.")
                        else:
                            messages.error(
                                request,
                                log.error
                                or "Envio já iniciado; confira o histórico e a pasta Enviados antes de tentar novamente.",
                            )
                        return redirect("store_detail", pk=pk)
    else:
        try:
            generated = messaging.generate(store, language, channel)
        except MessageTemplate.DoesNotExist:
            messages.error(
                request, "Execute python manage.py seed_templates para criar os modelos."
            )
            return redirect("templates")
        form = ComposeForm(
            initial={
                **generated,
                "language": language,
                "channel": channel,
                "recipient": store.contact_email,
                "attach": False,
                "send_key": signing.dumps({"store": pk, "token": str(uuid.uuid4())}, salt="email"),
            }
        )
    return render(
        request,
        "crm/compose.html",
        {"form": form, "store": store, "channel": channel, "has_catalog": bool(config().catalog)},
    )


@staff
def nearby(request):
    return render(
        request,
        "crm/nearby.html",
        {
            "countries": Store.Country.choices,
            "categories": geoapify.CATEGORIES.items(),
            "religious": geoapify.RELIGIOUS,
        },
    )


@staff
@require_POST
def nearby_results(request):
    try:
        lat, lon, radius = geo.validate_origin(
            request.POST.get("latitude"), request.POST.get("longitude"), request.POST.get("radius")
        )
        country = request.POST.get("country")
        categories = request.POST.getlist("categories")
        mode = request.POST.get("mode")
        if (
            country not in Store.Country.values
            or not categories
            or set(categories) - set(geoapify.CATEGORIES)
            or mode not in ["saved", "new"]
        ):
            raise ValueError("Selecione país, categorias e modo de busca válidos.")
        email_only = request.POST.get("email") == "1"
        missing = 0
        run = None
        if mode == "saved":
            items = Store.objects.filter(country=country)
            if email_only:
                items = items.exclude(contact_email="")
            rows = []
            for item in items:
                if not set(item.categories) & set(categories):
                    continue
                point = geo.map_item(item)
                if point is None:
                    missing += 1
                    continue
                distance = geo.distance_km(lat, lon, point["lat"], point["lon"])
                if distance <= radius:
                    rows.append({**point, "distance_km": round(distance, 3)})
        else:
            run = geoapify.discover_nearby(country, lat, lon, radius, categories)
            items = run.candidates.filter(state="pending")
            rows = []
            for item in items:
                point = geo.map_item(item, True)
                if point and (not email_only or point["email"]):
                    rows.append(
                        {
                            **point,
                            "distance_km": round(
                                geo.distance_km(lat, lon, point["lat"], point["lon"]), 3
                            ),
                        }
                    )
        rows.sort(key=lambda p: (p["distance_km"], p["name"], p["id"]))
        response = JsonResponse(
            {
                "items": rows,
                "missing_coordinates": missing,
                "run_url": reverse("candidates") + f"?run={run.pk}" if run else None,
                "warning": run.warning if run else "",
            }
        )
    except (ValueError, geoapify.SearchError) as exc:
        response = JsonResponse({"error": str(exc)}, status=400)
    response["Cache-Control"] = "no-store"
    return response


@staff
@require_GET
def country_areas(request):
    try:
        return JsonResponse({"items": geoapify.countries()})
    except geoapify.SearchError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
