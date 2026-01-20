# Expert System Perpustakaan (Forward Chaining) – Flask

Aplikasi **Expert System** berbasis web menggunakan **Flask** dengan metode inferensi **Forward Chaining** untuk merekomendasikan buku berdasarkan:
- **Penulis**
- **Konten** (Fiksi / Nonfiksi)
- **Budget/Harga**

Dilengkapi **Explanation Facility** untuk menjelaskan alasan kenapa sebuah buku direkomendasikan.

---

## Struktur Folder Proyek

Struktur proyek sesuai folder kamu (seperti di VS Code):

EXPERT_PERPUSTAKAAN/
├── __pycache__/
├── app.py
├── Perpustakaan.py
├── Pustaka.json
└── README.md

Keterangan file:
- `app.py` : Flask (UI web + endpoint API)
- `Perpustakaan.py` : Mesin inferensi **Forward Chaining** + rules + explanation
- `Pustaka.json` : Sumber data buku (knowledge base/dataset)
- `README.md` : Petunjuk menjalankan program (file ini)

> Catatan: folder `__pycache__/` otomatis dibuat oleh Python, boleh diabaikan.

---

## Prasyarat
- Python 3.10+ (disarankan)
- pip
- Flask

---

## Cara Menjalankan

### 1) Buka terminal di folder proyek
Pastikan terminal berada di folder `EXPERT_PERPUSTAKAAN` (yang berisi `app.py`).

Cek isi folder (opsional):
```bash
dir
