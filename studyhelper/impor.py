import re
from datetime import date, datetime, timedelta, timezone as dt_timezone
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Jadwal, MataKuliahScele, Profile

MAX_BYTES = 2_000_000
SYNC_INTERVAL = timedelta(minutes=30)


def _unfold(text):
    return re.sub(r"\r?\n[ \t]", "", text).replace("\r\n", "\n").replace("\r", "\n")


def _unescape(value):
    return (value.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",")
                 .replace("\\;", ";").replace("\\\\", "\\")).strip()


def _parse_dt(params, value):
    value = value.strip()
    local = timezone.get_current_timezone()
    if "VALUE=DATE" in params.upper() or re.fullmatch(r"\d{8}", value):
        return date(int(value[:4]), int(value[4:6]), int(value[6:8])), None
    dt = datetime.strptime(value.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        dt = dt.replace(tzinfo=dt_timezone.utc)
    else:
        tzid = re.search(r"TZID=([^;:]+)", params)
        try:
            dt = dt.replace(tzinfo=ZoneInfo(tzid.group(1)) if tzid else local)
        except Exception:
            dt = dt.replace(tzinfo=local)
    dt = dt.astimezone(local)
    return dt.date(), dt.time().replace(second=0, microsecond=0)


def parse_ics(text):
    events, cur = [], None
    for line in _unfold(text).split("\n"):
        if line == "BEGIN:VEVENT":
            cur = {}
        elif line == "END:VEVENT":
            if cur is not None and cur.get("tanggal") and cur.get("judul"):
                events.append(cur)
            cur = None
        elif cur is not None and ":" in line:
            head, value = line.split(":", 1)
            name, _, params = head.partition(";")
            name = name.upper()
            if name == "SUMMARY":
                cur["judul"] = _unescape(value)[:200]
            elif name == "DTSTART":
                try:
                    cur["tanggal"], cur["waktu"] = _parse_dt(params, value)
                except ValueError:
                    pass
            elif name == "UID":
                cur["uid"] = value.strip()[:255]
            elif name == "DESCRIPTION":
                cur["catatan"] = re.sub(r"<[^>]+>", "", _unescape(value))[:1000]
            elif name == "CATEGORIES":
                cur["mata_kuliah"] = _unescape(value).split(",")[0][:120]
            elif name == "LOCATION":
                cur["lokasi"] = _unescape(value)[:160]
    return events


def ambil_dari_link(url, timeout=20):
    parts = urlparse(url)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError("Link harus diawali https://")
    resp = requests.get(url, timeout=timeout, stream=True, headers={"User-Agent": "Mozilla/5.0 SICANA"})
    resp.raise_for_status()
    data = resp.raw.read(MAX_BYTES + 1, decode_content=True)
    if len(data) > MAX_BYTES:
        raise ValueError("File kalender terlalu besar")
    return data.decode("utf-8", "replace")


def catat_mata_kuliah(user, nama_nama):
    """Simpan mata kuliah SCELE user. Acara yang sudah lewat pun dihitung: tandanya ia ikut mata kuliah itu."""
    nama_nama = {MataKuliahScele.rapikan(n) for n in nama_nama} - {""}
    if not nama_nama:
        return
    ada = MataKuliahScele.objects.filter(user=user, nama__in=nama_nama)
    sudah = set(ada.values_list("nama", flat=True))
    ada.update(terakhir_dilihat=timezone.now())
    MataKuliahScele.objects.bulk_create(
        [MataKuliahScele(user=user, nama=n) for n in nama_nama - sudah], ignore_conflicts=True,
    )


def simpan_acara(user, text):
    if "BEGIN:VCALENDAR" not in text:
        raise ValueError("Itu bukan file kalender (.ics)")
    batas = timezone.localdate() - timedelta(days=7)
    baru = diperbarui = 0
    events = parse_ics(text)
    catat_mata_kuliah(user, (ev.get("mata_kuliah") for ev in events))
    for ev in events:
        if ev["tanggal"] < batas:
            continue
        data = {k: ev.get(k, "") for k in ("judul", "mata_kuliah", "lokasi", "catatan")}
        data["tanggal"], data["waktu"] = ev["tanggal"], ev.get("waktu")
        uid = ev.get("uid", "")
        obj = Jadwal.objects.filter(user=user, sumber_uid=uid).first() if uid else None
        if obj:
            for k, v in data.items():
                setattr(obj, k, v)
            obj.save()
            diperbarui += 1
        else:
            Jadwal.objects.create(user=user, sumber_uid=uid, **data)
            baru += 1
    return baru, diperbarui


def sinkron_otomatis(user, force=False):
    profile, _ = Profile.objects.get_or_create(user=user)
    if not profile.scele_ical_url:
        return None
    if not force and profile.scele_last_sync and timezone.now() - profile.scele_last_sync < SYNC_INTERVAL:
        return None
    try:
        hasil = simpan_acara(user, ambil_dari_link(profile.scele_ical_url, timeout=8))
    except (requests.RequestException, ValueError):
        return "gagal"
    profile.scele_last_sync = timezone.now()
    profile.save(update_fields=["scele_last_sync"])
    return hasil


@login_required
@require_POST
def impor_kalender(request):
    url = (request.POST.get("url") or "").strip()
    upload = request.FILES.get("file")
    try:
        if upload:
            if upload.size > MAX_BYTES:
                raise ValueError("File kalender terlalu besar")
            baru, diperbarui = simpan_acara(request.user, upload.read().decode("utf-8", "replace"))
        elif url:
            baru, diperbarui = simpan_acara(request.user, ambil_dari_link(url))
            if request.POST.get("simpan") == "1":
                profile, _ = Profile.objects.get_or_create(user=request.user)
                profile.scele_ical_url = url
                profile.scele_last_sync = timezone.now()
                profile.save(update_fields=["scele_ical_url", "scele_last_sync"])
        else:
            raise ValueError("Tempel link kalender SCELE atau pilih file .ics dulu")
    except requests.RequestException:
        messages.error(request, "Link tidak bisa dibuka.")
        return redirect("dashboard")
    except ValueError as exc:
        messages.error(request, f"Impor gagal: {exc}.")
        return redirect("dashboard")

    if baru or diperbarui:
        messages.success(request, f"+{baru} baru, {diperbarui} diperbarui")
    else:
        messages.info(request, "Tidak ada jadwal baru.")
    return redirect("dashboard")


@login_required
@require_POST
def sinkron_sekarang(request):
    hasil = sinkron_otomatis(request.user, force=True)
    if hasil is None:
        messages.info(request, "SCELE belum disambungkan.")
    elif hasil == "gagal":
        messages.error(request, "Sinkron gagal.")
    else:
        messages.success(request, f"Sinkron: +{hasil[0]} baru")
    return redirect("dashboard")


@login_required
@require_POST
def putus_scele(request):
    Profile.objects.filter(user=request.user).update(scele_ical_url="", scele_last_sync=None)
    messages.success(request, "SCELE diputus.")
    return redirect("dashboard")
