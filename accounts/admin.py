from django.contrib import admin

from .models import Asistensi, Jadwal, MataKuliahScele, Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("nama", "npm", "user", "role", "faculty", "study_program", "is_asdos", "updated_at")
    list_editable = ("is_asdos",)
    search_fields = ("nama", "npm", "user__username")
    list_filter = ("role", "faculty", "is_asdos")


@admin.register(Jadwal)
class JadwalAdmin(admin.ModelAdmin):
    list_display = ("judul", "mata_kuliah", "tanggal", "user")
    search_fields = ("judul", "mata_kuliah", "user__username")
    list_filter = ("tanggal",)


@admin.register(MataKuliahScele)
class MataKuliahSceleAdmin(admin.ModelAdmin):
    list_display = ("nama", "user", "terakhir_dilihat")
    search_fields = ("nama", "user__username", "user__profile__nama")


@admin.register(Asistensi)
class AsistensiAdmin(admin.ModelAdmin):
    list_display = ("judul", "mata_kuliah", "tanggal", "jam_mulai", "user")
    search_fields = ("judul", "mata_kuliah", "user__username")
    list_filter = ("tanggal",)
