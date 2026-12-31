# Supermicro AS-1115CS-TNR — 19" Rack, H13SSW, 3-Variant Network Gear, 2N UPS/JBOD & Deep WD Teardown 3D (v1.3.0)

Interaktivní webové 3D digitální dvojče **18U 19" datacentrového racku (EIA-310-D)** s výsuvným 1U serverem **Supermicro A+ CloudDC `AS-1115CS-TNR`** (`H13SSW` / `CSE-LB16TS-R860AWP-A`), **přepínatelným reálným síťovým a bezpečnostním stackem (`MikroTik CCR2216` + `FortiGate 200G` / `Palo Alto PA-3410` + `MikroTik CRS518`)**, **1U Patch Panelem (`U15`)**, **1U OOB Switchem (`U14`)**, **7 samostatně skrývatelnými vrstvami kabeláže a záslepkami**, **2U 12-Bay JBOD (`CSE-826` s odklopitelným víkem)**, **2N A+B napájením (`PDU-A/B` + `2U 3000 VA UPS` + `PE` zemnicí sběrnicí)**, **hlubokou 9/10vrstvou rozborkou disků WD Ultrastar (`DC SN861` & `DC HC590`)** a Dual-Stack přepínačem **Proxmox VE 8.3 ↔ AlmaLinux 9.5 Cockpit (libvirt/KVM + Podman Quadlet)**.

- **Živá aplikace (GitHub Pages):** https://roshak15.github.io/supermicro-proxmox-rack-3d/
- **GitHub Release `v1.3.0`:** https://github.com/roshak15/supermicro-proxmox-rack-3d/releases/tag/v1.3.0
- **Oficiální manuál serveru:** [MNL-2579.pdf — A+ Server AS-1115CS-TNR / EU (Rev 1.0c)](https://www.supermicro.com/manuals/superserver/1U/MNL-2579.pdf)
- **Oficiální manuál základní desky:** [MNL-2564.pdf — H13SSW Motherboard (Rev 1.0d)](https://www.supermicro.com/manuals/motherboard/H13/MNL-2564.pdf)
- **Audit, kalibrace & znalostní graf:** [`docs/PROJECT_MAP.md`](./docs/PROJECT_MAP.md) • [`docs/spec.json`](./docs/spec.json) • [`docs/gear_alignment.json`](./docs/gear_alignment.json) • [`docs/audit_racku_server.md`](./docs/audit_racku_server.md)

---

## Klíčové interaktivní funkce (v1.3.0)

1. **Přepínač 3 síťových topologií ze skutečných 3D sesterských modelů (`U16–U18`):**
   - **Varianta 1 — `1× MikroTik`:** `U18` [`MikroTik CCR2216-1G-12XS-2XQ`](https://github.com/roshak15/mikrotik-ccr2216-3d) + `U17` `1U Blanking Panel` + `U16` [`MikroTik CRS518-16XS-2XQ-RM`](https://github.com/roshak15/mikrotik-crs518-3d) (přímý 2× 100G QSFP28 propoj).
   - **Varianta 2 — `MikroTik + FortiGate 200G`:** `U18` `CCR2216` → `U17` [`Fortinet FortiGate 200G`](https://github.com/roshak15/fortigate-200g-3d) (SP5/NP7Lite, `+145–175 W`) → `U16` `CRS518`.
   - **Varianta 3 — `MikroTik + Palo Alto PA-3410`:** `U18` `CCR2216` → `U17` [`Palo Alto PA-3410`](https://github.com/roshak15/paloalto-pa-3410-3d) (SP3 12-Core, 4× 25G SFP28, `+133–170 W`) → `U16` `CRS518`.
   - Každé sesterské zařízení lze v racku **kliknutím inspektovat**, **vysunout a otevřít jeho kryt / animaci** přímo v 18U šasi a přepnutí okamžitě mění 2N AC zátěž, runtime 2U UPS i živý **RouterOS / FortiOS / PAN-OS CLI** výstup.
2. **Kompletní racková infrastruktura (`U15` Patch Panel, `U14` OOB Switch, Záslepky) & 7 vrstev kabeláže:**
   - Samostatně přepínatelné vrstvy: **`Patchcordy přední`** (+ variantní propojky), **`6× 25G/100G DAC`** (`pve1–pve3`), **`Zadní IPMI/OOB svazek`** (9 zařízení → `U15`), **`4× SAS4 Multipath`** (`JBOD` → `pve1/pve2`), **`2N Power + CEE 16A + PE zemnění`** a **`1U Záslepky`**.
   - Odebrání záslepek okamžitě aktivuje termální recirkulaci horkého vzduchu (**`+2,8 °C`** na sání a zvýšení otáček ventilátorů).
3. **Hluboká 9vrstvá / 10vrstvá rozborka disků Western Digital (`🔬 Rozborka WD`) + odklopitelné víko 2U JBODu:**
   - **`WD Ultrastar DC SN861` (16 TB, 2.5" U.3 Gen5 NVMe, `Bay 0` — 9 vrstev):** 4× M2 Torx šroubky → žebrovaný kryt → TIM podložky → **odnímatelný IHS odhalující duhový křemíkový čip PCIe Gen5 řadiče** → **řez 16vrstvého 3D BiCS NAND se zlatými wire-bondy** → **banka 8× PLP kondenzátorů** → 8vrstvá PCB → frézovaná vana → 2.5" caddy.
   - **`WD Ultrastar DC HC590` (26 TB, 3.5" HelioSeal SAS, `JBOD Slot 0` — 10 vrstev):** laserem svařené víko HelioSeal → **oddělitelný horní VCM neodymový magnet** → přítlačný kroužek → samostatná horní plotna → svazek 10 zrcadlových ploten (7 200 RPM) → **otočné raménko HSA s měděnou cívkou a živou animací `Seek` vs. `Park`** → oranžová parkovací rampa → základna HDA s **odhaleným 12pólovým měděným FDB statorem** a kapslí vysoušedla → spodní OptiNAND PCB → 3.5" caddy + tlačítko **`Odklopit víko 2U JBODu` (`JBOD_Top_Cover`)**.
4. **Skutečná 2N A+B elektrika, 80 PLUS Titanium & 2U 3000 VA UPS (Peukert + NUT `upsmon`):**
   - Nezávislé lišty **`0U PDU-A` (UPS)** a **`0U PDU-B` (ATS/síť)**, výpadek větve A/B i celkový Blackout s Peukertovou křivkou baterie (`LiFePO4`/`VRLA`) a automatickým **NUT FSD** shutdownem při `SoC ≤ 20 %`.
5. **Disková pole (`ZFS` / `Ceph`), Termodynamika (`Q = m·cp·ΔT` + `JL1`) & Dual-Stack OS Web UI:**
   - Interaktivní hot-swap `Bay 0–9` & `JBOD Slot 0–11` (`ONLINE → DEGRADED → RESILVERING`), otevření `SM_Top_Cover` (`JL1` kolaps tlaku → `23 500 RPM` + WebAudio, výchozí `Mute`), **Proxmox VE 8.3** ↔ **AlmaLinux 9.5 Cockpit (`libvirt/KVM` + `Podman Quadlet` + Live Terminal)**, `37/37 ALL-UASTC KTX2` + `Meshopt` (`8,39 MB`) + `Crisp 2x` HiDPI.

---

## Kusovník (BOM) — 25 kanonických 3D komponent + 4 reálné sesterské GLB (`76` ověřených uzlů v hlavním GLB)

| # | GLB uzel / soubor | Název komponenty | Oficiální Part Number / Norma | Rozměry (mm) |
|---:|---|---|---|---|
| 1 | `Rack_Cabinet_18U` | 18U 19" Serverový rack & kolejnice | `EIA-310-D-18U` / `MCP-290-00063-0N` | 600 × 950 × 1000 |
| 2 | `assets/gear/mikrotik_ccr2216.glb` | `U18` Core 100G/25G Edge Router | `MikroTik CCR2216-1G-12XS-2XQ` | 482,6 × 369,9 × 44,0 |
| 3 | `assets/gear/{fortigate_200g,paloalto_pa3410}.glb` | `U17` Přepínatelný NGFW (nebo `Rack_Blanking_U17`) | `FortiGate 200G` / `Palo Alto PA-3410` | 482,6 × 385–413 × 43,5 |
| 4 | `assets/gear/mikrotik_crs518.glb` | `U16` ToR 25G/100G L3HW Switch | `MikroTik CRS518-16XS-2XQ-RM` | 482,6 × 287,5 × 44,9 |
| 5 | `Rack_Patch_Panel_1U` | `U15` 1U Hybridní Patch Panel (24× CAT6A + LC OM4 + Brush) | `PP-1U-24KEY-LC-BRUSH` | 482,6 × 140 × 44,0 |
| 6 | `Rack_OOB_Switch_1U` | `U14` 1U OOB Management Switch (IPMI/BMC/UPS/PDU) | `OOB-1U-24GE-MGMT` | 482,6 × 240 × 44,0 |
| 7 | `Rack_Blanking_Panels` | 1U Záslepky volných pozic (`U03/06/08/10/12/13` + `U17`) | `EIA-310-D-BLANK-1U` | 482,6 × 18 × 44,0 |
| 8 | `Rack_Cluster_Nodes` | Proxmox Cluster Peers `pve2` (`U09`) & `pve3` (`U07`) | `AS-1115CS-TNR` (×2) | 482,6 × 616 × 131,9 |
| 9 | `Rack_JBOD_2U_12Bay` | `U04–U05` 2U 12-Bay SAS4 JBOD (`JBOD_Top_Cover` + 10L `WD HC590`) | `CSE-826` + `12× WD HC590 26TB` | 482,6 × 648 × 88,0 |
| 10 | `Rack_UPS_2U` | `U01–U02` 2U Online Double-Conversion UPS | `UPS-3000VA-2U-ONLINE` | 482,6 × 580 × 87,5 |
| 11–12 | `Rack_PDU_A_0U` / `Rack_PDU_B_0U` | 0U Měřené PDU — Větev A (UPS) & Větev B (ATS/síť) | `PDU-0U-12C13-2C19-FEED-A/B` | 56 × 52 × 760 |
| 13 | `Rack_Cabling` (`7× Cables_*`) | 7 skrývatelných vrstev kabeláže (Patchcordy, Variant A/NGFW, 6× DAC, OOB, 4× SAS4, 2N+PE) | `SFP28/QSFP28 + SFF-8644 + C13/C20 + PE` | 540 × 810 × 860 |
| 14–28 | `SM_*` (`15×` dílů `pve1`, `U11`) | Kompletní 1U server `AS-1115CS-TNR` (`H13SSW`, `SP5`, `12× DDR5`, `10× WD SN861` + 9L rozborka, `BPN-NVME5`, `6× FAN-0163L4`, `2× M.2`, `2× Riser + 2× AIOM`, `AST2600`, `2× 860W Titanium PSU`) | `CSE-LB16TS-R860AWP-A` / `H13SSW` | 437 × 600 × 43 |

---

## Lokální spuštění & testy

```bash
# Statický HTTP server (zero-build ES moduly):
python3 -m http.server 8080

# Unit testy fyziky, 2N elektriky/UPS, ZFS/Ceph polí & 3 síťových variant:
node --test tests/test_physics_storage.mjs tests/test_network_variants.mjs
```

## Stav milníků

- [x] **M0–M5 (`v1.0.0`):** Extrakce `MNL-2579` & `MNL-2564` → `docs/spec.json`, 3D stavba v Colab Blenderu 4.5, Three.js WebGL aplikace, SVG schéma `H13SSW`, Proxmox simulátor, MP4 videa, Colab QA PASS.
- [x] **M6–M9 (`v1.1.0`):** GitHub Pages Actions workflow, 24 PBR map + MikkTSpace tangenty, KTX2 + Meshopt, AgX Punchy rendery + WebP, modularizace `src/*`, CZ/EN, 10kroková prohlídka, 3D airflow, kvíz, PWA offline.
- [x] **M10–M13 (`v1.2.0`):** Skutečná 2N `PDU-A/B` + `2U 3000 VA UPS` (Peukert + NUT) + `2U 12-Bay CSE-826 JBOD (U4–U5)`, 4vrstvá rozborka `WD SN861` & `HC590`, 34× `ALL-UASTC` KTX2 + `Crisp 2x` HiDPI, termodynamika `JL1` + WebAudio, Dual-Stack **Proxmox VE 8.3 ↔ AlmaLinux 9.5 Cockpit**.
- [x] **M14–M17 (`v1.3.0`):** Integrace 4 reálných sesterských 3D GLB (`CCR2216`, `CRS518`, `FortiGate 200G`, `Palo Alto PA-3410`) s přepínačem 3 topologií a otevíráním krytů v racku, `U15` Patch Panel + `U14` OOB Switch + záslepky (`+2,8 °C` recirkulace) + 7 skrývatelných vrstev kabeláže, hluboká **9vrstvá `WD SN861`** a **10vrstvá `WD HC590`** rozborka (křemíkový die, NAND wire-bondy, FDB stator, Seek/Park HSA) + `JBOD_Top_Cover`, `37/37 ALL-UASTC` GLB (`8,39 MB`, `76` uzlů), Colab Model + 4/4 Sister GLB + Playwright 3/3 E2E QA **ALL PASS**.
