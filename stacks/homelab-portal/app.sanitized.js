const LOCAL_CREDS = window.PORTAL_CREDS || {};
const USE_REMOTE_IP = window.location.hostname === "100.85.147.14";

function serviceUrl(domainUrl, port) {
  if (USE_REMOTE_IP && port) {
    return `http://100.85.147.14:${port}`;
  }
  return domainUrl;
}

const SERVICES = [
  {
    id: "jellyfin",
    name: "Jellyfin",
    sub: "Filmes, Séries, Animes e TV ao vivo",
    icon: "🎬",
    cat: "midia",
    url: serviceUrl("http://jellyfin.casa", 8096),
    fallback: "http://192.168.68.123:8096",
    note: "Bibliotecas: Filmes, Séries e Animes. Transcodificação VAAPI e Open Subtitles ativos."
  },
  {
    id: "qbittorrent",
    name: "qBittorrent",
    sub: "Baixar torrents pelo navegador",
    icon: "🧲",
    cat: "midia",
    url: serviceUrl("http://qbit.casa", 8082),
    fallback: "http://192.168.68.123:8082",
    note: "Use as categorias Filme, Serie, Anime ou Outros para ir direto ao Jellyfin."
  },
  {
    id: "filebrowser",
    name: "FileBrowser Quantum",
    sub: "Enviar e gerenciar arquivos na web",
    icon: "📂",
    cat: "midia",
    url: serviceUrl("http://arquivos.casa", 8081),
    fallback: "http://192.168.68.123:8081",
    note: "Pasta raiz: /srv/midia (Filmes, Series, Animes, Outros)."
  },
  {
    id: "smb",
    name: "Finder / SMB (Mac)",
    sub: "Pasta de rede nativa no macOS",
    icon: "💻",
    cat: "midia",
    url: "smb://192.168.68.123/Midia",
    fallback: "smb://192.168.68.123/Midia",
    openDisabled: true,
    note: "No Finder pressione Cmd + K e cole smb://192.168.68.123/Midia."
  },
  {
    id: "homeassistant",
    name: "Home Assistant",
    sub: "Automação residencial",
    icon: "🏡",
    cat: "casa",
    url: serviceUrl("http://ha.casa", 8123),
    fallback: "http://192.168.68.123:8123",
    note: "Porta 8123 • Acesso com a conta configurada no Home Assistant."
  },
  {
    id: "argus",
    name: "Argus",
    sub: "Central de monitoramento (CCTV)",
    icon: "🛰️",
    cat: "casa",
    url: serviceUrl("http://argus.casa", 8080),
    fallback: "http://192.168.68.123:8080",
    note: "Serviço rodando na porta 8080."
  },
  {
    id: "go2rtc",
    name: "go2rtc",
    sub: "Streaming de câmeras RTSP/WebRTC",
    icon: "📹",
    cat: "casa",
    url: serviceUrl("http://go2rtc.casa", 1984),
    fallback: "http://192.168.68.123:1984",
    note: "Interface web na porta 1984 (RTSP na 8554)."
  },
  {
    id: "adguard",
    name: "AdGuard Home",
    sub: "DNS local, bloqueio e exceções Xbox",
    icon: "🛡️",
    cat: "sistema",
    url: serviceUrl("http://dns.casa", 8083),
    fallback: "http://192.168.68.123:8083",
    note: "DNS na porta 53 • Unbound recursivo local (DNSSEC), cache 128 MB e domínios .casa."
  },
  {
    id: "scrutiny",
    name: "Scrutiny",
    sub: "Saúde SMART e temperatura do SSD",
    icon: "💿",
    cat: "sistema",
    url: serviceUrl("http://smart.casa", 8084),
    fallback: "http://192.168.68.123:8084",
    note: "Monitoramento do SSD P3-128 (/dev/sda) com coleta automática a cada 6h."
  },
  {
    id: "afya",
    name: "Afya Canvas",
    sub: "Assistente acadêmico local",
    icon: "🎓",
    cat: "sistema",
    url: serviceUrl("http://afya.casa", 3000),
    fallback: "http://192.168.68.123:3000",
    note: "Rodando na porta 3000."
  },
  {
    id: "ssh",
    name: "SSH (Terminal)",
    sub: "Acesso remoto ao Debian",
    icon: "🖥️",
    cat: "sistema",
    url: USE_REMOTE_IP ? "ssh debian@100.85.147.14" : "ssh debian@192.168.68.123",
    fallback: "192.168.68.123:22",
    openDisabled: true,
    note: "Usuário sudo do servidor Debian (192.168.68.123 / Tailscale 100.85.147.14)."
  }
];

const grid = document.getElementById("grid");
const searchInput = document.getElementById("search");
const toast = document.getElementById("toast");
let activeCat = "all";
let serviceStatus = {};
let adguardEnabled = true;
let toastTimer;

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("portal-theme", theme);
  document.getElementById("btn-theme").textContent = theme === "dark" ? "☀️ Claro" : "🌙 Escuro";
}

function toggleTheme() {
  const cur = document.documentElement.getAttribute("data-theme") || "dark";
  applyTheme(cur === "dark" ? "light" : "dark");
}

applyTheme(localStorage.getItem("portal-theme") || "dark");

function showToast(msg) {
  toast.textContent = msg;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
}

async function copyText(text, label = "Copiado!") {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
  }
  showToast(label);
}

function setBarColor(el, pct, warnAt = 65, dangerAt = 85) {
  el.style.width = Math.min(100, Math.max(0, pct)) + "%";
  if (pct >= dangerAt) el.style.backgroundColor = "var(--red)";
  else if (pct >= warnAt) el.style.backgroundColor = "var(--amber)";
  else el.style.backgroundColor = "var(--green)";
}

function formatBackupTime(ts) {
  if (!ts) return "Sem registro";
  // formato esperado: YYYY-MM-DD_HHMMSS
  const m = String(ts).match(/^(\d{4})-(\d{2})-(\d{2})_(\d{2})(\d{2})/);
  if (m) return `${m[3]}/${m[2]}/${m[1]} ${m[4]}:${m[5]}`;
  return ts;
}

function renderMediaUsage(media) {
  const list = document.getElementById("media-list");
  const totalEl = document.getElementById("media-total");
  if (!media || !media.folders) {
    totalEl.textContent = "--";
    list.innerHTML = `<div class="stat-sub">Indisponível</div>`;
    return;
  }
  totalEl.textContent = `${media.total_gb} GB`;
  const maxGb = Math.max(media.total_gb, 0.1);
  list.innerHTML = media.folders.map(f => {
    const pct = Math.min(100, Math.round((f.gb / maxGb) * 100));
    const display = f.gb >= 0.01 ? `${f.gb} GB` : `${Math.round(f.bytes / (1024 * 1024))} MB`;
    return `
      <div class="media-item">
        <div class="media-top">
          <span>${f.name}</span>
          <strong>${display}</strong>
        </div>
        <div class="bar-track media-bar">
          <div class="bar-fill" style="width:${f.bytes > 0 ? Math.max(pct, 3) : 0}%; background:var(--accent)"></div>
        </div>
      </div>
    `;
  }).join("");
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderBlockedItemHtml(item, idx, source) {
  const count = Number(item.count || 1);
  const badge = count > 1 ? `<span class="blocked-count">×${count}</span>` : "";
  const listText = item.list ? `Lista: ${escapeHtml(item.list)}` : "Bloqueado";
  const title = `${item.domain}${count > 1 ? ` (×${count})` : ""}${item.list ? ` • ${item.list}` : ""} — ${item.client}`;
  return `
    <div class="blocked-item" title="${escapeHtml(title)}">
      <div class="blocked-top">
        <span class="blocked-domain">${escapeHtml(item.domain)}</span>
        ${badge}
        <span class="blocked-meta">${escapeHtml(item.client)}${item.time ? ` • ${escapeHtml(item.time)}` : ""}</span>
      </div>
      <div class="blocked-bottom">
        <div class="blocked-source">${listText}</div>
        <button class="detail-btn" type="button" onclick="openBlockDetail(${idx}, '${source}')">Detalhes</button>
      </div>
    </div>
  `;
}

function renderAdguard(adg) {
  const pill = document.getElementById("adg-pill");
  const btn = document.getElementById("btn-adg-toggle");
  const qEl = document.getElementById("adg-queries");
  const bEl = document.getElementById("adg-blocked");
  const mEl = document.getElementById("adg-ms");
  const listEl = document.getElementById("adg-blocked-list");

  if (!adg || !adg.available) {
    pill.textContent = "Offline";
    pill.className = "pill err";
    btn.disabled = true;
    qEl.textContent = "--";
    bEl.textContent = "--";
    mEl.textContent = "--";
    listEl.innerHTML = `<div class="stat-sub">Indisponível</div>`;
    return;
  }

  btn.disabled = false;
  adguardEnabled = Boolean(adg.protection_enabled);
  pill.textContent = adguardEnabled ? "Ativo" : "Pausado";
  pill.className = adguardEnabled ? "pill ok" : "pill paused";
  btn.textContent = adguardEnabled ? "Pausar 5 min" : "Reativar agora";

  qEl.textContent = adg.queries.toLocaleString("pt-BR");
  bEl.textContent = `${adg.blocked_percent}%`;
  mEl.textContent = `${adg.avg_ms} ms`;

  const blocked = adg.recent_blocked || [];
  recentBlockedItems = blocked;
  if (!blocked.length) {
    listEl.innerHTML = `<div class="stat-sub">Nenhum bloqueio recente.</div>`;
    return;
  }
  listEl.innerHTML = blocked.map((item, idx) => renderBlockedItemHtml(item, idx, "recent")).join("");
}

async function toggleAdguard() {
  const btn = document.getElementById("btn-adg-toggle");
  btn.disabled = true;
  const endpoint = adguardEnabled ? "/api/adguard/pause" : "/api/adguard/resume";
  try {
    const res = await fetch(endpoint, { method: "POST" });
    const d = await res.json();
    showToast(d.message || "Atualizado!");
    await fetchStatus();
  } catch {
    showToast("Erro ao comunicar com o AdGuard Home.");
    btn.disabled = false;
  }
}

async function fetchStatus() {
  try {
    const res = await fetch("/api/status", { cache: "no-store" });
    if (!res.ok) return;
    const d = await res.json();

    document.getElementById("stat-cpu").textContent = `${d.cpu_percent}%`;
    setBarColor(document.getElementById("bar-cpu"), d.cpu_percent);

    document.getElementById("stat-ram").textContent = `${d.memory.percent}%`;
    document.getElementById("sub-ram").textContent = `${d.memory.used_gb} / ${d.memory.total_gb} GB`;
    setBarColor(document.getElementById("bar-ram"), d.memory.percent);

    if (d.temp_c !== null && d.temp_c !== undefined) {
      document.getElementById("stat-temp").textContent = `${d.temp_c} °C`;
      const tPct = Math.min(100, Math.max(0, (d.temp_c / 90) * 100));
      setBarColor(document.getElementById("bar-temp"), tPct);
      document.getElementById("sub-temp").textContent = d.temp_c < 60 ? "Temperatura normal" : "Aquecido";
    }

    const diskCard = document.getElementById("card-disk");
    diskCard.classList.remove("warn", "danger");
    document.getElementById("stat-disk").textContent = `${d.disk.free_gb} GB`;
    let diskMsg = `${d.disk.used_gb} usados de ${d.disk.total_gb} GB (${d.disk.percent}%)`;
    if (d.disk.percent >= 85) {
      diskCard.classList.add("danger");
      diskMsg = `⚠️ Espaço crítico! ${diskMsg}`;
    } else if (d.disk.percent >= 75) {
      diskCard.classList.add("warn");
      diskMsg = `⚠️ Atenção: ${diskMsg}`;
    }
    document.getElementById("sub-disk").textContent = diskMsg;
    setBarColor(document.getElementById("bar-disk"), d.disk.percent, 75, 85);

    if (d.uptime) {
      document.getElementById("sys-uptime").textContent = `Uptime: ${d.uptime.label}`;
    }

    if (d.tailscale) {
      const badge = document.getElementById("badge-tailscale");
      const sysTs = document.getElementById("sys-tailscale");
      badge.classList.remove("online", "offline");
      if (d.tailscale.online) {
        badge.classList.add("online");
        badge.textContent = `Tailscale: ${d.tailscale.ip || "online"}`;
        sysTs.textContent = `Online (${d.tailscale.ip || "-"})`;
      } else {
        badge.classList.add("offline");
        badge.textContent = "Tailscale: offline";
        sysTs.textContent = "Offline";
      }
    }

    if (d.organizer) {
      const ok = d.organizer.timer_active && d.organizer.last_result === "success";
      document.getElementById("sys-organizer").textContent = ok
        ? "Timer ativo (OK)"
        : (d.organizer.timer_active ? `Ativo (${d.organizer.last_result})` : "Inativo");
    }

    if (d.last_backup && d.last_backup.timestamp) {
      document.getElementById("sys-backup").textContent = formatBackupTime(d.last_backup.timestamp);
    } else {
      document.getElementById("sys-backup").textContent = "Não registrado";
    }

    const ssdEl = document.getElementById("sys-ssd");
    if (d.ssd_smart && d.ssd_smart.available) {
      const parts = [d.ssd_smart.passed ? "Saudável" : "Alerta"];
      if (d.ssd_smart.temp_c !== null && d.ssd_smart.temp_c !== undefined) {
        parts.push(`${d.ssd_smart.temp_c}°C`);
      }
      if (d.ssd_smart.power_on_days !== null && d.ssd_smart.power_on_days !== undefined) {
        parts.push(`${d.ssd_smart.power_on_days}d`);
      }
      ssdEl.textContent = parts.join(" • ");
      ssdEl.style.color = d.ssd_smart.passed ? "var(--green)" : "var(--red)";
    } else {
      ssdEl.textContent = "Indisponível";
      ssdEl.style.color = "var(--muted)";
    }

    renderAdguard(d.adguard);
    renderMediaUsage(d.media_usage);

    serviceStatus = d.services || {};
    updateStatusDots();
  } catch (e) {}
}

function updateStatusDots() {
  for (const [id, ok] of Object.entries(serviceStatus)) {
    const dot = document.getElementById(`dot-${id}`);
    if (!dot) continue;
    dot.classList.remove("online", "offline");
    dot.classList.add(ok ? "online" : "offline");
    dot.title = ok ? "Online" : "Offline";
  }
}

async function organizeSeries() {
  const btn = document.getElementById("btn-organize");
  btn.disabled = true;
  btn.textContent = "⏳ Organizando...";
  try {
    const res = await fetch("/api/organize-series", { method: "POST" });
    const d = await res.json();
    showToast(d.output || "Organização concluída!");
  } catch {
    showToast("Erro ao executar organizador.");
  } finally {
    btn.disabled = false;
    btn.textContent = "🗂️ Organizar séries agora";
  }
}

function render() {
  const q = searchInput.value.trim().toLowerCase();
  const filtered = SERVICES.filter(s => {
    const catOk = activeCat === "all" || s.cat === activeCat;
    const creds = LOCAL_CREDS[s.id] || [];
    const blob = `${s.name} ${s.sub} ${s.url} ${s.fallback} ${s.note} ${creds.map(c => c.user).join(" ")}`.toLowerCase();
    return catOk && (!q || blob.includes(q));
  });

  if (!filtered.length) {
    grid.innerHTML = `<div class="empty">Nenhum serviço encontrado para "${q}".</div>`;
    return;
  }

  grid.innerHTML = filtered.map((s, idx) => {
    const creds = LOCAL_CREDS[s.id] || [];
    const credsHtml = creds.map((c, cIdx) => {
      const passId = `pass-${idx}-${cIdx}`;
      return `
        <div class="cred-row">
          <span class="cred-label">${c.label}</span>
          <span class="cred-val">${c.user}</span>
          <div class="cred-actions">
            <button class="mini-btn" onclick="copyText('${c.user}', 'Usuário copiado!')">Usuário</button>
          </div>
        </div>
        <div class="cred-row">
          <span class="cred-label">Senha</span>
          <span class="cred-val" id="${passId}" data-pass="${c.pass}" data-hidden="1">••••••</span>
          <div class="cred-actions">
            <button class="mini-btn" onclick="togglePass('${passId}', this)">Ver</button>
            <button class="mini-btn" onclick="copyText('${c.pass}', 'Senha copiada!')">Copiar</button>
          </div>
        </div>
      `;
    }).join("");

    const openBtn = s.openDisabled
      ? `<button class="open-btn" style="cursor:pointer" onclick="copyText('${s.url}', 'Endereço copiado!')">Copiar</button>`
      : `<a class="open-btn" href="${s.url}" target="_blank" rel="noopener">Abrir ↗</a>`;

    return `
      <article class="card">
        <div class="card-head">
          <div class="card-title-wrap">
            <div class="icon-box">${s.icon}</div>
            <div>
              <div class="card-title">
                <span class="status-dot" id="dot-${s.id}" title="Verificando..."></span>
                <span>${s.name}</span>
              </div>
              <div class="card-sub">${s.sub}</div>
            </div>
          </div>
          ${openBtn}
        </div>
        <div class="url-row">
          <span class="url-text" title="${s.url} (IP: ${s.fallback})">${s.url}</span>
          <button class="mini-btn" onclick="copyText('${s.url}', 'Link copiado!')">Copiar</button>
        </div>
        ${creds.length ? `<div class="creds">${credsHtml}</div>` : ""}
        <div class="note">${s.note}</div>
      </article>
    `;
  }).join("");

  updateStatusDots();
}

function togglePass(id, btn) {
  const el = document.getElementById(id);
  const hidden = el.dataset.hidden === "1";
  el.textContent = hidden ? el.dataset.pass : "••••••";
  el.dataset.hidden = hidden ? "0" : "1";
  btn.textContent = hidden ? "Ocultar" : "Ver";
}

document.getElementById("filters").addEventListener("click", (e) => {
  const btn = e.target.closest(".filter-btn");
  if (!btn) return;
  document.querySelectorAll(".filter-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  activeCat = btn.dataset.cat;
  render();
});

searchInput.addEventListener("input", render);
document.addEventListener("keydown", (e) => {
  if (e.key === "/" && document.activeElement !== searchInput && !["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) {
    e.preventDefault();
    searchInput.focus();
  }
  if (e.key === "Escape") {
    const detailModal = document.getElementById("block-detail-modal");
    if (detailModal && detailModal.classList.contains("open")) {
      closeBlockDetailModal();
      return;
    }
    closeFiltersModal();
    closeAllBlockedModal();
  }
});

let cachedFilters = [];
let editingFilterIdx = null;
let recentBlockedItems = [];
let allBlockedItems = [];
let allBlockedSearchTimer = null;
const allBlockedState = { page: 1, perPage: 20, totalPages: 1, mode: "grouped", search: "" };
let activeBlockedDomain = "";

function formatTimestamp(raw) {
  if (!raw) return "--";
  const m = String(raw).match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}:\d{2}:\d{2})/);
  if (m) return `${m[3]}/${m[2]}/${m[1]} ${m[4]}`;
  return raw;
}

function openBlockDetail(idx, source = "recent") {
  const list = source === "all" ? allBlockedItems : recentBlockedItems;
  const item = list[idx];
  if (!item) return;
  activeBlockedDomain = item.domain || "";
  document.getElementById("block-detail-domain").textContent = item.domain || "--";
  const clients = Array.isArray(item.clients) && item.clients.length ? item.clients.join(", ") : (item.client || "--");
  const rows = [
    ["Ocorrências (janela recente)", `${item.count || 1}×`],
    ["Lista responsável", item.list || "Não identificada"],
    ["Regra aplicada", item.rule || "--", true],
    ["Motivo (AdGuard)", item.reason || "--"],
    ["Tipo / Status DNS", `${item.qtype || "--"} • ${item.status || "--"}`],
    ["Tempo de resposta", `${item.elapsed_ms ?? 0} ms`],
    ["Último dispositivo", `${item.client || "--"}${item.client_ip && item.client !== item.client_ip ? ` (${item.client_ip})` : ""}`],
    ["Dispositivos afetados", clients],
    ["Último bloqueio", formatTimestamp(item.timestamp)],
  ];
  document.getElementById("block-detail-body").innerHTML = rows.map(([label, val, isMono]) => `
    <div class="detail-row">
      <span>${escapeHtml(label)}</span>
      <strong class="${isMono ? "mono" : ""}">${escapeHtml(val)}</strong>
    </div>
  `).join("");

  const modal = document.getElementById("block-detail-modal");
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
}

function closeBlockDetailModal() {
  const modal = document.getElementById("block-detail-modal");
  if (!modal) return;
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
}

function copyCurrentBlockedDomain() {
  if (activeBlockedDomain) {
    copyText(activeBlockedDomain, "Domínio copiado!");
  }
}

function openFiltersModal() {
  editingFilterIdx = null;
  const modal = document.getElementById("filters-modal");
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  loadFilters();
}

function closeFiltersModal() {
  editingFilterIdx = null;
  const modal = document.getElementById("filters-modal");
  if (!modal) return;
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
}

function handleModalBackdrop(e) {
  if (e.target.id === "filters-modal") {
    closeFiltersModal();
  } else if (e.target.id === "block-detail-modal") {
    closeBlockDetailModal();
  } else if (e.target.id === "all-blocked-modal") {
    closeAllBlockedModal();
  }
}

function openAllBlockedModal() {
  const modal = document.getElementById("all-blocked-modal");
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  loadAllBlocked(1, true);
}

function closeAllBlockedModal() {
  const modal = document.getElementById("all-blocked-modal");
  if (!modal) return;
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
}

function setAllBlockedMode(mode) {
  allBlockedState.mode = mode;
  document.getElementById("btn-mode-grouped").classList.toggle("accent", mode === "grouped");
  document.getElementById("btn-mode-all").classList.toggle("accent", mode === "all");
  loadAllBlocked(1, false);
}

function onAllBlockedSearch() {
  clearTimeout(allBlockedSearchTimer);
  allBlockedSearchTimer = setTimeout(() => {
    allBlockedState.search = document.getElementById("all-blocked-search").value.trim();
    loadAllBlocked(1, false);
  }, 220);
}

function changeAllBlockedPage(delta) {
  const target = allBlockedState.page + delta;
  if (target < 1 || target > allBlockedState.totalPages) return;
  loadAllBlocked(target, false);
}

async function loadAllBlocked(page = 1, refresh = false) {
  const listEl = document.getElementById("all-blocked-list");
  const sumEl = document.getElementById("all-blocked-summary");
  const infoEl = document.getElementById("all-blocked-page-info");
  const prevBtn = document.getElementById("btn-page-prev");
  const nextBtn = document.getElementById("btn-page-next");

  const params = new URLSearchParams({
    page: String(page),
    per_page: String(allBlockedState.perPage),
    mode: allBlockedState.mode,
    search: allBlockedState.search,
    refresh: refresh ? "1" : "0",
  });

  try {
    const res = await fetch(`/api/adguard/blocked?${params.toString()}`, { cache: "no-store" });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      sumEl.textContent = "Erro ao carregar bloqueios.";
      listEl.innerHTML = `<div class="stat-sub">Não foi possível consultar o AdGuard Home.</div>`;
      return;
    }

    allBlockedItems = d.items || [];
    allBlockedState.page = d.page;
    allBlockedState.totalPages = d.total_pages;

    const label = d.mode === "grouped" ? "domínios únicos" : "registros";
    sumEl.textContent = `${d.total} ${label} (de ${d.raw_total} bloqueios analisados)`;
    infoEl.textContent = `Página ${d.page} de ${d.total_pages} • ${d.total} itens`;
    prevBtn.disabled = d.page <= 1;
    nextBtn.disabled = d.page >= d.total_pages;

    if (!allBlockedItems.length) {
      listEl.innerHTML = `<div class="stat-sub">Nenhum bloqueio encontrado para esse filtro.</div>`;
      return;
    }
    listEl.innerHTML = allBlockedItems.map((item, idx) => renderBlockedItemHtml(item, idx, "all")).join("");
    listEl.scrollTop = 0;
  } catch {
    sumEl.textContent = "Erro de conexão.";
    listEl.innerHTML = `<div class="stat-sub">Não foi possível comunicar com a API.</div>`;
  }
}

function renderFiltersList() {
  const listEl = document.getElementById("filters-list");
  if (!cachedFilters.length) {
    listEl.innerHTML = `<div class="stat-sub">Nenhuma lista configurada.</div>`;
    return;
  }

  listEl.innerHTML = cachedFilters.map((f, idx) => {
    if (editingFilterIdx === idx) {
      return `
        <form class="filter-row" onsubmit="saveFilterEdit(event, ${idx})">
          <div class="filter-edit-form">
            <input id="edit-filter-name" type="text" value="${escapeHtml(f.name)}" placeholder="Nome da lista" required />
            <input id="edit-filter-url" type="url" value="${escapeHtml(f.url)}" placeholder="https://.../lista.txt" required />
            <div class="filter-edit-actions">
              <button class="mini-btn accent" type="submit" id="btn-save-filter">Salvar</button>
              <button class="mini-btn" type="button" onclick="cancelEditFilter()">Cancelar</button>
            </div>
          </div>
        </form>
      `;
    }
    return `
      <div class="filter-row ${f.enabled ? "" : "disabled"}">
        <div class="filter-info">
          <div class="filter-name">
            <span>${escapeHtml(f.name)}</span>
            <span class="pill ${f.enabled ? "ok" : ""}">${f.rules_count.toLocaleString("pt-BR")} regras</span>
          </div>
          <div class="filter-url" title="${escapeHtml(f.url)}">${escapeHtml(f.url)}</div>
        </div>
        <div class="filter-actions">
          <button class="mini-btn" onclick="startEditFilter(${idx})">Editar</button>
          <button class="mini-btn" onclick="toggleFilter(${idx})">${f.enabled ? "Desativar" : "Ativar"}</button>
          <button class="mini-btn danger" onclick="removeFilter(${idx})">Remover</button>
        </div>
      </div>
    `;
  }).join("");
}

function startEditFilter(idx) {
  editingFilterIdx = idx;
  renderFiltersList();
  const input = document.getElementById("edit-filter-name");
  if (input) input.focus();
}

function cancelEditFilter() {
  editingFilterIdx = null;
  renderFiltersList();
}

async function saveFilterEdit(e, idx) {
  e.preventDefault();
  const f = cachedFilters[idx];
  if (!f) return;
  const name = document.getElementById("edit-filter-name").value.trim();
  const url = document.getElementById("edit-filter-url").value.trim();
  const btn = document.getElementById("btn-save-filter");
  if (!name || !url) return;

  btn.disabled = true;
  btn.textContent = "Salvando...";
  try {
    const res = await fetch("/api/adguard/filters/update", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ old_url: f.url, name, url, enabled: f.enabled }),
    });
    const d = await res.json();
    showToast(d.message || (res.ok ? "Lista atualizada!" : "Erro ao salvar."));
    if (res.ok && d.ok) {
      editingFilterIdx = null;
      await loadFilters();
      fetchStatus();
    } else {
      btn.disabled = false;
      btn.textContent = "Salvar";
    }
  } catch {
    showToast("Erro ao salvar alterações.");
    btn.disabled = false;
    btn.textContent = "Salvar";
  }
}

async function loadFilters() {
  const listEl = document.getElementById("filters-list");
  const sumEl = document.getElementById("filters-summary");
  try {
    const res = await fetch("/api/adguard/filters", { cache: "no-store" });
    const d = await res.json();
    if (!res.ok || !d.ok) {
      sumEl.textContent = "Erro ao carregar listas.";
      listEl.innerHTML = `<div class="stat-sub">${escapeHtml(d.message || "Falha ao consultar AdGuard Home.")}</div>`;
      return;
    }
    cachedFilters = d.filters || [];
    sumEl.textContent = `${cachedFilters.length} listas • ${d.total_rules.toLocaleString("pt-BR")} regras ativas • ${d.user_rules_count || 0} exceções/regras próprias`;
    renderFiltersList();
  } catch {
    sumEl.textContent = "Erro de conexão.";
    listEl.innerHTML = `<div class="stat-sub">Não foi possível comunicar com a API.</div>`;
  }
}

async function addFilter(e) {
  e.preventDefault();
  const nameInput = document.getElementById("filter-name");
  const urlInput = document.getElementById("filter-url");
  const btn = document.getElementById("btn-add-filter");
  const name = nameInput.value.trim();
  const url = urlInput.value.trim();
  if (!name || !url) return;

  btn.disabled = true;
  btn.textContent = "Adicionando...";
  try {
    const res = await fetch("/api/adguard/filters/add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, url }),
    });
    const d = await res.json();
    showToast(d.message || (res.ok ? "Lista adicionada!" : "Erro ao adicionar."));
    if (res.ok && d.ok) {
      nameInput.value = "";
      urlInput.value = "";
      await loadFilters();
      fetchStatus();
    }
  } catch {
    showToast("Erro ao adicionar lista.");
  } finally {
    btn.disabled = false;
    btn.textContent = "+ Adicionar";
  }
}

async function toggleFilter(idx) {
  const f = cachedFilters[idx];
  if (!f) return;
  try {
    const res = await fetch("/api/adguard/filters/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: f.url, name: f.name, enabled: !f.enabled }),
    });
    const d = await res.json();
    showToast(d.message || "Atualizado!");
    await loadFilters();
    fetchStatus();
  } catch {
    showToast("Erro ao atualizar lista.");
  }
}

async function removeFilter(idx) {
  const f = cachedFilters[idx];
  if (!f) return;
  if (!confirm(`Remover a lista "${f.name}"?`)) return;
  try {
    const res = await fetch("/api/adguard/filters/remove", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: f.url }),
    });
    const d = await res.json();
    showToast(d.message || "Lista removida!");
    await loadFilters();
    fetchStatus();
  } catch {
    showToast("Erro ao remover lista.");
  }
}

async function refreshFilters() {
  const btn = document.getElementById("btn-refresh-filters");
  btn.disabled = true;
  btn.textContent = "Atualizando...";
  try {
    const res = await fetch("/api/adguard/filters/refresh", { method: "POST" });
    const d = await res.json();
    showToast(d.message || "Listas atualizadas!");
    await loadFilters();
    fetchStatus();
  } catch {
    showToast("Erro ao atualizar listas.");
  } finally {
    btn.disabled = false;
    btn.textContent = "↻ Atualizar";
  }
}

render();
fetchStatus();
setInterval(fetchStatus, 5000);
