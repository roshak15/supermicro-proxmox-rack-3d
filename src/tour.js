// 10-Step Interactive Guided Tour (CZ / EN) with Progress Dots, Keyboard & Mobile Touch Swipe

import { getLang, t } from "./i18n.js";
import { SLIDE_OUT_PCT } from "./model.js";

export const TOUR_STEPS = [
  {
    id: "rack_overview",
    title_cs: "1. 18U Datacentrový rack & 3-uzlový cluster",
    title_en: "1. 18U Datacenter Rack & 3-Node Cluster",
    desc_cs: "19\" EIA-310-D rack ukrývá 25GbE ToR switch (U16), tři 1U servery Supermicro AS-1115CS-TNR (pve1–pve3), 2U Online UPS (U1–U2) a 0U vertikální PDU.",
    desc_en: "This 19\" EIA-310-D rack houses a 25GbE ToR switch (U16), three 1U Supermicro AS-1115CS-TNR nodes (pve1–pve3), a 2U Online UPS (U1–U2), and a 0U vertical PDU.",
    mode: "hardware",
    explodePct: 0,
    camPreset: "rack",
    selectPartId: "Rack_Cabinet_18U",
    airflow: false,
    cabling: true,
  },
  {
    id: "slide_out_pve1",
    title_cs: "2. Výsuv uzlu pve1 po kolejnicích MCP-290",
    title_en: "2. Slide Out pve1 on MCP-290 Rails",
    desc_cs: "Hlavní uzel pve1 (U11) se plynule vysouvá o 630 mm po teleskopických pojezdech MCP-290-00063-0N pro servis za chodu bez vyjmutí z racku.",
    desc_en: "Primary node pve1 (U11) glides 630 mm forward on quick-release MCP-290-00063-0N telescopic rails for live front-aisle servicing.",
    mode: "hardware",
    explodePct: SLIDE_OUT_PCT,
    camPreset: "pve1",
    selectPartId: "SM_Chassis_Base",
    airflow: false,
    cabling: true,
  },
  {
    id: "top_cover",
    title_cs: "3. Beznástrojový horní kryt 1U šasi",
    title_en: "3. Tool-less 1U Chassis Top Cover",
    desc_cs: "Stiskem dvou západek se uvolní horní víko CSE-LB16TS-R860AWP-A. V provozu uzavírá tlakový kanál chlazení a hlídá jej spínač JL1.",
    desc_en: "Pressing dual quick-release latches lifts the CSE-LB16TS-R860AWP-A top cover. During operation it seals the pressurized 1U airflow duct (monitored via JL1).",
    mode: "hardware",
    explodePct: 62,
    camPreset: "pve1",
    selectPartId: "SM_Top_Cover",
    airflow: false,
    cabling: true,
  },
  {
    id: "cpu_epyc",
    title_cs: "4. AMD EPYC SP5 (LGA-6096) & 1U Chladič",
    title_en: "4. AMD EPYC SP5 (LGA-6096) & 1U Heatsink",
    desc_cs: "Srdcem desky H13SSW je jednoprocesorová patice Socket SP5 až do 400 W TDP se 128 linkami PCIe 5.0 a 1U pasivním chladičem na 6× Torx T20 šroubech.",
    desc_en: "At the core of H13SSW sits Socket SP5 supporting up to 400 W TDP and 128 PCIe 5.0 lanes beneath a 6-screw Torx T20 passive 1U heatsink.",
    mode: "hardware",
    explodePct: 100,
    camPreset: "board",
    selectPartId: "SM_CPU_EPYC_SP5",
    airflow: false,
    cabling: true,
  },
  {
    id: "ddr5_12ch",
    title_cs: "5. 12× DDR5 ECC RDIMM (12 paměťových kanálů)",
    title_en: "5. 12× DDR5 ECC RDIMM (12 Memory Channels)",
    desc_cs: "Šest modulů vlevo (DIMMA1–F1) a šest vpravo (DIMMG1–L1) zapojuje všech 12 kanálů EPYC v 1DPC konfiguraci až do 3 TB ECC RAM.",
    desc_en: "Six DIMMs left (DIMMA1–F1) and six right (DIMMG1–L1) populate all 12 EPYC channels in 1DPC topology for up to 3 TB of ECC DDR5.",
    mode: "hardware",
    explodePct: 100,
    camPreset: "board",
    selectPartId: "SM_DDR5_DIMMs_12x",
    airflow: false,
    cabling: true,
  },
  {
    id: "nvme_backplane",
    title_cs: "6. 10× Hot-Swap NVMe pozic & Backplane Gen5",
    title_en: "6. 10× Hot-Swap NVMe Bays & Gen5 Backplane",
    desc_cs: "Deset 2,5\" U.2/U.3 pozic (5×2 mřížka, logicky 0–9) napojených přes BPN-NVME5-LB16A-S10 a 5× MCIO x8 přímo na PCIe 5.0 linky procesoru.",
    desc_en: "Ten tool-less 2.5\" U.2/U.3 bays (5×2 grid, 0–9) wired via BPN-NVME5-LB16A-S10 and 5× MCIO x8 cables directly to EPYC PCIe 5.0 lanes.",
    mode: "hardware",
    explodePct: 100,
    camPreset: "front",
    selectPartId: "SM_NVMe_Caddies_10x",
    airflow: false,
    cabling: true,
  },
  {
    id: "cooling_airflow",
    title_cs: "7. 6× FAN-0163L4 & 3D Proudění vzduchu",
    title_en: "7. 6× FAN-0163L4 & 3D Thermal Airflow",
    desc_cs: "Šest 4cm protiběžných ventilátorů žene studený vzduch (modrá) přes NVMe, usměrňovač a chladič SP5 až do zadního výfuku (oranžová/červená).",
    desc_en: "Six 4cm counter-rotating PWM fans force cold front air (blue) through NVMe bays, the molded shroud, and the SP5 heatsink to the rear hot aisle (orange/red).",
    mode: "hardware",
    explodePct: 35,
    camPreset: "pve1",
    selectPartId: "SM_Fan_Wall_6x",
    airflow: true,
    cabling: true,
  },
  {
    id: "psu_cabling",
    title_cs: "8. Redundantní 2× 860W PSU & Zadní kabeláž",
    title_en: "8. Redundant 2× 860W PSUs & Rear Cabling",
    desc_cs: "Dva 860W hot-swap zdroje PWS-861A-1R (A/B napájení C13/C14 do 0U PDU), dva 25GbE SFP28 DAC kabely z AIOM do ToR U16 a žlutý CAT6A IPMI.",
    desc_en: "Dual 860W hot-swap PWS-861A-1R PSUs (A/B C13/C14 feeds to 0U PDU), dual 25GbE SFP28 DAC cables from AIOM to ToR U16, and yellow CAT6A IPMI.",
    mode: "hardware",
    explodePct: SLIDE_OUT_PCT,
    camPreset: "rear",
    selectPartId: "Rack_Cabling",
    airflow: false,
    cabling: true,
  },
  {
    id: "proxmox_layer",
    title_cs: "9. Virtualizační vrstva Proxmox VE 8.3",
    title_en: "9. Proxmox VE 8.3 Virtualization Layer",
    desc_cs: "Jeden fyzický server sdílí výkon EPYC SP5, 12-kanálové DDR5, NVMe Gen5 a 25GbE AIOM mezi izolované KVM virtuální stroje a LXC kontejnery.",
    desc_en: "One physical server shares EPYC SP5, 12-channel DDR5, Gen5 NVMe, and 25GbE AIOM resources across isolated KVM VMs and lightweight LXC containers.",
    mode: "proxmox",
    explodePct: SLIDE_OUT_PCT,
    camPreset: "proxmox",
    selectPartId: null,
    airflow: false,
    cabling: true,
  },
  {
    id: "live_migration",
    title_cs: "10. Live Migration (pve1 → pve2 bez výpadku)",
    title_en: "10. Live Migration (pve1 → pve2 Zero Downtime)",
    desc_cs: "Běžící VM 101 • docker-host se iterativně kopíruje přes 25GbE ToR switch (U16) na záložní uzel pve2 (U9) s 0 ms výpadkem pro uživatele.",
    desc_en: "Running VM 101 • docker-host pre-copies RAM over the 25GbE ToR switch (U16) onto peer node pve2 (U9) with zero service interruption.",
    mode: "proxmox",
    explodePct: SLIDE_OUT_PCT,
    camPreset: "proxmox",
    selectPartId: null,
    airflow: false,
    cabling: true,
    triggerMigration: true,
  },
];

export function createTourController({
  overlayEl,
  triggerBtn,
  onApplyStep,
  onExit,
}) {
  let active = false;
  let stepIdx = 0;

  let touchStartX = 0;
  let touchStartY = 0;

  function render() {
    if (!overlayEl) return;
    overlayEl.classList.toggle("hidden", !active);
    if (triggerBtn) triggerBtn.classList.toggle("active", active);
    if (!active) return;

    const lang = getLang();
    const step = TOUR_STEPS[stepIdx];
    const title = lang === "en" ? step.title_en : step.title_cs;
    const desc = lang === "en" ? step.desc_en : step.desc_cs;
    const isFirst = stepIdx === 0;
    const isLast = stepIdx === TOUR_STEPS.length - 1;

    overlayEl.innerHTML = `
      <div class="tour-card glass" role="region" aria-label="${t("tourBadge")}">
        <div class="tour-head">
          <span class="tour-badge">${t("tourBadge")} • ${stepIdx + 1}/${TOUR_STEPS.length}</span>
          <button type="button" class="tour-close" id="btn-tour-exit" aria-label="${t("tourExit")}">✕</button>
        </div>
        <h3 class="tour-title">${title}</h3>
        <p class="tour-desc">${desc}</p>
        <div class="tour-dots" role="tablist" aria-label="Tour steps">
          ${TOUR_STEPS.map(
            (s, i) => `
            <button
              type="button"
              class="tour-dot${i === stepIdx ? " active" : i < stepIdx ? " done" : ""}"
              data-tour-idx="${i}"
              aria-label="${i + 1}"
              aria-current="${i === stepIdx ? "step" : "false"}"
            ></button>
          `
          ).join("")}
        </div>
        <div class="tour-actions">
          <button type="button" class="btn-small btn-secondary" id="btn-tour-prev" ${isFirst ? "disabled" : ""}>${t("tourPrev")}</button>
          <span class="tour-swipe-hint">${t("tourSwipeHint")}</span>
          <button type="button" class="btn-small" id="btn-tour-next">${isLast ? t("tourFinish") : t("tourNext")}</button>
        </div>
      </div>
    `;

    overlayEl.querySelector("#btn-tour-exit")?.addEventListener("click", stop);
    overlayEl.querySelector("#btn-tour-prev")?.addEventListener("click", prev);
    overlayEl.querySelector("#btn-tour-next")?.addEventListener("click", () => {
      if (isLast) stop();
      else next();
    });
    overlayEl.querySelectorAll("[data-tour-idx]").forEach((dot) => {
      dot.addEventListener("click", () => goTo(Number(dot.dataset.tourIdx)));
    });
  }

  function goTo(index) {
    stepIdx = Math.max(0, Math.min(TOUR_STEPS.length - 1, index));
    active = true;
    render();
    if (onApplyStep) onApplyStep(TOUR_STEPS[stepIdx], stepIdx);
    return stepIdx;
  }

  function start() {
    return goTo(0);
  }

  function next() {
    if (!active) return start();
    if (stepIdx < TOUR_STEPS.length - 1) return goTo(stepIdx + 1);
    stop();
    return -1;
  }

  function prev() {
    if (!active) return -1;
    if (stepIdx > 0) return goTo(stepIdx - 1);
    return stepIdx;
  }

  function stop() {
    if (!active) return false;
    active = false;
    render();
    if (onExit) onExit();
    return true;
  }

  // Mobile horizontal swipe on tour card
  if (overlayEl) {
    overlayEl.addEventListener(
      "touchstart",
      (e) => {
        if (!active || !e.touches[0]) return;
        touchStartX = e.touches[0].clientX;
        touchStartY = e.touches[0].clientY;
      },
      { passive: true }
    );
    overlayEl.addEventListener(
      "touchend",
      (e) => {
        if (!active || !e.changedTouches[0]) return;
        const dx = e.changedTouches[0].clientX - touchStartX;
        const dy = e.changedTouches[0].clientY - touchStartY;
        if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.4) {
          if (dx < 0) next();
          else prev();
        }
      },
      { passive: true }
    );
  }

  return {
    start,
    next,
    prev,
    goTo,
    stop,
    render,
    isActive: () => active,
    getStepIndex: () => stepIdx,
    getStepCount: () => TOUR_STEPS.length,
  };
}
