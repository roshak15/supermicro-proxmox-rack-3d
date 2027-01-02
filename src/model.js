// GLB Model Loader (ALL-UASTC KTX2 + Meshopt), 25-Node Canonical Registry,
// External Sister-Project Gear Loader (CCR2216, CRS518, FG-200G, PA-3410),
// 7 Hideable Cable Layers + Blanking Panels, Hinged JBOD_Top_Cover,
// Individual Hot-Swap Bays (SM_NVMe_Bay_0..9 & JBOD_LFF_Slot_0..11) & 6-Material PBR LED Animator

import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { KTX2Loader } from "three/addons/loaders/KTX2Loader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { PARTS_DATA, EXTERNAL_GEAR_PARTS } from "../hardware_data.js";
import { NETWORK_VARIANTS } from "./network-variants.js";

const GLB_URL = "./assets/supermicro_rack_as1115cs.glb";
const GEAR_ALIGNMENT_URL = "./docs/gear_alignment.json";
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

const GEAR_ID_TO_ALIGN_KEY = {
  ccr2216: "mikrotik_ccr2216",
  crs518: "mikrotik_crs518",
  fg200g: "fortigate_200g",
  pa3410: "paloalto_pa3410",
};

export const GEAR_ID_TO_PART_KEY = {
  ccr2216: "Gear_CCR2216",
  crs518: "Gear_CRS518",
  fg200g: "Gear_FG200G",
  pa3410: "Gear_PA3410",
};

// Exact calibrated fallback from docs/gear_alignment.json in case offline fetch is slow
const FALLBACK_GEAR_ALIGNMENT = {
  mikrotik_ccr2216: {
    glb_file: "assets/gear/mikrotik_ccr2216.glb",
    top_cover_nodes: ["Top_Cover_Lid"],
    gltf_transform: { position_m: [0, 0.85566, 0.19792], rotation_y_rad: 0, scale: [1, 1, 1] },
  },
  mikrotik_crs518: {
    glb_file: "assets/gear/mikrotik_crs518.glb",
    top_cover_nodes: ["Chassis_Top_Cover_Mesh", "Chassis_Top_Cover"],
    gltf_transform: { position_m: [0, 0.76675, 0.247], rotation_y_rad: 0, scale: [1, 1, 1] },
  },
  fortigate_200g: {
    glb_file: "assets/gear/fortigate_200g.glb",
    top_cover_nodes: ["Top_Cover_Plate", "Top_Cover"],
    gltf_transform: { position_m: [0, 0.8112, 0.193], rotation_y_rad: 0, scale: [1, 0.92729, 1] },
  },
  paloalto_pa3410: {
    glb_file: "assets/gear/paloalto_pa3410.glb",
    top_cover_nodes: ["PA_Top_Cover_Mesh", "PA_Top_Cover_Lid"],
    gltf_transform: { position_m: [0, 0.81121, 0.16869], rotation_y_rad: 0, scale: [1, 1, 1] },
  },
};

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

  // Shared KTX2 + Meshopt GLTFLoader kept alive for on-demand sister gear GLBs!
  let sharedKtx2Loader = null;
  let sharedGltfLoader = null;
  let gearAlignmentPromise = null;

  const partNodes = new Map();
  const partMeshes = new Map();
  const partHidden = new Map();
  const loadedNodes = [];
  const partOriginalEmissive = new WeakMap();

  // Individual hot-swap bay nodes: SM_NVMe_Bay_0..9 and JBOD_LFF_Slot_0..11
  const nvmeBayNodes = new Map();
  const jbodSlotNodes = new Map();

  // 7 Cable Layers + Blanking Panels cache
  const networkLayerNodes = new Map();

  // Hinged 2U JBOD top cover state
  let jbodCoverNode = null;
  let jbodCoverRestPos = new THREE.Vector3();
  let jbodCoverRestRotX = 0;
  let jbodCoverOpen = false;
  let jbodCoverT = 0;

  // External Sister-Gear instances: gearId -> { group, scene, restPos, mixer, actions, duration, topCovers, explodeT, targetExplodeT, partKey }
  const loadedGears = new Map();
  const gearLoadPromises = new Map();
  let activeVariantGearIds = ["ccr2216", "pa3410", "crs518"];

  const tmpQuat = new THREE.Quaternion();
  const tmpVec = new THREE.Vector3();

  // Map<ledMaterialName, Array<THREE.Material>>
  const ledMaterials = new Map(LED_MAT_NAMES.map((n) => [n, []]));
  const ledMatSet = new WeakSet();

  const runtimeBounds = {
    rack: new THREE.Box3(),
    tor: new THREE.Box3(new THREE.Vector3(-0.24, 0.767, 0.09), new THREE.Vector3(0.24, 0.811, 0.38)),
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
  EXTERNAL_GEAR_PARTS.forEach((p) => partHidden.set(p.id, false));

  function ensureSharedLoaders() {
    if (sharedGltfLoader) return sharedGltfLoader;
    sharedKtx2Loader = new KTX2Loader();
    sharedKtx2Loader.setTranscoderPath(BASIS_TRANSCODER_PATH);
    if (renderer) sharedKtx2Loader.detectSupport(renderer);

    sharedGltfLoader = new GLTFLoader();
    sharedGltfLoader.setKTX2Loader(sharedKtx2Loader);
    sharedGltfLoader.setMeshoptDecoder(MeshoptDecoder);
    return sharedGltfLoader;
  }

  function fetchGearAlignment() {
    if (!gearAlignmentPromise) {
      gearAlignmentPromise = fetch(GEAR_ALIGNMENT_URL)
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => (data && data.gear ? data.gear : FALLBACK_GEAR_ALIGNMENT))
        .catch(() => FALLBACK_GEAR_ALIGNMENT);
    }
    return gearAlignmentPromise;
  }

  function upgradeToPhysicalMaterial(srcMat) {
    if (srcMat.isMeshPhysicalMaterial) return srcMat;
    const phys = new THREE.MeshPhysicalMaterial({
      name: srcMat.name,
      color: srcMat.color ? srcMat.color.clone() : new THREE.Color(0xffffff),
      metalness: srcMat.metalness ?? 0,
      roughness: srcMat.roughness ?? 1,
      map: srcMat.map || null,
      normalMap: srcMat.normalMap || null,
      normalScale: srcMat.normalScale ? srcMat.normalScale.clone() : new THREE.Vector2(1, 1),
      roughnessMap: srcMat.roughnessMap || null,
      metalnessMap: srcMat.metalnessMap || null,
      aoMap: srcMat.aoMap || null,
      aoMapIntensity: srcMat.aoMapIntensity ?? 1,
      emissive: srcMat.emissive ? srcMat.emissive.clone() : new THREE.Color(0x000000),
      emissiveMap: srcMat.emissiveMap || null,
      emissiveIntensity: srcMat.emissiveIntensity ?? 1,
      alphaMap: srcMat.alphaMap || null,
      transparent: Boolean(srcMat.transparent),
      opacity: srcMat.opacity ?? 1,
      alphaTest: srcMat.alphaTest ?? 0,
      side: srcMat.side ?? THREE.FrontSide,
      depthWrite: srcMat.depthWrite ?? true,
      depthTest: srcMat.depthTest ?? true,
      polygonOffset: Boolean(srcMat.polygonOffset),
      polygonOffsetFactor: srcMat.polygonOffsetFactor ?? 0,
      polygonOffsetUnits: srcMat.polygonOffsetUnits ?? 0,
      envMapIntensity: srcMat.envMapIntensity ?? 1,
      vertexColors: Boolean(srcMat.vertexColors),
    });
    srcMat.dispose();
    return phys;
  }

  function prepareTexturesAndMaterials(obj, registerLeds = false) {
    if (!obj.isMesh) return;
    obj.castShadow = true;
    obj.receiveShadow = true;

    const objNameLower = (obj.name || "").toLowerCase();

    const cloneAndRegister = (mat) => {
      if (!mat) return mat;
      const origName = mat.name || "";
      let cloned = mat.clone();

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

      if (cloned.aoMap) {
        cloned.aoMapIntensity = 1.15;
        if (obj.geometry && obj.geometry.attributes.uv && !obj.geometry.attributes.uv1) {
          obj.geometry.setAttribute("uv1", obj.geometry.attributes.uv);
        }
      }

      const isLed = registerLeds && ledMaterials.has(origName);
      if (isLed) {
        ledMaterials.get(origName).push(cloned);
        ledMatSet.add(cloned);
      }

      // Eliminate coplanar Z-fighting on perforated rack panels, decals, labels & blue latches
      const nLower = origName.toLowerCase();
      if (nLower.includes("hex_perf") || nLower.includes("perf")) {
        cloned.polygonOffset = true;
        cloned.polygonOffsetFactor = -2;
        cloned.polygonOffsetUnits = -4;
      } else if (
        nLower.includes("sm_blue") ||
        nLower.includes("decal") ||
        nLower.includes("label") ||
        nLower.includes("sticker") ||
        nLower.includes("top_cover") ||
        nLower.includes("badge")
      ) {
        cloned.polygonOffset = true;
        cloned.polygonOffsetFactor = -3;
        cloned.polygonOffsetUnits = -6;
      }

      // v2 Physical Material Enrichment (skip dedicated LED materials)
      if (!isLed && (cloned.isMeshStandardMaterial || cloned.isMeshPhysicalMaterial)) {
        const hint = `${nLower} ${objNameLower}`;
        if (hint.includes("platter")) {
          cloned = upgradeToPhysicalMaterial(cloned);
          cloned.metalness = 1.0;
          cloned.roughness = Math.min(cloned.roughness, 0.04);
          cloned.anisotropy = cloned.anisotropy || 0.85;
          cloned.clearcoat = 0.35;
          cloned.clearcoatRoughness = 0.04;
          cloned.envMapIntensity = 1.55;
        } else if (
          hint.includes("aluminum") ||
          hint.includes("heatsink") ||
          hint.includes("top_cover") ||
          hint.includes("sn861_top") ||
          hint.includes("ihs")
        ) {
          cloned = upgradeToPhysicalMaterial(cloned);
          cloned.anisotropy = cloned.anisotropy || 0.55;
          cloned.envMapIntensity = 1.25;
        } else if (
          hint.includes("pcb") ||
          hint.includes("h13ssw") ||
          hint.includes("motherboard") ||
          hint.includes("backplane")
        ) {
          cloned = upgradeToPhysicalMaterial(cloned);
          cloned.clearcoat = Math.max(cloned.clearcoat || 0, 0.38);
          cloned.clearcoatRoughness = 0.22;
          cloned.envMapIntensity = 1.15;
        } else if (
          hint.includes("copper") ||
          hint.includes("gold") ||
          hint.includes("coil") ||
          hint.includes("stator")
        ) {
          cloned.metalness = Math.max(cloned.metalness, 0.96);
          cloned.roughness = Math.min(cloned.roughness, 0.2);
          cloned.envMapIntensity = 1.42;
        }
      }

      return cloned;
    };

    if (Array.isArray(obj.material)) {
      obj.material = obj.material.map(cloneAndRegister);
    } else if (obj.material) {
      obj.material = cloneAndRegister(obj.material);
    }
  }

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
    const allIds = [...PARTS_DATA.map((p) => p.id), ...EXTERNAL_GEAR_PARTS.map((p) => p.id)];
    allIds.forEach((id) => {
      const meshes = partMeshes.get(id) || [];
      const isSelected = id === selectedPartId;
      const isHovered = !isSelected && id === hoveredPartId;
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

  // ==================== EXTERNAL SISTER-GEAR LOADER & TEARDOWN ====================
  async function ensureGearLoaded(gearId) {
    if (loadedGears.has(gearId)) return loadedGears.get(gearId);
    if (gearLoadPromises.has(gearId)) return gearLoadPromises.get(gearId);

    const alignKey = GEAR_ID_TO_ALIGN_KEY[gearId];
    const partKey = GEAR_ID_TO_PART_KEY[gearId];
    if (!alignKey || !partKey) return null;

    const promise = (async () => {
      const alignMap = await fetchGearAlignment();
      const cfg = alignMap[alignKey] || FALLBACK_GEAR_ALIGNMENT[alignKey];
      if (!cfg) return null;

      const loader = ensureSharedLoaders();
      const url = cfg.glb_file.startsWith("./") ? cfg.glb_file : `./${cfg.glb_file}`;

      const gltf = await new Promise((resolve, reject) => {
        loader.load(url, resolve, undefined, reject);
      });

      const wrapper = new THREE.Group();
      wrapper.name = partKey;

      const tf = cfg.gltf_transform || {};
      const pos = tf.position_m || [0, 0.8, 0.2];
      const sc = tf.scale || [1, 1, 1];
      wrapper.position.set(pos[0], pos[1], pos[2]);
      wrapper.rotation.y = tf.rotation_y_rad || 0;
      wrapper.scale.set(sc[0], sc[1], sc[2]);

      const gearScene = gltf.scene;
      const meshes = [];
      gearScene.traverse((obj) => {
        prepareTexturesAndMaterials(obj, false);
        if (obj.isMesh) {
          obj.userData.partId = partKey;
          obj.userData.partKey = partKey;
          obj.userData.gearId = gearId;
          meshes.push(obj);
        }
      });

      wrapper.add(gearScene);
      wrapper.visible = activeVariantGearIds.includes(gearId);

      if (rootModel) {
        rootModel.add(wrapper);
      } else if (scene) {
        scene.add(wrapper);
      }
      wrapper.updateMatrixWorld(true);

      // Prepare built-in GLB animations + top_cover_nodes fallback
      let gearMixer = null;
      let gearActions = [];
      let maxDur = 0;
      if (gltf.animations && gltf.animations.length > 0) {
        gearMixer = new THREE.AnimationMixer(gearScene);
        gearActions = gltf.animations.map((clip) => {
          maxDur = Math.max(maxDur, clip.duration || 0);
          const act = gearMixer.clipAction(clip);
          act.setLoop(THREE.LoopOnce, 1);
          act.clampWhenFinished = true;
          act.enabled = true;
          act.paused = true;
          act.time = 0;
          act.play();
          return act;
        });
        gearMixer.update(0);
      }

      const topCovers = [];
      (cfg.top_cover_nodes || []).forEach((nName) => {
        const node = gearScene.getObjectByName(nName);
        if (node) {
          topCovers.push({ node, restPos: node.position.clone() });
        }
      });

      partNodes.set(partKey, wrapper);
      partMeshes.set(partKey, meshes);

      const entry = {
        gearId,
        partKey,
        group: wrapper,
        scene: gearScene,
        restPos: wrapper.position.clone(),
        mixer: gearMixer,
        actions: gearActions,
        duration: maxDur,
        topCovers,
        explodeT: 0,
        targetExplodeT: 0,
      };
      loadedGears.set(gearId, entry);

      if (gearId === "crs518") {
        runtimeBounds.tor.copy(getWorldBox(wrapper));
      }

      if (requestRender) requestRender();
      return entry;
    })().catch((err) => {
      console.error(`Failed loading sister gear ${gearId}:`, err);
      gearLoadPromises.delete(gearId);
      return null;
    });

    gearLoadPromises.set(gearId, promise);
    return promise;
  }

  function applyVariantGearVisibility(gearIds) {
    const incoming = Array.isArray(gearIds) ? [...gearIds] : [];
    // Strict mutual exclusion: never show both FortiGate 200G and Palo Alto PA-3410 in U17 simultaneously
    const hasFg = incoming.includes("fg200g");
    const hasPa = incoming.includes("pa3410");
    activeVariantGearIds = hasFg && hasPa ? incoming.filter((id) => id !== "fg200g") : incoming;
    loadedGears.forEach((entry, gId) => {
      const shouldShow = activeVariantGearIds.includes(gId) && !partHidden.get(entry.partKey);
      entry.group.visible = shouldShow;
    });
    if (requestRender) requestRender();
  }

  async function ensureVariantGearLoaded(variantId) {
    const variant = NETWORK_VARIANTS[variantId] || NETWORK_VARIANTS.mikrotik_paloalto;
    const gearIds = [variant.u18Gear, variant.u17Gear, variant.u16Gear].filter(Boolean);
    activeVariantGearIds = gearIds;

    await Promise.all(gearIds.map((gId) => ensureGearLoaded(gId)));
    applyVariantGearVisibility(gearIds);
    return {
      variantId: variant.id,
      activeGearIds: [...gearIds],
      loadedGearIds: Array.from(loadedGears.keys()),
    };
  }

  function setGearExploded(gearId, exploded) {
    const entry = loadedGears.get(gearId);
    if (!entry) return false;
    entry.targetExplodeT = exploded ? 1.0 : 0.0;
    if (requestRender) requestRender();
    return Boolean(exploded);
  }

  // ==================== 7 CABLE LAYERS, BLANKING PANELS & HINGED JBOD COVER ====================
  function applyNetworkVisibility(nodeVisibilityMap = {}) {
    if (!rootModel) return;
    // Apply parent Rack_Blanking_Panels first, then child Rack_Blanking_U17 so child state is never clobbered
    const orderedKeys = Object.keys(nodeVisibilityMap).sort((a, b) => {
      if (a === "Rack_Blanking_Panels") return -1;
      if (b === "Rack_Blanking_Panels") return 1;
      return 0;
    });

    orderedKeys.forEach((nodeName) => {
      let node = networkLayerNodes.get(nodeName);
      if (!node) {
        node = rootModel.getObjectByName(nodeName);
        if (node) networkLayerNodes.set(nodeName, node);
      }
      if (node) {
        node.visible = Boolean(nodeVisibilityMap[nodeName]);
      }
    });
    if (requestRender) requestRender();
  }

  function setJbodCoverOpen(open) {
    jbodCoverOpen = Boolean(open);
    if (requestRender) requestRender();
    return jbodCoverOpen;
  }

  function updateAnimations(dt) {
    let active = false;

    // 1. Hinged JBOD_Top_Cover smooth slide & lift
    if (jbodCoverNode) {
      const target = jbodCoverOpen ? 1.0 : 0.0;
      const diff = target - jbodCoverT;
      if (Math.abs(diff) > 0.002) {
        jbodCoverT += diff * Math.min(1, dt * 7.5);
        active = true;
      } else if (jbodCoverT !== target) {
        jbodCoverT = target;
        active = true;
      }
      const localOff = worldDeltaToLocal(jbodCoverNode, 0, 0.14 * jbodCoverT, -0.08 * jbodCoverT);
      jbodCoverNode.position.copy(jbodCoverRestPos).add(localOff);
      jbodCoverNode.rotation.x = jbodCoverRestRotX - 0.18 * jbodCoverT;
    }

    // 2. Sister-gear in-rack slide-out (+0.26m +Z) & cover teardown / built-in animation scrub
    loadedGears.forEach((entry) => {
      const diff = entry.targetExplodeT - entry.explodeT;
      if (Math.abs(diff) > 0.002) {
        entry.explodeT += diff * Math.min(1, dt * 7.0);
        active = true;
      } else if (entry.explodeT !== entry.targetExplodeT) {
        entry.explodeT = entry.targetExplodeT;
        active = true;
      } else {
        return;
      }

      const t = entry.explodeT;
      entry.group.position.set(entry.restPos.x, entry.restPos.y, entry.restPos.z + 0.26 * t);

      if (entry.mixer && entry.actions.length > 0 && entry.duration > 0) {
        const scrubTime = Math.min(entry.duration - 1e-4, entry.duration * 0.45 * t);
        entry.actions.forEach((act) => {
          act.time = Math.max(0, scrubTime);
        });
        entry.mixer.update(0);
      } else if (entry.topCovers.length > 0) {
        entry.topCovers.forEach(({ node, restPos }) => {
          const lift = worldDeltaToLocal(node, 0, 0.085 * t, 0);
          node.position.copy(restPos).add(lift);
        });
      }
      entry.group.updateMatrixWorld(true);
    });

    return active;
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
    const gearEntry = Array.from(loadedGears.values()).find((g) => g.partKey === partId);
    if (gearEntry) {
      gearEntry.group.visible = Boolean(visible) && activeVariantGearIds.includes(gearEntry.gearId);
    } else {
      const meshes = partMeshes.get(partId) || [];
      meshes.forEach((m) => {
        m.visible = visible;
      });
    }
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

    const nicMats = ledMaterials.get("SM_LED_NIC_Link") || [];
    const busyNet = migrationActive || cephActive || haActive;
    const nicFreq = busyNet ? 24.0 : 5.0 + Math.min(14.0, netGbps * 1.1);
    nicMats.forEach((m, idx) => {
      const pulse = Math.sin(timeSec * nicFreq + idx * 2.1) > -0.15 ? 1.0 : 0.25;
      m.emissive.setHex(migrationActive || haActive ? 0xf97316 : cephActive ? 0x38bdf8 : 0x34d399);
      m.emissiveIntensity = (!serverPowered ? 0.2 : busyNet ? 3.5 : activeVmCount > 0 ? 2.2 : 0.9) * pulse;
    });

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

    const gltfLoader = ensureSharedLoaders();
    fetchGearAlignment(); // kick off alignment JSON fetch in parallel

    gltfLoader.load(
      GLB_URL,
      (gltf) => {
        rootModel = gltf.scene;
        scene.add(rootModel);

        appliedMaxAnisotropy = renderer.capabilities.getMaxAnisotropy();

        rootModel.traverse((obj) => prepareTexturesAndMaterials(obj, true));
        rootModel.updateMatrixWorld(true);
        pve1SlideRoot = rootModel.getObjectByName("PVE1_SlideRoot") || null;

        // Map all 25 canonical PARTS_DATA GLB nodes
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

        // Cache 7 cable layers + blanking panel nodes
        [
          "Cables_Patchcords_Front",
          "Cables_Var_MikroTik",
          "Cables_Var_NGFW",
          "Cables_DAC_25G_100G",
          "Cables_OOB_IPMI_Rear",
          "Cables_SAS4_Multipath",
          "Cables_Power_2N_PE",
          "Rack_Blanking_Panels",
          "Rack_Blanking_U17",
        ].forEach((name) => {
          const n = rootModel.getObjectByName(name);
          if (n) networkLayerNodes.set(name, n);
        });

        // Cache hinged JBOD_Top_Cover
        jbodCoverNode = rootModel.getObjectByName("JBOD_Top_Cover") || null;
        if (jbodCoverNode) {
          jbodCoverRestPos.copy(jbodCoverNode.position);
          jbodCoverRestRotX = jbodCoverNode.rotation.x;
        }

        // Index individual hot-swap bays (SM_NVMe_Bay_0..9 and JBOD_LFF_Slot_0..11)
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
        runtimeBounds.cluster.copy(getWorldBox(partNodes.get("Rack_Cluster_Nodes")));
        runtimeBounds.jbod.copy(getWorldBox(partNodes.get("Rack_JBOD_2U_12Bay")));
        runtimeBounds.ups.copy(getWorldBox(partNodes.get("Rack_UPS_2U")));
        runtimeBounds.pduA.copy(getWorldBox(partNodes.get("Rack_PDU_A_0U")));
        runtimeBounds.pduB.copy(getWorldBox(partNodes.get("Rack_PDU_B_0U")));
        runtimeBounds.cabling.copy(getWorldBox(partNodes.get("Rack_Cabling")));
        runtimeBounds.pve1Seated.copy(getPve1LiveBox());

        // Derive ToR U16 box from Patch Panel U15 (+1U) until CRS518 mounts
        const patchBox = getWorldBox(partNodes.get("Rack_Patch_Panel_1U"));
        if (!patchBox.isEmpty()) {
          runtimeBounds.tor.copy(patchBox);
          runtimeBounds.tor.min.y += 0.04445;
          runtimeBounds.tor.max.y += 0.04445;
        }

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

        applyExplodeNorm(0.0);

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
        if (onError) onError(err);
      }
    );
  }

  return {
    load,
    ensureGearLoaded,
    ensureVariantGearLoaded,
    applyVariantGearVisibility,
    setGearExploded,
    applyNetworkVisibility,
    setJbodCoverOpen,
    getJbodCoverOpen: () => jbodCoverOpen,
    getLoadedGearIds: () => Array.from(loadedGears.keys()),
    updateAnimations,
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
