from django import forms
import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Asistensi, Jadwal, Profile
from accounts.peran import asdos_required, sedang_asdos

from .impor import sinkron_otomatis


def home(request):
    return render(request, "home.html")


def masuk_sso(request):
    return render(request, "masuk_sso.html")


def masuk_google(request):
    messages.info(request, "Login dengan Google belum aktif. Untuk sekarang, silakan gunakan Masuk dengan SSO UI.")
    return redirect("home")


class JadwalForm(forms.ModelForm):
    class Meta:
        model = Jadwal
        fields = ["judul", "mata_kuliah", "tanggal", "waktu", "lokasi", "catatan"]
        widgets = {
            "judul": forms.TextInput(attrs={"placeholder": "Kuis MD1"}),
            "mata_kuliah": forms.TextInput(attrs={"placeholder": "MD1"}),
            "tanggal": forms.DateInput(attrs={"type": "date"}),
            "waktu": forms.TimeInput(attrs={"type": "time"}),
            "lokasi": forms.TextInput(attrs={"placeholder": "Ruang / Online"}),
            "catatan": forms.Textarea(attrs={"rows": 2, "placeholder": "Opsional"}),
        }


class AsistensiForm(forms.ModelForm):
    class Meta:
        model = Asistensi
        fields = ["judul", "mata_kuliah", "tanggal", "jam_mulai", "jam_selesai", "tempat", "catatan"]
        widgets = {
            "judul": forms.TextInput(attrs={"placeholder": "Asistensi UTS"}),
            "mata_kuliah": forms.TextInput(attrs={"placeholder": "Sama seperti di SCELE", "list": "mk-list"}),
            # format ISO wajib supaya nilai lama tampil di <input type="date/time"> saat edit
            "tanggal": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "jam_mulai": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "jam_selesai": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "tempat": forms.TextInput(attrs={"placeholder": "Ruang / link Zoom"}),
            "catatan": forms.Textarea(attrs={"rows": 2, "placeholder": "Opsional"}),
        }

    def clean_mata_kuliah(self):
        return " ".join(self.cleaned_data["mata_kuliah"].split())


def _mata_kuliah_scele(user):
    """Nama mata kuliah yang pernah terlihat di kalender SCELE user (tetap ada walau jadwalnya dihapus)."""
    return set(user.mata_kuliah_scele.values_list("nama", flat=True))


def _asistensi_mata_kuliahku(user):
    """Asistensi dari asdos lain yang mata kuliahnya ada di jadwal SCELE user (huruf besar/kecil diabaikan)."""
    nama_mk = _mata_kuliah_scele(user)
    if not nama_mk:
        return Asistensi.objects.none()
    cocok = Q()
    for nama in nama_mk:
        cocok |= Q(mata_kuliah__iexact=nama)
    return Asistensi.objects.filter(cocok).exclude(user=user).select_related("user__profile")


def _saran_mata_kuliah(user):
    """Saran untuk kolom mata kuliah asdos: nama dari SCELE-nya + nama yang sudah dipakai asdos lain."""
    dipakai = Asistensi.objects.exclude(mata_kuliah="").values_list("mata_kuliah", flat=True).distinct()
    return sorted(_mata_kuliah_scele(user) | set(dipakai), key=str.lower)


def _render_dashboard(request, form, asistensi_form=None):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    semua = list(request.user.jadwal.all())
    belum = [j for j in semua if not j.selesai]
    sudah = sorted((j for j in semua if j.selesai), key=lambda j: j.selesai_pada, reverse=True)
    asdos = sedang_asdos(request)
    return render(request, "dashboard.html", {
        "profile": profile, "items": semua, "belum": belum, "sudah": sudah, "form": form,
        "asdos": asdos,
        "asistensi": request.user.asistensi.all() if asdos else [],
        "asistensi_form": (asistensi_form or AsistensiForm()) if asdos else None,
        "asistensi_diikuti": _asistensi_mata_kuliahku(request.user),
        "saran_mk": _saran_mata_kuliah(request.user) if asdos else [],
    })


@login_required
def dashboard(request):
    hasil = sinkron_otomatis(request.user)  # otomatis tiap login / buka halaman (maks. tiap 30 menit)
    if hasil == "gagal":
        messages.error(request, "Sinkron SCELE gagal.")
    elif hasil and hasil[0]:
        messages.success(request, f"+{hasil[0]} dari SCELE")
    return _render_dashboard(request, JadwalForm())


@login_required
@require_POST
def jadwal_tambah(request):
    form = JadwalForm(request.POST)
    if form.is_valid():
        jadwal = form.save(commit=False)
        jadwal.user = request.user
        jadwal.save()
        messages.success(request, "Jadwal ditambahkan.")
        return redirect("dashboard")
    messages.error(request, "Isian belum benar.")
    return _render_dashboard(request, form)


@login_required
@require_POST
def jadwal_selesai(request, pk):
    """Centang / batal centang selesai. Waktu centang disimpan (dipakai juga untuk streak)."""
    jadwal = get_object_or_404(Jadwal, pk=pk, user=request.user)
    jadwal.selesai_pada = None if jadwal.selesai else timezone.now()
    jadwal.save(update_fields=["selesai_pada"])
    url = reverse("dashboard")
    tgl = request.POST.get("tgl", "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", tgl):
        url += "?tgl=" + tgl
    url += {"hari": "#hari-panel", "semua": "#semua"}.get(request.POST.get("kembali"), "")
    return redirect(url)


@login_required
def jadwal_edit(request, pk):
    jadwal = get_object_or_404(Jadwal, pk=pk, user=request.user)
    if request.method == "POST":
        form = JadwalForm(request.POST, instance=jadwal)
        if form.is_valid():
            form.save()
            messages.success(request, "Jadwal diperbarui.")
            return redirect("dashboard")
    else:
        form = JadwalForm(instance=jadwal)
    return render(request, "jadwal_form.html", {"form": form, "jadwal": jadwal})


@login_required
@require_POST
def jadwal_hapus(request, pk):
    jadwal = get_object_or_404(Jadwal, pk=pk, user=request.user)
    jadwal.delete()
    messages.success(request, "Jadwal dihapus.")
    return redirect("dashboard")


# ---- Fitur asdos (Mayqi): asdos mengisi jadwal asistensi ----

@login_required
@asdos_required
@require_POST
def asistensi_tambah(request):
    form = AsistensiForm(request.POST)
    if form.is_valid():
        asistensi = form.save(commit=False)
        asistensi.user = request.user
        asistensi.save()
        messages.success(request, "Asistensi ditambahkan.")
        return redirect("dashboard")
    messages.error(request, "Isian asistensi belum benar.")
    return _render_dashboard(request, JadwalForm(), asistensi_form=form)


@login_required
@asdos_required
def asistensi_edit(request, pk):
    asistensi = get_object_or_404(Asistensi, pk=pk, user=request.user)
    if request.method == "POST":
        form = AsistensiForm(request.POST, instance=asistensi)
        if form.is_valid():
            form.save()
            messages.success(request, "Asistensi diperbarui.")
            return redirect("dashboard")
    else:
        form = AsistensiForm(instance=asistensi)
    return render(request, "asistensi_form.html", {
        "form": form, "asistensi": asistensi, "saran_mk": _saran_mata_kuliah(request.user),
    })


@login_required
@asdos_required
@require_POST
def asistensi_hapus(request, pk):
    asistensi = get_object_or_404(Asistensi, pk=pk, user=request.user)
    asistensi.delete()
    messages.success(request, "Asistensi dihapus.")
    return redirect("dashboard")
