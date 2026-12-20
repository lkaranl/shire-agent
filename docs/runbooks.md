# Runbooks Operacionais — Shire Agent

## 1. Verificação Rápida de Saúde
- Utilize `scripts/server-health.sh` para inspecionar uptime, espaço em `/` e `/boot`, memória, status dos containers Docker e status das units `systemd`.
- Atenção especial ao espaço em `/` (SSD total de 110 GB). Caso o uso ultrapasse 80%, investigar `/srv/midia`, imagens Docker antigas e logs antes de tomar ações destrutivas.

## 2. Backup Externo e Restauração de Configurações
- **Criar backup externo antes de alterações:** executar `scripts/backup.sh` (roda fora do servidor via SSH).
  - O backup gera `backups/debian-YYYY-MM-DD_HHMMSS/server-backup.tar.gz` + `manifest.json` com SHA-256 e valida a integridade com `tar -tzf`.
  - Exclui `/srv/midia`, caches do Jellyfin, logs, `metadata`, `transcodes` e `filebrowser-quantum/tmp`.
  - **Retenção automática:** mantém os últimos `10` snapshots por padrão (`BACKUP_RETENTION`, configurável no `.env`).
  - **Réplica externa opcional:** se `BACKUP_EXTERNAL_DIR` estiver definido no `.env` (ex.: disco externo ou pasta sincronizada), copia o snapshot e o manifesto automaticamente para esse destino.
  - **Verificação do último snapshot:** `scripts/backup.sh --verify-latest` valida o SHA-256 e a leitura do `.tar.gz`.
- **Restauração pontual:** extrair apenas o arquivo desejado do `server-backup.tar.gz` e copiar via `scp` para o caminho original no servidor, preservando dono `debian:debian` (UID/GID `1000`).

## 3. Gerenciamento dos Stacks Docker
Stacks ativos no servidor:
- `/home/debian/jellyfin/docker-compose.yml`
- `/home/debian/qbittorrent/docker-compose.yml`
- `/home/debian/filebrowser-quantum/docker-compose.yml`
- `/home/debian/homelab-portal/docker-compose.yml`
- `/home/debian/adguard-home/docker-compose.yml`
- `/home/debian/unbound/docker-compose.yml`
- `/home/debian/scrutiny/docker-compose.yml`
- `/home/debian/homeassistant/docker-compose.yml` (Home Assistant)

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

## 7. Wake-on-LAN (`enp3s0`)
- **MAC Address:** `18:31:bf:cb:cf:fb` (broadcast local `192.168.71.255`, sub-rede `192.168.68.0/22`).
- **Configuração persistente no Debian:** `system/network/10-enp3s0-wol.link` (`WakeOnLan=magic`) + `system/udev/70-enp3s0-wol.rules` (`device/power/wakeup=enabled`).
- **Nota de BIOS:** caso o servidor esteja desligado (S5) e não acorde via Magic Packet, verificar na BIOS `ASUSTeK H110M-K` se `ErP Ready` está `Disabled` e `Power On By PCI-E` está `Enabled`.

## 8. Servidor DNS (`AdGuard Home` + `Unbound` + Domínios `.casa`)
- **DNS:** porta `53` (TCP/UDP) em `192.168.68.123`; upstream recursivo local **Unbound `1.22.0`** em `172.23.0.53:5335` (`do-ip6: no`, DNSSEC nativo, cache `32m`/`64m`, `prefetch: yes`), `fallback_dns` (`1.1.1.1`, `9.9.9.9`), cache AdGuard de `128 MB` (`cache_ttl_min: 300`, `cache_optimistic: true`) e listas de bloqueio habilitadas.
- **Painel Web:** `http://192.168.68.123:8083` ou `http://dns.casa` (usuário `debian`).
- **Domínios `.casa` (DNS Rewrite `*.casa -> 192.168.68.123` + Nginx na porta `80`):**
  - `portal.casa`, `jellyfin.casa`, `qbit.casa`, `arquivos.casa`, `dns.casa`, `smart.casa`, `ha.casa`, `argus.casa`, `go2rtc.casa`, `afya.casa`.
- **Roteador (`192.168.68.1` — TP-Link Deco X10):**
  - **Reserva de IP (app Deco -> Mais -> Avançado -> Reserva de Endereço):** fixar o MAC `18:31:bf:cb:cf:fb` em `192.168.68.123`.
  - **DNS via DHCP (app Deco -> Mais -> Avançado -> Servidor DHCP):** definir DNS Primário `192.168.68.123` (deixar Secundário em branco ou apontar para o próprio `192.168.68.123` caso o app exija preenchimento, evitando DNS público para não furar bloqueios e `.casa`).
  - **IPv6 (app Deco -> Mais -> Avançado -> IPv6):** desativar IPv6 ou configurar o DNS IPv6 para o endereço IPv6 local do servidor, evitando que dispositivos usem `2001:4860:4860::8888` por fora do AdGuard Home.
- **Exceções Xbox Live / Game Pass:** `user_rules` no AdGuard Home já libera explicitamente (`@@||...^`) os domínios de autenticação Microsoft (`login.live.com`, `clientconfig.passport.net`, `msidentity.com`), Xbox Live (`xboxlive.com`, `xbox.com`, `gamepass.com`, `playfabapi.com`), loja/licenciamento (`displaycatalog.mp.microsoft.com`, `licensing.mp.microsoft.com`), NCSI (`msftncsi.com`, `msftconnecttest.com`) e telemetria acoplada a conquistas/sessão (`v10/v20.events.data.microsoft.com`, `browser.pipe.aria.microsoft.com`, etc.). Se desejar zero filtragem em um console Xbox específico, basta adicioná-lo em *Configurações -> Configurações de cliente* desmarcando *Usar configurações globais*.

## 9. Acesso Remoto Seguro (`Tailscale`)
- **Serviço:** `tailscaled.service` (pacote oficial `tailscale 1.106.6`, repositório APT `trixie`), IP Tailscale **`100.85.147.14`**.
- **Modo:** *Subnet Router* anunciando `192.168.68.0/22` com `--accept-dns=false` (preserva a resolução local e o AdGuard Home).
- **Encaminhamento e otimização:** `net.ipv4.ip_forward = 1` e `net.ipv6.conf.all.forwarding = 1` em `system/sysctl.d/99-tailscale.conf`, e `rx-udp-gro-forwarding on` em `enp3s0` via `system/systemd/tailscale-udp-gro.service`.
- **Aprovação no painel Tailscale:** após autenticar o servidor, acessar o console web do Tailscale -> **Machines** -> servidor `debian` -> **Edit route settings** -> aprovar `192.168.68.0/22` (e opcionalmente desativar *key expiry* para o servidor não expirar).
- **DNS remoto (opcional):** em **DNS -> Nameservers -> Add nameserver**, cadastrar `192.168.68.123` (ou o IP `100.x.x.x` do Tailscale) para usar o AdGuard Home e os domínios `.casa` também no 4G/5G.
