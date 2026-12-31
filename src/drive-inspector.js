// Western Digital Enterprise Deep Drive Teardown & Mechanical Animation Controller (v1.3.0)
// Reference Drives:
// 1. Bay 0 (AS-1115CS-TNR): WD Ultrastar DC SN861 (16 TB, 2.5" U.3 PCIe Gen5 x4, 9 real GLB layers)
// 2. Slot 0 (2U JBOD U4-U5): WD Ultrastar DC HC590 (26 TB, 3.5" HelioSeal SAS 7200 RPM, 10 real GLB layers + Seek/Park HSA)

import * as THREE from "three";

export const WD_DRIVE_PROFILES = {
  sn861: {
    id: "sn861",
    rootNodeName: "SM_NVMe_Bay_0",
    requiresServerSlideOut: true,
    slideOutMeters: 0.195,
    cameraOffset: new THREE.Vector3(-0.165, 0.145, 0.235),
    titleCs: "WD Ultrastar DC SN861 — 16 TB U.3 PCIe Gen5 ×4 NVMe (9 vrstev)",
    titleEn: "WD Ultrastar DC SN861 — 16 TB U.3 PCIe Gen5 ×4 NVMe (9 Layers)",
    normSpec: "SFF-8201 / SFF-TA-1001 • 69,85 × 100,45 × 15,00 mm • WUS5EA1A1ESP7E3",
    roleCs:
      "Klíčová role v ZFS/Ceph: Banka 8× PLP (Power-Loss Protection) kondenzátorů udrží napájení Gen5 řadiče a DRAM po dobu ~18 ms při výpadku proudu a atomicky zapíše rozpracované transakce do BiCS 3D TLC NAND. Umožňuje bezpečné synchronní zápisy (O_DSYNC < 25 µs) pro ZFS SLOG (ZIL), Special Metadata VDEV a Ceph WAL/DB.",
    roleEn:
      "Critical ZFS/Ceph Role: The 8× PLP (Power-Loss Protection) capacitor bank sustains the Gen5 ASIC & DRAM for ~18 ms on abrupt power loss to flush dirty buffers into BiCS 3D TLC NAND—unlocking safe < 25 µs O_DSYNC writes for ZFS SLOG (ZIL), Special Metadata VDEVs, and Ceph WAL/DB.",
    layers: [
      {
        nodeName: "WD_SN861_Screws_4x",
        worldDelta: [0.0, 0.118, 0.004],
        titleCs: "1. 4× M2 Torx T5 šroubky víka",
        titleEn: "1. 4× M2 Torx T5 Enclosure Screws",
        descCs:
          "Čtyři nerezové mikrošroubky M2 Torx T5 fixující horní žebrovaný CNC kryt ke spodní hliníkové vaně s přesným přítlakem pro teplovodivé polštářky TIM.",
        descEn:
          "Four stainless M2 Torx T5 fasteners clamping the finned aluminum top lid to the milled base tray for uniform TIM pad compression.",
      },
      {
        nodeName: "WD_SN861_TopCover",
        worldDelta: [0.0, 0.094, 0.005],
        titleCs: "2. Žebrovaný CNC hliníkový kryt / chladič (SFF-8201)",
        titleEn: "2. Finned CNC Aluminum Heatsink Lid (SFF-8201)",
        descCs:
          "Horní eloxovaný kryt 15mm profilu SFF-8201 s podélným mikrožebrováním odvádějícím až 20,5 W tepla z PCIe 5.0 ×4 řadiče přímo do průvanu ventilátorů FAN-0163L4.",
        descEn:
          "Anodized 15.00 mm SFF-8201 top cover with longitudinal micro-fins dissipating up to 20.5 W from the PCIe 5.0 ×4 ASIC directly into the FAN-0163L4 airstream.",
      },
      {
        nodeName: "WD_SN861_TIM_Pads",
        worldDelta: [0.0, 0.072, 0.008],
        titleCs: "3. Silikonové teplovodivé podložky TIM (6 W/m·K)",
        titleEn: "3. Silicone Thermal Interface Pads (TIM 6 W/m·K)",
        descCs:
          "Měkké růžové a modré teplovodivé podložky (TIM) vyrovnávající výškové tolerance mezi rozvaděčem řadiče, DRAM a NAND pouzdry vůči hornímu žebrovanému krytu.",
        descEn:
          "Compliant pink and blue thermal interface pads bridging height tolerances between the controller IHS, DRAM, NAND packages, and the finned aluminum cover.",
      },
      {
        nodeName: "WD_SN861_Controller_IHS",
        worldDelta: [0.0, 0.052, 0.012],
        titleCs: "4. Niklovaný rozvaděč tepla řadiče (IHS)",
        titleEn: "4. Nickel-Plated Controller Heat Spreader (IHS)",
        descCs:
          "Poniklovaný měděný Integrated Heat Spreader rozvádějící špičkovou hustotu tepelného toku z křemíkového jádra řadiče PCIe Gen5 ×4 NVMe 2.0 — po zvednutí odhaluje samotný duhový křemíkový čip!",
        descEn:
          "Nickel-plated copper Integrated Heat Spreader distributing peak heat flux from the PCIe Gen5 ×4 NVMe 2.0 ASIC—lifting it reveals the iridescent silicon die underneath!",
      },
      {
        nodeName: "WD_SN861_NAND_Cutaway",
        worldDelta: [-0.014, 0.036, 0.018],
        titleCs: "5. Řez 16vrstvého 3D BiCS TLC NAND pouzdra (Wire-Bonds)",
        titleEn: "5. 16-Die Stacked 3D BiCS TLC NAND Cutaway (Wire-Bonds)",
        descCs:
          "Otevřený řez enterprise BiCS 3D TLC NAND pouzdra odhalující 16 stupňovitě vrstvených křemíkových plátků propojených jemnými zlatými bondovacími drátky (gold wire-bonds) k substrátu.",
        descEn:
          "Open cutaway of an enterprise BiCS 3D TLC NAND package revealing 16 stepped silicon dies bonded via fine gold wire-bonds to the BGA substrate.",
      },
      {
        nodeName: "WD_SN861_PLP_Bank",
        worldDelta: [0.016, 0.022, 0.020],
        titleCs: "6. Banka 8× PLP kondenzátorů + měděná sběrnice",
        titleEn: "6. 8× Power-Loss Protection (PLP) Capacitor Bank & Busbar",
        descCs:
          "Osm tantalových/polymerových holdup kondenzátorů na měděné sběrnici garantujících ~18 ms nouzového napájení pro bezpečný flush zápisové DRAM cache do NAND při výpadku 12V napájení.",
        descEn:
          "Eight tantalum/polymer hold-up capacitors on a copper busbar delivering ~18 ms emergency power to flush dirty DRAM write buffers safely to NAND during sudden power loss.",
      },
      {
        nodeName: "WD_SN861_PCB_Core",
        worldDelta: [0.0, 0.004, 0.014],
        titleCs: "7. 8vrstvá PCB: Gen5 ×4 řadič, ECC DRAM & SFF-8639 U.3",
        titleEn: "7. 8-Layer PCB: Gen5 ×4 ASIC Die, ECC DRAM & SFF-8639 U.3",
        descCs:
          "Hlavní deska plošných spojů s odkrytým duhovým křemíkovým jádrem řadiče (13,7 GB/s čtení, 3,3M IOPS), ECC LPDDR4 bufferem, PMIC napájením a tri-mode U.3 konektorem SFF-8639.",
        descEn:
          "Main 8-layer PCB with exposed iridescent Gen5 ×4 controller die (13.7 GB/s read, 3.3M IOPS), ECC LPDDR4 DRAM buffer, PMIC rails, and SFF-8639 tri-mode U.3 connector.",
      },
      {
        nodeName: "WD_SN861_BaseTray",
        worldDelta: [0.0, -0.022, 0.010],
        titleCs: "8. Frézovaná spodní vana SFF-8201 & štítek WD Ultrastar",
        titleEn: "8. Milled SFF-8201 Base Tray & WD Ultrastar Label",
        descCs:
          "Tlakově litá a CNC frézovaná spodní hliníková vana (69,85 × 100,45 mm) odvádějící teplo ze spodních NAND čipů s výrobním štítkem WD Ultrastar DC SN861 16 TB.",
        descEn:
          "CNC-machined 69.85 × 100.45 mm aluminum base tray conducting heat from bottom NAND dies and carrying the WD Ultrastar DC SN861 16 TB enterprise label.",
      },
      {
        nodeName: "WD_SN861_Caddy",
        worldDelta: [0.0, -0.052, 0.024],
        titleCs: "9. Supermicro 2.5\" tool-less Hot-Swap rámeček & světlovod",
        titleEn: "9. Supermicro 2.5\" Tool-less Hot-Swap Carrier & Light-Pipe",
        descCs:
          "Originální 2.5\" hot-swap caddy CSE-LB16TS s vínovou aretační páčkou, nerezovými EMI pružinami a optickými světlovody přenášejícími modrou NVMe Activity a červenou Fault LED z backplanu.",
        descEn:
          "Authentic Supermicro 2.5\" tool-less carrier with maroon release latch, stainless EMI grounding springs, and dual optical light-pipes relaying backplane activity & fault LEDs.",
      },
    ],
  },

  hc590: {
    id: "hc590",
    rootNodeName: "JBOD_LFF_Slot_0",
    requiresServerSlideOut: false,
    slideOutMeters: 0.235,
    cameraOffset: new THREE.Vector3(-0.215, 0.175, 0.295),
    titleCs: "WD Ultrastar DC HC590 — 26 TB 3.5\" HelioSeal SAS (10 vrstev)",
    titleEn: "WD Ultrastar DC HC590 — 26 TB 3.5\" HelioSeal SAS (10 Layers)",
    normSpec: "SFF-8301 • 101,6 × 147,0 × 26,1 mm • 11 Ploten • 7 200 RPM • WUH722626AL5204",
    roleCs:
      "Klíčová role v 2U JBOD (U4–U5): Hermetická atmosféra hélia (1/7 hustoty vzduchu) minimalizuje odpor a vibrace 11 zrcadlových ploten při 7 200 RPM (26 TB na slot = 312 TB raw ve 2U při spotřebě jen 5,6 W v klidu). Pomocí tlačítka Seek/Park níže sledujte živý pohyb raménka HSA nad plotnami nebo zaparkování na oranžovou rampu!",
    roleEn:
      "Critical 2U JBOD Role (U4–U5): Hermetic helium (1/7th air density) slashes drag and platter flutter across 11 mirror platters at 7,200 RPM (26 TB/slot = 312 TB raw in 2U at just 5.6 W idle). Use the Seek/Park toggle below to watch the HSA actuator seek across tracks or park onto the orange ramp!",
    layers: [
      {
        nodeName: "WD_HC590_HelioCover",
        worldDelta: [0.0, 0.132, 0.0],
        titleCs: "1. Laserem svařené hermetické víko HelioSeal",
        titleEn: "1. Laser-Welded Hermetic HelioSeal Top Cover",
        descCs:
          "Hermeticky svařené hliníkové víko udržující heliovou náplň po celou životnost (MTBF 2,5M h) s tlumicími prvky proudění a identifikačním štítkem WD Ultrastar DC HC590 26 TB.",
        descEn:
          "Laser-welded hermetic aluminum cover retaining helium for a 2.5M-hour MTBF lifespan with internal helium-flow dampers and the WD Ultrastar DC HC590 26 TB label.",
      },
      {
        nodeName: "WD_HC590_VCM_TopMagnet",
        worldDelta: [-0.012, 0.106, 0.008],
        titleCs: "2. Horní neodymový magnet Voice Coil Motoru (VCM)",
        titleEn: "2. Upper Neodymium Voice Coil Motor (VCM) Magnet Yoke",
        descCs:
          "Poniklovaný neodymový magnetický obvod horní poloviny VCM — po jeho nadzvednutí je plně odhalena měděná elektromagnetická cívka raménka HSA!",
        descEn:
          "Nickel-plated neodymium upper VCM magnet yoke—lifting it directly exposes the flat copper Voice Coil Motor windings on the actuator arm!",
      },
      {
        nodeName: "WD_HC590_Spindle_Clamp",
        worldDelta: [0.0, 0.086, 0.0],
        titleCs: "3. Přítlačný kroužek vřetene (6× Torx šrouby)",
        titleEn: "3. Spindle Hub Platter Clamp (6× Torx Screws)",
        descCs:
          "Dynamicky vyvážený nerezový přítlačný kroužek se 6 šrouby Torx rovnoměrně stahující celý svazek 11 magnetických ploten k náboji motoru FDB (rotuje synchronně při 7 200 RPM).",
        descEn:
          "Dynamically balanced stainless platter clamp with 6 Torx screws evenly securing the 11-platter stack to the FDB spindle hub (spins synchronously at 7,200 RPM).",
      },
      {
        nodeName: "WD_HC590_TopPlatter_Single",
        worldDelta: [0.0, 0.064, 0.0],
        titleCs: "4. Samostatná horní zrcadlová magnetická plotna ePMR",
        titleEn: "4. Individual Top Mirror Magnetic Platter (ePMR)",
        descCs:
          "Ultratenká zrcadlově leštěná 95mm plotna s kolmým magnetickým záznamem ePMR (Energy-Assisted Perpendicular Magnetic Recording), schopná nést ~2,36 TB na obou površích.",
        descEn:
          "Ultra-thin mirror-polished 95 mm ePMR (Energy-Assisted Perpendicular Magnetic Recording) platter storing ~2.36 TB across its top and bottom magnetic surfaces.",
      },
      {
        nodeName: "WD_HC590_PlatterStack_10x",
        worldDelta: [0.0, 0.036, 0.0],
        titleCs: "5. Svazek 10 magnetických ploten & FDB náboj (7 200 RPM)",
        titleEn: "5. 10-Platter Mirror Stack & 7,200 RPM FDB Spindle",
        descCs:
          "Deset těsně vrstvených magnetických ploten s distančními kroužky na motoru s kapalinovými ložisky (Fluid Dynamic Bearing), rotujících synchronně v héliu.",
        descEn:
          "Ten densely stacked magnetic platters with precision spacer rings spinning smoothly on a Fluid Dynamic Bearing (FDB) spindle inside helium.",
      },
      {
        nodeName: "WD_HC590_HSA_Actuator",
        worldDelta: [-0.018, 0.022, 0.012],
        titleCs: "6. Otočné raménko HSA, cívka VCM & 22 hlaviček ePMR",
        titleEn: "6. Head Stack Assembly (HSA), VCM Coil & 22 ePMR Heads",
        descCs:
          "Třístupňový (Triple-Stage Microactuator) hřeben HSA s měděnou cívkou VCM a 22 hlavičkami. V režimu Seek živě kmitá přes stopy ploten, v režimu Park zajíždí na oranžovou rampu!",
        descEn:
          "Triple-stage microactuator HSA comb with copper VCM coil and 22 read/write heads. Actively seeks across platter tracks in Seek mode or unloads safely in Park mode!",
      },
      {
        nodeName: "WD_HC590_ParkingRamp",
        worldDelta: [0.022, 0.016, 0.010],
        titleCs: "7. Oranžová parkovací rampa (Load/Unload Ramp)",
        titleEn: "7. Orange Load/Unload Parking Ramp",
        descCs:
          "Nízkotřecí polymerová rampa u vnějšího okraje ploten bezpečně zvedající všech 22 hlaviček mimo magnetický povrch při vypnutí, nečinnosti nebo detekci nárazu (RVS).",
        descEn:
          "Low-friction polymer ramp at the platter rim safely lifting all 22 heads completely off the magnetic media during idle, power-off, or shock events.",
      },
      {
        nodeName: "WD_HC590_HDA_BaseDeck",
        worldDelta: [0.0, -0.008, 0.004],
        titleCs: "8. Litá základna HDA, 12pólový FDB stator & vysoušedlo",
        titleEn: "8. Cast Alloy HDA Base Deck, 12-Pole FDB Stator & Desiccant",
        descCs:
          "Přesný tlakový odlitek těla HDA s odhaleným 12pólovým měděným vinutím statoru vřetenového motoru, spodním VCM magnetem, bílou kapslí vysoušedla a recirkulačním filtrem.",
        descEn:
          "Die-cast alloy HDA deck revealing the 12-pole copper FDB spindle motor stator windings, lower VCM yoke, white desiccant breath capsule, and recirculation filter.",
      },
      {
        nodeName: "WD_HC590_Bottom_PCB",
        worldDelta: [0.0, -0.036, 0.010],
        titleCs: "9. Spodní řídicí PCB: OptiNAND UFS, 512 MB DRAM & 20pin HDA",
        titleEn: "9. Bottom Controller PCB: OptiNAND UFS, 512 MB DRAM & 20-Pin HDA",
        descCs:
          "Řídicí deska s dual-port SAS 12Gb/s SFF-8482 rozhraním, 512 MB DRAM, integrovanou OptiNAND iNAND UFS flash pamětí pro metadata, akustickou pěnou a 20pin pozlacenými kontakty HDA.",
        descEn:
          "Controller PCB featuring dual-port SAS 12Gb/s SFF-8482, 512 MB DRAM, embedded OptiNAND iNAND UFS metadata flash, acoustic foam pad, and 20-pin gold HDA contacts.",
      },
      {
        nodeName: "WD_HC590_Caddy",
        worldDelta: [0.0, -0.068, 0.018],
        titleCs: "10. Supermicro 3.5\" LFF Hot-Swap rámeček (CSE-826)",
        titleEn: "10. Supermicro 3.5\" LFF Hot-Swap Carrier (CSE-826)",
        descCs:
          "Robustní 3.5\" LFF hot-swap rámeček pro 2U diskovou polici Supermicro CSE-826 (SFF-8301: 101,6 × 147,0 × 26,1 mm) s výklopným madlem a světlovodem stavových LED.",
        descEn:
          "Heavy-duty 3.5\" LFF hot-swap carrier for the 2U Supermicro CSE-826 JBOD (SFF-8301: 101.6 × 147.0 × 26.1 mm) with front release handle and LED light-pipes.",
      },
    ],
  },
};

export function createDriveInspector({ sceneCtrl, modelCtrl, callbacks = {} }) {
  const state = {
    open: false,
    activeDriveId: "sn861", // "sn861" | "hc590"
    explodePct: 0, // 0..100
    targetExplodePct: 0,
    selectedLayerIdx: 0,
    spinPlatters: true,
    hddSeekMode: "seek", // "seek" | "park"
    seekAngleRad: 0.14,
  };

  const nodeCache = new Map();
  const tmpQuat = new THREE.Quaternion();
  const tmpVec = new THREE.Vector3();
  const tmpBox = new THREE.Box3();
  const rotAxisY = new THREE.Vector3(0, 1, 0);
  const deltaQuat = new THREE.Quaternion();

  let seekClock = 0;

  function bindSceneNodes(rootModel) {
    nodeCache.clear();
    if (!rootModel) return;
    rootModel.traverse((obj) => {
      if (!obj.name) return;
      if (
        obj.name.startsWith("SM_NVMe_Bay_") ||
        obj.name.startsWith("JBOD_LFF_Slot_") ||
        obj.name.startsWith("WD_SN861_") ||
        obj.name.startsWith("WD_HC590_")
      ) {
        nodeCache.set(obj.name, {
          obj,
          restPos: obj.position.clone(),
          restQuat: obj.quaternion.clone(),
        });
      }
    });
  }

  function worldDeltaToLocal(obj, wx, wy, wz) {
    tmpVec.set(wx, wy, wz);
    if (obj.parent) {
      obj.parent.getWorldQuaternion(tmpQuat);
      tmpQuat.invert();
      tmpVec.applyQuaternion(tmpQuat);
    }
    return tmpVec;
  }

  function applyTransforms(driveId, slide01, layer01) {
    const profile = WD_DRIVE_PROFILES[driveId];
    if (!profile) return;
    const rootEntry = nodeCache.get(profile.rootNodeName);
    if (rootEntry) {
      const localSlide = worldDeltaToLocal(rootEntry.obj, 0, 0, profile.slideOutMeters * slide01);
      rootEntry.obj.position.copy(rootEntry.restPos).add(localSlide);
    }
    profile.layers.forEach((layer) => {
      const entry = nodeCache.get(layer.nodeName);
      if (!entry) return;
      const [dx, dy, dz] = layer.worldDelta;
      const localOffset = worldDeltaToLocal(entry.obj, dx * layer01, dy * layer01, dz * layer01);
      entry.obj.position.copy(entry.restPos).add(localOffset);
    });
  }

  function resetInactiveDrive(otherId) {
    applyTransforms(otherId, 0, 0);
    if (otherId === "hc590") {
      [
        "WD_HC590_PlatterStack_10x",
        "WD_HC590_TopPlatter_Single",
        "WD_HC590_Spindle_Clamp",
        "WD_HC590_HSA_Actuator",
      ].forEach((n) => {
        const e = nodeCache.get(n);
        if (e) e.obj.quaternion.copy(e.restQuat);
      });
    }
  }

  function focusCameraOnActiveDrive() {
    const profile = WD_DRIVE_PROFILES[state.activeDriveId];
    const rootEntry = nodeCache.get(profile.rootNodeName);
    if (!rootEntry || !sceneCtrl) return;

    rootEntry.obj.updateWorldMatrix(true, true);
    tmpBox.setFromObject(rootEntry.obj);
    if (tmpBox.isEmpty()) return;

    const center = new THREE.Vector3();
    tmpBox.getCenter(center);
    const camPos = center.clone().add(profile.cameraOffset);
    sceneCtrl.flyCameraTo(camPos, center);
  }

  function openInspector(driveId = "sn861", initialExplode = 85) {
    if (!WD_DRIVE_PROFILES[driveId]) driveId = "sn861";
    const otherId = driveId === "sn861" ? "hc590" : "sn861";
    resetInactiveDrive(otherId);

    state.open = true;
    state.activeDriveId = driveId;
    state.selectedLayerIdx = 0;
    state.targetExplodePct = Math.max(0, Math.min(100, initialExplode));

    const profile = WD_DRIVE_PROFILES[driveId];
    if (profile.requiresServerSlideOut && callbacks.ensureServerSlidOut) {
      callbacks.ensureServerSlidOut();
    }

    applyTransforms(driveId, 1.0, state.targetExplodePct / 100);
    state.explodePct = state.targetExplodePct;

    setTimeout(() => {
      focusCameraOnActiveDrive();
      if (callbacks.requestRender) callbacks.requestRender();
    }, 60);

    if (callbacks.onStateChange) callbacks.onStateChange(state);
    if (callbacks.requestRender) callbacks.requestRender();
    return getSnapshot();
  }

  function closeInspector() {
    if (!state.open) return;
    state.open = false;
    state.targetExplodePct = 0;
    state.explodePct = 0;
    resetInactiveDrive("sn861");
    resetInactiveDrive("hc590");
    if (callbacks.onRestoreHotSwapPositions) callbacks.onRestoreHotSwapPositions();
    if (callbacks.onStateChange) callbacks.onStateChange(state);
    if (callbacks.requestRender) callbacks.requestRender();
  }

  function setExplodePct(pct) {
    state.targetExplodePct = Math.max(0, Math.min(100, Number(pct) || 0));
    if (!state.open) state.open = true;
    if (callbacks.onStateChange) callbacks.onStateChange(state);
    if (callbacks.requestRender) callbacks.requestRender();
  }

  function selectLayer(idx) {
    const profile = WD_DRIVE_PROFILES[state.activeDriveId];
    if (!profile) return;
    state.selectedLayerIdx = Math.max(0, Math.min(profile.layers.length - 1, Number(idx) || 0));
    const layer = profile.layers[state.selectedLayerIdx];
    const entry = nodeCache.get(layer.nodeName);
    if (entry && modelCtrl && modelCtrl.flashObjectHighlight) {
      modelCtrl.flashObjectHighlight(entry.obj);
    }
    if (callbacks.onStateChange) callbacks.onStateChange(state);
    if (callbacks.requestRender) callbacks.requestRender();
  }

  function setHddSeekMode(mode) {
    state.hddSeekMode = mode === "park" ? "park" : "seek";
    if (callbacks.onStateChange) callbacks.onStateChange(state);
    if (callbacks.requestRender) callbacks.requestRender();
    return state.hddSeekMode;
  }

  function update(dt, opts = {}) {
    if (!state.open) return false;
    const { ioActivity01 = 0.35, jbodPowered = true, hc590Healthy = true } = opts;
    let activeAnim = false;

    const diff = state.targetExplodePct - state.explodePct;
    if (Math.abs(diff) > 0.15) {
      state.explodePct += diff * Math.min(1, dt * 8.5);
      activeAnim = true;
    } else {
      state.explodePct = state.targetExplodePct;
    }

    applyTransforms(state.activeDriveId, 1.0, state.explodePct / 100);

    // Live mechanical animation for WD HC590 11-platter stack & HSA Actuator (Seek vs Park-to-Ramp)
    if (state.activeDriveId === "hc590" && state.explodePct > 6) {
      const spinning = state.spinPlatters && jbodPowered && hc590Healthy;
      if (spinning) {
        const spinDelta = dt * 18.0; // smooth visual representation of 7,200 RPM
        ["WD_HC590_PlatterStack_10x", "WD_HC590_TopPlatter_Single", "WD_HC590_Spindle_Clamp"].forEach(
          (nodeName) => {
            const entry = nodeCache.get(nodeName);
            if (entry) entry.obj.rotateY(spinDelta);
          }
        );
        activeAnim = true;
      }

      const hsa = nodeCache.get("WD_HC590_HSA_Actuator");
      if (hsa) {
        const seeking = state.hddSeekMode === "seek" && spinning;
        let targetAngle;
        if (seeking) {
          const freq = 1.8 + Math.max(0, Math.min(1, ioActivity01)) * 4.5;
          seekClock += dt * freq;
          // Realistic random-access multi-harmonic track sweep over platter surface [0.04 .. 0.36 rad]
          const wave =
            0.5 +
            0.32 * Math.sin(seekClock * 2.1) +
            0.18 * Math.sin(seekClock * 5.3 + 1.1);
          targetAngle = 0.04 + Math.max(0, Math.min(1, wave)) * 0.32;
          activeAnim = true;
        } else {
          // Parked safely onto the orange WD_HC590_ParkingRamp outside platter rim
          targetAngle = -0.16;
        }

        const angleDiff = targetAngle - state.seekAngleRad;
        if (Math.abs(angleDiff) > 0.002) {
          state.seekAngleRad += angleDiff * Math.min(1, dt * 11.0);
          activeAnim = true;
        } else {
          state.seekAngleRad = targetAngle;
        }

        deltaQuat.setFromAxisAngle(rotAxisY, state.seekAngleRad);
        hsa.obj.quaternion.copy(hsa.restQuat).multiply(deltaQuat);
      }
    }

    return activeAnim;
  }

  function getSnapshot() {
    const profile = WD_DRIVE_PROFILES[state.activeDriveId];
    return {
      open: state.open,
      activeDriveId: state.activeDriveId,
      explodePct: Math.round(state.explodePct),
      selectedLayerIdx: state.selectedLayerIdx,
      hddSeekMode: state.hddSeekMode,
      sn861LayerCount: WD_DRIVE_PROFILES.sn861.layers.length,
      hc590LayerCount: WD_DRIVE_PROFILES.hc590.layers.length,
      hasNodesBound: nodeCache.has(profile.rootNodeName),
      boundLayerCount: profile.layers.filter((l) => nodeCache.has(l.nodeName)).length,
      profile,
    };
  }

  return {
    state,
    bindSceneNodes,
    openInspector,
    closeInspector,
    setExplodePct,
    selectLayer,
    setHddSeekMode,
    getHddSeekMode: () => state.hddSeekMode,
    focusCameraOnActiveDrive,
    update,
    getSnapshot,
    getNodeEntry: (name) => nodeCache.get(name),
  };
}
