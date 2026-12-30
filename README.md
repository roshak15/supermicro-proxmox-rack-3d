# Supermicro AS-1115CS-TNR — 19" Rack, H13SSW, 2N UPS/JBOD & Dual-Stack Proxmox / AlmaLinux 3D (v1.2.0)

Interaktivní webové 3D digitální dvojče **18U 19" datacentrového racku (EIA-310-D)** s výsuvným 1U serverem **Supermicro A+ CloudDC `AS-1115CS-TNR`** (základní deska **`H13SSW`**, šasi **`CSE-LB16TS-R860AWP-A`**), externí 2U diskovou policí **Supermicro `CSE-826` (12× 3.5" LFF SAS4 JBOD)**, **2N A+B napájením (`PDU-A` + `PDU-B` + `2U 3000 VA Online UPS`)**, rozborkou enterprise disků **Western Digital Ultrastar (`DC SN861` NVMe & `DC HC590` HelioSeal HDD)**, reálnou termodynamikou a Dual-Stack přepínačem **Proxmox VE 8.3 ↔ AlmaLinux 9.5 Cockpit (libvirt/KVM + rootless Podman Quadlet)**.

- **Živá aplikace (GitHub Pages):** https://roshak15.github.io/supermicro-proxmox-rack-3d/
- **GitHub Release `v1.2.0`:** https://github.com/roshak15/supermicro-proxmox-rack-3d/releases/tag/v1.2.0
- **Oficiální manuál serveru:** [MNL-2579.pdf — A+ Server AS-1115CS-TNR / EU (Rev 1.0c)](https://www.supermicro.com/manuals/superserver/1U/MNL-2579.pdf)
- **Oficiální manuál základní desky:** [MNL-2564.pdf — H13SSW Motherboard (Rev 1.0d)](https://www.supermicro.com/manuals/motherboard/H13/MNL-2564.pdf)
- **Znalostní graf & specifikace:** [`docs/PROJECT_MAP.md`](./docs/PROJECT_MAP.md) • [`docs/spec.json`](./docs/spec.json) • [`docs/project_graph.json`](./docs/project_graph.json)

---

## Klíčové interaktivní funkce (v1.2.0)

1. **Výsuv z racku, 23 kanonických dílů (54 uzlů) & ALL-UASTC KTX2 + Meshopt ostrost:**
   - Kliknutím na **`pve1`** (U11) se server vysune po kolejnicích `MCP-290-00063-0N` (`32 %`, snímek 20/60) a plynule rozloží do *Exploded View* (`0–100 %`, 0 kolizí).
   - Všech **34 PBR textur** (2K PCB `H13SSW` s měděnými cestami, štítky Supermicro / 80 PLUS Titanium / WD Ultrastar / EIA U01–U18) je komprimováno v **`KTX2 UASTC` + Zstd** s `16×` anisotropií a `Crisp 2x` HiDPI vykreslováním.
2. **Skutečná 2N A+B elektrika, 80 PLUS Titanium & 2U 3000 VA UPS (Peukert + NUT `upsmon`):**
   - Dvě nezávislé vertikální lišty: **`0U PDU-A` (černá/červená větev z 2U UPS)** a **`0U PDU-B` (modrá větev ze sítě/ATS)**.
   - Reálná křivka účinnosti `80 PLUS Titanium` (`PWS-861A-1R`), účiník `PF`, `VA`, `A @ 230 V` a `BTU/h`.
   - Simulace výpadku větve A, větve B i celkového **Blackoutu (230 V)** s Peukertovou křivkou vybíjení baterie (`LiFePO4` / `VRLA`) a automatickým řízeným vypnutím zátěže přes **NUT (`upsmon` FSD)** při `SoC ≤ 20 %`.
3. **Disková pole (`10× WD SN861 Gen5 NVMe` + `12× WD HC590 2U JBOD`) & Hot-Swap Fault Injection:**
   - Klikací hot-swap vysunutí libovolného šuplíku `Bay 0–9` nebo `JBOD Slot 0–11` za běhu.
   - Živá matematika `ZFS RAID10 / RAIDZ1 / RAIDZ2 / RAIDZ3 / Ceph 3× Replicated / Ceph EC 4+2`, stavová mašina `ONLINE → DEGRADED → RESILVERING → FAULTED` a detektor síťového úzkého hrdla **`2× 25GbE SFP28` vs. `2× 100GbE QSFP28`**.
4. **4vrstvá rozborka enterprise disků Western Digital (`🔬 Rozborka WD`):**
   - **`WD Ultrastar DC SN861` (16 TB, 2.5" U.3 PCIe Gen5 ×4, SFF-8201)**: caddy → žebrovaný CNC kryt s TIM → interní PCB s Gen5 ASIC, BiCS 3D TLC NAND a **PLP kondenzátory** → frézovaná vana.
   - **`WD Ultrastar DC HC590` (26 TB, 3.5" HelioSeal SAS 7 200 RPM, SFF-8301)**: LFF caddy + SAS/OptiNAND PCB → laserem svařené HelioSeal víko → **11 rotujících zrcadlových ploten** na FDB motoru → **HSA / VCM** magnet a oranžová parkovací rampa.
5. **Termodynamika ($Q = \dot{m} \cdot c_p \cdot \Delta T$), kolaps statického tlaku (`JL1`) & WebAudio:**
   - Sundání horního krytu `SM_Top_Cover` za chodu spustí **`JL1 Chassis Intrusion`**, únik 3D airflow částic horem mimo pasiv `SNK-P0087P`, nouzové vytočení `6× FAN-0163L4` na **`23 500 RPM (~86 dBA)`** a nárůst teploty CPU (s přepínačem *Servisní pauza* a procedurálním WebAudio zvukem, výchozí `Mute`).
6. **Dual-Stack OS Web UI (`Proxmox VE 8.3` ↔ `AlmaLinux 9.5 Cockpit`):**
   - Ostrá vektorová okna (CZ/EN): **Proxmox Web UI** (strom Datacenter, RRD SVG grafy, noVNC/xterm.js, HA/Ceph/ZFS/Live Migration) a **AlmaLinux Cockpit `:9090`** (`libvirt/KVM`, rootless **Podman 5.x `systemd Quadlet`** pody a interaktivní **Cockpit Terminal** s živými příkazy `zpool status -v`, `virsh list --all`, `podman pod ps`, `nvme list`, `ip -br a`, `upsc ups@localhost`, `ipmitool sdr`).

---

## Kusovník (BOM) — 23 kanonických 3D komponent (+ 30 pod-uzlů šuplíků a vrstev WD disků)

| # | GLB uzel | Název komponenty | Oficiální Part Number / Norma | Rozměry (mm) |
|---:|---|---|---|---|
| 1 | `Rack_Cabinet_18U` | 18U 19" Serverový rack & kolejnice | `EIA-310-D-18U` / `MCP-290-00063-0N` | 600 × 950 × 1000 |
| 2 | `Rack_ToR_Switch_1U` | 1U ToR 25GbE/100GbE Switch (U16) | `TOR-25G-SFP28-24P-4Q` | 482,6 × 400 × 43,5 |
| 3 | `Rack_Cluster_Nodes` | Proxmox Cluster Peers `pve2` (U9) & `pve3` (U7) | `AS-1115CS-TNR` (×2) | 482,6 × 616 × 131,9 |
| 4 | `Rack_JBOD_2U_12Bay` | 2U 12-Bay 3.5" LFF SAS4 JBOD (U4–U5, `Slot 0–11` + `WD HC590`) | `CSE-826` + `12× WD HC590 26TB` (SFF-8301) | 482,6 × 648 × 88 |
| 5 | `Rack_UPS_2U` | 2U Online Double-Conversion Rack UPS (U1–U2) | `UPS-3000VA-2U-ONLINE` (3000 VA / 2700 W) | 482,6 × 580 × 87,5 |
| 6 | `Rack_PDU_A_0U` | 0U Měřená PDU — Větev A (vpravo `+X`, z UPS) | `PDU-0U-12C13-2C19-FEED-A` | 56 × 52 × 760 |
| 7 | `Rack_PDU_B_0U` | 0U Měřená PDU — Větev B (vlevo `-X`, síť/ATS) | `PDU-0U-12C13-2C19-FEED-B` | 56 × 52 × 760 |
| 8 | `Rack_Cabling` | True 2N A+B silová, SAS4 multipath, 25GbE DAC & IPMI kabeláž | `C13/C14 A+B` + `SFF-8644 SAS4` + `SFP28 DAC` | 540 × 804 × 660 |
| 9–23 | `SM_*` (`15×` dílů `pve1`) | Kompletní 1U server `AS-1115CS-TNR` (`H13SSW`, `SP5`, `12× DDR5`, `10× WD SN861 Bay 0–9`, `BPN-NVME5`, `6× FAN-0163L4`, `2× M.2`, `2× Riser + 2× AIOM`, `AST2600`, `2× 860W Titanium PSU`) | `CSE-LB16TS-R860AWP-A` / `H13SSW` | 437 × 600 × 43 |

---

## Lokální spuštění & testy

```bash
# Statický HTTP server (zero-build ES moduly):
python3 -m http.server 8080

# Unit testy fyziky, 2N elektriky/UPS a ZFS/Ceph polí:
node --test tests/test_physics_storage.mjs
```

## Stav milníků

- [x] **M0–M5 (`v1.0.0`):** Extrakce `MNL-2579` & `MNL-2564` → `docs/spec.json`, 3D stavba v Colab Blenderu 4.5, Three.js WebGL aplikace, SVG schéma `H13SSW`, Proxmox simulátor, MP4 videa, Colab QA PASS.
- [x] **M6–M9 (`v1.1.0`):** GitHub Pages Actions workflow, 24 PBR map + MikkTSpace tangenty, KTX2 + Meshopt, AgX Punchy rendery + WebP, modularizace `src/*`, CZ/EN, 10kroková prohlídka, 3D airflow, kvíz, PWA offline.
- [x] **M10–M13 (`v1.2.0`):** Skutečná 2N `PDU-A/B` + `2U 3000 VA UPS` (Peukert + NUT) + `2U 12-Bay CSE-826 JBOD (U4–U5)`, 4vrstvá rozborka `WD Ultrastar DC SN861` & `DC HC590`, 34× `ALL-UASTC` KTX2 + `Crisp 2x` HiDPI, termodynamika otevřeného krytu (`JL1`) + WebAudio, Dual-Stack **Proxmox VE 8.3 ↔ AlmaLinux 9.5 Cockpit**, Colab Model QA & Playwright 3/3 PASS.
