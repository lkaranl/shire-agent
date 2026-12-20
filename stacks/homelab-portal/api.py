#!/usr/bin/env python3
"""API leve de telemetria e acoes rapidas para a Central do Servidor."""

import base64
import glob
import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
LAST_BACKUP_FILE = BASE_DIR / "last_backup.json"
MEDIA_ROOT = Path("/srv/midia")
MEDIA_FOLDERS = ["Filmes", "Series", "Animes", "Outros", "_incompletos"]
ADGUARD_URL = "http://127.0.0.1:8083"

SERVICES = {
    "jellyfin": 8096,
    "qbittorrent": 8082,
    "filebrowser": 8081,
    "smb": 445,
    "homeassistant": 8123,
    "argus": 8080,
    "go2rtc": 1984,
    "adguard": 8083,
    "scrutiny": 8084,
    "afya": 3000,
    "ssh": 22,
}

_cache: dict[str, tuple[float, object]] = {}


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def get_cached(key: str, ttl: float, fn):
    now = time.monotonic()
    hit = _cache.get(key)
    if hit and (now - hit[0]) < ttl:
        return hit[1]
    val = fn()
    _cache[key] = (now, val)
    return val


def read_cpu_times() -> tuple[int, int]:
    with open("/proc/stat", "r", encoding="utf-8") as f:
        parts = f.readline().split()[1:]
    vals = [int(x) for x in parts[:8]]
    idle = vals[3] + vals[4]
    total = sum(vals)
    return idle, total


def get_cpu_percent() -> float:
    idle1, total1 = read_cpu_times()
    time.sleep(0.15)
    idle2, total2 = read_cpu_times()
    dt = total2 - total1
    if dt <= 0:
        return 0.0
    return round((1.0 - (idle2 - idle1) / dt) * 100.0, 1)


def get_memory() -> dict:
    info = {}
    with open("/proc/meminfo", "r", encoding="utf-8") as f:
        for line in f:
            k, v = line.split(":", 1)
            info[k] = int(v.strip().split()[0]) * 1024
    total = info["MemTotal"]
    avail = info.get("MemAvailable", info.get("MemFree", 0))
    used = total - avail
    return {
        "used_gb": round(used / (1024**3), 2),
        "total_gb": round(total / (1024**3), 2),
        "percent": round((used / total) * 100.0, 1),
    }


def get_disk() -> dict:
    st = os.statvfs("/")
    total = st.f_blocks * st.f_frsize
    free = st.f_bavail * st.f_frsize
    used = total - (st.f_bfree * st.f_frsize)
    return {
        "free_gb": round(free / (1024**3), 1),
        "used_gb": round(used / (1024**3), 1),
        "total_gb": round(total / (1024**3), 1),
        "percent": round((used / total) * 100.0, 1),
    }


def get_uptime() -> dict:
    raw = float(Path("/proc/uptime").read_text(encoding="utf-8").split()[0])
    total_min = int(raw // 60)
    days, rem = divmod(total_min, 1440)
    hours, mins = divmod(rem, 60)
    if days > 0:
        label = f"{days}d {hours}h {mins}m"
    elif hours > 0:
        label = f"{hours}h {mins}m"
    else:
        label = f"{mins}m"
    return {"seconds": int(raw), "label": label}


def get_cpu_temp() -> float | None:
    for z in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
        try:
            ztype = open(os.path.join(z, "type"), encoding="utf-8").read().strip()
            if ztype == "x86_pkg_temp":
                raw = int(open(os.path.join(z, "temp"), encoding="utf-8").read().strip())
                return round(raw / 1000.0, 1)
        except Exception:
            continue
    return None


def check_port(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.35):
            return True
    except OSError:
        return False


def dir_size_bytes(path: Path) -> int:
    total = 0
    if not path.is_dir():
        return 0
    for root, _, files in os.walk(path):
        for fname in files:
            try:
                total += os.lstat(os.path.join(root, fname)).st_size
            except OSError:
                continue
    return total


def get_media_usage() -> dict:
    folders = []
    grand_total = 0
    for name in MEDIA_FOLDERS:
        sz = dir_size_bytes(MEDIA_ROOT / name)
        grand_total += sz
        folders.append({
            "name": name,
            "bytes": sz,
            "gb": round(sz / (1024**3), 2),
        })
    return {"total_gb": round(grand_total / (1024**3), 2), "folders": folders}


def get_tailscale_status() -> dict:
    try:
        res = subprocess.run(
            ["/usr/bin/tailscale", "status", "--json"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
        if res.returncode != 0:
            return {"online": False, "ip": None, "state": "offline"}
        data = json.loads(res.stdout)
        ips = data.get("Self", {}).get("TailscaleIPs", [])
        ipv4 = next((ip for ip in ips if "." in ip), None)
        state = data.get("BackendState", "unknown")
        routes = data.get("Self", {}).get("PrimaryRoutes") or []
        return {
            "online": state == "Running",
            "ip": ipv4,
            "state": state,
            "routes": routes,
        }
    except Exception:
        return {"online": False, "ip": None, "state": "unavailable"}


def get_organizer_status() -> dict:
    try:
        timer = subprocess.run(
            ["/usr/bin/systemctl", "is-active", "organizar-series.timer"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        ).stdout.strip()
        svc = subprocess.run(
            [
                "/usr/bin/systemctl",
                "show",
                "organizar-series.service",
                "--property=Result,ExecMainExitTimestamp",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        ).stdout.strip()
        props = {}
        for line in svc.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                props[k] = v
        return {
            "timer_active": timer == "active",
            "last_result": props.get("Result", "unknown"),
            "last_run": props.get("ExecMainExitTimestamp", "") or "-",
        }
    except Exception:
        return {"timer_active": False, "last_result": "error", "last_run": "-"}


def get_last_backup() -> dict | None:
    if not LAST_BACKUP_FILE.is_file():
        return None
    try:
        return json.loads(LAST_BACKUP_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def get_ssd_smart() -> dict:
    req = urllib.request.Request("http://127.0.0.1:8084/api/summary", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        summary = data.get("data", {}).get("summary", {})
        if not summary:
            return {"available": False}
        entry = next(iter(summary.values()))
        dev = entry.get("device", {})
        smart = entry.get("smart", {})
        hours = smart.get("power_on_hours")
        temp = smart.get("temp")
        status_code = dev.get("device_status")
        return {
            "available": True,
            "model": dev.get("model_name", "SSD"),
            "device": dev.get("device_name", "sda"),
            "passed": status_code == 0,
            "status_code": status_code,
            "temp_c": temp if (isinstance(temp, (int, float)) and temp > 0) else None,
            "power_on_hours": hours,
            "power_on_days": round(hours / 24) if isinstance(hours, (int, float)) else None,
        }
    except Exception:
        return {"available": False}


def adguard_request(
    path: str,
    method: str = "GET",
    payload: dict | None = None,
    timeout: float = 2.5,
) -> dict | None:
    env = load_env()
    user = env.get("ADGUARD_USER", "")
    pwd = env.get("ADGUARD_PASS", "")
    if not user or not pwd:
        return None
    token = base64.b64encode(f"{user}:{pwd}".encode("utf-8")).decode("ascii")
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Authorization": f"Basic {token}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{ADGUARD_URL}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8").strip()
            if not raw:
                return {"ok": True}
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return {"ok": True, "text": raw}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore").strip()
        return {"ok": False, "error": err_body or f"HTTP {e.code}"}
    except (urllib.error.URLError, TimeoutError):
        return None


def get_adguard_filter_map() -> dict[int, str]:
    res = adguard_request("/control/filtering/status", timeout=4)
    if not isinstance(res, dict) or res.get("ok") is False:
        return {}
    return {
        int(f["id"]): str(f.get("name") or f"Lista #{f['id']}")
        for f in (res.get("filters") or [])
        if "id" in f
    }


def resolve_block_source(entry: dict, filter_map: dict[int, str]) -> str:
    rules = entry.get("rules") or []
    if isinstance(rules, list) and rules:
        fid = rules[0].get("filter_list_id")
        if fid == 0:
            return "Regra própria"
        if fid is not None:
            try:
                return filter_map.get(int(fid), f"Lista #{fid}")
            except (TypeError, ValueError):
                pass
    reason = str(entry.get("reason") or "")
    reason_map = {
        "FilteredBlockedService": "Serviço bloqueado",
        "FilteredSafeBrowsing": "Safe Browsing",
        "FilteredParental": "Controle parental",
    }
    return reason_map.get(reason, "")


def build_blocked_entry(entry: dict, filter_map: dict[int, str]) -> dict | None:
    domain = entry.get("question", {}).get("name", "")
    if not domain:
        return None
    raw_time = str(entry.get("time", ""))
    short_time = raw_time[11:16] if len(raw_time) >= 16 else ""
    client_ip = entry.get("client", "")
    client_name = (entry.get("client_info") or {}).get("name", "")
    client = client_name or client_ip
    source = resolve_block_source(entry, filter_map)
    rules = entry.get("rules") or []
    rule_text = rules[0].get("text", "") if isinstance(rules, list) and rules else ""
    qtype = str(entry.get("question", {}).get("type", "") or "")
    reason = str(entry.get("reason", "") or "")
    status_code = str(entry.get("status", "") or "")
    try:
        elapsed_ms = round(float(entry.get("elapsedMs", 0.0)), 2)
    except (TypeError, ValueError):
        elapsed_ms = 0.0
    return {
        "domain": domain,
        "client": client,
        "client_ip": client_ip,
        "clients": [client] if client else [],
        "time": short_time,
        "timestamp": raw_time,
        "list": source,
        "rule": rule_text,
        "reason": reason,
        "qtype": qtype,
        "elapsed_ms": elapsed_ms,
        "status": status_code,
        "count": 1,
    }


def group_blocked_entries(entries: list[dict]) -> list[dict]:
    grouped: dict[str, dict] = {}
    for item in entries:
        key = item["domain"].lower()
        if key not in grouped:
            grouped[key] = dict(item, clients=list(item["clients"]))
        else:
            grouped[key]["count"] += 1
            c = item["client"]
            if c and c not in grouped[key]["clients"] and len(grouped[key]["clients"]) < 10:
                grouped[key]["clients"].append(c)
    return list(grouped.values())


def get_blocked_entries_raw(limit: int = 1000) -> list[dict]:
    filter_map = get_cached("adguard_filter_map", 30, get_adguard_filter_map)
    qlog = adguard_request(f"/control/querylog?limit={limit}&response_status=blocked", timeout=6)
    if not isinstance(qlog, dict) or qlog.get("ok") is False:
        return []
    out = []
    for entry in qlog.get("data", []):
        item = build_blocked_entry(entry, filter_map)
        if item:
            out.append(item)
    return out


def get_adguard_summary() -> dict:
    status = adguard_request("/control/status")
    stats = adguard_request("/control/stats")
    if status is None or stats is None:
        return {"available": False}
    queries = int(stats.get("num_dns_queries", 0))
    blocked = int(stats.get("num_blocked_filtering", 0))
    pct = round((blocked / queries) * 100.0, 1) if queries > 0 else 0.0
    avg_ms = round(float(stats.get("avg_processing_time", 0.0)) * 1000.0, 1)

    filter_map = get_cached("adguard_filter_map", 30, get_adguard_filter_map)
    qlog = adguard_request("/control/querylog?limit=150&response_status=blocked")
    raw_entries = []
    if isinstance(qlog, dict):
        for entry in qlog.get("data", []):
            item = build_blocked_entry(entry, filter_map)
            if item:
                raw_entries.append(item)
    recent_blocked = group_blocked_entries(raw_entries)[:20]

    return {
        "available": True,
        "protection_enabled": bool(status.get("protection_enabled", True)),
        "queries": queries,
        "blocked": blocked,
        "blocked_percent": pct,
        "avg_ms": avg_ms,
        "recent_blocked": recent_blocked,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > 65536:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/status":
            payload = {
                "cpu_percent": get_cpu_percent(),
                "memory": get_memory(),
                "disk": get_disk(),
                "uptime": get_uptime(),
                "temp_c": get_cpu_temp(),
                "services": {k: check_port(p) for k, p in SERVICES.items()},
                "tailscale": get_cached("tailscale", 10, get_tailscale_status),
                "media_usage": get_cached("media_usage", 30, get_media_usage),
                "organizer": get_cached("organizer", 15, get_organizer_status),
                "last_backup": get_last_backup(),
                "ssd_smart": get_cached("ssd_smart", 60, get_ssd_smart),
                "adguard": get_cached("adguard", 5, get_adguard_summary),
            }
            self.send_json(200, payload)
            return

        if parsed.path == "/api/adguard/blocked":
            qs = parse_qs(parsed.query)
            try:
                page = max(1, int(qs.get("page", ["1"])[0]))
            except ValueError:
                page = 1
            try:
                per_page = min(50, max(5, int(qs.get("per_page", ["20"])[0])))
            except ValueError:
                per_page = 20
            mode = qs.get("mode", ["grouped"])[0]
            if mode not in ("grouped", "all"):
                mode = "grouped"
            search = qs.get("search", [""])[0].strip().lower()
            refresh = qs.get("refresh", ["0"])[0] == "1"
            if refresh:
                _cache.pop("adguard_blocked_raw", None)

            raw_entries = get_cached("adguard_blocked_raw", 5, get_blocked_entries_raw)
            items = group_blocked_entries(raw_entries) if mode == "grouped" else raw_entries
            if search:
                items = [
                    it for it in items
                    if search in it["domain"].lower()
                    or search in it["client"].lower()
                    or search in it["client_ip"].lower()
                    or search in it["list"].lower()
                    or search in it["rule"].lower()
                ]
            total = len(items)
            total_pages = max(1, (total + per_page - 1) // per_page)
            page = min(page, total_pages)
            start = (page - 1) * per_page
            page_items = items[start : start + per_page]
            self.send_json(200, {
                "ok": True,
                "items": page_items,
                "total": total,
                "raw_total": len(raw_entries),
                "page": page,
                "per_page": per_page,
                "total_pages": total_pages,
                "mode": mode,
            })
            return

        if parsed.path == "/api/adguard/filters":
            res = adguard_request("/control/filtering/status", timeout=5)
            if not isinstance(res, dict) or res.get("ok") is False:
                self.send_json(502, {"ok": False, "message": "Não foi possível consultar as listas no AdGuard Home."})
                return
            filters = [
                {
                    "id": f.get("id"),
                    "name": f.get("name", ""),
                    "url": f.get("url", ""),
                    "enabled": bool(f.get("enabled", False)),
                    "rules_count": int(f.get("rules_count", 0)),
                    "last_updated": f.get("last_updated", ""),
                }
                for f in (res.get("filters") or [])
            ]
            total_rules = sum(f["rules_count"] for f in filters if f["enabled"])
            self.send_json(200, {
                "ok": True,
                "filters": filters,
                "total_rules": total_rules,
                "user_rules_count": len(res.get("user_rules") or []),
            })
            return

        self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path == "/api/organize-series":
            try:
                res = subprocess.run(
                    ["/usr/bin/python3", "/usr/local/bin/organizar-series.py"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=20,
                )
                _cache.pop("organizer", None)
                out = res.stdout.strip() or "Tudo já está organizado em /srv/midia/Series."
                self.send_json(200 if res.returncode == 0 else 500, {"ok": res.returncode == 0, "output": out})
            except Exception as e:
                self.send_json(500, {"ok": False, "output": str(e)})
            return

        if self.path == "/api/adguard/pause":
            res = adguard_request("/control/protection", method="POST", payload={"enabled": False, "duration": 300000})
            _cache.pop("adguard", None)
            if res is None or res.get("ok") is False:
                self.send_json(502, {"ok": False, "message": "Não foi possível pausar o AdGuard Home."})
                return
            self.send_json(200, {"ok": True, "protection_enabled": False, "message": "Bloqueio pausado por 5 minutos."})
            return

        if self.path == "/api/adguard/resume":
            res = adguard_request("/control/protection", method="POST", payload={"enabled": True})
            _cache.pop("adguard", None)
            if res is None or res.get("ok") is False:
                self.send_json(502, {"ok": False, "message": "Não foi possível reativar o AdGuard Home."})
                return
            self.send_json(200, {"ok": True, "protection_enabled": True, "message": "Proteção do AdGuard Home reativada."})
            return

        if self.path == "/api/adguard/filters/add":
            body = self.read_json_body()
            name = str(body.get("name", "")).strip()
            url = str(body.get("url", "")).strip()
            if not name or not (url.startswith("http://") or url.startswith("https://")):
                self.send_json(400, {"ok": False, "message": "Informe um nome e uma URL válida (http/https)."})
                return
            res = adguard_request(
                "/control/filtering/add_url",
                method="POST",
                payload={"name": name, "url": url, "whitelist": False},
                timeout=25,
            )
            _cache.pop("adguard", None)
            _cache.pop("adguard_filter_map", None)
            if res is None or res.get("ok") is False:
                msg = (res or {}).get("error") or "Erro ao adicionar lista no AdGuard Home."
                self.send_json(502, {"ok": False, "message": msg})
                return
            self.send_json(200, {"ok": True, "message": res.get("text") or "Lista adicionada com sucesso!"})
            return

        if self.path == "/api/adguard/filters/remove":
            body = self.read_json_body()
            url = str(body.get("url", "")).strip()
            if not url:
                self.send_json(400, {"ok": False, "message": "URL inválida."})
                return
            res = adguard_request(
                "/control/filtering/remove_url",
                method="POST",
                payload={"url": url, "whitelist": False},
                timeout=15,
            )
            _cache.pop("adguard", None)
            _cache.pop("adguard_filter_map", None)
            if res is None or res.get("ok") is False:
                msg = (res or {}).get("error") or "Erro ao remover lista no AdGuard Home."
                self.send_json(502, {"ok": False, "message": msg})
                return
            self.send_json(200, {"ok": True, "message": "Lista removida!"})
            return

        if self.path == "/api/adguard/filters/update":
            body = self.read_json_body()
            old_url = str(body.get("old_url", "")).strip()
            name = str(body.get("name", "")).strip()
            url = str(body.get("url", "")).strip()
            enabled = bool(body.get("enabled", True))
            if not old_url or not name or not (url.startswith("http://") or url.startswith("https://")):
                self.send_json(400, {"ok": False, "message": "Informe um nome e uma URL válida (http/https)."})
                return
            res = adguard_request(
                "/control/filtering/set_url",
                method="POST",
                payload={
                    "url": old_url,
                    "data": {"name": name, "url": url, "enabled": enabled},
                    "whitelist": False,
                },
                timeout=25,
            )
            _cache.pop("adguard", None)
            _cache.pop("adguard_filter_map", None)
            if res is None or res.get("ok") is False:
                msg = (res or {}).get("error") or "Erro ao salvar alterações na lista."
                self.send_json(502, {"ok": False, "message": msg})
                return
            self.send_json(200, {"ok": True, "message": "Lista atualizada com sucesso!"})
            return

        if self.path == "/api/adguard/filters/toggle":
            body = self.read_json_body()
            url = str(body.get("url", "")).strip()
            name = str(body.get("name", "")).strip()
            enabled = bool(body.get("enabled", True))
            if not url:
                self.send_json(400, {"ok": False, "message": "URL inválida."})
                return
            res = adguard_request(
                "/control/filtering/set_url",
                method="POST",
                payload={
                    "url": url,
                    "data": {"name": name or url, "url": url, "enabled": enabled},
                    "whitelist": False,
                },
                timeout=15,
            )
            _cache.pop("adguard", None)
            _cache.pop("adguard_filter_map", None)
            if res is None or res.get("ok") is False:
                msg = (res or {}).get("error") or "Erro ao atualizar status da lista."
                self.send_json(502, {"ok": False, "message": msg})
                return
            self.send_json(200, {"ok": True, "message": "Lista ativada!" if enabled else "Lista desativada!"})
            return

        if self.path == "/api/adguard/filters/refresh":
            res = adguard_request(
                "/control/filtering/refresh",
                method="POST",
                payload={"whitelist": False},
                timeout=30,
            )
            _cache.pop("adguard", None)
            _cache.pop("adguard_filter_map", None)
            if res is None or res.get("ok") is False:
                msg = (res or {}).get("error") or "Erro ao atualizar listas."
                self.send_json(502, {"ok": False, "message": msg})
                return
            self.send_json(200, {"ok": True, "message": "Listas de bloqueio atualizadas!"})
            return

        self.send_json(404, {"error": "not found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8088), Handler)
    server.serve_forever()
