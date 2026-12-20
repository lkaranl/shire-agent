# AGENTS.md — Shire Agent (Servidor de Mídia)

> Este é o guia principal para agentes de IA que operam e mantêm o servidor de mídia `debian@192.168.68.123` a partir do repositório `shire-agent`.

---

## 1. Regras Obrigatórias do Usuário
1. **Idioma:** Responda sempre em **português do Brasil (pt-BR)**.
2. **Commits:** Sempre em português do Brasil quando solicitados.
3. **Sem comandos de execução de projeto na resposta:** Não instrua o usuário com comandos para rodar projetos/serviços; use verificações apenas quando testar algo internamente.
4. **Browser:** Não abra nem teste navegadores sem pedido explícito do usuário.
5. **Segurança e Segredos:**
   - **NUNCA** commite `.env`, `backups/`, bancos `.db`/`.sqlite`, chaves privadas ou senhas em claro.
   - Arquivos em `stacks/` com credenciais devem existir apenas em versão sanitizada (`.sanitized.*` ou `.example`).
   - Antes de alterar qualquer configuração no servidor, execute um backup (`scripts/backup.sh`).
6. **Prevenção de Perda de Dados:**
   - **NUNCA** apague conteúdo de `/srv/midia` (`Filmes`, `Series`, `Animes`, `Outros`) sem confirmação explícita do usuário.
   - Cuidado com o SSD raiz (`110 GB`, ~58 GB livres): nunca deixe logs, imagens Docker órfãs ou transcodes fora do `tmpfs` lotarem `/`.

---

## 2. Contexto Rápido do Servidor
- **Host:** `192.168.68.123` (usuário SSH: `debian`; credenciais locais em `.env`, não versionado)
- **SO / Hardware:** Debian 13 (`trixie`), kernel `6.12.105+deb13-amd64`, Intel Pentium G4560 (4 threads), Intel HD Graphics 610 (`/dev/dri/renderD128`), 15 GiB RAM, SSD 119,2 GB (LVM `/` com 110 GB).
- **Stacks Docker ativos:**
  - `jellyfin` (`8096/tcp`, `7359/udp`) — `/home/debian/jellyfin/docker-compose.yml`
  - `qbittorrent` (`8082/tcp`, `6881/tcp+udp`) — `/home/debian/qbittorrent/docker-compose.yml`
  - `filebrowser-quantum` (`8081/tcp`) — `/home/debian/filebrowser-quantum/docker-compose.yml`
  - `homelab-portal` (`80/tcp`, host network) — `/home/debian/homelab-portal/docker-compose.yml`
  - `adguardhome` (`53/tcp+udp`, `8083/tcp`) — `/home/debian/adguard-home/docker-compose.yml`
  - `unbound` (`127.0.0.1:5335/tcp+udp`, `172.23.0.53:5335`) — `/home/debian/unbound/docker-compose.yml`
  - `scrutiny` (`8084/tcp`) — `/home/debian/scrutiny/docker-compose.yml`
  - `homeassistant` (`8123/tcp`, host network) — `/home/debian/homeassistant/docker-compose.yml`
- **Serviços systemd relevantes à mídia e ao portal:**
  - `organizar-series.timer` + `organizar-series.service` — executa `/usr/local/bin/organizar-series.py` a cada 60s em `/srv/midia/Series`
  - `homelab-portal-api.service` — API em `127.0.0.1:8088` (`/home/debian/homelab-portal/api.py`)
  - `smbd`, `nmbd`, `avahi-daemon` — compartilhamento Samba `[Midia]` (`/srv/midia`) e `[Compartilhamento]`
  - `cpu-governor.service`, `smartmontools.service`, `glances.service`
- **Outros serviços no mesmo host (não mexer sem solicitação):**
  - `argus.service` (`8080`, `/home/debian/Argus`) e `go2rtc.service` (`1984`, `8554`, `8555`) — câmeras/CCTV
  - `afya-canvas.service` (`3000`, `/home/debian/Afya`) — assistente acadêmico

---

## 3. Fluxo de Trabalho para Agentes
1. **Consultar conhecimento primeiro (RAG):**
   Antes de fazer múltiplas leituras ou inferências sobre o servidor, consulte a base indexada em `rag/rag.py` para localizar portas, caminhos, volumes, regras do organizador de séries e runbooks.
   Quando qualquer arquivo de `docs/`, `stacks/`, `system/`, `scripts/` ou `AGENTS.md` for alterado, reindexe a base.
2. **Inspecionar antes de editar:**
   Confirme no servidor remoto via SSH se o arquivo em produção diverge do espelho neste repositório antes de aplicar mudanças.
3. **Backup antes de mudanças críticas:**
   Gere um snapshot atualizado em `backups/` (gitignored) antes de modificar Compose, `smb.conf`, `organizar-series.py` ou unidades `systemd`.
4. **Atualizar espelho local e RAG:**
   Toda alteração aprovada e aplicada no servidor deve ser refletida nos diretórios `stacks/`, `system/` ou `docs/` (sempre sanitizada) e reindexada no RAG.

---

## 4. Estrutura do Repositório
- `AGENTS.md` — Guia mestre de operação para agentes
- `.agents/roles/` — Perfis especializados (`media-ops.md`, `backup-guardian.md`, `rag-curator.md`)
- `docs/` — Arquitetura, runbooks operacionais e notas de stacks legados
- `stacks/` — Espelho dos `docker-compose.yml` e configurações sanitizadas
- `system/` — Espelho de `systemd`, `organizar-series.py`, `smb.conf`, `avahi` e `fstab`
- `scripts/` — Automação de backup (`backup.sh`) e health check (`server-health.sh`)
- `rag/` — Motor de busca híbrida local (SQLite FTS5 + TF-IDF cosseno)
- `backups/` — Snapshots locais completos (`.tar.gz` + `manifest.json`, ignorados no Git)
