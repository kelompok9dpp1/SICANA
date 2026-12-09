from django.contrib.auth import get_user_model
from django.db import transaction

from .models import Profile


@transaction.atomic
def get_or_create_user_from_sso(sso_profile):
    """
    Simpan / perbarui user di database KITA berdasarkan data dari SSO UI.
    Login pertama -> user baru dibuat. Login berikutnya -> datanya diperbarui.
    """
    User = get_user_model()
    username = sso_profile["username"]
    attrs = sso_profile.get("attributes", {})

    user, created = User.objects.get_or_create(username=username)
    if created:
        # User SSO tidak punya password di website kita; login hanya lewat SSO.
        user.set_unusable_password()

    nama = attrs.get("nama") or attrs.get("ldap_cn") or ""
    if nama:
        parts = nama.split(" ", 1)
        user.first_name = parts[0][:150]
        user.last_name = (parts[1] if len(parts) > 1 else "")[:150]
    user.save()

    profile, _ = Profile.objects.get_or_create(user=user)
    profile.nama = nama
    profile.npm = attrs.get("npm", "") or ""
    profile.role = attrs.get("peran_user", "") or ""
    profile.kd_org = attrs.get("kd_org", "") or ""
    profile.faculty = attrs.get("faculty", "") or ""
    profile.study_program = attrs.get("study_program", "") or ""
    profile.educational_program = attrs.get("educational_program", "") or ""
    profile.save()

    return user, created
