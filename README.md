# shire-agent

Repositório de gerenciamento, infraestrutura como código, backups, documentação operacional e RAG local para o servidor de mídia (`debian@192.168.68.123`).

## Estrutura
- [`AGENTS.md`](./AGENTS.md) — Instruções mestras para agentes de IA e papéis em [`.agents/roles/`](./.agents/roles/)
- [`docs/`](./docs/) — [Arquitetura](./docs/architecture.md), [Runbooks](./docs/runbooks.md), [Roteador Deco X10](./docs/router-deco-x10.md) e [Notas de Legado](./docs/legacy-notes.md)
- [`stacks/`](./stacks/) — Espelho dos arquivos `docker-compose.yml` e configurações sanitizadas (`jellyfin`, `qbittorrent`, `filebrowser-quantum`, `homelab-portal`, `adguard-home`, `homeassistant`)
- [`system/`](./system/) — Units `systemd`, `sysctl.d`, `network`, `udev`, `docker`, script `organizar-series.py`, `smb.conf`, `avahi` e `fstab`
- [`scripts/`](./scripts/) — Scripts operacionais (`backup.sh` e `server-health.sh`)
- [`rag/`](./rag/) — Base de conhecimento indexada localmente (SQLite FTS5 + TF-IDF cosseno)
- `backups/` — Snapshots locais criptograficamente verificados (`manifest.json` + `.tar.gz`), ignorados pelo Git

## Pendências
- **Finalizar configuração do Tailscale no painel web:**
  - O servidor `debian` já está **conectado** (`100.85.147.14`, `tailscale 1.106.6`) e com **UDP GRO forwarding** ativado em `enp3s0`.
  - No painel web do Tailscale: **Machines** -> `debian` -> menu **`...`** -> **Edit route settings** -> aprovar `192.168.68.0/22` (para sumir o selo laranja `Subnets !`).
  - Recomendado: no menu **`...`** da máquina `debian`, clicar em **Disable key expiry**.
  - Opcional (AdGuard Home + `.casa` fora de casa): em **DNS** -> **Add nameserver**, adicionar `192.168.68.123`.

## Segurança
Credenciais locais (`.env`), snapshots (`backups/`) e índices locais (`*.db`, `*.sqlite`) permanecem fora do controle de versão via `.gitignore`.
