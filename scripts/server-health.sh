#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$REPO_ROOT/.env"

HOST="192.168.68.123"
SSH_USER="debian"

if [[ -f "$ENV_FILE" ]]; then
  while IFS='=' read -r key val; do
    [[ -z "$key" || "$key" =~ ^# ]] && continue
    case "$key" in
      server) HOST="${val%$'\r'}" ;;
      user) SSH_USER="${val%$'\r'}" ;;
    esac
  done < "$ENV_FILE"
fi

ssh -o BatchMode=yes "${SSH_USER}@${HOST}" '
echo "=== UPTIME & LOAD ==="
uptime
echo "=== DISK ==="
df -h / /boot
echo "=== MEMORY ==="
free -h
echo "=== DOCKER CONTAINERS ==="
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
echo "=== SYSTEMD SERVICES ==="
for s in smbd nmbd avahi-daemon homelab-portal-api organizar-series.timer argus go2rtc afya-canvas docker; do
  printf "%-28s %s\n" "$s" "$(systemctl is-active "$s" 2>/dev/null || echo unknown)"
done
'
