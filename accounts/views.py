import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, resolve_url
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import sso_ui
from .peran import ASDOS, MAHASISWA, PERAN_SESSION_KEY
from .services import get_or_create_user_from_sso

NEXT_SESSION_KEY = "sso_next_url"
REMEMBER_SESSION_KEY = "sso_remember"
SEBAGAI_SESSION_KEY = "sso_sebagai"
logger = logging.getLogger("accounts.sso")


def _safe_next(request, url):
    if url and url_has_allowed_host_and_scheme(
        url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return url
    return resolve_url(settings.LOGIN_REDIRECT_URL)


def sso_login(request):
    if request.user.is_authenticated and "ticket" not in request.GET:
        return redirect(settings.LOGIN_REDIRECT_URL)

    service_url = sso_ui.get_service_url(request)
    ticket = request.GET.get("ticket")

    if not ticket:
        request.session[NEXT_SESSION_KEY] = request.GET.get("next", "")
        request.session[REMEMBER_SESSION_KEY] = request.GET.get("remember", "1") == "1"
        request.session[SEBAGAI_SESSION_KEY] = ASDOS if request.GET.get("sebagai") == ASDOS else MAHASISWA
        return redirect(sso_ui.get_cas_client(service_url).get_login_url())

    try:
        sso_profile = sso_ui.verify_ticket(ticket, service_url)
    except Exception as exc:
        logger.exception("[SSO UI] Login gagal: %s", exc)
        msg = "Login SSO gagal. Silakan coba lagi."
        if settings.DEBUG:
            try:
                saran = sso_ui.explain_error(str(exc))
            except Exception:
                saran = "-"
            msg += f" | Alasan: {type(exc).__name__}: {exc} | Saran: {saran}"
        messages.error(request, msg)
        return redirect("home")

    if sso_profile is None:
        messages.error(request, "Login SSO gagal. Silakan coba lagi.")
        return redirect("home")

    ingin_asdos = request.session.pop(SEBAGAI_SESSION_KEY, MAHASISWA) == ASDOS
    user, created = get_or_create_user_from_sso(sso_profile)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    if not request.session.pop(REMEMBER_SESSION_KEY, True):
        request.session.set_expiry(0)

    # Peran asdos hanya aktif kalau dipilih saat login DAN sudah dicentang admin.
    jadi_asdos = ingin_asdos and user.profile.is_asdos
    request.session[PERAN_SESSION_KEY] = ASDOS if jadi_asdos else MAHASISWA
    if jadi_asdos:
        messages.success(request, "Masuk sebagai Asdos.")
    elif ingin_asdos:
        messages.info(request, "Akunmu belum terdaftar sebagai asdos, jadi kamu masuk sebagai Mahasiswa. "
                               "Minta admin SICANA mendaftarkan akunmu.")

    next_url = request.session.pop(NEXT_SESSION_KEY, "")
    return redirect(_safe_next(request, next_url))


@require_POST
def sso_logout(request):
    logout(request)
    home_url = request.build_absolute_uri(reverse("home"))
    client = sso_ui.get_cas_client(sso_ui.get_service_url(request))
    return redirect(client.get_logout_url(home_url))
