# shire-agent

Repositório de gerenciamento, infraestrutura como código, backups, documentação operacional e RAG local para o servidor de mídia (`debian@192.168.68.123`).

## Estrutura
- [`AGENTS.md`](./AGENTS.md) — Instruções mestras para agentes de IA e papéis em [`.agents/roles/`](./.agents/roles/)
- [`docs/`](./docs/) — [Arquitetura](./docs/architecture.md), [Runbooks](./docs/runbooks.md), [Roteador Deco X10](./docs/router-deco-x10.md) e [Notas de Legado](./docs/legacy-notes.md)
- [`stacks/`](./stacks/) — Espelho dos arquivos `docker-compose.yml` e configurações sanitizadas (`jellyfin`, `qbittorrent`, `filebrowser-quantum`, `homelab-portal`, `adguard-home`, `unbound`, `scrutiny`, `homeassistant`)
- [`system/`](./system/) — Units `systemd`, `sysctl.d`, `network`, `udev`, `docker`, script `organizar-series.py`, `smb.conf`, `avahi` e `fstab`
- [`scripts/`](./scripts/) — Scripts operacionais (`backup.sh` e `server-health.sh`)
- [`rag/`](./rag/) — Base de conhecimento indexada localmente (SQLite FTS5 + TF-IDF cosseno)
- `backups/` — Snapshots locais criptograficamente verificados (`manifest.json` + `.tar.gz`), ignorados pelo Git

## Acesso Remoto
- **Tailscale:** ativo e conectado (`100.85.147.14`, `Expiry disabled`), atuando como *Subnet Router* aprovado para `192.168.68.0/22` (sem portas abertas no TP-Link Deco X10 e com **UDP GRO forwarding** persistente em `enp3s0`).
- **Opcional (AdGuard Home + `.casa` fora de casa):** no painel web do Tailscale, em **DNS** -> **Add nameserver**, adicionar `192.168.68.123`.

## Segurança
Credenciais locais (`.env`), snapshots (`backups/`) e índices locais (`*.db`, `*.sqlite`) permanecem fora do controle de versão via `.gitignore`.
