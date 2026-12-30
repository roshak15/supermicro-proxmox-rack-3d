# PROJECT_MAP — Supermicro AS-1115CS-TNR 19" Rack & Proxmox VE 3D
_Updated: 2026-12-30T22:21:51+00:00 | Backend: `local_json_fallback` (`docs/project_graph.json`) | Nodes: 545 | Edges: 800_

## 1. Repository Files & Modules
- `.github/workflows/ci.yml` (2.8 KB)
- `.github/workflows/pages.yml` (0.7 KB)
- `.gitignore` (0.1 KB)
- `README.md` (7.0 KB)
- `app.js` (76.9 KB)
- `assets/app-icon.svg` (1.3 KB)
- `assets/render_proxmox_vms.webp` (97.8 KB)
- `assets/render_rack_overview.webp` (60.1 KB)
- `assets/render_server_assembled.webp` (91.5 KB)
- `assets/render_server_exploded.webp` (93.6 KB)
- `docs/references/extracted_facts.json` (144.0 KB)
- `docs/references/status.json` (2.4 KB)
- `docs/spec.json` (49.4 KB)
- `hardware_data.js` (62.0 KB)
- `index.html` (39.3 KB)
- `manifest.webmanifest` (0.5 KB)
- `scripts/build_master_scene.py` (9.8 KB)
- `scripts/colab_extract_spec.py` (23.4 KB)
- `scripts/colab_model_qa.py` (70.6 KB)
- `scripts/colab_playwright_qa.py` (97.3 KB)
- `scripts/colab_task.py` (6.0 KB)
- `scripts/export_glb.py` (18.6 KB)
- `scripts/m3_studio_fx.py` (21.7 KB)
- `scripts/parts_compute_mb.py` (13.4 KB)
- `scripts/parts_io_power.py` (12.9 KB)
- `scripts/parts_jbod_drives.py` (24.8 KB)
- `scripts/parts_rack_chassis.py` (34.7 KB)
- `scripts/parts_storage_cooling.py` (9.5 KB)

## 2. 3D Assets, Renders & Videos
- `assets/app-icon.svg` [svg] (1.3 KB)
- `assets/proxmox_supermicro_showcase.mp4` [mp4] (4660.8 KB)
- `assets/render_proxmox_vms.png` [png] (2326.2 KB)
- `assets/render_proxmox_vms.webp` [webp] (146.4 KB)
- `assets/render_rack_overview.png` [png] (2231.0 KB)
- `assets/render_rack_overview.webp` [webp] (110.3 KB)
- `assets/render_server_assembled.png` [png] (2397.4 KB)
- `assets/render_server_assembled.webp` [webp] (173.5 KB)
- `assets/render_server_exploded.png` [png] (2396.2 KB)
- `assets/render_server_exploded.webp` [webp] (150.9 KB)
- `assets/supermicro_rack_as1115cs.glb` [glb] (7955.0 KB)
- `assets/turntable_360.mp4` [mp4] (1994.8 KB)
- `blend/Supermicro_AS1115CS_Proxmox_Rack.blend` [blend] (9182.2 KB)
- `docs/qa_screenshots/desktop_almalinux_cockpit.png` [png] (404.6 KB)
- `docs/qa_screenshots/desktop_exploded.png` [png] (614.3 KB)
- `docs/qa_screenshots/desktop_proxmox_vm.png` [png] (545.7 KB)
- `docs/qa_screenshots/desktop_schematic.png` [png] (277.5 KB)
- `docs/qa_screenshots/desktop_wd_anatomy.png` [png] (583.0 KB)
- `docs/qa_screenshots/iphone13_view.png` [png] (294.0 KB)
- `docs/qa_screenshots/pixel7_view.png` [png] (286.8 KB)
- `docs/references/ref_block_diagram.png` [png] (104.1 KB)
- `docs/references/ref_front_view.png` [png] (199.8 KB)

## 3. Server & Rack Components ↔ SpecItem ↔ GLB Nodes
- `Rack_Cabinet_18U` (18U 19" Server Rack Cabinet (+ EIA-310-D Rails)) → `EIA-310-D-18U / MCP-290-00063-0N` [600.0, 950.0, 1000.0] [built]
- `Rack_Cabling` (True 2N Power (PDU-A/B), Dual SAS4 Multipath, 25GbE DAC & IPMI Cabling) → `True 2N C13/C14 + C19/C20 UPS + 2× SAS4 SFF-8644 + 2× SFP28 DAC + CAT6A IPMI` [496.4, 793.7, 659.1] [built]
- `Rack_Cluster_Nodes` (Proxmox Cluster Peers pve2 (U9) & pve3 (U7)) → `AS-1115CS-TNR (×2)` [482.6, 616.0, 131.9] [built]
- `Rack_JBOD_2U_12Bay` (Supermicro CSE-826 2U 12-Bay 3.5" LFF SAS4 JBOD (U4–U5)) → `CSE-826 / 12× WD Ultrastar DC HC590 26TB + 2× PWS-920P-SQ` [482.6, 648.0, 88.0] [built]
- `Rack_PDU_A_0U` (0U Vertical Metered Rack PDU — Feed A (UPS, Rear Right +X)) → `PDU-0U-12C13-2C19-FEED-A` [56.0, 52.0, 760.0] [built]
- `Rack_PDU_B_0U` (0U Vertical Metered Rack PDU — Feed B (Utility/ATS, Rear Left -X)) → `PDU-0U-12C13-2C19-FEED-B` [56.0, 52.0, 760.0] [built]
- `Rack_ToR_Switch_1U` (1U ToR 25GbE SFP28 Switch (U16)) → `TOR-25G-SFP28-24P-4Q` [482.6, 400.0, 43.5] [built]
- `Rack_UPS_2U` (2U Online Double-Conversion Rack UPS 3000 VA (U1–U2)) → `UPS-3000VA-2U-ONLINE (Feed A)` [482.6, 580.0, 87.5] [built]
- `SM_Air_Shroud` (1U Molded Airflow Shroud) → `CSE-LB16TS-R860AWP-A (Molded Air Shroud)` [262.0, 220.0, 32.0] [built]
- `SM_BMC_AST2600_IO` (ASPEED AST2600 BMC & Rear I/O Panel) → `ASPEED AST2600 + RTL8211F + uPD720202` [84.0, 120.0, 25.8] [built]
- `SM_CPU_EPYC_SP5` (AMD EPYC 9004/9005 Processor & Socket SP5 (LGA-6096)) → `Socket SP5 (LGA-6096) / AMD EPYC 9004/9005` [108.0, 86.0, 10.0] [built]
- `SM_Chassis_Base` (1U Chassis Base CSE-LB16TS-R860AWP-A) → `CSE-LB16TS-R860AWP-A` [437.0, 600.0, 41.5] [built]
- `SM_DDR5_DIMMs_12x` (12× DDR5 ECC RDIMM Memory Slots (DIMMA1–DIMML1)) → `DIMMA1-DIMML1 (12× DDR5 ECC RDIMM 1DPC)` [224.0, 142.0, 31.3] [built]
- `SM_Fan_Wall_6x` (6× 4cm Counter-Rotating System Fans FAN-0163L4) → `FAN-0163L4` [306.0, 56.0, 40.0] [built]
- `SM_Front_Control_Ears` (Front Control Panel, Service Tag & 19" Rack Ears) → `CSE-LB16TS-R860AWP-A (Front Panel / JF1)` [482.6, 40.0, 43.0] [built]
- `SM_Heatsink_1U` (1U Passive SP5 CPU Heatsink (6× Torx T20)) → `CSE-LB16TS-R860AWP-A (1U Passive SP5 Heatsink)` [118.0, 92.0, 21.8] [built]
- `SM_M2_Boot_SSDs_2x` (2× M.2 PCIe 3.0 x2 Boot NVMe SSDs (M.2-C1 & M.2-C2)) → `M.2-C1 / M.2-C2 (NVMe 2280/22110 Boot)` [95.0, 265.0, 6.0] [built]
- `SM_Motherboard_H13SSW` (Supermicro H13SSW Motherboard (Socket SP5)) → `H13SSW` [312.16, 340.36, 16.0] [built]
- `SM_NVMe_Backplane` (10-Bay PCIe 5.0 NVMe/SATA/SAS Backplane BPN-NVME5-LB16A-S10) → `BPN-NVME5-LB16A-S10` [396.0, 38.0, 36.0] [built]
- `SM_NVMe_Caddies_10x` (10× Hot-Swap 2.5" NVMe Drive Carriers (Bays 0–9)) → `CSE-LB16TS-R860AWP-A (Tool-less 2.5" Carrier ×10)` [395.0, 125.0, 36.0] [built]
- `SM_PCIe_AIOM_Networking` (PCIe 5.0 x16 Risers (RSC-D-6G5 / RSC-DR-6G5) & Dual OCP 3.0 AIOM) → `RSC-D-6G5 + RSC-DR-6G5 + AIOM1/AIOM2 (OCP 3.0)` [308.0, 160.0, 32.5] [built]
- `SM_PSU_Redundant_2x` (2× 860W Redundant Hot-Swap Power Supplies) → `PWS-861A-1R / PWS-860P-1R2` [112.0, 348.0, 40.25] [built]
- `SM_Top_Cover` (Tool-less 1U Chassis Top Cover) → `CSE-LB16TS-R860AWP-A (Top Cover)` [437.0, 560.0, 3.0] [built]

## 4. Automated Tests (Colab)
- `test:colab_model_media_qa`: **PASS** — v1.2.0 Model QA PASS: Khronos glTF-Validator 0 err / 0 warn / 0 tangent warn (70 KTX2/Meshopt compat infos), 7.769MB<=10MB, 60,376 tris<=300k, 34/34 ALL-UASTC KTX2<=2048px, 227/227 textured TANGENT (419/419 total), 54/54 unique hierarchy nodes (24 top+10 NVMe+4 SN861+12 JBOD+4 HC590), 6/6 LED mats, 0 transmission, 23/23 spec +/-2mm (max 1.7mm), 11/11 BOM, 0 overlaps, 4x PNG + 4x q90 WebP (0.568MB<=1.2MB) + 2x H264 yuv420p MP4
- `test:colab_playwright_e2e`: **PASS** — v1.2.0 Playwright 3/3 devices PASS (Desktop 1440x900, iPhone 13 390x844@2x, Pixel 7 412x915@2x, commit 2810ca8, live GitHub Pages PASS): 0 console/page/HTTP errors, 0 overflow, 23/23 UASTC+Meshopt nodes, dpr 2x on mobile (aniso 16x), audioMuted default, diff 63.1-70.0%, Pillar A (2N/UPS/NUT/HotSwap ZFS+Ceph/JL1) + Pillar B (WD SN861+HC590 4-layer) + Pillar D (Proxmox+AlmaLinux Cockpit+Podman+Terminal) + all v1.1 flows + 7 QA screenshots PASS
- `test:m2_geometry_qa`: **PASS** — 18/18 unique nodes built in Colab L4 OPTIX, 28,516 tris, max dev 1.7mm <= 2.0mm, 0 overlaps at Frame 60, blend 0.616 MB
- `test:m3_assets_qa`: **PASS** — Draco GLB 0.528MB (19/19 nodes, 0 transmission), 4x 1080p OPTIX PNGs, 360 turntable 1.136MB, 20s showcase 4.552MB

## 5. Recent Milestones / Commits
- `2810ca8` (2026-12-30): M12: Dual-Stack Proxmox/AlmaLinux Cockpit UI, WD SN861/HC590 Drive Anatomy, 2N Power/UPS/Storage lab & Crisp 2x WebGL
- `fbf764a` (2026-12-30): M11: 2N power/UPS Peukert/NUT, ZFS/Ceph/JBOD storage, Q=m*cp*dT + JL1 lid physics, WebAudio & unit tests
- `944bf59` (2026-12-30): M10: 2N PDU-A/B, 2U UPS, U4-U5 2U 12-Bay JBOD, exploded WD SN861 & HC590, ALL-UASTC KTX2+Meshopt GLB & q90 AgX renders
- `97ef3c7` (2026-12-30): M9: MikkTSpace tangents in KTX2+Meshopt GLB, v1.1 Colab Model QA & Playwright 3/3 PASS
- `de01cfd` (2026-12-30): M8: KTX2+Meshopt frontend, modular src/, CZ/EN, tour, airflow, HA/Ceph/ZFS, quiz, PWA & CI
- `877cc5e` (2026-12-30): M7: photorealistic PBR textures, Rack_Cabling, AgX Punchy WebP renders, and KTX2+Meshopt GLB
- `bdd65ac` (2026-12-30): M6: switch GitHub Pages to Actions workflow and add .nojekyll
- `decf922` (2026-12-30): M5: add Colab Playwright E2E tests (Desktop, iPhone 13, Pixel 7), QA screenshots, and update project graph
- `8c6ce70` (2026-12-30): M4.1: polish exploded board camera framing below raised SM_Top_Cover
- `5eba323` (2026-12-30): M4: build mobile-optimized Three.js 3D rack, H13SSW schematic, Proxmox VE VM simulator, and record M3 Colab QA
