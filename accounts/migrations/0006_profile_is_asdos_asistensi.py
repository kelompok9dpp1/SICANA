import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    """Fitur asdos (dibuat Mayqi): tanda is_asdos di Profile + tabel Asistensi."""

    dependencies = [
        ("accounts", "0005_jadwal_selesai_pada"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="is_asdos",
            field=models.BooleanField(
                default=False,
                help_text="Centang kalau orang ini asisten dosen. Hanya akun yang dicentang yang bisa masuk sebagai Asdos.",
                verbose_name="asdos",
            ),
        ),
        migrations.CreateModel(
            name="Asistensi",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("judul", models.CharField(max_length=200, verbose_name="judul")),
                ("mata_kuliah", models.CharField(
                    default="", max_length=120, verbose_name="mata kuliah",
                    help_text="Tulis sama persis seperti nama mata kuliah di SCELE, supaya muncul di kalender mahasiswanya.",
                )),
                ("tanggal", models.DateField(verbose_name="tanggal")),
                ("jam_mulai", models.TimeField(verbose_name="jam mulai")),
                ("jam_selesai", models.TimeField(verbose_name="jam selesai")),
                ("tempat", models.CharField(max_length=300, verbose_name="ruangan / link")),
                ("catatan", models.TextField(blank=True, verbose_name="catatan")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE, related_name="asistensi", to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"verbose_name_plural": "asistensi", "ordering": ["tanggal", "jam_mulai"]},
        ),
    ]
