"""
Helper SSO UI (CAS) untuk Django versi baru.
Diadaptasi dari RistekCSUI/django-sso-ui (MIT).
Jawaban SSO UI dibaca dengan pola toleran, bukan parser XML ketat.
"""

import html
import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlunparse

import requests
from cas import CASClient
from django.conf import settings

logger = logging.getLogger("accounts.sso")

ADDITIONAL_INFO_FILE = Path(__file__).resolve().parent / "additional-info.json"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept": "application/xml,text/xml,*/*",
}


class SSOError(Exception):
    """Login SSO gagal; pesan berisi alasannya."""


def normalize_username(username):
    return username.strip().lower()


def get_service_url(request):
    force_https = getattr(settings, "SSO_UI_FORCE_SERVICE_HTTPS", False)
    protocol = "https" if (request.is_secure() or force_https) else "http"
    return urlunparse((protocol, request.get_host(), request.path, "", "", ""))


def get_cas_client(service_url):
    server_url = getattr(settings, "SSO_UI_URL", "https://sso.ui.ac.id/cas2/")
    session = requests.Session()
    session.headers.update(BROWSER_HEADERS)
    return CASClient(
        version=2,
        service_url=service_url,
        server_url=server_url,
        verify_ssl_certificate=getattr(settings, "SSO_UI_VERIFY_SSL", True),
        session=session,
    )


@lru_cache(maxsize=1)
def _load_additional_info():
    with open(ADDITIONAL_INFO_FILE, encoding="utf-8") as fd:
        return json.load(fd)


def get_additional_info(kd_org):
    if not kd_org:
        return None
    return _load_additional_info().get(kd_org)


def explain_error(reason):
    r = reason.upper()
    if "SSL" in r or "CERTIFICATE" in r:
        return "Masalah sertifikat SSL. Coba set SSO_UI_VERIFY_SSL = False di settings.py (hanya di laptop)."
    if "INVALID_TICKET" in r:
        return "Tiket terpakai/kedaluwarsa. Mulai lagi dari tombol Login, jangan refresh atau pakai Back."
    if "INVALID_SERVICE" in r or "UNAUTHORIZED_SERVICE" in r:
        return "Alamat website perlu didaftarkan ke SSO UI."
    if "CONNECTION" in r or "TIMEOUT" in r:
        return "Laptop tidak bisa menghubungi sso.ui.ac.id. Cek internet."
    if "TIDAK DIKENAL" in r or "KOSONG" in r:
        return "Jawaban SSO UI tidak seperti biasa. Kirim isi Jawaban di atas untuk dicek."
    return "Mulai lagi dari tombol Login. Kalau tetap gagal, kirim pesan ini untuk dicek."


def _parse_response(text):
    fail = re.search(r"authenticationFailure[^>]*code=['\"]?([A-Z_]+)", text)
    if fail:
        return None, {"_failure_code": fail.group(1)}
    if "authenticationSuccess" not in text:
        return None, None
    user = re.search(r"<(?:cas:)?user>\s*(.*?)\s*</(?:cas:)?user>", text, re.S)
    if not user:
        return None, None
    username = html.unescape(user.group(1)).strip()
    attributes = {}
    block = re.search(r"<(?:cas:)?attributes>(.*?)</(?:cas:)?attributes>", text, re.S)
    scope = block.group(1) if block else text
    for tag, val in re.findall(r"<(?:cas:)?([\w\-]+)>(.*?)</(?:cas:)?\1>", scope, re.S):
        if tag in ("user", "attributes"):
            continue
        attributes[tag] = html.unescape(val).strip()
    return username, attributes


def verify_ticket(ticket, service_url):
    client = get_cas_client(service_url)
    try:
        raw = client.get_verification_response(ticket)
    except Exception as exc:
        raise SSOError(f"Tidak bisa menghubungi SSO UI: {type(exc).__name__}: {exc}") from exc

    text = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
    username, attributes = _parse_response(text)

    if not username:
        code = (attributes or {}).get("_failure_code")
        reason = f"SSO UI menolak tiket ({code})" if code else "Jawaban SSO UI tidak dikenal/kosong"
        oneline = " ".join(text.split())
        logger.warning("[SSO UI] %s | service=%s | jawaban: %s", reason, service_url, oneline[:800])
        raise SSOError(f"{reason}. Jawaban: {oneline[:250]}")

    extra = get_additional_info(attributes.get("kd_org"))
    if extra:
        attributes.update(extra)
    return {"username": normalize_username(username), "attributes": attributes}
