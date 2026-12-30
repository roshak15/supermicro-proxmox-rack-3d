# Supermicro AS-1115CS-TNR — 19" Rack, H13SSW & Proxmox VE 3D

Interaktivní webová 3D aplikace zobrazující **18U 19" datacentrový rack (EIA-310-D)** s výsuvným 1U serverem **Supermicro A+ CloudDC `AS-1115CS-TNR`** (základní deska **`H13SSW`**, šasi **`CSE-LB16TS-R860AWP-A`**), plynulým rozkladem všech 15 vnitřních dílů do *Exploded View*, interaktivním blokovým schématem `H13SSW` a živým simulátorem **Proxmox VE 8.3** (KVM, LXC, redundance zdrojů 1+1 a Live Migration mezi `pve1` → `pve2` přes 25GbE ToR switch).

- **Živá aplikace (GitHub Pages):** https://roshak15.github.io/supermicro-proxmox-rack-3d/
- **Oficiální manuál serveru:** [MNL-2579.pdf — A+ Server AS-1115CS-TNR / EU (Rev 1.0c)](https://www.supermicro.com/manuals/superserver/1U/MNL-2579.pdf)
- **Oficiální manuál základní desky:** [MNL-2564.pdf — H13SSW Motherboard (Rev 1.0d)](https://www.supermicro.com/manuals/motherboard/H13/MNL-2564.pdf)
- **Znalostní graf & specifikace:** [`docs/PROJECT_MAP.md`](./docs/PROJECT_MAP.md) • [`docs/spec.json`](./docs/spec.json) • [`docs/project_graph.json`](./docs/project_graph.json)

---

## Klíčové interaktivní funkce

1. **Výsuv serveru z racku & plynulý Exploded View (0–100 %):**
   - Kliknutím přímo na server **`pve1`** v pozici U11 se server plynule vysune po teleskopických kolejnicích `MCP-290-00063-0N` (`32 %`, snímek 20/60).
   - Posuvník `0–100 %` a předvolby (`V racku`, `Vysunout`, `Rozložit`) plynule přehrávají 60snímkovou animaci víceúrovňového rozkladu všech 15 dílů bez kolizí.
   - Možnost skrýt rám 18U racku (`Rám racku`) i jednotlivé díly pro neomezenou 360° inspekci.
2. **Interaktivní blokové schéma `H13SSW` (SVG):**
   - Obousměrná synchronizace mezi 2D SVG blokovým schématem (podle `MNL-2564` Obr. 1-3) a 3D modelem.
   - Kliknutí na blok (`Socket SP5`, `DDR5 A–F/G–L`, `JMCIO1–8`, `BPN-NVME5-LB16A-S10`, `AST2600 BMC`, `AIOM1/2`, `2× 860W PSU`, `ToR Switch`) automaticky rozloží server a zaměří příslušný díl ve 3D.
3. **Proxmox VE 8.3 Virtualizační simulátor:**
   - 4 realistické zátěže: `VM 101 • docker-host` (Debian 13 KVM), `VM 102 • win-dc01` (Windows Server 2025 KVM), `CT 103 • edge-proxy` (Alpine LXC), `VM 104 • pg-analytics` (Ubuntu 24.04 KVM).
   - Zapínání/vypínání VM v reálném čase aktualizuje plovoucí 3D holografické obrazovky nad `pve1`, energetické paprsky k `CPU / DDR5 / NVMe / AIOM`, aktivitu hardwaru, telemetrii vCPU/RAM/IOPS/RPM i odběr na `PSU 1` + `PSU 2`.
   - **PSU 1 Failover Test:** simuluje výpadek prvního zdroje — druhý 860W zdroj převezme 100 % zátěže bez výpadku VM (`0 ms`), ventilátory zvýší otáčky a ve 3D se rozsvítí indikátor poruchy.
   - **Live Migration (`pve1 → pve2` a zpět):** animovaný přenos běžící `VM 101 • docker-host` po optickém oblouku přes `Rack_ToR_Switch_1U` (U16) na uzel `pve2` (U9) bez výpadku.
4. **Videa, Cycles FullHD rendery & zdroje:**
   - 20s výukové video [`assets/proxmox_supermicro_showcase.mp4`](./assets/proxmox_supermicro_showcase.mp4) se 4 klikatelnými kapitolami (`0s`, `5s`, `10s`, `15s`).
   - 360° orbitální animace [`assets/turntable_360.mp4`](./assets/turntable_360.mp4), 4× 1080p Cycles OPTIX PNG rendery a zdrojový soubor [`blend/Supermicro_AS1115CS_Proxmox_Rack.blend`](./blend/Supermicro_AS1115CS_Proxmox_Rack.blend).
5. **Mobilní optimalizace:**
   - Zero-build ES moduly (`three@0.170.0` + `DRACOLoader` 1.5.7 pro 541 KB Draco L6 GLB), adaptivní portrétová kamera, výsuvný *Bottom Sheet* (`≤ 768 px`), dotykové cíle `≥ 44 px`, `safe-area-inset` a paměťově úsporný WebGL `pixelRatio` strop.

---

## Kusovník (BOM) — 18 interaktivních 3D uzlů

| # | GLB uzel | Název komponenty | Oficiální Part Number | Rozměry (mm) |
|---:|---|---|---|---|
| 1 | `Rack_Cabinet_18U` | 18U 19" Serverový rack & kolejnice | `EIA-310-D-18U` / `MCP-290-00063-0N` | 600 × 950 × 1000 |
| 2 | `Rack_ToR_Switch_1U` | 1U ToR 25GbE SFP28 Switch (U16) | `TOR-25G-SFP28-24P-4Q` | 482,6 × 400 × 43,5 |
| 3 | `Rack_Cluster_Nodes` | Proxmox Peers `pve2` (U9), `pve3` (U7), 2U UPS & 0U PDU | `AS-1115CS-TNR` (×2) + 2U UPS + 0U PDU | 517,3 × 807 × 780 |
| 4 | `SM_Chassis_Base` | 1U Základna šasi (`pve1`, U11) | `CSE-LB16TS-R860AWP-A` | 437 × 600 × 41,5 |
| 5 | `SM_Top_Cover` | Beznástrojový horní kryt 1U | `CSE-LB16TS-R860AWP-A` (Top Cover) | 437 × 560 × 3 |
| 6 | `SM_Front_Control_Ears` | Čelní ovládací panel, Service Tag & 19" uši | `CSE-LB16TS-R860AWP-A` (JF1) | 482,6 × 40 × 43 |
| 7 | `SM_NVMe_Caddies_10x` | 10× Hot-Swap 2,5" NVMe rámečky (0–9) | `CSE-LB16TS-R860AWP-A` (Carrier ×10) | 395 × 125 × 36 |
| 8 | `SM_NVMe_Backplane` | 10-Bay PCIe 5.0 NVMe/SATA/SAS Backplane | `BPN-NVME5-LB16A-S10` | 396 × 38 × 36 |
| 9 | `SM_Fan_Wall_6x` | 6× 4cm protiběžné PWM ventilátory | `FAN-0163L4` (×6) | 306 × 56 × 40 |
| 10 | `SM_Air_Shroud` | 1U tvarovaný vzduchový usměrňovač | `CSE-LB16TS-R860AWP-A` (Air Shroud) | 262 × 220 × 32 |
| 11 | `SM_Motherboard_H13SSW` | Základní deska Supermicro H13SSW | `H13SSW` (JTPM1: `AOM-TPM-9670V`) | 312,16 × 340,36 × 16 |
| 12 | `SM_CPU_EPYC_SP5` | AMD EPYC 9004/9005 & Socket SP5 | `Socket SP5` (LGA-6096) | 108 × 86 × 10 |
| 13 | `SM_Heatsink_1U` | 1U Pasivní chladič SP5 (6× Torx T20) | `CSE-LB16TS-R860AWP-A` (SP5 Heatsink) | 118 × 92 × 21,8 |
| 14 | `SM_DDR5_DIMMs_12x` | 12× DDR5 ECC RDIMM (DIMMA1–DIMML1) | `DIMMA1–DIMML1` (12-Ch 1DPC) | 224 × 142 × 31,3 |
| 15 | `SM_M2_Boot_SSDs_2x` | 2× M.2 PCIe 3.0 x2 Boot NVMe SSD | `M.2-C1` / `M.2-C2` (2280/22110) | 95 × 265 × 6 |
| 16 | `SM_PCIe_AIOM_Networking` | PCIe 5.0 x16 Risery & Dual OCP 3.0 AIOM | `RSC-D-6G5` / `RSC-DR-6G5` + `AIOM1/2` | 308 × 160 × 32,5 |
| 17 | `SM_BMC_AST2600_IO` | ASPEED AST2600 BMC & zadní I/O panel | `ASPEED AST2600` + `RTL8211F` + `uPD720202` | 84 × 120 × 25,8 |
| 18 | `SM_PSU_Redundant_2x` | 2× 860W redundantní Hot-Swap zdroje | `PWS-861A-1R` / `PWS-860P-1R2` | 112 × 348 × 40,25 |

---

## Lokální spuštění

Aplikace běží bez jakéhokoli build kroku (zero-build ES modules). Stačí jakýkoli statický HTTP server:

```bash
python3 -m http.server 8080
# Otevřít http://localhost:8080
```

## Stav milníků

- [x] **M0:** Založení repozitáře, Spanner-compatible grafu projektu (`docs/project_graph.json` + `docs/PROJECT_MAP.md`) a Colab orchestrátoru (`scripts/colab_task.py`)
- [x] **M1:** Stažení PDF `MNL-2579` + `MNL-2564` v Colabu, extrakce referenčních PNG výkresů a vygenerování `docs/spec.json`
- [x] **M2:** Iterativní generování 18U racku a všech 15 podsestav `AS-1115CS-TNR` v Colabu z `spec.json` (0 kolizí na snímku 60, max odchylka 1,7 mm)
- [x] **M3:** Export Draco L6 `.glb` (541 KB, 19 uzlů), 4× 1080p Cycles OPTIX PNG renderů, `turntable_360.mp4` + 20s výukového `proxmox_supermicro_showcase.mp4`
- [x] **M4:** Interaktivní Three.js WebGL aplikace (`index.html`, `styles.css`, `app.js`, `hardware_data.js`), mobilní Bottom Sheet UI, interaktivní SVG schéma `H13SSW` a Proxmox VE 8.3 simulátor včetně Live Migration & PSU Failover testu
- [x] **M5:** Playwright E2E testy v Colabu (Desktop `1440×900`, iPhone 13 `390×844`, Pixel 7 `412×915` — 3/3 PASS, 0 chyb, 0 přetečení, screenshot diffy + QA snímky) a aktivace GitHub Pages (`main /`)
