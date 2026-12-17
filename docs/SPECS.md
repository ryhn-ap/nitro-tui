# Product & UI/UX Specification: `nitro-tui`

## 1. Ringkasan Proyek
`nitro-tui` adalah utilitas Terminal User Interface (TUI) ringan dan instan berbasis Python untuk mengelola fitur perangkat keras laptop Acer Nitro pada Linux melalui modul kernel tidak resmi **`linuwu-sense`**.

Proyek ini merupakan *rewrite* dari skrip Bash (`nitro.sh`) yang ditujukan untuk pengguna *tiling window manager* (Arch Linux) yang menginginkan kontrol perangkat keras tanpa *overhead* waktu muat maupun ketergantungan GUI berat seperti DAMX.

### Prinsip Utama
1. **Zero External Dependencies:** Hanya menggunakan *Python Standard Library* (`curses`, `pathlib`, `json`, `argparse`, `os`, `sys`) agar tidak terjadi konflik *environment* saat dijalankan menggunakan `sudo`.
2. **Instant Startup & Minimalist UI:** Tanpa latar belakang solid (*transparent terminal background*), memanfaatkan karakter *rounded box-drawing* (`╭─╮│╰─╯`) dan ikon *JetBrains Mono Nerd Font*.
3. **Hardware-Safe & Defensive:** Menangani ketidaksediaan node `sysfs` secara elegan tanpa *crash*, serta menyinkronkan opsi profil termal secara dinamis sesuai kondisi sumber daya (AC vs Baterai).
4. **Cold-Boot Persistence:** Menyimpan konfigurasi terakhir dan menerapkannya kembali secara otomatis saat *booting* (*cold start*) maupun bangun dari *sleep/hibernate* melalui layanan `systemd`.

---

## 2. Cakupan Fitur (`linuwu-sense`)

Program hanya mengekspos **6 fitur perangkat keras** yang telah terverifikasi pada perangkat target serta **1 indikator telemetri baca-saja**:

| No | Fitur | Node Sysfs | Tipe Interaksi | Live Refresh | Disimpan ke Config |
| :--- | :--- | :--- | :--- | :---: | :---: |
| 1 | **Fan Speed** | `.../nitro_sense/fan_speed` | Preset (`Auto`, `10%–100%`) & Custom (`CPU,GPU`) | Tidak | Ya |
| 2 | **Thermal / Power Profile** | `/sys/firmware/acpi/platform_profile` | Dinamis dari `platform_profile_choices` | Tidak | Ya |
| 3 | **Battery Limiter** | `.../nitro_sense/battery_limiter` | Toggle (`1` = 80%, `0` = Off) | Tidak | Ya |
| 4 | **USB Charging** | `.../nitro_sense/usb_charging` | Pilihan (`0`, `10`, `20`, `30`) | Tidak | Ya |
| 5 | **Backlight Timeout** | `.../nitro_sense/backlight_timeout` | Toggle (`1` = 30s, `0` = Off) | Tidak | Ya |
| 6 | **Battery Calibration** | `.../nitro_sense/battery_calibration` | Toggle (`1` / `0`) dengan dialog konfirmasi | Tidak | **Tidak** (Sesi aktif saja) |
| - | *CPU EPP Mode (Telemetry)* | `/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference` | **Read-Only** (Otomatis mengikuti `platform_profile`) | Tidak | Tidak |

> **Catatan Fitur yang Dikecualikan:** Node `four_zoned_kb` (`four_zone_mode`, `per_zone_mode`), `lcd_override`, dan `boot_animation_sound` tidak diimplementasikan dalam TUI utama untuk menjaga antarmuka tetap ringkas.

---

## 3. Spesifikasi Interaksi & Navigasi UI/UX

### 3.1 Kontrol Keyboard
Navigasi berbasis angka pada skrip lama diganti sepenuhnya dengan navigasi keyboard interaktif:
* **`↑` / `k`**: Pindah kursor ke item menu di atas.
* **`↓` / `j`**: Pindah kursor ke item menu di bawah.
* **`Enter` / `→` / `l`**: Masuk ke submenu atau terapkan pilihan yang disorot.
* **`Esc` / `←` / `h` / `q`**: Kembali ke menu sebelumnya (atau keluar dari aplikasi jika berada di *Main Menu*).
* **`r`**: Paksa *refresh* seluruh pembacaan status secara manual.

### 3.2 Perilaku Tiap Menu
1. **Header Status Panel (Selalu Tampil di Atas):**
   * Menampilkan `Fan Speed` (setpoint `CPU,GPU` yang aktif; diperbarui saat ada perubahan nilai, *refresh* otomatis setiap 2 detik, atau *refresh* manual `r`), `Power Profile`, `CPU EPP Mode`, `Power Source` (`Plugged In` / `On Battery`), `Battery Level`, `Battery Limiter`, `USB Charging`, `Backlight Timeout`, dan `Battery Calibration`.
2. **Fan Speed Submenu:**
   * Opsi: `Auto (0,0)`, `10%` hingga `100%` (kelipatan 10), dan `Custom (CPU, GPU)`.
   * Pada mode `Custom`, tampilkan *prompt* input terpisah untuk persentase kecepatan CPU (`0–100`) dan GPU (`0–100`).
   * **Validasi Keamanan:** Jika pengguna memasukkan nilai `1` hingga `9`, tampilkan peringatan singkat (`Warning: Fan speed < 10% is not recommended by driver`) dan minta konfirmasi sebelum menulis ke `sysfs`.
3. **Thermal Profile Submenu:**
   * Daftar opsi **tidak di-hardcode**, melainkan dibaca langsung dari `/sys/firmware/acpi/platform_profile_choices` setiap kali submenu dibuka. Pada mode baterai (`ac_online == "0"`), karena upstream `linuwu-sense` memblokir `quiet`, `balanced-performance`, dan `performance` (`-EOPNOTSUPP`), opsi difilter ke `{"low-power", "balanced"}`.
   * Nilai `energy_performance_preference` (EPP) dipetakan secara dinamis berdasarkan `platform_profile` dan status AC (`PP_EPP_AC_MAP` / `PP_EPP_BAT_MAP`, dengan fallback `low-power` → `power` saat baterai) lalu diterapkan ke seluruh node `cpufreq` CPU setiap kali `platform_profile` ditulis atau disinkronkan via `sync_epp()`; `config.json` tetap hanya menyimpan `platform_profile`.
   * Saat profil diubah ke `quiet` (atau saat `sysfs` mereset `fan_speed` menjadi `0,0`), nilai `fan_speed` di `config.json` ikut disinkronkan ke `"0,0"` agar tidak ada kecepatan kipas manual yang tersisa saat `--apply`.
4. **Battery Limiter, USB Charging, & Backlight Timeout Submenus:**
   * Menampilkan daftar opsi yang jelas beserta penanda `[ACTIVE]` pada nilai yang sedang aktif di kernel.
5. **Battery Calibration Submenu:**
   * Disertai keterangan bahwa fitur ini bersifat opsional/eksperimental di level EC dan memerlukan adaptor AC tetap terpasang.
   * Memunculkan konfirmasi `[Y/n]` sebelum mengaktifkan (`1`). Nilai ini tidak disimpan ke file konfigurasi persisten agar tidak memicu kalibrasi ulang secara tidak sengaja saat *boot*.

### 3.3 Gaya Visual & Terminal
* **Warna:** Menggunakan `curses.use_default_colors()` dengan latar belakang `-1` (transparan mengikuti tema terminal pengguna).
* **Aksen:** Warna terminal standar (Cyan/Blue untuk border & judul, Green untuk status aktif, Yellow untuk peringatan, Red untuk error) tanpa *hardcode* kode warna RGB.
* **Ukuran Minimum Terminal:** `52 kolom x 24 baris`. Jika jendela terminal di-*resize* lebih kecil dari batas minimum, tampilkan pesan terpusat `"Terminal too small (min 52x24)"` hingga ukuran kembali normal.

---

## 4. Antarmuka CLI & Persistensi Cold Start

Selain mode TUI interaktif, executable `nitro-tui` harus mendukung flag CLI berikut:

* `nitro-tui` (tanpa argumen): Memeriksa hak akses `root` (otomatis `os.execvp("sudo", ...)` jika bukan root), memverifikasi keberadaan modul `linuwu_sense`, lalu menjalankan antarmuka TUI.
* `nitro-tui --apply`: Mode *headless* (tanpa UI) yang membaca `/etc/nitro-tui/config.json` dan menerapkan seluruh konfigurasi tersimpan ke `sysfs`. Digunakan oleh `systemd` saat *cold boot* dan *resume*.
* `nitro-tui --apply-power`: Mode *headless* yang hanya menerapkan ulang `platform_profile` (beserta CPU EPP sesuai status AC/baterai) dan menampilkan OSD pop-up via `notify-send` (*best-effort*). Digunakan oleh *udev rule* (`/etc/udev/rules.d/99-nitro-tui-power.rules`) saat status `Mains` *power_supply* berubah agar pengaturan sementara seperti `fan_speed` tidak ikut ter-reset.
* `nitro-tui --status`: Mencetak ringkasan status perangkat keras saat ini ke `stdout` lalu keluar (tidak memerlukan hak akses `root` karena hanya membaca `sysfs`).
* `nitro-tui --install-service` / `--uninstall-service`: Perintah pembantu untuk memasang atau menghapus unit file `/etc/systemd/system/nitro-tui.service` secara otomatis.
* `install.sh` / `uninstall.sh`: Skrip instalasi dan penghapusan penuh (termasuk *package*, *binary*, *systemd service*, *udev rule*, serta opsi penghapusan `/etc/nitro-tui`).

---

## 5. Penanganan Error & Edge Cases
1. **Modul `linuwu_sense` Belum Dimuat:** Jika direktori `/sys/bus/platform/drivers/acer-wmi/acer-wmi/nitro_sense` tidak ditemukan, tampilkan instruksi `sudo modprobe linuwu_sense` dan keluar dengan kode status `1`.
2. **Node Sysfs Parsial:** Jika salah satu file kontrol (misalnya `usb_charging`) tidak diekspos oleh BIOS model laptop tertentu, tampilkan `N/A` pada panel status dan nonaktifkan opsi tersebut di menu dengan keterangan `(Unsupported)`.
3. **Konfigurasi Tidak Valid / Ditolak saat `--apply` & `--apply-power`:** Jika profil daya yang tersimpan di `config.json` (misalnya `quiet` atau `balanced-performance`) tidak tersedia atau ditolak driver (`-EOPNOTSUPP`) saat laptop dalam mode baterai, program mencatat `WARN`, tetap menyinkronkan CPU EPP ke profil aktif saat itu (`sync_epp()`), dan melanjutkan tanpa menggagalkan penerapan `fan_speed` atau `battery_limiter`.