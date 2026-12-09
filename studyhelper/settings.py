"""
Settings proyek studyhelper (Django 5.2 LTS / 6.x).

Bagian yang berhubungan dengan SSO UI ditandai dengan komentar "SSO UI".
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Untuk deploy, isi SECRET_KEY lewat environment variable, jangan di-commit.
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-ganti-ini-sebelum-deploy",
)

DEBUG = os.environ.get("DJANGO_DEBUG", "True") == "True"

# Tambahkan domain website kamu di sini saat deploy, mis. "namakamu.pythonanywhere.com"
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",  # app login SSO UI + profil pengguna
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "studyhelper.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "studyhelper.wsgi.application"


# Database: SQLite (file db.sqlite3). Data user SSO disimpan di sini.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}


AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ---------------------------------------------------------------------------
# SSO UI
# ---------------------------------------------------------------------------
# Endpoint CAS SSO UI. Pakai /cas2/ supaya dapat info tambahan (fakultas, prodi).
SSO_UI_URL = os.environ.get("SSO_UI_URL", "https://sso.ui.ac.id/cas2/")

# True = alamat callback dipaksa pakai https. Nyalakan saat sudah deploy (https).
SSO_UI_FORCE_SERVICE_HTTPS = os.environ.get("SSO_UI_FORCE_SERVICE_HTTPS", "False") == "True"

# Halaman yang tidak bisa dibuka tanpa login akan diarahkan ke sini.
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "dashboard"

STATICFILES_DIRS = [BASE_DIR / 'static']
