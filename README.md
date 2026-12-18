# shire-agent

Repositório de gerenciamento, infraestrutura como código, backups, documentação operacional e RAG local para o servidor de mídia (`debian@192.168.68.123`).

## Estrutura
- [`AGENTS.md`](./AGENTS.md) — Instruções mestras para agentes de IA e papéis em [`.agents/roles/`](./.agents/roles/)
- [`docs/`](./docs/) — [Arquitetura](./docs/architecture.md), [Runbooks](./docs/runbooks.md), [Roteador Deco X10](./docs/router-deco-x10.md) e [Notas de Legado](./docs/legacy-notes.md)
- [`stacks/`](./stacks/) — Espelho dos arquivos `docker-compose.yml` e configurações sanitizadas (`jellyfin`, `qbittorrent`, `filebrowser-quantum`, `homelab-portal`, `homeassistant`)
- [`system/`](./system/) — Units `systemd`, script `organizar-series.py`, `smb.conf`, `avahi` e `fstab`
- [`scripts/`](./scripts/) — Scripts operacionais (`backup.sh` e `server-health.sh`)
- [`rag/`](./rag/) — Base de conhecimento indexada localmente (SQLite FTS5 + TF-IDF cosseno)
- `backups/` — Snapshots locais criptograficamente verificados (`manifest.json` + `.tar.gz`), ignorados pelo Git

## Segurança
Credenciais locais (`.env`), snapshots (`backups/`) e índices locais (`*.db`, `*.sqlite`) permanecem fora do controle de versão via `.gitignore`.
