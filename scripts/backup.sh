#!/usr/bin/env bash
set -euo pipefail

# Backup externo (fora do servidor) das configuracoes e bancos de estado via SSH.
# Exclui arquivos de midia (/srv/midia), caches, logs e transcodes.
# Suporta retencao automatica (BACKUP_RETENTION) e copia opcional para destino externo (BACKUP_EXTERNAL_DIR).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$REPO_ROOT/.env"

HOST="192.168.68.123"
SSH_USER="debian"
RETENTION="${BACKUP_RETENTION:-10}"
EXTERNAL_DIR="${BACKUP_EXTERNAL_DIR:-}"

if [[ -f "$ENV_FILE" ]]; then
  while IFS='=' read -r key val; do
    [[ -z "$key" || "$key" =~ ^# ]] && continue
    val="${val%$'\r'}"
    case "$key" in
      server) HOST="$val" ;;
      user) SSH_USER="$val" ;;
      BACKUP_RETENTION) [[ -z "${BACKUP_RETENTION:-}" ]] && RETENTION="$val" ;;
      BACKUP_EXTERNAL_DIR) [[ -z "${BACKUP_EXTERNAL_DIR:-}" ]] && EXTERNAL_DIR="$val" ;;
    esac
  done < "$ENV_FILE"
fi

if [[ "${1:-}" == "--verify-latest" ]]; then
  LATEST_DIR="$(ls -1dt "$REPO_ROOT/backups/${SSH_USER}-"* 2>/dev/null | head -n 1 || true)"
  if [[ -z "$LATEST_DIR" || ! -f "$LATEST_DIR/server-backup.tar.gz" || ! -f "$LATEST_DIR/manifest.json" ]]; then
    echo "Nenhum backup encontrado para verificar." >&2
    exit 1
  fi
  EXPECTED_SHA="$(sed -n 's/.*"sha256": *"\([^"]*\)".*/\1/p' "$LATEST_DIR/manifest.json")"
  ACTUAL_SHA="$(shasum -a 256 "$LATEST_DIR/server-backup.tar.gz" | awk '{print $1}')"
  if [[ "$EXPECTED_SHA" != "$ACTUAL_SHA" ]]; then
    echo "FALHA SHA256 em $LATEST_DIR (esperado=$EXPECTED_SHA, obtido=$ACTUAL_SHA)" >&2
    exit 1
  fi
  tar -tzf "$LATEST_DIR/server-backup.tar.gz" >/dev/null
  echo "Backup verificado com sucesso: $LATEST_DIR (sha256=$ACTUAL_SHA)"
  exit 0
fi

STAMP="$(date +%Y-%m-%d_%H%M%S)"
BACKUP_DIR="$REPO_ROOT/backups/${SSH_USER}-${STAMP}"
ARCHIVE_PATH="$BACKUP_DIR/server-backup.tar.gz"
MANIFEST_PATH="$BACKUP_DIR/manifest.json"

mkdir -p "$BACKUP_DIR"

echo "Iniciando backup externo de ${SSH_USER}@${HOST} -> ${BACKUP_DIR}"

ssh -o BatchMode=yes "${SSH_USER}@${HOST}" '
  tar -czf - \
    --ignore-failed-read \
    --exclude="home/debian/jellyfin/config/cache" \
    --exclude="home/debian/jellyfin/config/.cache" \
    --exclude="home/debian/jellyfin/config/.aspnet" \
    --exclude="home/debian/jellyfin/config/log" \
    --exclude="home/debian/jellyfin/config/data/transcodes" \
    --exclude="home/debian/jellyfin/config/data/metadata" \
    --exclude="home/debian/filebrowser-quantum/tmp" \
    --exclude="home/debian/qbittorrent/config/qBittorrent/logs" \
    -C / \
    home/debian/jellyfin/docker-compose.yml \
    home/debian/jellyfin/config \
    home/debian/qbittorrent/docker-compose.yml \
    home/debian/qbittorrent/config \
    home/debian/filebrowser-quantum/docker-compose.yml \
    home/debian/filebrowser-quantum/config \
    home/debian/homelab-portal \
    home/debian/adguard-home/docker-compose.yml \
    home/debian/adguard-home/conf \
    home/debian/unbound \
    home/debian/scrutiny/docker-compose.yml \
    home/debian/scrutiny/config \
    home/debian/homeassistant/docker-compose.yml \
    home/debian/homeassistant/config \
    usr/local/bin/organizar-series.py \
    etc/samba/smb.conf \
    etc/avahi/services/smb.service \
    etc/fstab \
    etc/docker/daemon.json \
    etc/ssh/sshd_config \
    etc/sysctl.d \
    etc/systemd/logind.conf.d \
    etc/systemd/network \
    etc/udev/rules.d \
    etc/systemd/system/afya-canvas.service \
    etc/systemd/system/argus.service \
    etc/systemd/system/cpu-governor.service \
    etc/systemd/system/go2rtc.service \
    etc/systemd/system/homelab-portal-api.service \
    etc/systemd/system/organizar-series.service \
    etc/systemd/system/organizar-series.timer 2>/dev/null
' > "$ARCHIVE_PATH"

# Valida integridade do arquivo tar.gz gerado
tar -tzf "$ARCHIVE_PATH" >/dev/null

SHA256="$(shasum -a 256 "$ARCHIVE_PATH" | awk '{print $1}')"
SIZE_BYTES="$(wc -c < "$ARCHIVE_PATH" | tr -d ' ')"
FILE_COUNT="$(tar -tzf "$ARCHIVE_PATH" | wc -l | tr -d ' ')"

cat > "$MANIFEST_PATH" <<EOF
{
  "timestamp": "${STAMP}",
  "host": "${HOST}",
  "user": "${SSH_USER}",
  "archive": "server-backup.tar.gz",
  "sha256": "${SHA256}",
  "size_bytes": ${SIZE_BYTES},
  "entries": ${FILE_COUNT}
}
EOF

echo "Backup concluido e verificado: $ARCHIVE_PATH (${SIZE_BYTES} bytes, ${FILE_COUNT} entradas, sha256=${SHA256})"

# Atualiza marcador do ultimo backup no servidor para exibicao na Central do Servidor
ssh -o BatchMode=yes "${SSH_USER}@${HOST}" "cat > /home/debian/homelab-portal/last_backup.json" < "$MANIFEST_PATH" 2>/dev/null || true

# Copia opcional para diretorio externo (ex.: HD externo, NAS, iCloud)
if [[ -n "$EXTERNAL_DIR" ]]; then
  if [[ -d "$EXTERNAL_DIR" || -d "$(dirname "$EXTERNAL_DIR")" ]]; then
    mkdir -p "$EXTERNAL_DIR/${SSH_USER}-${STAMP}"
    cp "$ARCHIVE_PATH" "$MANIFEST_PATH" "$EXTERNAL_DIR/${SSH_USER}-${STAMP}/"
    echo "Replica externa salva em: $EXTERNAL_DIR/${SSH_USER}-${STAMP}"
  else
    echo "Aviso: BACKUP_EXTERNAL_DIR indisponivel no momento ($EXTERNAL_DIR); snapshot mantido em backups/." >&2
  fi
fi

# Rotacao / retencao de snapshots locais
if [[ "$RETENTION" =~ ^[0-9]+$ ]] && [[ "$RETENTION" -gt 0 ]]; then
  mapfile_or_list=()
  while IFS= read -r d; do
    mapfile_or_list+=("$d")
  done < <(ls -1dt "$REPO_ROOT/backups/${SSH_USER}-"* 2>/dev/null || true)

  total="${#mapfile_or_list[@]}"
  if [[ "$total" -gt "$RETENTION" ]]; then
    for ((i=RETENTION; i<total; i++)); do
      rm -rf "${mapfile_or_list[$i]}"
      echo "Snapshot antigo removido pela retencao ($RETENTION): ${mapfile_or_list[$i]}"
    done
  fi
fi
