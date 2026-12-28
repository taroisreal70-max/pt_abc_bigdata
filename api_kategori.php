<?php
// file: api_kategori.php
// API Endpoint JSON rekap jumlah barang per kategori (Elektronik, Pecah Belah, ATK)

require "koneksi.php";

$sql = "
    SELECT
        kategori,
        COUNT(id) AS jumlah_barang,
        COALESCE(SUM(stok), 0) AS total_stok,
        COALESCE(SUM(stok * harga_satuan), 0) AS total_nilai
    FROM barang
    GROUP BY kategori
    ORDER BY jumlah_barang DESC
";

$result = $conn->query($sql);
$data = [];

if ($result) {
    while ($row = $result->fetch_assoc()) {
        $row["jumlah_barang"] = (int) $row["jumlah_barang"];
        $row["total_stok"]    = (int) $row["total_stok"];
        $row["total_nilai"]   = (int) $row["total_nilai"];
        $data[] = $row;
    }
}

header("Content-Type: application/json; charset=utf-8");
echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT);

$conn->close();
?>
