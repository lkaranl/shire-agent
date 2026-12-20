# Arquitetura do Servidor de Mídia (`debian@192.168.68.123`)

## 1. Hardware e Sistema Operacional
- **Hostname:** `debian`
- **Sistema Operacional:** Debian GNU/Linux 13 (`trixie`)
- **Kernel:** `6.12.105+deb13-amd64` (`x86_64`)
- **Placa-mãe:** ASUSTeK COMPUTER INC. `H110M-K` (BIOS `3601`)
- **Processador:** Intel(R) Pentium(R) CPU G4560 @ 3.50 GHz (4 threads), governor em `performance` (`cpu-governor.service`)
- **Timezone:** `America/Porto_Velho` (`-0400`) padronizado no host e em todos os containers Docker (`jellyfin`, `qbittorrent`, `filebrowser-quantum`, `homelab-portal`, `homeassistant`)
- **Energia e Botões Físicos:** `/etc/systemd/logind.conf.d/99-ignore-buttons.conf` ignora `PowerKey`, `PowerKeyLongPress`, `RebootKey`, `SuspendKey`, `HibernateKey` e `IdleAction`; os targets `sleep.target`, `suspend.target`, `hibernate.target` e `hybrid-sleep.target` estão mascarados (`masked`). *(Nota: corte forçado de 4+ segundos e botão Reset dependem do hardware da placa-mãe `H110M-K`.)*
- **Kernel / Docker:** `vm.swappiness=10`, `fq` + `bbr` (`system/sysctl.d/99-homelab.conf`), `kernel.panic=10` (`99-panic-lockup.conf`) e rotação de logs Docker `10m` x `3` (`system/docker/daemon.json`)
- **Gráficos / Transcodificação:** Intel HD Graphics 610 (`/dev/dri/card0`, `/dev/dri/renderD128`)
- **Memória:** 15 GiB RAM + 6 GiB Swap (`debian--vg-swap_1`)
- **Armazenamento:** SSD `sda` de 119,2 GB (`P3-128`):
  - `sda1` -> `/boot` (`ext4`, 943 MB)
  - `sda5` (`LVM2_member`) -> `debian--vg-root` em `/` (`ext4` com `noatime`, 110 GB totais; 48 GB usados / 58 GB livres em 2026-12-18)

## 2. Rede e Portas
- **Roteador / Gateway:** TP-Link Deco X10 (`192.168.68.1`, sub-rede LAN `192.168.68.0/22`, suporte IPv6 — detalhes em [`docs/router-deco-x10.md`](./router-deco-x10.md))
- **Acesso Remoto (VPN):** `tailscaled` (`Tailscale 1.106.6`, IP `100.85.147.14`) atuando como *Subnet Router* da LAN `192.168.68.0/22` (`--accept-dns=false`, sem abrir portas no Deco X10; `ip_forward=1` em `system/sysctl.d/99-tailscale.conf`; `UDP GRO forwarding` ativo via `system/systemd/tailscale-udp-gro.service`)
- **Interface Principal:** `enp3s0` (`Realtek RTL8111H`, driver `r8169`, MAC `18:31:bf:cb:cf:fb`, `1000 Mb/s full duplex`) — IP `192.168.68.123/22`, gateway `192.168.68.1`
- **Wake-on-LAN:** ativo em nível de SO (`Wake-on: g` via `system/network/10-enp3s0-wol.link` + `device/power/wakeup = enabled` via `system/udev/70-enp3s0-wol.rules`; `RP08` e `PXSX` `*enabled` em `/proc/acpi/wakeup`)
- **mDNS / Descoberta:** `avahi-daemon` anuncia serviço SMB (`_smb._tcp` porta `445`, modelo `RackMac`)

| Porta | Protocolo | Serviço | Origem |
| :--- | :--- | :--- | :--- |
| `22` | TCP | OpenSSH (`ssh.service`) | Host |
| `53` | TCP/UDP | AdGuard Home (DNS da rede local) | Docker (`adguardhome`) |
| `5335` | TCP/UDP (`127.0.0.1` / `172.23.0.53`) | Unbound (DNS recursivo + DNSSEC) | Docker (`unbound`) |
| `80` | TCP | Homelab Portal & Proxy `.casa` (Nginx) | Docker (`host`) |
| `139`, `445` | TCP | Samba (`smbd`) | Host |
| `1984`, `8554`, `8555` | TCP/UDP | `go2rtc` (CCTV WebRTC/RTSP) | Host (`systemd`) |
| `3000` | TCP | `afya-canvas` | Host (`systemd`) |
| `6881` | TCP/UDP | qBittorrent (P2P) | Docker (`qbittorrent`) |
| `7359` | UDP | Jellyfin Auto-Discovery | Docker (`jellyfin`) |
| `8080` | TCP | `argus` (CCTV Command Hub) | Host (`systemd`) |
| `8081` | TCP | FileBrowser Quantum | Docker (`filebrowser-quantum`) |
| `8082` | TCP | qBittorrent WebUI | Docker (`qbittorrent`) |
| `8083` | TCP | AdGuard Home (Painel Web) | Docker (`adguardhome`) |
| `8084` | TCP | Scrutiny (Saúde SMART do SSD) | Docker (`scrutiny`) |
| `8088` | TCP (`127.0.0.1`) | `homelab-portal-api` (`api.py`) | Host (`systemd`) |
| `8096` | TCP | Jellyfin Web/Streaming | Docker (`jellyfin`) |
| `8123` | TCP | Home Assistant | Docker (`host`, `/home/debian/teste`) |
| `61209` | TCP (`127.0.0.1`) | Glances | Host (`systemd`) |

## 3. Fluxo de Mídia (`/srv/midia`)
```text
[qBittorrent :8082]
   ├── Incompletos ──────────────▶ /srv/midia/_incompletos
   ├── Categoria "Filme" ────────▶ /srv/midia/Filmes  ──▶ [Jellyfin /data/movies]
   ├── Categoria "Serie" ────────▶ /srv/midia/Series  ──▶ [organizar-series.py (60s)] ──▶ [Jellyfin /data/tvshows]
   ├── Categoria "Anime" ────────▶ /srv/midia/Animes  ──▶ [Jellyfin /data/animes]
   └── Categoria "Outros" (padrão)▶ /srv/midia/Outros

[Samba :445 (Share: Midia)] ◀──▶ /srv/midia (acesso macOS via Finder Cmd+K)
[FileBrowser Quantum :8081] ◀──▶ /srv/midia
```

## 4. Transcodificação do Jellyfin
- **Tipo:** VAAPI (`/dev/dri/renderD128`)
- **Grupos no container:** `992` (`render`) e `44` (`video`)
- **Codecs habilitados para hardware decoding:** `h264`, `hevc`, `mpeg2`, `vc1`, `vp8`, `vp9`, `hevc10bit`
- **Hardware encoding:** `EnableHardwareEncoding=true`, `AllowHevcEncoding=true`, `AllowAv1Encoding=false`
- **Cache de transcode em RAM:** `tmpfs` de `8G` montado em `/config/cache/transcodes` (evita desgaste e lotação do SSD)

## 5. Organizador Automático de Séries
- **Unitários:** `organizar-series.timer` executa `organizar-series.service` a cada 60 segundos (`OnBootSec=30s`, `OnUnitActiveSec=60s`).
- **Script:** `/usr/local/bin/organizar-series.py` (espelhado em `system/scripts/organizar-series.py`).
- **Regras:**
  - Procura vídeos (`.mp4`, `.mkv`, `.avi`, `.mov`, `.m4v`, `.webm`) dentro de `/srv/midia/Series/<Nome da Série>/` até profundidade 2.
  - Ignora pastas `extras`, `specials`, `featurettes`, `trailers`, `samples` e extensões temporárias (`.part`, `.tmp`, `.crdownload`, `.!qb`).
  - Identifica padrões `SxxEyy`, `xxXyy` ou `Ep yy` dentro de pasta de temporada (`Season X`, `Temporada X`, etc.).
  - Aguarda pelo menos `60` segundos desde `mtime` e verifica com `/usr/bin/lsof` se o arquivo não está aberto (ex.: transferência SMB em andamento).
  - Move e renomeia para `<Nome da Série>/Season XX/<Nome da Série> SXXEXX.<ext>` (permissão `0664` arquivo / `0775` pasta) e move legendas associadas (`.srt`, `.ass`, `.ssa`, `.sub`, `.vtt`, incluindo sufixos `.pt` e `.pt-BR`).
