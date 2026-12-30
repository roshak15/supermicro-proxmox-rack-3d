import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import {
  SYSTEM_META,
  CATEGORY_FILTERS,
  PARTS_DATA,
  BLOCK_DIAGRAM,
  PROXMOX_VMS,
  VIDEO_CHAPTERS,
  GALLERY_RENDERS,
} from "./hardware_data.js";

const GLB_URL = "./assets/supermicro_rack_as1115cs.glb";
const DRACO_DECODER_PATH = "https://www.gstatic.com/draco/versioned/decoders/1.5.7/";

// Frame 1..60 @ 24 fps; Frame 20 = full slide-out on MCP-290-00063-0N rails
const DEFAULT_ANIM_START = 1 / 24;
const DEFAULT_ANIM_END = 60 / 24;
const SLIDE_OUT_PCT = ((20 - 1) / (60 - 1)) * 100; // 32.20339%
const SLIDE_OUT_NORM = SLIDE_OUT_PCT / 100;

const PARTS_BY_ID = new Map(PARTS_DATA.map((p) => [p.id, p]));
const PVE1_PART_IDS = new Set(PARTS_DATA.filter((p) => p.parentFrame === "pve1").map((p) => p.id));

// ==================== DOM REFERENCES ====================
const canvas = document.getElementById("scene-canvas");
const hotspotsLayer = document.getElementById("hotspots-layer");
const loadingOverlay = document.getElementById("loading-overlay");
const loaderTitle = document.getElementById("loader-title");
const progressFill = document.getElementById("progress-fill");
const progressText = document.getElementById("progress-text");
const webglErrorEl = document.getElementById("webgl-error");
const webglErrorMsg = document.getElementById("webgl-error-msg");

const btnModeHardware = document.getElementById("btn-mode-hardware");
const btnModeProxmox = document.getElementById("btn-mode-proxmox");
const btnModeSchematic = document.getElementById("btn-mode-schematic");
const btnModeGallery = document.getElementById("btn-mode-gallery");

const contextPill = document.getElementById("context-pill");
const contextPillText = document.getElementById("context-pill-text");
const btnMobileSheet = document.getElementById("btn-mobile-sheet");
const mobileSheetLabel = document.getElementById("mobile-sheet-label");

const sidebar = document.getElementById("sidebar");
const btnSidebarToggle = document.getElementById("btn-sidebar-toggle");
const btnSidebarClose = document.getElementById("btn-sidebar-close");
const sidebarTabBtns = Array.from(document.querySelectorAll("[data-sidebar-tab]"));
const panelHardware = document.getElementById("panel-hardware");
const panelProxmox = document.getElementById("panel-proxmox");
const tabVmCount = document.getElementById("tab-vm-count");

const detailIndexEl = document.getElementById("detail-index");
const detailCategoryEl = document.getElementById("detail-category");
const detailDimsEl = document.getElementById("detail-dims");
const detailPnEl = document.getElementById("detail-pn");
const detailTitleEl = document.getElementById("detail-title");
const detailDescEl = document.getElementById("detail-desc");
const detailSpecsEl = document.getElementById("detail-specs");
const detailSourceRefEl = document.getElementById("detail-source-ref");
const detailActionsEl = document.getElementById("detail-actions");
const btnFocusPart = document.getElementById("btn-focus-part");
const btnTogglePart = document.getElementById("btn-toggle-part");
const btnOpenSchematicPart = document.getElementById("btn-open-schematic-part");
const btnHideRackSidebar = document.getElementById("btn-hide-rack-sidebar");
const btnShowAll = document.getElementById("btn-show-all");
const partsFiltersEl = document.getElementById("parts-filters");
const partsListEl = document.getElementById("parts-list");

// Proxmox UI
const telVcpuVal = document.getElementById("tel-vcpu-val");
const telVcpuBar = document.getElementById("tel-vcpu-bar");
const telRamVal = document.getElementById("tel-ram-val");
const telRamBar = document.getElementById("tel-ram-bar");
const telIopsVal = document.getElementById("tel-iops-val");
const telNetVal = document.getElementById("tel-net-val");
const telFanVal = document.getElementById("tel-fan-val");
const telTempVal = document.getElementById("tel-temp-val");
const psuCardEl = document.getElementById("psu-card");
const telPsuTotal = document.getElementById("tel-psu-total");
const psu1Box = document.getElementById("psu1-box");
const psu2Box = document.getElementById("psu2-box");
const psu1Dot = document.getElementById("psu1-dot");
const psu2Dot = document.getElementById("psu2-dot");
const telPsu1Val = document.getElementById("tel-psu1-val");
const telPsu2Val = document.getElementById("tel-psu2-val");
const psuFailoverToggle = document.getElementById("psu-failover-toggle");
const psuFailoverNote = document.getElementById("psu-failover-note");
const vmListEl = document.getElementById("vm-list");
const btnAllVms = document.getElementById("btn-all-vms");
const btnLiveMigration = document.getElementById("btn-live-migration");
const btnLiveMigrationText = document.getElementById("btn-live-migration-text");
const migrationStatusEl = document.getElementById("migration-status");
const migrationProgressWrap = document.getElementById("migration-progress-wrap");
const migrationProgressBar = document.getElementById("migration-progress-bar");
const migrationProgressLabel = document.getElementById("migration-progress-label");

// Dock controls
const stageButtons = Array.from(document.querySelectorAll("[data-stage]"));
const explodeSlider = document.getElementById("explode-slider");
const explodeValue = document.getElementById("explode-value");
const camButtons = Array.from(document.querySelectorAll("[data-cam]"));
const btnLabels = document.getElementById("btn-labels");
const btnRackFrame = document.getElementById("btn-rack-frame");
const btnAutorotate = document.getElementById("btn-autorotate");
const btnReset = document.getElementById("btn-reset");

// Modals
const schematicModal = document.getElementById("schematic-modal");
const btnSchematicClose = document.getElementById("btn-schematic-close");
const btnSchematicRefToggle = document.getElementById("btn-schematic-ref-toggle");
const schematicLegendEl = document.getElementById("schematic-legend");
const schematicSvgWrap = document.getElementById("schematic-svg-wrap");
const schematicRefWrap = document.getElementById("schematic-ref-wrap");

const galleryModal = document.getElementById("gallery-modal");
const btnGalleryClose = document.getElementById("btn-gallery-close");
const galleryTabBtns = Array.from(document.querySelectorAll("[data-gallery-tab]"));
const galleryPanels = Array.from(document.querySelectorAll("[data-gallery-panel]"));
const showcaseVideo = document.getElementById("showcase-video");
const turntableVideo = document.getElementById("turntable-video");
const videoChaptersEl = document.getElementById("video-chapters");
const renderPreviewImg = document.getElementById("render-preview-img");
const renderPreviewCaption = document.getElementById("render-preview-caption");
const renderThumbsEl = document.getElementById("render-thumbs");

// ==================== APPLICATION STATE ====================
const state = {
  loaded: false,
  mode: "hardware", // "hardware" | "proxmox"
  sidebarTab: "hardware",
  sidebarOpen: window.innerWidth > 768,
  activeFilter: "all",
  explodeProgress: 0.0,
  targetExplode: 0.0,
  isScrubbingSlider: false,
  selectedPartId: null,
  labelsVisible: true,
  rackFrameVisible: true,
  autoRotate: false,
  proxmoxVisible: false,
  psuFailover: false,
  migration: {
    active: false,
    progress: 0,
    fromHost: "pve1",
    toHost: "pve2",
    startTime: 0,
    durationMs: 3600,
  },
  vms: PROXMOX_VMS.map((v) => ({
    ...v,
    running: v.defaultOn,
    host: v.initialHost,
  })),
  fps: 60,
  loadedNodes: [],
};

// Apply initial mobile sidebar collapse so 3D scene fills 75%+ on phones
function syncSidebarUi() {
  sidebar.classList.toggle("collapsed", !state.sidebarOpen);
  btnMobileSheet.classList.toggle("sheet-open", state.sidebarOpen);
}
syncSidebarUi();

// ==================== THREE.JS INITIALIZATION ====================
const isMobileDevice = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) || window.innerWidth <= 768;

let renderer = null;
let scene = null;
let camera = null;
let controls = null;
let pveOrangeLight = null;

function showWebGLError(message) {
  loadingOverlay.classList.add("done");
  webglErrorEl.classList.remove("hidden");
  if (message) webglErrorMsg.textContent = message;
}

try {
  renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobileDevice ? 1.75 : 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
} catch (err) {
  console.error("WebGL initialization failed:", err);
  showWebGLError("Nepodařilo se spustit WebGL kontext. Otevřete si Cycles rendery, 360° video nebo blokové schéma H13SSW níže.");
}

if (renderer) {
  scene = new THREE.Scene();

  // Soft studio environment map via RoomEnvironment
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;
  scene.environmentIntensity = 0.78;
  pmrem.dispose();

  camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.02, 35);
  camera.position.set(1.25, 1.05, 1.95);

  controls = new OrbitControls(camera, canvas);
  controls.target.set(0, 0.52, 0.05);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.minDistance = 0.22;
  controls.maxDistance = 5.5;
  controls.maxPolarAngle = Math.PI * 0.51;
  controls.autoRotateSpeed = 1.05;
  controls.update();

  // 3-Point Datacenter Studio Lighting
  const hemiLight = new THREE.HemisphereLight(0xd8e9ff, 0x101724, 0.58);
  scene.add(hemiLight);

  const keyLight = new THREE.DirectionalLight(0xfff6eb, 2.35);
  keyLight.position.set(-1.6, 2.6, 2.3);
  keyLight.castShadow = true;
  const shadowRes = isMobileDevice ? 1024 : 2048;
  keyLight.shadow.mapSize.set(shadowRes, shadowRes);
  keyLight.shadow.camera.near = 0.2;
  keyLight.shadow.camera.far = 9.0;
  const sc = 1.45;
  keyLight.shadow.camera.left = -sc;
  keyLight.shadow.camera.right = sc;
  keyLight.shadow.camera.top = sc;
  keyLight.shadow.camera.bottom = -sc;
  keyLight.shadow.bias = -0.0004;
  keyLight.shadow.normalBias = 0.008;
  scene.add(keyLight);

  // Electric cool-blue datacenter rim light
  const rimLight = new THREE.DirectionalLight(0x4ea3ff, 1.65);
  rimLight.position.set(2.1, 1.7, -1.8);
  scene.add(rimLight);

  // Front-right fill to keep interior PCB/DIMMs/NVMe legible
  const fillLight = new THREE.DirectionalLight(0xcbe2ff, 0.85);
  fillLight.position.set(1.8, 1.15, 2.1);
  scene.add(fillLight);

  // Dynamic Proxmox Orange accent light above pve1
  pveOrangeLight = new THREE.PointLight(0xf97316, 0.0, 2.2, 1.8);
  pveOrangeLight.position.set(0, 0.92, 0.72);
  scene.add(pveOrangeLight);

  // Dark datacenter reflective floor + crisp tile grid
  const floorGeo = new THREE.CircleGeometry(3.4, 72);
  floorGeo.rotateX(-Math.PI / 2);
  const floorMat = new THREE.MeshStandardMaterial({
    color: 0x090f1a,
    roughness: 0.28,
    metalness: 0.35,
  });
  const floorMesh = new THREE.Mesh(floorGeo, floorMat);
  floorMesh.position.set(0, -0.002, 0.22);
  floorMesh.receiveShadow = true;
  scene.add(floorMesh);

  const gridHelper = new THREE.GridHelper(4.8, 24, 0x243b59, 0x132033);
  gridHelper.position.set(0, -0.001, 0.22);
  gridHelper.material.transparent = true;
  gridHelper.material.opacity = 0.38;
  scene.add(gridHelper);
}

// ==================== MODEL & ANIMATION STATE ====================
let rootModel = null;
let pve1SlideRoot = null;
let mixer = null;
let animActions = [];
let animStart = DEFAULT_ANIM_START;
let animEnd = DEFAULT_ANIM_END;

const partNodes = new Map();
const partMeshes = new Map();
const partHidden = new Map();
const partRows = new Map();
const hotspotEls = new Map();
const partOriginalEmissive = new WeakMap();

// Dynamic runtime bounding boxes computed after GLB load
const runtimeBounds = {
  rack: new THREE.Box3(),
  tor: new THREE.Box3(),
  cluster: new THREE.Box3(),
  pve1Seated: new THREE.Box3(),
  pve1Slid: new THREE.Box3(),
  pve1Exploded: new THREE.Box3(),
  pve2Anchor: new THREE.Vector3(0, 0.477, 0.39),
};

// Smooth camera tween
let camTween = null;
function easeOutCubic(t) {
  return 1 - Math.pow(1 - t, 3);
}

function adjustPresetForViewport(posArr, targetArr) {
  const aspect = window.innerWidth / Math.max(1, window.innerHeight);
  const pos = new THREE.Vector3(...posArr);
  const target = new THREE.Vector3(...targetArr);
  if (aspect < 0.85) {
    // Portrait phone: back camera out cleanly so rack & slid-out server fit with breathing room
    const factor = THREE.MathUtils.clamp(1.05 / Math.max(aspect, 0.42), 1.28, 1.72);
    const offset = pos.clone().sub(target).multiplyScalar(factor);
    pos.copy(target).add(offset);
  }
  return { pos, target };
}

function tweenCamera(posArr, targetArr, durationMs = 700, applyPortraitAdapt = true) {
  if (!camera || !controls) return;
  const resolved = applyPortraitAdapt
    ? adjustPresetForViewport(posArr, targetArr)
    : { pos: new THREE.Vector3(...posArr), target: new THREE.Vector3(...targetArr) };

  camTween = {
    startPos: camera.position.clone(),
    endPos: resolved.pos,
    startTarget: controls.target.clone(),
    endTarget: resolved.target,
    startTime: performance.now(),
    duration: durationMs,
  };
}

function getWorldBox(obj) {
  const box = new THREE.Box3();
  if (!obj) return box;
  obj.updateWorldMatrix(true, true);
  box.setFromObject(obj);
  return box;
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

// ==================== PROXMOX VE 3D HOLOGRAPHIC LAYER ====================
const proxmoxGroup = new THREE.Group();
proxmoxGroup.name = "ProxmoxVE_Virtualization_Layer";
if (scene) scene.add(proxmoxGroup);

const pveVisuals = {
  slabGroup: null,
  vmScreens: new Map(), // vmId -> { group, screenMat, canvas, ctx, tex, borderMat, baseOffset }
  beams: [], // { vmId, targetPartId, line, mat, pulseMesh, startLocal, curve }
  psuAlertMarker: null,
  migrationGroup: null,
  migrationArcMesh: null,
  migrationPulses: [],
  migrationCurve: null,
  arrivalBarMesh: null,
};

function makePlaqueTexture(title, subtitle, borderColor, badgeBg) {
  const c = document.createElement("canvas");
  c.width = 1024;
  c.height = 176;
  const ctx = c.getContext("2d");

  ctx.fillStyle = "#0b1220";
  ctx.fillRect(0, 0, c.width, c.height);

  ctx.strokeStyle = borderColor;
  ctx.lineWidth = 10;
  ctx.strokeRect(8, 8, c.width - 16, c.height - 16);

  ctx.fillStyle = badgeBg;
  ctx.fillRect(28, 30, 26, c.height - 60);

  ctx.fillStyle = "#ffffff";
  ctx.font = "700 54px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
  ctx.fillText(title, 76, 86);

  ctx.fillStyle = borderColor;
  ctx.font = "600 28px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
  ctx.fillText(subtitle, 78, 134);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = renderer ? Math.min(8, renderer.capabilities.getMaxAnisotropy()) : 4;
  return tex;
}

function drawVmScreenCanvas(ctx, canvasEl, vm) {
  const w = canvasEl.width;
  const h = canvasEl.height;

  ctx.fillStyle = "#0a101b";
  ctx.fillRect(0, 0, w, h);

  // Header bar
  ctx.fillStyle = vm.headerBg;
  ctx.fillRect(0, 0, w, 54);

  ctx.fillStyle = "#ffffff";
  ctx.font = "700 25px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
  ctx.fillText(vm.name, 18, 35);

  // Host pill on top-right
  const hostTxt = `HOST: ${vm.host.toUpperCase()}`;
  const pillW = 148;
  ctx.fillStyle = vm.host === "pve2" ? "#0284c7" : "#0f172a";
  ctx.fillRect(w - pillW - 14, 10, pillW, 34);
  ctx.strokeStyle = vm.host === "pve2" ? "#7dd3fc" : "#fb923c";
  ctx.lineWidth = 2;
  ctx.strokeRect(w - pillW - 14, 10, pillW, 34);
  ctx.fillStyle = "#ffffff";
  ctx.font = "700 17px ui-monospace, Menlo, monospace";
  ctx.fillText(hostTxt, w - pillW - 2, 33);

  // Inner terminal frame
  ctx.fillStyle = "#060b13";
  ctx.fillRect(14, 68, w - 28, h - 84);
  ctx.strokeStyle = "rgba(148,163,184,0.28)";
  ctx.lineWidth = 2;
  ctx.strokeRect(14, 68, w - 28, h - 84);

  // Terminal lines
  ctx.font = "600 20px ui-monospace, SFMono-Regular, Menlo, monospace";
  vm.screenLines.forEach((line, idx) => {
    ctx.fillStyle = line.color;
    ctx.fillText(line.text, 28, 106 + idx * 42);
  });

  // Bottom glowing accent stripe
  ctx.fillStyle = vm.accent;
  ctx.fillRect(0, h - 6, w, 6);
}

function buildProxmox3DLayer() {
  if (!scene) return;

  // 1. Translucent Bevelled Hypervisor Slab (PROXMOX VE 8.3 + KVM/LXC)
  const slabGroup = new THREE.Group();
  const slabGeo = new THREE.BoxGeometry(0.45, 0.018, 0.34);
  const slabMat = new THREE.MeshPhysicalMaterial({
    color: 0x0d1626,
    emissive: 0xe57000,
    emissiveIntensity: 0.14,
    metalness: 0.45,
    roughness: 0.22,
    transparent: true,
    opacity: 0.86,
  });
  const slabMesh = new THREE.Mesh(slabGeo, slabMat);
  slabGroup.add(slabMesh);

  // Glowing Proxmox Orange rim edges
  const edgesGeo = new THREE.EdgesGeometry(slabGeo);
  const edgesMat = new THREE.LineBasicMaterial({ color: 0xf97316, transparent: true, opacity: 0.95 });
  slabGroup.add(new THREE.LineSegments(edgesGeo, edgesMat));

  // Front crisp plaque on slab
  const plaqueTex = makePlaqueTexture(
    "PROXMOX VE 8.3  •  KVM + LXC",
    "ONE SHARED HARDWARE POOL • EPYC SP5 + 12× DDR5 + 10× NVMe Gen5",
    "#f97316",
    "#e57000"
  );
  const plaqueMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(0.43, 0.072),
    new THREE.MeshBasicMaterial({ map: plaqueTex, transparent: true })
  );
  plaqueMesh.position.set(0, 0.011, 0.115);
  plaqueMesh.rotation.x = -Math.PI * 0.42;
  slabGroup.add(plaqueMesh);

  // Subtle holographic grid overlay on top of slab
  const topPlaque = new THREE.Mesh(
    new THREE.PlaneGeometry(0.42, 0.16),
    new THREE.MeshBasicMaterial({ map: plaqueTex, transparent: true, opacity: 0.92 })
  );
  topPlaque.position.set(0, 0.0105, -0.04);
  topPlaque.rotation.x = -Math.PI / 2;
  slabGroup.add(topPlaque);

  proxmoxGroup.add(slabGroup);
  pveVisuals.slabGroup = slabGroup;

  // 2. 4 Illuminated Holographic 3D VM/LXC Monitor Panels in sleek arc
  const screenLayout = [
    { id: "vm101", x: -0.255, y: 0.165, z: 0.06, rotY: 0.24 },
    { id: "vm102", x: -0.088, y: 0.195, z: -0.02, rotY: 0.08 },
    { id: "ct103", x: 0.088, y: 0.195, z: -0.02, rotY: -0.08 },
    { id: "vm104", x: 0.255, y: 0.165, z: 0.06, rotY: -0.24 },
  ];

  screenLayout.forEach((slot) => {
    const vm = state.vms.find((v) => v.id === slot.id);
    if (!vm) return;

    const vmGroup = new THREE.Group();
    vmGroup.userData.vmId = vm.id;

    // Bezel body
    const bezelGeo = new THREE.BoxGeometry(0.162, 0.106, 0.008);
    const bezelMat = new THREE.MeshStandardMaterial({
      color: 0x101827,
      metalness: 0.72,
      roughness: 0.28,
    });
    const bezel = new THREE.Mesh(bezelGeo, bezelMat);
    bezel.userData.vmId = vm.id;
    vmGroup.add(bezel);

    // Glowing accent frame
    const borderMat = new THREE.LineBasicMaterial({ color: new THREE.Color(vm.accent) });
    vmGroup.add(new THREE.LineSegments(new THREE.EdgesGeometry(bezelGeo), borderMat));

    // Crisp CanvasTexture screen face
    const c = document.createElement("canvas");
    c.width = 640;
    c.height = 400;
    const ctx = c.getContext("2d");
    drawVmScreenCanvas(ctx, c, vm);

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer ? Math.min(8, renderer.capabilities.getMaxAnisotropy()) : 4;

    const screenMat = new THREE.MeshBasicMaterial({
      map: tex,
      side: THREE.DoubleSide,
    });
    const screenPlane = new THREE.Mesh(new THREE.PlaneGeometry(0.152, 0.096), screenMat);
    screenPlane.position.z = 0.0046;
    screenPlane.userData.vmId = vm.id;
    vmGroup.add(screenPlane);

    // Rear glow tint so viewing from behind still looks sleek
    const backGlow = new THREE.Mesh(
      new THREE.PlaneGeometry(0.152, 0.096),
      new THREE.MeshBasicMaterial({
        color: new THREE.Color(vm.accent),
        transparent: true,
        opacity: 0.16,
      })
    );
    backGlow.position.z = -0.0046;
    backGlow.rotation.y = Math.PI;
    vmGroup.add(backGlow);

    vmGroup.rotation.y = slot.rotY;
    proxmoxGroup.add(vmGroup);

    pveVisuals.vmScreens.set(vm.id, {
      group: vmGroup,
      screenMat,
      borderMat,
      canvas: c,
      ctx,
      tex,
      slotOffset: new THREE.Vector3(slot.x, slot.y, slot.z),
      slotRotY: slot.rotY,
    });

    // Resource energy beams from each VM down to hardware components (CPU, DDR5, NVMe, AIOM)
    vm.targetParts.forEach((partId, pIdx) => {
      const beamMat = new THREE.LineBasicMaterial({
        color: partId === "SM_PCIe_AIOM_Networking" ? 0x38bdf8 : 0xe57000,
        transparent: true,
        opacity: 0.78,
      });
      const lineGeo = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(),
        new THREE.Vector3(),
        new THREE.Vector3(),
      ]);
      const line = new THREE.Line(lineGeo, beamMat);
      proxmoxGroup.add(line);

      const pulseGeo = new THREE.SphereGeometry(0.0075, 10, 10);
      const pulseMat = new THREE.MeshBasicMaterial({
        color: partId === "SM_PCIe_AIOM_Networking" ? 0x7dd3fc : 0xff922b,
      });
      const pulseMesh = new THREE.Mesh(pulseGeo, pulseMat);
      proxmoxGroup.add(pulseMesh);

      pveVisuals.beams.push({
        vmId: vm.id,
        targetPartId: partId,
        line,
        mat: beamMat,
        pulseMesh,
        phase: (pIdx * 0.27 + vm.vmid * 0.13) % 1,
      });
    });
  });

  // 3. PSU 1 Failover 3D Warning Beacon (hidden unless PSU 1 Failover Test is ON)
  const alertGeo = new THREE.SphereGeometry(0.018, 16, 16);
  const alertMat = new THREE.MeshBasicMaterial({
    color: 0xf59e0b,
    transparent: true,
    opacity: 0.85,
  });
  const psuAlertMarker = new THREE.Mesh(alertGeo, alertMat);
  psuAlertMarker.visible = false;
  scene.add(psuAlertMarker);
  pveVisuals.psuAlertMarker = psuAlertMarker;

  // 4. Live Migration FX Group (Glowing fiber arc pve1 -> ToR U16 -> pve2 U9 + packet stream + arrival bar)
  const migGroup = new THREE.Group();
  migGroup.visible = false;

  const pulseMat = new THREE.MeshBasicMaterial({ color: 0xff8c1a });
  const pulseGeo = new THREE.SphereGeometry(0.015, 12, 12);
  for (let i = 0; i < 8; i++) {
    const pm = new THREE.Mesh(pulseGeo, pulseMat);
    migGroup.add(pm);
    pveVisuals.migrationPulses.push(pm);
  }

  const arrBarGeo = new THREE.BoxGeometry(0.45, 0.046, 0.012);
  const arrBarMat = new THREE.MeshBasicMaterial({
    color: 0x34d399,
    transparent: true,
    opacity: 0.0,
  });
  const arrivalBarMesh = new THREE.Mesh(arrBarGeo, arrBarMat);
  migGroup.add(arrivalBarMesh);
  pveVisuals.arrivalBarMesh = arrivalBarMesh;

  scene.add(migGroup);
  pveVisuals.migrationGroup = migGroup;

  proxmoxGroup.visible = false;
}

function rebuildMigrationCurve(fromHost, toHost) {
  if (!pveVisuals.migrationGroup) return;

  // Remove previous tube if exists
  if (pveVisuals.migrationArcMesh) {
    pveVisuals.migrationGroup.remove(pveVisuals.migrationArcMesh);
    pveVisuals.migrationArcMesh.geometry.dispose();
    pveVisuals.migrationArcMesh.material.dispose();
    pveVisuals.migrationArcMesh = null;
  }

  // Use slid-out bounds when sliding out so the fiber arc lands cleanly on pve1
  const useSlidBounds = state.targetExplode >= 0.25 && !runtimeBounds.pve1Slid.isEmpty();
  const pve1Box = useSlidBounds
    ? runtimeBounds.pve1Slid
    : getWorldBox(pve1SlideRoot || partNodes.get("SM_Chassis_Base"));
  const torBox = getWorldBox(partNodes.get("Rack_ToR_Switch_1U"));

  const pve1Center = new THREE.Vector3();
  pve1Box.getCenter(pve1Center);
  const torCenter = new THREE.Vector3();
  torBox.getCenter(torCenter);

  const pve1Port = new THREE.Vector3(
    pve1Box.min.x + 0.08,
    pve1Center.y,
    Math.min(pve1Box.max.z + 0.01, pve1Center.z + 0.22)
  );
  const torFrontZ = (torBox.isEmpty() ? 0.38 : torBox.max.z) + 0.025;
  const torY = torBox.isEmpty() ? 0.788 : torCenter.y;
  const pve2Pos = runtimeBounds.pve2Anchor.clone();

  const ptsPve1ToPve2 = [
    pve1Port,
    new THREE.Vector3(-0.31, pve1Port.y + 0.07, Math.max(pve1Port.z + 0.05, torFrontZ + 0.06)),
    new THREE.Vector3(-0.32, (pve1Port.y + torY) * 0.5 + 0.04, torFrontZ + 0.06),
    new THREE.Vector3(-0.18, torY, torFrontZ + 0.015),
    new THREE.Vector3(0.0, torY + 0.015, torFrontZ + 0.02),
    new THREE.Vector3(0.18, torY, torFrontZ + 0.015),
    new THREE.Vector3(0.31, (torY + pve2Pos.y) * 0.5, torFrontZ + 0.06),
    new THREE.Vector3(0.24, pve2Pos.y, pve2Pos.z + 0.03),
    new THREE.Vector3(0.12, pve2Pos.y, pve2Pos.z + 0.015),
  ];

  const orderedPts = fromHost === "pve1" ? ptsPve1ToPve2 : [...ptsPve1ToPve2].reverse();
  const curve = new THREE.CatmullRomCurve3(orderedPts);
  pveVisuals.migrationCurve = curve;

  const tubeGeo = new THREE.TubeGeometry(curve, 64, 0.0065, 10, false);
  const tubeMat = new THREE.MeshBasicMaterial({
    color: 0xf97316,
    transparent: true,
    opacity: 0.78,
  });
  const tubeMesh = new THREE.Mesh(tubeGeo, tubeMat);
  pveVisuals.migrationGroup.add(tubeMesh);
  pveVisuals.migrationArcMesh = tubeMesh;

  // Position arrival confirmation bar on destination server
  if (pveVisuals.arrivalBarMesh) {
    if (toHost === "pve2") {
      pveVisuals.arrivalBarMesh.position.set(0, pve2Pos.y, pve2Pos.z + 0.012);
    } else {
      pveVisuals.arrivalBarMesh.position.set(pve1Center.x, pve1Center.y, pve1Box.max.z + 0.012);
    }
  }
}

function refreshVmScreenTexture(vm) {
  const entry = pveVisuals.vmScreens.get(vm.id);
  if (!entry) return;
  drawVmScreenCanvas(entry.ctx, entry.canvas, vm);
  entry.tex.needsUpdate = true;
}

const ACTIVITY_PARTS = [
  { id: "SM_NVMe_Caddies_10x", color: 0x38bdf8, freq: 5.2 },
  { id: "SM_PCIe_AIOM_Networking", color: 0x38bdf8, freq: 6.4 },
  { id: "SM_CPU_EPYC_SP5", color: 0xf97316, freq: 3.1 },
  { id: "SM_DDR5_DIMMs_12x", color: 0xa78bfa, freq: 3.8 },
];
let activityGlowWasActive = false;

function updateProxmox3DLayer(timeSec) {
  if (!rootModel || !pveVisuals.slabGroup) return;

  const anyVmRunning = state.vms.some((v) => v.running);
  const activeOnPve1Count = state.vms.filter((v) => v.running && v.host === "pve1").length;
  const shouldShow = state.proxmoxVisible && anyVmRunning;
  proxmoxGroup.visible = shouldShow;

  // Update PSU 1 failover 3D alert beacon regardless of Proxmox layer visibility
  if (pveVisuals.psuAlertMarker) {
    const psuCenter = getPartWorldCenter("SM_PSU_Redundant_2x");
    if (state.psuFailover && psuCenter && !partHidden.get("SM_PSU_Redundant_2x")) {
      pveVisuals.psuAlertMarker.visible = true;
      pveVisuals.psuAlertMarker.position.set(psuCenter.x - 0.025, psuCenter.y + 0.032, psuCenter.z);
      const pulse = 0.85 + 0.35 * Math.sin(timeSec * 8.0);
      pveVisuals.psuAlertMarker.scale.setScalar(pulse);
    } else {
      pveVisuals.psuAlertMarker.visible = false;
    }
  }

  // Subtle reactive NVMe / AIOM / CPU / DDR5 hardware activity glow when VMs run on pve1
  if (shouldShow && activeOnPve1Count > 0) {
    activityGlowWasActive = true;
    const loadBoost = Math.min(1, activeOnPve1Count / 4);
    ACTIVITY_PARTS.forEach((ap) => {
      if (state.selectedPartId === ap.id) return;
      const meshes = partMeshes.get(ap.id) || [];
      const pulse = (0.06 + 0.12 * loadBoost) * (0.55 + 0.45 * Math.sin(timeSec * ap.freq));
      meshes.forEach((m) => applyMeshEmissive(m, ap.color, pulse));
    });
  } else if (activityGlowWasActive) {
    activityGlowWasActive = false;
    updateAllPartHighlights();
  }

  if (pveOrangeLight) {
    pveOrangeLight.intensity = shouldShow ? 1.8 + 0.4 * Math.sin(timeSec * 2.5) : 0.0;
  }

  if (!shouldShow) {
    if (pveVisuals.migrationGroup) pveVisuals.migrationGroup.visible = false;
    return;
  }

  // Anchor dynamically above live PVE1 bounding box!
  const pve1Box = getWorldBox(pve1SlideRoot || partNodes.get("SM_Chassis_Base"));
  const pve1Center = new THREE.Vector3();
  pve1Box.getCenter(pve1Center);

  // Slab sits cleanly above pve1 (respecting top cover lift during explode!)
  const slabAnchor = new THREE.Vector3(
    pve1Center.x,
    Math.max(pve1Box.max.y + 0.095, 0.72),
    pve1Center.z
  );
  pveVisuals.slabGroup.position.copy(slabAnchor);
  if (pveOrangeLight) {
    pveOrangeLight.position.set(slabAnchor.x, slabAnchor.y + 0.14, slabAnchor.z + 0.06);
  }

  // Update Live Migration animation progress
  if (state.migration.active) {
    const elapsed = performance.now() - state.migration.startTime;
    const rawT = THREE.MathUtils.clamp(elapsed / state.migration.durationMs, 0, 1);
    state.migration.progress = rawT;

    const pct = Math.round(rawT * 100);
    migrationProgressBar.style.width = `${pct}%`;
    if (rawT < 0.35) {
      migrationProgressLabel.textContent = `1/3 Pre-copy RAM stránek (32 GB) přes 25GbE ToR U16… ${pct} %`;
    } else if (rawT < 0.78) {
      migrationProgressLabel.textContent = `2/3 Iterativní synchronizace dirty pages na ${state.migration.toHost}… ${pct} %`;
    } else if (rawT < 1.0) {
      migrationProgressLabel.textContent = `3/3 Atomické přepnutí CPU stavu na ${state.migration.toHost} (0 ms výpadek)… ${pct} %`;
    }

    if (pveVisuals.migrationGroup && pveVisuals.migrationCurve) {
      pveVisuals.migrationGroup.visible = true;
      pveVisuals.migrationPulses.forEach((pm, idx) => {
        const u = (timeSec * 0.72 + idx / pveVisuals.migrationPulses.length) % 1;
        pm.position.copy(pveVisuals.migrationCurve.getPointAt(u));
        const sc = 0.8 + 0.45 * Math.sin(timeSec * 10 + idx);
        pm.scale.setScalar(sc);
      });
      if (pveVisuals.arrivalBarMesh) {
        const arrivalAlpha = rawT > 0.72 ? Math.sin(((rawT - 0.72) / 0.28) * Math.PI) * 0.85 : 0;
        pveVisuals.arrivalBarMesh.material.opacity = arrivalAlpha;
      }
    }

    if (rawT >= 1.0) {
      finishLiveMigration();
    }
  } else if (pveVisuals.migrationGroup) {
    pveVisuals.migrationGroup.visible = false;
  }

  // Position all 4 VM holographic screens
  const pve2HomePos = new THREE.Vector3(
    runtimeBounds.pve2Anchor.x + 0.22,
    runtimeBounds.pve2Anchor.y + 0.085,
    runtimeBounds.pve2Anchor.z + 0.14
  );

  state.vms.forEach((vm, idx) => {
    const entry = pveVisuals.vmScreens.get(vm.id);
    if (!entry) return;
    entry.group.visible = vm.running;
    if (!vm.running) return;

    const bob = Math.sin(timeSec * 2.1 + idx * 1.4) * 0.008;
    const pve1Pos = slabAnchor.clone().add(entry.slotOffset);
    pve1Pos.y += bob;

    if (vm.id === "vm101") {
      if (state.migration.active) {
        const ease = easeOutCubic(state.migration.progress);
        const fromPos = state.migration.fromHost === "pve1" ? pve1Pos : pve2HomePos;
        const toPos = state.migration.toHost === "pve2" ? pve2HomePos : pve1Pos;
        const flyPos = fromPos.clone().lerp(toPos, ease);
        flyPos.y += Math.sin(ease * Math.PI) * 0.18; // Graceful arc over rack
        entry.group.position.copy(flyPos);
        entry.group.rotation.y = THREE.MathUtils.lerp(
          state.migration.fromHost === "pve1" ? entry.slotRotY : -0.18,
          state.migration.toHost === "pve2" ? -0.18 : entry.slotRotY,
          ease
        );
      } else if (vm.host === "pve2") {
        entry.group.position.copy(pve2HomePos).add(new THREE.Vector3(0, bob, 0));
        entry.group.rotation.y = -0.18;
      } else {
        entry.group.position.copy(pve1Pos);
        entry.group.rotation.y = entry.slotRotY;
      }
    } else {
      entry.group.position.copy(pve1Pos);
      entry.group.rotation.y = entry.slotRotY;
    }
  });

  // Update glowing resource beams & traveling light pulses from VMs -> Slab -> Real 3D Hardware Parts
  pveVisuals.beams.forEach((b) => {
    const vm = state.vms.find((v) => v.id === b.vmId);
    const vmEntry = pveVisuals.vmScreens.get(b.vmId);
    const showBeam = Boolean(vm && vm.running && vm.host === "pve1" && !(state.migration.active && vm.id === "vm101"));
    b.line.visible = showBeam;
    b.pulseMesh.visible = showBeam;
    if (!showBeam || !vmEntry) return;

    const targetCenter = getPartWorldCenter(b.targetPartId) || pve1Center;
    const pStart = vmEntry.group.position.clone().add(new THREE.Vector3(0, -0.055, 0));
    const pMid = new THREE.Vector3(
      THREE.MathUtils.lerp(pStart.x, targetCenter.x, 0.45),
      slabAnchor.y - 0.008,
      THREE.MathUtils.lerp(pStart.z, targetCenter.z, 0.45)
    );
    const pEnd = targetCenter.clone();

    const posAttr = b.line.geometry.attributes.position;
    posAttr.setXYZ(0, pStart.x, pStart.y, pStart.z);
    posAttr.setXYZ(1, pMid.x, pMid.y, pMid.z);
    posAttr.setXYZ(2, pEnd.x, pEnd.y, pEnd.z);
    posAttr.needsUpdate = true;

    // Traveling glowing pulse sphere along the 2-segment beam
    const u = (timeSec * 0.65 + b.phase) % 1;
    if (u < 0.5) {
      b.pulseMesh.position.lerpVectors(pStart, pMid, u * 2);
    } else {
      b.pulseMesh.position.lerpVectors(pMid, pEnd, (u - 0.5) * 2);
    }
  });
}

// ==================== CAMERA PRESETS (COMPUTED FROM RUNTIME BOUNDS) ====================
function getCameraPreset(name) {
  const rackCenter = new THREE.Vector3(0, 0.5, 0);
  if (!runtimeBounds.rack.isEmpty()) runtimeBounds.rack.getCenter(rackCenter);

  const pve1Box = getWorldBox(pve1SlideRoot || partNodes.get("SM_Chassis_Base"));
  const pve1Center = new THREE.Vector3(0, 0.566, 0.7);
  if (!pve1Box.isEmpty()) pve1Box.getCenter(pve1Center);

  const pve1SlidCenter = new THREE.Vector3(0, 0.57, 0.71);
  if (!runtimeBounds.pve1Slid.isEmpty()) runtimeBounds.pve1Slid.getCenter(pve1SlidCenter);

  switch (name) {
    case "rack":
      return {
        pos: [rackCenter.x - 1.15, rackCenter.y + 0.52, rackCenter.z + 1.88],
        target: [rackCenter.x, rackCenter.y + 0.02, rackCenter.z + 0.06],
      };
    case "pve1":
      return {
        pos: [pve1SlidCenter.x - 0.62, pve1SlidCenter.y + 0.44, pve1SlidCenter.z + 0.88],
        target: [pve1SlidCenter.x, pve1SlidCenter.y + 0.03, pve1SlidCenter.z],
      };
    case "front":
      return {
        pos: [pve1Center.x + 0.14, pve1Center.y + 0.16, pve1Box.max.z + 0.62],
        target: [pve1Center.x, pve1Center.y, pve1Box.max.z - 0.05],
      };
    case "board":
      return {
        pos: [pve1SlidCenter.x - 0.68, pve1SlidCenter.y + 0.28, pve1SlidCenter.z + 0.88],
        target: [pve1SlidCenter.x - 0.02, pve1SlidCenter.y + 0.11, pve1SlidCenter.z - 0.02],
      };
    case "rear":
      return {
        pos: [pve1SlidCenter.x + 0.56, pve1SlidCenter.y + 0.24, pve1SlidCenter.z - 0.72],
        target: [pve1SlidCenter.x + 0.02, pve1SlidCenter.y + 0.03, pve1SlidCenter.z - 0.16],
      };
    case "top":
      return {
        pos: [pve1SlidCenter.x, pve1SlidCenter.y + 1.05, pve1SlidCenter.z + 0.26],
        target: [pve1SlidCenter.x, pve1SlidCenter.y + 0.04, pve1SlidCenter.z - 0.02],
      };
    case "proxmox":
      return {
        pos: [pve1SlidCenter.x - 0.72, pve1SlidCenter.y + 0.46, pve1SlidCenter.z + 1.24],
        target: [pve1SlidCenter.x + 0.02, pve1SlidCenter.y + 0.12, pve1SlidCenter.z - 0.08],
      };
    default:
      return {
        pos: [rackCenter.x - 1.15, rackCenter.y + 0.52, rackCenter.z + 1.88],
        target: [rackCenter.x, rackCenter.y, rackCenter.z],
      };
  }
}

function setCameraPreset(name) {
  camButtons.forEach((btn) => btn.classList.toggle("active", btn.dataset.cam === name));

  // Automatically bring server into ideal physical state for inspection presets
  if (name === "board" && state.targetExplode < 0.85) {
    setTargetExplode(100);
  } else if ((name === "pve1" || name === "rear" || name === "top") && state.targetExplode < 0.25) {
    setTargetExplode(SLIDE_OUT_PCT);
  } else if (name === "proxmox") {
    if (state.targetExplode < 0.25) setTargetExplode(SLIDE_OUT_PCT);
    state.proxmoxVisible = true;
    updateContextPill();
  }

  const preset = getCameraPreset(name);
  tweenCamera(preset.pos, preset.target, 720, true);
}

// ==================== ANIMATION SCRUBBING ====================
function applyExplode(value01, syncSlider = true) {
  state.explodeProgress = THREE.MathUtils.clamp(value01, 0, 1);

  if (mixer && animActions.length > 0) {
    const t = THREE.MathUtils.lerp(animStart, animEnd, state.explodeProgress);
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

  const pct = Math.round(state.explodeProgress * 100);
  if (syncSlider && !state.isScrubbingSlider) {
    explodeSlider.value = String((state.explodeProgress * 100).toFixed(1));
  }
  explodeValue.textContent = `${pct} %`;

  // Highlight active stage preset button
  stageButtons.forEach((btn) => {
    const stageVal = Number(btn.dataset.stage);
    const isActive =
      (stageVal === 0 && pct <= 5) ||
      (stageVal > 20 && stageVal < 50 && pct >= 26 && pct <= 40) ||
      (stageVal === 100 && pct >= 95);
    btn.classList.toggle("active", isActive);
  });

  updateContextPill();
}

function setTargetExplode(pct, immediate = false) {
  const norm = THREE.MathUtils.clamp(pct / 100, 0, 1);
  state.targetExplode = norm;
  if (immediate) {
    applyExplode(norm, true);
  }
}

// ==================== CONTEXT PILL ====================
function updateContextPill() {
  if (state.migration.active) {
    contextPill.classList.remove("hidden");
    contextPill.classList.add("proxmox-live");
    contextPillText.innerHTML = `⚡ Probíhá Live Migration <strong>VM 101</strong> (${state.migration.fromHost} → ${state.migration.toHost}) přes 25GbE ToR…`;
    return;
  }

  if (state.mode === "proxmox") {
    const runningCount = state.vms.filter((v) => v.running).length;
    contextPill.classList.remove("hidden");
    contextPill.classList.add("proxmox-live");
    const vm101 = state.vms.find((v) => v.id === "vm101");
    contextPillText.innerHTML = `Proxmox VE 8.3 aktivní • <strong>${runningCount}/4</strong> VM online • VM 101 na <strong>${vm101?.host || "pve1"}</strong>`;
    return;
  }

  contextPill.classList.remove("proxmox-live");
  if (state.explodeProgress < 0.14) {
    contextPill.classList.remove("hidden");
    contextPillText.innerHTML = `Klikněte na server <strong>pve1 (U11)</strong> pro vysunutí z racku →`;
  } else if (state.explodeProgress < 0.65) {
    contextPill.classList.remove("hidden");
    contextPillText.innerHTML = `Server <strong>pve1</strong> vysunutý • Klikněte pro <strong>Exploded View (100 %)</strong>`;
  } else {
    contextPill.classList.add("hidden");
  }
}

contextPill.addEventListener("click", () => {
  if (state.migration.active) return;
  if (state.mode === "proxmox") {
    triggerLiveMigration();
    return;
  }
  if (state.explodeProgress < 0.14) {
    slideOutPve1Hero();
  } else if (state.explodeProgress < 0.65) {
    setTargetExplode(100);
    setCameraPreset("board");
  }
});

function slideOutPve1Hero() {
  setTargetExplode(SLIDE_OUT_PCT);
  selectPart("SM_Chassis_Base", false);
  const preset = getCameraPreset("pve1");
  tweenCamera(preset.pos, preset.target, 760, true);
  camButtons.forEach((b) => b.classList.toggle("active", b.dataset.cam === "pve1"));
}

// ==================== PART HIGHLIGHT, SELECTION & VISIBILITY ====================
function applyMeshEmissive(mesh, hexColor, intensity) {
  const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  mats.forEach((m) => {
    if (!m || !("emissive" in m)) return;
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

function updateAllPartHighlights() {
  PARTS_DATA.forEach((part) => {
    const meshes = partMeshes.get(part.id) || [];
    const isSelected = part.id === state.selectedPartId;
    meshes.forEach((m) => {
      if (isSelected) {
        applyMeshEmissive(m, state.mode === "proxmox" ? 0xf97316 : 0x38bdf8, 0.36);
      } else {
        applyMeshEmissive(m, null, 0);
      }
    });
  });
}

function focusPart(partId) {
  const node = partNodes.get(partId);
  if (!node || !camera || !controls) return;
  const box = getWorldBox(node);
  if (box.isEmpty()) return;

  const center = new THREE.Vector3();
  const size = new THREE.Vector3();
  box.getCenter(center);
  box.getSize(size);

  const radius = Math.max(size.length() * 0.5, 0.14);
  const dist = THREE.MathUtils.clamp(radius * 2.55, 0.34, 1.85);
  const dir = new THREE.Vector3(-0.55, 0.52, 0.85).normalize();
  const camPos = center.clone().addScaledVector(dir, dist);

  tweenCamera([camPos.x, camPos.y, camPos.z], [center.x, center.y, center.z], 650, true);
}

function selectPart(partId, shouldFocus = false) {
  const part = PARTS_BY_ID.get(partId);
  if (!part) return;

  state.selectedPartId = partId;
  updateAllPartHighlights();

  // Update detail card
  detailIndexEl.textContent = String(part.num);
  detailCategoryEl.textContent = part.categoryLabel;
  detailDimsEl.textContent = `${part.dimensionsMm[0]}×${part.dimensionsMm[1]}×${part.dimensionsMm[2]} mm`;
  detailPnEl.textContent = part.partNumber;
  detailTitleEl.textContent = part.title;
  detailDescEl.textContent = part.desc;
  detailSourceRefEl.textContent = `Dokumentace: ${part.sourceRef}`;

  detailSpecsEl.innerHTML = "";
  part.specs.forEach((s) => {
    const li = document.createElement("li");
    li.textContent = s;
    detailSpecsEl.appendChild(li);
  });

  detailActionsEl.classList.remove("hidden");
  btnTogglePart.textContent = partHidden.get(partId) ? "Zobrazit díl" : "Skrýt díl";

  // Update mobile trigger label so user sees selection even with sheet collapsed
  mobileSheetLabel.textContent = `#${part.num} ${part.title.split(" ").slice(0, 2).join(" ")}`;

  // Highlight active row & hotspot
  partRows.forEach((row, id) => row.classList.toggle("active", id === partId));
  hotspotEls.forEach((el, id) => el.classList.toggle("active", id === partId));

  // Bidirectional sync with H13SSW SVG Block Diagram
  syncSchematicActiveHighlight();

  // Ensure row is visible if sidebar is open on hardware tab
  const activeRow = partRows.get(partId);
  if (activeRow && state.sidebarOpen && state.sidebarTab === "hardware") {
    activeRow.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  if (shouldFocus) {
    // Auto slide/explode if internal server component is currently buried
    if (part.minExplodeToInspect > 0 && state.targetExplode * 100 < part.minExplodeToInspect - 5) {
      setTargetExplode(part.minExplodeToInspect);
      setTimeout(() => focusPart(partId), 260);
    } else {
      focusPart(partId);
    }
  }
}

function setPartVisibility(partId, visible) {
  partHidden.set(partId, !visible);
  const meshes = partMeshes.get(partId) || [];
  meshes.forEach((m) => {
    m.visible = visible;
  });

  const row = partRows.get(partId);
  if (row) {
    row.classList.toggle("dimmed", !visible);
    const eyeBtn = row.querySelector(".btn-eye");
    if (eyeBtn) eyeBtn.textContent = visible ? "👁" : "🚫";
  }
  hotspotEls.get(partId)?.classList.toggle("dimmed", !visible);

  if (partId === "Rack_Cabinet_18U") {
    state.rackFrameVisible = visible;
    btnRackFrame.classList.toggle("active", visible);
    btnRackFrame.setAttribute("aria-pressed", String(visible));
    btnHideRackSidebar.textContent = visible ? "Skrýt rám racku" : "Zobrazit rám racku";
  }

  if (state.selectedPartId === partId) {
    btnTogglePart.textContent = visible ? "Skrýt díl" : "Zobrazit díl";
  }
}

function togglePartVisibility(partId) {
  const isCurrentlyHidden = Boolean(partHidden.get(partId));
  setPartVisibility(partId, isCurrentlyHidden);
}

function showAllParts() {
  PARTS_DATA.forEach((p) => setPartVisibility(p.id, true));
}

// ==================== BUILD PARTS LIST, FILTERS & 3D HOTSPOTS ====================
function buildPartsUI() {
  // Category filter pills
  CATEGORY_FILTERS.forEach((flt) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `filter-pill${flt.key === "all" ? " active" : ""}`;
    btn.textContent = flt.label;
    btn.dataset.filter = flt.key;
    btn.addEventListener("click", () => {
      state.activeFilter = flt.key;
      partsFiltersEl.querySelectorAll(".filter-pill").forEach((el) => {
        el.classList.toggle("active", el.dataset.filter === flt.key);
      });
      PARTS_DATA.forEach((p) => {
        const row = partRows.get(p.id);
        if (!row) return;
        const show = flt.key === "all" || p.filterGroup === flt.key;
        row.classList.toggle("hidden", !show);
      });
    });
    partsFiltersEl.appendChild(btn);
  });

  // 18 parts rows + 3D hotspots
  PARTS_DATA.forEach((part) => {
    partHidden.set(part.id, false);

    const row = document.createElement("div");
    row.className = "part-row";
    row.setAttribute("role", "listitem");
    row.dataset.partId = part.id;
    row.innerHTML = `
      <span class="part-num">${part.num}</span>
      <span class="part-meta">
        <span class="part-name">${part.title}</span>
        <span class="part-sub">${part.partNumber}</span>
      </span>
      <button class="btn-eye" type="button" title="Skrýt / zobrazit díl" aria-label="Přepnout viditelnost dílu ${part.title}">👁</button>
    `;
    row.addEventListener("click", (e) => {
      if (e.target.closest(".btn-eye")) return;
      selectPart(part.id, true);
      if (window.innerWidth <= 768) {
        state.sidebarOpen = false;
        syncSidebarUi();
      }
    });
    row.querySelector(".btn-eye").addEventListener("click", (e) => {
      e.stopPropagation();
      togglePartVisibility(part.id);
    });
    partsListEl.appendChild(row);
    partRows.set(part.id, row);

    // 3D Hotspot Pin
    const hs = document.createElement("button");
    hs.type = "button";
    hs.className = "hotspot hidden-pin";
    hs.dataset.partId = part.id;
    hs.innerHTML = `
      <span class="hotspot-dot">${part.num}</span>
      <span class="hotspot-label">${part.title}</span>
    `;
    hs.addEventListener("click", (e) => {
      e.stopPropagation();
      if (PVE1_PART_IDS.has(part.id) && state.explodeProgress < 0.14) {
        slideOutPve1Hero();
        return;
      }
      selectPart(part.id, true);
    });
    hotspotsLayer.appendChild(hs);
    hotspotEls.set(part.id, hs);
  });
}

// ==================== PROXMOX VE UI & TELEMETRY ====================
function renderProxmoxUI() {
  vmListEl.innerHTML = "";

  state.vms.forEach((vm) => {
    const card = document.createElement("div");
    const isMigrated = vm.host === "pve2";
    card.className = `vm-card${vm.running ? " running" : ""}${isMigrated ? " migrated-pve2" : ""}`;
    card.dataset.vmId = vm.id;

    card.innerHTML = `
      <div class="vm-top">
        <div class="vm-identity">
          <span class="vm-status-dot" aria-hidden="true"></span>
          <div class="vm-title-wrap">
            <span class="vm-name">${vm.name}</span>
            <span class="vm-os">
              ${vm.os}
              <span class="vm-host-pill${isMigrated ? " on-pve2" : ""}">${vm.host}</span>
            </span>
          </div>
        </div>
        <button class="btn-vm-power${vm.running ? " on" : ""}" type="button" aria-pressed="${vm.running}">
          ${vm.running ? "ON" : "OFF"}
        </button>
      </div>
      <div class="vm-meta-row">
        <span class="vm-chip">${vm.vcpu} vCPU</span>
        <span class="vm-chip">${vm.ramGb} GB DDR5</span>
        <span class="vm-chip">${vm.storage}</span>
        <span class="vm-chip">${vm.netGbps.toFixed(1)} Gbps</span>
      </div>
      <div class="vm-services">Služby: ${vm.services}</div>
    `;

    card.querySelector(".btn-vm-power").addEventListener("click", () => {
      toggleVm(vm.id);
    });
    vmListEl.appendChild(card);
  });

  updateTelemetry();
}

function updateTelemetry() {
  const cap = SYSTEM_META.hostCapacity;
  const activeOnPve1 = state.vms.filter((v) => v.running && v.host === "pve1");
  const totalRunning = state.vms.filter((v) => v.running).length;

  const usedVcpu = activeOnPve1.reduce((acc, v) => acc + v.vcpu, 0);
  const usedRam = activeOnPve1.reduce((acc, v) => acc + v.ramGb, 0);
  const usedIops = activeOnPve1.reduce((acc, v) => acc + v.iopsK, 0);
  const usedNet = activeOnPve1.reduce((acc, v) => acc + v.netGbps, 0);
  const vmWatts = activeOnPve1.reduce((acc, v) => acc + v.watts, 0);

  const totalWatts = cap.idleWatts + vmWatts;
  const loadRatio = Math.min(1, usedVcpu / cap.totalVcpu);
  const fanRpm = Math.round(cap.baseFanRpm + loadRatio * 7400 + (state.psuFailover ? 1400 : 0));
  const cpuTemp = Math.round(cap.baseTempC + loadRatio * 34 + (state.psuFailover ? 3 : 0));

  telVcpuVal.textContent = `${usedVcpu} / ${cap.totalVcpu} vCPU`;
  telVcpuBar.style.width = `${Math.round((usedVcpu / cap.totalVcpu) * 100)}%`;

  telRamVal.textContent = `${usedRam} / ${cap.totalRamGb} GB`;
  telRamBar.style.width = `${Math.round((usedRam / cap.totalRamGb) * 100)}%`;

  telIopsVal.textContent = `${usedIops}k IOPS`;
  telNetVal.textContent = `${usedNet.toFixed(1).replace(".", ",")} Gbps`;
  telFanVal.textContent = `${fanRpm.toLocaleString("cs-CZ")} RPM`;
  telTempVal.textContent = `${cpuTemp} °C`;

  telPsuTotal.textContent = `${totalWatts} W`;
  tabVmCount.textContent = `${totalRunning}/${state.vms.length}`;
  btnAllVms.textContent = totalRunning === state.vms.length ? "Vypnout vše" : "Zapnout vše";

  if (state.psuFailover) {
    psuCardEl.classList.add("failover-active");
    psu1Box.classList.add("fault");
    psu2Box.classList.add("boost");
    psu1Dot.className = "psu-dot fault";
    psu2Dot.className = "psu-dot warn";
    telPsu1Val.textContent = "0 W (FAULT)";
    telPsu2Val.textContent = `${totalWatts} W (100%)`;
    psuFailoverNote.textContent = "PSU 1 odpojen — PSU 2 převzal 100 % zátěže (0 ms výpadek!)";
  } else {
    psuCardEl.classList.remove("failover-active");
    psu1Box.classList.remove("fault");
    psu2Box.classList.remove("boost");
    psu1Dot.className = "psu-dot ok";
    psu2Dot.className = "psu-dot ok";
    const w1 = Math.ceil(totalWatts / 2);
    const w2 = Math.floor(totalWatts / 2);
    telPsu1Val.textContent = `${w1} W`;
    telPsu2Val.textContent = `${w2} W`;
    psuFailoverNote.textContent = "1+1 aktivní sdílení zátěže (50 / 50 %)";
  }

  // Update Live Migration button copy
  const vm101 = state.vms.find((v) => v.id === "vm101");
  if (vm101 && !state.migration.active) {
    if (vm101.host === "pve1") {
      btnLiveMigrationText.textContent = "Live Migration (pve1 → pve2)";
      migrationStatusEl.innerHTML =
        "Přenese běžící <strong>VM 101 • docker-host</strong> přes 25GbE ToR switch (U16) na uzel <strong>pve2 (U9)</strong> bez výpadku.";
    } else {
      btnLiveMigrationText.textContent = "Live Migration (pve2 → pve1)";
      migrationStatusEl.innerHTML =
        "<strong>VM 101 • docker-host</strong> aktuálně běží na <strong>pve2 (U9)</strong>. Kliknutím jej přenesete zpět na <strong>pve1 (U11)</strong>.";
    }
  }

  updateContextPill();
}

function toggleVm(vmId, forceState = null) {
  const vm = state.vms.find((v) => v.id === vmId);
  if (!vm) return;
  vm.running = forceState !== null ? Boolean(forceState) : !vm.running;

  if (vm.running) {
    state.proxmoxVisible = true;
    if (state.targetExplode < 0.25) {
      setTargetExplode(SLIDE_OUT_PCT);
    }
  }
  refreshVmScreenTexture(vm);
  renderProxmoxUI();
}

function triggerLiveMigration() {
  if (state.migration.active) return;
  const vm101 = state.vms.find((v) => v.id === "vm101");
  if (!vm101) return;

  // Ensure VM 101 is running and Proxmox 3D layer + slid-out server are visible
  if (!vm101.running) {
    vm101.running = true;
    refreshVmScreenTexture(vm101);
  }
  state.proxmoxVisible = true;
  if (state.targetExplode < 0.25) {
    setTargetExplode(SLIDE_OUT_PCT);
  }

  const fromHost = vm101.host;
  const toHost = fromHost === "pve1" ? "pve2" : "pve1";

  state.migration.active = true;
  state.migration.progress = 0;
  state.migration.fromHost = fromHost;
  state.migration.toHost = toHost;
  state.migration.startTime = performance.now();

  btnLiveMigration.disabled = true;
  btnLiveMigrationText.textContent = `Migruji VM 101 (${fromHost} → ${toHost})…`;
  migrationProgressWrap.classList.remove("hidden");
  migrationProgressBar.style.width = "0%";

  // Close mobile bottom sheet so user sees full 3D migration animation cleanly
  if (window.innerWidth <= 768) {
    state.sidebarOpen = false;
    syncSidebarUi();
  }

  // Frame pve1 + ToR U16 + pve2 cleanly
  setCameraPreset("proxmox");
  rebuildMigrationCurve(fromHost, toHost);
  updateContextPill();
}

function finishLiveMigration() {
  const vm101 = state.vms.find((v) => v.id === "vm101");
  if (vm101) {
    vm101.host = state.migration.toHost;
    refreshVmScreenTexture(vm101);
  }

  state.migration.active = false;
  state.migration.progress = 1;
  btnLiveMigration.disabled = false;
  migrationProgressLabel.textContent = `Hotovo! VM 101 přenesen na ${state.migration.toHost} (0 ms výpadek).`;
  setTimeout(() => {
    if (!state.migration.active) {
      migrationProgressWrap.classList.add("hidden");
    }
  }, 2400);

  renderProxmoxUI();
}

// ==================== INTERACTIVE SVG H13SSW BLOCK DIAGRAM ====================
const SVG_NS = "http://www.w3.org/2000/svg";
const svgBlockEls = new Map();

function buildSchematicSVG() {
  // Legend
  schematicLegendEl.innerHTML = "";
  Object.entries(BLOCK_DIAGRAM.busStyles).forEach(([, cfg]) => {
    const item = document.createElement("span");
    item.className = "legend-item";
    item.innerHTML = `<span class="legend-swatch" style="background:${cfg.color}"></span>${cfg.label}`;
    schematicLegendEl.appendChild(item);
  });

  const { width, height } = BLOCK_DIAGRAM.viewBox;
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Interaktivní blokové schéma základní desky Supermicro H13SSW");

  // Subtle architectural zone frames
  const zones = [
    { x: 10, y: 8, w: 1140, h: 86, title: "RACK 25GbE CLUSTER FABRIC & ZADNÍ I/O", stroke: "rgba(249,115,22,0.28)" },
    { x: 10, y: 104, w: 1140, h: 444, title: "ZÁKLADNÍ DESKA SUPERMICRO H13SSW (312,16 × 340,36 mm • SOCKET SP5)", stroke: "rgba(56,189,248,0.28)" },
    { x: 260, y: 554, w: 640, h: 156, title: "PŘEDNÍ ÚLOŽNÁ ZÓNA — BPN-NVME5-LB16A-S10 & 10× 2,5\" HOT-SWAP", stroke: "rgba(34,211,238,0.3)" },
  ];

  zones.forEach((z) => {
    const rect = document.createElementNS(SVG_NS, "rect");
    rect.setAttribute("x", String(z.x));
    rect.setAttribute("y", String(z.y));
    rect.setAttribute("width", String(z.w));
    rect.setAttribute("height", String(z.h));
    rect.setAttribute("rx", "12");
    rect.setAttribute("fill", "rgba(15, 23, 42, 0.42)");
    rect.setAttribute("stroke", z.stroke);
    rect.setAttribute("stroke-dasharray", "5 4");
    svg.appendChild(rect);

    const lbl = document.createElementNS(SVG_NS, "text");
    lbl.setAttribute("x", String(z.x + 12));
    lbl.setAttribute("y", String(z.y + 15));
    lbl.setAttribute("fill", "rgba(148,163,184,0.65)");
    lbl.setAttribute("font-size", "9.5");
    lbl.setAttribute("font-weight", "700");
    lbl.setAttribute("letter-spacing", "0.06em");
    lbl.textContent = z.title;
    svg.appendChild(lbl);
  });

  const nodesById = new Map(BLOCK_DIAGRAM.nodes.map((n) => [n.id, n]));

  // Draw Edges first (behind blocks)
  const edgesGroup = document.createElementNS(SVG_NS, "g");
  BLOCK_DIAGRAM.edges.forEach((edge) => {
    const a = nodesById.get(edge.from);
    const b = nodesById.get(edge.to);
    if (!a || !b) return;

    const ax = a.x + a.w / 2;
    const ay = a.y + a.h / 2;
    const bx = b.x + b.w / 2;
    const by = b.y + b.h / 2;
    const style = BLOCK_DIAGRAM.busStyles[edge.bus] || { color: "#64748b", dash: "" };

    const path = document.createElementNS(SVG_NS, "path");
    const mx = (ax + bx) / 2;
    const my = (ay + by) / 2;
    const dx = Math.abs(bx - ax);
    const dy = Math.abs(by - ay);
    const d =
      dx > 40 && dy > 40
        ? `M ${ax} ${ay} Q ${ax} ${by} ${bx} ${by}`
        : `M ${ax} ${ay} L ${bx} ${by}`;

    path.setAttribute("d", d);
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", style.color);
    path.setAttribute("stroke-width", edge.bus === "pcie5" || edge.bus === "memory" ? "2.4" : "1.8");
    path.setAttribute("stroke-opacity", "0.72");
    if (style.dash) path.setAttribute("stroke-dasharray", style.dash);
    edgesGroup.appendChild(path);

    // Subtle edge label pill on non-crowded midpoints
    if (edge.label) {
      const labelX = dx > 40 && dy > 40 ? ax * 0.25 + bx * 0.75 : mx;
      const labelY = dx > 40 && dy > 40 ? ay * 0.25 + by * 0.75 : my;
      const txt = document.createElementNS(SVG_NS, "text");
      txt.setAttribute("x", String(Math.round(labelX)));
      txt.setAttribute("y", String(Math.round(labelY - 3)));
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("fill", style.color);
      txt.setAttribute("font-size", "9.5");
      txt.setAttribute("font-weight", "600");
      txt.setAttribute("paint-order", "stroke");
      txt.setAttribute("stroke", "#060a11");
      txt.setAttribute("stroke-width", "3.5");
      txt.textContent = edge.label;
      edgesGroup.appendChild(txt);
    }
  });
  svg.appendChild(edgesGroup);

  // Group accent colors
  const groupColors = {
    compute: { fill: "rgba(14, 165, 233, 0.16)", stroke: "#38bdf8" },
    memory: { fill: "rgba(139, 92, 246, 0.16)", stroke: "#a78bfa" },
    storage: { fill: "rgba(6, 182, 212, 0.15)", stroke: "#22d3ee" },
    networking: { fill: "rgba(56, 189, 248, 0.13)", stroke: "#60a5fa" },
    management: { fill: "rgba(245, 158, 11, 0.14)", stroke: "#f59e0b" },
    cooling: { fill: "rgba(16, 185, 129, 0.14)", stroke: "#34d399" },
    power: { fill: "rgba(249, 115, 22, 0.16)", stroke: "#f97316" },
    rack: { fill: "rgba(234, 88, 12, 0.14)", stroke: "#fb923c" },
  };

  // Draw Clickable Nodes
  const nodesGroup = document.createElementNS(SVG_NS, "g");
  BLOCK_DIAGRAM.nodes.forEach((node) => {
    const gc = groupColors[node.group] || groupColors.compute;
    const g = document.createElementNS(SVG_NS, "g");
    g.setAttribute("class", "svg-block");
    g.setAttribute("tabindex", "0");
    g.setAttribute("role", "button");
    g.setAttribute("aria-label", `${node.label} — zobrazit ve 3D modelu`);
    g.dataset.blockId = node.id;
    g.dataset.glbNode = node.glbNode;

    const rect = document.createElementNS(SVG_NS, "rect");
    rect.setAttribute("class", "block-box");
    rect.setAttribute("x", String(node.x));
    rect.setAttribute("y", String(node.y));
    rect.setAttribute("width", String(node.w));
    rect.setAttribute("height", String(node.h));
    rect.setAttribute("rx", node.hero ? "12" : "9");
    rect.setAttribute("fill", gc.fill);
    rect.setAttribute("stroke", gc.stroke);
    rect.setAttribute("stroke-width", node.hero ? "2.6" : "1.6");
    g.appendChild(rect);

    // Subtle dark backing inside rect for text legibility
    const bgRect = document.createElementNS(SVG_NS, "rect");
    bgRect.setAttribute("x", String(node.x + 2));
    bgRect.setAttribute("y", String(node.y + 2));
    bgRect.setAttribute("width", String(node.w - 4));
    bgRect.setAttribute("height", String(node.h - 4));
    bgRect.setAttribute("rx", node.hero ? "10" : "7");
    bgRect.setAttribute("fill", "rgba(7, 11, 18, 0.76)");
    bgRect.setAttribute("pointer-events", "none");
    g.appendChild(bgRect);

    // Color top bar inside block
    const bar = document.createElementNS(SVG_NS, "rect");
    bar.setAttribute("x", String(node.x + 2));
    bar.setAttribute("y", String(node.y + 2));
    bar.setAttribute("width", String(node.w - 4));
    bar.setAttribute("height", "4");
    bar.setAttribute("rx", "2");
    bar.setAttribute("fill", gc.stroke);
    bar.setAttribute("pointer-events", "none");
    g.appendChild(bar);

    const titleEl = document.createElementNS(SVG_NS, "text");
    titleEl.setAttribute("x", String(node.x + node.w / 2));
    titleEl.setAttribute("y", String(node.y + (node.hero ? 42 : 28)));
    titleEl.setAttribute("text-anchor", "middle");
    titleEl.setAttribute("fill", "#f8fafc");
    titleEl.setAttribute("font-size", node.hero ? "15" : "12");
    titleEl.setAttribute("font-weight", "700");
    titleEl.setAttribute("pointer-events", "none");
    titleEl.textContent = node.label;
    g.appendChild(titleEl);

    const subEl = document.createElementNS(SVG_NS, "text");
    subEl.setAttribute("x", String(node.x + node.w / 2));
    subEl.setAttribute("y", String(node.y + (node.hero ? 66 : 46)));
    subEl.setAttribute("text-anchor", "middle");
    subEl.setAttribute("fill", "#94a3b8");
    subEl.setAttribute("font-size", node.hero ? "11" : "9.6");
    subEl.setAttribute("pointer-events", "none");
    subEl.textContent = node.sublabel;
    g.appendChild(subEl);

    if (node.hero) {
      const heroHint = document.createElementNS(SVG_NS, "text");
      heroHint.setAttribute("x", String(node.x + node.w / 2));
      heroHint.setAttribute("y", String(node.y + 88));
      heroHint.setAttribute("text-anchor", "middle");
      heroHint.setAttribute("fill", "#38bdf8");
      heroHint.setAttribute("font-size", "10");
      heroHint.setAttribute("font-weight", "600");
      heroHint.setAttribute("pointer-events", "none");
      heroHint.textContent = "Kliknutím zaměříte Socket SP5 ve 3D →";
      g.appendChild(heroHint);
    }

    const handleActivate = () => {
      closeSchematicModal();
      setMode("hardware");
      setPartVisibility(node.glbNode, true);
      selectPart(node.glbNode, true);
    };

    g.addEventListener("click", handleActivate);
    g.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        handleActivate();
      }
    });

    nodesGroup.appendChild(g);
    svgBlockEls.set(node.id, g);
  });
  svg.appendChild(nodesGroup);

  schematicSvgWrap.innerHTML = "";
  schematicSvgWrap.appendChild(svg);
}

function syncSchematicActiveHighlight() {
  const activePart = PARTS_BY_ID.get(state.selectedPartId);
  svgBlockEls.forEach((g, blockId) => {
    const matches =
      Boolean(activePart) &&
      (g.dataset.glbNode === activePart.id || blockId === activePart.schematicBlockId);
    g.classList.toggle("active", matches);
  });
}

// ==================== GALLERY & VIDEO CHAPTERS UI ====================
function buildGalleryUI() {
  // 4 Video Chapters
  videoChaptersEl.innerHTML = "";
  VIDEO_CHAPTERS.forEach((ch, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `chapter-btn${idx === 0 ? " active" : ""}`;
    btn.dataset.timeSec = String(ch.timeSec);
    btn.innerHTML = `
      <span class="chapter-time">${ch.timeLabel}</span>
      <span class="chapter-title">${ch.title}</span>
      <span class="chapter-desc">${ch.desc}</span>
    `;
    btn.addEventListener("click", () => {
      showcaseVideo.currentTime = ch.timeSec;
      showcaseVideo.play().catch(() => {});
      videoChaptersEl.querySelectorAll(".chapter-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
    videoChaptersEl.appendChild(btn);
  });

  // Sync active chapter while video plays
  showcaseVideo.addEventListener("timeupdate", () => {
    const t = showcaseVideo.currentTime;
    let activeIdx = 0;
    VIDEO_CHAPTERS.forEach((ch, i) => {
      if (t >= ch.timeSec - 0.15) activeIdx = i;
    });
    const btns = videoChaptersEl.querySelectorAll(".chapter-btn");
    btns.forEach((b, i) => b.classList.toggle("active", i === activeIdx));
  });

  // 4 FullHD Cycles Renders
  renderThumbsEl.innerHTML = "";
  function showRender(idx) {
    const item = GALLERY_RENDERS[idx] || GALLERY_RENDERS[0];
    renderPreviewImg.src = item.src;
    renderPreviewImg.alt = item.title;
    renderPreviewCaption.textContent = item.caption;
    renderThumbsEl.querySelectorAll(".render-thumb").forEach((el, i) => {
      el.classList.toggle("active", i === idx);
    });
  }

  GALLERY_RENDERS.forEach((r, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `render-thumb${idx === 0 ? " active" : ""}`;
    btn.innerHTML = `<img src="${r.src}" alt="${r.title}" loading="lazy" /><span>${r.title}</span>`;
    btn.addEventListener("click", () => showRender(idx));
    renderThumbsEl.appendChild(btn);
  });
  showRender(0);
}

// ==================== MODE & MODAL CONTROLLERS ====================
function setSidebarTab(tabName) {
  state.sidebarTab = tabName;
  sidebarTabBtns.forEach((btn) => {
    const isAct = btn.dataset.sidebarTab === tabName;
    btn.classList.toggle("active", isAct);
    btn.setAttribute("aria-selected", String(isAct));
  });
  panelHardware.classList.toggle("active", tabName === "hardware");
  panelProxmox.classList.toggle("active", tabName === "proxmox");
}

function setMode(modeName) {
  state.mode = modeName === "proxmox" ? "proxmox" : "hardware";
  btnModeHardware.classList.toggle("active", state.mode === "hardware");
  btnModeProxmox.classList.toggle("active", state.mode === "proxmox");

  if (state.mode === "proxmox") {
    state.proxmoxVisible = true;
    setSidebarTab("proxmox");
    if (state.targetExplode < 0.25) {
      setTargetExplode(SLIDE_OUT_PCT);
    }
    setCameraPreset("proxmox");
  } else {
    state.proxmoxVisible = false;
    setSidebarTab("hardware");
  }

  updateAllPartHighlights();
  updateContextPill();
}

function openSchematicModal() {
  closeGalleryModal();
  syncSchematicActiveHighlight();
  schematicModal.classList.remove("hidden");
  btnModeSchematic.classList.add("active");
}

function closeSchematicModal() {
  schematicModal.classList.add("hidden");
  btnModeSchematic.classList.remove("active");
}

function openGalleryModal(tabName = "showcase") {
  closeSchematicModal();
  galleryModal.classList.remove("hidden");
  btnModeGallery.classList.add("active");
  setGalleryTab(tabName);
}

function closeGalleryModal() {
  galleryModal.classList.add("hidden");
  btnModeGallery.classList.remove("active");
  showcaseVideo.pause();
  turntableVideo.pause();
}

function setGalleryTab(tabName) {
  galleryTabBtns.forEach((b) => b.classList.toggle("active", b.dataset.galleryTab === tabName));
  galleryPanels.forEach((p) => p.classList.toggle("active", p.dataset.galleryPanel === tabName));
  if (tabName !== "showcase") showcaseVideo.pause();
  if (tabName !== "turntable") turntableVideo.pause();
}

// ==================== WIRE UP EVENT LISTENERS ====================
btnModeHardware.addEventListener("click", () => setMode("hardware"));
btnModeProxmox.addEventListener("click", () => setMode("proxmox"));
btnModeSchematic.addEventListener("click", () => openSchematicModal());
btnModeGallery.addEventListener("click", () => openGalleryModal("showcase"));

btnSidebarToggle.addEventListener("click", () => {
  state.sidebarOpen = !state.sidebarOpen;
  syncSidebarUi();
});
btnSidebarClose.addEventListener("click", () => {
  state.sidebarOpen = false;
  syncSidebarUi();
});
btnMobileSheet.addEventListener("click", () => {
  state.sidebarOpen = true;
  syncSidebarUi();
});

sidebarTabBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    const tab = btn.dataset.sidebarTab;
    setSidebarTab(tab);
    if (tab === "proxmox" && state.mode !== "proxmox") {
      setMode("proxmox");
    } else if (tab === "hardware" && state.mode !== "hardware") {
      setMode("hardware");
    }
  });
});

btnFocusPart.addEventListener("click", () => {
  if (state.selectedPartId) {
    focusPart(state.selectedPartId);
    if (window.innerWidth <= 768) {
      state.sidebarOpen = false;
      syncSidebarUi();
    }
  }
});

btnTogglePart.addEventListener("click", () => {
  if (state.selectedPartId) togglePartVisibility(state.selectedPartId);
});

btnOpenSchematicPart.addEventListener("click", () => openSchematicModal());

btnHideRackSidebar.addEventListener("click", () => {
  setPartVisibility("Rack_Cabinet_18U", !state.rackFrameVisible);
});

btnShowAll.addEventListener("click", () => showAllParts());

// Proxmox Controls
psuFailoverToggle.addEventListener("change", () => {
  state.psuFailover = psuFailoverToggle.checked;
  updateTelemetry();
});

btnAllVms.addEventListener("click", () => {
  const allOn = state.vms.every((v) => v.running);
  state.vms.forEach((v) => {
    v.running = !allOn;
    refreshVmScreenTexture(v);
  });
  if (!allOn) {
    state.proxmoxVisible = true;
    if (state.targetExplode < 0.25) setTargetExplode(SLIDE_OUT_PCT);
  }
  renderProxmoxUI();
});

btnLiveMigration.addEventListener("click", () => triggerLiveMigration());

// Dock Stage Presets & Slider
stageButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    const val = Number(btn.dataset.stage);
    setTargetExplode(val);
    if (val === 0) {
      setCameraPreset("rack");
    } else if (val < 50) {
      const p = getCameraPreset("pve1");
      tweenCamera(p.pos, p.target, 700, true);
    } else {
      const p = getCameraPreset("board");
      tweenCamera(p.pos, p.target, 700, true);
    }
  });
});

explodeSlider.addEventListener("pointerdown", () => {
  state.isScrubbingSlider = true;
});
explodeSlider.addEventListener("pointerup", () => {
  state.isScrubbingSlider = false;
});
explodeSlider.addEventListener("input", () => {
  const norm = Number(explodeSlider.value) / 100;
  state.targetExplode = norm;
  applyExplode(norm, false);
});

camButtons.forEach((btn) => {
  btn.addEventListener("click", () => setCameraPreset(btn.dataset.cam));
});

btnLabels.addEventListener("click", () => {
  state.labelsVisible = !state.labelsVisible;
  btnLabels.classList.toggle("active", state.labelsVisible);
  btnLabels.setAttribute("aria-pressed", String(state.labelsVisible));
  hotspotsLayer.style.display = state.labelsVisible ? "block" : "none";
});

btnRackFrame.addEventListener("click", () => {
  setPartVisibility("Rack_Cabinet_18U", !state.rackFrameVisible);
});

btnAutorotate.addEventListener("click", () => {
  state.autoRotate = !state.autoRotate;
  if (controls) controls.autoRotate = state.autoRotate;
  btnAutorotate.classList.toggle("active", state.autoRotate);
  btnAutorotate.setAttribute("aria-pressed", String(state.autoRotate));
});

btnReset.addEventListener("click", () => resetScene());

function resetScene() {
  showAllParts();
  state.autoRotate = false;
  if (controls) controls.autoRotate = false;
  btnAutorotate.classList.remove("active");
  btnAutorotate.setAttribute("aria-pressed", "false");

  state.psuFailover = false;
  psuFailoverToggle.checked = false;

  setMode("hardware");
  setTargetExplode(0);
  state.selectedPartId = null;
  updateAllPartHighlights();
  partRows.forEach((r) => r.classList.remove("active"));
  hotspotEls.forEach((h) => h.classList.remove("active"));
  mobileSheetLabel.textContent = "Detail & VM";
  syncSchematicActiveHighlight();

  setCameraPreset("rack");
  updateTelemetry();
}

// Modals Events
btnSchematicClose.addEventListener("click", closeSchematicModal);
btnGalleryClose.addEventListener("click", closeGalleryModal);
document.querySelectorAll("[data-close-modal]").forEach((el) => {
  el.addEventListener("click", () => {
    if (el.dataset.closeModal === "schematic") closeSchematicModal();
    if (el.dataset.closeModal === "gallery") closeGalleryModal();
  });
});

btnSchematicRefToggle.addEventListener("click", () => {
  const showingRef = !schematicRefWrap.classList.contains("hidden");
  schematicRefWrap.classList.toggle("hidden", showingRef);
  schematicSvgWrap.classList.toggle("hidden", !showingRef);
  btnSchematicRefToggle.classList.toggle("active", !showingRef);
  btnSchematicRefToggle.textContent = showingRef ? "Originální PNG z manuálu" : "Interaktivní SVG schéma";
});

galleryTabBtns.forEach((btn) => {
  btn.addEventListener("click", () => setGalleryTab(btn.dataset.galleryTab));
});

document.getElementById("btn-error-gallery")?.addEventListener("click", () => openGalleryModal("renders"));
document.getElementById("btn-error-schematic")?.addEventListener("click", () => openSchematicModal());

window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeSchematicModal();
    closeGalleryModal();
  }
});

// ==================== RAYCASTING (TAP VS DRAG > 6px) ====================
const raycaster = new THREE.Raycaster();
const pointerDown = { x: 0, y: 0 };

canvas.addEventListener("pointerdown", (e) => {
  pointerDown.x = e.clientX;
  pointerDown.y = e.clientY;
  camTween = null;
});

canvas.addEventListener("pointerup", (e) => {
  if (!rootModel || !camera) return;
  const dx = e.clientX - pointerDown.x;
  const dy = e.clientY - pointerDown.y;
  if (dx * dx + dy * dy > 36) return; // > 6px drag -> user was orbiting, not clicking

  const rect = canvas.getBoundingClientRect();
  const ndc = new THREE.Vector2(
    ((e.clientX - rect.left) / rect.width) * 2 - 1,
    -((e.clientY - rect.top) / rect.height) * 2 + 1
  );
  raycaster.setFromCamera(ndc, camera);

  // Check visible part meshes + visible VM screens
  const pickables = [];
  PARTS_DATA.forEach((p) => {
    if (partHidden.get(p.id)) return;
    const meshes = partMeshes.get(p.id);
    if (meshes) pickables.push(...meshes);
  });
  if (proxmoxGroup.visible) {
    pveVisuals.vmScreens.forEach((entry) => {
      if (entry.group.visible) pickables.push(entry.group);
    });
  }

  const hits = raycaster.intersectObjects(pickables, true);
  if (hits.length === 0) return;

  // Walk up hit object to find vmId or partId
  let obj = hits[0].object;
  while (obj) {
    if (obj.userData?.vmId) {
      setMode("proxmox");
      state.sidebarOpen = true;
      syncSidebarUi();
      return;
    }
    if (obj.userData?.partId) {
      const hitId = obj.userData.partId;
      // Signature workflow: clicking pve1 while seated inside rack smoothly slides it out!
      if (PVE1_PART_IDS.has(hitId) && state.explodeProgress < 0.15) {
        slideOutPve1Hero();
        return;
      }
      selectPart(hitId, false);
      return;
    }
    obj = obj.parent;
  }
});

canvas.addEventListener("dblclick", () => {
  setCameraPreset(state.explodeProgress < 0.15 ? "rack" : "pve1");
});

// ==================== 3D HOTSPOTS PROJECTION ====================
const projVec = new THREE.Vector3();

function updateHotspots() {
  if (!state.labelsVisible || !rootModel || !camera) return;

  const w = window.innerWidth;
  const h = window.innerHeight;
  const isSeated = state.explodeProgress < 0.16;
  const isExploded = state.explodeProgress > 0.55;

  PARTS_DATA.forEach((part) => {
    const el = hotspotEls.get(part.id);
    if (!el) return;

    // Keep mobile & seated views uncluttered:
    // - When seated (<16%): show the 3 rack pins + SM_Chassis_Base (pve1 U11) + Front/NVMe
    // - When slid out (16-55%): show rack + exterior pve1 parts (or currently selected part)
    // - When exploded (>55%): show all 18 parts!
    let visibleAtStage = true;
    if (partHidden.get(part.id)) {
      visibleAtStage = false;
    } else if (state.mode === "proxmox" && part.id !== state.selectedPartId) {
      visibleAtStage = part.id === "Rack_ToR_Switch_1U" || part.id === "SM_CPU_EPYC_SP5" || part.id === "SM_NVMe_Caddies_10x" || part.id === "SM_PSU_Redundant_2x";
    } else if (isSeated && part.id !== state.selectedPartId) {
      visibleAtStage =
        part.parentFrame === "rack" ||
        part.id === "SM_Front_Control_Ears" ||
        part.id === "SM_NVMe_Caddies_10x";
    } else if (!isExploded && part.parentFrame === "pve1" && part.id !== state.selectedPartId) {
      visibleAtStage =
        part.id === "SM_Top_Cover" ||
        part.id === "SM_NVMe_Caddies_10x" ||
        part.id === "SM_Front_Control_Ears" ||
        part.id === "SM_PSU_Redundant_2x" ||
        part.id === "SM_BMC_AST2600_IO" ||
        part.id === "SM_PCIe_AIOM_Networking";
    }

    if (!visibleAtStage) {
      el.classList.add("hidden-pin");
      return;
    }

    const center = getPartWorldCenter(part.id);
    if (!center) {
      el.classList.add("hidden-pin");
      return;
    }

    // Offset rack cabinet pin near top-left front corner so it doesn't sit dead-center on pve1
    if (part.id === "Rack_Cabinet_18U" && !runtimeBounds.rack.isEmpty()) {
      center.set(runtimeBounds.rack.min.x + 0.05, runtimeBounds.rack.max.y - 0.04, runtimeBounds.rack.max.z);
    } else if (part.id === "Rack_Cluster_Nodes") {
      center.set(runtimeBounds.pve2Anchor.x + 0.14, runtimeBounds.pve2Anchor.y, runtimeBounds.pve2Anchor.z);
    }

    projVec.copy(center).project(camera);
    const inFront = projVec.z >= -1 && projVec.z <= 1;
    const sx = (projVec.x * 0.5 + 0.5) * w;
    const sy = (-projVec.y * 0.5 + 0.5) * h;

    const inBounds = inFront && sx >= 16 && sx <= w - 16 && sy >= 64 && sy <= h - 104;
    if (!inBounds) {
      el.classList.add("hidden-pin");
      return;
    }

    el.classList.remove("hidden-pin");
    el.style.transform = `translate3d(${sx.toFixed(1)}px, ${sy.toFixed(1)}px, 0) translate(-50%, -50%)`;
  });
}

// ==================== LOAD DRACO-COMPRESSED GLB ====================
function collectOwnMeshes(node, allPartIds) {
  const result = [];
  if (node.isMesh) result.push(node);
  node.children.forEach((child) => {
    if (allPartIds.has(child.name)) return;
    result.push(...collectOwnMeshes(child, allPartIds));
  });
  return result;
}

function loadRackGLB() {
  if (!renderer || !scene) return;

  const dracoLoader = new DRACOLoader();
  dracoLoader.setDecoderPath(DRACO_DECODER_PATH);
  dracoLoader.preload();

  const gltfLoader = new GLTFLoader();
  gltfLoader.setDRACOLoader(dracoLoader);

  gltfLoader.load(
    GLB_URL,
    (gltf) => {
      rootModel = gltf.scene;
      scene.add(rootModel);

      const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());

      // Clone materials per mesh so emissive highlighting never leaks across shared materials
      rootModel.traverse((obj) => {
        if (!obj.isMesh) return;
        obj.castShadow = true;
        obj.receiveShadow = true;

        if (Array.isArray(obj.material)) {
          obj.material = obj.material.map((m) => (m ? m.clone() : m));
        } else if (obj.material) {
          obj.material = obj.material.clone();
        }

        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        mats.forEach((m) => {
          if (!m) return;
          if (m.map) m.map.anisotropy = maxAniso;
          if (m.emissiveMap) m.emissiveMap.anisotropy = maxAniso;
          if (m.roughnessMap) m.roughnessMap.anisotropy = maxAniso;
        });
      });

      rootModel.updateMatrixWorld(true);
      pve1SlideRoot = rootModel.getObjectByName("PVE1_SlideRoot") || null;

      // Map all 18 validated GLB nodes
      const allPartIds = new Set(PARTS_DATA.map((p) => p.id));
      PARTS_DATA.forEach((part) => {
        const node = rootModel.getObjectByName(part.id);
        if (node) {
          partNodes.set(part.id, node);
          state.loadedNodes.push(part.id);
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

      // Measure exact runtime bounding boxes at 0% (Seated), 32.2% (Slid out), 100% (Exploded)
      applyExplode(0.0, false);
      runtimeBounds.rack.copy(getWorldBox(partNodes.get("Rack_Cabinet_18U") || rootModel));
      runtimeBounds.tor.copy(getWorldBox(partNodes.get("Rack_ToR_Switch_1U")));
      runtimeBounds.cluster.copy(getWorldBox(partNodes.get("Rack_Cluster_Nodes")));
      runtimeBounds.pve1Seated.copy(getWorldBox(pve1SlideRoot || partNodes.get("SM_Chassis_Base")));

      // Derive millimeter-accurate pve2 (U9 = 2U = 88.9mm below pve1 U11) front anchor
      const pve1SeatedCenter = new THREE.Vector3();
      runtimeBounds.pve1Seated.getCenter(pve1SeatedCenter);
      const rackFrontZ = runtimeBounds.tor.isEmpty() ? 0.38 : runtimeBounds.tor.max.z;
      runtimeBounds.pve2Anchor.set(0, pve1SeatedCenter.y - 0.0889, rackFrontZ + 0.01);

      applyExplode(SLIDE_OUT_NORM, false);
      runtimeBounds.pve1Slid.copy(getWorldBox(pve1SlideRoot || partNodes.get("SM_Chassis_Base")));

      applyExplode(1.0, false);
      runtimeBounds.pve1Exploded.copy(getWorldBox(pve1SlideRoot || partNodes.get("SM_Chassis_Base")));

      // Return smoothly to Frame 1 (0% — pve1 seated inside 18U rack)
      state.targetExplode = 0.0;
      applyExplode(0.0, true);

      // Snap initial hero rack camera from measured bounds
      const initialCam = getCameraPreset("rack");
      const adapted = adjustPresetForViewport(initialCam.pos, initialCam.target);
      camera.position.copy(adapted.pos);
      controls.target.copy(adapted.target);
      controls.update();

      buildProxmox3DLayer();
      dracoLoader.dispose();

      state.loaded = true;
      progressFill.style.width = "100%";
      progressText.textContent = "100 %";
      loadingOverlay.classList.add("done");
    },
    (xhr) => {
      if (xhr.total > 0) {
        const pct = Math.min(99, Math.round((xhr.loaded / xhr.total) * 100));
        progressFill.style.width = `${pct}%`;
        progressText.textContent = `${pct} %`;
      } else {
        progressText.textContent = `${(xhr.loaded / 1024).toFixed(0)} KB`;
      }
    },
    (err) => {
      console.error("GLB load error:", err);
      loaderTitle.textContent = "Nepodařilo se načíst 3D model";
      progressText.textContent = "Zkontrolujte připojení nebo soubor assets/supermicro_rack_as1115cs.glb";
    }
  );
}

// ==================== RESIZE HANDLER ====================
window.addEventListener("resize", () => {
  if (!renderer || !camera) return;
  camera.aspect = window.innerWidth / Math.max(1, window.innerHeight);
  camera.updateProjectionMatrix();
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, window.innerWidth <= 768 ? 1.75 : 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// ==================== RENDER LOOP + ROLLING FPS ====================
let fpsFrames = 0;
let fpsLastTime = performance.now();

function animate(nowMs) {
  requestAnimationFrame(animate);
  if (!renderer || !scene || !camera || !controls) return;

  // Rolling FPS telemetry
  fpsFrames++;
  if (nowMs - fpsLastTime >= 500) {
    state.fps = Math.round((fpsFrames * 1000) / (nowMs - fpsLastTime));
    fpsFrames = 0;
    fpsLastTime = nowMs;
  }

  // Smooth explode interpolation when using preset buttons / click-to-slide
  if (!state.isScrubbingSlider && Math.abs(state.explodeProgress - state.targetExplode) > 0.0005) {
    const next = THREE.MathUtils.lerp(state.explodeProgress, state.targetExplode, 0.11);
    const snapped = Math.abs(next - state.targetExplode) < 0.0015 ? state.targetExplode : next;
    applyExplode(snapped, true);
  }

  // Smooth camera tween
  if (camTween) {
    const t = Math.min(1, (nowMs - camTween.startTime) / camTween.duration);
    const e = easeOutCubic(t);
    camera.position.lerpVectors(camTween.startPos, camTween.endPos, e);
    controls.target.lerpVectors(camTween.startTarget, camTween.endTarget, e);
    if (t >= 1) camTween = null;
  }

  controls.update();
  updateProxmox3DLayer(nowMs * 0.001);
  updateHotspots();

  renderer.render(scene, camera);
}

// ==================== DEBUG / QA TELEMETRY HOOK ====================
window.__SM3D_DEBUG__ = {
  getState() {
    return {
      loaded: state.loaded,
      mode: state.mode,
      sidebarTab: state.sidebarTab,
      sidebarOpen: state.sidebarOpen,
      explodePct: Math.round(state.explodeProgress * 1000) / 10,
      targetExplodePct: Math.round(state.targetExplode * 1000) / 10,
      selectedPartId: state.selectedPartId,
      rackFrameVisible: state.rackFrameVisible,
      labelsVisible: state.labelsVisible,
      autoRotate: state.autoRotate,
      proxmoxVisible: state.proxmoxVisible,
      psuFailover: state.psuFailover,
      migrationActive: state.migration.active,
      vmStates: state.vms.map((v) => ({ id: v.id, name: v.name, running: v.running, host: v.host })),
      fps: state.fps,
      partCount: PARTS_DATA.length,
      loadedNodes: [...state.loadedNodes],
      schematicOpen: !schematicModal.classList.contains("hidden"),
      galleryOpen: !galleryModal.classList.contains("hidden"),
    };
  },
  selectPart(id, focus = true) {
    selectPart(id, focus);
    return state.selectedPartId;
  },
  setExplode(pct, immediate = true) {
    setTargetExplode(pct, immediate);
    return Math.round(state.explodeProgress * 1000) / 10;
  },
  toggleVm(id, forceState = null) {
    toggleVm(id, forceState);
    return state.vms.find((v) => v.id === id) || null;
  },
  triggerMigration() {
    triggerLiveMigration();
    return state.migration.active;
  },
  setPsuFailover(val) {
    state.psuFailover = Boolean(val);
    psuFailoverToggle.checked = state.psuFailover;
    updateTelemetry();
    return state.psuFailover;
  },
  openSchematic() {
    openSchematicModal();
  },
  closeSchematic() {
    closeSchematicModal();
  },
  openGallery(tab = "showcase") {
    openGalleryModal(tab);
  },
  closeGallery() {
    closeGalleryModal();
  },
  setMode(mode) {
    setMode(mode);
  },
  setCameraPreset(preset) {
    setCameraPreset(preset);
  },
  toggleSidebar(open = null) {
    state.sidebarOpen = open !== null ? Boolean(open) : !state.sidebarOpen;
    syncSidebarUi();
    return state.sidebarOpen;
  },
};

// ==================== BOOTSTRAP ====================
buildPartsUI();
buildSchematicSVG();
buildGalleryUI();
renderProxmoxUI();
loadRackGLB();
requestAnimationFrame(animate);
