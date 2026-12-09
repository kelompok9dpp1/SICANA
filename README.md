# SICANA — Jadwal & Reminder Mahasiswa UI

SICANA adalah website pengingat jadwal dan deadline untuk mahasiswa Universitas Indonesia.
Login memakai akun **SSO UI**, lalu tugas dan kuis dari **SCELE** bisa langsung masuk ke kalender,
lengkap dengan warna sisa hari supaya tidak ada deadline yang kelewat.

Proyek tugas kelompok mata kuliah **Dasar-Dasar Pemrograman 1 (DDP1)**.

## Fitur

- **Login SSO UI** — masuk dengan akun UI. SICANA tidak pernah melihat atau menyimpan password;
  password diketik di halaman resmi `sso.ui.ac.id`.
- **Sinkron SCELE** — tempel link kalender SCELE sekali, lalu tugas dan kuis tersinkron otomatis
  setiap membuka dashboard (paling sering tiap 30 menit). Bisa juga impor file `.ics`.
- **Jadwal sendiri (CRUD)** — tambah, edit, dan hapus jadwal di luar SCELE.
- **Warna sisa hari** — merah (≤ 3 hari), kuning (≤ 5 hari), hijau (> 5 hari), abu-abu (lewat).
- **Kalender bulanan dan strip "Minggu ini"** — lihat semua jadwal tanpa pindah halaman.
- **Centang selesai** — tugas yang dicentang pindah ke bagian "Sudah selesai" dan tidak lagi
  dihitung di ringkasan. Sinkron SCELE tidak menghapus centang.
- **Asdos dan jadwal asistensi** — asdos (ditandai admin) bisa mengisi jadwal asistensi, termasuk
  link Zoom. Asistensi otomatis muncul di kalender mahasiswa yang mata kuliah SCELE-nya sama,
  jadi info asistensi tidak lagi tenggelam di Discord.
- **Kapi** — maskot pixel yang ekspresinya ikut kondisi tugas: normal, panik kalau ada yang
  mendesak, atau ngantuk kalau minggu ini kosong.
- **Tampilan responsif** — nyaman di laptop dan HP, dengan gaya neobrutalism.

## Teknologi

- Python 3 dan Django
- `python-cas` untuk login SSO UI (CAS)
- SQLite sebagai database lokal

## Cara menjalankan

Pastikan **Python 3** sudah terpasang. Lalu, di terminal, dari folder proyek ini:

**macOS / Linux**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

**Windows**

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Kalau di Windows muncul error *"running scripts is disabled"*, jalankan sekali
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, jawab `Y`, lalu ulangi baris kedua.

Buka **http://127.0.0.1:8000** di browser, lalu login dengan SSO UI.

### Menyambungkan SCELE

1. Di SCELE, buka **Calendar › Export calendar › Get calendar URL**, lalu salin link-nya.
2. Di dashboard SICANA, klik **Sambungkan SCELE**, tempel link, lalu klik **Sambungkan**.

Link kalender SCELE bersifat pribadi. Link itu hanya tersimpan di database lokal
masing-masing dan tidak ikut terunggah ke GitHub.

### Menjadikan akun sebagai asdos

Tidak ada form pendaftaran asdos. Peran asdos diberikan oleh admin dengan mencentang
akun SSO yang sudah ada.

1. **Login SSO sekali** dengan akun yang ingin dijadikan asdos, supaya akunnya tercatat
   di database. Setelah itu keluar.
2. **Buat akun admin** (cukup sekali):

   ```bash
   python manage.py createsuperuser
   ```
Password tidak terlihat saat diketik, itu normal. Kalau lupa password, reset dengan
python manage.py changepassword <username-admin>.

3. Centang asdos. Buka http://127.0.0.1:8000/admin, login dengan akun admin,
masuk ke Profiles, centang kolom asdos pada akun tersebut, lalu klik Save.

4. Masuk sebagai asdos. Di halaman masuk SSO, klik "Masuk sebagai asdos →". Kalau berhasil, dashboard menampilkan label Mode Asdos dan form jadwal asistensi.

### Menjalankan tes

```bash
python manage.py test accounts
```

## Struktur folder

```
accounts/      login SSO UI, peran asdos, model Profile, Jadwal, Asistensi, migrasi, tes
studyhelper/   pengaturan Django, halaman dashboard, sinkron SCELE (impor.py)
templates/     tampilan HTML (halaman masuk, dashboard, form jadwal)
static/        gambar (logo UI)
manage.py      perintah Django
```

## Kelompok 9 — Asdos NDL

| Nama | NPM | Kontribusi |
|---|---|---|
| Muhammad Syaugi | 2606888225 | Inti aplikasi (backend dan logika jadwal) |
| Achmad Mayqi Alhazimi | 2606747973 | Login lanjutan, peran asdos, dan jadwal asistensi |
| Nadya Syifa Alqisth | 2606859856 | UI/UX: desain neobrutalism, dashboard, halaman masuk, maskot Kapi |
