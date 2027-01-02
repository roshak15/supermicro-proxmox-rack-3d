# PROJECT_MAP — Supermicro AS-1115CS-TNR 19" Rack & Proxmox VE 3D
_Updated: 2027-01-02T18:59:06+00:00 | Backend: `local_json_fallback` (`docs/project_graph.json`) | Nodes: 631 | Edges: 889_

## 1. Repository Files & Modules
- `.github/workflows/ci.yml` (4.4 KB)
- `.github/workflows/pages.yml` (0.7 KB)
- `.gitignore` (0.1 KB)
- `README.md` (8.9 KB)
- `app.js` (90.9 KB)
- `assets/app-icon.svg` (1.3 KB)
- `assets/render_proxmox_vms.webp` (97.8 KB)
- `assets/render_rack_overview.webp` (60.1 KB)
- `assets/render_server_assembled.webp` (91.5 KB)
- `assets/render_server_exploded.webp` (93.6 KB)
- `docs/audit_racku_server.md` (10.2 KB)
- `docs/gear_alignment.json` (9.4 KB)
- `docs/qa_model_report.json` (38.4 KB)
- `docs/qa_playwright_report.json` (35.6 KB)
- `docs/references/extracted_facts.json` (144.0 KB)
- `docs/references/status.json` (2.4 KB)
- `docs/spec.json` (53.7 KB)
- `hardware_data.js` (74.5 KB)
- `index.html` (47.6 KB)
- `manifest.webmanifest` (0.5 KB)
- `scripts/bake_ao_hdri_v2.py` (7.8 KB)
- `scripts/build_master_scene.py` (10.8 KB)
- `scripts/calibrate_external_gear.py` (18.0 KB)
- `scripts/colab_extract_spec.py` (23.4 KB)
- `scripts/colab_model_qa.py` (75.9 KB)
- `scripts/colab_playwright_qa.py` (115.9 KB)
- `scripts/colab_task.py` (6.0 KB)
- `scripts/export_glb.py` (19.9 KB)

## 2. 3D Assets, Renders & Videos
- `assets/app-icon.svg` [svg] (1.3 KB)
- `assets/gear/fortigate_200g.glb` [glb] (1803.9 KB)
- `assets/gear/mikrotik_ccr2216.glb` [glb] (3524.3 KB)
- `assets/gear/mikrotik_crs518.glb` [glb] (3052.7 KB)
- `assets/gear/paloalto_pa3410.glb` [glb] (1192.2 KB)
- `assets/proxmox_supermicro_showcase.mp4` [mp4] (4660.8 KB)
- `assets/render_proxmox_vms.png` [png] (2340.2 KB)
- `assets/render_proxmox_vms.webp` [webp] (150.3 KB)
- `assets/render_rack_overview.png` [png] (2350.5 KB)
- `assets/render_rack_overview.webp` [webp] (137.1 KB)
- `assets/render_server_assembled.png` [png] (2514.5 KB)
- `assets/render_server_assembled.webp` [webp] (205.0 KB)
- `assets/render_server_exploded.png` [png] (2494.5 KB)
- `assets/render_server_exploded.webp` [webp] (169.3 KB)
- `assets/supermicro_rack_as1115cs.glb` [glb] (8587.0 KB)
- `assets/turntable_360.mp4` [mp4] (2280.5 KB)
- `blend/Supermicro_AS1115CS_Proxmox_Rack.blend` [blend] (9449.6 KB)
- `docs/qa_screenshots/desktop_almalinux_cockpit.png` [png] (485.9 KB)
- `docs/qa_screenshots/desktop_exploded.png` [png] (644.9 KB)
- `docs/qa_screenshots/desktop_proxmox_vm.png` [png] (569.6 KB)
- `docs/qa_screenshots/desktop_schematic.png` [png] (290.7 KB)
- `docs/qa_screenshots/desktop_v13_fortigate_open.png` [png] (483.7 KB)

## 3. Server & Rack Components ↔ SpecItem ↔ GLB Nodes
- `Rack_Blanking_Panels` (1U EIA-310-D Blanking Panels (U03, U06, U08, U10, U12, U13 + Toggleable U17)) → `MCP-210-00084-0B (×7)` [482.6, 14.0, 666.1] [built]
- `Rack_Cabinet_18U` (18U 19" Server Rack Cabinet (+ EIA-310-D Rails)) → `EIA-310-D-18U / MCP-290-00063-0N` [600.0, 950.0, 1000.0] [built]
- `Rack_Cabling` (Structured 7-Layer Rack Cabling (True 2N Power/PE, SAS4, 25G/100G DAC, OOB/IPMI, Front Patch)) → `7 Hideable Cable Layers: Power 2N+PE + 4× SAS4 + 6× 25G DAC + Variant Jumpers + OOB/Patch` [538.5, 869.1, 839.7] [built]
- `Rack_Cluster_Nodes` (Proxmox Cluster Peers pve2 (U9) & pve3 (U7)) → `AS-1115CS-TNR (×2)` [482.6, 616.0, 131.9] [built]
- `Rack_JBOD_2U_12Bay` (Supermicro CSE-826 2U 12-Bay 3.5" LFF SAS4 JBOD (U4–U5)) → `CSE-826 / 12× WD Ultrastar DC HC590 26TB + 2× PWS-920P-SQ` [482.6, 648.0, 88.0] [built]
- `Rack_OOB_Switch_1U` (1U 24-Port 1GbE Out-of-Band Management Switch (U14)) → `CSS326-24G-2S+RM (OOB Mgmt)` [482.6, 240.0, 43.5] [built]
- `Rack_PDU_A_0U` (0U Vertical Metered Rack PDU — Feed A (UPS, Rear Right +X)) → `PDU-0U-12C13-2C19-FEED-A` [56.0, 52.0, 760.0] [built]
- `Rack_PDU_B_0U` (0U Vertical Metered Rack PDU — Feed B (Utility/ATS, Rear Left -X)) → `PDU-0U-12C13-2C19-FEED-B` [56.0, 52.0, 760.0] [built]
- `Rack_Patch_Panel_1U` (1U 24-Port CAT6A + 6-Port OM4 Fiber Patch Panel (U15)) → `PP-24C6A-6OM4-1U` [482.6, 160.0, 43.5] [built]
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

## 4. Automated Tests (Colab)
- `test:colab_model_media_qa`: **PASS** — v1.3.0 Model & 4/4 Sister GLB QA PASS: Khronos glTF-Validator 0 err / 0 real warn / 0 tangent warn, 8.386MB<=10MB, 78,718 tris<=300k, 37/37 ALL-UASTC KTX2<=2048px, 267/267 textured TANGENT, 76/76 hierarchy nodes (25 canonical+10 NVMe+9 SN861+12 JBOD+10 HC590+7 Cables+JBOD_Top_Cover+Rack_Blanking_U17), 4/4 sister GLBs (CCR2216/FG-200G/PA-3410/CRS518) 0 err & U16-U18 aligned, 25/25 spec <=1.70mm, 0 overlaps, 4x PNG + 4x q90 WebP (0.646MB) + 2x H264 MP4
- `test:colab_playwright_e2e`: **PASS** — v1.3.0 Playwright 3/3 devices PASS (Desktop 1440x900 43.4FPS, iPhone 13 390x844@2x, Pixel 7 412x915@2x, commit 0c5c116 + live GitHub Pages HTTP 200): 0 console/page/HTTP errors, 0 overflow, 25/25 nodes, dpr 2x mobile, aniso 16x, audioMuted default, 3-way network variants (CCR2216+CRS518 / +FG-200G +149.9W / +PA-3410 +138.6W) + gear cover explode, 7 cable layers + blanking +2.8C recirculation, 9L WD SN861 & 10L WD HC590 teardown + JBOD_Top_Cover + HDD seek/park, all v1.2/v1.1 flows + 10 QA screenshots PASS
- `test:m2_geometry_qa`: **PASS** — 18/18 unique nodes built in Colab L4 OPTIX, 28,516 tris, max dev 1.7mm <= 2.0mm, 0 overlaps at Frame 60, blend 0.616 MB
- `test:m3_assets_qa`: **PASS** — Draco GLB 0.528MB (19/19 nodes, 0 transmission), 4x 1080p OPTIX PNGs, 360 turntable 1.136MB, 20s showcase 4.552MB

## 5. Recent Milestones / Commits
- `9f433f0` (2027-01-02): M18-pre (v2): initialize v2 branch for Ultra-PBR & Micro-Detail upgrade and enable CI on v2
- `46a84d5` (2026-12-31): v1.3.1: fix rack Z-fighting flicker, dual-FW guard, quick-stack bar (MikroTik/Forti/Palo + U15 patch + PVE/Alma+KVM), dynamic 3D slab & monochrome SVG icons
- `b852a0d` (2026-12-31): M17: v1.3.0 Colab Model + 4/4 Sister GLB + Playwright 3/3 QA PASS, 10 screenshots, README & project graph
- `0c5c116` (2026-12-31): M16: 3-way sister-gear network switcher, 7 hideable cable layers, 9/10L deep WD teardown, JBOD cover & v1.3.0 CI
- `9d9e93c` (2026-12-31): M16-pre: network variants controller, 2N router/NGFW/OOB power, blanking recirculation & 6/6 unit tests
- `0e88b77` (2026-12-31): M14-M15: deep 9/10-part WD drive teardown, U14-U18 sister-gear rack infra, 7 cable layers & A100 renders
- `3c52f13` (2026-12-31): M14-pre: add rack/drive audit and import 4 sister-project network GLBs (CCR2216, CRS518, FG-200G, PA-3410)
- `fd85013` (2026-12-30): M13: v1.2.0 Colab Model & Playwright 3/3 QA PASS, QA screenshots, README & project graph
- `2810ca8` (2026-12-30): M12: Dual-Stack Proxmox/AlmaLinux Cockpit UI, WD SN861/HC590 Drive Anatomy, 2N Power/UPS/Storage lab & Crisp 2x WebGL
- `fbf764a` (2026-12-30): M11: 2N power/UPS Peukert/NUT, ZFS/Ceph/JBOD storage, Q=m*cp*dT + JL1 lid physics, WebAudio & unit tests
