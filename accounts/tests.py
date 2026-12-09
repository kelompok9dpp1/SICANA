from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

FAKE_ATTRS = {
    "ldap_cn": "Nadya Contoh",
    "nama": "Nadya Contoh",
    "npm": "2506123456",
    "peran_user": "mahasiswa",
    "kd_org": "01.00.12.01",
}


SUCCESS_XML = """<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">
  <cas:authenticationSuccess>
    <cas:user>Nadya.Contoh</cas:user>
    <cas:attributes>
%s
    </cas:attributes>
  </cas:authenticationSuccess>
</cas:serviceResponse>""" % "\n".join(f"      <cas:{k}>{v}</cas:{k}>" for k, v in FAKE_ATTRS.items())

FAILURE_XML = """<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">
  <cas:authenticationFailure code="INVALID_TICKET">Ticket not recognized</cas:authenticationFailure>
</cas:serviceResponse>"""


def fake_response(self, ticket):
    return (SUCCESS_XML if ticket == "ST-valid" else FAILURE_XML).encode()


@mock.patch("cas.CASClientV2.get_verification_response", fake_response)
class SSOLoginTests(TestCase):
    def test_tanpa_tiket_diarahkan_ke_sso_ui(self):
        r = self.client.get(reverse("accounts:login"))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r["Location"].startswith("https://sso.ui.ac.id/cas2/login?service="))
        self.assertIn("accounts%2Flogin%2F", r["Location"])

    def test_dashboard_butuh_login(self):
        r = self.client.get(reverse("dashboard"))
        self.assertRedirects(r, "/accounts/login/?next=/dashboard/", fetch_redirect_response=False)

    def test_login_menyimpan_user_dan_profil(self):
        r = self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)

        user = get_user_model().objects.get(username="nadya.contoh")
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.first_name, "Nadya")
        self.assertEqual(user.profile.npm, "2506123456")
        self.assertEqual(user.profile.role, "mahasiswa")
        self.assertEqual(user.profile.faculty, "ILMU KOMPUTER")
        self.assertEqual(user.profile.study_program, "Ilmu Komputer (Computer Science)")

        page = self.client.get(reverse("dashboard"))
        self.assertContains(page, "Halo, Nadya")
        self.assertContains(page, "Reminder")

    def test_login_kedua_tidak_membuat_user_ganda(self):
        self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        self.client.post(reverse("accounts:logout"))
        self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_tiket_tidak_valid(self):
        with self.assertLogs("accounts.sso", "WARNING") as log:
            r = self.client.get(reverse("accounts:login") + "?ticket=ST-palsu")
        self.assertIn("INVALID_TICKET", log.output[0])
        self.assertRedirects(r, reverse("home"), fetch_redirect_response=False)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_next_dikembalikan_setelah_login(self):
        self.client.get(reverse("accounts:login") + "?next=/dashboard/")
        r = self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        self.assertRedirects(r, "/dashboard/", fetch_redirect_response=False)

    def test_next_ke_situs_luar_ditolak(self):
        self.client.get(reverse("accounts:login") + "?next=https://evil.example.com/")
        r = self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)

    @override_settings(DEBUG=True)
    def test_alasan_gagal_tampil_di_halaman_saat_debug(self):
        with self.assertLogs("accounts.sso", "WARNING"):
            r = self.client.get(reverse("accounts:login") + "?ticket=ST-palsu", follow=True)
        self.assertContains(r, "INVALID_TICKET")
        self.assertContains(r, "Saran:")

    @override_settings(DEBUG=True)
    def test_saran_untuk_error_ssl(self):
        err = OSError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed")
        with mock.patch("cas.CASClientV2.get_verification_response", side_effect=err):
            with self.assertLogs("accounts.sso", "ERROR"):
                r = self.client.get(reverse("accounts:login") + "?ticket=ST-valid", follow=True)
        self.assertContains(r, "SSO_UI_VERIFY_SSL = False")

    def test_sso_tidak_bisa_dihubungi(self):
        with mock.patch("cas.CASClientV2.get_verification_response", side_effect=OSError("SSL error")):
            with self.assertLogs("accounts.sso", "ERROR") as log:
                r = self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        self.assertRedirects(r, reverse("home"), fetch_redirect_response=False)
        self.assertIn("SSL error", "\n".join(log.output))

    def test_cas_client_mengirim_user_agent_browser(self):
        from accounts import sso_ui
        client = sso_ui.get_cas_client("http://testserver/accounts/login/")
        self.assertIn("Mozilla/5.0", client.session.headers["User-Agent"])

    def test_tetap_masuk_dicentang(self):
        self.client.get(reverse("accounts:login") + "?remember=0&remember=1")
        self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        self.assertFalse(self.client.session.get_expire_at_browser_close())

    def test_tetap_masuk_tidak_dicentang(self):
        self.client.get(reverse("accounts:login") + "?remember=0")
        self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_halaman_depan_punya_dua_pilihan(self):
        r = self.client.get(reverse("home"))
        self.assertContains(r, "Lanjut dengan Google")
        self.assertContains(r, "Masuk dengan SSO UI")
        self.assertContains(r, reverse("masuk_sso"))

    def test_halaman_sso_punya_tombol_dan_remember(self):
        r = self.client.get(reverse("masuk_sso"))
        self.assertContains(r, "MASUK DENGAN SSO UI")
        self.assertContains(r, 'name="remember"')
        self.assertContains(r, reverse("accounts:login"))

    def test_google_belum_aktif(self):
        r = self.client.get(reverse("masuk_google"), follow=True)
        self.assertContains(r, "Google belum aktif")

    def test_depan_saat_sudah_login(self):
        self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        r = self.client.get(reverse("home"))
        self.assertContains(r, "BUKA DASHBOARD")


    def test_xml_rusak_tetap_terbaca(self):
        bad = ("<cas:serviceResponse xmlns:cas='http://www.yale.edu/tp/cas'>"
               "<cas:authenticationSuccess><cas:user>Nadya.Contoh</cas:user>"
               "<cas:attributes><cas:nama>Nadya Contoh</cas:nama>"
               "<cas:npm>2506123456</cas:npm><cas:kd_org>01.00.12.01</cas:kd_org>"
               "<cas:peran_user>mahasiswa</cas:peran_user></cas:attributes>"
               "</cas:authenticationSucces></cas:serviceResponse>")  # tag penutup salah
        with mock.patch("cas.CASClientV2.get_verification_response", return_value=bad.encode()):
            r = self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)
        u = get_user_model().objects.get(username="nadya.contoh")
        self.assertEqual(u.profile.npm, "2506123456")
        self.assertEqual(u.profile.faculty, "ILMU KOMPUTER")

    def test_logout_juga_keluar_dari_sso(self):
        self.client.get(reverse("accounts:login") + "?ticket=ST-valid")
        r = self.client.post(reverse("accounts:logout"))
        self.assertTrue(r["Location"].startswith("https://sso.ui.ac.id/cas2/logout"))
        self.assertNotIn("_auth_user_id", self.client.session)


from datetime import timedelta
from django.utils import timezone
from accounts.models import Jadwal, Profile


class JadwalTests(TestCase):
    def setUp(self):
        self.u = get_user_model().objects.create_user("nadya.contoh")
        self.other = get_user_model().objects.create_user("orang.lain")
        self.client.force_login(self.u)

    def _tgl(self, d):
        return (timezone.localdate() + timedelta(days=d)).isoformat()

    def test_warna_sesuai_sisa_hari(self):
        self.assertEqual(Jadwal(tanggal=timezone.localdate()+timedelta(days=2)).status(), "merah")
        self.assertEqual(Jadwal(tanggal=timezone.localdate()+timedelta(days=3)).status(), "merah")
        self.assertEqual(Jadwal(tanggal=timezone.localdate()+timedelta(days=4)).status(), "kuning")
        self.assertEqual(Jadwal(tanggal=timezone.localdate()+timedelta(days=5)).status(), "kuning")
        self.assertEqual(Jadwal(tanggal=timezone.localdate()+timedelta(days=6)).status(), "hijau")
        self.assertEqual(Jadwal(tanggal=timezone.localdate()-timedelta(days=1)).status(), "lewat")

    def test_tambah_jadwal(self):
        r = self.client.post(reverse("jadwal_tambah"), {"judul": "Kuis MD1", "tanggal": self._tgl(2)})
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(self.u.jadwal.count(), 1)

    def test_edit_dan_hapus(self):
        j = Jadwal.objects.create(user=self.u, judul="A", tanggal=timezone.localdate()+timedelta(days=2))
        self.client.post(reverse("jadwal_edit", args=[j.pk]), {"judul": "B", "tanggal": self._tgl(2)})
        j.refresh_from_db(); self.assertEqual(j.judul, "B")
        self.client.post(reverse("jadwal_hapus", args=[j.pk]))
        self.assertEqual(self.u.jadwal.count(), 0)

    def test_tidak_bisa_sentuh_milik_orang_lain(self):
        j = Jadwal.objects.create(user=self.other, judul="Rahasia", tanggal=timezone.localdate())
        self.assertEqual(self.client.get(reverse("jadwal_edit", args=[j.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("jadwal_hapus", args=[j.pk])).status_code, 404)
        self.assertTrue(Jadwal.objects.filter(pk=j.pk).exists())

    def test_butuh_login(self):
        self.client.logout()
        r = self.client.get(reverse("dashboard"))
        self.assertEqual(r.status_code, 302)

    def test_centang_selesai_dan_batal(self):
        j = Jadwal.objects.create(user=self.u, judul="Kuis", tanggal=timezone.localdate()+timedelta(days=1))
        r = self.client.post(reverse("jadwal_selesai", args=[j.pk]), {"kembali": "semua"})
        self.assertRedirects(r, reverse("dashboard") + "#semua", fetch_redirect_response=False)
        j.refresh_from_db(); self.assertIsNotNone(j.selesai_pada)
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, "Sudah selesai (1)")
        self.client.post(reverse("jadwal_selesai", args=[j.pk]))
        j.refresh_from_db(); self.assertIsNone(j.selesai_pada)

    def test_selesai_kembali_ke_tanggal_yang_dipilih(self):
        j = Jadwal.objects.create(user=self.u, judul="Kuis", tanggal=timezone.localdate())
        r = self.client.post(reverse("jadwal_selesai", args=[j.pk]), {"kembali": "hari", "tgl": "2026-12-10"})
        self.assertEqual(r["Location"], reverse("dashboard") + "?tgl=2026-12-10#hari-panel")
        r = self.client.post(reverse("jadwal_selesai", args=[j.pk]), {"kembali": "jahat", "tgl": "javascript:x"})
        self.assertEqual(r["Location"], reverse("dashboard"))

    def test_selesai_harus_post_dan_milik_sendiri(self):
        j = Jadwal.objects.create(user=self.other, judul="Rahasia", tanggal=timezone.localdate())
        self.assertEqual(self.client.post(reverse("jadwal_selesai", args=[j.pk])).status_code, 404)
        mine = Jadwal.objects.create(user=self.u, judul="A", tanggal=timezone.localdate())
        self.assertEqual(self.client.get(reverse("jadwal_selesai", args=[mine.pk])).status_code, 405)
        j.refresh_from_db(); self.assertIsNone(j.selesai_pada)


from unittest import mock as _mock
from django.core.files.uploadedfile import SimpleUploadedFile

ICS = """BEGIN:VCALENDAR\r
VERSION:2.0\r
BEGIN:VEVENT\r
UID:1001@scele\r
SUMMARY:Latihan Volume Benda is due\r
DESCRIPTION:Kerjakan halaman 26\\, tulis tangan.\r
CATEGORIES:Kalkulus 1\r
DTSTART:{d}T030000Z\r
END:VEVENT\r
BEGIN:VEVENT\r
UID:1002@scele\r
SUMMARY:Kuis lama\r
DTSTART;VALUE=DATE:20200101\r
END:VEVENT\r
END:VCALENDAR\r
"""


class ImporTests(TestCase):
    def setUp(self):
        self.u = get_user_model().objects.create_user("nadya.imp")
        self.client.force_login(self.u)
        self.d = (timezone.localdate() + timedelta(days=2)).strftime("%Y%m%d")

    def _file(self):
        return SimpleUploadedFile("scele.ics", ICS.format(d=self.d).encode(), content_type="text/calendar")

    def test_sinkron_ulang_tidak_menghapus_centang_selesai(self):
        self.client.post(reverse("impor_kalender"), {"file": self._file()})
        j = self.u.jadwal.get()
        self.client.post(reverse("jadwal_selesai", args=[j.pk]))
        self.client.post(reverse("impor_kalender"), {"file": self._file()})
        j.refresh_from_db()
        self.assertEqual(self.u.jadwal.count(), 1)
        self.assertIsNotNone(j.selesai_pada)

    def test_impor_file_dan_tidak_dobel(self):
        self.client.post(reverse("impor_kalender"), {"file": self._file()})
        self.client.post(reverse("impor_kalender"), {"file": self._file()})
        js = self.u.jadwal.all()
        self.assertEqual(js.count(), 1)  # acara lama dilewati, impor ulang tidak dobel
        j = js[0]
        self.assertEqual(j.judul, "Latihan Volume Benda is due")
        self.assertEqual(j.mata_kuliah, "Kalkulus 1")
        self.assertEqual(j.waktu.strftime("%H:%M"), "10:00")  # 03:00 UTC = 10:00 WIB
        self.assertIn("halaman 26, tulis", j.catatan)

    def test_impor_dari_link(self):
        class R:
            status_code = 200
            def raise_for_status(self): pass
            class raw:
                pass
        r = R(); r.raw = _mock.Mock(); r.raw.read.return_value = ICS.format(d=self.d).encode()
        with _mock.patch("studyhelper.impor.requests.get", return_value=r):
            self.client.post(reverse("impor_kalender"), {"url": "https://scele.example/cal.ics"})
        self.assertEqual(self.u.jadwal.count(), 1)

    def test_link_harus_https_dan_isi_harus_kalender(self):
        r = self.client.post(reverse("impor_kalender"), {"url": "http://x.test/a"}, follow=True)
        self.assertContains(r, "https://")
        bad = SimpleUploadedFile("x.ics", b"bukan kalender")
        r = self.client.post(reverse("impor_kalender"), {"file": bad}, follow=True)
        self.assertContains(r, "bukan file kalender")
        self.assertEqual(self.u.jadwal.count(), 0)


ICS2 = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:2002@scele
SUMMARY:Latihan Panjang Kurva is due
CATEGORIES:Kalkulus 1
DTSTART:{d}T030000Z
END:VEVENT
END:VCALENDAR
"""


def _resp(text):
    r = _mock.Mock()
    r.raise_for_status.return_value = None
    r.raw.read.return_value = text.encode()
    return r


class SinkronOtomatisTests(TestCase):
    def setUp(self):
        self.u = get_user_model().objects.create_user("nadya.sync")
        self.client.force_login(self.u)
        self.d = (timezone.localdate() + timedelta(days=2)).strftime("%Y%m%d")
        self.url = "https://scele.example/calendar/export_execute.php?x=1"

    def _sambungkan(self):
        with _mock.patch("studyhelper.impor.requests.get", return_value=_resp(ICS.format(d=self.d))):
            self.client.post(reverse("impor_kalender"), {"url": self.url, "simpan": "1"})

    def test_link_disimpan_dan_sinkron_saat_buka_dashboard(self):
        self._sambungkan()
        self.u.profile.refresh_from_db()
        self.assertEqual(self.u.profile.scele_ical_url, self.url)
        Profile.objects.filter(user=self.u).update(scele_last_sync=timezone.now() - timedelta(hours=2))
        with _mock.patch("studyhelper.impor.requests.get", return_value=_resp(ICS2.format(d=self.d))) as g:
            r = self.client.get(reverse("dashboard"))
        g.assert_called_once()
        self.assertContains(r, "Latihan Panjang Kurva")
        self.assertContains(r, "&#10003; SCELE")
        self.assertEqual(self.u.jadwal.count(), 2)

    def test_tidak_sinkron_kalau_baru_saja(self):
        self._sambungkan()
        with _mock.patch("studyhelper.impor.requests.get") as g:
            self.client.get(reverse("dashboard"))
        g.assert_not_called()

    def test_tanpa_centang_link_tidak_disimpan(self):
        with _mock.patch("studyhelper.impor.requests.get", return_value=_resp(ICS.format(d=self.d))):
            self.client.post(reverse("impor_kalender"), {"url": self.url})
        p, _ = Profile.objects.get_or_create(user=self.u)
        self.assertEqual(p.scele_ical_url, "")

    def test_gagal_sinkron_tetap_tampil(self):
        self._sambungkan()
        Profile.objects.filter(user=self.u).update(scele_last_sync=None)
        import requests as _rq
        with _mock.patch("studyhelper.impor.requests.get", side_effect=_rq.ConnectionError("x")):
            r = self.client.get(reverse("dashboard"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Sinkron SCELE gagal")

    def test_putuskan(self):
        self._sambungkan()
        self.client.post(reverse("putus_scele"))
        self.u.profile.refresh_from_db()
        self.assertEqual(self.u.profile.scele_ical_url, "")
        self.assertEqual(self.u.jadwal.count(), 1)  # jadwal tetap ada

    def test_sinkron_sekarang(self):
        self._sambungkan()
        with _mock.patch("studyhelper.impor.requests.get", return_value=_resp(ICS2.format(d=self.d))):
            r = self.client.post(reverse("sinkron_scele"), follow=True)
        self.assertContains(r, "Sinkron: +1 baru")
