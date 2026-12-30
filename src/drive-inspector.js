// Western Digital Enterprise Drive Anatomy & Exploded Cutaway Controller
// Reference Drives:
// 1. Bay 0 (AS-1115CS-TNR): WD Ultrastar DC SN861 (16 TB, 2.5" U.3 PCIe Gen5 x4, SFF-8201: 69.85 x 100.45 x 15.00 mm)
// 2. Slot 0 (2U JBOD U4-U5): WD Ultrastar DC HC590 (26 TB, 3.5" HelioSeal SAS/SATA 7200 RPM, SFF-8301: 101.6 x 147.0 x 26.1 mm)

import * as THREE from "three";

export const WD_DRIVE_PROFILES = {
  sn861: {
    id: "sn861",
    rootNodeName: "SM_NVMe_Bay_0",
    requiresServerSlideOut: true,
    slideOutMeters: 0.175,
    cameraOffset: new THREE.Vector3(-0.145, 0.115, 0.195),
    titleCs: "WD Ultrastar DC SN861 — 16 TB U.3 PCIe Gen5 ×4 NVMe",
    titleEn: "WD Ultrastar DC SN861 — 16 TB U.3 PCIe Gen5 ×4 NVMe",
    normSpec: "SFF-8201 / SFF-TA-1001 • 69,85 × 100,45 × 15,00 mm • WUS5EA1A1ESP7E3",
    roleCs:
      "Klíčová role v ZFS/Ceph: Tantalové/polymerové PLP kondenzátory (Power-Loss Protection) udrží napájení řadiče a DRAM po dobu ~18 ms při náhlém výpadku proudu a bezpečně zapíší rozpracované transakce do NAND. Díky tomu může disk sloužit jako ultra-rychlý ZFS SLOG (ZIL) a Ceph RocksDB/WAL pro synchronní zápisy (O_DSYNC) s latencí < 25 µs bez rizika poškození filesystému.",
    roleEn:
      "Critical ZFS/Ceph Role: Tantalum/polymer PLP (Power-Loss Protection) capacitors sustain controller & DRAM power for ~18 ms during abrupt power loss to flush in-flight write buffers to NAND. This unlocks < 25 µs O_DSYNC commits for ZFS SLOG (ZIL), Special Metadata VDEVs, and Ceph BlueStore WAL/DB without corruption.",
    layers: [
      {
        nodeName: "WD_SN861_TopCover_TIM",
        worldDelta: [0.0, 0.052, 0.004],
        titleCs: "1. Žebrovaný CNC hliníkový kryt & TIM polštářky",
        titleEn: "1. Finned CNC Aluminum Heatsink Cover & TIM Pads",
        descCs:
          "Horní eloxovaný kryt (výška profilu SFF-8201 = 15,00 mm) s podélnými mikrožebry pro přenos ~20 W tepla z PCIe Gen5 řadiče a NAND čipů přes růžové/modré teplovodivé polštářky (TIM 6 W/m·K) přímo do proudu vzduchu 6× FAN-0163L4.",
        descEn:
          "Top anodized aluminum heatsink lid (15.00 mm SFF-8201 envelope) with longitudinal micro-fins conducting ~20 W of heat from the Gen5 ASIC and NAND packages via high-conductivity TIM pads directly into the 6× FAN-0163L4 airflow.",
      },
      {
        nodeName: "WD_SN861_PCB_PLP",
        worldDelta: [0.0, 0.022, 0.014],
        titleCs: "2. Interní PCB: Gen5 ×4 řadič, DRAM, BiCS 3D TLC NAND & PLP kondenzátory",
        titleEn: "2. Internal PCB: Gen5 ×4 ASIC, DRAM, BiCS 3D TLC NAND & PLP Capacitors",
        descCs:
          "Vícevrstvá deska s konektorem SFF-8639 (U.3 tri-mode), enterprise PCIe 5.0 ×4 NVMe 2.0 řadičem (13,7 GB/s čtení, 3,3M IOPS), ECC LPDDR4 cache, maticí BiCS 3D TLC NAND (16 TB, 1–3 DWPD) a baterií žlutých/černých PLP kondenzátorů garantujících atomický flush při výpadku napájení.",
        descEn:
          "High-density PCB featuring the SFF-8639 (U.3) connector, PCIe 5.0 ×4 NVMe 2.0 controller (13.7 GB/s read, 3.3M IOPS), ECC LPDDR4 DRAM buffer, BiCS 3D TLC NAND array (16 TB), and yellow/black PLP hold-up capacitors guaranteeing atomic power-fail flush.",
      },
      {
        nodeName: "WD_SN861_BaseTray",
        worldDelta: [0.0, -0.008, 0.008],
        titleCs: "3. Frézovaná spodní vana SFF-8201 & štítek WD Ultrastar",
        titleEn: "3. Precision-Milled SFF-8201 Base Housing & Ultrastar Label",
        descCs:
          "Spodní tlakově litá a CNC frézovaná hliníková vana (69,85 × 100,45 mm) odvádějící teplo ze spodních NAND čipů, opatřená výrobním štítkem Western Digital Ultrastar DC SN861 s WWN/EUI-64 identifikátorem.",
        descEn:
          "Die-cast CNC-machined 69.85 × 100.45 mm aluminum base tray cooling bottom-side NAND packages and carrying the Western Digital Ultrastar DC SN861 enterprise identification decal.",
      },
      {
        nodeName: "WD_SN861_Caddy",
        worldDelta: [0.0, -0.036, 0.022],
        titleCs: "4. Beznástrojový 2.5\" Hot-Swap rámeček Supermicro",
        titleEn: "4. Supermicro 2.5\" Tool-less Hot-Swap Drive Carrier",
        descCs:
          " Originální 2.5\" hot-swap caddy CSE-LB16TS s vínově červenou aretační západkou, nerezovými EMI zemnicími pružinami a dvojicí optických světlovodů přenášejících svit modré NVMe Activity LED a zelené/červené Status LED z backplanu BPN-NVME5-LB16A-S10.",
        descEn:
          "Authentic Supermicro 2.5\" tool-less carrier with maroon release latch, stainless EMI grounding springs, and dual optical light-pipes relaying NVMe activity and fault/status LEDs from the BPN-NVME5-LB16A-S10 backplane.",
      },
    ],
  },
  hc590: {
    id: "hc590",
    rootNodeName: "JBOD_LFF_Slot_0",
    requiresServerSlideOut: false,
    slideOutMeters: 0.215,
    cameraOffset: new THREE.Vector3(-0.185, 0.145, 0.245),
    titleCs: "WD Ultrastar DC HC590 — 26 TB 3.5\" HelioSeal SAS 7 200 RPM",
    titleEn: "WD Ultrastar DC HC590 — 26 TB 3.5\" HelioSeal SAS 7,200 RPM",
    normSpec: "SFF-8301 • 101,6 × 147,0 × 26,1 mm • 11 Ploten • WUH722626AL5204",
    roleCs:
      "Klíčová role v 2U JBOD (U4–U5): Hermetická atmosféra hélia (HelioSeal — 1/7 hustoty vzduchu) dramaticky snižuje aerodynamické turbulence a tření při 7 200 RPM. To umožňuje osadit 11 ultratenkých magnetických ploten (26 TB na slot = 312 TB raw ve 2U!) se spotřebou jen 5,6 W v klidu. V kombinaci s NVMe SN861 jako ZFS Special VDEV tvoří ideální hybridní archivní/backup pool.",
    roleEn:
      "Critical 2U JBOD Role (U4–U5): Hermetic helium atmosphere (HelioSeal — 1/7th air density) slashes aerodynamic drag and flutter at 7,200 RPM, packing 11 ultra-thin platters (26 TB/slot = 312 TB raw in 2U!) at just 5.6 W idle. Paired with SN861 NVMe ZFS Special VDEVs, it delivers massive low-watt/TB hybrid capacity.",
    layers: [
      {
        nodeName: "WD_HC590_HelioCover",
        worldDelta: [0.0, 0.068, 0.0],
        titleCs: "1. Laserem svařené hermetické víko HelioSeal",
        titleEn: "1. Laser-Welded Hermetic HelioSeal Top Cover",
        descCs:
          "Hermeticky uzavřené horní hliníkové víko (udržující náplň hélia po celou 5letou MTBF životnost 2,5M hodin) s tlumicí vrstvou vibrací (RVS) a štítkem WD Ultrastar DC HC590 26TB.",
        descEn:
          "Laser-welded hermetic aluminum cover sealing helium gas for a 2.5M-hour MTBF lifespan, integrated with acoustic/rotational vibration damping and the WD Ultrastar DC HC590 26TB label.",
      },
      {
        nodeName: "WD_HC590_HSA_VCM",
        worldDelta: [-0.014, 0.036, 0.008],
        titleCs: "2. HSA vystavovací mechanika, Voice Coil Motor (VCM) & parkovací rampa",
        titleEn: "2. Head Stack Assembly (HSA), Voice Coil Motor (VCM) & Parking Ramp",
        descCs:
          "Poniklovaný neodymový magnetický obvod VCM a třístupňové (Triple-Stage Microactuator) otočné raménko s 22 čtecími/zapisovacími hlavičkami ePMR/OptiNAND a oranžovou polymerovou rampou pro bezkontaktní parkování hlaviček mimo povrch ploten.",
        descEn:
          "Nickel-plated neodymium Voice Coil Motor (VCM) yoke driving a triple-stage microactuator arm comb with 22 ePMR/OptiNAND read/write heads and an orange load/unload parking ramp at the platter rim.",
      },
      {
        nodeName: "WD_HC590_Platters_11x",
        worldDelta: [0.0, 0.014, 0.0],
        titleCs: "3. Svazek 11 zrcadlových 95mm ploten & FDB motor (7 200 RPM)",
        titleEn: "3. 11-Platter Mirror Magnetic Stack & 7,200 RPM FDB Spindle",
        descCs:
          "Jedenáct zrcadlově leštěných hliníkovo-hořčíkových magnetických ploten na bezkartáčovém motoru s kapalinovými ložisky (Fluid Dynamic Bearing) uchyceném nahoře i dole proti kmitání v 12diskovém 2U šasi.",
        descEn:
          "Eleven mirror-polished 95 mm magnetic platters mounted on a dual-tied Fluid Dynamic Bearing (FDB) spindle motor spinning at 7,200 RPM with rotational vibration safeguard (RVS).",
      },
      {
        nodeName: "WD_HC590_Caddy_PCB",
        worldDelta: [0.0, -0.028, 0.012],
        titleCs: "4. 3.5\" Supermicro LFF Caddy, odlitek šasi & řídicí SAS/OptiNAND PCB",
        titleEn: "4. 3.5\" Supermicro LFF Carrier, Cast Deck & SAS/OptiNAND Controller PCB",
        descCs:
          "3.5\" hot-swap rámeček Supermicro (SFF-8301: 101,6 × 147,0 × 26,1 mm) nesoucí tlakový odlitek těla disku a spodní řídicí PCB s dual-port SAS 12Gb/s konektorem SFF-8482, motor driverem, 512 MB DRAM a OptiNAND iNAND UFS mezipamětí metadat.",
        descEn:
          "Supermicro 3.5\" LFF hot-swap carrier (SFF-8301: 101.6 × 147.0 × 26.1 mm) cradling the cast alloy deck and bottom PCB with dual-port SAS 12Gb/s SFF-8482 connector, spindle driver, 512 MB DRAM, and OptiNAND flash metadata cache.",
      },
    ],
  },
};

export function createDriveInspector({ sceneCtrl, modelCtrl, callbacks = {} }) {
  const state = {
    open: false,
    activeDriveId: "sn861", // "sn861" | "hc590"
    explodePct: 0,          // 0..100
    targetExplodePct: 0,
    selectedLayerIdx: 0,
    spinPlatters: true,
  };

  const nodeCache = new Map();
  const tmpQuat = new THREE.Quaternion();
  const tmpVec = new THREE.Vector3();
  const tmpBox = new THREE.Box3();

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
    const platters = nodeCache.get("WD_HC590_Platters_11x");
    if (platters && otherId === "hc590") {
      platters.obj.quaternion.copy(platters.restQuat);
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

    // Apply slide-out immediately so camera target lands on the extracted inspection position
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
    if (!state.open) {
      state.open = true;
    }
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

  function update(dt) {
    if (!state.open) return false;
    let activeAnim = false;

    const diff = state.targetExplodePct - state.explodePct;
    if (Math.abs(diff) > 0.15) {
      state.explodePct += diff * Math.min(1, dt * 8.5);
      activeAnim = true;
    } else {
      state.explodePct = state.targetExplodePct;
    }

    applyTransforms(state.activeDriveId, 1.0, state.explodePct / 100);

    // Subtle realistic 7,200 RPM spindle spin on WD HC590 11-platter stack when inspecting HC590!
    if (state.activeDriveId === "hc590" && state.spinPlatters && state.explodePct > 8) {
      const platters = nodeCache.get("WD_HC590_Platters_11x");
      if (platters) {
        // Rotate around local spindle axis (Z in Blender -> Y in glTF, or local Z depending on export)
        platters.obj.rotateY(dt * 18.0);
        activeAnim = true;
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
    focusCameraOnActiveDrive,
    update,
    getSnapshot,
    getNodeEntry: (name) => nodeCache.get(name),
  };
}
