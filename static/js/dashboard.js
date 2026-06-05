/* Dashboard — SocketIO client + UI logic */

"use strict";

// ---- State ----
let prevStatus = null;
let userInteracted = false;
let currentPage = 0;
const PAGE_SIZE = 10;

// ---- Helpers ----
function fmtTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString("id-ID", { timeZone: "Asia/Jakarta" });
}

function badgeHtml(status) {
  const cls = { HUJAN: "hujan", GERIMIS: "gerimis", CERAH: "cerah" }[status] || "cerah";
  return `<span class="badge badge-${cls}">${status}</span>`;
}

function setStatusCard(status, kondisi, rawValue, timestamp) {
  const cls = { HUJAN: "hujan", GERIMIS: "gerimis", CERAH: "cerah" }[status] || "cerah";

  const card = document.getElementById("status-card");
  const indicator = document.getElementById("status-indicator");
  const statusText = document.getElementById("status-text");
  const kondisiText = document.getElementById("kondisi-text");

  card.className = `card status-card ${cls}`;
  indicator.className = `status-indicator ${cls}`;
  statusText.textContent = status;
  kondisiText.textContent = kondisi || "—";

  // Detail card
  document.getElementById("detail-adc").textContent = rawValue != null ? rawValue : "—";
  document.getElementById("detail-time").textContent = fmtTime(timestamp);
}

function playAlarm() {
  if (!userInteracted) return;
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "square";
    osc.frequency.setValueAtTime(1000, ctx.currentTime);
    gain.gain.setValueAtTime(0.3, ctx.currentTime);
    gain.gain.linearRampToValueAtTime(0, ctx.currentTime + 0.8);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(ctx.currentTime);
    osc.stop(ctx.currentTime + 0.8);
  } catch (e) { /* ignore audio errors */ }
}

// ---- History rendering ----
function renderHistoryRow(r) {
  const status = r.status_cuaca || r.status;
  const cls = { HUJAN: "row-hujan", GERIMIS: "row-gerimis" }[status] || "";
  return `<tr class="${cls}">
    <td>${fmtTime(r.timestamp)}</td>
    <td>${badgeHtml(status)}</td>
    <td>${r.raw_value != null ? r.raw_value : (r.sensor_val != null ? r.sensor_val : "—")}</td>
    <td>${r.kondisi || "—"}</td>
  </tr>`;
}

function renderHistory(rows) {
  const tbody = document.getElementById("history-body");
  if (!rows || rows.length === 0) {
    tbody.innerHTML = '<tr><td colspan="4" class="empty-row">Belum ada data.</td></tr>';
    return;
  }
  tbody.innerHTML = rows.map(renderHistoryRow).join("");
}

function prependHistoryRow(r) {
  const tbody = document.getElementById("history-body");
  if (currentPage !== 0) return;

  const empty = tbody.querySelector(".empty-row");
  if (empty) tbody.innerHTML = "";

  const status = r.status_cuaca || r.status;
  const rawVal = r.raw_value != null ? r.raw_value : (r.sensor_val != null ? r.sensor_val : "—");
  const tr = document.createElement("tr");
  const cls = { HUJAN: "row-hujan", GERIMIS: "row-gerimis" }[status] || "";
  tr.className = cls;
  tr.innerHTML = `
    <td>${fmtTime(r.timestamp || new Date().toISOString())}</td>
    <td>${badgeHtml(status)}</td>
    <td>${rawVal}</td>
    <td>${r.kondisi || "—"}</td>`;
  tbody.insertBefore(tr, tbody.firstChild);

  // Keep max PAGE_SIZE rows
  const rows = tbody.querySelectorAll("tr");
  if (rows.length > PAGE_SIZE) rows[rows.length - 1].remove();
}

// ---- Stats rendering ----
function renderStats(data) {
  const total = data.total || 0;
  const by = data.by_status || {};
  const statuses = ["CERAH", "GERIMIS", "HUJAN"];
  statuses.forEach(s => {
    const count = by[s] || 0;
    const pct = total ? Math.round(count / total * 100) : 0;
    const key = s.toLowerCase();
    const bar = document.getElementById(`bar-${key}`);
    const pctEl = document.getElementById(`pct-${key}`);
    if (bar) bar.style.width = `${pct}%`;
    if (pctEl) pctEl.textContent = `${pct}%`;
  });
}

// ---- Pagination ----
function loadPage(page) {
  const offset = page * PAGE_SIZE;
  fetch(`/api/history?limit=${PAGE_SIZE}&offset=${offset}`)
    .then(r => r.json())
    .then(rows => {
      renderHistory(rows);
      currentPage = page;
      const hasMore = rows.length === PAGE_SIZE;
      document.getElementById("page-info").textContent = `Hal ${page + 1}`;
      document.getElementById("btn-prev").disabled = page === 0;
      document.getElementById("btn-next").disabled = !hasMore;
    })
    .catch(() => {});
}

// ---- Initialise ----
document.addEventListener("DOMContentLoaded", () => {
  // Track user interaction for audio unlock
  ["click", "keydown"].forEach(evt =>
    document.addEventListener(evt, () => { userInteracted = true; }, { once: true })
  );

  // Pagination buttons
  document.getElementById("btn-prev").addEventListener("click", () => loadPage(currentPage - 1));
  document.getElementById("btn-next").addEventListener("click", () => loadPage(currentPage + 1));

  // Connect SocketIO
  const socket = io();

  socket.on("connect", () => {
    document.getElementById("detail-device").textContent = "Online";
    const dot = document.getElementById("device-dot");
    dot.className = "device-dot online";
    socket.emit("request_status");
  });

  socket.on("disconnect", () => {
    document.getElementById("detail-device").textContent = "Offline";
    document.getElementById("device-dot").className = "device-dot offline";
  });

  socket.on("device_status", data => {
    const dot = document.getElementById("device-dot");
    dot.className = `device-dot ${data.online ? "online" : "offline"}`;
    document.getElementById("detail-device").textContent = data.online ? "Online" : "Offline";
  });

  socket.on("update", data => {
    const status = data.status_cuaca || data.status;
    const rawVal = data.raw_value != null ? data.raw_value : data.sensor_val;
    const isNewHujan = status === "HUJAN" && prevStatus !== "HUJAN";
    const alarmBanner = document.getElementById("alarm-banner");

    setStatusCard(status, data.kondisi, rawVal, data.timestamp);

    if (isNewHujan) {
      playAlarm();
      alarmBanner.classList.remove("hidden");
    } else if (status !== "HUJAN") {
      alarmBanner.classList.add("hidden");
    }

    prevStatus = status;
    prependHistoryRow(data);

    document.getElementById("last-sync").textContent = fmtTime(new Date().toISOString());
  });

  // Initial data fetch
  fetch("/api/status")
    .then(r => r.json())
    .then(data => {
      const status = data.status_cuaca || data.status;
      setStatusCard(status, data.kondisi, data.raw_value, data.timestamp);
      prevStatus = status;
      document.getElementById("last-sync").textContent = fmtTime(new Date().toISOString());
    })
    .catch(() => {});

  loadPage(0);

  fetch("/api/stats")
    .then(r => r.json())
    .then(renderStats)
    .catch(() => {});

  // 30-second fallback poll
  setInterval(() => {
    fetch("/api/status")
      .then(r => r.json())
      .then(data => {
        const status = data.status_cuaca || data.status;
        setStatusCard(status, data.kondisi, data.raw_value, data.timestamp);
      })
      .catch(() => {});

    fetch("/api/stats").then(r => r.json()).then(renderStats).catch(() => {});
  }, 30000);
});
