# Roteador: TP-Link Deco X10

## 1. Manuais e Documentação Oficial
- **User Guide Oficial (`1910013382 REV1.0.0`, 22 páginas):** [Deco X10 1.0 User Guide (PDF)](https://static.tp-link.com/upload/manual/2023/202307/20230718/1910013382_Deco%20X10%201.0_User%20Guide_REV1.0.0.pdf) ([página de documento](https://www.tp-link.com/en/document/25576/))
- **Datasheet Oficial (`Deco X10(EU)1.0_Datasheet`, 4 páginas):** [Deco X10 Datasheet (PDF)](https://static.tp-link.com/upload/product-overview/2023/202310/20231025/Deco%20X10(EU)1.0_Datasheet.pdf) ([página de documento](https://www.tp-link.com/en/document/30116/))
- **Central de Downloads / Firmware:** [Suporte TP-Link Brasil](https://www.tp-link.com/br/support/download/deco-x10/) | [Suporte TP-Link Global](https://www.tp-link.com/en/support/download/deco-x10/)

---

## 2. Especificações Técnicas (Datasheet & User Guide)

### Hardware e Energia
- **Modelo:** TP-Link Deco X10 (AX1500 Whole Home Mesh Wi-Fi 6 System)
- **Portas Ethernet:** `2×` portas Gigabit RJ-45 por unidade (WAN/LAN com detecção automática)
- **Botões e Indicadores:** `1×` botão `RESET` na parte inferior; `1×` LED de status; etiqueta do produto com QR Code na base
- **Antenas:** `2×` antenas internas dual-band por unidade
- **Alimentação:** adaptador `12V 1A` (entrada `100-240V ~ 50-60Hz 0.6A`, modelo listado no manual: `T120150-2B4`)
- **Consumo máximo:** `11,5 W` (com adaptador de energia)
- **Dimensões:** `110 × 110 × 114 mm` (`4.33 × 4.33 × 4.49 in`)
- **Ambiente de operação:** `0°C ~ 40°C` (`10% ~ 90%` umidade sem condensação)

### Wireless e Mesh
- **Padrões Wi-Fi:** `IEEE 802.11a/n/ac/ax` (5 GHz) e `IEEE 802.11b/g/n` (2.4 GHz)
- **Taxas de Sinal:** até `1201 Mbps` em 5 GHz (`802.11ax`) e até `300 Mbps` em 2.4 GHz (`802.11n`)
- **Protocolo Mesh / Roaming:** `802.11k/v/r` (compatível entre qualquer modelo TP-Link Deco)
- **Tecnologias Wireless:** `2×2 MU-MIMO`, `OFDMA`, `Beamforming`, `1024-QAM`, `BSS Color`, AI-Driven Mesh
- **Redes de Visitantes:** `1×` Guest Network em `2.4 GHz` + `1×` Guest Network em `5 GHz`
- **Segurança Wireless:** `WPA-Personal`, `WPA2-PSK`, `WPA3`
- **Potência Máxima de Transmissão:** FCC `< 30 dBm` (2.4/5 GHz); CE `2412–2472 MHz (20 dBm)` e `5150–5350 MHz (23 dBm)`

### Software e Recursos de Rede
- **Modos de Operação:** `Router` (Roteador) e `Access Point` (Ponto de Acesso)
- **Tipos de WAN:** `Dynamic IP`, `Static IP`, `PPPoE`, `L2TP`, `PPTP`
- **Rede e Segurança:** `DHCP Server`, `Address Reservation`, `Port Forwarding`, `TP-Link DDNS`, `IPTV`, `IPv4`, `IPv6`, `SPI Firewall`, `WMM (QoS)` e `Blocklist`
- **Controle Parental e Gestão:** perfis por membro da família, `4` níveis de filtro de conteúdo, controle de tempo diário e pausa de internet; controle de LED (`LED Control`), gerenciamento local/remoto e multi-managers via app **TP-Link Deco** (Android/iOS)

### Guias de Troubleshooting Referenciados no Manual
- Falha ao encontrar Deco principal: `https://www.tp-link.com/support/faq/2239/`
- Falha ao encontrar Deco satélite: `https://www.tp-link.com/support/faq/1447/`
- Dispositivos sem conexão ao Deco: `https://www.tp-link.com/support/faq/2718/`
- Perda repentina de internet: `https://www.tp-link.com/support/faq/2428/`
- Posicionamento ideal das unidades: `https://www.tp-link.com/support/faq/1446/`
- Problemas no app Deco: `https://www.tp-link.com/support/faq/1456/`

---

## 3. Configuração na Nossa Rede (`192.168.68.0/22`)
- **Gateway LAN observado:** `192.168.68.1` (máscara `/22`, broadcast `192.168.71.255`)
- **Servidor de Mídia & DNS:** `192.168.68.123` (MAC `18:31:bf:cb:cf:fb`)

### Passos no App Deco para Integrar ao AdGuard Home
1. **Reserva de Endereço (IP fixo via DHCP):**
   - Caminho: **Mais -> Avançado -> Reserva de Endereço** -> **`+`**
   - Selecionar o servidor (`MAC 18:31:bf:cb:cf:fb`) e fixar em `192.168.68.123`.
2. **DNS para os Clientes da Casa (DHCP Server — LAN):**
   - Caminho: **Mais -> Avançado -> Servidor DHCP**
   - **DNS Primário:** `192.168.68.123`
   - **DNS Secundário:** deixar em branco (ou repetir `192.168.68.123` se obrigatório). **Não** colocar DNS público (`8.8.8.8` / `1.1.1.1`) no secundário, pois os dispositivos passam a ignorar os bloqueios e os domínios `.casa`.
   - *Atenção:* **não** confundir com o DNS de *Conexão à Internet (WAN)* (`Mais -> Conexão à Internet -> IPv4`), que altera apenas o DNS usado pelo próprio Deco, não o entregue via DHCP aos aparelhos da rede.
3. **Atenção ao IPv6:**
   - Caminho: **Mais -> Avançado -> IPv6** (ou *Conexão à Internet -> IPv6*)
   - Atualmente a rede anuncia servidores DNS IPv6 (`2001:4860:4860::8888` e `2001:4860:4860::8844`). Para evitar que celulares e Macs contornem o AdGuard Home via IPv6, desative o IPv6 na LAN ou aponte o DNS IPv6 para o endereço IPv6 local do servidor.
4. **Aplicação nos dispositivos:**
   - Após salvar no app Deco, desconectar e reconectar o Wi-Fi dos aparelhos (ou renovar a concessão DHCP) para receberem o novo DNS `192.168.68.123`.
