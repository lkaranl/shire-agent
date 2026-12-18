# Runbooks Operacionais — Shire Agent

## 1. Verificação Rápida de Saúde
- Utilize `scripts/server-health.sh` para inspecionar uptime, espaço em `/` e `/boot`, memória, status dos containers Docker e status das units `systemd`.
- Atenção especial ao espaço em `/` (SSD total de 110 GB). Caso o uso ultrapasse 80%, investigar `/srv/midia`, imagens Docker antigas e logs antes de tomar ações destrutivas.

## 2. Backup e Restauração de Configurações
- **Criar backup antes de alterações:** executar `scripts/backup.sh`.
  - O backup gera `backups/debian-YYYY-MM-DD_HHMMSS/server-backup.tar.gz` + `manifest.json` com SHA-256.
  - Exclui `/srv/midia`, caches do Jellyfin, logs, `metadata`, `transcodes` e `filebrowser-quantum/tmp`.
- **Restauração pontual:** extrair apenas o arquivo desejado do `server-backup.tar.gz` e copiar via `scp` para o caminho original no servidor, preservando dono `debian:debian` (UID/GID `1000`).

## 3. Gerenciamento dos Stacks Docker
Stacks ativos no servidor:
- `/home/debian/jellyfin/docker-compose.yml`
- `/home/debian/qbittorrent/docker-compose.yml`
- `/home/debian/filebrowser-quantum/docker-compose.yml`
- `/home/debian/homelab-portal/docker-compose.yml`
- `/home/debian/teste/docker-compose.yml` (Home Assistant)

Ao alterar um Compose neste repositório (`stacks/<servico>/docker-compose.yml`):
1. Conferir se há divergência com o servidor via SSH.
2. Rodar `scripts/backup.sh`.
3. Enviar o arquivo atualizado ao servidor e recriar apenas o stack alterado via `docker compose up -d`.
4. Verificar `docker ps` e os logs do container.

## 4. Organizador de Séries (`organizar-series`)
- Disparado automaticamente a cada 1 minuto pelo `organizar-series.timer`.
- Também pode ser acionado sob demanda pelo botão no Homelab Portal (`POST /api/organize-series` na porta `80` -> `127.0.0.1:8088`).
- Se um episódio não for movido:
  1. Verificar se o arquivo possui mais de 60 segundos desde a última modificação e não está aberto no `smbd` (`lsof`).
  2. Verificar se o nome contém padrão reconhecível (`S01E02`, `1x02` ou `Ep 02` dentro de `Season 01`/`Temporada 1`).
  3. Verificar se já existe um destino com o mesmo nome (`[SKIP] Destino ja existe` nos logs do `journalctl -u organizar-series.service`).

## 5. Compartilhamento SMB (macOS / Rede Local)
- Share principal de mídia: `smb://192.168.68.123/Midia` (mapeado em `/srv/midia`).
- Usuário configurado: `debian`, com `force user = debian` e `force group = debian` (`0664` / `0775`), compatível com os containers `PUID=1000` / `PGID=1000`.
- Em caso de falha de descoberta no Finder, verificar `smbd`, `nmbd` e `avahi-daemon`.

## 6. qBittorrent — Políticas de Download e Seeding
- `DefaultSavePath=/midia/Outros` e `TempPath=/midia/_incompletos`.
- Categorias configuradas em `categories.json`:
  - `Filme` -> `/midia/Filmes`
  - `Serie` -> `/midia/Series`
  - `Anime` -> `/midia/Animes`
  - `Outros` -> `/midia/Outros`
- Limites globais: `GlobalMaxRatio=1`, `GlobalMaxSeedingMinutes=30` (ajuda a controlar espaço e banda).
