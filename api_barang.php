<?php
// file: api_barang.php
// API Endpoint JSON data barang PT ABC (GET: paging 10 data + pencarian, POST: tambah barang)

require "koneksi.php";
header("Content-Type: application/json; charset=utf-8");

$method = $_SERVER["REQUEST_METHOD"];

if ($method === "GET") {
    $page     = isset($_GET["page"]) ? max(1, (int) $_GET["page"]) : 1;
    $limit    = isset($_GET["limit"]) ? max(1, min(200, (int) $_GET["limit"])) : 10;
    $q        = isset($_GET["q"]) ? trim($_GET["q"]) : "";
    $kategori = isset($_GET["kategori"]) ? trim($_GET["kategori"]) : "";
    $offset   = ($page - 1) * $limit;

    $where  = [];
    $params = [];
    $types  = "";

    if ($q !== "") {
        $like = "%" . $q . "%";
        $where[]  = "(kode_barang LIKE ? OR nama_barang LIKE ? OR merek LIKE ?)";
        $params[] = $like;
        $params[] = $like;
        $params[] = $like;
        $types   .= "sss";
    }

    if ($kategori !== "" && $kategori !== "Semua") {
        $where[]  = "kategori = ?";
        $params[] = $kategori;
        $types   .= "s";
    }

    $whereSql = count($where) > 0 ? "WHERE " . implode(" AND ", $where) : "";

    // Hitung total record
    $countSql  = "SELECT COUNT(id) AS total FROM barang $whereSql";
    $countStmt = $conn->prepare($countSql);
    if ($types !== "") {
        $countStmt->bind_param($types, ...$params);
    }
    $countStmt->execute();
    $total = (int) $countStmt->get_result()->fetch_assoc()["total"];
    $countStmt->close();

    // Ambil data per halaman
    $dataSql  = "
        SELECT id, kode_barang, nama_barang, kategori, merek, stok, satuan,
               harga_satuan, (stok * harga_satuan) AS total_nilai,
               lokasi_gudang, kondisi, tanggal_masuk
        FROM barang
        $whereSql
        ORDER BY id ASC
        LIMIT ? OFFSET ?
    ";
    $dataStmt   = $conn->prepare($dataSql);
    $dataTypes  = $types . "ii";
    $dataParams = array_merge($params, [$limit, $offset]);
    $dataStmt->bind_param($dataTypes, ...$dataParams);
    $dataStmt->execute();
    $result = $dataStmt->get_result();

    $items = [];
    while ($row = $result->fetch_assoc()) {
        $items[] = $row;
    }
    $dataStmt->close();

    echo json_encode([
        "items" => $items,
        "pagination" => [
            "page"        => $page,
            "limit"       => $limit,
            "total"       => $total,
            "total_pages" => max(1, (int) ceil($total / $limit)),
        ],
    ], JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT);
} elseif ($method === "POST") {
    $input = json_decode(file_get_contents("php://input"), true);
    if (!is_array($input)) {
        http_response_code(400);
        echo json_encode(["error" => "Payload JSON tidak valid."]);
        $conn->close();
        exit;
    }

    $kode     = strtoupper(trim($input["kode_barang"] ?? ""));
    $nama     = trim($input["nama_barang"] ?? "");
    $kategori = trim($input["kategori"] ?? "");
    $merek    = trim($input["merek"] ?? "");
    $stok     = (int) ($input["stok"] ?? 0);
    $satuan   = trim($input["satuan"] ?? "Unit");
    $harga    = (int) ($input["harga_satuan"] ?? 0);
    $lokasi   = trim($input["lokasi_gudang"] ?? "");
    $kondisi  = trim($input["kondisi"] ?? "Baik");
    $tanggal  = trim($input["tanggal_masuk"] ?? date("Y-m-d"));

    if ($kode === "" || $nama === "" || $kategori === "" || $merek === "" || $lokasi === "") {
        http_response_code(400);
        echo json_encode(["error" => "Kode, nama, kategori, merek, dan lokasi gudang wajib diisi."]);
        $conn->close();
        exit;
    }

    $stmt = $conn->prepare("
        INSERT INTO barang (
            kode_barang, nama_barang, kategori, merek, stok, satuan,
            harga_satuan, lokasi_gudang, kondisi, tanggal_masuk, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NOW())
    ");
    $stmt->bind_param(
        "ssssisisss",
        $kode, $nama, $kategori, $merek, $stok, $satuan,
        $harga, $lokasi, $kondisi, $tanggal
    );

    if ($stmt->execute()) {
        http_response_code(201);
        echo json_encode([
            "id"      => $stmt->insert_id,
            "message" => "Barang berhasil ditambahkan."
        ]);
    } else {
        http_response_code(409);
        echo json_encode(["error" => "Gagal menyimpan data: " . $stmt->error]);
    }
    $stmt->close();
} else {
    http_response_code(405);
    echo json_encode(["error" => "Method tidak didukung."]);
}

$conn->close();
?>
