# Technical Architecture & Driver Contract: `nitro-tui`

Dokumen ini menjadi referensi teknis bagi implementasi kode Python untuk memastikan pemisahan tanggung jawab (*separation of concerns*), keandalan operasi `sysfs`, serta integrasi `systemd` yang bersih.

---

## 1. Struktur Direktori Proyek

```text
nitro-tui/
├── nitro_tui/
│   ├── __init__.py       # Metadata versi aplikasi
│   ├── constants.py      # Path sysfs, lokasi config, ikon Nerd Font, batas validasi
│   ├── sysfs.py          # Abstraksi pembacaan dan penulisan file kernel/sysfs yang aman
│   ├── config.py         # Manajemen state JSON (/etc/nitro-tui/config.json)
│   ├── service.py        # Installer systemd service & udev rule dari aset repo/lib
│   ├── osd.py            # Notifikasi OSD desktop via notify-send saat transisi AC
│   ├── tui.py            # Antarmuka curses, event loop non-blocking, dan rendering layout
│   └── cli.py            # Parsing argumen (--apply, --apply-power, --status, --install-service) & auto-sudo
├── nitro-tui             # Executable entry point (chmod +x)
├── install.sh            # Skrip instalasi package, aset systemd/udev, binary, service, dan udev rule
├── uninstall.sh          # Skrip uninstalasi interaktif/non-interaktif (--purge / --keep-config)
├── systemd/
│   └── nitro-tui.service # Unit file systemd untuk cold-boot & resume persistence
├── udev/
│   └── 99-nitro-tui-power.rules # Aturan udev untuk trigger --apply-power saat status AC berubah
└── README.md             # Dokumentasi instalasi dan penggunaan
```

---

## 2. Kontrak Driver `linuwu-sense` & Sysfs (`constants.py` & `sysfs.py`)

Semua operasi I/O ke `/sys` **wajib** dilakukan langsung menggunakan `pathlib.Path.read_text()` dan `pathlib.Path.write_text()` tanpa memanggil sub-proses eksternal (`cat`, `echo`, `tee`, `sudo`).

### 2.1 Daftar Path Sysfs

```python
NITRO_BASE = Path("/sys/bus/platform/drivers/acer-wmi/acer-wmi/nitro_sense")

SYSFS_PATHS = {
    "fan_speed": NITRO_BASE / "fan_speed",
    "battery_limiter": NITRO_BASE / "battery_limiter",
    "usb_charging": NITRO_BASE / "usb_charging",
    "backlight_timeout": NITRO_BASE / "backlight_timeout",
    "battery_calibration": NITRO_BASE / "battery_calibration",
    "platform_profile": Path("/sys/firmware/acpi/platform_profile"),
    "platform_profile_choices": Path("/sys/firmware/acpi/platform_profile_choices"),
    "cpu_epp": Path("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference"),
    "ac_online": Path("/sys/class/power_supply/ACAD/online"),
    "bat_capacity": Path("/sys/class/power_supply/BAT1/capacity"),
    "bat_status": Path("/sys/class/power_supply/BAT1/status"),
}
```

> **Catatan Deteksi Power Supply:** Nama direktori `ACAD` dan `BAT1` dapat bervariasi antar model Acer (`AC`, `ADP1`, `BAT0`). Lapisan `sysfs.py` harus mendukung pencarian fallback otomatis di `/sys/class/power_supply/` berdasarkan isi file `type` (`Mains` untuk AC dan `Battery` untuk baterai) jika `ACAD`/`BAT1` tidak ditemukan.

### 2.2 Spesifikasi Format Baca & Tulis

| Kunci | Format Baca (`read_text().strip()`) | Format Tulis (`write_text()`) | Validasi Sebelum Tulis |
| :--- | :--- | :--- | :--- |
| `fan_speed` | `"0,0"` atau `"50,70"` | `f"{cpu},{gpu}\n"` | `0 <= cpu <= 100` dan `0 <= gpu <= 100` (integer) |
| `platform_profile` | String tunggal, mis. `"balanced"` | `f"{profile}\n"` | `profile` harus ada di dalam hasil baca `platform_profile_choices.split()` |
| `battery_limiter` | `"0"` atau `"1"` | `"0\n"` atau `"1\n"` | Nilai harus `"0"` atau `"1"` |
| `usb_charging` | `"0"`, `"10"`, `"20"`, atau `"30"` | `f"{val}\n"` | Nilai harus salah satu dari `{"0", "10", "20", "30"}` |
| `backlight_timeout` | `"0"` atau `"1"` | `"0\n"` atau `"1\n"` | Nilai harus `"0"` atau `"1"` |
| `battery_calibration` | `"0"` atau `"1"` | `"0\n"` atau `"1\n"` | Nilai harus `"0"` atau `"1"` |

### 2.3 Desain Class `LinuwuDriver` (`sysfs.py`)
* `is_driver_loaded() -> bool`: Memeriksa `NITRO_BASE.is_dir()`.
* `read_node(key: str) -> str | None`: Mengembalikan string yang sudah di-`strip()`, atau `None` jika terjadi `FileNotFoundError` / `OSError`.
* `write_node(key: str, value: str) -> tuple[bool, str]`: Menulis nilai ke node `sysfs`, menangkap `OSError` / `ValueError`, dan mengembalikan `(sukses, pesan_status)` agar TUI dapat menampilkan umpan balik error tanpa keluar dari aplikasi.
* `get_available_profiles() -> list[str]`: Membaca dan memecah `platform_profile_choices` menjadi daftar string terurut; saat `ac_online == "0"`, memfilter hanya ke `{"low-power", "balanced"}` sesuai batasan upstream `linuwu-sense`.
* `sync_epp() -> tuple[bool, str]`: Membaca `platform_profile` yang sedang aktif dan menyinkronkan CPU EPP sesuai status AC/baterai (termasuk fallback `low-power` → `power` saat baterai).

---

## 3. Arsitektur Persistensi Konfigurasi (`config.py` & `service.py`)

Untuk mengatasi perilaku EC/driver yang mengembalikan pengaturan ke bawaan pabrik setelah *cold start* (*power off*) atau *suspend/hibernate*, digunakan mekanisme penyimpanan state persisten.

### 3.1 Skema File Konfigurasi (`/etc/nitro-tui/config.json`)
Lokasi `/etc/nitro-tui/config.json` dipilih agar konsisten antara sesi interaktif `sudo` dan eksekusi daemon `systemd` saat booting.

```json
{
  "version": 1,
  "settings": {
    "fan_speed": "0,0",
    "platform_profile": "balanced",
    "battery_limiter": "1",
    "usb_charging": "0",
    "backlight_timeout": "1"
  }
}
```
* Setiap perubahan yang berhasil ditulis ke `sysfs` melalui TUI langsung memperbarui kunci terkait di `config.json` menggunakan penulisan atomik (*write to temporary file -> `os.replace()`*).
* Kunci `battery_calibration` **sengaja tidak disimpan** di `config.json`.

### 3.2 Logika Eksekusi `--apply` & `--apply-power` (`cli.py`)
Saat dipanggil dengan `nitro-tui --apply` atau `nitro-tui --apply-power`:
1. Memastikan proses berjalan sebagai `root` (`os.geteuid() == 0`).
2. Memastikan `LinuwuDriver.is_driver_loaded()` bernilai `True`.
3. Memuat `/etc/nitro-tui/config.json` (jika belum ada, keluar bersih dengan kode `0`).
4. Menerapkan pengaturan secara berurutan:
   * Pada `--apply`: menerapkan seluruh `PERSISTED_KEYS` (`battery_limiter`, `usb_charging`, `backlight_timeout`, `platform_profile`, lalu `fan_speed` paling akhir agar tidak tertimpa oleh perubahan kurva kipas bawaan saat `platform_profile` berubah).
   * Pada `--apply-power`: hanya menerapkan `platform_profile` (yang otomatis menyinkronkan CPU EPP sesuai status AC/baterai) tanpa menyentuh `fan_speed` atau pengaturan lain, lalu mengirim notifikasi OSD desktop via `osd.send_power_osd()` secara *best-effort*.
   * Jika `platform_profile` tidak tersedia dalam `get_available_profiles()` atau ditolak oleh driver saat mode baterai (`-EOPNOTSUPP`), catat peringatan (`WARN`) ke `stderr`, panggil `driver.sync_epp()` untuk menyinkronkan CPU EPP ke profil aktif, dan lanjutkan tanpa menghentikan proses.

### 3.3 Unit File Systemd & Aturan Udev (`service.py`)
Perintah `nitro-tui --install-service` membaca langsung file `systemd/nitro-tui.service` dan `udev/99-nitro-tui-power.rules` (yang ikut disalin ke `/usr/local/lib/nitro-tui/` oleh `install.sh`) sebagai *single source of truth*, menyalinnya ke `/etc/systemd/system/nitro-tui.service` dan `/etc/udev/rules.d/99-nitro-tui-power.rules`, lalu menjalankan `systemctl daemon-reload`, `systemctl enable nitro-tui.service`, dan `udevadm control --reload-rules`.

---

## 4. Arsitektur Antarmuka Curses (`tui.py`)

### 4.1 Siklus Hidup & Transparansi Terminal
* Inisialisasi selalu dibungkus dalam `curses.wrapper(main_loop)` untuk menjamin terminal dikembalikan ke mode normal (`echo`, `nocbreak`, kursor terlihat) meskipun terjadi exception.
* Konfigurasi awal di dalam `main_loop`:
  ```python
  curses.curs_set(0)
  curses.start_color()
  curses.use_default_colors()
  curses.init_pair(1, curses.COLOR_CYAN, -1)    # Border & Header
  curses.init_pair(2, curses.COLOR_GREEN, -1)   # Status Aktif / Sukses
  curses.init_pair(3, curses.COLOR_YELLOW, -1)  # Peringatan / Highlight
  curses.init_pair(4, curses.COLOR_RED, -1)     # Error
  ```

### 4.2 Strategi Rendering & Pembaruan Status
Untuk menghindari kedipan layar (*flickering*) dan konsumsi CPU yang tidak perlu pada terminal:
* Gunakan `stdscr.erase()` diikuti `stdscr.noutrefresh()` dan `curses.doupdate()`, **jangan** memanggil `stdscr.clear()` pada setiap siklus loop.
* Gunakan pembacaan input *blocking* (`stdscr.getch()`) tanpa *polling* berkala; pembacaan ulang `sysfs` hanya dilakukan saat ada perubahan nilai konfigurasi atau ketika pengguna menekan tombol *refresh* manual (`r` / menu `Refresh Status`).
* Untuk input teks pada menu **Custom Fan Speed**:
  * Tampilkan kursor (`curses.curs_set(1)`), baca input CPU dan GPU dengan validasi numerik, lalu kembalikan ke `curses.curs_set(0)`.

---

## 5. Instruksi Implementasi untuk Code Generator (Antigravity)

1. Gunakan **Python 3.11+** dengan *type hints* standar (`list[str]`, `str | None`, `tuple[bool, str]`).
2. Jangan menambahkan file `requirements.txt` dengan paket eksternal; seluruh fitur harus berjalan murni menggunakan *standard library* Python.
3. Pastikan file executable utama `nitro-tui` memiliki shebang `#!/usr/bin/env python3` dan melakukan pengecekan `os.geteuid() != 0` sebelum masuk ke mode TUI atau `--apply` (dengan auto-eskalasi `os.execvp("sudo", ["sudo", sys.executable, *sys.argv])`).
4. Sertakan bagian instalasi singkat pada `README.md` untuk menyalin proyek ke `/usr/local/bin/nitro-tui` dan mengaktifkan persistensi *cold start* via `sudo nitro-tui --install-service`.