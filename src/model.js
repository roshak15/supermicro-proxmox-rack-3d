// GLB Model Loader (UASTC KTX2 + Meshopt), 23-Node Interactive Registry,
// Individual Hot-Swap Bays (SM_NVMe_Bay_0..9 & JBOD_LFF_Slot_0..11),
// Max Anisotropy Texture Filtering, Frame 1..60 AnimationMixer & 6-Material PBR LED Animator

import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { KTX2Loader } from "three/addons/loaders/KTX2Loader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { PARTS_DATA } from "../hardware_data.js";

const GLB_URL = "./assets/supermicro_rack_as1115cs.glb";
const BASIS_TRANSCODER_PATH = "https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/basis/";

// Frame 1..60 @ 24 fps; Frame 20 = full slide-out on MCP-290-00063-0N rails
const DEFAULT_ANIM_START = 1 / 24;
const DEFAULT_ANIM_END = 60 / 24;
export const SLIDE_OUT_PCT = ((20 - 1) / (60 - 1)) * 100; // 32.20339%
export const SLIDE_OUT_NORM = SLIDE_OUT_PCT / 100;

const LED_MAT_NAMES = [
  "SM_LED_Power_Green",
  "SM_LED_UID_Blue",
  "SM_LED_NVMe_Act",
  "SM_LED_PSU_OK",
  "SM_LED_NIC_Link",
  "SM_LED_Drive_Fault_Red",
];

const TEXTURE_SLOTS = ["map", "normalMap", "roughnessMap", "metalnessMap", "emissiveMap", "aoMap"];

function collectOwnMeshes(node, allPartIds) {
  const result = [];
  if (node.isMesh) result.push(node);
  node.children.forEach((child) => {
    if (allPartIds.has(child.name)) return;
    result.push(...collectOwnMeshes(child, allPartIds));
  });
  return result;
}

export function getWorldBox(obj) {
  const box = new THREE.Box3();
  if (!obj) return box;
  obj.updateWorldMatrix(true, true);
  box.setFromObject(obj);
  return box;
}

export function createModelController({ renderer, scene, requestRender }) {
  let rootModel = null;
  let pve1SlideRoot = null;
  let mixer = null;
  let animActions = [];
  let animStart = DEFAULT_ANIM_START;
  let animEnd = DEFAULT_ANIM_END;
  let appliedMaxAnisotropy = 1;

  const partNodes = new Map();
  const partMeshes = new Map();
  const partHidden = new Map();
  const loadedNodes = [];
  const partOriginalEmissive = new WeakMap();

  // Individual hot-swap bay nodes: SM_NVMe_Bay_0..9 and JBOD_LFF_Slot_0..11
  const nvmeBayNodes = new Map(); // index -> { obj, restPos, meshes }
  const jbodSlotNodes = new Map(); // index -> { obj, restPos, meshes }
  const tmpQuat = new THREE.Quaternion();
  const tmpVec = new THREE.Vector3();

  // Map<ledMaterialName, Array<THREE.Material>>
  const ledMaterials = new Map(LED_MAT_NAMES.map((n) => [n, []]));
  const ledMatSet = new WeakSet();

  const runtimeBounds = {
    rack: new THREE.Box3(),
    tor: new THREE.Box3(),
    cluster: new THREE.Box3(),
    jbod: new THREE.Box3(),
    ups: new THREE.Box3(),
    pduA: new THREE.Box3(),
    pduB: new THREE.Box3(),
    cabling: new THREE.Box3(),
    pve1Seated: new THREE.Box3(),
    pve1Slid: new THREE.Box3(),
    pve1Exploded: new THREE.Box3(),
    pve2Anchor: new THREE.Vector3(0, 0.477, 0.39),
    pve3Anchor: new THREE.Vector3(0, 0.388, 0.39),
  };

  PARTS_DATA.forEach((p) => partHidden.set(p.id, false));

  function applyMeshEmissive(mesh, hexColor, intensity) {
    const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    mats.forEach((m) => {
      if (!m || !("emissive" in m) || ledMatSet.has(m)) return;
      if (!partOriginalEmissive.has(m)) {
        partOriginalEmissive.set(m, {
          color: m.emissive.clone(),
          intensity: m.emissiveIntensity ?? 1,
        });
      }
      const orig = partOriginalEmissive.get(m);
      if (hexColor === null) {
        m.emissive.copy(orig.color);
        m.emissiveIntensity = orig.intensity;
      } else {
        m.emissive.setHex(hexColor);
        m.emissiveIntensity = intensity;
      }
    });
  }

  function flashObjectHighlight(targetObj, hexColor = 0x38bdf8) {
    if (!targetObj) return;
    const meshes = [];
    targetObj.traverse((o) => {
      if (o.isMesh) meshes.push(o);
    });
    meshes.forEach((m) => applyMeshEmissive(m, hexColor, 0.48));
    if (requestRender) requestRender();
    setTimeout(() => {
      meshes.forEach((m) => applyMeshEmissive(m, null, 0));
      if (requestRender) requestRender();
    }, 650);
  }

  function updateAllPartHighlights(selectedPartId, hoveredPartId, mode = "hardware") {
    PARTS_DATA.forEach((part) => {
      const meshes = partMeshes.get(part.id) || [];
      const isSelected = part.id === selectedPartId;
      const isHovered = !isSelected && part.id === hoveredPartId;
      meshes.forEach((m) => {
        if (m.userData.hotSwapFaultTint) {
          applyMeshEmissive(m, m.userData.hotSwapFaultTint, 0.28);
        } else if (isSelected) {
          applyMeshEmissive(m, mode === "proxmox" ? 0xf97316 : 0x38bdf8, 0.36);
        } else if (isHovered) {
          applyMeshEmissive(m, 0x38bdf8, 0.14);
        } else {
          applyMeshEmissive(m, null, 0);
        }
      });
    });
    if (requestRender) requestRender();
  }

  function applyExplodeNorm(value01) {
    const clamped = THREE.MathUtils.clamp(value01, 0, 1);
    if (mixer && animActions.length > 0) {
      const t = THREE.MathUtils.lerp(animStart, animEnd, clamped);
      for (const action of animActions) {
        const clipDuration = action.getClip().duration;
        action.enabled = true;
        action.paused = true;
        action.time = THREE.MathUtils.clamp(t, 0, Math.max(0, clipDuration - 1e-4));
      }
      mixer.update(0);
      if (rootModel) {
        rootModel.updateMatrixWorld(true);
      }
    }
    if (requestRender) requestRender();
    return clamped;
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

  /**
   * Visually slide out removed/ejected hot-swap bays (+42mm for 2.5" NVMe, +55mm for 3.5" JBOD)
   * and tint faulted/resilvering bays!
   */
  function syncDriveHotSwapVisuals(nvmeBays = [], jbodSlots = [], inspectorState = null) {
    const inspOpen = Boolean(inspectorState && inspectorState.open);
    const inspId = inspOpen ? inspectorState.activeDriveId : null;

    nvmeBays.forEach((b) => {
      const entry = nvmeBayNodes.get(b.index);
      if (!entry) return;
      if (!(inspOpen && inspId === "sn861" && b.index === 0)) {
        const slideZ = b.state === "removed" || b.state === "faulted" ? 0.042 : 0.0;
        const localOff = worldDeltaToLocal(entry.obj, 0, 0, slideZ);
        entry.obj.position.copy(entry.restPos).add(localOff);
      }
      const tint =
        b.state === "removed" || b.state === "faulted"
          ? 0xef4444
          : b.state === "resilvering"
          ? 0xf59e0b
          : null;
      entry.meshes.forEach((m) => {
        m.userData.hotSwapFaultTint = tint;
        applyMeshEmissive(m, tint, tint ? 0.28 : 0);
      });
    });

    jbodSlots.forEach((b) => {
      const entry = jbodSlotNodes.get(b.index);
      if (!entry) return;
      if (!(inspOpen && inspId === "hc590" && b.index === 0)) {
        const slideZ = b.state === "removed" || b.state === "faulted" ? 0.055 : 0.0;
        const localOff = worldDeltaToLocal(entry.obj, 0, 0, slideZ);
        entry.obj.position.copy(entry.restPos).add(localOff);
      }
      const tint =
        b.state === "removed" || b.state === "faulted"
          ? 0xef4444
          : b.state === "resilvering"
          ? 0xf59e0b
          : null;
      entry.meshes.forEach((m) => {
        m.userData.hotSwapFaultTint = tint;
        applyMeshEmissive(m, tint, tint ? 0.28 : 0);
      });
    });

    if (requestRender) requestRender();
  }

  function getPartWorldCenter(partId) {
    const node = partNodes.get(partId);
    if (!node) return null;
    const box = getWorldBox(node);
    if (box.isEmpty()) return null;
    const c = new THREE.Vector3();
    box.getCenter(c);
    return c;
  }

  function getPve1LiveBox() {
    return getWorldBox(pve1SlideRoot || partNodes.get("SM_Chassis_Base"));
  }

  function setPartVisibility(partId, visible) {
    partHidden.set(partId, !visible);
    const meshes = partMeshes.get(partId) || [];
    meshes.forEach((m) => {
      m.visible = visible;
    });
    if (requestRender) requestRender();
  }

  function setCablingVisible(visible) {
    setPartVisibility("Rack_Cabling", Boolean(visible));
    return !partHidden.get("Rack_Cabling");
  }

  function isPartHidden(partId) {
    return Boolean(partHidden.get(partId));
  }

  function isCablingVisible() {
    return !partHidden.get("Rack_Cabling");
  }

  // Animate all 6 dedicated PBR LED materials in the GLB
  function animateLEDs(timeSec, opts = {}) {
    const {
      serverPowered = true,
      activeVmCount = 0,
      iopsK = 0,
      netGbps = 0,
      psu1Alive = true,
      psu2Alive = true,
      psuFailover = false,
      migrationActive = false,
      haActive = false,
      cephActive = false,
      chassisIntrusionAlarm = false,
      storageFaultCount = 0,
      storageResilvering = false,
      tourActive = false,
      selectedPartId = null,
    } = opts;

    // 1. SM_LED_Power_Green
    const powerMats = ledMaterials.get("SM_LED_Power_Green") || [];
    powerMats.forEach((m) => {
      if (!serverPowered) {
        m.emissive.setHex(0x14532d);
        m.emissiveIntensity = 0.15;
      } else if (haActive || chassisIntrusionAlarm) {
        const blink = Math.sin(timeSec * 11.0) > 0 ? 2.8 : 0.25;
        m.emissive.setHex(0xef4444);
        m.emissiveIntensity = blink;
      } else {
        m.emissive.setHex(0x22c55e);
        m.emissiveIntensity = 2.0 + 0.15 * Math.sin(timeSec * 2.0);
      }
    });

    // 2. SM_LED_UID_Blue (also flashes red/blue alert on JL1 Chassis Intrusion!)
    const uidMats = ledMaterials.get("SM_LED_UID_Blue") || [];
    const uidHighlight =
      migrationActive ||
      tourActive ||
      chassisIntrusionAlarm ||
      selectedPartId === "SM_BMC_AST2600_IO" ||
      selectedPartId === "SM_Front_Control_Ears";
    uidMats.forEach((m) => {
      if (chassisIntrusionAlarm) {
        m.emissive.setHex(Math.sin(timeSec * 12.0) > 0 ? 0xef4444 : 0x38bdf8);
        m.emissiveIntensity = 3.4;
      } else {
        m.emissive.setHex(0x38bdf8);
        m.emissiveIntensity = uidHighlight
          ? 1.8 + 2.4 * (0.5 + 0.5 * Math.sin(timeSec * 7.5))
          : 0.75 + 0.25 * Math.sin(timeSec * 1.6);
      }
    });

    // 3. SM_LED_NVMe_Act
    const nvmeMats = ledMaterials.get("SM_LED_NVMe_Act") || [];
    const nvmeRate = cephActive || storageResilvering ? 22.0 : 6.0 + Math.min(14.0, iopsK * 0.04);
    const nvmeAmp = !serverPowered ? 0.05 : cephActive || storageResilvering ? 3.8 : activeVmCount > 0 ? 2.6 : 0.85;
    nvmeMats.forEach((m, idx) => {
      const wave =
        0.5 +
        0.35 * Math.sin(timeSec * nvmeRate + idx * 1.7) +
        0.15 * Math.cos(timeSec * (nvmeRate * 1.73) + idx * 2.9);
      m.emissive.setHex(storageResilvering ? 0xf59e0b : cephActive ? 0x22d3ee : 0x38bdf8);
      m.emissiveIntensity = 0.25 + nvmeAmp * Math.max(0, wave);
    });

    // 4. SM_LED_PSU_OK (reflects real 2N PSU1 & PSU2 health!)
    const psuMats = ledMaterials.get("SM_LED_PSU_OK") || [];
    const p1Ok = psu1Alive && !psuFailover;
    const p2Ok = psu2Alive;
    psuMats.forEach((m, idx) => {
      const unitOk = idx % 2 === 0 ? p1Ok : p2Ok;
      if (!unitOk) {
        m.emissive.setHex(0xf59e0b);
        m.emissiveIntensity = 0.5 + 3.2 * (0.5 + 0.5 * Math.sin(timeSec * 9.0));
      } else {
        m.emissive.setHex(0x22c55e);
        m.emissiveIntensity = 2.2;
      }
    });

    // 5. SM_LED_NIC_Link
    const nicMats = ledMaterials.get("SM_LED_NIC_Link") || [];
    const busyNet = migrationActive || cephActive || haActive;
    const nicFreq = busyNet ? 24.0 : 5.0 + Math.min(14.0, netGbps * 1.1);
    nicMats.forEach((m, idx) => {
      const pulse = Math.sin(timeSec * nicFreq + idx * 2.1) > -0.15 ? 1.0 : 0.25;
      m.emissive.setHex(migrationActive || haActive ? 0xf97316 : cephActive ? 0x38bdf8 : 0x34d399);
      m.emissiveIntensity = (!serverPowered ? 0.2 : busyNet ? 3.5 : activeVmCount > 0 ? 2.2 : 0.9) * pulse;
    });

    // 6. SM_LED_Drive_Fault_Red (lights up red blink on drive fault/eject, amber on resilver, dim/off when healthy)
    const faultMats = ledMaterials.get("SM_LED_Drive_Fault_Red") || [];
    faultMats.forEach((m) => {
      if (storageFaultCount > 0) {
        m.emissive.setHex(0xef4444);
        m.emissiveIntensity = Math.sin(timeSec * 10.0) > -0.2 ? 3.4 : 0.3;
      } else if (storageResilvering) {
        m.emissive.setHex(0xf59e0b);
        m.emissiveIntensity = 1.2 + 1.8 * (0.5 + 0.5 * Math.sin(timeSec * 8.0));
      } else {
        m.emissive.setHex(0x166534);
        m.emissiveIntensity = 0.25;
      }
    });
  }

  function load({ onProgress, onLoaded, onError }) {
    if (!renderer || !scene) return;

    const ktx2Loader = new KTX2Loader();
    ktx2Loader.setTranscoderPath(BASIS_TRANSCODER_PATH);
    ktx2Loader.detectSupport(renderer);

    const gltfLoader = new GLTFLoader();
    gltfLoader.setKTX2Loader(ktx2Loader);
    gltfLoader.setMeshoptDecoder(MeshoptDecoder);

    gltfLoader.load(
      GLB_URL,
      (gltf) => {
        rootModel = gltf.scene;
        scene.add(rootModel);

        // Enforce hardware maximum anisotropy (typically 16x) + crisp trilinear mipmap filtering on ALL KTX2 textures!
        appliedMaxAnisotropy = renderer.capabilities.getMaxAnisotropy();

        rootModel.traverse((obj) => {
          if (!obj.isMesh) return;
          obj.castShadow = true;
          obj.receiveShadow = true;

          const cloneAndRegister = (mat) => {
            if (!mat) return mat;
            const origName = mat.name || "";
            const cloned = mat.clone();

            for (const slot of TEXTURE_SLOTS) {
              const tex = cloned[slot];
              if (tex) {
                tex.anisotropy = appliedMaxAnisotropy;
                if (tex.mipmaps && tex.mipmaps.length > 1) {
                  tex.minFilter = THREE.LinearMipmapLinearFilter;
                }
                tex.magFilter = THREE.LinearFilter;
                tex.needsUpdate = true;
              }
            }

            if (ledMaterials.has(origName)) {
              ledMaterials.get(origName).push(cloned);
              ledMatSet.add(cloned);
            }
            return cloned;
          };

          if (Array.isArray(obj.material)) {
            obj.material = obj.material.map(cloneAndRegister);
          } else if (obj.material) {
            obj.material = cloneAndRegister(obj.material);
          }
        });

        rootModel.updateMatrixWorld(true);
        pve1SlideRoot = rootModel.getObjectByName("PVE1_SlideRoot") || null;

        // Map all canonical PARTS_DATA GLB nodes
        const allPartIds = new Set(PARTS_DATA.map((p) => p.id));
        PARTS_DATA.forEach((part) => {
          const node = rootModel.getObjectByName(part.id);
          if (node) {
            partNodes.set(part.id, node);
            loadedNodes.push(part.id);
            const ownMeshes = collectOwnMeshes(node, allPartIds);
            partMeshes.set(part.id, ownMeshes);
            ownMeshes.forEach((m) => {
              m.userData.partId = part.id;
            });
          }
        });

        // Index individual hot-swap bays (SM_NVMe_Bay_0..9 and JBOD_LFF_Slot_0..11) for 3D raycast & eject
        for (let i = 0; i < 10; i++) {
          const bayObj = rootModel.getObjectByName(`SM_NVMe_Bay_${i}`);
          if (bayObj) {
            const meshes = [];
            bayObj.traverse((o) => {
              if (o.isMesh) {
                o.userData.hotSwapPool = "nvme";
                o.userData.hotSwapIndex = i;
                meshes.push(o);
              }
            });
            nvmeBayNodes.set(i, { obj: bayObj, restPos: bayObj.position.clone(), meshes });
          }
        }
        for (let i = 0; i < 12; i++) {
          const slotObj = rootModel.getObjectByName(`JBOD_LFF_Slot_${i}`);
          if (slotObj) {
            const meshes = [];
            slotObj.traverse((o) => {
              if (o.isMesh) {
                o.userData.hotSwapPool = "jbod";
                o.userData.hotSwapIndex = i;
                meshes.push(o);
              }
            });
            jbodSlotNodes.set(i, { obj: slotObj, restPos: slotObj.position.clone(), meshes });
          }
        }

        // Configure AnimationMixer across Frame 1..60
        if (gltf.animations && gltf.animations.length > 0) {
          mixer = new THREE.AnimationMixer(rootModel);
          let minT = Infinity;
          let maxT = -Infinity;

          animActions = gltf.animations.map((clip) => {
            clip.tracks.forEach((tr) => {
              if (tr.times && tr.times.length > 0) {
                minT = Math.min(minT, tr.times[0]);
                maxT = Math.max(maxT, tr.times[tr.times.length - 1]);
              }
            });
            const action = mixer.clipAction(clip);
            action.setLoop(THREE.LoopOnce, 1);
            action.clampWhenFinished = true;
            action.enabled = true;
            action.paused = true;
            action.play();
            return action;
          });

          if (Number.isFinite(minT) && Number.isFinite(maxT) && maxT > minT) {
            animStart = minT;
            animEnd = maxT;
          }
        }

        // Measure exact runtime bounding boxes at 0%, 32.2%, 100%
        applyExplodeNorm(0.0);
        runtimeBounds.rack.copy(getWorldBox(partNodes.get("Rack_Cabinet_18U") || rootModel));
        runtimeBounds.tor.copy(getWorldBox(partNodes.get("Rack_ToR_Switch_1U")));
        runtimeBounds.cluster.copy(getWorldBox(partNodes.get("Rack_Cluster_Nodes")));
        runtimeBounds.jbod.copy(getWorldBox(partNodes.get("Rack_JBOD_2U_12Bay")));
        runtimeBounds.ups.copy(getWorldBox(partNodes.get("Rack_UPS_2U")));
        runtimeBounds.pduA.copy(getWorldBox(partNodes.get("Rack_PDU_A_0U")));
        runtimeBounds.pduB.copy(getWorldBox(partNodes.get("Rack_PDU_B_0U")));
        runtimeBounds.cabling.copy(getWorldBox(partNodes.get("Rack_Cabling")));
        runtimeBounds.pve1Seated.copy(getPve1LiveBox());

        // Millimeter-accurate anchors for pve2 (U9, -88.9mm) & pve3 (U7, -177.8mm)
        const pve1SeatedCenter = new THREE.Vector3();
        runtimeBounds.pve1Seated.getCenter(pve1SeatedCenter);
        const rackFrontZ = runtimeBounds.tor.isEmpty() ? 0.38 : runtimeBounds.tor.max.z;
        runtimeBounds.pve2Anchor.set(0, pve1SeatedCenter.y - 0.0889, rackFrontZ + 0.01);
        runtimeBounds.pve3Anchor.set(0, pve1SeatedCenter.y - 0.1778, rackFrontZ + 0.01);

        applyExplodeNorm(SLIDE_OUT_NORM);
        runtimeBounds.pve1Slid.copy(getPve1LiveBox());

        applyExplodeNorm(1.0);
        runtimeBounds.pve1Exploded.copy(getPve1LiveBox());

        // Return to Frame 1 (0% seated inside 18U rack)
        applyExplodeNorm(0.0);

        ktx2Loader.dispose();
        if (onLoaded) {
          onLoaded({
            rootModel,
            loadedNodes: [...loadedNodes],
            nvmeBayCount: nvmeBayNodes.size,
            jbodSlotCount: jbodSlotNodes.size,
            appliedMaxAnisotropy,
            ledCounts: Object.fromEntries(
              Array.from(ledMaterials.entries()).map(([k, v]) => [k, v.length])
            ),
          });
        }
      },
      (xhr) => {
        if (onProgress) onProgress(xhr);
      },
      (err) => {
        ktx2Loader.dispose();
        if (onError) onError(err);
      }
    );
  }

  return {
    load,
    getRootModel: () => rootModel,
    getPve1SlideRoot: () => pve1SlideRoot,
    getAppliedMaxAnisotropy: () => appliedMaxAnisotropy,
    partNodes,
    partMeshes,
    nvmeBayNodes,
    jbodSlotNodes,
    loadedNodes,
    runtimeBounds,
    applyExplodeNorm,
    applyMeshEmissive,
    flashObjectHighlight,
    updateAllPartHighlights,
    syncDriveHotSwapVisuals,
    getPartWorldCenter,
    getPve1LiveBox,
    setPartVisibility,
    setCablingVisible,
    isPartHidden,
    isCablingVisible,
    animateLEDs,
  };
}
