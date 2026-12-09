"""
Peran pengguna: Mahasiswa (default) atau Asdos.

Seseorang dianggap sedang menjadi asdos hanya jika DUA syarat terpenuhi:
1. Saat login ia memilih "Masuk sebagai Asdos" (disimpan di session), dan
2. Admin sudah mencentang Profile.is_asdos untuk akunnya.
Syarat ke-2 dicek ulang ke database di setiap request, jadi kalau admin
mencabut centangnya, aksesnya langsung hilang tanpa perlu logout.
"""

from functools import wraps

from django.core.exceptions import PermissionDenied

from .models import Profile

PERAN_SESSION_KEY = "peran"
MAHASISWA = "mahasiswa"
ASDOS = "asdos"


def sedang_asdos(request):
    if not request.user.is_authenticated or request.session.get(PERAN_SESSION_KEY) != ASDOS:
        return False
    return Profile.objects.filter(user=request.user, is_asdos=True).exists()


def asdos_required(view):
    """Pasang di bawah @login_required. User yang bukan asdos mendapat 403."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not sedang_asdos(request):
            raise PermissionDenied("Halaman ini hanya untuk asdos.")
        return view(request, *args, **kwargs)
    return wrapper
