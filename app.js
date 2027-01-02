// Supermicro AS-1115CS-TNR — 18U Rack, H13SSW, 2U JBOD, 2N UPS & Dual-Stack Proxmox/AlmaLinux 3D (v1.2.0)
// Zero-build Native ES Module Bootstrapper connecting all src/* modules

import * as THREE from "three";
import {
  CATEGORY_FILTERS,
  PARTS_DATA,
  EXTERNAL_GEAR_PARTS,
  ALL_INSPECTABLE_PARTS,
  VIDEO_CHAPTERS,
  GALLERY_RENDERS,
  getLocalizedPart,
} from "./hardware_data.js";
import { getLang, setLang, t, applyDomTranslations, onLangChange } from "./src/i18n.js";
import { createSceneController } from "./src/scene.js";
import { createModelController, SLIDE_OUT_PCT } from "./src/model.js";
import { createAirflowSystem } from "./src/airflow.js";
import { createProxmoxController } from "./src/proxmox-sim.js";
import { createSchematicController } from "./src/schematic.js";
import { createTourController } from "./src/tour.js";
import { createQuizController } from "./src/quiz.js";
import { createPowerUpsEngine, BATTERY_PROFILES } from "./src/power-ups.js";
import { createStorageEngine } from "./src/storage-engine.js";
import { createThermalPhysicsEngine } from "./src/physics-engine.js";
import { createAudioFxController } from "./src/audio-fx.js";
import { createDriveInspector, WD_DRIVE_PROFILES } from "./src/drive-inspector.js";
import { createDualStackOsController } from "./src/os-cockpit.js";
import { createNetworkVariantController, EXTERNAL_GEAR_CATALOG } from "./src/network-variants.js";

const PARTS_BY_ID = new Map(ALL_INSPECTABLE_PARTS.map((p) => [p.id, p]));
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
const btnModeOs = document.getElementById("btn-mode-os");
const btnModeDrive = document.getElementById("btn-mode-drive");
const btnModeSchematic = document.getElementById("btn-mode-schematic");
const btnModeGallery = document.getElementById("btn-mode-gallery");
const btnModeTour = document.getElementById("btn-mode-tour");
const btnModeQuiz = document.getElementById("btn-mode-quiz");
const btnQualityTier = document.getElementById("btn-quality-tier");
const btnEnvPreset = document.getElementById("btn-env-preset");
const btnAudioMute = document.getElementById("btn-audio-mute");

const jl1AlarmBanner = document.getElementById("jl1-alarm-banner");
const btnJl1Maint = document.getElementById("btn-jl1-maint");
const driveInspectorPanel = document.getElementById("drive-inspector-panel");
const osCockpitModal = document.getElementById("os-cockpit-modal");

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
const panelPhysics = document.getElementById("panel-physics");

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
const btnGearExplode = document.getElementById("btn-gear-explode");
const linkGearRepo = document.getElementById("link-gear-repo");
const btnHideRackSidebar = document.getElementById("btn-hide-rack-sidebar");
const btnShowAll = document.getElementById("btn-show-all");
const partsFiltersEl = document.getElementById("parts-filters");
const partsListEl = document.getElementById("parts-list");

// Engineering Physics, Network Topology, 7 Cable Layers, 2N Power/UPS & Storage DOM
const physDom = {
  netPowerPill: document.getElementById("phys-net-power-pill"),
  netVariantBtns: Array.from(document.querySelectorAll("[data-net-variant]")),
  netDesc: document.getElementById("phys-net-desc"),
  gearExplodeRow: document.getElementById("phys-gear-explode-row"),
  cableLayerBtns: Array.from(document.querySelectorAll("[data-cable-layer]")),
  btnCablesAllToggle: document.getElementById("btn-cables-all-toggle"),
  blankingWarn: document.getElementById("phys-blanking-warn"),
  btnJbodCoverToggle: document.getElementById("btn-jbod-cover-toggle"),
  upsModePill: document.getElementById("phys-ups-mode-pill"),
  btnGridMains: document.getElementById("btn-grid-mains"),
  btnFeedA: document.getElementById("btn-feed-a"),
  btnFeedB: document.getElementById("btn-feed-b"),
  btnPve1Psu1: document.getElementById("btn-pve1-psu1"),
  btnPve1Psu2: document.getElementById("btn-pve1-psu2"),
  btnUpsWarp: document.getElementById("btn-ups-warp"),
  btnUpsChem: document.getElementById("btn-ups-chem"),
  upsSocVal: document.getElementById("phys-ups-soc-val"),
  upsSocBar: document.getElementById("phys-ups-soc-bar"),
  pve1DcAc: document.getElementById("phys-pve1-dc-ac"),
  rackTotal: document.getElementById("phys-rack-total"),
  pduA: document.getElementById("phys-pdu-a"),
  pduB: document.getElementById("phys-pdu-b"),
  jl1Pill: document.getElementById("phys-jl1-pill"),
  jl1Box: document.getElementById("phys-jl1-box"),
  ambientSlider: document.getElementById("phys-ambient-slider"),
  ambientVal: document.getElementById("phys-ambient-val"),
  cpuTemp: document.getElementById("phys-cpu-temp"),
  exhaustTemp: document.getElementById("phys-exhaust-temp"),
  fanRpmDba: document.getElementById("phys-fan-rpm-dba"),
  effCfm: document.getElementById("phys-eff-cfm"),
  maintToggle: document.getElementById("phys-maint-toggle"),
  btnFabric25g: document.getElementById("btn-fabric-25g"),
  btnFabric100g: document.getElementById("btn-fabric-100g"),
  btnRepairAll: document.getElementById("btn-repair-all-drives"),
  bottleneckBadge: document.getElementById("phys-bottleneck-badge"),
  nvmeHealth: document.getElementById("phys-nvme-health"),
  nvmeTopo: document.getElementById("phys-nvme-topo"),
  nvmeStats: document.getElementById("phys-nvme-stats"),
  nvmeMatrix: document.getElementById("phys-nvme-matrix"),
  jbodHealth: document.getElementById("phys-jbod-health"),
  jbodTopo: document.getElementById("phys-jbod-topo"),
  hybridToggle: document.getElementById("phys-hybrid-toggle"),
  jbodStats: document.getElementById("phys-jbod-stats"),
  jbodMatrix: document.getElementById("phys-jbod-matrix"),
  btnDissectSn861: document.getElementById("btn-dissect-sn861"),
  btnDissectHc590: document.getElementById("btn-dissect-hc590"),
  cliOut: document.getElementById("phys-cli-out"),
};

// Dock controls
const stageButtons = Array.from(document.querySelectorAll("[data-stage]"));
const explodeSlider = document.getElementById("explode-slider");
const explodeValue = document.getElementById("explode-value");
const camButtons = Array.from(document.querySelectorAll("[data-cam]"));
const btnLabels = document.getElementById("btn-labels");
const btnRackFrame = document.getElementById("btn-rack-frame");
const btnCabling = document.getElementById("btn-cabling");
const btnAirflow = document.getElementById("btn-airflow");
const btnAutorotate = document.getElementById("btn-autorotate");
const btnReset = document.getElementById("btn-reset");

// Gallery modal
const galleryModal = document.getElementById("gallery-modal");
const btnGalleryClose = document.getElementById("btn-gallery-close");
const galleryTabBtns = Array.from(document.querySelectorAll("[data-gallery-tab]"));
const galleryPanels = Array.from(document.querySelectorAll("[data-gallery-panel]"));
const showcaseVideo = document.getElementById("showcase-video");
const turntableVideo = document.getElementById("turntable-video");
const videoChaptersEl = document.getElementById("video-chapters");
const renderPreviewPic = document.getElementById("render-preview-picture");
const renderPreviewCaption = document.getElementById("render-preview-caption");
const renderThumbsEl = document.getElementById("render-thumbs");

// ==================== APPLICATION STATE ====================
const state = {
  loaded: false,
  mode: "hardware", // "hardware" | "proxmox"
  sidebarTab: "hardware", // "hardware" | "proxmox" | "physics"
  sidebarOpen: window.innerWidth > 768,
  activeFilter: "all",
  explodeProgress: 0.0,
  targetExplode: 0.0,
  isScrubbingSlider: false,
  selectedPartId: null,
  hoveredPartId: null,
  labelsVisible: true,
  rackFrameVisible: true,
  cablingVisible: true,
  airflowActive: false,
  autoRotate: false,
  activeRenderIdx: 0,
};

const partRows = new Map();
const hotspotEls = new Map();

function syncSidebarUi() {
  sidebar.classList.toggle("collapsed", !state.sidebarOpen);
  btnMobileSheet.classList.toggle("sheet-open", state.sidebarOpen);
}
syncSidebarUi();

function showWebGLError(message) {
  loadingOverlay.classList.add("done");
  webglErrorEl.classList.remove("hidden");
  if (message) webglErrorMsg.textContent = message;
}

// ==================== INITIALIZE CORE & ENGINEERING MODULES ====================
let airflow = null;

function syncQualityButton() {
  if (!btnQualityTier || !sceneCtrl) return;
  const cfg = sceneCtrl.getQualityConfig();
  btnQualityTier.textContent = cfg.label;
}

function syncEnvButton() {
  if (!btnEnvPreset || !sceneCtrl) return;
  const meta = sceneCtrl.getEnvMeta();
  btnEnvPreset.textContent = meta.shortLabel;
  btnEnvPreset.classList.toggle("env-studio", meta.id === "studio");
}

const sceneCtrl = createSceneController({
  canvas,
  onWebGLError: () => showWebGLError(t("webglErrDesc")),
  onQualityChange: (preset) => {
    if (airflow) airflow.setParticleCount(preset.airflowParticles);
    syncQualityButton();
  },
  onEnvChange: () => {
    syncEnvButton();
  },
});

const modelCtrl = createModelController({
  renderer: sceneCtrl.renderer,
  scene: sceneCtrl.scene,
  requestRender: sceneCtrl.requestRender,
});

airflow = createAirflowSystem(sceneCtrl.scene, sceneCtrl.getQualityConfig().airflowParticles);

const powerEngine = createPowerUpsEngine({ batteryProfileId: "lifepo4", timeWarp: 1.0 });
const storageEngine = createStorageEngine();
const physicsEngine = createThermalPhysicsEngine({ ambientTempC: 22.0 });
const audioCtrl = createAudioFxController();
const networkCtrl = createNetworkVariantController("mikrotik_paloalto");

let latestStorageSnap = storageEngine.evaluateAll(0.25);
let latestPhysicsSnap = physicsEngine.step(0.016, {});
let latestPowerSnap = powerEngine.step(0.016, {});
let latestNetLoads = networkCtrl.computeNetworkPowerLoads(12.0);
let lastEngUiSyncMs = 0;
let lastResilverWasActive = false;

const proxmoxCtrl = createProxmoxController({
  renderer: sceneCtrl.renderer,
  scene: sceneCtrl.scene,
  pveOrangeLight: sceneCtrl.pveOrangeLight,
  model: modelCtrl,
  dom: {
    quorumPill: document.getElementById("quorum-pill"),
    telVcpuVal: document.getElementById("tel-vcpu-val"),
    telVcpuBar: document.getElementById("tel-vcpu-bar"),
    telRamVal: document.getElementById("tel-ram-val"),
    telRamBar: document.getElementById("tel-ram-bar"),
    telIopsVal: document.getElementById("tel-iops-val"),
    telNetVal: document.getElementById("tel-net-val"),
    telFanVal: document.getElementById("tel-fan-val"),
    telTempVal: document.getElementById("tel-temp-val"),
    psuCardEl: document.getElementById("psu-card"),
    telPsuTotal: document.getElementById("tel-psu-total"),
    psu1Box: document.getElementById("psu1-box"),
    psu2Box: document.getElementById("psu2-box"),
    psu1Dot: document.getElementById("psu1-dot"),
    psu2Dot: document.getElementById("psu2-dot"),
    telPsu1Val: document.getElementById("tel-psu1-val"),
    telPsu2Val: document.getElementById("tel-psu2-val"),
    psuFailoverToggle: document.getElementById("psu-failover-toggle"),
    psuFailoverNote: document.getElementById("psu-failover-note"),
    tabVmCount: document.getElementById("tab-vm-count"),
    vmListEl: document.getElementById("vm-list"),
    btnAllVms: document.getElementById("btn-all-vms"),
    btnLiveMigration: document.getElementById("btn-live-migration"),
    btnLiveMigrationText: document.getElementById("btn-live-migration-text"),
    migrationStatusEl: document.getElementById("migration-status"),
    migrationProgressWrap: document.getElementById("migration-progress-wrap"),
    migrationProgressBar: document.getElementById("migration-progress-bar"),
    migrationProgressLabel: document.getElementById("migration-progress-label"),
    btnHaFailover: document.getElementById("btn-ha-failover"),
    btnCephRep: document.getElementById("btn-ceph-rep"),
    btnZfsMirror: document.getElementById("btn-zfs-mirror"),
    scenarioStatusEl: document.getElementById("scenario-status"),
  },
  callbacks: {
    getTargetExplodeNorm: () => state.targetExplode,
    setTargetExplode: (pct, imm) => setTargetExplode(pct, imm),
    setCameraPreset: (preset) => setCameraPreset(preset),
    selectPart: (id, focus) => selectPart(id, focus),
    restoreHighlights: () =>
      modelCtrl.updateAllPartHighlights(state.selectedPartId, state.hoveredPartId, state.mode),
    onTelemetryUpdated: () => {
      updateContextPill();
      stepEngineeringEngines(0.016, true);
    },
    onPsuFailoverChanged: (failoverOn) => {
      powerEngine.setPve1Psu(1, !failoverOn);
      stepEngineeringEngines(0.016, true);
    },
    closeMobileSheetIfNarrow: () => {
      if (window.innerWidth <= 768) {
        state.sidebarOpen = false;
        syncSidebarUi();
      }
    },
    requestRender: sceneCtrl.requestRender,
  },
});

const driveInspector = createDriveInspector({
  sceneCtrl,
  modelCtrl,
  callbacks: {
    ensureServerSlidOut: () => {
      if (state.targetExplode < 0.25) {
        setTargetExplode(SLIDE_OUT_PCT, true);
      }
    },
    onRestoreHotSwapPositions: () => {
      modelCtrl.syncDriveHotSwapVisuals(
        storageEngine.state.nvmeBays,
        storageEngine.state.jbodSlots,
        driveInspector.state
      );
    },
    onStateChange: () => {
      renderDriveInspectorUI();
    },
    requestRender: sceneCtrl.requestRender,
  },
});

const osCockpitCtrl = createDualStackOsController({
  containerEl: osCockpitModal,
  getLang,
  proxmoxCtrl,
  storageEngine,
  powerEngine,
  physicsEngine,
  networkCtrl,
  onStackWorkloadChanged: () => {
    syncDriveHotSwapAndUi();
    stepEngineeringEngines(0.016, true);
  },
});

const schematicCtrl = createSchematicController({
  modalEl: document.getElementById("schematic-modal"),
  legendEl: document.getElementById("schematic-legend"),
  svgWrapEl: document.getElementById("schematic-svg-wrap"),
  refWrapEl: document.getElementById("schematic-ref-wrap"),
  refToggleBtn: document.getElementById("btn-schematic-ref-toggle"),
  closeBtn: document.getElementById("btn-schematic-close"),
  triggerBtn: btnModeSchematic,
  getSelectedPartId: () => state.selectedPartId,
  onSelectGlbNode: (glbNode) => {
    setMode("hardware");
    setPartVisibility(glbNode, true);
    selectPart(glbNode, true);
  },
  onOpenChange: (opened) => {
    if (opened) {
      closeGalleryModal();
      quizCtrl.close();
      osCockpitCtrl.setOpen(false);
      syncOsButton();
    }
  },
});

const quizCtrl = createQuizController({
  modalEl: document.getElementById("quiz-modal"),
  bodyEl: document.getElementById("quiz-body"),
  closeBtn: document.getElementById("btn-quiz-close"),
  triggerBtn: btnModeQuiz,
  onOpenChange: (opened) => {
    if (opened) {
      schematicCtrl.close();
      closeGalleryModal();
      osCockpitCtrl.setOpen(false);
      syncOsButton();
      tourCtrl.stop();
    }
  },
});

const tourCtrl = createTourController({
  overlayEl: document.getElementById("tour-overlay"),
  triggerBtn: btnModeTour,
  onApplyStep: (step) => {
    schematicCtrl.close();
    closeGalleryModal();
    quizCtrl.close();
    osCockpitCtrl.setOpen(false);
    syncOsButton();
    driveInspector.closeInspector();

    if (window.innerWidth <= 768 && state.sidebarOpen) {
      state.sidebarOpen = false;
      syncSidebarUi();
    }

    setAirflow(Boolean(step.airflow));
    if (step.cabling !== undefined) setCablingVisible(Boolean(step.cabling));

    if (step.mode === "proxmox") {
      setMode("proxmox");
      if (step.triggerMigration) {
        setTimeout(() => proxmoxCtrl.triggerLiveMigration(), 250);
      }
    } else {
      setMode("hardware");
      setTargetExplode(step.explodePct);
      if (step.selectPartId) {
        setPartVisibility(step.selectPartId, true);
        selectPart(step.selectPartId, false);
      }
      if (step.camPreset) setCameraPreset(step.camPreset, false);
    }
    sceneCtrl.requestRender();
  },
  onExit: () => {
    updateContextPill();
    sceneCtrl.requestRender();
  },
});

function syncOsButton() {
  const stack = osCockpitCtrl.getStack();
  if (btnModeOs) btnModeOs.classList.toggle("active", osCockpitCtrl.isOpen());
  const pveBtn = document.getElementById("btn-qsb-pve");
  const almaBtn = document.getElementById("btn-qsb-alma");
  if (pveBtn) {
    const active = stack !== "almalinux";
    pveBtn.classList.toggle("active", active);
    pveBtn.setAttribute("aria-pressed", String(active));
  }
  if (almaBtn) {
    const active = stack === "almalinux";
    almaBtn.classList.toggle("active", active);
    almaBtn.setAttribute("aria-pressed", String(active));
  }
  if (typeof proxmoxCtrl?.setOsBrand === "function") {
    proxmoxCtrl.setOsBrand(stack);
  }
}

function syncAudioButton() {
  if (!btnAudioMute) return;
  const muted = audioCtrl.isMuted();
  btnAudioMute.innerHTML = muted
    ? `<svg class="mode-ico-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>`
    : `<svg class="mode-ico-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>`;
  btnAudioMute.classList.toggle("unmuted", !muted);
  btnAudioMute.setAttribute("aria-pressed", String(!muted));
}

// ==================== DRIVE ANATOMY FLOATING INSPECTOR UI (9L SN861 / 10L HC590 + SEEK/PARK) ====================
function renderDriveInspectorUI() {
  if (!driveInspectorPanel) return;
  const snap = driveInspector.getSnapshot();
  driveInspectorPanel.classList.toggle("hidden", !snap.open);
  if (btnModeDrive) btnModeDrive.classList.toggle("active", snap.open);
  if (!snap.open) return;

  const cs = getLang() === "cs";
  const prof = snap.profile;
  const selLayer = prof.layers[snap.selectedLayerIdx] || prof.layers[0];
  const jbodOpen = modelCtrl.getJbodCoverOpen();

  const layerBtns = prof.layers
    .map((layer, idx) => {
      const title = cs ? layer.titleCs : layer.titleEn;
      return `<button type="button" class="di-layer-btn ${idx === snap.selectedLayerIdx ? "active" : ""}" data-di-layer="${idx}">${title}</button>`;
    })
    .join("");

  const hc590ControlsHtml =
    snap.activeDriveId === "hc590"
      ? `
      <div class="di-mech-row" role="group" aria-label="HDD Actuator Seek or Park">
        <button type="button" class="di-mech-btn ${snap.hddSeekMode === "seek" ? "active" : ""}" data-di-seek="seek">${t("btnHddSeek")}</button>
        <button type="button" class="di-mech-btn ${snap.hddSeekMode === "park" ? "park-active" : ""}" data-di-seek="park">${t("btnHddPark")}</button>
      </div>
      <button type="button" class="btn-small btn-secondary jbod-cover-btn ${jbodOpen ? "active" : ""}" data-di-jbod-cover="1">
        ${jbodOpen ? t("btnJbodCoverClose") : t("btnJbodCoverOpen")}
      </button>
    `
      : "";

  driveInspectorPanel.innerHTML = `
    <div class="di-head">
      <h3>🔬 ${t("driveAnatomyTitle")}</h3>
      <button type="button" class="tour-close" data-di-close="1" aria-label="${t("driveClose")}">✕</button>
    </div>
    <div class="di-switcher" role="tablist">
      <button type="button" class="di-switch-btn ${snap.activeDriveId === "sn861" ? "active" : ""}" data-di-drive="sn861">WD SN861 (9L NVMe)</button>
      <button type="button" class="di-switch-btn ${snap.activeDriveId === "hc590" ? "active" : ""}" data-di-drive="hc590">WD HC590 (10L HDD)</button>
    </div>
    <div class="di-spec-line">${prof.normSpec}</div>
    <div class="di-slider-row">
      <span>${t("driveExplodeLabel")}</span>
      <input type="range" min="0" max="100" step="1" value="${snap.explodePct}" data-di-explode="1" aria-label="${t("driveExplodeLabel")}" />
      <span class="eng-mono-val" data-di-pct="1">${snap.explodePct}%</span>
    </div>
    ${hc590ControlsHtml}
    <div class="di-layers">${layerBtns}</div>
    <div class="di-layer-desc">${cs ? selLayer.descCs : selLayer.descEn}</div>
    <div class="di-role-box">${cs ? prof.roleCs : prof.roleEn}</div>
    <div class="di-actions">
      <button type="button" class="btn-small btn-secondary" data-di-focus="1">🎯 ${t("driveFocusCam")}</button>
      <button type="button" class="btn-small" data-di-close="1">${t("driveClose")}</button>
    </div>
  `;
}

if (driveInspectorPanel) {
  driveInspectorPanel.addEventListener("click", (e) => {
    const btn = e.target.closest("button");
    if (!btn) return;
    if (btn.dataset.diClose) {
      driveInspector.closeInspector();
      return;
    }
    if (btn.dataset.diDrive) {
      driveInspector.openInspector(btn.dataset.diDrive, 85);
      return;
    }
    if (btn.dataset.diLayer !== undefined) {
      driveInspector.selectLayer(Number(btn.dataset.diLayer));
      return;
    }
    if (btn.dataset.diSeek) {
      driveInspector.setHddSeekMode(btn.dataset.diSeek);
      return;
    }
    if (btn.dataset.diJbodCover) {
      setJbodCoverOpen(!modelCtrl.getJbodCoverOpen());
      renderDriveInspectorUI();
      return;
    }
    if (btn.dataset.diFocus) {
      driveInspector.focusCameraOnActiveDrive();
    }
  });
  driveInspectorPanel.addEventListener("input", (e) => {
    const inp = e.target.closest("[data-di-explode]");
    if (!inp) return;
    const val = Number(inp.value);
    driveInspector.setExplodePct(val);
    const pctEl = driveInspectorPanel.querySelector("[data-di-pct]");
    if (pctEl) pctEl.textContent = `${Math.round(val)}%`;
  });
}

// ==================== NETWORK TOPOLOGY, 7 CABLE LAYERS & HINGED JBOD COVER ====================
async function switchNetworkVariant(variantId) {
  networkCtrl.setVariant(variantId);
  modelCtrl.applyNetworkVisibility(networkCtrl.getNodeVisibilityMap());
  renderNetworkControlsUI();
  const loadRes = await modelCtrl.ensureVariantGearLoaded(networkCtrl.state.variantId);
  stepEngineeringEngines(0.016, true);
  renderNetworkControlsUI();
  sceneCtrl.requestRender();
  return loadRes;
}

function setCableLayer(layerKey, visible) {
  networkCtrl.setLayerVisible(layerKey, visible);
  modelCtrl.applyNetworkVisibility(networkCtrl.getNodeVisibilityMap());
  const anyCableOn =
    networkCtrl.state.layers.patchcordsFront ||
    networkCtrl.state.layers.dac25g100g ||
    networkCtrl.state.layers.oobIpmiRear ||
    networkCtrl.state.layers.sas4Multipath ||
    networkCtrl.state.layers.power2nPe;
  state.cablingVisible = anyCableOn;
  if (btnCabling) {
    btnCabling.classList.toggle("active", anyCableOn);
    btnCabling.setAttribute("aria-pressed", String(anyCableOn));
  }
  renderNetworkControlsUI();
  stepEngineeringEngines(0.016, true);
  sceneCtrl.requestRender();
  return networkCtrl.state.layers[layerKey];
}

function setAllCablesVisible(visible) {
  networkCtrl.setAllCablesVisible(visible);
  modelCtrl.applyNetworkVisibility(networkCtrl.getNodeVisibilityMap());
  state.cablingVisible = Boolean(visible);
  if (btnCabling) {
    btnCabling.classList.toggle("active", state.cablingVisible);
    btnCabling.setAttribute("aria-pressed", String(state.cablingVisible));
  }
  renderNetworkControlsUI();
  sceneCtrl.requestRender();
  return state.cablingVisible;
}

function toggleGearExplode(gearId, force = null) {
  networkCtrl.toggleGearExplode(gearId, force);
  const exploded = Boolean(networkCtrl.state.gearExploded[gearId]);
  modelCtrl.setGearExploded(gearId, exploded);
  renderNetworkControlsUI();
  renderSelectedPartCard();
  sceneCtrl.requestRender();
  return exploded;
}

function setJbodCoverOpen(open) {
  const res = modelCtrl.setJbodCoverOpen(open);
  if (physDom.btnJbodCoverToggle) {
    physDom.btnJbodCoverToggle.classList.toggle("active", res);
    physDom.btnJbodCoverToggle.setAttribute("aria-pressed", String(res));
    physDom.btnJbodCoverToggle.textContent = res ? t("btnJbodCoverClose") : t("btnJbodCoverOpen");
  }
  if (driveInspector.state.open) renderDriveInspectorUI();
  sceneCtrl.requestRender();
  return res;
}

function renderNetworkControlsUI() {
  const cs = getLang() === "cs";
  const snap = networkCtrl.getSnapshot(proxmoxCtrl.state.telemetry.netGbps || 12.0);
  const v = snap.variant;

  if (physDom.netPowerPill) {
    physDom.netPowerPill.textContent = `${Math.round(snap.powerLoads.totalNetworkDcW)} W DC`;
  }
  physDom.netVariantBtns.forEach((btn) => {
    const isAct = btn.dataset.netVariant === v.id;
    btn.classList.toggle("active", isAct);
    btn.setAttribute("aria-pressed", String(isAct));
  });
  if (physDom.netDesc) {
    physDom.netDesc.textContent = cs ? v.descCs : v.descEn;
  }

  // Per-device sister-gear cover teardown buttons
  if (physDom.gearExplodeRow) {
    physDom.gearExplodeRow.innerHTML = snap.activeGearIds
      .map((gId) => {
        const g = EXTERNAL_GEAR_CATALOG[gId];
        const isOpen = Boolean(snap.gearExploded[gId]);
        const shortName =
          gId === "ccr2216" ? "U18 CCR2216" : gId === "crs518" ? "U16 CRS518" : gId === "fg200g" ? "U17 FG-200G" : "U17 PA-3410";
        return `<button type="button" class="btn-gear-cover ${isOpen ? "active" : ""}" data-gear-explode="${gId}" aria-pressed="${isOpen}" title="${g.model}">${isOpen ? "📂" : "🔧"} ${shortName}</button>`;
      })
      .join("");
  }

  // 7 Cable layers + Blanking Panels buttons
  physDom.cableLayerBtns.forEach((btn) => {
    const key = btn.dataset.cableLayer;
    const isOn = Boolean(snap.layers[key]);
    btn.classList.toggle("active", isOn);
    btn.setAttribute("aria-pressed", String(isOn));
  });

  const anyCableOn =
    snap.layers.patchcordsFront ||
    snap.layers.dac25g100g ||
    snap.layers.oobIpmiRear ||
    snap.layers.sas4Multipath ||
    snap.layers.power2nPe;
  if (physDom.btnCablesAllToggle) {
    physDom.btnCablesAllToggle.classList.toggle("active", anyCableOn);
    physDom.btnCablesAllToggle.textContent = anyCableOn ? t("btnAllCablesOff") : t("btnAllCablesOn");
  }

  if (physDom.blankingWarn) {
    physDom.blankingWarn.classList.toggle("hidden", snap.layers.blankingPanels);
  }
}

// ==================== ENGINEERING PHYSICS, 2N POWER & STORAGE SYNC ====================
function syncDriveHotSwapAndUi() {
  modelCtrl.syncDriveHotSwapVisuals(
    storageEngine.state.nvmeBays,
    storageEngine.state.jbodSlots,
    driveInspector.state
  );
  renderStorageMatrixUI();
}

function renderStorageMatrixUI() {
  const st = latestStorageSnap || storageEngine.evaluateAll();
  const cs = getLang() === "cs";

  if (physDom.nvmeMatrix) {
    physDom.nvmeMatrix.innerHTML = storageEngine.state.nvmeBays
      .map((b) => {
        const lbl = b.state === "resilvering" ? `B${b.index} ${Math.round(b.resilverProgress * 100)}%` : `B${b.index}`;
        return `<button type="button" class="drive-bay-btn ${b.state}" data-bay-pool="nvme" data-bay-idx="${b.index}" title="${b.device} (${b.state.toUpperCase()})">${lbl}</button>`;
      })
      .join("");
  }

  if (physDom.jbodMatrix) {
    physDom.jbodMatrix.innerHTML = storageEngine.state.jbodSlots
      .map((b) => {
        const lbl = b.state === "resilvering" ? `S${b.index} ${Math.round(b.resilverProgress * 100)}%` : `S${b.index}`;
        return `<button type="button" class="drive-bay-btn ${b.state}" data-bay-pool="jbod" data-bay-idx="${b.index}" title="${b.device} (${b.state.toUpperCase()})">${lbl}</button>`;
      })
      .join("");
  }

  const setHealthPill = (el, health) => {
    if (!el) return;
    el.textContent = health;
    el.className = `eng-pill ${health === "ONLINE" ? "ok" : health === "FAULTED" ? "err" : "warn"}`;
  };
  setHealthPill(physDom.nvmeHealth, st.nvme.health);
  setHealthPill(physDom.jbodHealth, st.jbod.health);

  if (physDom.nvmeStats) {
    physDom.nvmeStats.textContent = `${st.nvme.usableTb}/${st.nvme.rawTb} TB • R ${st.nvme.maxReadGBs} / W ${st.nvme.maxWriteGBs} GB/s • ${st.nvme.writeIopsK}k IOPS`;
  }
  if (physDom.jbodStats) {
    physDom.jbodStats.textContent = `${st.jbod.usableTb}/${st.jbod.rawTb} TB • R ${st.jbod.maxReadGBs} / W ${st.jbod.maxWriteGBs} GB/s • ${st.jbod.writeIopsK}k IOPS`;
  }
  if (physDom.bottleneckBadge) {
    const isWarn = st.nvme.bottleneckCode === "NET_25G_BOTTLENECK";
    physDom.bottleneckBadge.textContent = cs ? st.nvme.bottleneckCs : st.nvme.bottleneckEn;
    physDom.bottleneckBadge.classList.toggle("warn", isWarn);
  }
  if (physDom.btnFabric25g) physDom.btnFabric25g.classList.toggle("active", st.fabricId === "2x25g");
  if (physDom.btnFabric100g) physDom.btnFabric100g.classList.toggle("active", st.fabricId === "2x100g");
  if (physDom.nvmeTopo) physDom.nvmeTopo.value = storageEngine.state.nvmeTopology;
  if (physDom.jbodTopo) physDom.jbodTopo.value = storageEngine.state.jbodTopology;
  if (physDom.hybridToggle) physDom.hybridToggle.checked = storageEngine.state.hybridSpecialVdev;

  if (physDom.cliOut) {
    physDom.cliOut.textContent = storageEngine.formatCliStatus("nvme");
  }
}

function renderPhysicsUI() {
  const pw = latestPowerSnap;
  const ph = latestPhysicsSnap;
  if (!pw || !ph) return;

  // Breakers
  const b = pw.breakers;
  const toggleBtn = (el, on) => {
    if (!el) return;
    el.classList.toggle("on", on);
    el.setAttribute("aria-pressed", String(on));
  };
  toggleBtn(physDom.btnGridMains, b.gridMainsOnline);
  toggleBtn(physDom.btnFeedA, b.feedABreakerOn);
  toggleBtn(physDom.btnFeedB, b.feedBBreakerOn);
  toggleBtn(physDom.btnPve1Psu1, b.pve1Psu1On);
  toggleBtn(physDom.btnPve1Psu2, b.pve1Psu2On);
  if (physDom.btnUpsWarp) {
    const warped = powerEngine.state.timeWarp > 1.5;
    physDom.btnUpsWarp.classList.toggle("warp-on", warped);
    physDom.btnUpsWarp.setAttribute("aria-pressed", String(warped));
  }
  if (physDom.btnUpsChem) {
    physDom.btnUpsChem.textContent =
      powerEngine.state.batteryProfileId === "lifepo4" ? "LiFePO4 768Wh" : "VRLA 648Wh";
  }

  // UPS & 2N Power Telemetry
  if (physDom.upsModePill) {
    physDom.upsModePill.textContent = pw.ups.mode;
    const cls =
      pw.ups.mode === "ONLINE" || pw.ups.mode === "CHARGING"
        ? "ok"
        : pw.ups.mode === "DEPLETED" || pw.ups.mode === "LOW_BATTERY_FSD"
        ? "err"
        : "warn";
    physDom.upsModePill.className = `eng-pill ${cls}`;
  }
  if (physDom.upsSocVal) {
    physDom.upsSocVal.textContent = `${pw.ups.socPct}% • ${pw.ups.runtimeMin}m • ${pw.ups.loadPct}%`;
  }
  if (physDom.upsSocBar) {
    physDom.upsSocBar.style.width = `${pw.ups.socPct}%`;
    physDom.upsSocBar.className = `tel-fill ${
      pw.ups.socPct <= 20 ? "fill-red" : pw.ups.socPct <= 50 ? "fill-amber" : "fill-green"
    }`;
  }
  const p1 = pw.devices.pve1;
  const effPct = p1.acTotalW > 1 ? Math.round((p1.dcTotalW / p1.acTotalW) * 100) : 0;
  if (physDom.pve1DcAc) {
    physDom.pve1DcAc.textContent = `${Math.round(p1.dcTotalW)}W → ${Math.round(p1.acTotalW)}W (${effPct}%)`;
  }
  if (physDom.rackTotal) {
    physDom.rackTotal.textContent = `${Math.round(pw.rack.equipmentAcW)}W • ${Math.round(pw.rack.btuPerHour)} BTU/h`;
  }
  if (physDom.pduA) {
    physDom.pduA.textContent = `${Math.round(pw.pduA.acW)}W • ${pw.pduA.amps.toFixed(1)}A (PF ${pw.pduA.pf.toFixed(2)})`;
  }
  if (physDom.pduB) {
    physDom.pduB.textContent = `${Math.round(pw.pduB.acW)}W • ${pw.pduB.amps.toFixed(1)}A (PF ${pw.pduB.pf.toFixed(2)})`;
  }

  // Thermodynamics & JL1 Intrusion Alarm
  if (physDom.ambientSlider && document.activeElement !== physDom.ambientSlider) {
    physDom.ambientSlider.value = String(physicsEngine.state.ambientTempC);
  }
  if (physDom.ambientVal) physDom.ambientVal.textContent = `${ph.ambientTempC.toFixed(1)} °C`;
  if (physDom.cpuTemp) {
    physDom.cpuTemp.textContent = `${ph.cpuTempC.toFixed(1)} °C${ph.thermalThrottling ? " (PROCHOT!)" : ""}`;
  }
  if (physDom.exhaustTemp) {
    physDom.exhaustTemp.textContent = `${ph.exhaustTempC.toFixed(1)} °C (+${ph.deltaTAirC.toFixed(1)})`;
  }
  if (physDom.fanRpmDba) {
    physDom.fanRpmDba.textContent = `${Math.round(ph.fanRpm).toLocaleString()} RPM • ${ph.noiseDba.toFixed(1)} dBA`;
  }
  if (physDom.effCfm) {
    physDom.effCfm.textContent = `${ph.effectiveHeatsinkCfm.toFixed(1)} CFM (${Math.round(ph.ductEfficiency * 100)}%)`;
  }
  if (physDom.maintToggle) physDom.maintToggle.checked = physicsEngine.state.maintenanceMode;

  if (physDom.jl1Pill) {
    physDom.jl1Pill.textContent = ph.chassisIntrusionAlarm
      ? "JL1 ALARM!"
      : ph.maintenanceMode
      ? "MAINT OFF"
      : "JL1 OK";
    physDom.jl1Pill.className = `eng-pill ${ph.chassisIntrusionAlarm ? "err" : ph.maintenanceMode ? "warn" : "ok"}`;
  }
  if (physDom.jl1Box) physDom.jl1Box.classList.toggle("hidden", !ph.chassisIntrusionAlarm);
  if (jl1AlarmBanner) jl1AlarmBanner.classList.toggle("hidden", !ph.chassisIntrusionAlarm);

  renderNetworkControlsUI();
  renderStorageMatrixUI();
}

function stepEngineeringEngines(dtSec, forceUi = false) {
  const pveSt = proxmoxCtrl.state;
  const podLoad = osCockpitCtrl.getPodmanExtraLoad();
  const activeVcpu = (pveSt.telemetry.usedVcpu || 0) + podLoad.vcpu;
  const activeRamGb = (pveSt.telemetry.usedRamGb || 0) + podLoad.ramGb;
  const activeIopsK = (pveSt.telemetry.iopsK || 0) + podLoad.iopsK;
  const activeNetGbps = (pveSt.telemetry.netGbps || 12.0) + podLoad.netGbps;

  const cpuLoad01 = pveSt.ha.active ? 0.02 : Math.min(1.0, activeVcpu / 64);
  const ioActivity01 = Math.min(1.0, 0.12 + activeIopsK / 450 + (pveSt.ceph.active ? 0.55 : 0));

  latestNetLoads = networkCtrl.computeNetworkPowerLoads(activeNetGbps);
  storageEngine.setClusterHealthyPeers(pveSt.ha.active ? 1 : 2);
  latestStorageSnap = storageEngine.step(dtSec, ioActivity01, physicsEngine.state.ambientTempC);

  const prevPve1Powered = latestPowerSnap ? latestPowerSnap.devices.pve1.powered : true;
  const prevSinglePsu = latestPowerSnap ? !latestPowerSnap.devices.pve1.redundant : false;

  latestPhysicsSnap = physicsEngine.step(dtSec, {
    serverPowered: prevPve1Powered && !pveSt.ha.active,
    cpuLoad01,
    ramUsedGb: activeRamGb,
    totalRamGb: 512,
    nvmeDcW: latestStorageSnap.nvmeDcW,
    fabricId: latestStorageSnap.fabricId,
    explodePct: state.explodeProgress * 100,
    singlePsuBoost: prevSinglePsu || pveSt.psuFailover,
    blankingPanelsInstalled: networkCtrl.state.layers.blankingPanels,
  });

  latestPowerSnap = powerEngine.step(
    dtSec,
    {
      pve1DcW: latestPhysicsSnap.dcBreakdownW.totalDcW,
      jbodDcW: latestStorageSnap.jbodTotalDcW,
      torDcW: latestNetLoads.switchDcW,
      routerDcW: latestNetLoads.routerDcW,
      ngfwDcW: latestNetLoads.ngfwDcW,
      oobDcW: latestNetLoads.oobDcW,
    },
    {
      onNutGracefulShutdown: () => {
        proxmoxCtrl.gracefulShutdownAllVms();
        osCockpitCtrl.stopAllPodsForNut();
        osCockpitCtrl.logTask("nut-upsmon", "UPS ≤20% SoC (OB LB FSD): Graceful VM & Podman shutdown triggered!");
      },
    }
  );

  // Sync audio synthesizer (stays silent unless unmuted by user!)
  audioCtrl.update({
    fanRpm: latestPhysicsSnap.fanRpm,
    coverRemoved: latestPhysicsSnap.coverRemoved,
    upsMode: latestPowerSnap.ups.mode,
  });

  // Update 3D drive bay tints immediately when a resilver finishes
  if (latestStorageSnap.anyResilvering !== lastResilverWasActive) {
    lastResilverWasActive = latestStorageSnap.anyResilvering;
    modelCtrl.syncDriveHotSwapVisuals(
      storageEngine.state.nvmeBays,
      storageEngine.state.jbodSlots,
      driveInspector.state
    );
  }

  const now = performance.now();
  if (forceUi || now - lastEngUiSyncMs >= 320) {
    lastEngUiSyncMs = now;
    proxmoxCtrl.applyLivePhysicsTelemetry(latestPhysicsSnap, latestPowerSnap);
    renderPhysicsUI();
    osCockpitCtrl.recordTelemetrySample({
      physicsSnap: latestPhysicsSnap,
      powerSnap: latestPowerSnap,
      storageSnap: latestStorageSnap,
    });
    if (osCockpitCtrl.isOpen()) osCockpitCtrl.render();
  }
}

// ==================== CAMERA PRESETS ====================
function getCameraPreset(name) {
  const rb = modelCtrl.runtimeBounds;
  const rackCenter = new THREE.Vector3(0, 0.5, 0);
  if (!rb.rack.isEmpty()) rb.rack.getCenter(rackCenter);

  const pve1Box = modelCtrl.getPve1LiveBox();
  const pve1Center = new THREE.Vector3(0, 0.566, 0.7);
  if (!pve1Box.isEmpty()) pve1Box.getCenter(pve1Center);

  const pve1SlidCenter = new THREE.Vector3(0, 0.57, 0.71);
  if (!rb.pve1Slid.isEmpty()) rb.pve1Slid.getCenter(pve1SlidCenter);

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

function setCameraPreset(name, autoExplode = true) {
  camButtons.forEach((btn) => btn.classList.toggle("active", btn.dataset.cam === name));

  if (autoExplode) {
    if (name === "board" && state.targetExplode < 0.85) {
      setTargetExplode(100);
    } else if ((name === "pve1" || name === "rear" || name === "top") && state.targetExplode < 0.25) {
      setTargetExplode(SLIDE_OUT_PCT);
    } else if (name === "proxmox") {
      if (state.targetExplode < 0.25) setTargetExplode(SLIDE_OUT_PCT);
      proxmoxCtrl.setVisible(true);
      updateContextPill();
    }
  }

  const preset = getCameraPreset(name);
  sceneCtrl.tweenCamera(preset.pos, preset.target, 720, true);
}

// ==================== EXPLODE ANIMATION SCRUBBING ====================
function applyExplode(value01, syncSlider = true) {
  state.explodeProgress = modelCtrl.applyExplodeNorm(value01);

  const pct = Math.round(state.explodeProgress * 100);
  if (syncSlider && !state.isScrubbingSlider) {
    explodeSlider.value = String((state.explodeProgress * 100).toFixed(1));
  }
  explodeValue.textContent = `${pct} %`;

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
  if (immediate || sceneCtrl.prefersReducedMotion) {
    applyExplode(norm, true);
    stepEngineeringEngines(0.016, true);
  }
  sceneCtrl.requestRender();
}

// ==================== CONTEXT PILL ====================
function updateContextPill() {
  if (tourCtrl.isActive() || (latestPhysicsSnap && latestPhysicsSnap.chassisIntrusionAlarm)) {
    contextPill.classList.add("hidden");
    return;
  }

  if (proxmoxCtrl.state.migration.active) {
    contextPill.classList.remove("hidden");
    contextPill.classList.add("proxmox-live");
    contextPillText.innerHTML = t("pillMigrating", {
      from: proxmoxCtrl.state.migration.fromHost,
      to: proxmoxCtrl.state.migration.toHost,
    });
    return;
  }

  if (state.mode === "proxmox") {
    const runningCount = proxmoxCtrl.state.vms.filter((v) => v.running).length;
    const vm101 = proxmoxCtrl.state.vms.find((v) => v.id === "vm101");
    contextPill.classList.remove("hidden");
    contextPill.classList.add("proxmox-live");
    contextPillText.innerHTML = t("pillProxmox", {
      running: runningCount,
      host: vm101?.host || "pve1",
    });
    return;
  }

  if (state.airflowActive) {
    contextPill.classList.remove("hidden");
    contextPill.classList.remove("proxmox-live");
    contextPillText.innerHTML = t("pillAirflow");
    return;
  }

  contextPill.classList.remove("proxmox-live");
  if (state.explodeProgress < 0.14) {
    contextPill.classList.remove("hidden");
    contextPillText.innerHTML = t("pillSeated");
  } else if (state.explodeProgress < 0.65) {
    contextPill.classList.remove("hidden");
    contextPillText.innerHTML = t("pillSlid");
  } else {
    contextPill.classList.add("hidden");
  }
}

contextPill.addEventListener("click", () => {
  if (proxmoxCtrl.state.migration.active) return;
  if (state.mode === "proxmox") {
    proxmoxCtrl.triggerLiveMigration();
    return;
  }
  if (state.airflowActive) {
    setAirflow(false);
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
  sceneCtrl.tweenCamera(preset.pos, preset.target, 760, true);
  camButtons.forEach((b) => b.classList.toggle("active", b.dataset.cam === "pve1"));
}

// ==================== PART SELECTION, VISIBILITY & AIRFLOW ====================
function focusPart(partId) {
  const node = modelCtrl.partNodes.get(partId);
  if (!node || !sceneCtrl.camera || !sceneCtrl.controls) return;
  const box = new THREE.Box3();
  node.updateWorldMatrix(true, true);
  box.setFromObject(node);
  if (box.isEmpty()) return;

  const center = new THREE.Vector3();
  const size = new THREE.Vector3();
  box.getCenter(center);
  box.getSize(size);

  const radius = Math.max(size.length() * 0.5, 0.14);
  const dist = THREE.MathUtils.clamp(radius * 2.55, 0.34, 1.85);
  const dir = new THREE.Vector3(-0.55, 0.52, 0.85).normalize();
  const camPos = center.clone().addScaledVector(dir, dist);

  sceneCtrl.tweenCamera([camPos.x, camPos.y, camPos.z], [center.x, center.y, center.z], 650, true);
}

function renderSelectedPartCard() {
  const lang = getLang();
  if (!state.selectedPartId) {
    detailIndexEl.textContent = "1U";
    detailCategoryEl.textContent = "Supermicro A+ CloudDC";
    detailDimsEl.textContent = "437×600×43 mm";
    detailPnEl.textContent = "AS-1115CS-TNR / H13SSW";
    detailTitleEl.textContent = t("defaultTitle");
    detailDescEl.innerHTML = t("defaultDesc");
    detailSpecsEl.innerHTML = "";
    detailSourceRefEl.textContent = t("defaultSourceRef");
    detailActionsEl.classList.add("hidden");
    mobileSheetLabel.textContent = t("mobileSheetDefault");
    return;
  }

  const rawPart = PARTS_BY_ID.get(state.selectedPartId);
  if (!rawPart) return;
  const part = getLocalizedPart(rawPart, lang);

  detailIndexEl.textContent = String(part.num);
  detailCategoryEl.textContent = part.categoryLabel;
  detailDimsEl.textContent = `${part.dimensionsMm[0]}×${part.dimensionsMm[1]}×${part.dimensionsMm[2]} mm`;
  detailPnEl.textContent = part.partNumber;
  detailTitleEl.textContent = part.title;
  detailDescEl.textContent = part.desc;
  detailSourceRefEl.textContent = `${t("docPrefix")} ${part.sourceRef}`;

  detailSpecsEl.innerHTML = "";
  part.specs.forEach((s) => {
    const li = document.createElement("li");
    li.textContent = s;
    detailSpecsEl.appendChild(li);
  });

  detailActionsEl.classList.remove("hidden");
  btnTogglePart.textContent = modelCtrl.isPartHidden(part.id) ? t("btnShowPart") : t("btnHidePart");
  if (btnGearExplode) {
    if (part.gearId) {
      const isExp = Boolean(networkCtrl.state.gearExploded[part.gearId]);
      btnGearExplode.classList.remove("hidden");
      btnGearExplode.textContent = isExp ? t("netCloseCover") : t("netExplodeCover");
      btnGearExplode.dataset.gearId = part.gearId;
    } else {
      btnGearExplode.classList.add("hidden");
    }
  }
  if (linkGearRepo) {
    if (part.repoUrl) {
      linkGearRepo.classList.remove("hidden");
      linkGearRepo.href = part.repoUrl;
    } else {
      linkGearRepo.classList.add("hidden");
    }
  }
  mobileSheetLabel.textContent = `#${part.num} ${part.title.split(" ").slice(0, 2).join(" ")}`;
}

function selectPart(partId, shouldFocus = false) {
  const part = PARTS_BY_ID.get(partId);
  if (!part) return;

  state.selectedPartId = partId;
  modelCtrl.updateAllPartHighlights(state.selectedPartId, state.hoveredPartId, state.mode);
  renderSelectedPartCard();

  partRows.forEach((row, id) => row.classList.toggle("active", id === partId));
  hotspotEls.forEach((el, id) => el.classList.toggle("active", id === partId));
  schematicCtrl.syncHighlight();

  const activeRow = partRows.get(partId);
  if (activeRow && state.sidebarOpen && state.sidebarTab === "hardware") {
    activeRow.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  if (shouldFocus) {
    if (part.minExplodeToInspect > 0 && state.targetExplode * 100 < part.minExplodeToInspect - 5) {
      setTargetExplode(part.minExplodeToInspect);
      setTimeout(() => focusPart(partId), 260);
    } else {
      focusPart(partId);
    }
  }
}

function setPartVisibility(partId, visible) {
  modelCtrl.setPartVisibility(partId, visible);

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
    btnHideRackSidebar.textContent = visible ? t("btnHideRack") : t("btnShowRack");
  }

  if (partId === "Rack_Cabling") {
    state.cablingVisible = visible;
    if (btnCabling) {
      btnCabling.classList.toggle("active", visible);
      btnCabling.setAttribute("aria-pressed", String(visible));
    }
  }

  if (state.selectedPartId === partId) {
    btnTogglePart.textContent = visible ? t("btnHidePart") : t("btnShowPart");
  }
}

function setCablingVisible(visible) {
  setPartVisibility("Rack_Cabling", Boolean(visible));
  return state.cablingVisible;
}

function togglePartVisibility(partId) {
  setPartVisibility(partId, modelCtrl.isPartHidden(partId));
}

function showAllParts() {
  PARTS_DATA.forEach((p) => setPartVisibility(p.id, true));
}

function setAirflow(on) {
  state.airflowActive = airflow.setEnabled(Boolean(on));
  if (btnAirflow) {
    btnAirflow.classList.toggle("active", state.airflowActive);
    btnAirflow.setAttribute("aria-pressed", String(state.airflowActive));
  }
  if (state.airflowActive && state.targetExplode < 0.25) {
    setTargetExplode(SLIDE_OUT_PCT);
  }
  updateContextPill();
  sceneCtrl.requestRender();
  return state.airflowActive;
}

// ==================== BUILD PARTS LIST, FILTERS & 3D HOTSPOTS ====================
function buildPartsUI() {
  const lang = getLang();
  partsFiltersEl.innerHTML = "";
  partsListEl.innerHTML = "";
  hotspotsLayer.innerHTML = "";
  partRows.clear();
  hotspotEls.clear();

  CATEGORY_FILTERS.forEach((flt) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `filter-pill${flt.key === state.activeFilter ? " active" : ""}`;
    btn.textContent = lang === "en" && flt.label_en ? flt.label_en : flt.label;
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

  PARTS_DATA.forEach((rawPart) => {
    const part = getLocalizedPart(rawPart, lang);
    const hidden = modelCtrl.isPartHidden(part.id);

    const row = document.createElement("div");
    row.className = `part-row${state.selectedPartId === part.id ? " active" : ""}${hidden ? " dimmed" : ""}`;
    if (state.activeFilter !== "all" && part.filterGroup !== state.activeFilter) {
      row.classList.add("hidden");
    }
    row.setAttribute("role", "listitem");
    row.setAttribute("tabindex", "0");
    row.dataset.partId = part.id;
    row.innerHTML = `
      <span class="part-num">${part.num}</span>
      <span class="part-meta">
        <span class="part-name">${part.title}</span>
        <span class="part-sub">${part.partNumber}</span>
      </span>
      <button class="btn-eye" type="button" title="${t("btnHidePart")}" aria-label="${part.title}">${hidden ? "🚫" : "👁"}</button>
    `;

    const activateRow = () => {
      selectPart(part.id, true);
      if (window.innerWidth <= 768) {
        state.sidebarOpen = false;
        syncSidebarUi();
      }
    };

    row.addEventListener("click", (e) => {
      if (e.target.closest(".btn-eye")) return;
      activateRow();
    });
    row.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        activateRow();
      }
    });
    row.querySelector(".btn-eye").addEventListener("click", (e) => {
      e.stopPropagation();
      togglePartVisibility(part.id);
    });
    partsListEl.appendChild(row);
    partRows.set(part.id, row);

    const hs = document.createElement("button");
    hs.type = "button";
    hs.className = `hotspot hidden-pin${state.selectedPartId === part.id ? " active" : ""}${hidden ? " dimmed" : ""}`;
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

// ==================== GALLERY & WEBP/LAZY VIDEO UI ====================
function buildGalleryUI() {
  const lang = getLang();

  videoChaptersEl.innerHTML = "";
  VIDEO_CHAPTERS.forEach((ch, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `chapter-btn${idx === 0 ? " active" : ""}`;
    btn.dataset.timeSec = String(ch.timeSec);
    const title = lang === "en" && ch.title_en ? ch.title_en : ch.title;
    const desc = lang === "en" && ch.desc_en ? ch.desc_en : ch.desc;
    btn.innerHTML = `
      <span class="chapter-time">${ch.timeLabel}</span>
      <span class="chapter-title">${title}</span>
      <span class="chapter-desc">${desc}</span>
    `;
    btn.addEventListener("click", () => {
      if (showcaseVideo.preload === "none") {
        showcaseVideo.preload = "auto";
        showcaseVideo.load();
      }
      showcaseVideo.currentTime = ch.timeSec;
      showcaseVideo.play().catch(() => {});
      videoChaptersEl.querySelectorAll(".chapter-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
    videoChaptersEl.appendChild(btn);
  });

  renderThumbsEl.innerHTML = "";
  function showRender(idx) {
    state.activeRenderIdx = idx;
    const item = GALLERY_RENDERS[idx] || GALLERY_RENDERS[0];
    const title = lang === "en" && item.title_en ? item.title_en : item.title;
    const caption = lang === "en" && item.caption_en ? item.caption_en : item.caption;

    if (renderPreviewPic) {
      const sourceEl = renderPreviewPic.querySelector("source");
      const imgEl = renderPreviewPic.querySelector("img");
      if (sourceEl) sourceEl.srcset = item.webp;
      if (imgEl) {
        imgEl.src = item.src;
        imgEl.alt = title;
      }
    }
    renderPreviewCaption.textContent = caption;
    renderThumbsEl.querySelectorAll(".render-thumb").forEach((el, i) => {
      el.classList.toggle("active", i === idx);
    });
  }

  GALLERY_RENDERS.forEach((r, idx) => {
    const title = lang === "en" && r.title_en ? r.title_en : r.title;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `render-thumb${idx === state.activeRenderIdx ? " active" : ""}`;
    btn.innerHTML = `
      <picture>
        <source srcset="${r.webp}" type="image/webp" />
        <img src="${r.src}" alt="${title}" loading="lazy" />
      </picture>
      <span>${title}</span>
    `;
    btn.addEventListener("click", () => showRender(idx));
    renderThumbsEl.appendChild(btn);
  });
  showRender(state.activeRenderIdx);
}

showcaseVideo.addEventListener("timeupdate", () => {
  const cur = showcaseVideo.currentTime;
  let activeIdx = 0;
  VIDEO_CHAPTERS.forEach((ch, i) => {
    if (cur >= ch.timeSec - 0.15) activeIdx = i;
  });
  videoChaptersEl.querySelectorAll(".chapter-btn").forEach((b, i) => {
    b.classList.toggle("active", i === activeIdx);
  });
});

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
  if (panelPhysics) panelPhysics.classList.toggle("active", tabName === "physics");
  if (tabName === "physics") renderPhysicsUI();
}

function setMode(modeName) {
  state.mode = modeName === "proxmox" ? "proxmox" : "hardware";
  btnModeHardware.classList.toggle("active", state.mode === "hardware");
  btnModeProxmox.classList.toggle("active", state.mode === "proxmox");

  if (state.mode === "proxmox") {
    proxmoxCtrl.setVisible(true);
    setSidebarTab("proxmox");
    if (state.targetExplode < 0.25) setTargetExplode(SLIDE_OUT_PCT);
    setCameraPreset("proxmox");
  } else {
    proxmoxCtrl.setVisible(false);
    if (state.sidebarTab === "proxmox") setSidebarTab("hardware");
  }

  modelCtrl.updateAllPartHighlights(state.selectedPartId, state.hoveredPartId, state.mode);
  updateContextPill();
  sceneCtrl.requestRender();
}

function openGalleryModal(tabName = "showcase") {
  schematicCtrl.close();
  quizCtrl.close();
  osCockpitCtrl.setOpen(false);
  syncOsButton();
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
btnModeOs?.addEventListener("click", () => {
  const next = !osCockpitCtrl.isOpen();
  if (next) {
    schematicCtrl.close();
    closeGalleryModal();
    quizCtrl.close();
  }
  osCockpitCtrl.setOpen(next);
  syncOsButton();
});
btnModeDrive?.addEventListener("click", () => {
  if (driveInspector.state.open) driveInspector.closeInspector();
  else driveInspector.openInspector("sn861", 85);
});
btnModeSchematic.addEventListener("click", () => schematicCtrl.open());
btnModeGallery.addEventListener("click", () => openGalleryModal("showcase"));
btnModeTour?.addEventListener("click", () => {
  if (tourCtrl.isActive()) tourCtrl.stop();
  else tourCtrl.start();
});
btnModeQuiz?.addEventListener("click", () => quizCtrl.open());

btnQualityTier?.addEventListener("click", () => {
  const order = ["ultra", "high", "medium", "low"];
  const cur = sceneCtrl.getQualityTier();
  const next = order[(order.indexOf(cur) + 1) % order.length];
  sceneCtrl.applyQualityTier(next);
});

btnEnvPreset?.addEventListener("click", () => {
  const next = sceneCtrl.getEnvPreset() === "datacenter" ? "studio" : "datacenter";
  sceneCtrl.setEnvPreset(next);
});

btnAudioMute?.addEventListener("click", () => {
  audioCtrl.toggleMute();
  syncAudioButton();
});

btnJl1Maint?.addEventListener("click", () => {
  physicsEngine.setMaintenanceMode(!physicsEngine.state.maintenanceMode);
  stepEngineeringEngines(0.016, true);
  sceneCtrl.requestRender();
});

// Header CZ | EN language switcher
document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
  btn.addEventListener("click", () => setLang(btn.getAttribute("data-lang-btn")));
});

onLangChange(() => {
  buildPartsUI();
  renderSelectedPartCard();
  proxmoxCtrl.renderUI();
  schematicCtrl.build();
  schematicCtrl.syncRefToggleText();
  buildGalleryUI();
  tourCtrl.render();
  renderDriveInspectorUI();
  renderPhysicsUI();
  if (osCockpitCtrl.isOpen()) osCockpitCtrl.render();
  if (quizCtrl.isOpen()) quizCtrl.render();
  btnHideRackSidebar.textContent = state.rackFrameVisible ? t("btnHideRack") : t("btnShowRack");
  updateContextPill();
});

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
    if (tab === "proxmox" && state.mode !== "proxmox") setMode("proxmox");
    else if (tab === "hardware" && state.mode !== "hardware") setMode("hardware");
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
btnOpenSchematicPart.addEventListener("click", () => schematicCtrl.open());
btnHideRackSidebar.addEventListener("click", () => {
  setPartVisibility("Rack_Cabinet_18U", !state.rackFrameVisible);
});
btnShowAll.addEventListener("click", () => showAllParts());

// Proxmox Controls
document.getElementById("psu-failover-toggle")?.addEventListener("change", (e) => {
  proxmoxCtrl.setPsuFailover(e.target.checked);
});
document.getElementById("btn-all-vms")?.addEventListener("click", () => proxmoxCtrl.toggleAllVms());
document.getElementById("btn-live-migration")?.addEventListener("click", () => proxmoxCtrl.triggerLiveMigration());
document.getElementById("btn-ha-failover")?.addEventListener("click", () => proxmoxCtrl.triggerHA());
document.getElementById("btn-ceph-rep")?.addEventListener("click", () => proxmoxCtrl.triggerCeph());
document.getElementById("btn-zfs-mirror")?.addEventListener("click", () => proxmoxCtrl.triggerZfs());

// Engineering Physics, 2N Power/UPS & Storage Controls
physDom.btnGridMains?.addEventListener("click", () => {
  powerEngine.setGridMains(!powerEngine.state.gridMainsOnline);
  stepEngineeringEngines(0.016, true);
  sceneCtrl.requestRender();
});
physDom.btnFeedA?.addEventListener("click", () => {
  powerEngine.setFeedA(!powerEngine.state.feedABreakerOn);
  stepEngineeringEngines(0.016, true);
  sceneCtrl.requestRender();
});
physDom.btnFeedB?.addEventListener("click", () => {
  powerEngine.setFeedB(!powerEngine.state.feedBBreakerOn);
  stepEngineeringEngines(0.016, true);
  sceneCtrl.requestRender();
});
physDom.btnPve1Psu1?.addEventListener("click", () => {
  const next = !powerEngine.state.pve1Psu1On;
  powerEngine.setPve1Psu(1, next);
  proxmoxCtrl.setPsuFailover(!next, true);
  stepEngineeringEngines(0.016, true);
  sceneCtrl.requestRender();
});
physDom.btnPve1Psu2?.addEventListener("click", () => {
  powerEngine.setPve1Psu(2, !powerEngine.state.pve1Psu2On);
  stepEngineeringEngines(0.016, true);
  sceneCtrl.requestRender();
});
physDom.btnUpsWarp?.addEventListener("click", () => {
  powerEngine.setTimeWarp(powerEngine.state.timeWarp > 1.5 ? 1.0 : 15.0);
  stepEngineeringEngines(0.016, true);
});
physDom.btnUpsChem?.addEventListener("click", () => {
  const next = powerEngine.state.batteryProfileId === "lifepo4" ? "vrla" : "lifepo4";
  powerEngine.setBatteryProfile(next);
  stepEngineeringEngines(0.016, true);
});
physDom.ambientSlider?.addEventListener("input", (e) => {
  physicsEngine.setAmbientTempC(Number(e.target.value));
  stepEngineeringEngines(0.016, true);
});
physDom.maintToggle?.addEventListener("change", (e) => {
  physicsEngine.setMaintenanceMode(e.target.checked);
  stepEngineeringEngines(0.016, true);
  sceneCtrl.requestRender();
});
physDom.btnFabric25g?.addEventListener("click", () => {
  storageEngine.setFabric("2x25g");
  stepEngineeringEngines(0.016, true);
});
physDom.btnFabric100g?.addEventListener("click", () => {
  storageEngine.setFabric("2x100g");
  stepEngineeringEngines(0.016, true);
});
physDom.btnRepairAll?.addEventListener("click", () => {
  storageEngine.repairAllDrives();
  syncDriveHotSwapAndUi();
  stepEngineeringEngines(0.016, true);
});
physDom.nvmeTopo?.addEventListener("change", (e) => {
  storageEngine.setNvmeTopology(e.target.value);
  stepEngineeringEngines(0.016, true);
});
physDom.jbodTopo?.addEventListener("change", (e) => {
  storageEngine.setJbodTopology(e.target.value);
  stepEngineeringEngines(0.016, true);
});
physDom.hybridToggle?.addEventListener("change", (e) => {
  storageEngine.setHybridSpecialVdev(e.target.checked);
  stepEngineeringEngines(0.016, true);
});
physDom.btnDissectSn861?.addEventListener("click", () => {
  if (window.innerWidth <= 768) {
    state.sidebarOpen = false;
    syncSidebarUi();
  }
  driveInspector.openInspector("sn861", 85);
});
physDom.btnDissectHc590?.addEventListener("click", () => {
  if (window.innerWidth <= 768) {
    state.sidebarOpen = false;
    syncSidebarUi();
  }
  driveInspector.openInspector("hc590", 85);
});

physDom.btnJbodCoverToggle?.addEventListener("click", () => {
  setJbodCoverOpen(!modelCtrl.getJbodCoverOpen());
});

// Network Topology 3-Way Switcher, Sister Gear Cover Open & 7 Cable Layers + Blanking Panels
physDom.netVariantBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    switchNetworkVariant(btn.dataset.netVariant);
  });
});

physDom.gearExplodeRow?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-gear-explode]");
  if (!btn) return;
  toggleGearExplode(btn.dataset.gearExplode);
});

btnGearExplode?.addEventListener("click", () => {
  if (btnGearExplode.dataset.gearId) {
    toggleGearExplode(btnGearExplode.dataset.gearId);
  }
});

// Quick-Stack Bar: Router/FW cover teardown, U15 Patch Panel & duct focus, and Proxmox VE / AlmaLinux+KVM switcher
document.getElementById("btn-qsb-gear-open")?.addEventListener("click", () => {
  const v = networkCtrl.getVariant();
  const targetGear = v.u17Gear || v.u18Gear || "ccr2216";
  const nextOpen = !networkCtrl.state.gearExploded[targetGear];
  toggleGearExplode(targetGear, nextOpen);
  const partMap = {
    ccr2216: "Gear_CCR2216",
    crs518: "Gear_CRS518",
    fg200g: "Gear_FG200G",
    pa3410: "Gear_PA3410",
  };
  if (partMap[targetGear]) {
    selectPart(partMap[targetGear], true);
  }
});

document.getElementById("btn-qsb-patch")?.addEventListener("click", () => {
  selectPart("Rack_Patch_Panel_1U", true);
});

document.querySelectorAll("[data-quick-os]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const stack = btn.dataset.quickOs === "almalinux" ? "almalinux" : "proxmox";
    osCockpitCtrl.setStack(stack);
    syncOsButton();
    if (state.mode !== "proxmox" && !osCockpitCtrl.isOpen()) {
      setMode("proxmox");
    }
  });
});

physDom.cableLayerBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    const key = btn.dataset.cableLayer;
    setCableLayer(key, !networkCtrl.state.layers[key]);
  });
});

physDom.btnCablesAllToggle?.addEventListener("click", () => {
  const anyOn =
    networkCtrl.state.layers.patchcordsFront ||
    networkCtrl.state.layers.dac25g100g ||
    networkCtrl.state.layers.oobIpmiRear ||
    networkCtrl.state.layers.sas4Multipath ||
    networkCtrl.state.layers.power2nPe;
  setAllCablesVisible(!anyOn);
});

const handleMatrixClick = (e) => {
  const btn = e.target.closest("[data-bay-pool]");
  if (!btn) return;
  const pool = btn.dataset.bayPool;
  const idx = Number(btn.dataset.bayIdx);
  storageEngine.toggleDriveHotSwap(pool, idx);
  syncDriveHotSwapAndUi();
  stepEngineeringEngines(0.016, true);
};
physDom.nvmeMatrix?.addEventListener("click", handleMatrixClick);
physDom.jbodMatrix?.addEventListener("click", handleMatrixClick);

// Dock Stage Presets & Slider
stageButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    const val = Number(btn.dataset.stage);
    setTargetExplode(val);
    if (val === 0) setCameraPreset("rack");
    else if (val < 50) {
      const p = getCameraPreset("pve1");
      sceneCtrl.tweenCamera(p.pos, p.target, 700, true);
    } else {
      const p = getCameraPreset("board");
      sceneCtrl.tweenCamera(p.pos, p.target, 700, true);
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
  stepEngineeringEngines(0.016, true);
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

btnCabling?.addEventListener("click", () => {
  setAllCablesVisible(!state.cablingVisible);
});

btnAirflow?.addEventListener("click", () => {
  setAirflow(!state.airflowActive);
});

btnAutorotate.addEventListener("click", () => {
  state.autoRotate = !state.autoRotate;
  if (sceneCtrl.controls) sceneCtrl.controls.autoRotate = state.autoRotate;
  btnAutorotate.classList.toggle("active", state.autoRotate);
  btnAutorotate.setAttribute("aria-pressed", String(state.autoRotate));
  sceneCtrl.requestRender();
});

btnReset.addEventListener("click", () => resetScene());

function resetScene() {
  tourCtrl.stop();
  driveInspector.closeInspector();
  osCockpitCtrl.setOpen(false);
  syncOsButton();
  showAllParts();
  setAirflow(false);
  state.autoRotate = false;
  if (sceneCtrl.controls) sceneCtrl.controls.autoRotate = false;
  btnAutorotate.classList.remove("active");
  btnAutorotate.setAttribute("aria-pressed", "false");

  powerEngine.reset();
  storageEngine.repairAllDrives();
  physicsEngine.setAmbientTempC(22.0);
  physicsEngine.setMaintenanceMode(false);
  setJbodCoverOpen(false);
  setAllCablesVisible(true);
  setCableLayer("blankingPanels", true);
  ["ccr2216", "crs518", "fg200g", "pa3410"].forEach((gId) => toggleGearExplode(gId, false));
  syncDriveHotSwapAndUi();

  proxmoxCtrl.resetAll();
  setMode("hardware");
  setTargetExplode(0);
  state.selectedPartId = null;
  state.hoveredPartId = null;
  modelCtrl.updateAllPartHighlights(null, null, state.mode);
  partRows.forEach((r) => r.classList.remove("active"));
  hotspotEls.forEach((h) => h.classList.remove("active"));
  renderSelectedPartCard();
  schematicCtrl.syncHighlight();

  setCameraPreset("rack");
  stepEngineeringEngines(0.016, true);
  sceneCtrl.requestRender();
}

// Modals & Keyboard Accessibility
btnGalleryClose.addEventListener("click", closeGalleryModal);
document.querySelectorAll("[data-close-modal]").forEach((el) => {
  el.addEventListener("click", () => {
    const kind = el.dataset.closeModal;
    if (kind === "schematic") schematicCtrl.close();
    if (kind === "gallery") closeGalleryModal();
    if (kind === "quiz") quizCtrl.close();
  });
});

galleryTabBtns.forEach((btn) => {
  btn.addEventListener("click", () => setGalleryTab(btn.dataset.galleryTab));
});

document.getElementById("btn-error-gallery")?.addEventListener("click", () => openGalleryModal("renders"));
document.getElementById("btn-error-schematic")?.addEventListener("click", () => schematicCtrl.open());

window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    schematicCtrl.close();
    closeGalleryModal();
    quizCtrl.close();
    tourCtrl.stop();
    driveInspector.closeInspector();
    osCockpitCtrl.setOpen(false);
    syncOsButton();
  } else if (tourCtrl.isActive()) {
    if (e.key === "ArrowRight") {
      e.preventDefault();
      tourCtrl.next();
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      tourCtrl.prev();
    }
  }
});

// ==================== RAYCASTING (TAP VS DRAG > 6px + HOT-SWAP CLICK + DESKTOP HOVER) ====================
const raycaster = new THREE.Raycaster();
const pointerDown = { x: 0, y: 0 };
let lastHoverCheckMs = 0;

function collectPickables() {
  const pickables = [];
  ALL_INSPECTABLE_PARTS.forEach((p) => {
    if (modelCtrl.isPartHidden(p.id)) return;
    if (p.gearId && !networkCtrl.getSnapshot().activeGearIds.includes(p.gearId)) return;
    const meshes = modelCtrl.partMeshes.get(p.id);
    if (meshes) pickables.push(...meshes);
  });
  pickables.push(...proxmoxCtrl.getPickableScreens());
  return pickables;
}

canvas.addEventListener("pointerdown", (e) => {
  pointerDown.x = e.clientX;
  pointerDown.y = e.clientY;
  sceneCtrl.cancelCameraTween();
  sceneCtrl.requestRender();
});

canvas.addEventListener("pointermove", (e) => {
  if (e.pointerType !== "mouse" || !modelCtrl.getRootModel() || !sceneCtrl.camera) return;
  const now = performance.now();
  if (now - lastHoverCheckMs < 75) return;
  lastHoverCheckMs = now;

  const rect = canvas.getBoundingClientRect();
  const ndc = new THREE.Vector2(
    ((e.clientX - rect.left) / rect.width) * 2 - 1,
    -((e.clientY - rect.top) / rect.height) * 2 + 1
  );
  raycaster.setFromCamera(ndc, sceneCtrl.camera);
  const hits = raycaster.intersectObjects(collectPickables(), true);
  let hitPartId = null;
  if (hits.length > 0) {
    let obj = hits[0].object;
    while (obj) {
      if (obj.userData?.partId) {
        hitPartId = obj.userData.partId;
        break;
      }
      obj = obj.parent;
    }
  }
  if (hitPartId !== state.hoveredPartId) {
    state.hoveredPartId = hitPartId;
    canvas.style.cursor = hitPartId ? "pointer" : "grab";
    modelCtrl.updateAllPartHighlights(state.selectedPartId, state.hoveredPartId, state.mode);
  }
});

canvas.addEventListener("pointerup", (e) => {
  if (!modelCtrl.getRootModel() || !sceneCtrl.camera) return;
  const dx = e.clientX - pointerDown.x;
  const dy = e.clientY - pointerDown.y;
  if (dx * dx + dy * dy > 36) return;

  const rect = canvas.getBoundingClientRect();
  const ndc = new THREE.Vector2(
    ((e.clientX - rect.left) / rect.width) * 2 - 1,
    -((e.clientY - rect.top) / rect.height) * 2 + 1
  );
  raycaster.setFromCamera(ndc, sceneCtrl.camera);

  const hits = raycaster.intersectObjects(collectPickables(), true);
  if (hits.length === 0) return;

  // Shift+Click or Physics tab click on individual 3D hot-swap bay (SM_NVMe_Bay_0..9 / JBOD_LFF_Slot_0..11)
  const hitMesh = hits[0].object;
  if (
    (e.shiftKey || state.sidebarTab === "physics") &&
    hitMesh.userData?.hotSwapPool !== undefined &&
    hitMesh.userData?.hotSwapIndex !== undefined
  ) {
    storageEngine.toggleDriveHotSwap(hitMesh.userData.hotSwapPool, hitMesh.userData.hotSwapIndex);
    syncDriveHotSwapAndUi();
    stepEngineeringEngines(0.016, true);
    return;
  }

  let obj = hitMesh;
  while (obj) {
    if (obj.userData?.vmId) {
      setMode("proxmox");
      state.sidebarOpen = true;
      syncSidebarUi();
      return;
    }
    if (obj.userData?.partId) {
      const hitId = obj.userData.partId;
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
  if (!state.labelsVisible || !modelCtrl.getRootModel() || !sceneCtrl.camera) return;

  const w = window.innerWidth;
  const h = window.innerHeight;
  const isSeated = state.explodeProgress < 0.16;
  const isExploded = state.explodeProgress > 0.55;
  const rb = modelCtrl.runtimeBounds;

  PARTS_DATA.forEach((part) => {
    const el = hotspotEls.get(part.id);
    if (!el) return;

    let visibleAtStage = true;
    if (modelCtrl.isPartHidden(part.id) || driveInspector.state.open) {
      visibleAtStage = false;
    } else if (state.mode === "proxmox" && part.id !== state.selectedPartId) {
      visibleAtStage =
        part.id === "Rack_Patch_Panel_1U" ||
        part.id === "SM_CPU_EPYC_SP5" ||
        part.id === "SM_NVMe_Caddies_10x" ||
        part.id === "SM_PSU_Redundant_2x";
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

    const center = modelCtrl.getPartWorldCenter(part.id);
    if (!center) {
      el.classList.add("hidden-pin");
      return;
    }

    if (part.id === "Rack_Cabinet_18U" && !rb.rack.isEmpty()) {
      center.set(rb.rack.min.x + 0.05, rb.rack.max.y - 0.04, rb.rack.max.z);
    } else if (part.id === "Rack_Cluster_Nodes") {
      center.set(rb.pve2Anchor.x + 0.14, rb.pve2Anchor.y, rb.pve2Anchor.z);
    }

    projVec.copy(center).project(sceneCtrl.camera);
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

// ==================== LOAD ALL-UASTC KTX2 + MESHOPT GLB ====================
modelCtrl.load({
  onProgress: (xhr) => {
    if (xhr.total > 0) {
      const pct = Math.min(99, Math.round((xhr.loaded / xhr.total) * 100));
      progressFill.style.width = `${pct}%`;
      progressText.textContent = `${pct} %`;
    } else {
      progressText.textContent = `${(xhr.loaded / 1024).toFixed(0)} KB`;
    }
  },
  onLoaded: ({ rootModel }) => {
    state.targetExplode = 0.0;
    applyExplode(0.0, true);

    const initialCam = getCameraPreset("rack");
    const adapted = sceneCtrl.adjustPresetForViewport(initialCam.pos, initialCam.target);
    sceneCtrl.camera.position.copy(adapted.pos);
    sceneCtrl.controls.target.copy(adapted.target);
    sceneCtrl.controls.update();

    driveInspector.bindSceneNodes(rootModel);
    proxmoxCtrl.build3DLayer();
    modelCtrl.syncDriveHotSwapVisuals(
      storageEngine.state.nvmeBays,
      storageEngine.state.jbodSlots,
      driveInspector.state
    );
    modelCtrl.applyNetworkVisibility(networkCtrl.getNodeVisibilityMap());
    sceneCtrl.setLoaderSummary("UASTC KTX2 + Meshopt");

    // Preload active variant sister-project network GLBs (U18 CCR2216, U17 PA-3410, U16 CRS518)
    modelCtrl.ensureVariantGearLoaded(networkCtrl.state.variantId).then(() => {
      renderNetworkControlsUI();
      sceneCtrl.requestRender();
    });

    state.loaded = true;
    progressFill.style.width = "100%";
    progressText.textContent = "100 %";
    loadingOverlay.classList.add("done");
    stepEngineeringEngines(0.016, true);
    sceneCtrl.requestRender();
  },
  onError: (err) => {
    console.error("GLB load error:", err);
    loaderTitle.textContent = t("loaderErrTitle");
    progressText.textContent = t("loaderErrSub");
  },
});

// ==================== MAIN TICK LOOP (RENDER-ON-DEMAND) ====================
sceneCtrl.startLoop({
  onTick: (dt, nowMs) => {
    const timeSec = nowMs * 0.001;
    let activeMotion = false;

    // Smooth explode interpolation
    if (!state.isScrubbingSlider && Math.abs(state.explodeProgress - state.targetExplode) > 0.0005) {
      const next = THREE.MathUtils.lerp(state.explodeProgress, state.targetExplode, 0.11);
      const snapped = Math.abs(next - state.targetExplode) < 0.0015 ? state.targetExplode : next;
      applyExplode(snapped, true);
      activeMotion = true;
    }

    // Smooth sister-gear cover explode & hinged JBOD_Top_Cover animations
    if (modelCtrl.updateAnimations(dt)) activeMotion = true;

    // Step unified Storage, Thermal Physics (Q=m*cp*dT + JL1 + Blanking), 2N Power/UPS & WebAudio
    stepEngineeringEngines(dt, false);
    if (
      latestStorageSnap.anyResilvering ||
      latestPhysicsSnap.chassisIntrusionAlarm ||
      !powerEngine.state.gridMainsOnline
    ) {
      activeMotion = true;
    }

    // Deep WD SN861 (9L) / HC590 (10L) Drive Teardown + 7,200 RPM platters + HDD Seek/Park HSA
    const activeIo01 = Math.min(1.0, 0.15 + ((proxmoxCtrl.state.telemetry.iopsK || 0) / 400));
    const jbodPowered = latestPowerSnap ? latestPowerSnap.devices.jbod.powered : true;
    const hc590Healthy = storageEngine.state.jbodSlots[0]?.state === "online";
    if (driveInspector.update(dt, { ioActivity01: activeIo01, jbodPowered, hc590Healthy })) {
      activeMotion = true;
    }

    // Proxmox 3D layer & cluster scenarios
    const pveActive = proxmoxCtrl.update(
      timeSec,
      nowMs,
      state.selectedPartId,
      sceneCtrl.prefersReducedMotion
    );
    if (pveActive) activeMotion = true;

    // 3D Airflow particle system (with open-cover static-pressure upward leak plume!)
    if (state.airflowActive && modelCtrl.getRootModel()) {
      const thermalLoad01 = THREE.MathUtils.clamp((latestPhysicsSnap.dcBreakdownW.totalDcW - 150) / 340, 0.12, 1.0);
      airflow.update(
        dt,
        timeSec,
        modelCtrl.getPve1LiveBox(),
        thermalLoad01,
        sceneCtrl.prefersReducedMotion,
        latestPhysicsSnap.coverRemoved
      );
      activeMotion = true;
    }

    // Dedicated 6-material PBR LED animation (including SM_LED_Drive_Fault_Red!)
    if (state.loaded) {
      const pveSt = proxmoxCtrl.state;
      const p1 = latestPowerSnap.devices.pve1;
      const storageFaultCount =
        latestStorageSnap.nvme.nMissing + latestStorageSnap.jbod.nMissing;
      modelCtrl.animateLEDs(timeSec, {
        serverPowered: p1.powered && !latestPhysicsSnap.maintenanceMode,
        activeVmCount: pveSt.vms.filter((v) => v.running && v.host === "pve1").length,
        iopsK: pveSt.telemetry.iopsK,
        netGbps: pveSt.telemetry.netGbps,
        psu1Alive: p1.psu1.alive,
        psu2Alive: p1.psu2.alive,
        psuFailover: pveSt.psuFailover,
        migrationActive: pveSt.migration.active,
        haActive: pveSt.ha.active,
        cephActive: pveSt.ceph.active,
        chassisIntrusionAlarm: latestPhysicsSnap.chassisIntrusionAlarm,
        storageFaultCount,
        storageResilvering: Boolean(latestStorageSnap.anyResilvering),
        tourActive: tourCtrl.isActive(),
        selectedPartId: state.selectedPartId,
      });
    }

    updateHotspots();
    return activeMotion;
  },
});

// ==================== DEBUG / QA TELEMETRY HOOK (100% BACKWARD COMPATIBLE + M12 API) ====================
window.__SM3D_DEBUG__ = {
  getState() {
    const pveSt = proxmoxCtrl.state;
    return {
      loaded: state.loaded,
      mode: state.mode,
      lang: getLang(),
      sidebarTab: state.sidebarTab,
      sidebarOpen: state.sidebarOpen,
      explodePct: Math.round(state.explodeProgress * 1000) / 10,
      targetExplodePct: Math.round(state.targetExplode * 1000) / 10,
      selectedPartId: state.selectedPartId,
      rackFrameVisible: state.rackFrameVisible,
      cablingVisible: state.cablingVisible,
      airflowActive: state.airflowActive,
      labelsVisible: state.labelsVisible,
      autoRotate: state.autoRotate,
      proxmoxVisible: pveSt.visible,
      psuFailover: pveSt.psuFailover,
      migrationActive: pveSt.migration.active,
      haActive: pveSt.ha.active,
      cephActive: pveSt.ceph.active,
      zfsState: pveSt.zfs.status,
      vmStates: pveSt.vms.map((v) => ({ id: v.id, name: v.name, running: v.running, host: v.host })),
      version: "2.0.0-beta",
      fps: sceneCtrl.getFps(),
      quality: sceneCtrl.getQualityTier(),
      qualityTier: sceneCtrl.getQualityTier(),
      gtaoEnabled: sceneCtrl.isGtaoEnabled(),
      envPreset: sceneCtrl.getEnvPreset(),
      pixelRatio: sceneCtrl.getPixelRatio(),
      maxAnisotropy: modelCtrl.getAppliedMaxAnisotropy() || sceneCtrl.getMaxAnisotropy(),
      audioMuted: audioCtrl.isMuted(),
      hudVisible: sceneCtrl.isHudVisible(),
      ktx2Enabled: true,
      meshoptEnabled: true,
      partCount: PARTS_DATA.length,
      loadedNodes: [...modelCtrl.loadedNodes],
      schematicOpen: schematicCtrl.isOpen(),
      galleryOpen: !galleryModal.classList.contains("hidden"),
      quizOpen: quizCtrl.isOpen(),
      tourActive: tourCtrl.isActive(),
      tourStep: tourCtrl.getStepIndex(),
      osStack: osCockpitCtrl.getStack(),
      osWindowOpen: osCockpitCtrl.isOpen(),
      driveInspector: driveInspector.getSnapshot(),
      sn861LayerCount: WD_DRIVE_PROFILES.sn861.layers.length,
      hc590LayerCount: WD_DRIVE_PROFILES.hc590.layers.length,
      hddSeekMode: driveInspector.getHddSeekMode(),
      jbodCoverOpen: modelCtrl.getJbodCoverOpen(),
      networkVariant: networkCtrl.state.variantId,
      activeGearIds: networkCtrl.getSnapshot().activeGearIds,
      loadedGearIds: modelCtrl.getLoadedGearIds(),
      cableLayers: { ...networkCtrl.state.layers },
      blankingPanelsInstalled: networkCtrl.state.layers.blankingPanels,
      recirculationDeltaC: latestPhysicsSnap ? latestPhysicsSnap.recirculationDeltaC : 0,
      networkPowerDcW: latestNetLoads ? latestNetLoads.totalNetworkDcW : 0,
      power: latestPowerSnap,
      storage: latestStorageSnap,
      thermal: latestPhysicsSnap,
    };
  },
  // Existing backward-compatible hooks
  selectPart(id, focus = true) {
    selectPart(id, focus);
    return state.selectedPartId;
  },
  setExplode(pct, immediate = true) {
    setTargetExplode(pct, immediate);
    return Math.round(state.explodeProgress * 1000) / 10;
  },
  toggleVm(id, forceState = null) {
    return proxmoxCtrl.toggleVm(id, forceState);
  },
  triggerMigration() {
    return proxmoxCtrl.triggerLiveMigration();
  },
  setPsuFailover(val) {
    return proxmoxCtrl.setPsuFailover(val);
  },
  openSchematic(open = true) {
    if (open === false) schematicCtrl.close();
    else schematicCtrl.open();
    return schematicCtrl.isOpen();
  },
  closeSchematic() {
    schematicCtrl.close();
  },
  openGallery(openOrTab = "showcase") {
    if (openOrTab === false) closeGalleryModal();
    else openGalleryModal(typeof openOrTab === "string" ? openOrTab : "showcase");
    return !galleryModal.classList.contains("hidden");
  },
  closeGallery() {
    closeGalleryModal();
  },
  setMode(mode) {
    setMode(mode);
    return state.mode;
  },
  setCameraPreset(preset) {
    setCameraPreset(preset);
  },
  toggleSidebar(open = null) {
    state.sidebarOpen = open !== null ? Boolean(open) : !state.sidebarOpen;
    syncSidebarUi();
    return state.sidebarOpen;
  },
  setLang(lang) {
    return setLang(lang);
  },
  startTour() {
    return tourCtrl.start();
  },
  nextTourStep() {
    return tourCtrl.next();
  },
  stopTour() {
    return tourCtrl.stop();
  },
  setAirflow(on) {
    return setAirflow(on);
  },
  setCablingVisible(on) {
    return setCablingVisible(on);
  },
  triggerHA() {
    return proxmoxCtrl.triggerHA();
  },
  triggerCeph() {
    return proxmoxCtrl.triggerCeph();
  },
  triggerZfs() {
    return proxmoxCtrl.triggerZfs();
  },
  openQuiz(open = true) {
    if (open === false) quizCtrl.close();
    else quizCtrl.open();
    return quizCtrl.isOpen();
  },
  setQuality(tier) {
    return sceneCtrl.applyQualityTier(tier);
  },
  toggleHud(on = null) {
    return sceneCtrl.toggleHud(on);
  },
  // M12 Drive Anatomy Inspector hooks
  openDriveInspector(driveId = "sn861", pct = 85) {
    return driveInspector.openInspector(driveId, pct);
  },
  closeDriveInspector() {
    driveInspector.closeInspector();
    return driveInspector.getSnapshot();
  },
  setDriveExplode(pct) {
    driveInspector.setExplodePct(pct);
    return driveInspector.getSnapshot();
  },
  selectDriveLayer(idx) {
    driveInspector.selectLayer(idx);
    return driveInspector.getSnapshot();
  },
  // M12 Dual-Stack OS Web UI (Proxmox VE <-> AlmaLinux Cockpit) hooks
  openOsWindow(open = true, stack = null) {
    const res = osCockpitCtrl.setOpen(open, stack);
    syncOsButton();
    return res;
  },
  setOsStack(stack) {
    return osCockpitCtrl.setStack(stack);
  },
  setCockpitTab(tab) {
    osCockpitCtrl.setCockpitTab(tab);
    return osCockpitCtrl.state.cockpitTab;
  },
  runCockpitCmd(cmd) {
    return osCockpitCtrl.runTerminalCommand(cmd);
  },
  togglePodmanPod(id, forceState = null) {
    return osCockpitCtrl.togglePod(id, forceState);
  },
  // M12 Storage Array & Hot-Swap Matrix hooks
  ejectDrive(pool, idx) {
    const res = storageEngine.ejectDrive(pool, idx);
    syncDriveHotSwapAndUi();
    stepEngineeringEngines(0.016, true);
    return res;
  },
  insertDrive(pool, idx) {
    const res = storageEngine.insertDrive(pool, idx);
    syncDriveHotSwapAndUi();
    stepEngineeringEngines(0.016, true);
    return res;
  },
  repairAllDrives() {
    const res = storageEngine.repairAllDrives();
    syncDriveHotSwapAndUi();
    stepEngineeringEngines(0.016, true);
    return res;
  },
  setStorageTopology(pool, topoId) {
    const res =
      pool === "jbod"
        ? storageEngine.setJbodTopology(topoId)
        : storageEngine.setNvmeTopology(topoId);
    stepEngineeringEngines(0.016, true);
    return res;
  },
  setFabric(id) {
    const res = storageEngine.setFabric(id);
    stepEngineeringEngines(0.016, true);
    return res;
  },
  // M12 2N Power & 2U UPS hooks
  setGridMains(on) {
    const res = powerEngine.setGridMains(on);
    stepEngineeringEngines(0.016, true);
    return res;
  },
  setFeedA(on) {
    const res = powerEngine.setFeedA(on);
    stepEngineeringEngines(0.016, true);
    return res;
  },
  setFeedB(on) {
    const res = powerEngine.setFeedB(on);
    stepEngineeringEngines(0.016, true);
    return res;
  },
  setUpsSoc(soc) {
    powerEngine.setBatterySoc(soc);
    stepEngineeringEngines(0.016, true);
    return latestPowerSnap.ups;
  },
  setUpsTimeWarp(mult) {
    powerEngine.setTimeWarp(mult);
    stepEngineeringEngines(0.016, true);
    return powerEngine.state.timeWarp;
  },
  // M12 Thermal Physics & Audio hooks
  setAmbientTemp(c) {
    const res = physicsEngine.setAmbientTempC(c);
    stepEngineeringEngines(0.016, true);
    return res;
  },
  setMaintenanceMode(on) {
    const res = physicsEngine.setMaintenanceMode(on);
    stepEngineeringEngines(0.016, true);
    return res;
  },
  toggleAudioMute() {
    const muted = audioCtrl.toggleMute();
    syncAudioButton();
    return muted;
  },
  // M16 Sister-Gear Network Topology, 7 Cable Layers, Hinged JBOD Cover & HDD Seek/Park hooks
  setNetworkVariant(variantId) {
    return switchNetworkVariant(variantId);
  },
  setCableLayer(layerKey, visible) {
    return setCableLayer(layerKey, visible);
  },
  setAllCablesVisible(visible) {
    return setAllCablesVisible(visible);
  },
  toggleGearExplode(gearId, force = null) {
    return toggleGearExplode(gearId, force);
  },
  setJbodCoverOpen(open) {
    return setJbodCoverOpen(open);
  },
  setHddSeekMode(mode) {
    return driveInspector.setHddSeekMode(mode);
  },
  // M19 v2.0 Photorealism (GTAOPass & Procedural HDRI Studio) hooks
  setGtaoEnabled(v) {
    return sceneCtrl.setGtaoEnabled(v);
  },
  setEnvPreset(p) {
    return sceneCtrl.setEnvPreset(p);
  },
};

// ==================== BOOTSTRAP & PWA SERVICE WORKER ====================
applyDomTranslations();
syncQualityButton();
syncEnvButton();
syncAudioButton();
buildPartsUI();
renderSelectedPartCard();
schematicCtrl.build();
schematicCtrl.syncRefToggleText();
buildGalleryUI();
proxmoxCtrl.renderUI();
stepEngineeringEngines(0.016, true);
updateContextPill();

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch((err) => {
      console.warn("SW registration skipped:", err);
    });
  });
}
