import csv
import io
import json
import mimetypes
import os
import sqlite3
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from seed_data import DB_PATH, seed_database

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "public")

ALLOWED_CATEGORIES = {"Elektronik", "Pecah Belah", "ATK"}
ALLOWED_SORT_COLUMNS = {
    "id": "id",
    "kode_barang": "kode_barang",
    "nama_barang": "nama_barang",
    "kategori": "kategori",
    "merek": "merek",
    "stok": "stok",
    "harga_satuan": "harga_satuan",
    "total_nilai": "(stok * harga_satuan)",
    "lokasi_gudang": "lokasi_gudang",
    "kondisi": "kondisi",
    "tanggal_masuk": "tanggal_masuk",
}


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def build_where_clause(params: dict) -> tuple[str, list]:
    clauses = []
    values = []

    q = (params.get("q", [""])[0] or "").strip()
    if q:
        like = f"%{q}%"
        clauses.append("(kode_barang LIKE ? OR nama_barang LIKE ? OR merek LIKE ?)")
        values.extend([like, like, like])

    kategori = (params.get("kategori", [""])[0] or "").strip()
    if kategori and kategori != "Semua":
        clauses.append("kategori = ?")
        values.append(kategori)

    lokasi = (params.get("lokasi", [""])[0] or "").strip()
    if lokasi and lokasi != "Semua":
        clauses.append("lokasi_gudang = ?")
        values.append(lokasi)

    kondisi = (params.get("kondisi", [""])[0] or "").strip()
    if kondisi and kondisi != "Semua":
        clauses.append("kondisi = ?")
        values.append(kondisi)

    stok_status = (params.get("stok_status", [""])[0] or "").strip()
    if stok_status == "habis":
        clauses.append("stok = 0")
    elif stok_status == "menipis":
        clauses.append("stok > 0 AND stok < 15")
    elif stok_status == "aman":
        clauses.append("stok >= 15")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, values


class BigDataHandler(BaseHTTPRequestHandler):
    server_version = "PTABCBigData/1.0"

    def log_message(self, format: str, *args) -> None:
        # Keep console output concise
        pass

    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def serve_static(self, rel_path: str) -> None:
        if rel_path in ("", "/"):
            rel_path = "index.html"
        else:
            rel_path = rel_path.lstrip("/")

        safe_path = os.path.normpath(os.path.join(STATIC_DIR, rel_path))
        if not safe_path.startswith(STATIC_DIR) or not os.path.isfile(safe_path):
            self.send_error(404, "File not found")
            return

        mime, _ = mimetypes.guess_type(safe_path)
        with open(safe_path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == "/api/stats":
            self.handle_stats()
        elif path == "/api/kategori":
            self.handle_kategori_rekap()
        elif path == "/api/items":
            self.handle_list_items(params)
        elif path == "/api/export":
            self.handle_export_csv(params)
        else:
            self.serve_static(path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/items":
            self.handle_create_item()
        elif parsed.path == "/api/reseed":
            count = seed_database(1000, force=True)
            self.send_json(200, {"message": "Database di-reset ke 1000 data dummy", "total": count})
        else:
            self.send_json(404, {"error": "Endpoint not found"})

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/items/"):
            item_id = parsed.path.split("/")[-1]
            self.handle_update_item(item_id)
        else:
            self.send_json(404, {"error": "Endpoint not found"})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/items/"):
            item_id = parsed.path.split("/")[-1]
            self.handle_delete_item(item_id)
        else:
            self.send_json(404, {"error": "Endpoint not found"})

    def handle_kategori_rekap(self) -> None:
        with get_conn() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        kategori,
                        COUNT(id) AS jumlah_barang,
                        COALESCE(SUM(stok), 0) AS total_stok,
                        COALESCE(SUM(stok * harga_satuan), 0) AS total_nilai
                    FROM barang
                    GROUP BY kategori
                    ORDER BY jumlah_barang DESC
                    """
                ).fetchall()
            ]
        body = json.dumps(rows, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def handle_stats(self) -> None:
        with get_conn() as conn:
            summary = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_records,
                    COALESCE(SUM(stok), 0) AS total_stok,
                    COALESCE(SUM(stok * harga_satuan), 0) AS total_nilai_aset,
                    COALESCE(SUM(CASE WHEN stok < 15 THEN 1 ELSE 0 END), 0) AS stok_menipis,
                    COALESCE(SUM(CASE WHEN stok = 0 THEN 1 ELSE 0 END), 0) AS stok_habis,
                    COALESCE(ROUND(AVG(harga_satuan)), 0) AS rata_rata_harga
                FROM barang
                """
            ).fetchone()

            by_category = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        kategori,
                        COUNT(*) AS jumlah_item,
                        COALESCE(SUM(stok), 0) AS total_stok,
                        COALESCE(SUM(stok * harga_satuan), 0) AS total_nilai,
                        COALESCE(ROUND(AVG(harga_satuan)), 0) AS rata_harga
                    FROM barang
                    GROUP BY kategori
                    ORDER BY jumlah_item DESC
                    """
                ).fetchall()
            ]

            by_warehouse = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        lokasi_gudang,
                        COUNT(*) AS jumlah_item,
                        COALESCE(SUM(stok), 0) AS total_stok,
                        COALESCE(SUM(stok * harga_satuan), 0) AS total_nilai
                    FROM barang
                    GROUP BY lokasi_gudang
                    ORDER BY total_nilai DESC
                    """
                ).fetchall()
            ]

            by_condition = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT kondisi, COUNT(*) AS jumlah
                    FROM barang
                    GROUP BY kondisi
                    ORDER BY jumlah DESC
                    """
                ).fetchall()
            ]

            monthly_trend = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        substr(tanggal_masuk, 1, 7) AS bulan,
                        COUNT(*) AS jumlah_item,
                        COALESCE(SUM(stok), 0) AS total_stok
                    FROM barang
                    GROUP BY bulan
                    ORDER BY bulan DESC
                    LIMIT 12
                    """
                ).fetchall()
            ]
            monthly_trend.reverse()

            top_assets = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT id, kode_barang, nama_barang, kategori, stok, harga_satuan,
                           (stok * harga_satuan) AS total_nilai, lokasi_gudang
                    FROM barang
                    ORDER BY total_nilai DESC
                    LIMIT 5
                    """
                ).fetchall()
            ]

        self.send_json(
            200,
            {
                "summary": dict(summary),
                "by_category": by_category,
                "by_warehouse": by_warehouse,
                "by_condition": by_condition,
                "monthly_trend": monthly_trend,
                "top_assets": top_assets,
            },
        )

    def handle_list_items(self, params: dict) -> None:
        try:
            page = max(1, int(params.get("page", ["1"])[0]))
        except ValueError:
            page = 1
        try:
            limit = min(200, max(5, int(params.get("limit", ["25"])[0])))
        except ValueError:
            limit = 25

        sort_by = params.get("sort_by", ["id"])[0]
        sort_col = ALLOWED_SORT_COLUMNS.get(sort_by, "id")
        sort_dir = "ASC" if params.get("sort_dir", ["asc"])[0].lower() == "asc" else "DESC"

        where_sql, values = build_where_clause(params)
        offset = (page - 1) * limit

        with get_conn() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM barang {where_sql}", values).fetchone()[0]
            rows = conn.execute(
                f"""
                SELECT id, kode_barang, nama_barang, kategori, merek, stok, satuan,
                       harga_satuan, (stok * harga_satuan) AS total_nilai,
                       lokasi_gudang, kondisi, tanggal_masuk, updated_at
                FROM barang
                {where_sql}
                ORDER BY {sort_col} {sort_dir}, id ASC
                LIMIT ? OFFSET ?
                """,
                [*values, limit, offset],
            ).fetchall()

        total_pages = max(1, (total + limit - 1) // limit)
        self.send_json(
            200,
            {
                "items": [dict(r) for r in rows],
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total": total,
                    "total_pages": total_pages,
                },
            },
        )

    def validate_item_payload(self, data: dict) -> tuple[dict | None, str | None]:
        kode = str(data.get("kode_barang", "")).strip().upper()
        nama = str(data.get("nama_barang", "")).strip()
        kategori = str(data.get("kategori", "")).strip()
        merek = str(data.get("merek", "")).strip()
        satuan = str(data.get("satuan", "Unit")).strip()
        lokasi = str(data.get("lokasi_gudang", "")).strip()
        kondisi = str(data.get("kondisi", "Baik")).strip()
        tanggal_masuk = str(data.get("tanggal_masuk", datetime.now().strftime("%Y-%m-%d"))).strip()

        if not kode or not nama or not merek or not lokasi:
            return None, "Kode barang, nama barang, merek, dan lokasi gudang wajib diisi."
        if kategori not in ALLOWED_CATEGORIES:
            return None, "Kategori harus salah satu dari: Elektronik, Pecah Belah, ATK."

        try:
            stok = int(data.get("stok", 0))
            harga_satuan = int(data.get("harga_satuan", 0))
        except (TypeError, ValueError):
            return None, "Stok dan harga satuan harus berupa angka bulat."

        if stok < 0 or harga_satuan < 0:
            return None, "Stok dan harga satuan tidak boleh negatif."

        return {
            "kode_barang": kode,
            "nama_barang": nama,
            "kategori": kategori,
            "merek": merek,
            "stok": stok,
            "satuan": satuan or "Unit",
            "harga_satuan": harga_satuan,
            "lokasi_gudang": lokasi,
            "kondisi": kondisi or "Baik",
            "tanggal_masuk": tanggal_masuk,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }, None

    def handle_create_item(self) -> None:
        try:
            data = self.read_json_body()
        except json.JSONDecodeError:
            self.send_json(400, {"error": "Payload JSON tidak valid."})
            return

        cleaned, err = self.validate_item_payload(data)
        if err:
            self.send_json(400, {"error": err})
            return

        with get_conn() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO barang (
                        kode_barang, nama_barang, kategori, merek, stok, satuan,
                        harga_satuan, lokasi_gudang, kondisi, tanggal_masuk, updated_at
                    ) VALUES (
                        :kode_barang, :nama_barang, :kategori, :merek, :stok, :satuan,
                        :harga_satuan, :lokasi_gudang, :kondisi, :tanggal_masuk, :updated_at
                    )
                    """,
                    cleaned,
                )
                conn.commit()
                new_id = cur.lastrowid
            except sqlite3.IntegrityError:
                self.send_json(409, {"error": f"Kode barang '{cleaned['kode_barang']}' sudah terdaftar."})
                return

        self.send_json(201, {"id": new_id, "message": "Barang berhasil ditambahkan."})

    def handle_update_item(self, item_id: str) -> None:
        if not item_id.isdigit():
            self.send_json(400, {"error": "ID barang tidak valid."})
            return

        try:
            data = self.read_json_body()
        except json.JSONDecodeError:
            self.send_json(400, {"error": "Payload JSON tidak valid."})
            return

        cleaned, err = self.validate_item_payload(data)
        if err:
            self.send_json(400, {"error": err})
            return

        cleaned["id"] = int(item_id)
        with get_conn() as conn:
            try:
                cur = conn.execute(
                    """
                    UPDATE barang
                    SET kode_barang = :kode_barang,
                        nama_barang = :nama_barang,
                        kategori = :kategori,
                        merek = :merek,
                        stok = :stok,
                        satuan = :satuan,
                        harga_satuan = :harga_satuan,
                        lokasi_gudang = :lokasi_gudang,
                        kondisi = :kondisi,
                        tanggal_masuk = :tanggal_masuk,
                        updated_at = :updated_at
                    WHERE id = :id
                    """,
                    cleaned,
                )
                conn.commit()
                if cur.rowcount == 0:
                    self.send_json(404, {"error": "Barang tidak ditemukan."})
                    return
            except sqlite3.IntegrityError:
                self.send_json(409, {"error": f"Kode barang '{cleaned['kode_barang']}' sudah digunakan barang lain."})
                return

        self.send_json(200, {"message": "Data barang berhasil diperbarui."})

    def handle_delete_item(self, item_id: str) -> None:
        if not item_id.isdigit():
            self.send_json(400, {"error": "ID barang tidak valid."})
            return

        with get_conn() as conn:
            cur = conn.execute("DELETE FROM barang WHERE id = ?", (int(item_id),))
            conn.commit()
            if cur.rowcount == 0:
                self.send_json(404, {"error": "Barang tidak ditemukan."})
                return

        self.send_json(200, {"message": "Barang berhasil dihapus."})

    def handle_export_csv(self, params: dict) -> None:
        where_sql, values = build_where_clause(params)
        with get_conn() as conn:
            rows = conn.execute(
                f"""
                SELECT kode_barang, nama_barang, kategori, merek, stok, satuan,
                       harga_satuan, (stok * harga_satuan) AS total_nilai,
                       lokasi_gudang, kondisi, tanggal_masuk
                FROM barang
                {where_sql}
                ORDER BY id ASC
                """,
                values,
            ).fetchall()

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "Kode Barang", "Nama Barang", "Kategori", "Merek", "Stok", "Satuan",
            "Harga Satuan (Rp)", "Total Nilai (Rp)", "Lokasi Gudang", "Kondisi", "Tanggal Masuk"
        ])
        for r in rows:
            writer.writerow(list(r))

        csv_bytes = buf.getvalue().encode("utf-8-sig")
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", 'attachment; filename="data_barang_pt_abc.csv"')
        self.send_header("Content-Length", str(len(csv_bytes)))
        self.end_headers()
        self.wfile.write(csv_bytes)


def main() -> None:
    seed_database(1000, force=False)
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), BigDataHandler)
    print(f"PT ABC Big Data Barang server running at http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
