# Notas sobre Stacks e Arquivos Legados no Servidor

Durante o inventário de 2026-12-18 em `debian@192.168.68.123`, foram encontrados diretórios de stacks antigos que **não estão em execução** atualmente (`docker compose ls`):

1. **`/home/debian/Homelab/docker-compose.yml`**
   - Stack antiga contendo `mariadb`, `flaresolverr`, `qbittorrent` (porta `8080`), `prowlarr` (`9696`), `radarr` (`7878`), `sonarr` (`8989`), `bazarr` (`6767`), `jellyfin` (`8096`), `jellyseerr` (`5055`), `homarr` (`7575`), `dockwatch` (`49180`), `watchtower` e `speedtest-tracker` (`8765`).
   - Referenciava `/media/karan/DADOS/Compartilhado`, um ponto de montagem que **não existe/não está montado** no sistema atual (o servidor hoje usa `/srv/midia` no SSD interno e os serviços ativos foram migrados para composes independentes por serviço).
   - Atenção: não subir esse compose antigo sem revisar portas (a porta `8080` hoje pertence ao `argus.service` e a `8096` ao stack atual `/home/debian/jellyfin`).

2. **`/home/debian/Cameras/docker-compose.yml`**
   - Antigo container `rtsp-rust-app` (`lkaranl/rtsp-rust:latest`, porta `8090`). Atualmente o monitoramento de câmeras roda nativamente via `argus.service` (`8080`) e `go2rtc.service` (`1984`, `8554`, `8555`).

3. **`/home/debian/filebrowser/docker-compose.yml`**
   - Antiga instância de `filebrowser/filebrowser` na porta `8080` apontando para `/srv/arquivos`. Substituída pelo `filebrowser-quantum` na porta `8081` apontando para `/srv/midia`.
