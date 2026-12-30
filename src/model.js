// GLB Model Loader (KTX2 + Meshopt), 19-Node Interactive Registry,
// Frame 1..60 AnimationMixer, Dedicated 5-Material PBR LED Animator & Cabling Toggle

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
];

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

  const partNodes = new Map();
  const partMeshes = new Map();
  const partHidden = new Map();
  const loadedNodes = [];
  const partOriginalEmissive = new WeakMap();

  // Map<ledMaterialName, Array<THREE.Material>>
  const ledMaterials = new Map(LED_MAT_NAMES.map((n) => [n, []]));
  const ledMatSet = new WeakSet();

  const runtimeBounds = {
    rack: new THREE.Box3(),
    tor: new THREE.Box3(),
    cluster: new THREE.Box3(),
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

  function updateAllPartHighlights(selectedPartId, hoveredPartId, mode = "hardware") {
    PARTS_DATA.forEach((part) => {
      const meshes = partMeshes.get(part.id) || [];
      const isSelected = part.id === selectedPartId;
      const isHovered = !isSelected && part.id === hoveredPartId;
      meshes.forEach((m) => {
        if (isSelected) {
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

  // Animate the 5 dedicated PBR LED materials in the GLB
  function animateLEDs(timeSec, opts = {}) {
    const {
      activeVmCount = 0,
      iopsK = 0,
      netGbps = 0,
      psuFailover = false,
      migrationActive = false,
      haActive = false,
      cephActive = false,
      tourActive = false,
      selectedPartId = null,
    } = opts;

    // 1. SM_LED_Power_Green: steady bright green, faults to dim pulsing red/amber during HA node failure
    const powerMats = ledMaterials.get("SM_LED_Power_Green") || [];
    powerMats.forEach((m) => {
      if (haActive) {
        const blink = Math.sin(timeSec * 10.0) > 0 ? 2.4 : 0.2;
        m.emissive.setHex(0xef4444);
        m.emissiveIntensity = blink;
      } else {
        m.emissive.setHex(0x22c55e);
        m.emissiveIntensity = 2.0 + 0.15 * Math.sin(timeSec * 2.0);
      }
    });

    // 2. SM_LED_UID_Blue: bright locate pulse during migration, tour, or BMC/front panel inspection
    const uidMats = ledMaterials.get("SM_LED_UID_Blue") || [];
    const uidHighlight =
      migrationActive ||
      tourActive ||
      selectedPartId === "SM_BMC_AST2600_IO" ||
      selectedPartId === "SM_Front_Control_Ears";
    uidMats.forEach((m) => {
      m.emissive.setHex(0x38bdf8);
      m.emissiveIntensity = uidHighlight
        ? 1.8 + 2.4 * (0.5 + 0.5 * Math.sin(timeSec * 7.5))
        : 0.75 + 0.25 * Math.sin(timeSec * 1.6);
    });

    // 3. SM_LED_NVMe_Act: rapid blue/cyan activity flicker proportional to NVMe IOPS & Ceph burst
    const nvmeMats = ledMaterials.get("SM_LED_NVMe_Act") || [];
    const nvmeRate = cephActive ? 22.0 : 6.0 + Math.min(14.0, iopsK * 0.04);
    const nvmeAmp = cephActive ? 3.8 : activeVmCount > 0 ? 2.6 : 0.85;
    nvmeMats.forEach((m, idx) => {
      const wave =
        0.5 +
        0.35 * Math.sin(timeSec * nvmeRate + idx * 1.7) +
        0.15 * Math.cos(timeSec * (nvmeRate * 1.73) + idx * 2.9);
      m.emissive.setHex(cephActive ? 0x22d3ee : 0x38bdf8);
      m.emissiveIntensity = 0.4 + nvmeAmp * Math.max(0, wave);
    });

    // 4. SM_LED_PSU_OK: green OK normally; switches to pulsing amber when PSU 1 failover test is ON
    const psuMats = ledMaterials.get("SM_LED_PSU_OK") || [];
    psuMats.forEach((m, idx) => {
      if (psuFailover) {
        // First PSU indicator shows amber warning pulse; second stays strong green
        if (idx % 2 === 0) {
          m.emissive.setHex(0xf59e0b);
          m.emissiveIntensity = 0.5 + 3.2 * (0.5 + 0.5 * Math.sin(timeSec * 9.0));
        } else {
          m.emissive.setHex(0x22c55e);
          m.emissiveIntensity = 2.8;
        }
      } else {
        m.emissive.setHex(0x22c55e);
        m.emissiveIntensity = 2.0;
      }
    });

    // 5. SM_LED_NIC_Link: rapid amber/cyan link blink proportional to 25GbE traffic / migration / Ceph
    const nicMats = ledMaterials.get("SM_LED_NIC_Link") || [];
    const busyNet = migrationActive || cephActive || haActive;
    const nicFreq = busyNet ? 24.0 : 5.0 + Math.min(14.0, netGbps * 1.1);
    nicMats.forEach((m, idx) => {
      const pulse = Math.sin(timeSec * nicFreq + idx * 2.1) > -0.15 ? 1.0 : 0.25;
      m.emissive.setHex(migrationActive || haActive ? 0xf97316 : cephActive ? 0x38bdf8 : 0x34d399);
      m.emissiveIntensity = (busyNet ? 3.5 : activeVmCount > 0 ? 2.2 : 0.9) * pulse;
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

        const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());

        // Clone materials per mesh so emissive highlighting never leaks across shared materials
        // and collect references to the 5 dedicated LED PBR materials
        rootModel.traverse((obj) => {
          if (!obj.isMesh) return;
          obj.castShadow = true;
          obj.receiveShadow = true;

          const cloneAndRegister = (mat) => {
            if (!mat) return mat;
            const origName = mat.name || "";
            const cloned = mat.clone();
            if (cloned.map) cloned.map.anisotropy = maxAniso;
            if (cloned.emissiveMap) cloned.emissiveMap.anisotropy = maxAniso;
            if (cloned.roughnessMap) cloned.roughnessMap.anisotropy = maxAniso;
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

        // Map all 19 validated GLB nodes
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
    partNodes,
    partMeshes,
    loadedNodes,
    runtimeBounds,
    applyExplodeNorm,
    applyMeshEmissive,
    updateAllPartHighlights,
    getPartWorldCenter,
    getPve1LiveBox,
    setPartVisibility,
    setCablingVisible,
    isPartHidden,
    isCablingVisible,
    animateLEDs,
  };
}
