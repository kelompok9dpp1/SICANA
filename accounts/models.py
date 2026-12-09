from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Profile(models.Model):
    """Data tambahan dari SSO UI untuk tiap user."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    nama = models.CharField(max_length=255, blank=True)
    npm = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=50, blank=True)
    kd_org = models.CharField("kode organisasi", max_length=20, blank=True)
    faculty = models.CharField("fakultas", max_length=100, blank=True)
    study_program = models.CharField("program studi", max_length=150, blank=True)
    educational_program = models.CharField("jenjang", max_length=150, blank=True)
    is_asdos = models.BooleanField(
        "asdos", default=False,
        help_text="Centang kalau orang ini asisten dosen. Hanya akun yang dicentang yang bisa masuk sebagai Asdos.",
    )
    scele_ical_url = models.TextField("link kalender SCELE", blank=True)
    scele_last_sync = models.DateTimeField("terakhir sinkron SCELE", null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.nama or self.user.username} ({self.npm or '-'})"


class Jadwal(models.Model):
    """Satu item jadwal / reminder milik seorang user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="jadwal",
    )
    judul = models.CharField("judul", max_length=200)
    mata_kuliah = models.CharField("mata kuliah", max_length=120, blank=True)
    tanggal = models.DateField("tanggal")
    waktu = models.TimeField("waktu", null=True, blank=True)
    lokasi = models.CharField("lokasi", max_length=160, blank=True)
    catatan = models.TextField("catatan", blank=True)
    sumber_uid = models.CharField("ID sumber impor", max_length=255, blank=True, db_index=True)
    selesai_pada = models.DateTimeField("selesai pada", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["tanggal", "waktu"]

    def __str__(self):
        return f"{self.judul} ({self.tanggal})"

    @property
    def selesai(self):
        return self.selesai_pada is not None

    def sisa_hari(self):
        """Berapa hari lagi dari hari ini. Negatif berarti sudah lewat."""
        return (self.tanggal - timezone.localdate()).days

    def status(self):
        """Warna reminder: <=3 hari merah, <=5 hari kuning, >5 hari hijau."""
        d = self.sisa_hari()
        if d < 0:
            return "lewat"
        if d <= 3:
            return "merah"
        if d <= 5:
            return "kuning"
        return "hijau"

    def label_sisa(self):
        d = self.sisa_hari()
        if d < 0:
            return f"Lewat {abs(d)} hari"
        if d == 0:
            return "Hari ini"
        if d == 1:
            return "Besok"
        return f"{d} hari lagi"


class MataKuliahScele(models.Model):
    """
    Mata kuliah yang pernah terlihat di kalender SCELE seorang user.
    Diisi tiap sinkron/impor dan tidak ikut terhapus saat jadwalnya dihapus,
    jadi asistensi mata kuliah itu tetap muncul di kalendernya.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mata_kuliah_scele")
    nama = models.CharField("nama mata kuliah", max_length=120)
    terakhir_dilihat = models.DateTimeField("terakhir terlihat di SCELE", auto_now=True)

    class Meta:
        ordering = ["nama"]
        verbose_name = "mata kuliah SCELE"
        verbose_name_plural = "mata kuliah SCELE"
        constraints = [models.UniqueConstraint(fields=["user", "nama"], name="mk_scele_unik_per_user")]

    def __str__(self):
        return f"{self.nama} ({self.user})"

    @staticmethod
    def rapikan(nama):
        return " ".join((nama or "").split())[:120]


class Asistensi(models.Model):
    """
    Jadwal asistensi yang diisi manual oleh asdos.
    Sengaja tabel terpisah dari Jadwal: sinkron SCELE hanya menyentuh Jadwal,
    jadi data di sini tidak pernah tertimpa saat sync.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="asistensi")
    judul = models.CharField("judul", max_length=200)
    mata_kuliah = models.CharField(
        "mata kuliah", max_length=120, default="",
        help_text="Tulis sama persis seperti nama mata kuliah di SCELE, supaya muncul di kalender mahasiswanya.",
    )
    tanggal = models.DateField("tanggal")
    jam_mulai = models.TimeField("jam mulai")
    jam_selesai = models.TimeField("jam selesai")
    tempat = models.CharField("ruangan / link", max_length=300)
    catatan = models.TextField("catatan", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["tanggal", "jam_mulai"]
        verbose_name_plural = "asistensi"

    def __str__(self):
        return f"{self.judul} ({self.tanggal} {self.jam_mulai:%H:%M})"

    def clean(self):
        if self.jam_mulai and self.jam_selesai and self.jam_selesai <= self.jam_mulai:
            raise ValidationError({"jam_selesai": "Jam selesai harus setelah jam mulai."})

    def tempat_link(self):
        """URL kalau kolom tempat berisi link http(s), supaya bisa diklik. Selain itu string kosong."""
        nilai = self.tempat.strip()
        parts = urlparse(nilai)
        if parts.scheme in ("http", "https") and parts.netloc and " " not in nilai:
            return nilai
        return ""

    def sisa_hari(self):
        return (self.tanggal - timezone.localdate()).days

    def label_sisa(self):
        d = self.sisa_hari()
        if d < 0:
            return f"Lewat {abs(d)} hari"
        if d == 0:
            return "Hari ini"
        if d == 1:
            return "Besok"
        return f"{d} hari lagi"
