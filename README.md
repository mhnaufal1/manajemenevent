# 🎓 UMC Campus Event Management System

## 📌 Apa Itu Sistem Ini?

Sistem ini adalah **platform manajemen event kampus** yang memungkinkan:
- **Admin/Panitia** membuat, mengelola, dan memonitor event kampus (seminar, workshop, lomba, dll)
- **Mahasiswa** mencari, mendaftar, dan mengikuti event kampus

> **Analogi sederhana:** Bayangkan seperti **Eventbrite/Loket.com versi kampus**.
> Admin membuat event → Mahasiswa mendaftar → Admin approve → Mahasiswa dapat tiket QR → Datang ke event → Check-in → Selesai → Beri rating.

---

## 👥 Siapa Saja yang Menggunakan Sistem Ini?

Sistem ini memiliki **3 role (peran)**:

| Role | Siapa? | Tugas Utama |
|------|--------|-------------|
| **Super Admin** | IT Kampus | Mengelola semua user, backup database |
| **Admin / Panitia** | Panitia Event / BEM / UKM | Membuat event, approve peserta, kelola kehadiran |
| **Mahasiswa** | Peserta Event | Mencari event, mendaftar, hadir, beri feedback |

---

## 🔄 Alur Lengkap Sistem (Step by Step)

### Fase 1: Registrasi & Login

```
┌─────────────────────────────────────────────────────┐
│                   REGISTRASI                         │
│                                                     │
│  1. Buka website → Klik "Register"                  │
│  2. Isi nama, email, password                       │
│  3. Pilih role:                                     │
│     • Admin / Panitia → untuk membuat event         │
│     • Mahasiswa → untuk mendaftar event             │
│  4. Klik "Daftar"                                   │
│  5. Redirect ke halaman Login                       │
│  6. Login dengan email & password                   │
│  7. Masuk ke Dashboard sesuai role                  │
└─────────────────────────────────────────────────────┘
```

---

### Fase 2: Admin Membuat Event

```
┌─────────────────────────────────────────────────────┐
│              ADMIN MEMBUAT EVENT                     │
│                                                     │
│  1. Login sebagai Admin                             │
│  2. Masuk ke Dashboard Admin                        │
│  3. Klik "Create Event" di sidebar                  │
│  4. Isi form:                                       │
│     • Judul event (misal: "Seminar AI 2026")        │
│     • Deskripsi                                     │
│     • Kategori (Seminar/Workshop/Lomba/Sosial)      │
│     • Tanggal mulai & selesai                       │
│     • Lokasi                                        │
│     • Kuota peserta (misal: 100 orang)              │
│     • Upload poster event                           │
│     • Status: Published / Draft                     │
│  5. Klik "Simpan Event"                             │
│  6. Event muncul di halaman "All Events"            │
│  7. Jika status "Published" → Mahasiswa bisa lihat  │
└─────────────────────────────────────────────────────┘
```

---

### Fase 3: Mahasiswa Mendaftar Event

```
┌─────────────────────────────────────────────────────┐
│           MAHASISWA MENDAFTAR EVENT                  │
│                                                     │
│  1. Login sebagai Mahasiswa                         │
│  2. Masuk ke Dashboard Mahasiswa                    │
│  3. Klik "Browse Events" di sidebar                 │
│  4. Lihat daftar event yang tersedia:               │
│     • Filter berdasarkan: kategori, status, sorting │
│     • Lihat poster, tanggal, lokasi, sisa kuota     │
│  5. Klik "Detail" untuk lihat info lengkap          │
│  6. Klik "Daftar Sekarang"                          │
│                                                     │
│  ⚠️  Sistem akan cek:                               │
│     • Sudah pernah daftar? → Tolak (tidak boleh 2x) │
│     • Kuota penuh? → Tolak (tombol disabled)        │
│     • Event sudah selesai? → Tidak bisa daftar      │
│                                                     │
│  7. Jika valid → Status pendaftaran = "PENDING" ⏳  │
│  8. Menunggu approval dari Admin                    │
└─────────────────────────────────────────────────────┘
```

---

### Fase 4: Admin Approve/Reject Peserta

```
┌─────────────────────────────────────────────────────┐
│           ADMIN APPROVE PESERTA                      │
│                                                     │
│  1. Admin buka halaman "Participants"               │
│  2. Lihat daftar mahasiswa yang mendaftar           │
│  3. Filter berdasarkan: event, status, nama         │
│  4. Untuk setiap pendaftar, Admin bisa:             │
│                                                     │
│     ✅ APPROVE  → Peserta diterima                  │
│        • Kuota event berkurang 1                    │
│        • Mahasiswa dapat tiket QR                   │
│                                                     │
│     ❌ REJECT   → Peserta ditolak                   │
│        • Kuota tidak berubah                        │
│        • Mahasiswa tidak dapat tiket                │
│                                                     │
│  5. Status berubah di halaman mahasiswa             │
└─────────────────────────────────────────────────────┘
```

---

### Fase 5: Mahasiswa Mendapat Tiket QR

```
┌─────────────────────────────────────────────────────┐
│             MAHASISWA DAPAT TIKET                    │
│                                                     │
│  Setelah di-APPROVE:                                │
│                                                     │
│  1. Buka "My Tickets" di sidebar                    │
│  2. Lihat tiket dengan QR Code unik                 │
│  3. Tiket berisi:                                   │
│     • Nama peserta                                  │
│     • Nama event                                    │
│     • Tanggal & lokasi                              │
│     • QR Code (berisi: registration ID + user ID)   │
│  4. Bisa download QR Code sebagai gambar PNG        │
│  5. Bawa QR Code saat datang ke event               │
└─────────────────────────────────────────────────────┘
```

---

### Fase 6: Hari-H Event (Check-in Kehadiran)

```
┌─────────────────────────────────────────────────────┐
│              CHECK-IN KEHADIRAN                      │
│                                                     │
│  Saat hari event:                                   │
│                                                     │
│  1. Admin buka halaman "Attendance"                 │
│  2. Pilih event yang sedang berlangsung             │
│  3. Lihat daftar peserta yang sudah approved        │
│  4. Untuk setiap peserta yang datang:               │
│     • Klik tombol "Check-in" ✅                     │
│     • Atau scan QR Code peserta                     │
│  5. Status berubah: "Belum Hadir" → "Hadir"        │
│  6. Waktu check-in tercatat otomatis                │
│                                                     │
│  📊 Admin bisa lihat:                               │
│     • Total approved vs yang hadir                  │
│     • Persentase kehadiran                          │
│     • QR Code event untuk ditampilkan di layar      │
└─────────────────────────────────────────────────────┘
```

---

### Fase 7: Setelah Event Selesai

```
┌─────────────────────────────────────────────────────┐
│           SETELAH EVENT SELESAI                      │
│                                                     │
│  Untuk MAHASISWA:                                   │
│  1. Lihat riwayat kehadiran di "Attendance History" │
│  2. Beri rating ⭐ (1-5 bintang) + komentar         │
│     di halaman "Feedback & Rating"                  │
│  3. Rating hanya bisa diberikan jika:               │
│     • Event sudah selesai                           │
│     • Mahasiswa sudah hadir (ada check-in)          │
│                                                     │
│  Untuk ADMIN:                                       │
│  1. Lihat Reports → Laporan lengkap event           │
│  2. Lihat Analytics → Grafik dan tren               │
│  3. Upload dokumentasi foto event                   │
│  4. Lihat rating & feedback dari peserta            │
└─────────────────────────────────────────────────────┘
```

---

## 🗺️ Diagram Alur Keseluruhan

```
     ┌──────────┐
     │ Register │
     └────┬─────┘
          │
     ┌────▼─────┐
     │  Login   │
     └────┬─────┘
          │
    ┌─────┴──────┐
    │            │
┌───▼───┐  ┌────▼─────┐
│ ADMIN │  │MAHASISWA │
└───┬───┘  └────┬─────┘
    │           │
    │     ┌─────▼──────┐
    │     │Browse Event│
    │     └─────┬──────┘
    │           │
┌───▼────┐ ┌───▼─────┐
│ Create │ │ Daftar  │
│ Event  │ │ Event   │
└───┬────┘ └───┬─────┘
    │          │ status: PENDING
    │     ┌────▼──────┐
    └────►│ Approve / │
          │ Reject    │
          └────┬──────┘
               │ status: APPROVED
          ┌────▼──────┐
          │ Dapat     │
          │ Tiket QR  │
          └────┬──────┘
               │
          ┌────▼──────┐
          │ Hari-H    │
          │ Check-in  │
          └────┬──────┘
               │
          ┌────▼──────┐
          │ Selesai   │
          │ Feedback  │
          └───────────┘
```

---

## 🖥️ Halaman-Halaman dalam Sistem

### 👨‍💼 Halaman Admin (Sidebar)

| Menu | Fungsi |
|------|--------|
| **Dashboard** | Lihat statistik: total event, peserta, upcoming, kuota. 4 grafik interaktif. |
| **Events → All Events** | Daftar semua event + filter + search. Aksi: view, edit, duplicate, close, delete. |
| **Events → Create Event** | Form buat event baru (judul, deskripsi, tanggal, lokasi, kuota, poster, kategori). |
| **Events → Categories** | Kelola kategori event (Seminar, Workshop, Lomba, Sosial). Bisa tambah/hapus. |
| **Events → Documentation** | Upload foto dokumentasi event. Gallery dengan filter per-event. |
| **Participants** | Lihat semua pendaftar. Filter per event/status. Approve/Reject pendaftar. |
| **Attendance** | Pilih event → lihat daftar hadir. Manual check-in. Generate QR. Statistik kehadiran. |
| **Reports** | Laporan event (total reg, approved, pending, rejected). Laporan kehadiran + progress bar. |
| **Analytics** | 5 grafik: event terpopuler, peserta per kategori, tren pertumbuhan, tren pendaftaran, kuota. |
| **Media & Poster** | Upload/replace poster event. Gallery poster. |
| **Notifications** | Notifikasi sistem. |
| **Profile** | Edit nama, email, foto, password. |
| **Backup DB** | Backup database MySQL. |

### 👨‍🎓 Halaman Mahasiswa (Sidebar)

| Menu | Fungsi |
|------|--------|
| **Dashboard** | 4 stat cards (total diikuti, upcoming, selesai, kehadiran%). 3 grafik. Next event banner. |
| **Browse Events** | Cari event. Filter: kategori, status, sorting. Kartu event + poster + kuota. Daftar event. |
| **My Registrations** | Daftar pendaftaran. Status badge (pending/approved/rejected). Batalkan pendaftaran. |
| **My Tickets** | Tiket QR Code untuk event yang sudah approved. Download QR. |
| **Attendance History** | Riwayat kehadiran. Statistik + grafik. |
| **Notifications** | Notifikasi personal. Tandai sudah dibaca. |
| **Feedback & Rating** | Beri rating bintang (1-5) + komentar untuk event yang sudah dihadiri. |
| **Profile** | Edit profil, upload foto, ganti password, lihat riwayat aktivitas. |

---

## 📊 Database (Tabel-Tabel)

```
┌──────────────┐    ┌──────────────┐    ┌────────────────┐
│    users     │    │    events    │    │ registrations  │
├──────────────┤    ├──────────────┤    ├────────────────┤
│ id           │◄──┐│ id           │◄──┐│ id             │
│ name         │   ││ title        │   ││ user_id ──────►│users
│ email        │   ││ description  │   ││ event_id ─────►│events
│ password     │   ││ category     │   ││ status         │
│ role         │   ││ date         │   ││  (pending/     │
│ photo        │   ││ end_date     │   ││   approved/    │
│ is_active    │   ││ location     │   ││   rejected/    │
│ created_at   │   ││ quota        │   ││   cancelled)   │
└──────────────┘   ││ remaining_   │   ││ registered_at  │
                   ││   quota      │   │└────────────────┘
                   ││ poster       │   │
                   ││ status       │   │ ┌──────────────┐
                   ││ created_by──►│   │ │  attendance   │
                   ││ created_at   │   │ ├──────────────┤
                   │└──────────────┘   │ │ id           │
                   │                   └─│ registration_│
                   │                     │   id         │
                   │                     │ checkin_time │
                   │                     └──────────────┘
                   │
                   │ ┌──────────────────┐  ┌──────────────────┐
                   │ │ event_feedback   │  │ event_categories │
                   │ ├──────────────────┤  ├──────────────────┤
                   │ │ id               │  │ id               │
                   └─│ event_id         │  │ name             │
                     │ user_id          │  │ description      │
                     │ rating (1-5)     │  │ color            │
                     │ comment          │  └──────────────────┘
                     │ created_at       │
                     └──────────────────┘
```

**Relasi utama:**
- 1 User bisa mendaftar ke banyak Event (melalui tabel `registrations`)
- 1 Event bisa punya banyak pendaftar
- 1 Registration bisa punya 1 Attendance (check-in)
- 1 Event bisa punya banyak Feedback dari berbagai user

---

## 🛡️ Keamanan

| Fitur | Detail |
|-------|--------|
| **Password** | Di-hash menggunakan bcrypt (tidak disimpan plain text) |
| **Role Access** | Mahasiswa tidak bisa akses halaman Admin, dan sebaliknya |
| **Data Isolation** | Mahasiswa hanya bisa lihat data miliknya sendiri |
| **Duplicate Check** | Tidak bisa mendaftar 2x ke event yang sama |
| **Quota Check** | Validasi kuota sebelum pendaftaran diterima |
| **File Upload** | Validasi ekstensi file (hanya gambar). Max 16MB |

---

## 🚀 Cara Menjalankan

### 1. Install Dependencies
```bash
pip install flask flask-mysqldb flask-bcrypt flask-login python-dotenv qrcode[pil]
```

### 2. Setup Database
```bash
# Buat database di MySQL
mysql -u root -p < database.sql

# Jalankan migrasi (tambah tabel baru)
python migrate_db.py
```

### 3. Setup Environment (.env)
```env
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=ucm_event_system
SECRET_KEY=your-secret-key
```

### 4. Jalankan Aplikasi
```bash
python app.py
```
Buka browser → `http://127.0.0.1:5000`

### 5. Mulai Menggunakan
1. **Register** sebagai Admin → Buat beberapa event
2. **Register** sebagai Mahasiswa → Daftar ke event
3. Admin **Approve** pendaftaran
4. Mahasiswa lihat **Tiket QR**
5. Admin **Check-in** kehadiran
6. Mahasiswa beri **Rating & Feedback**

---

## 📁 Struktur Project

```
manajementevent_3/
├── app.py                  # Entry point aplikasi Flask
├── config.py               # Konfigurasi database & app
├── extensions.py           # Flask extensions (MySQL, Bcrypt)
├── database.sql            # Schema database awal
├── migrate_db.py           # Migration script
├── .env                    # Environment variables
│
├── routes/                 # Backend routes (logic)
│   ├── auth.py             # Login, Register, Logout
│   ├── organizer.py        # Semua fitur Admin (25+ routes)
│   ├── student.py          # Semua fitur Mahasiswa (15+ routes)
│   └── super_admin.py      # Fitur Super Admin
│
├── templates/              # Frontend HTML (Jinja2)
│   ├── base.html           # Layout utama + sidebar
│   ├── auth/
│   │   ├── login.html
│   │   └── register.html
│   ├── organizer/          # 14 template Admin
│   │   ├── dashboard.html
│   │   ├── all_events.html
│   │   ├── event_detail.html
│   │   ├── event_form.html
│   │   ├── event_edit.html
│   │   ├── categories.html
│   │   ├── documentation.html
│   │   ├── participants_all.html
│   │   ├── attendance.html
│   │   ├── reports.html
│   │   ├── analytics.html
│   │   ├── media.html
│   │   ├── notifications.html
│   │   └── profile.html
│   └── student/            # 10 template Mahasiswa
│       ├── dashboard.html
│       ├── browse_events.html
│       ├── my_registrations.html
│       ├── my_tickets.html
│       ├── attendance_history.html
│       ├── notifications.html
│       ├── feedback.html
│       ├── give_feedback.html
│       ├── event_detail.html
│       └── profile.html
│
└── static/
    ├── css/style.css       # Styling (UMC Red theme)
    └── uploads/            # File uploads
        ├── poster/         # Poster event
        ├── profile/        # Foto profil
        └── documentation/  # Foto dokumentasi
```

---

## 🎨 Desain

- **Warna utama:** UMC Red (`#B22222`)
- **Framework CSS:** Bootstrap 5
- **Icons:** Font Awesome 6
- **Charts:** Chart.js
- **Layout:** Fixed Sidebar + Main Content
- **Responsive:** Mobile-friendly

---

## 📝 Contoh Skenario Penggunaan

### Skenario: Seminar IT UKM Computer Education

1. **Admin** login → buat event "Seminar AI 2026", kuota 100, tanggal 15 Feb
2. **Mahasiswa A** login → browse events → lihat "Seminar AI 2026" → klik "Daftar"
3. Status pendaftaran Mahasiswa A = **Pending** ⏳
4. **Admin** buka Participants → lihat Mahasiswa A → klik **Approve** ✅
5. Kuota berubah: 100 → 99
6. **Mahasiswa A** buka My Tickets → lihat QR Code tiket
7. **Mahasiswa A** download QR Code, bawa ke lokasi seminar
8. Tanggal 15 Feb, **Admin** buka Attendance → pilih event → klik Check-in untuk Mahasiswa A
9. Status kehadiran = **Hadir** ✅
10. Setelah event selesai, **Mahasiswa A** buka Feedback → beri rating ⭐⭐⭐⭐⭐ + komentar
11. **Admin** lihat Reports & Analytics → total peserta, kehadiran, rating
