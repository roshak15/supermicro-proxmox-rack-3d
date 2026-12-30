// Supermicro AS-1115CS-TNR — 19" Rack, H13SSW & Proxmox VE 3D
// Zero-build Native ES Module Bootstrapper connecting src/* modules

import * as THREE from "three";
import {
  CATEGORY_FILTERS,
  PARTS_DATA,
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
const btnModeTour = document.getElementById("btn-mode-tour");
const btnModeQuiz = document.getElementById("btn-mode-quiz");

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
  sidebarTab: "hardware",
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

// ==================== INITIALIZE MODULES ====================
let airflow = null;

const sceneCtrl = createSceneController({
  canvas,
  onWebGLError: () => showWebGLError(t("webglErrDesc")),
  onQualityChange: (preset) => {
    if (airflow) airflow.setParticleCount(preset.airflowParticles);
  },
});

const modelCtrl = createModelController({
  renderer: sceneCtrl.renderer,
  scene: sceneCtrl.scene,
  requestRender: sceneCtrl.requestRender,
});

airflow = createAirflowSystem(sceneCtrl.scene, sceneCtrl.getQualityConfig().airflowParticles);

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
    onTelemetryUpdated: () => updateContextPill(),
    closeMobileSheetIfNarrow: () => {
      if (window.innerWidth <= 768) {
        state.sidebarOpen = false;
        syncSidebarUi();
      }
    },
    requestRender: sceneCtrl.requestRender,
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
  }
  sceneCtrl.requestRender();
}

// ==================== CONTEXT PILL ====================
function updateContextPill() {
  if (tourCtrl.isActive()) {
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

  // 4 Video Chapters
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

  // 4 FullHD Cycles Renders (WebP <picture> with PNG fallback)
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
    setSidebarTab("hardware");
  }

  modelCtrl.updateAllPartHighlights(state.selectedPartId, state.hoveredPartId, state.mode);
  updateContextPill();
  sceneCtrl.requestRender();
}

function openGalleryModal(tabName = "showcase") {
  schematicCtrl.close();
  quizCtrl.close();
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
btnModeSchematic.addEventListener("click", () => schematicCtrl.open());
btnModeGallery.addEventListener("click", () => openGalleryModal("showcase"));
btnModeTour?.addEventListener("click", () => {
  if (tourCtrl.isActive()) tourCtrl.stop();
  else tourCtrl.start();
});
btnModeQuiz?.addEventListener("click", () => quizCtrl.open());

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
  setCablingVisible(!state.cablingVisible);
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
  showAllParts();
  setAirflow(false);
  state.autoRotate = false;
  if (sceneCtrl.controls) sceneCtrl.controls.autoRotate = false;
  btnAutorotate.classList.remove("active");
  btnAutorotate.setAttribute("aria-pressed", "false");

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

// ==================== RAYCASTING (TAP VS DRAG > 6px + DESKTOP HOVER) ====================
const raycaster = new THREE.Raycaster();
const pointerDown = { x: 0, y: 0 };
let lastHoverCheckMs = 0;

function collectPickables() {
  const pickables = [];
  PARTS_DATA.forEach((p) => {
    if (modelCtrl.isPartHidden(p.id)) return;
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
    if (modelCtrl.isPartHidden(part.id)) {
      visibleAtStage = false;
    } else if (state.mode === "proxmox" && part.id !== state.selectedPartId) {
      visibleAtStage =
        part.id === "Rack_ToR_Switch_1U" ||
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

// ==================== LOAD KTX2 + MESHOPT GLB ====================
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
  onLoaded: () => {
    state.targetExplode = 0.0;
    applyExplode(0.0, true);

    const initialCam = getCameraPreset("rack");
    const adapted = sceneCtrl.adjustPresetForViewport(initialCam.pos, initialCam.target);
    sceneCtrl.camera.position.copy(adapted.pos);
    sceneCtrl.controls.target.copy(adapted.target);
    sceneCtrl.controls.update();

    proxmoxCtrl.build3DLayer();
    sceneCtrl.setLoaderSummary("KTX2 + Meshopt");

    state.loaded = true;
    progressFill.style.width = "100%";
    progressText.textContent = "100 %";
    loadingOverlay.classList.add("done");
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

    // Proxmox 3D layer & cluster scenarios
    const pveActive = proxmoxCtrl.update(
      timeSec,
      nowMs,
      state.selectedPartId,
      sceneCtrl.prefersReducedMotion
    );
    if (pveActive) activeMotion = true;

    // 3D Airflow particle system (speed & exhaust color react to live wattage!)
    if (state.airflowActive && modelCtrl.getRootModel()) {
      const thermalLoad01 = THREE.MathUtils.clamp((proxmoxCtrl.state.telemetry.totalWatts - 165) / 300, 0.12, 1.0);
      airflow.update(dt, timeSec, modelCtrl.getPve1LiveBox(), thermalLoad01, sceneCtrl.prefersReducedMotion);
      activeMotion = true;
    }

    // Dedicated 5-material PBR LED animation
    if (state.loaded) {
      const pveSt = proxmoxCtrl.state;
      modelCtrl.animateLEDs(timeSec, {
        activeVmCount: pveSt.vms.filter((v) => v.running && v.host === "pve1").length,
        iopsK: pveSt.telemetry.iopsK,
        netGbps: pveSt.telemetry.netGbps,
        psuFailover: pveSt.psuFailover,
        migrationActive: pveSt.migration.active,
        haActive: pveSt.ha.active,
        cephActive: pveSt.ceph.active,
        tourActive: tourCtrl.isActive(),
        selectedPartId: state.selectedPartId,
      });
    }

    updateHotspots();
    return activeMotion;
  },
});

// ==================== DEBUG / QA TELEMETRY HOOK (100% BACKWARD COMPATIBLE) ====================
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
      fps: sceneCtrl.getFps(),
      qualityTier: sceneCtrl.getQualityTier(),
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
  // New W1b + W3 debug hooks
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
};

// ==================== BOOTSTRAP & PWA SERVICE WORKER ====================
applyDomTranslations();
buildPartsUI();
renderSelectedPartCard();
schematicCtrl.build();
schematicCtrl.syncRefToggleText();
buildGalleryUI();
proxmoxCtrl.renderUI();
updateContextPill();

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch((err) => {
      console.warn("SW registration skipped:", err);
    });
  });
}
