from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_profile_scele_ical_url_profile_scele_last_sync"),
    ]

    operations = [
        migrations.AddField(
            model_name="jadwal",
            name="selesai_pada",
            field=models.DateTimeField(blank=True, null=True, verbose_name="selesai pada"),
        ),
    ]
