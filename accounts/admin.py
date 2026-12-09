from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("nama", "npm", "user", "role", "faculty", "study_program", "updated_at")
    search_fields = ("nama", "npm", "user__username")
    list_filter = ("role", "faculty")
