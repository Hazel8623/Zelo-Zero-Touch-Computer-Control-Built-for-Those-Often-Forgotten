import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import pyautogui
import urllib.request
import os
import sys
import time
import math
import ctypes
import threading
import tkinter as tk

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0

MODEL_PATH = "face_landmarker.task"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"

if not os.path.exists(MODEL_PATH):
    urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)

base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    num_faces=1,
    min_face_detection_confidence=0.5,
    min_tracking_confidence=0.5
)
detector = vision.FaceLandmarker.create_from_options(options)

cam = cv2.VideoCapture(0, cv2.CAP_DSHOW)
if not cam.isOpened():
    cam = cv2.VideoCapture(1, cv2.CAP_DSHOW)

if not cam.isOpened():
    sys.exit()

cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

lebar_layar, tinggi_layar = pyautogui.size()
posisi_x_lama, posisi_y_lama = lebar_layar // 2, tinggi_layar // 2
target_x_lama, target_y_lama = posisi_x_lama, posisi_y_lama

HALUS_GERAK = 0.60
HALUS_BIDIK_TEPI = 0.16

OVERDRIVE_MATA_X = 0.18
OVERDRIVE_MATA_Y = 0.10
DEADZONE_MATA = 0.13
FILTER_EMA_MATA = 0.35
mata_x_halus = 0.50
mata_y_halus = 0.50

kalibrasi_hidung_x = 0.50
kalibrasi_hidung_y = 0.45
kalibrasi_mata_x = 0.50
kalibrasi_mata_y = 0.50
kalibrasi_alis = None
kalibrasi_pitch = None
kalibrasi_lebar_wajah = None

waktu_mulai_hitung_kalibrasi = None
DURASI_HITUNG_KALIBRASI = 3.0

spasi_tertekan_sebelumnya = False
f8_tertekan_sebelumnya = False

RENTANG_KEPALA_X = 0.175
RENTANG_KEPALA_Y = 0.135

titik_diam_x, titik_diam_y = posisi_x_lama, posisi_y_lama
waktu_mulai_diam = time.time()
sudah_klik = False
RADIUS_DIAM = 25
DURASI_KLIK = 1.0

mode_klik = "KIRI"
sedang_drag_tahan = False

waktu_mulai_alis = None
sudah_aksi_alis = False
DURASI_KLIK_KANAN = 0.65
AMBANG_ANGKAT_ALIS = 1.28

AMBANG_BICARA = 0.13
AMBANG_BUKA_MULUT = 0.45
KECEPATAN_SCROLL = 60
waktu_scroll_terakhir = 0
jangkar_scroll_y = None
waktu_terakhir_bicara = 0
waktu_terakhir_wajah_terlihat = time.time()

DOCK_LEBAR = 760
DOCK_TINGGI = 230
CAM_PREVIEW_W = 270
CAM_PREVIEW_H = 210

dock_di_atas = True
jeda_klik_manual = False
konfirmasi_keluar_waktu = None
program_berjalan = True
keyboard_aktif = False

TOMBOL_DOCK = [
    ("JEDA", 290, 12, 515, 74),
    ("MODE", 525, 12, 750, 74),
    ("KEYBOARD", 290, 84, 515, 146),
    ("KALIBRASI", 525, 84, 750, 146),
    ("POSISI", 290, 156, 515, 218),
    ("KELUAR", 525, 156, 750, 218),
]

user32 = ctypes.windll.user32
NAMA_JENDELA = 'Zelo AI - Hands-Free Control Dock'


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def atur_posisi_dock(nama_jendela, di_atas=True):
    pos_x = max(0, (lebar_layar - DOCK_LEBAR) // 2)
    pos_y = 8 if di_atas else max(0, tinggi_layar - DOCK_TINGGI - 48)
    cv2.moveWindow(nama_jendela, pos_x, pos_y)


def kursor_di_atas_dock():
    try:
        hwnd = user32.FindWindowW(None, NAMA_JENDELA)
        if not hwnd:
            return False
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.ScreenToClient(hwnd, ctypes.byref(pt))
        return (0 <= pt.x <= DOCK_LEBAR) and (0 <= pt.y <= DOCK_TINGGI)
    except Exception:
        return False


def jalankan_keyboard_virtual():
    global keyboard_aktif
    if keyboard_aktif:
        return
    keyboard_aktif = True

    root = tk.Tk()
    root.title("Zelo AI Virtual Keyboard")
    root.overrideredirect(True)
    root.configure(bg="#1e1e2e")

    kb_w, kb_h = 840, 275
    kb_x = max(0, (lebar_layar - kb_w) // 2)
    kb_y = max(0, tinggi_layar - kb_h - 55) if dock_di_atas else 15
    root.geometry(f"{kb_w}x{kb_h}+{kb_x}+{kb_y}")

    root.update_idletasks()
    hwnd = user32.GetParent(root.winfo_id())
    if not hwnd:
        hwnd = root.winfo_id()
    style_lama = user32.GetWindowLongW(hwnd, -20)
    user32.SetWindowLongW(hwnd, -20, style_lama | 0x08000000 | 0x00000008)

    posisi_kb_bawah = dock_di_atas

    def tutup_kb():
        global keyboard_aktif
        keyboard_aktif = False
        root.destroy()

    def geser_kb():
        nonlocal posisi_kb_bawah
        posisi_kb_bawah = not posisi_kb_bawah
        y_baru = max(0, tinggi_layar - kb_h - 55) if posisi_kb_bawah else 15
        root.geometry(f"{kb_w}x{kb_h}+{kb_x}+{y_baru}")

    def tekan_tombol(karakter):
        if karakter == "SPASI":
            pyautogui.press("space")
        elif karakter == "HAPUS":
            pyautogui.press("backspace")
        elif karakter == "ENTER":
            pyautogui.press("enter")
        elif karakter == "GESER":
            geser_kb()
        elif karakter == "TUTUP":
            tutup_kb()
        else:
            pyautogui.write(karakter.lower())

    baris_tombol = [
        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "HAPUS"],
        ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
        ["A", "S", "D", "F", "G", "H", "J", "K", "L", "ENTER"],
        ["Z", "X", "C", "V", "B", "N", "M", ",", ".", "?"],
        ["GESER", "SPASI", "TUTUP"]
    ]

    for baris in baris_tombol:
        frame_baris = tk.Frame(root, bg="#1e1e2e")
        frame_baris.pack(expand=True, fill="both", padx=6, pady=3)
        for label in baris:
            warna_bg = "#313244"
            lebar_btn = 5
            if label == "SPASI":
                lebar_btn = 28
                warna_bg = "#45475a"
            elif label in ("HAPUS", "ENTER"):
                lebar_btn = 9
                warna_bg = "#3b5998"
            elif label == "GESER":
                lebar_btn = 10
                warna_bg = "#585b70"
            elif label == "TUTUP":
                lebar_btn = 10
                warna_bg = "#c0392b"

            btn = tk.Label(
                frame_baris,
                text=label,
                bg=warna_bg,
                fg="#ffffff",
                font=("Segoe UI", 12, "bold"),
                width=lebar_btn,
                relief="raised",
                bd=2
            )
            btn.pack(side="left", expand=True, fill="both", padx=3, pady=2)
            btn.bind("<Button-1>", lambda e, k=label: tekan_tombol(k))

    def cek_status_program():
        if not program_berjalan or not keyboard_aktif:
            tutup_kb()
            return
        root.after(200, cek_status_program)

    root.after(200, cek_status_program)
    root.mainloop()


def klik_mouse_opencv(event, x, y, flags, param):
    global jeda_klik_manual, mode_klik, sedang_drag_tahan
    global waktu_mulai_hitung_kalibrasi, dock_di_atas
    global konfirmasi_keluar_waktu, program_berjalan

    if event != cv2.EVENT_LBUTTONDOWN:
        return

    for btn_id, x1, y1, x2, y2 in TOMBOL_DOCK:
        if x1 <= x <= x2 and y1 <= y <= y2:
            if btn_id == "JEDA":
                jeda_klik_manual = not jeda_klik_manual
            elif btn_id == "MODE":
                if sedang_drag_tahan:
                    pyautogui.mouseUp()
                    sedang_drag_tahan = False
                urutan_mode = ["KIRI", "DOUBLE", "DRAG"]
                mode_klik = urutan_mode[(urutan_mode.index(mode_klik) + 1) % len(urutan_mode)]
            elif btn_id == "KEYBOARD":
                jeda_klik_manual = False
                if not keyboard_aktif:
                    threading.Thread(target=jalankan_keyboard_virtual, daemon=True).start()
            elif btn_id == "KALIBRASI":
                waktu_mulai_hitung_kalibrasi = time.time()
            elif btn_id == "POSISI":
                dock_di_atas = not dock_di_atas
                atur_posisi_dock(NAMA_JENDELA, dock_di_atas)
            elif btn_id == "KELUAR":
                sekarang = time.time()
                if konfirmasi_keluar_waktu is not None and (sekarang - konfirmasi_keluar_waktu) <= 4.0:
                    program_berjalan = False
                else:
                    konfirmasi_keluar_waktu = sekarang
            break


def hitung_rasio_mata(wajah):
    iris_kiri = wajah[468]
    iris_kanan = wajah[473]

    lebar_kiri = abs(wajah[133].x - wajah[33].x) + 1e-6
    rasio_x_kiri = (iris_kiri.x - min(wajah[33].x, wajah[133].x)) / lebar_kiri

    lebar_kanan = abs(wajah[263].x - wajah[362].x) + 1e-6
    rasio_x_kanan = (iris_kanan.x - min(wajah[362].x, wajah[263].x)) / lebar_kanan

    tinggi_kiri = abs(wajah[145].y - wajah[159].y) + 1e-6
    rasio_y_kiri = (iris_kiri.y - wajah[159].y) / tinggi_kiri

    tinggi_kanan = abs(wajah[374].y - wajah[386].y) + 1e-6
    rasio_y_kanan = (iris_kanan.y - wajah[386].y) / tinggi_kanan

    rata_x = max(0.0, min(1.0, (rasio_x_kiri + rasio_x_kanan) / 2.0))
    rata_y = max(0.0, min(1.0, (rasio_y_kiri + rasio_y_kanan) / 2.0))
    return rata_x, rata_y


def hitung_tinggi_alis(wajah):
    jarak_alis_kiri = abs(wajah[159].y - wajah[105].y)
    jarak_alis_kanan = abs(wajah[386].y - wajah[334].y)
    tinggi_wajah_vertikal = math.hypot(wajah[10].x - wajah[152].x, wajah[10].y - wajah[152].y) + 1e-6
    return ((jarak_alis_kiri + jarak_alis_kanan) / 2.0) / tinggi_wajah_vertikal


def hitung_pitch_kepala(wajah):
    rata_y_mata = (wajah[159].y + wajah[386].y) / 2.0
    tinggi_wajah = math.hypot(wajah[10].x - wajah[152].x, wajah[10].y - wajah[152].y) + 1e-6
    return (wajah[1].y - rata_y_mata) / tinggi_wajah


def hitung_lebar_wajah(wajah):
    return math.hypot(wajah[454].x - wajah[234].x, wajah[454].y - wajah[234].y) + 1e-6


def gambar_tombol_dock(kanvas, sekarang):
    for btn_id, x1, y1, x2, y2 in TOMBOL_DOCK:
        warna_bg = (55, 55, 65)
        teks_utama = ""
        teks_sub = ""

        if btn_id == "JEDA":
            if jeda_klik_manual:
                warna_bg = (180, 110, 10)
                teks_utama = "KLIK: DIJEDA"
                teks_sub = "Klik Sini / Alis = Aktif"
            else:
                warna_bg = (35, 130, 45)
                teks_utama = "KLIK: AKTIF"
                teks_sub = "Tahan 1.0s untuk Jeda"
        elif btn_id == "MODE":
            if mode_klik == "KIRI":
                warna_bg = (120, 75, 25)
                teks_utama = "MODE: KLIK KIRI"
                teks_sub = "Klik Tunggal (1.0s)"
            elif mode_klik == "DOUBLE":
                warna_bg = (150, 50, 130)
                teks_utama = "MODE: 2X KLIK"
                teks_sub = "Buka Folder / Aplikasi"
            else:
                warna_bg = (170, 80, 20)
                teks_utama = "DRAG: TAHAN" if sedang_drag_tahan else "MODE: DRAG"
                teks_sub = "Lepas Klik" if sedang_drag_tahan else "Tahan & Geser Objek"
        elif btn_id == "KEYBOARD":
            warna_bg = (165, 85, 15) if not keyboard_aktif else (60, 130, 160)
            teks_utama = "KEYBOARD VIRTUAL"
            teks_sub = "Ketik Tanpa Fokus"
        elif btn_id == "KALIBRASI":
            if waktu_mulai_hitung_kalibrasi is not None:
                sisa = max(0.0, DURASI_HITUNG_KALIBRASI - (sekarang - waktu_mulai_hitung_kalibrasi))
                warna_bg = (0, 140, 200)
                teks_utama = f"TATAP TENGAH: {sisa:.1f}s"
                teks_sub = "Menyetel Posisi..."
            else:
                warna_bg = (110, 90, 30)
                teks_utama = "KALIBRASI ULANG"
                teks_sub = "Atur Tengah (3 Detik)"
        elif btn_id == "POSISI":
            warna_bg = (75, 75, 85)
            teks_utama = "PINDAH KE BAWAH" if dock_di_atas else "PINDAH KE ATAS"
            teks_sub = "Geser Panel Kontrol"
        elif btn_id == "KELUAR":
            if konfirmasi_keluar_waktu is not None and (sekarang - konfirmasi_keluar_waktu) <= 4.0:
                warna_bg = (0, 0, 210)
                teks_utama = "YAKIN KELUAR?"
                teks_sub = "Tahan 1.0s Lagi"
            else:
                warna_bg = (40, 40, 150)
                teks_utama = "KELUAR PROGRAM"
                teks_sub = "Tutup Aplikasi"

        cv2.rectangle(kanvas, (x1, y1), (x2, y2), warna_bg, -1)
        cv2.rectangle(kanvas, (x1, y1), (x2, y2), (220, 220, 220), 1)
        cv2.putText(kanvas, teks_utama, (x1 + 12, y1 + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (255, 255, 255), 2)
        cv2.putText(kanvas, teks_sub, (x1 + 12, y1 + 50), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (220, 230, 240), 1)


cv2.namedWindow(NAMA_JENDELA)
cv2.setWindowProperty(NAMA_JENDELA, cv2.WND_PROP_TOPMOST, 1)
atur_posisi_dock(NAMA_JENDELA, dock_di_atas)
cv2.setMouseCallback(NAMA_JENDELA, klik_mouse_opencv)

while program_berjalan:
    if user32.GetAsyncKeyState(0x1B) & 0x8000:
        program_berjalan = False
        break

    f8_sekarang = bool(user32.GetAsyncKeyState(0x77) & 0x8000)
    if f8_sekarang and not f8_tertekan_sebelumnya:
        jeda_klik_manual = not jeda_klik_manual
    f8_tertekan_sebelumnya = f8_sekarang

    ret, frame = cam.read()
    if not ret:
        program_berjalan = False
        break

    frame = cv2.flip(frame, 1)
    tinggi_frame, lebar_frame, _ = frame.shape
    sekarang = time.time()

    if konfirmasi_keluar_waktu is not None and (sekarang - konfirmasi_keluar_waktu) > 4.0:
        konfirmasi_keluar_waktu = None

    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
    hasil = detector.detect(mp_image)

    kiri_px = int((kalibrasi_hidung_x - RENTANG_KEPALA_X) * lebar_frame)
    kanan_px = int((kalibrasi_hidung_x + RENTANG_KEPALA_X) * lebar_frame)
    atas_px = int((kalibrasi_hidung_y - RENTANG_KEPALA_Y) * tinggi_frame)
    bawah_px = int((kalibrasi_hidung_y + RENTANG_KEPALA_Y) * tinggi_frame)
    cv2.rectangle(frame, (kiri_px, atas_px), (kanan_px, bawah_px), (255, 255, 0), 2)

    if hasil.face_landmarks:
        waktu_terakhir_wajah_terlihat = sekarang
        wajah = hasil.face_landmarks[0]
        ujung_hidung = wajah[1]

        mata_x_mentah, mata_y_mentah = hitung_rasio_mata(wajah)
        mata_x_halus = mata_x_halus + FILTER_EMA_MATA * (mata_x_mentah - mata_x_halus)
        mata_y_halus = mata_y_halus + FILTER_EMA_MATA * (mata_y_mentah - mata_y_halus)

        tinggi_alis_sekarang = hitung_tinggi_alis(wajah)
        pitch_sekarang = hitung_pitch_kepala(wajah)
        lebar_wajah_sekarang = hitung_lebar_wajah(wajah)

        if kalibrasi_alis is None:
            kalibrasi_alis = tinggi_alis_sekarang
        if kalibrasi_pitch is None:
            kalibrasi_pitch = pitch_sekarang
        if kalibrasi_lebar_wajah is None:
            kalibrasi_lebar_wajah = lebar_wajah_sekarang

        spasi_sekarang = bool(user32.GetAsyncKeyState(0x20) & 0x8000)
        selesai_hitung_kalibrasi = (
            waktu_mulai_hitung_kalibrasi is not None
            and (sekarang - waktu_mulai_hitung_kalibrasi) >= DURASI_HITUNG_KALIBRASI
        )

        if (spasi_sekarang and not spasi_tertekan_sebelumnya) or selesai_hitung_kalibrasi:
            kalibrasi_hidung_x = ujung_hidung.x
            kalibrasi_hidung_y = ujung_hidung.y
            kalibrasi_mata_x = mata_x_halus
            kalibrasi_mata_y = mata_y_halus
            kalibrasi_alis = tinggi_alis_sekarang
            kalibrasi_pitch = pitch_sekarang
            kalibrasi_lebar_wajah = lebar_wajah_sekarang
            waktu_mulai_hitung_kalibrasi = None
        spasi_tertekan_sebelumnya = spasi_sekarang

        hidung_cam_x = int(ujung_hidung.x * lebar_frame)
        hidung_cam_y = int(ujung_hidung.y * tinggi_frame)

        cv2.circle(frame, (int(wajah[468].x * lebar_frame), int(wajah[468].y * tinggi_frame)), 4, (0, 255, 255), -1)
        cv2.circle(frame, (int(wajah[473].x * lebar_frame), int(wajah[473].y * tinggi_frame)), 4, (0, 255, 255), -1)

        tinggi_mulut = math.hypot(wajah[13].x - wajah[14].x, wajah[13].y - wajah[14].y)
        lebar_mulut = math.hypot(wajah[61].x - wajah[291].x, wajah[61].y - wajah[291].y)
        rasio_mulut = tinggi_mulut / (lebar_mulut + 1e-6)

        if rasio_mulut > AMBANG_BUKA_MULUT:
            cv2.circle(frame, (hidung_cam_x, hidung_cam_y), 9, (255, 200, 0), -1)
            if jangkar_scroll_y is None:
                jangkar_scroll_y = ujung_hidung.y

            selisih_y = ujung_hidung.y - jangkar_scroll_y
            if selisih_y < -0.018:
                cv2.putText(frame, "SCROLL ATAS ^", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 200, 0), 3)
                if sekarang - waktu_scroll_terakhir >= 0.08:
                    pyautogui.scroll(KECEPATAN_SCROLL)
                    waktu_scroll_terakhir = sekarang
            elif selisih_y > 0.018:
                cv2.putText(frame, "SCROLL BAWAH v", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 200, 0), 3)
                if sekarang - waktu_scroll_terakhir >= 0.08:
                    pyautogui.scroll(-KECEPATAN_SCROLL)
                    waktu_scroll_terakhir = sekarang
            else:
                cv2.putText(frame, "SCROLL SIAP", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 200, 0), 3)

            waktu_mulai_diam = sekarang
            sudah_klik = False
            waktu_mulai_alis = None

        else:
            jangkar_scroll_y = None
            cv2.circle(frame, (hidung_cam_x, hidung_cam_y), 7, (0, 0, 255), -1)

            rasio_kedalaman = max(0.60, min(1.60, lebar_wajah_sekarang / kalibrasi_lebar_wajah))
            rentang_x_dinamis = RENTANG_KEPALA_X * rasio_kedalaman
            rentang_y_dinamis = RENTANG_KEPALA_Y * rasio_kedalaman

            norm_kepala_x = max(-1.0, min(1.0, (ujung_hidung.x - kalibrasi_hidung_x) / rentang_x_dinamis))
            norm_kepala_y = max(-1.0, min(1.0, (ujung_hidung.y - kalibrasi_hidung_y) / rentang_y_dinamis))

            deviasi_mata_x = (mata_x_halus - kalibrasi_mata_x) * 3.0
            deviasi_mata_y = (mata_y_halus - kalibrasi_mata_y) * 3.2

            if abs(deviasi_mata_x) < DEADZONE_MATA:
                deviasi_mata_x = 0.0
            if abs(deviasi_mata_y) < DEADZONE_MATA:
                deviasi_mata_y = 0.0

            norm_mata_x = max(-1.0, min(1.0, deviasi_mata_x))
            norm_mata_y = max(-1.0, min(1.0, deviasi_mata_y))

            faktor_aman_mata_y = max(0.0, 1.0 - (abs(norm_kepala_y) * 0.85))

            gabungan_x = max(-1.0, min(1.0, norm_kepala_x + (OVERDRIVE_MATA_X * norm_mata_x)))
            gabungan_y = max(-1.0, min(1.0, norm_kepala_y + (OVERDRIVE_MATA_Y * norm_mata_y * faktor_aman_mata_y)))

            target_x = int(((gabungan_x + 1.0) / 2.0) * lebar_layar)
            target_y = int(((gabungan_y + 1.0) / 2.0) * tinggi_layar)

            kecepatan_target = math.hypot(target_x - target_x_lama, target_y - target_y_lama)
            di_zona_tepi = (abs(gabungan_x) > 0.72) or (abs(gabungan_y) > 0.72)

            if di_zona_tepi and kecepatan_target < 15:
                faktor_halus_dinamis = HALUS_BIDIK_TEPI
            else:
                faktor_halus_dinamis = HALUS_GERAK

            target_x_lama = target_x
            target_y_lama = target_y

            posisi_x_baru = int(posisi_x_lama + (target_x - posisi_x_lama) * faktor_halus_dinamis)
            posisi_y_baru = int(posisi_y_lama + (target_y - posisi_y_lama) * faktor_halus_dinamis)

            posisi_x_baru = max(2, min(posisi_x_baru, lebar_layar - 3))
            posisi_y_baru = max(2, min(posisi_y_baru, tinggi_layar - 3))

            pyautogui.moveTo(posisi_x_baru, posisi_y_baru)

            if rasio_mulut > AMBANG_BICARA:
                waktu_terakhir_bicara = sekarang

            sedang_bicara = (sekarang - waktu_terakhir_bicara) < 1.2
            sedang_mendongak = (pitch_sekarang < kalibrasi_pitch * 0.85) or (norm_kepala_y < -0.50)
            alis_terangkat = (not sedang_mendongak) and (tinggi_alis_sekarang > (kalibrasi_alis * AMBANG_ANGKAT_ALIS))

            if sedang_bicara:
                waktu_mulai_alis = None
                sudah_aksi_alis = False
                waktu_mulai_diam = sekarang
                sudah_klik = False
                cv2.putText(frame, "BICARA (KLIK DIJEDA)", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 220, 255), 3)

            elif alis_terangkat:
                if waktu_mulai_alis is None:
                    waktu_mulai_alis = sekarang

                durasi_alis = sekarang - waktu_mulai_alis
                label_alis = "AKTIFKAN KLIK..." if jeda_klik_manual else "KLIK KANAN..."
                cv2.putText(frame, label_alis, (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 0, 255), 3)

                if durasi_alis >= DURASI_KLIK_KANAN and not sudah_aksi_alis:
                    if jeda_klik_manual:
                        jeda_klik_manual = False
                    else:
                        pyautogui.rightClick()
                    sudah_aksi_alis = True

                waktu_mulai_diam = sekarang
                sudah_klik = False

            elif jeda_klik_manual and not kursor_di_atas_dock():
                waktu_mulai_alis = None
                sudah_aksi_alis = False
                waktu_mulai_diam = sekarang
                sudah_klik = False
                cv2.putText(frame, "KLIK DIJEDA", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (0, 180, 255), 3)

            else:
                waktu_mulai_alis = None
                sudah_aksi_alis = False

                jarak_gerak = math.hypot(posisi_x_baru - titik_diam_x, posisi_y_baru - titik_diam_y)

                if jarak_gerak < RADIUS_DIAM:
                    durasi_diam = sekarang - waktu_mulai_diam
                    progres = min(durasi_diam / DURASI_KLIK, 1.0)
                    sudut_akhir = int(360 * progres)
                    warna_indikator = (0, 255, 255) if not sudah_klik else (0, 255, 0)
                    cv2.ellipse(frame, (hidung_cam_x, hidung_cam_y), (28, 28), -90, 0, sudut_akhir, warna_indikator, 4)

                    if durasi_diam >= DURASI_KLIK and not sudah_klik:
                        if mode_klik == "KIRI":
                            pyautogui.click()
                        elif mode_klik == "DOUBLE":
                            pyautogui.doubleClick()
                            mode_klik = "KIRI"
                        elif mode_klik == "DRAG":
                            if not sedang_drag_tahan:
                                pyautogui.mouseDown()
                                sedang_drag_tahan = True
                            else:
                                pyautogui.mouseUp()
                                sedang_drag_tahan = False
                                mode_klik = "KIRI"

                        sudah_klik = True
                        cv2.putText(frame, "KLIK!", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 3)
                else:
                    titik_diam_x, titik_diam_y = posisi_x_baru, posisi_y_baru
                    waktu_mulai_diam = sekarang
                    sudah_klik = False

            posisi_x_lama = posisi_x_baru
            posisi_y_lama = posisi_y_baru
    else:
        if (sekarang - waktu_terakhir_wajah_terlihat) > 0.35:
            jangkar_scroll_y = None
            waktu_mulai_alis = None
        cv2.putText(frame, "WAJAH TIDAK TERDETEKSI", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 3)

    kanvas_dock = cv2.copyMakeBorder(
        cv2.resize(frame, (CAM_PREVIEW_W, CAM_PREVIEW_H)),
        10, 10, 10, DOCK_LEBAR - CAM_PREVIEW_W - 10,
        cv2.BORDER_CONSTANT,
        value=(28, 28, 36)
    )
    gambar_tombol_dock(kanvas_dock, sekarang)

    cv2.imshow(NAMA_JENDELA, kanvas_dock)
    cv2.waitKey(1)

    if cv2.getWindowProperty(NAMA_JENDELA, cv2.WND_PROP_VISIBLE) < 1:
        program_berjalan = False
        break

if sedang_drag_tahan:
    pyautogui.mouseUp()

cam.release()
cv2.destroyAllWindows()