# Supermicro AS-1115CS-TNR — 19" Rack & Proxmox VE Interactive 3D

Interaktivní 3D vizualizace 19" serverového racku s 1U serverem **Supermicro A+ CloudDC `AS-1115CS-TNR`** (základní deska **`H13SSW`**, šasi `CSE-LB16TS-R860AWP-A`) podle oficiální dokumentace (`MNL-2579.pdf`, `MNL-2564.pdf`) a virtualizační vrstvou **Proxmox VE (KVM + LXC + Live Migration)**.

- **Znalostní graf projektu:** [`docs/PROJECT_MAP.md`](./docs/PROJECT_MAP.md) & [`docs/project_graph.json`](./docs/project_graph.json)
- **3D generování & testy:** Google Colab (Blender 4.5 LTS na G4 GPU)
- **Živá aplikace (po Fázi 2):** `https://roshak15.github.io/supermicro-proxmox-rack-3d/`

## Stav milníků
- [x] **M0:** Založení repozitáře, Spanner-compatible grafu projektu (`docs/project_graph.json` + `docs/PROJECT_MAP.md`) a token-úsporného Colab orchestrátoru (`scripts/colab_task.py`)
- [x] **M1:** Stažení PDF `MNL-2579` + `MNL-2564` v Colabu, extrakce PNG výkresů a vygenerování `docs/spec.json`
- [ ] **M2:** Iterativní generování podsestav racku a `AS-1115CS-TNR` v Colabu ze `spec.json`
- [ ] **M3:** Export mobilního `.glb`, Cycles PNG renderů, `turntable_360.mp4` + výukového `proxmox_supermicro_showcase.mp4` + Colab model QA
- [ ] **M4:** Interaktivní Three.js WebGL aplikace, mobilní UI, schéma `H13SSW` a Proxmox VE simulátor
- [ ] **M5:** Playwright E2E testy v Colabu (Desktop, iPhone 13, Pixel 7) a publikace na GitHub Pages
