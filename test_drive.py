from datetime import date, datetime

from database.db import initialize_database, get_connection
from services import (achievement_service as ach, auth_service, challenge_service as cs,
                      dashboard_service as ds, habit_service as hs, journal_service as js,
                      points_service as ps, progress_service as pg)

NOW = datetime(2030, 1, 10, 9, 30)          # Kamis pagi. (1 Jan 2030 = Selasa, 7 Jan = Senin)
NAMA_TES = ("tes_a", "tes_b", "tes_c")


def cek(nama, kondisi):
    print(("LULUS  " if kondisi else "GAGAL  ") + nama)


def hampir(a, b):
    return a is not None and abs(a - b) < 1e-9


def gagal(fungsi, *args, **kwargs):
    try:
        fungsi(*args, **kwargs)
        return False
    except ValueError:
        return True


def hapus_akun_tes():
    conn = get_connection()
    with conn:
        for nama in NAMA_TES:
            conn.execute("DELETE FROM users WHERE username = ?", (nama,))
    conn.close()


def buat_habit(user_id, nama, mulai="2030-01-01", **jadwal):
    habit_id = hs.add_habit(user_id, nama, **jadwal)
    conn = get_connection()
    with conn:
        conn.execute("UPDATE habits SET start_date = ?, schedule_since = ? WHERE id = ?",
                     (mulai, mulai, habit_id))
    conn.close()
    return habit_id


def catat(user_id, habit_id, hari_list):
    conn = get_connection()
    with conn:
        for hari in hari_list:
            conn.execute("INSERT INTO habit_logs (user_id, habit_id, log_date) VALUES (?, ?, ?)",
                         (user_id, habit_id, f"2030-01-{hari:02d}"))
    conn.close()


# ---------- Sapaan & tanggal ----------
cek("Sapaan menurut jam: 0-3 malam, 4-10 pagi, 11-14 siang, 15-17 sore, 18-23 malam",
    [ds.greeting_for(h) for h in (0, 3, 4, 10, 11, 14, 15, 17, 18, 23)] ==
    ["Selamat malam", "Selamat malam", "Selamat pagi", "Selamat pagi", "Selamat siang",
     "Selamat siang", "Selamat sore", "Selamat sore", "Selamat malam", "Selamat malam"])
cek("Tanggal panjang: Kamis, 10 Januari 2030", ds.format_long_date(date(2030, 1, 10)) == "Kamis, 10 Januari 2030")
cek("Tanggal panjang: Selasa, 31 Desember 2030", ds.format_long_date(date(2030, 12, 31)) == "Selasa, 31 Desember 2030")

# ---------- Fungsi baru: ringkasan jurnal (tanggal tetap) ----------
initialize_database()
hapus_akun_tes()
a = auth_service.register_user("tes_a", "sandi12345")
b = auth_service.register_user("tes_b", "sandi12345")
c = auth_service.register_user("tes_c", "sandi12345")

conn = get_connection()
with conn:
    for tgl, judul in [("2029-12-28", "Lama"), ("2030-01-03", "Awal"), ("2030-01-09", "Terbaru")]:
        conn.execute("INSERT INTO journal_entries (user_id, entry_date, title, content, created_at, updated_at) "
                     "VALUES (?, ?, ?, 'isi', 'x', 'x')", (a, tgl, judul))
conn.close()
rj = js.get_summary(a, date(2030, 1, 10))
cek("Ringkasan jurnal: total 3, bulan ini 2, terbaru 'Terbaru' (9 Jan)",
    (rj["total"], rj["this_month"], rj["latest"]["title"], rj["latest"]["entry_date"]) == (3, 2, "Terbaru", "2030-01-09"))
rj0 = js.get_summary(b, date(2030, 1, 10))
cek("Ringkasan jurnal akun kosong: 0, 0, None", (rj0["total"], rj0["this_month"], rj0["latest"]) == (0, 0, None))

# ---------- Data akun A ----------
D = buat_habit(a, "D", category="Education")
S = buat_habit(a, "S", schedule_type="specific_days", days=[0, 2])
W = buat_habit(a, "W", schedule_type="weekly_target", weekly_target=3)
catat(a, D, [7, 8, 9]); catat(a, S, [7, 9]); catat(a, W, [8])

conn = get_connection()
with conn:
    for tipe, kat, jml, tgl in [("income", "Uang Saku", 1_000_000, "2030-01-02"),
                                ("expense", "Food", 250_000, "2030-01-05"),
                                ("expense", "Shopping", 100_000, "2029-12-20")]:
        conn.execute("INSERT INTO transactions (user_id, tx_type, category, amount, tx_date, created_at, updated_at) "
                     "VALUES (?, ?, ?, ?, ?, 'x', 'x')", (a, tipe, kat, jml, tgl))
conn.close()

d = ds.get_dashboard(a, NOW)
cek("Nama, sapaan, tanggal", (d["name"], d["greeting"], d["date_text"]) == ("tes_a", "Selamat pagi", "Kamis, 10 Januari 2030"))

# ---------- Kebiasaan hari ini ----------
h = d["habits"]
cek("Hari ini: 1 target (D), 0 selesai, rate 0.0", (h["total"], h["done"]) == (1, 0) and hampir(h["rate"], 0.0))
cek("Daftar: D lalu W (mingguan di bawah yang wajib); S libur hari Kamis tidak tampil",
    [r["habit"]["name"] for r in h["rows"]] == ["D", "W"])
rd, rw = h["rows"]
cek("Jumlah seluruh kebiasaan akun A = 3 (termasuk yang libur hari ini)", h["habit_count"] == 3)
cek("Baris D: wajib, belum selesai, streak 3 hari", (rd["required"], rd["done"], rd["streak_current"], rd["streak_unit"]) == (True, False, 3, "hari"))
cek("Baris W: mingguan, progres 1 dari 3, tanpa target harian",
    (rw["weekly"], rw["required"], rw["weekly_progress"]) == (True, False, (1, 3)) and rd["weekly_progress"] is None)

# ---------- Streak keseluruhan, level ----------
cek("Streak keseluruhan: saat ini 3, terpanjang 3 (hari ini belum selesai tidak memutus)",
    (d["streak"]["current"], d["streak"]["longest"]) == (3, 3))
cek("Level sama dengan points_service", d["level"] == ps.get_level_info(a))

# ---------- Perkembangan mingguan ----------
w = d["week"]
cek("Minggu ini: 7 hari Sen..Min mulai 7 Jan",
    [x["label"] for x in w["days"]] == ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
    and w["days"][0]["date"] == date(2030, 1, 7) and w["days"][6]["date"] == date(2030, 1, 13))
cek("Rate Sen/Sel/Rab = 100%, Kamis (hari ini) = 0%",
    [x["rate"] for x in w["days"][:4]] == [1.0, 1.0, 1.0, 0.0] and w["days"][3]["is_today"])
cek("Jumat-Minggu ditandai hari depan, tanpa angka",
    all(x["is_future"] and x["rate"] is None and x["total"] == 0 for x in w["days"][4:]))
cek("Total minggu: 5 dari 6", (w["done"], w["total"]) == (5, 6) and hampir(w["rate"], 5 / 6))

# ---------- Tantangan ----------
cek("Belum ada tantangan aktif", d["challenges"] == {"shown": [], "extra": 0, "active_count": 0})
cs.start_challenge(a, 7, [D], today=date(2030, 1, 10))
dc = ds.get_dashboard(a, NOW)["challenges"]
cek("Satu tantangan aktif: 7 hari, hari ini 0 dari 1",
    dc["active_count"] == 1 and dc["extra"] == 0 and (dc["shown"][0]["days"], dc["shown"][0]["today_done"], dc["shown"][0]["today_total"]) == (7, 0, 1))
cs.start_challenge(a, 30, [D], today=date(2030, 1, 10))
cs.start_challenge(a, 100, [D], today=date(2030, 1, 10))
dc = ds.get_dashboard(a, NOW)["challenges"]
cek("Tiga tantangan aktif: 2 ditampilkan, '+1 lainnya'", (len(dc["shown"]), dc["extra"], dc["active_count"]) == (2, 1, 3))

# ---------- Lencana terbaru ----------
cek("Belum ada lencana", ds.get_dashboard(a, NOW)["achievements"] == [])
conn = get_connection()
with conn:
    for kode in ("first_week", "early_bird", "goal_crusher", "dedicated_learner"):
        ach.grant_achievement(conn, a, kode)
conn.close()
rec = ds.get_dashboard(a, NOW)["achievements"]
cek("Lencana terbaru: 3 yang terakhir, yang paling baru di atas",
    [x["code"] for x in rec] == ["dedicated_learner", "goal_crusher", "early_bird"])
cek("Lencana memuat nama, poin bonus, tanggal", all(x["name"] and x["bonus_points"] > 0 and len(x["earned_date"]) == 10 for x in rec))

# ---------- Jurnal & keuangan ----------
dj = ds.get_dashboard(a, NOW)["journal"]
cek("Dashboard: jurnal total 3, bulan ini 2, terbaru 'Terbaru'",
    (dj["total"], dj["this_month"], dj["latest"]["title"]) == (3, 2, "Terbaru"))
df = ds.get_dashboard(a, NOW)["finance"]
cek("Dashboard: saldo 650.000; Januari masuk 1.000.000, keluar 250.000, selisih 750.000",
    (df["balance"], df["income"], df["expense"], df["net"]) == (650_000, 1_000_000, 250_000, 750_000))

# ---------- Setelah D diselesaikan hari ini ----------
catat(a, D, [10])
d2 = ds.get_dashboard(a, NOW)
cek("D selesai: 1 dari 1, rate 1.0", (d2["habits"]["total"], d2["habits"]["done"]) == (1, 1) and hampir(d2["habits"]["rate"], 1.0))
cek("Yang belum selesai (W) naik ke atas, D yang sudah selesai di bawah",
    [r["habit"]["name"] for r in d2["habits"]["rows"]] == ["W", "D"])
cek("Streak keseluruhan menjadi 4", d2["streak"]["current"] == 4)
cek("Kartu tantangan ikut: hari ini 1 dari 1", d2["challenges"]["shown"][0]["today_done"] == 1)

# ---------- Batas minggu & tahun ----------
senin = ds.get_dashboard(a, datetime(2030, 1, 7, 23, 0))
cek("Senin malam: sapaan malam, hanya Senin yang bukan hari depan",
    senin["greeting"] == "Selamat malam" and senin["week"]["days"][0]["is_today"]
    and all(x["is_future"] for x in senin["week"]["days"][1:]))
minggu = ds.get_dashboard(a, datetime(2030, 1, 13, 15, 0))
cek("Minggu sore: tidak ada hari depan, hari ke-7 = hari ini",
    minggu["greeting"] == "Selamat sore" and minggu["week"]["days"][6]["is_today"]
    and not any(x["is_future"] for x in minggu["week"]["days"]))
tahun_baru = ds.get_dashboard(a, datetime(2030, 1, 1, 12, 0))
cek("Pergantian tahun: minggu 1 Jan 2030 dimulai Senin 31 Des 2029",
    tahun_baru["week"]["days"][0]["date"] == date(2029, 12, 31) and tahun_baru["greeting"] == "Selamat siang")

# ---------- Akun kosong & pemisahan data ----------
db = ds.get_dashboard(b, NOW)
cek("Akun B: nama sendiri, tanpa kebiasaan",
    db["name"] == "tes_b" and db["habits"]["total"] == 0 and db["habits"]["rows"] == [] and db["habits"]["rate"] is None)
cek("Akun B: jumlah kebiasaan 0", db["habits"]["habit_count"] == 0)
cek("Akun B: streak 0, minggu kosong, tanpa tantangan/lencana",
    (db["streak"]["current"], db["streak"]["longest"]) == (0, 0) and db["week"]["rate"] is None
    and db["challenges"]["active_count"] == 0 and db["achievements"] == [])
cek("Akun B: jurnal kosong, keuangan 0",
    db["journal"]["total"] == 0 and db["journal"]["latest"] is None
    and (db["finance"]["balance"], db["finance"]["income"], db["finance"]["expense"]) == (0, 0, 0))

# ---------- progress_service: mencentang dengan hadiah (tanggal sungguhan) ----------
H = hs.add_habit(c, "Harian")
pesan = pg.complete_with_rewards(c, H)
cek("Centang pertama: tercatat dan 10 poin, tanpa pesan pencapaian",
    pesan == [] and hs.is_completed(c, H) and ps.get_total_points(c) == 10)
cek("Centang ulang tidak menambah poin dan tidak memicu apa pun",
    pg.complete_with_rewards(c, H) == [] and ps.get_total_points(c) == 10)
pg.undo_completion(c, H)
cek("Batal centang: tidak selesai dan poin kembali 0", not hs.is_completed(c, H) and ps.get_total_points(c) == 0)
cek("Menyelesaikan kebiasaan milik akun lain ditolak (tanpa poin)",
    gagal(pg.complete_with_rewards, b, H) and ps.get_total_points(b) == 0)

# Enam hari sebelumnya (valid, bertanda poin) lalu centang hari ini -> First Week
H2 = hs.add_habit(c, "Kedua")
conn = get_connection()
with conn:
    for hari in range(1, 7):
        cur = conn.execute("INSERT INTO habit_logs (user_id, habit_id, log_date) VALUES (?, ?, ?)", (c, H2, f"2020-01-{hari:02d}"))
        conn.execute("INSERT INTO user_points (user_id, points, source_type, log_id) VALUES (?, 10, 'habit', ?)", (c, cur.lastrowid))
conn.close()
pesan = pg.complete_with_rewards(c, H)
cek("Hari ke-7 aktif: muncul pesan lencana 'First Week' lengkap dengan poin bonus",
    any(m.startswith("🏅") and "First Week" in m and "poin" in m for m in pesan))
cek("Pesan lencana tidak muncul lagi pada centang berikutnya", pg.complete_with_rewards(c, H) == [])

hapus_akun_tes()