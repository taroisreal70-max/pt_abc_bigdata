import os
import random
import sqlite3
from datetime import datetime, timedelta

DB_PATH = (
    "/tmp/pt_abc_inventory.db"
    if os.environ.get("VERCEL")
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "pt_abc_inventory.db")
)

CATALOG = {
    "Elektronik": {
        "prefix": "ELK",
        "brands": ["Asus", "LG", "Epson", "Logitech", "Samsung", "Xiaomi", "TP-Link", "APC", "Daikin", "Hikvision", "Lenovo", "HP"],
        "units": ["Unit", "Pcs", "Set"],
        "price_range": (150_000, 18_500_000),
        "items": [
            "Laptop Bisnis 14 Inch",
            "Monitor LED 24 Inch FHD",
            "Printer InkTank Multifungsi",
            "UPS 1100VA Stabilizer",
            "Proyektor XGA 3600 Lumens",
            "Router Wireless Dual Band",
            "Keyboard Mekanik Kantor",
            "Mouse Wireless Ergonomis",
            "AC Split Inverter 1 PK",
            "Kamera CCTV Dome 4MP",
            "Scanner Dokumen ADF",
            "Switch Hub 24 Port Gigabit",
            "Smart TV Display 43 Inch",
            "Webcam Full HD 1080p",
            "SSD Eksternal 1TB",
            "Speaker Konferensi USB",
            "Mesin Absensi Sidik Jari",
            "Barcode Scanner Laser",
            "Kipas Angin Berdiri Industrial",
            "Dispenser Galon Bawah",
        ],
    },
    "Pecah Belah": {
        "prefix": "PCB",
        "brands": ["Luminarc", "Sango", "Pyrex", "Kedaung", "Vicenza", "LocknLock", "Lion Star", "Corelle", "Duralex", "Ocean"],
        "units": ["Pcs", "Set", "Lusin", "Box"],
        "price_range": (18_000, 950_000),
        "items": [
            "Gelas Kaca Tempered 300ml",
            "Piring Makan Keramik 10 Inch",
            "Mangkuk Sup Porselen Putih",
            "Teko Kaca Tahan Panas 1.5L",
            "Cangkir Kopi & Lepek Set",
            "Toples Kaca Kedap Udara",
            "Botol Minum Kaca Borosilikat",
            "Piring Saji Oval Keramik",
            "Mangkuk Salad Kaca Tebal",
            "Vas Bunga Kaca Kristal",
            "Wadah Makanan Kaca Oven",
            "Gelas Wine Kristal Set",
            "Piring Kue Porselen 7 Inch",
            "Tempat Sambal Keramik Mini",
            "Pitcher Air Kaca Tutup Stainless",
            "Asbak Kaca Kristal Tebal",
            "Cawan Saji Porselen Persegi",
            "Mug Keramik Polos 350ml",
            "Sendok Sup Keramik Putih",
            "Nampan Saji Kaca Tempered",
        ],
    },
    "ATK": {
        "prefix": "ATK",
        "brands": ["Sinar Dunia", "Pilot", "Snowman", "Kenko", "Bantex", "Faber-Castell", "Joyko", "Daimaru", "3M Post-It", "Epson"],
        "units": ["Pcs", "Box", "Rim", "Pack", "Lusin"],
        "price_range": (4_500, 450_000),
        "items": [
            "Kertas HVS A4 80gsm",
            "Kertas HVS F4 70gsm",
            "Pulpen Gel Hitam 0.5mm",
            "Spidol Whiteboard Hitam",
            "Spidol Permanen Biru",
            "Map Plastik Snelhecter",
            "Ordner Folio 7cm",
            "Stapler Ukuran Sedang HD-50",
            "Isi Staples No. 10",
            "Lakban Bening 48mm x 90y",
            "Sticky Notes 3x3 Inch",
            "Penghapus Karet Putih",
            "Pensil Kayu 2B",
            "Penggaris Besi 30cm",
            "Cutter Besar L-500",
            "Gunting Kertas Stainless 8 Inch",
            "Lem Kertas Stick 25g",
            "Binder Clip 200 (1 Box)",
            "Tinta Printer Botol 65ml",
            "Amplop Putih Polos 90pps",
        ],
    },
}

WAREHOUSES = [
    "Gudang Pusat Jakarta",
    "Gudang Surabaya",
    "Gudang Bandung",
    "Gudang Medan",
    "Gudang Semarang",
]

CONDITIONS = ["Baik", "Baik", "Baik", "Baik", "Perlu Cek", "Rusak Ringan"]
VARIANTS = ["Pro", "Standard", "Plus", "Eco", "Series A", "Series B", "V2", "Deluxe", "Lite", "Office"]


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS barang (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kode_barang TEXT NOT NULL UNIQUE,
            nama_barang TEXT NOT NULL,
            kategori TEXT NOT NULL CHECK (kategori IN ('Elektronik', 'Pecah Belah', 'ATK')),
            merek TEXT NOT NULL,
            stok INTEGER NOT NULL CHECK (stok >= 0),
            satuan TEXT NOT NULL,
            harga_satuan INTEGER NOT NULL CHECK (harga_satuan >= 0),
            lokasi_gudang TEXT NOT NULL,
            kondisi TEXT NOT NULL,
            tanggal_masuk TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_barang_kategori ON barang(kategori)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_barang_lokasi ON barang(lokasi_gudang)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_barang_nama ON barang(nama_barang)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_barang_stok ON barang(stok)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_barang_tanggal ON barang(tanggal_masuk)")
    conn.commit()


def seed_database(total_records: int = 1000, force: bool = False) -> int:
    rng = random.Random(20261228)
    conn = sqlite3.connect(DB_PATH)
    try:
        init_db(conn)
        existing = conn.execute("SELECT COUNT(*) FROM barang").fetchone()[0]
        if existing >= total_records and not force:
            return existing

        if force:
            conn.execute("DELETE FROM barang")
            conn.execute("DELETE FROM sqlite_sequence WHERE name='barang'")
            conn.commit()

        categories = ["Elektronik", "Pecah Belah", "ATK"]
        start_date = datetime(2025, 1, 1)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        rows = []
        for idx in range(1, total_records + 1):
            kategori = categories[(idx - 1) % len(categories)]
            meta = CATALOG[kategori]
            kode = f"{meta['prefix']}-{idx:04d}"
            base_name = rng.choice(meta["items"])
            brand = rng.choice(meta["brands"])
            variant = rng.choice(VARIANTS)
            nama_barang = f"{base_name} {brand} {variant}"

            # Realistic stock distribution (some low stock < 15, mostly normal 15-350)
            if rng.random() < 0.12:
                stok = rng.randint(0, 14)
            else:
                stok = rng.randint(15, 380)

            satuan = rng.choice(meta["units"])
            min_p, max_p = meta["price_range"]
            raw_price = rng.randint(min_p, max_p)
            # Round to nearest 500 for clean IDR prices
            harga_satuan = max(1000, (raw_price // 500) * 500)

            lokasi_gudang = rng.choice(WAREHOUSES)
            kondisi = rng.choice(CONDITIONS)
            tanggal_masuk = (start_date + timedelta(days=rng.randint(0, 720))).strftime("%Y-%m-%d")

            rows.append(
                (
                    kode,
                    nama_barang,
                    kategori,
                    brand,
                    stok,
                    satuan,
                    harga_satuan,
                    lokasi_gudang,
                    kondisi,
                    tanggal_masuk,
                    now_str,
                )
            )

        conn.executemany(
            """
            INSERT INTO barang (
                kode_barang, nama_barang, kategori, merek, stok, satuan,
                harga_satuan, lokasi_gudang, kondisi, tanggal_masuk, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
        return conn.execute("SELECT COUNT(*) FROM barang").fetchone()[0]
    finally:
        conn.close()


if __name__ == "__main__":
    count = seed_database(1000, force=True)
    print(f"Seeded {count} records into {DB_PATH}")
