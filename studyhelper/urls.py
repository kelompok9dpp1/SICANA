from django.contrib import admin
from django.urls import include, path

from . import impor, views

urlpatterns = [
    path("", views.home, name="home"),
    path("masuk/sso/", views.masuk_sso, name="masuk_sso"),
    path("masuk/google/", views.masuk_google, name="masuk_google"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("jadwal/impor/", impor.impor_kalender, name="impor_kalender"),
    path("scele/sinkron/", impor.sinkron_sekarang, name="sinkron_scele"),
    path("scele/putus/", impor.putus_scele, name="putus_scele"),
    path("jadwal/tambah/", views.jadwal_tambah, name="jadwal_tambah"),
    path("jadwal/<int:pk>/edit/", views.jadwal_edit, name="jadwal_edit"),
    path("jadwal/<int:pk>/hapus/", views.jadwal_hapus, name="jadwal_hapus"),
    path("jadwal/<int:pk>/selesai/", views.jadwal_selesai, name="jadwal_selesai"),
    path("asistensi/tambah/", views.asistensi_tambah, name="asistensi_tambah"),
    path("asistensi/<int:pk>/edit/", views.asistensi_edit, name="asistensi_edit"),
    path("asistensi/<int:pk>/hapus/", views.asistensi_hapus, name="asistensi_hapus"),
    path("accounts/", include("accounts.urls")),
    path("admin/", admin.site.urls),
]
