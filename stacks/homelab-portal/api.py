#!/usr/bin/env python3
"""API leve de telemetria e acoes rapidas para a Central de Acessos."""

import glob
import json
import os
import socket
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SERVICES = {
    "jellyfin": 8096,
    "qbittorrent": 8082,
    "filebrowser": 8081,
    "smb": 445,
    "homeassistant": 8123,
    "argus": 8080,
    "go2rtc": 1984,
    "afya": 3000,
    "ssh": 22,
}


def read_cpu_times() -> tuple[int, int]:
    with open("/proc/stat", "r", encoding="utf-8") as f:
        parts = f.readline().split()[1:]
    vals = [int(x) for x in parts[:8]]
    idle = vals[3] + vals[4]
    total = sum(vals)
    return idle, total


def get_cpu_percent() -> float:
    idle1, total1 = read_cpu_times()
    time.sleep(0.2)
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


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/status":
            payload = {
                "cpu_percent": get_cpu_percent(),
                "memory": get_memory(),
                "disk": get_disk(),
                "temp_c": get_cpu_temp(),
                "services": {k: check_port(p) for k, p in SERVICES.items()},
            }
            self.send_json(200, payload)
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
                out = res.stdout.strip() or "Tudo já está organizado em /srv/midia/Series."
                self.send_json(200 if res.returncode == 0 else 500, {"ok": res.returncode == 0, "output": out})
            except Exception as e:
                self.send_json(500, {"ok": False, "output": str(e)})
            return
        self.send_json(404, {"error": "not found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8088), Handler)
    server.serve_forever()
