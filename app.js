// =========================================================
// KONFIGURASI & PEMANGGILAN API (FETCH)
// =========================================================
const API = {
  getStats: async () => {
    const res = await fetch("/api/stats");
    if (!res.ok) throw new Error("Gagal memuat statistik");
    return res.json();
  },
  getItems: async (query) => {
    const res = await fetch(`/api/items?${query}`);
    if (!res.ok) throw new Error("Gagal memuat data barang");
    return res.json();
  },
  createItem: (payload) =>
    fetch("/api/items", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateItem: (id, payload) =>
    fetch(`/api/items/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteItem: (id) => fetch(`/api/items/${id}`, { method: "DELETE" }),
  reseed: () => fetch("/api/reseed", { method: "POST" }),
};

const state = {
  page: 1,
  limit: 10,
  q: "",
  kategori: "Semua",
  lokasi: "Semua",
  kondisi: "Semua",
  stok_status: "Semua",
  sort_by: "id",
  sort_dir: "asc",
};

let categoryChartInstance = null;
let latestCategoryData = [];

const CAT_COLORS = {
  Elektronik: "#4f46e5",
  "Pecah Belah": "#d97706",
  ATK: "#059669",
};

const fmtNum = (n) => new Intl.NumberFormat("id-ID").format(Number(n || 0));
const fmtRp = (n) => "Rp " + new Intl.NumberFormat("id-ID").format(Number(n || 0));

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(msg, isError = false) {
  const container = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast${isError ? " error" : ""}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

async function fetchStats() {
  const data = await API.getStats();
  renderStats(data);
}

function renderStats(data) {
  const s = data.summary;
  document.getElementById("dbCountText").textContent = `SQLite · ${fmtNum(s.total_records)} Records`;
  document.getElementById("kpiTotalRecords").textContent = fmtNum(s.total_records);
  document.getElementById("kpiTotalStok").textContent = fmtNum(s.total_stok) + " unit";
  document.getElementById("kpiTotalNilai").textContent = fmtRp(s.total_nilai_aset);
  document.getElementById("kpiAvgHarga").textContent = `Rata-rata harga: ${fmtRp(s.rata_rata_harga)}`;
  document.getElementById("kpiStokMenipis").textContent = fmtNum(s.stok_menipis) + " item";
  document.getElementById("kpiStokHabis").textContent = `Stok habis (0): ${fmtNum(s.stok_habis)} item`;

  // Category breakdown
  const maxCat = Math.max(1, ...data.by_category.map((c) => c.jumlah_item));
  const catHtml = data.by_category
    .map((c) => {
      const pct = Math.round((c.jumlah_item / Math.max(1, s.total_records)) * 100);
      const barW = Math.round((c.jumlah_item / maxCat) * 100);
      const color = CAT_COLORS[c.kategori] || "#4f46e5";
      return `
        <div class="stat-row">
          <div class="stat-row-top">
            <span class="stat-name">
              <span class="dot" style="background:${color}"></span>
              ${escapeHtml(c.kategori)}
            </span>
            <span class="stat-meta">
              <strong>${fmtNum(c.jumlah_item)}</strong> item (${pct}%) &middot;
              ${fmtNum(c.total_stok)} stok &middot;
              ${fmtRp(c.total_nilai)}
            </span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${barW}%;background:${color}"></div>
          </div>
        </div>
      `;
    })
    .join("");
  document.getElementById("categoryStats").innerHTML = catHtml;
  latestCategoryData = data.by_category || [];
  renderCategoryChart(latestCategoryData);

  // Warehouse breakdown
  const maxWh = Math.max(1, ...data.by_warehouse.map((w) => w.total_nilai));
  const whHtml = data.by_warehouse
    .map((w) => {
      const barW = Math.max(4, Math.round((w.total_nilai / maxWh) * 100));
      return `
        <div class="stat-row">
          <div class="stat-row-top">
            <span class="stat-name">${escapeHtml(w.lokasi_gudang)}</span>
            <span class="stat-meta">
              ${fmtNum(w.jumlah_item)} item &middot; ${fmtNum(w.total_stok)} stok &middot;
              <strong>${fmtRp(w.total_nilai)}</strong>
            </span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${barW}%;background:#0ea5e9"></div>
          </div>
        </div>
      `;
    })
    .join("");
  document.getElementById("warehouseStats").innerHTML = whHtml;

  // Monthly SVG chart
  renderMonthlyChart(data.monthly_trend);

  // Top assets
  const topHtml = data.top_assets
    .map(
      (a) => `
      <div class="asset-item">
        <div>
          <div class="asset-title">${escapeHtml(a.nama_barang)}</div>
          <div class="asset-sub">${escapeHtml(a.kode_barang)} &middot; ${escapeHtml(a.kategori)} &middot; ${fmtNum(a.stok)} unit &middot; ${escapeHtml(a.lokasi_gudang)}</div>
        </div>
        <div class="asset-val">${fmtRp(a.total_nilai)}</div>
      </div>
    `
    )
    .join("");
  document.getElementById("topAssetsList").innerHTML = topHtml;

  const condHtml = data.by_condition
    .map((c) => `<span class="cond-pill">${escapeHtml(c.kondisi)}: <strong>${fmtNum(c.jumlah)}</strong></span>`)
    .join("");
  document.getElementById("conditionStats").innerHTML = condHtml;
}

function renderCategoryChart(categories) {
  const canvas = document.getElementById("categoryChart");
  if (!canvas || !categories || categories.length === 0) return;

  if (typeof Chart === "undefined") {
    canvas.parentElement.innerHTML = "<p class='kpi-sub'>Chart.js gagal dimuat.</p>";
    return;
  }

  if (typeof ChartDataLabels !== "undefined") {
    Chart.register(ChartDataLabels);
  }

  if (categoryChartInstance) {
    categoryChartInstance.destroy();
  }

  const labels = categories.map((c) => c.kategori);
  const values = categories.map((c) => c.jumlah_item);
  const bgColors = labels.map((l) => (CAT_COLORS[l] || "#4f46e5") + "cc");
  const borderColors = labels.map((l) => CAT_COLORS[l] || "#4f46e5");

  categoryChartInstance = new Chart(canvas.getContext("2d"), {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Jumlah Barang",
          data: values,
          backgroundColor: bgColors,
          borderColor: borderColors,
          borderWidth: 1.5,
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      layout: { padding: { top: 24 } },
      plugins: {
        legend: { display: false },
        datalabels: {
          anchor: "end",
          align: "top",
          color: "#0f172a",
          font: { weight: "700", size: 12 },
          formatter: (val) => fmtNum(val),
        },
      },
      scales: {
        y: {
          beginAtZero: true,
          suggestedMax: Math.max(...values) * 1.18,
          grid: { color: "#f1f5f9" },
        },
        x: {
          grid: { display: false },
        },
      },
    },
  });
}

function renderMonthlyChart(trend) {
  const container = document.getElementById("monthlyChart");
  if (!trend || trend.length === 0) {
    container.innerHTML = "<p class='kpi-sub'>Belum ada data bulanan.</p>";
    return;
  }
  const w = 520;
  const h = 190;
  const padL = 28;
  const padR = 10;
  const padT = 18;
  const padB = 28;
  const maxVal = Math.max(1, ...trend.map((d) => d.jumlah_item));
  const chartW = w - padL - padR;
  const chartH = h - padT - padB;
  const barSlot = chartW / trend.length;
  const barW = Math.max(12, barSlot * 0.62);

  const bars = trend
    .map((d, i) => {
      const bh = Math.max(2, (d.jumlah_item / maxVal) * chartH);
      const x = padL + i * barSlot + (barSlot - barW) / 2;
      const y = padT + chartH - bh;
      const label = d.bulan.slice(2);
      return `
        <g>
          <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="4" fill="#4f46e5">
            <title>${d.bulan}: ${d.jumlah_item} item (${fmtNum(d.total_stok)} stok)</title>
          </rect>
          <text x="${(x + barW / 2).toFixed(1)}" y="${(y - 4).toFixed(1)}" text-anchor="middle" font-size="10" fill="#475569" font-weight="600">${d.jumlah_item}</text>
          <text x="${(x + barW / 2).toFixed(1)}" y="${(h - 8).toFixed(1)}" text-anchor="middle" font-size="10" fill="#64748b">${label}</text>
        </g>
      `;
    })
    .join("");

  container.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" width="100%" height="190" role="img" aria-label="Grafik tren barang masuk 12 bulan">
      <line x1="${padL}" y1="${padT + chartH}" x2="${w - padR}" y2="${padT + chartH}" stroke="#e2e8f0" stroke-width="1" />
      ${bars}
    </svg>
  `;
}

function buildQueryParams() {
  const qs = new URLSearchParams({
    page: String(state.page),
    limit: String(state.limit),
    q: state.q,
    kategori: state.kategori,
    lokasi: state.lokasi,
    kondisi: state.kondisi,
    stok_status: state.stok_status,
    sort_by: state.sort_by,
    sort_dir: state.sort_dir,
  });
  return qs.toString();
}

async function fetchItems() {
  const data = await API.getItems(buildQueryParams());
  renderTable(data.items, data.pagination);
}

function categoryBadge(cat) {
  if (cat === "Elektronik") return `<span class="badge badge-elektronik">Elektronik</span>`;
  if (cat === "Pecah Belah") return `<span class="badge badge-pecah-belah">Pecah Belah</span>`;
  return `<span class="badge badge-atk">ATK</span>`;
}

function conditionBadge(cond) {
  if (cond === "Baik") return `<span class="badge badge-baik">Baik</span>`;
  if (cond === "Perlu Cek") return `<span class="badge badge-cek">Perlu Cek</span>`;
  return `<span class="badge badge-rusak">${escapeHtml(cond)}</span>`;
}

function renderTable(items, pag) {
  const tbody = document.getElementById("tableBody");
  if (!items.length) {
    tbody.innerHTML = `<tr><td colspan="11" class="loading-cell">Tidak ada data barang yang sesuai dengan filter.</td></tr>`;
  } else {
    tbody.innerHTML = items
      .map((item) => {
        const stokCls = item.stok < 15 ? "stok-low" : "";
        return `
          <tr>
            <td><span class="code-pill">${escapeHtml(item.kode_barang)}</span></td>
            <td><strong>${escapeHtml(item.nama_barang)}</strong></td>
            <td>${categoryBadge(item.kategori)}</td>
            <td>${escapeHtml(item.merek)}</td>
            <td class="num ${stokCls}">${fmtNum(item.stok)} ${escapeHtml(item.satuan)}</td>
            <td class="num">${fmtRp(item.harga_satuan)}</td>
            <td class="num"><strong>${fmtRp(item.total_nilai)}</strong></td>
            <td>${escapeHtml(item.lokasi_gudang)}</td>
            <td>${conditionBadge(item.kondisi)}</td>
            <td>${escapeHtml(item.tanggal_masuk)}</td>
            <td>
              <div class="row-actions">
                <button class="btn-xs" onclick='openEditModal(${JSON.stringify(item)})'>Edit</button>
                <button class="btn-xs danger" onclick="deleteItem(${item.id}, '${escapeHtml(item.kode_barang)}')">Hapus</button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  const start = pag.total === 0 ? 0 : (pag.page - 1) * pag.limit + 1;
  const end = Math.min(pag.total, pag.page * pag.limit);
  document.getElementById("paginationInfo").textContent =
    `Menampilkan ${fmtNum(start)}–${fmtNum(end)} dari ${fmtNum(pag.total)} data (Halaman ${pag.page}/${pag.total_pages})`;

  renderPagination(pag.page, pag.total_pages);
}

function renderPagination(current, totalPages) {
  const box = document.getElementById("paginationControls");
  const buttons = [];

  buttons.push(`<button class="page-btn" ${current <= 1 ? "disabled" : ""} onclick="goToPage(${current - 1})">&laquo;</button>`);

  const start = Math.max(1, current - 2);
  const end = Math.min(totalPages, current + 2);

  if (start > 1) {
    buttons.push(`<button class="page-btn" onclick="goToPage(1)">1</button>`);
    if (start > 2) buttons.push(`<span class="pagination-info">...</span>`);
  }

  for (let p = start; p <= end; p++) {
    buttons.push(`<button class="page-btn ${p === current ? "active" : ""}" onclick="goToPage(${p})">${p}</button>`);
  }

  if (end < totalPages) {
    if (end < totalPages - 1) buttons.push(`<span class="pagination-info">...</span>`);
    buttons.push(`<button class="page-btn" onclick="goToPage(${totalPages})">${totalPages}</button>`);
  }

  buttons.push(`<button class="page-btn" ${current >= totalPages ? "disabled" : ""} onclick="goToPage(${current + 1})">&raquo;</button>`);
  box.innerHTML = buttons.join("");
}

window.goToPage = function (p) {
  state.page = p;
  fetchItems();
};

function openAddModal() {
  document.getElementById("modalTitle").textContent = "Tambah Barang Baru";
  document.getElementById("fieldId").value = "";
  document.getElementById("itemForm").reset();
  document.getElementById("fieldTanggal").value = new Date().toISOString().slice(0, 10);
  document.getElementById("formError").classList.add("hidden");
  document.getElementById("itemModal").classList.remove("hidden");
}

window.openEditModal = function (item) {
  document.getElementById("modalTitle").textContent = `Edit Barang — ${item.kode_barang}`;
  document.getElementById("fieldId").value = item.id;
  document.getElementById("fieldKode").value = item.kode_barang;
  document.getElementById("fieldKategori").value = item.kategori;
  document.getElementById("fieldNama").value = item.nama_barang;
  document.getElementById("fieldMerek").value = item.merek;
  document.getElementById("fieldSatuan").value = item.satuan;
  document.getElementById("fieldStok").value = item.stok;
  document.getElementById("fieldHarga").value = item.harga_satuan;
  document.getElementById("fieldLokasi").value = item.lokasi_gudang;
  document.getElementById("fieldKondisi").value = item.kondisi;
  document.getElementById("fieldTanggal").value = item.tanggal_masuk;
  document.getElementById("formError").classList.add("hidden");
  document.getElementById("itemModal").classList.remove("hidden");
};

function closeModal() {
  document.getElementById("itemModal").classList.add("hidden");
}

window.deleteItem = async function (id, kode) {
  if (!confirm(`Hapus barang ${kode} dari database?`)) return;
  const res = await API.deleteItem(id);
  const data = await res.json();
  if (!res.ok) {
    showToast(data.error || "Gagal menghapus barang", true);
    return;
  }
  showToast(`Barang ${kode} berhasil dihapus`);
  await Promise.all([fetchStats(), fetchItems()]);
};

async function handleFormSubmit(e) {
  e.preventDefault();
  const id = document.getElementById("fieldId").value;
  const payload = {
    kode_barang: document.getElementById("fieldKode").value,
    kategori: document.getElementById("fieldKategori").value,
    nama_barang: document.getElementById("fieldNama").value,
    merek: document.getElementById("fieldMerek").value,
    satuan: document.getElementById("fieldSatuan").value,
    stok: Number(document.getElementById("fieldStok").value),
    harga_satuan: Number(document.getElementById("fieldHarga").value),
    lokasi_gudang: document.getElementById("fieldLokasi").value,
    kondisi: document.getElementById("fieldKondisi").value,
    tanggal_masuk: document.getElementById("fieldTanggal").value,
  };

  const res = id ? await API.updateItem(id, payload) : await API.createItem(payload);
  const data = await res.json();
  if (!res.ok) {
    const errEl = document.getElementById("formError");
    errEl.textContent = data.error || "Terjadi kesalahan saat menyimpan.";
    errEl.classList.remove("hidden");
    return;
  }
  closeModal();
  showToast(data.message || "Data tersimpan");
  await Promise.all([fetchStats(), fetchItems()]);
}

function setupEvents() {
  let searchTimer = null;
  document.getElementById("searchInput").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.q = e.target.value.trim();
      state.page = 1;
      fetchItems();
    }, 250);
  });

  document.getElementById("categoryTabs").addEventListener("click", (e) => {
    const btn = e.target.closest(".tab");
    if (!btn) return;
    document.querySelectorAll("#categoryTabs .tab").forEach((t) => t.classList.remove("active"));
    btn.classList.add("active");
    state.kategori = btn.dataset.cat;
    state.page = 1;
    fetchItems();
  });

  document.getElementById("filterLokasi").addEventListener("change", (e) => {
    state.lokasi = e.target.value;
    state.page = 1;
    fetchItems();
  });

  document.getElementById("filterKondisi").addEventListener("change", (e) => {
    state.kondisi = e.target.value;
    state.page = 1;
    fetchItems();
  });

  document.getElementById("filterStok").addEventListener("change", (e) => {
    state.stok_status = e.target.value;
    state.page = 1;
    fetchItems();
  });

  document.getElementById("limitSelect").addEventListener("change", (e) => {
    state.limit = Number(e.target.value);
    state.page = 1;
    fetchItems();
  });

  document.querySelectorAll(".data-table th.sortable").forEach((th) => {
    th.addEventListener("click", () => {
      const col = th.dataset.sort;
      if (state.sort_by === col) {
        state.sort_dir = state.sort_dir === "asc" ? "desc" : "asc";
      } else {
        state.sort_by = col;
        state.sort_dir = "asc";
      }
      state.page = 1;
      fetchItems();
    });
  });

  document.getElementById("btnAdd").addEventListener("click", openAddModal);
  document.getElementById("btnCloseModal").addEventListener("click", closeModal);
  document.getElementById("btnCancelModal").addEventListener("click", closeModal);
  document.getElementById("itemForm").addEventListener("submit", handleFormSubmit);

  document.getElementById("btnExport").addEventListener("click", () => {
    window.location.href = `/api/export?${buildQueryParams()}`;
  });

  document.getElementById("btnExcelKategori").addEventListener("click", () => {
    if (typeof XLSX === "undefined" || !latestCategoryData.length) {
      showToast("Data atau library Excel belum siap", true);
      return;
    }
    const rows = latestCategoryData.map((c) => ({
      Kategori: c.kategori,
      "Jumlah Barang": c.jumlah_item,
      "Total Stok": c.total_stok,
      "Total Nilai Aset (Rp)": c.total_nilai,
    }));
    const ws = XLSX.utils.json_to_sheet(rows);
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, "Rekap Kategori");
    XLSX.writeFile(wb, "rekap_kategori_pt_abc.xlsx");
    showToast("Berhasil mengunduh rekap_kategori_pt_abc.xlsx");
  });

  document.getElementById("btnReseed").addEventListener("click", async () => {
    if (!confirm("Reset database ke 1.000 data dummy awal?")) return;
    const res = await API.reseed();
    if (res.ok) {
      showToast("Database berhasil di-reset ke 1.000 data dummy");
      state.page = 1;
      await Promise.all([fetchStats(), fetchItems()]);
    } else {
      showToast("Gagal me-reset database", true);
    }
  });
}

async function init() {
  setupEvents();
  try {
    await Promise.all([fetchStats(), fetchItems()]);
  } catch (err) {
    showToast(err.message || "Gagal memuat aplikasi", true);
  }
}

init();
