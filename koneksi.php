<?php
// file: koneksi.php
// Konfigurasi koneksi database MySQL (XAMPP) untuk Sistem Big Data Barang PT ABC

$host = "localhost";
$user = "root";
$pass = "";
$db   = "db_pt_abc";

$conn = new mysqli($host, $user, $pass, $db);

if ($conn->connect_error) {
    http_response_code(500);
    header("Content-Type: application/json; charset=utf-8");
    die(json_encode([
        "error" => "Koneksi database gagal: " . $conn->connect_error
    ]));
}

$conn->set_charset("utf8mb4");
?>
