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

function renderAdguard(adg) {
  const pill = document.getElementById("adg-pill");
  const btn = document.getElementById("btn-adg-toggle");
  const qEl = document.getElementById("adg-queries");
  const bEl = document.getElementById("adg-blocked");
  const mEl = document.getElementById("adg-ms");

  if (!adg || !adg.available) {
    pill.textContent = "Offline";
    pill.className = "pill err";
    btn.disabled = true;
    qEl.textContent = "--";
    bEl.textContent = "--";
    mEl.textContent = "--";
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
  if (e.key === "/" && document.activeElement !== searchInput) {
    e.preventDefault();
    searchInput.focus();
  }
});

render();
fetchStatus();
setInterval(fetchStatus, 5000);
