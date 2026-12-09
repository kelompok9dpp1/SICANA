from datetime import time, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Asistensi, Jadwal, MataKuliahScele, Profile
from accounts.peran import PERAN_SESSION_KEY
from studyhelper.impor import simpan_acara

SSO_PROFILE = {
    "username": "asdos.contoh",
    "attributes": {"nama": "Asdos Contoh", "npm": "2306111111", "peran_user": "mahasiswa"},
}


def fake_verify_ticket(ticket, service_url):
    return SSO_PROFILE


@mock.patch("accounts.sso_ui.verify_ticket", fake_verify_ticket)
class AsdosTests(TestCase):
    def setUp(self):
        self.besok = (timezone.localdate() + timedelta(days=1)).isoformat()

    def masuk(self, sebagai=None):
        url = reverse("accounts:login") + (f"?sebagai={sebagai}" if sebagai else "")
        self.client.get(url)
        return self.client.get(reverse("accounts:login") + "?ticket=ST-valid")

    def tandai_asdos(self):
        user = get_user_model().objects.create(username="asdos.contoh")
        Profile.objects.create(user=user, is_asdos=True)
        return user

    def data_asistensi(self, **ubah):
        data = {"judul": "Asistensi MD1", "mata_kuliah": "Matematika Diskret 1", "tanggal": self.besok, "jam_mulai": "13:00",
                "jam_selesai": "15:00", "tempat": "Ruang 2.2401", "catatan": ""}
        data.update(ubah)
        return data

    # --- login ---------------------------------------------------------------

    def test_login_mahasiswa_tidak_berubah(self):
        r = self.masuk()
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(self.client.session[PERAN_SESSION_KEY], "mahasiswa")
        page = self.client.get(reverse("dashboard"))
        self.assertNotContains(page, "Tambah jadwal asistensi")

    def test_pilih_asdos_tapi_belum_ditandai_admin(self):
        self.masuk("asdos")
        self.assertEqual(self.client.session[PERAN_SESSION_KEY], "mahasiswa")
        page = self.client.get(reverse("dashboard"))
        self.assertContains(page, "belum terdaftar sebagai asdos")
        r = self.client.post(reverse("asistensi_tambah"), self.data_asistensi())
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Asistensi.objects.count(), 0)

    def test_login_asdos_terverifikasi(self):
        self.tandai_asdos()
        self.masuk("asdos")
        self.assertEqual(self.client.session[PERAN_SESSION_KEY], "asdos")
        self.assertTrue(Profile.objects.get(user__username="asdos.contoh").is_asdos)  # login tidak mereset tanda
        page = self.client.get(reverse("dashboard"))
        self.assertContains(page, "Tambah jadwal asistensi")

    # --- hak akses di backend -------------------------------------------------

    def test_asdos_yang_masuk_sebagai_mahasiswa_ditolak(self):
        self.tandai_asdos()
        self.masuk("mahasiswa")
        r = self.client.post(reverse("asistensi_tambah"), self.data_asistensi())
        self.assertEqual(r.status_code, 403)

    def test_akses_dicabut_admin_langsung_berlaku(self):
        user = self.tandai_asdos()
        self.masuk("asdos")
        Profile.objects.filter(user=user).update(is_asdos=False)
        r = self.client.post(reverse("asistensi_tambah"), self.data_asistensi())
        self.assertEqual(r.status_code, 403)

    def test_belum_login_diarahkan_ke_login(self):
        r = self.client.post(reverse("asistensi_tambah"), self.data_asistensi())
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r["Location"].startswith(reverse("accounts:login")))

    def test_tidak_bisa_ubah_asistensi_orang_lain(self):
        lain = get_user_model().objects.create(username="asdos.lain")
        punya_lain = Asistensi.objects.create(user=lain, judul="X", tanggal=timezone.localdate(),
                                              jam_mulai=time(8), jam_selesai=time(9), tempat="R1")
        self.tandai_asdos()
        self.masuk("asdos")
        self.assertEqual(self.client.get(reverse("asistensi_edit", args=[punya_lain.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("asistensi_hapus", args=[punya_lain.pk])).status_code, 404)
        self.assertTrue(Asistensi.objects.filter(pk=punya_lain.pk).exists())

    # --- tambah / edit / hapus -----------------------------------------------

    def test_tambah_edit_hapus(self):
        self.tandai_asdos()
        self.masuk("asdos")

        r = self.client.post(reverse("asistensi_tambah"), self.data_asistensi())
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)
        a = Asistensi.objects.get()
        self.assertEqual(a.user.username, "asdos.contoh")

        page = self.client.get(reverse("asistensi_edit", args=[a.pk]))
        self.assertContains(page, f'value="{self.besok}"')  # tanggal lama tampil di input type=date
        self.assertContains(page, 'value="13:00"')

        r = self.client.post(reverse("asistensi_edit", args=[a.pk]),
                             self.data_asistensi(tempat="https://zoom.us/j/1", mata_kuliah="  Basis   Data "))
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)
        a.refresh_from_db()
        self.assertEqual((a.tempat, a.mata_kuliah), ("https://zoom.us/j/1", "Basis Data"))

        r = self.client.post(reverse("asistensi_hapus", args=[a.pk]))
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(Asistensi.objects.count(), 0)

    def test_hapus_harus_post(self):
        self.tandai_asdos()
        self.masuk("asdos")
        a = Asistensi.objects.create(user=get_user_model().objects.get(username="asdos.contoh"), judul="X",
                                     tanggal=timezone.localdate(), jam_mulai=time(8), jam_selesai=time(9), tempat="R1")
        self.assertEqual(self.client.get(reverse("asistensi_hapus", args=[a.pk])).status_code, 405)

    # --- validasi ------------------------------------------------------------

    def test_jam_selesai_harus_setelah_jam_mulai(self):
        self.tandai_asdos()
        self.masuk("asdos")
        for selesai in ("12:00", "13:00"):
            r = self.client.post(reverse("asistensi_tambah"), self.data_asistensi(jam_selesai=selesai))
            self.assertEqual(r.status_code, 200)
            self.assertContains(r, "Jam selesai harus setelah jam mulai.")
        self.assertEqual(Asistensi.objects.count(), 0)

    def test_field_wajib(self):
        self.tandai_asdos()
        self.masuk("asdos")
        for field in ("judul", "mata_kuliah", "tanggal", "jam_mulai", "jam_selesai", "tempat"):
            r = self.client.post(reverse("asistensi_tambah"), self.data_asistensi(**{field: "  "}))
            self.assertEqual(r.status_code, 200, field)
            self.assertIn(field, r.context["asistensi_form"].errors, field)
        self.assertEqual(Asistensi.objects.count(), 0)

    # --- terpisah dari sinkron SCELE -----------------------------------------

    def test_sinkron_scele_tidak_menyentuh_asistensi(self):
        user = self.tandai_asdos()
        hari = timezone.localdate()
        a = Asistensi.objects.create(user=user, judul="Asistensi MD1", tanggal=hari,
                                     jam_mulai=time(13), jam_selesai=time(15), tempat="Ruang 2.2401")
        ics = (
            "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:1@scele\nSUMMARY:Kuis MD1\n"
            f"DTSTART;VALUE=DATE:{hari:%Y%m%d}\nEND:VEVENT\nEND:VCALENDAR\n"
        )
        simpan_acara(user, ics)
        simpan_acara(user, ics)
        self.assertEqual(Jadwal.objects.filter(user=user).count(), 1)
        self.assertEqual(Asistensi.objects.count(), 1)
        a.refresh_from_db()
        self.assertEqual((a.judul, a.tempat), ("Asistensi MD1", "Ruang 2.2401"))


class AsistensiUntukMahasiswaTests(TestCase):
    """Fitur: mahasiswa melihat asistensi mata kuliah SCELE-nya; link ruangan bisa diklik."""

    def setUp(self):
        User = get_user_model()
        self.asdos = User.objects.create(username="asdos.md")
        Profile.objects.create(user=self.asdos, nama="Budi Asdos", is_asdos=True)
        self.mhs = User.objects.create(username="mhs.contoh")
        self.hari = timezone.localdate()

    def asistensi(self, mata_kuliah, judul="Asistensi", tempat="Ruang 1", user=None):
        return Asistensi.objects.create(user=user or self.asdos, judul=judul, mata_kuliah=mata_kuliah,
                                        tanggal=self.hari, jam_mulai=time(13), jam_selesai=time(15), tempat=tempat)

    def dashboard_mhs(self):
        self.client.force_login(self.mhs)
        return self.client.get(reverse("dashboard"))

    def ikut(self, user, mata_kuliah):
        MataKuliahScele.objects.create(user=user, nama=mata_kuliah)

    def ics(self, *acara):
        """acara: (uid, mata_kuliah, tanggal)"""
        isi = "".join(
            f"BEGIN:VEVENT\nUID:{uid}\nSUMMARY:Tugas {mk}\nCATEGORIES:{mk}\n"
            f"DTSTART;VALUE=DATE:{tgl:%Y%m%d}\nEND:VEVENT\n"
            for uid, mk, tgl in acara
        )
        return f"BEGIN:VCALENDAR\n{isi}END:VCALENDAR\n"

    def test_asistensi_mata_kuliah_scele_tampil(self):
        self.ikut(self.mhs, "Matematika Diskret 1")
        self.asistensi("matematika DISKRET 1", judul="Asis MD1")
        self.asistensi("Basis Data", judul="Asis BD")
        page = self.dashboard_mhs()
        self.assertEqual([a.judul for a in page.context["asistensi_diikuti"]], ["Asis MD1"])
        self.assertContains(page, "Asdos: Budi Asdos")
        self.assertNotContains(page, "/asistensi/")  # mahasiswa tidak dapat tombol Edit

    def test_jadwal_manual_tidak_dipakai_untuk_mencocokkan(self):
        Jadwal.objects.create(user=self.mhs, judul="Catatan", mata_kuliah="Basis Data", tanggal=self.hari)
        self.asistensi("Basis Data")
        self.assertEqual(list(self.dashboard_mhs().context["asistensi_diikuti"]), [])

    def test_tanpa_scele_tidak_ada_asistensi(self):
        self.asistensi("Basis Data")
        self.assertEqual(list(self.dashboard_mhs().context["asistensi_diikuti"]), [])

    def test_sinkron_scele_mencatat_mata_kuliah_dan_asistensi_tampil(self):
        simpan_acara(self.mhs, self.ics(("1@scele", "Kalkulus_1-GSL2027", self.hari)))
        self.asistensi("Kalkulus_1-GSL2027", judul="Asis Kalkulus")
        self.assertEqual([a.judul for a in self.dashboard_mhs().context["asistensi_diikuti"]], ["Asis Kalkulus"])

    def test_jadwal_scele_dihapus_asistensi_tetap_tampil(self):
        simpan_acara(self.mhs, self.ics(("1@scele", "Basis Data", self.hari)))
        self.asistensi("Basis Data", judul="Asis BD")
        Jadwal.objects.filter(user=self.mhs).delete()
        self.assertEqual([a.judul for a in self.dashboard_mhs().context["asistensi_diikuti"]], ["Asis BD"])
        # sinkron berikutnya tidak menghapus mata kuliah yang sudah tercatat
        simpan_acara(self.mhs, self.ics(("9@scele", "Statistika", self.hari)))
        self.assertEqual(set(self.mhs.mata_kuliah_scele.values_list("nama", flat=True)), {"Basis Data", "Statistika"})

    def test_acara_lama_tetap_mencatat_mata_kuliah(self):
        lama = self.hari - timedelta(days=60)
        simpan_acara(self.mhs, self.ics(("1@scele", "Basis Data", lama)))
        self.assertFalse(Jadwal.objects.filter(user=self.mhs).exists())  # acara lama tidak diimpor
        self.asistensi("Basis Data", judul="Asis BD")
        self.assertEqual([a.judul for a in self.dashboard_mhs().context["asistensi_diikuti"]], ["Asis BD"])

    def test_sinkron_berulang_tidak_dobel(self):
        teks = self.ics(("1@scele", "Basis  Data", self.hari), ("2@scele", "Basis Data", self.hari))
        simpan_acara(self.mhs, teks)
        simpan_acara(self.mhs, teks)
        self.assertEqual(list(self.mhs.mata_kuliah_scele.values_list("nama", flat=True)), ["Basis Data"])

    def test_asistensi_sendiri_tidak_dobel(self):
        self.ikut(self.asdos, "Basis Data")
        self.asistensi("Basis Data")
        self.client.force_login(self.asdos)
        page = self.client.get(reverse("dashboard"))
        self.assertEqual(list(page.context["asistensi_diikuti"]), [])

    def test_saran_mata_kuliah_untuk_asdos(self):
        self.ikut(self.asdos, "Basis Data")
        self.asistensi("Matematika Diskret 1")
        self.client.force_login(self.asdos)
        s = self.client.session
        s[PERAN_SESSION_KEY] = "asdos"
        s.save()
        page = self.client.get(reverse("dashboard"))
        self.assertEqual(page.context["saran_mk"], ["Basis Data", "Matematika Diskret 1"])
        self.assertContains(page, '<option value="Basis Data">')

    def test_link_tempat_bisa_diklik(self):
        self.assertEqual(self.asistensi("X", tempat=" https://zoom.us/j/123 ").tempat_link(), "https://zoom.us/j/123")
        self.assertEqual(self.asistensi("X", tempat="http://meet.google.com/abc").tempat_link(), "http://meet.google.com/abc")
        for bukan_link in ("Ruang 2.2401", "javascript:alert(1)", "zoom.us/j/123", "https://zoom.us/j/1 atau R2"):
            self.assertEqual(self.asistensi("X", tempat=bukan_link).tempat_link(), "", bukan_link)

    def test_link_tampil_sebagai_anchor_di_daftar_asdos(self):
        self.asistensi("Basis Data", tempat="https://zoom.us/j/123")
        self.client.force_login(self.asdos)
        s = self.client.session
        s[PERAN_SESSION_KEY] = "asdos"
        s.save()
        page = self.client.get(reverse("dashboard"))
        self.assertContains(page, '<a href="https://zoom.us/j/123" target="_blank" rel="noopener noreferrer">')
