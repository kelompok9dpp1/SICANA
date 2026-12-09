from django.conf import settings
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
