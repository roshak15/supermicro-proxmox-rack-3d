// 10-Question Technical Quiz Modal (MNL-2579, MNL-2564 & Proxmox VE)
// Bilingual CZ/EN, instant per-question explanation, localStorage best score

import { getLang, t } from "./i18n.js";

const BEST_SCORE_KEY = "sm3d_quiz_best";

const QUESTIONS = [
  {
    q_cs: "Jaké je oficiální označení 1U šasi serveru Supermicro AS-1115CS-TNR a jeho rozměry?",
    q_en: "What is the official 1U chassis part number and dimensions of the Supermicro AS-1115CS-TNR?",
    options_cs: [
      "CSE-LB16TS-R860AWP-A (437 × 600 × 43 mm)",
      "CSE-815TQ-R706WB (437 × 650 × 43 mm)",
      "CSE-216BE1C4-R1K23LPB (437 × 630 × 89 mm)",
      "CSE-113MFAC2-R804CB (437 × 507 × 43 mm)",
    ],
    options_en: [
      "CSE-LB16TS-R860AWP-A (437 × 600 × 43 mm)",
      "CSE-815TQ-R706WB (437 × 650 × 43 mm)",
      "CSE-216BE1C4-R1K23LPB (437 × 630 × 89 mm)",
      "CSE-113MFAC2-R804CB (437 × 507 × 43 mm)",
    ],
    answer: 0,
    exp_cs: "Dle MNL-2579 Rev 1.0c používá AS-1115CS-TNR 1U CloudDC šasi CSE-LB16TS-R860AWP-A o rozměrech 437 × 600 × 43 mm (17,2\" × 23,5\" × 1,7\").",
    exp_en: "Per MNL-2579 Rev 1.0c, AS-1115CS-TNR uses the 1U CloudDC chassis CSE-LB16TS-R860AWP-A measuring 437 × 600 × 43 mm (17.2\" × 23.5\" × 1.7\").",
  },
  {
    q_cs: "Jakou patici procesoru a maximální TDP podporuje základní deska Supermicro H13SSW?",
    q_en: "Which CPU socket and maximum TDP does the Supermicro H13SSW motherboard support?",
    options_cs: [
      "Socket SP3 (LGA-4094), max 280 W TDP",
      "Socket SP5 (LGA-6096) pro AMD EPYC 9004/9005, až 400 W TDP",
      "Dual Socket LGA-4677, až 350 W TDP",
      "Socket AM5 (LGA-1718), až 170 W TDP",
    ],
    options_en: [
      "Socket SP3 (LGA-4094), up to 280 W TDP",
      "Socket SP5 (LGA-6096) for AMD EPYC 9004/9005, up to 400 W TDP",
      "Dual Socket LGA-4677, up to 350 W TDP",
      "Socket AM5 (LGA-1718), up to 170 W TDP",
    ],
    answer: 1,
    exp_cs: "Deska H13SSW (MNL-2564 Rev 1.0d) je jednoprocesorová SoC platforma se Socket SP5 (LGA-6096) pro AMD EPYC 9004/9005 až do 400 W TDP.",
    exp_en: "The H13SSW board (MNL-2564 Rev 1.0d) is a single-socket SoC platform with Socket SP5 (LGA-6096) supporting AMD EPYC 9004/9005 up to 400 W TDP.",
  },
  {
    q_cs: "Jak je uspořádána operační paměť DDR5 na základní desce H13SSW?",
    q_en: "How is the DDR5 memory subsystem organized on the H13SSW motherboard?",
    options_cs: [
      "8 slotů DDR5 (4 kanály, 2DPC), max 1 TB",
      "16 slotů DDR4 (8 kanálů, 2DPC), max 2 TB",
      "12 slotů DDR5 ECC RDIMM (12 kanálů 1DPC, DIMMA1–DIMML1), až 3 TB",
      "24 slotů DDR5 (12 kanálů, 2DPC), až 6 TB",
    ],
    options_en: [
      "8 DDR5 slots (4 channels, 2DPC), up to 1 TB",
      "16 DDR4 slots (8 channels, 2DPC), up to 2 TB",
      "12 DDR5 ECC RDIMM slots (12 channels 1DPC, DIMMA1–DIMML1), up to 3 TB",
      "24 DDR5 slots (12 channels, 2DPC), up to 6 TB",
    ],
    answer: 2,
    exp_cs: "H13SSW má 12 symetrických slotů (6 vlevo A–F, 6 vpravo G–L) v zapojení 1DPC, což plně saturuje všech 12 DDR5 kanálů EPYC až do 3 TB ECC.",
    exp_en: "H13SSW features 12 symmetric slots (6 left A–F, 6 right G–L) in a 1DPC topology saturating all 12 EPYC DDR5 channels up to 3 TB ECC.",
  },
  {
    q_cs: "Kolik PCIe 5.0 linek vyvádí procesor AMD EPYC SP5 na desce H13SSW pro WIO, AIOM a MCIO úložiště?",
    q_en: "How many PCIe 5.0 lanes does AMD EPYC SP5 expose on H13SSW for WIO, AIOM, and MCIO storage?",
    options_cs: ["64 linek PCIe 4.0", "96 linek PCIe 5.0", "128 linek PCIe 5.0", "160 linek PCIe 5.0"],
    options_en: ["64 PCIe 4.0 lanes", "96 PCIe 5.0 lanes", "128 PCIe 5.0 lanes", "160 PCIe 5.0 lanes"],
    answer: 2,
    exp_cs: "EPYC SP5 nabízí 128 linek PCIe 5.0: P0–P3 (64 linek) napájí 2× FHHL risery + 2× OCP 3.0 AIOM, a G0–G3 (64 linek) vede do 8× MCIO x8 konektorů.",
    exp_en: "EPYC SP5 delivers 128 PCIe 5.0 lanes: P0–P3 (64 lanes) feed 2× FHHL risers + 2× OCP 3.0 AIOM slots, while G0–G3 (64 lanes) drive 8× MCIO x8 connectors.",
  },
  {
    q_cs: "Jak jsou připojeny přední 2,5\" NVMe disky přes backplane BPN-NVME5-LB16A-S10?",
    q_en: "How are the 10 front 2.5\" NVMe bays wired through the BPN-NVME5-LB16A-S10 backplane?",
    options_cs: [
      "Přes interní PCIe 4.0 switch Broadcom PEX",
      "Přímé PCIe 5.0 propojení z CPU přes 5× MCIO x8 kabely bez PCIe switche",
      "Pouze přes SATA III řadič (6 Gbps)",
      "Přes jediný externí SAS expander",
    ],
    options_en: [
      "Through an onboard Broadcom PEX PCIe 4.0 switch",
      "Direct CPU-attached PCIe 5.0 lanes via 5× MCIO x8 cables (zero switch latency)",
      "Via SATA III 6 Gbps controller only",
      "Via a single external SAS expander",
    ],
    answer: 1,
    exp_cs: "Backplane BPN-NVME5-LB16A-S10 připojuje všech 10 pozic přímo do MCIO x8 konektorů na H13SSW bez zpoždění PCIe switche (až PCIe 5.0 x4 na disk).",
    exp_en: "BPN-NVME5-LB16A-S10 wires all 10 front bays directly to H13SSW MCIO x8 headers with zero PCIe switch overhead (up to PCIe 5.0 x4 per bay).",
  },
  {
    q_cs: "Proč manuál MNL-2579 důrazně varuje před provozem serveru bez horního krytu a vzduchového usměrňovače?",
    q_en: "Why does MNL-2579 warn against running the server without the top cover and molded air shroud?",
    options_cs: [
      "Pouze kvůli ochraně proti prachu",
      "Pasivní 1U chladič SP5 spoléhá na uzavřený statický tlak ze 6× protiběžných FAN-0163L4",
      "Server má vodní chlazení integrované v krytu",
      "Bez krytu nefungují síťové porty AIOM",
    ],
    options_en: [
      "Only to prevent dust ingress",
      "The passive 1U SP5 heatsink relies on sealed static pressure from the 6× counter-rotating FAN-0163L4 wall",
      "Liquid cooling loops are built into the top cover",
      "AIOM network ports are disabled without the cover",
    ],
    answer: 1,
    exp_cs: "1U chladič CPU nemá vlastní ventilátor — stěna 6× FAN-0163L4 + Air Shroud + utěsněný Top Cover tvoří nutný tlakový tunel pro uchladění až 400 W TDP.",
    exp_en: "The 1U SP5 heatsink is passive — the 6× FAN-0163L4 wall, molded air shroud, and sealed top cover form the pressurized duct required to cool up to 400 W TDP.",
  },
  {
    q_cs: "Jakou redundanci a výkon mají napájecí zdroje PWS-861A-1R / PWS-860P-1R2 v AS-1115CS-TNR?",
    q_en: "What power rating and redundancy do the PWS-861A-1R / PWS-860P-1R2 PSUs provide?",
    options_cs: [
      "1× pevný 500 W zdroj bez hot-swap",
      "2× 860 W redundantní hot-swap zdroje (1+1, 80Plus Titanium EU / Platinum)",
      "2× 1600 W zdroje v režimu 2+0 bez redundance",
      "Externí 48 V DC adaptér",
    ],
    options_en: [
      "1× fixed 500 W non-hot-swap PSU",
      "2× 860 W redundant hot-swap PSUs (1+1, 80Plus Titanium EU / Platinum)",
      "2× 1600 W PSUs in non-redundant 2+0 mode",
      "External 48 V DC adapter",
    ],
    answer: 1,
    exp_cs: "Dva 860 W hot-swap zdroje (71,6 A na +12 V) pracují v režimu 1+1: při výpadku PSU 1 převezme PSU 2 100 % zátěže bez výpadku (0 ms).",
    exp_en: "Dual 860 W hot-swap PSUs (71.6 A on +12 V) operate in 1+1 redundancy: if PSU 1 fails, PSU 2 immediately takes 100% load with 0 ms interruption.",
  },
  {
    q_cs: "Který čip zajišťuje vzdálenou správu IPMI 2.0 / HTML5 iKVM / Redfish a jaký má zadní síťový port?",
    q_en: "Which chip handles out-of-band IPMI 2.0 / HTML5 iKVM / Redfish management and via what rear port?",
    options_cs: [
      "Intel AMT přes SD kartu",
      "ASPEED AST2600 BMC s vyhrazeným 1GbE RJ45 IPMI LAN (PHY RTL8211F)",
      "Realtek ALC888 přes VGA konektor",
      "Pouze sériový port RS-232 bez sítě",
    ],
    options_en: [
      "Intel AMT via SD card",
      "ASPEED AST2600 BMC with a dedicated 1GbE RJ45 IPMI LAN port (RTL8211F PHY)",
      "Realtek ALC888 over the VGA connector",
      "Serial RS-232 only with no network port",
    ],
    answer: 1,
    exp_cs: "ASPEED AST2600 BMC má vlastní DDR4 paměť, SPI ROM a dedikovaný 1GbE RJ45 port (RTL8211F) nad dvojicí USB 3.0 pro plnou out-of-band správu.",
    exp_en: "The ASPEED AST2600 BMC has dedicated DDR4, SPI ROM, and a dedicated 1GbE RJ45 port (RTL8211F) stacked above the rear USB 3.0 ports.",
  },
  {
    q_cs: "K čemu primárně slouží dva interní sloty M.2-C1 a M.2-C2 (PCIe 3.0 x2) v Proxmox VE?",
    q_en: "What is the recommended Proxmox VE role for the two internal M.2-C1 & M.2-C2 (PCIe 3.0 x2) slots?",
    options_cs: [
      "Dedikovaný ZFS RAID-1 boot mirror (rpool) oddělený od 10× předních NVMe datových pozic",
      "Připojení externích grafických karet",
      "Uložení záloh přes 25GbE síť",
      "Rozšíření operační paměti DDR5",
    ],
    options_en: [
      "Dedicated ZFS RAID-1 hypervisor boot mirror (rpool), physically isolated from the 10 front NVMe data bays",
      "External GPU passthrough",
      "25GbE network backup acceleration",
      "DDR5 RAM capacity expansion",
    ],
    answer: 0,
    exp_cs: "Dva interní M.2 2280/22110 sloty (CPU P4) vytvářejí v Proxmox VE čistý redundantní ZFS mirror pro OS (rpool), takže všech 10 předních NVMe pozic zůstává pro VM/Ceph.",
    exp_en: "The two internal M.2 2280/22110 slots (CPU P4) host a clean redundant ZFS RAID-1 OS mirror (rpool), freeing all 10 front NVMe bays for VM/Ceph storage.",
  },
  {
    q_cs: "Proč má náš 18U rack 3 Proxmox VE uzly (pve1, pve2, pve3) a jak probíhá Live Migration VM 101?",
    q_en: "Why does the 18U rack run 3 Proxmox VE nodes (pve1, pve2, pve3), and how does VM 101 Live Migration work?",
    options_cs: [
      "VM se musí nejprve vypnout a zkopírovat přes USB flash disk",
      "3 uzly zajišťují Corosync HA quorum (2/3) a Live Migration přenáší RAM iterativně přes 25GbE ToR switch bez výpadku",
      "Třetí uzel slouží jen jako UPS baterie",
      "Live Migration funguje pouze pro vypnuté LXC kontejnery",
    ],
    options_en: [
      "The VM must be powered off and copied over a USB flash drive",
      "3 nodes maintain Corosync HA quorum (2/3), and Live Migration iteratively pre-copies RAM over the 25GbE ToR switch with zero downtime",
      "The third node acts only as a UPS battery pack",
      "Live Migration only works for stopped LXC containers",
    ],
    answer: 1,
    exp_cs: "Tři uzly zaručují většinové Corosync 3 quorum (2/3) bez split-brainu při výpadku 1 uzlu, a KVM Live Migration iterativně kopíruje dirty RAM stránky přes 25GbE ToR (U16) s atomickým přepnutím.",
    exp_en: "Three nodes maintain majority Corosync 3 quorum (2/3) without split-brain if one node fails, and KVM Live Migration iteratively pre-copies dirty RAM pages over the 25GbE ToR switch (U16) with an atomic handoff.",
  },
];

export function createQuizController({ modalEl, bodyEl, closeBtn, triggerBtn, onOpenChange }) {
  let currentIdx = 0;
  let score = 0;
  let answered = false;
  let selectedOption = -1;
  let finished = false;

  function getBestScore() {
    try {
      return Math.max(0, Math.min(QUESTIONS.length, Number(localStorage.getItem(BEST_SCORE_KEY) || 0)));
    } catch {
      return 0;
    }
  }

  function saveBestScore(val) {
    try {
      const prev = getBestScore();
      if (val > prev) localStorage.setItem(BEST_SCORE_KEY, String(val));
    } catch {
      // ignore
    }
  }

  function render() {
    if (!bodyEl) return;
    const lang = getLang();
    const total = QUESTIONS.length;
    const best = getBestScore();

    if (finished) {
      saveBestScore(score);
      const updatedBest = getBestScore();
      const verdict =
        score >= 9
          ? t("quizScorePerfect")
          : score >= 6
          ? t("quizScoreGood")
          : t("quizScoreTryAgain");

      bodyEl.innerHTML = `
        <div class="quiz-result">
          <div class="quiz-score-ring">
            <span class="quiz-score-num">${score}</span>
            <span class="quiz-score-den">/ ${total}</span>
          </div>
          <h3>${t("quizScoreTitle")}</h3>
          <p class="quiz-verdict">${verdict}</p>
          <div class="quiz-best-pill">${t("quizBestScore", { best: updatedBest, total })}</div>
          <button type="button" class="btn-migration quiz-restart-btn" id="btn-quiz-restart">${t("quizRestart")}</button>
        </div>
      `;
      bodyEl.querySelector("#btn-quiz-restart")?.addEventListener("click", restart);
      return;
    }

    const q = QUESTIONS[currentIdx];
    const qText = lang === "en" ? q.q_en : q.q_cs;
    const opts = lang === "en" ? q.options_en : q.options_cs;
    const exp = lang === "en" ? q.exp_en : q.exp_cs;
    const pct = Math.round(((currentIdx + (answered ? 1 : 0)) / total) * 100);

    bodyEl.innerHTML = `
      <div class="quiz-topbar">
        <span class="quiz-counter">${t("quizQuestionOf", { n: currentIdx + 1, total })}</span>
        <span class="quiz-best-mini">${t("quizBestScore", { best, total })}</span>
      </div>
      <div class="quiz-progress-track">
        <div class="quiz-progress-fill" style="width:${pct}%"></div>
      </div>
      <h3 class="quiz-question">${qText}</h3>
      <div class="quiz-options" role="radiogroup" aria-label="${qText}">
        ${opts
          .map((opt, idx) => {
            let cls = "quiz-opt";
            if (answered) {
              if (idx === q.answer) cls += " correct";
              else if (idx === selectedOption) cls += " wrong";
            }
            const letter = String.fromCharCode(65 + idx);
            return `
              <button type="button" class="${cls}" data-opt-idx="${idx}" ${answered ? "disabled" : ""}>
                <span class="quiz-opt-letter">${letter}</span>
                <span class="quiz-opt-text">${opt}</span>
              </button>
            `;
          })
          .join("")}
      </div>
      ${
        answered
          ? `
        <div class="quiz-explanation ${selectedOption === q.answer ? "ok" : "bad"}" role="status" aria-live="polite">
          <strong>${selectedOption === q.answer ? "✓" : "✕"}</strong> ${exp}
        </div>
        <div class="quiz-footer">
          <button type="button" class="btn-small quiz-next-btn" id="btn-quiz-next">
            ${currentIdx + 1 < total ? t("quizNext") : t("quizResultsBtn")}
          </button>
        </div>
      `
          : ""
      }
    `;

    bodyEl.querySelectorAll(".quiz-opt").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (answered) return;
        selectedOption = Number(btn.dataset.optIdx);
        answered = true;
        if (selectedOption === q.answer) score++;
        render();
      });
    });

    bodyEl.querySelector("#btn-quiz-next")?.addEventListener("click", () => {
      if (currentIdx + 1 < total) {
        currentIdx++;
        answered = false;
        selectedOption = -1;
      } else {
        finished = true;
      }
      render();
    });
  }

  function restart() {
    currentIdx = 0;
    score = 0;
    answered = false;
    selectedOption = -1;
    finished = false;
    render();
  }

  function open() {
    if (!modalEl) return;
    render();
    modalEl.classList.remove("hidden");
    if (triggerBtn) triggerBtn.classList.add("active");
    if (onOpenChange) onOpenChange(true);
  }

  function close() {
    if (!modalEl) return;
    modalEl.classList.add("hidden");
    if (triggerBtn) triggerBtn.classList.remove("active");
    if (onOpenChange) onOpenChange(false);
  }

  function isOpen() {
    return Boolean(modalEl && !modalEl.classList.contains("hidden"));
  }

  if (closeBtn) closeBtn.addEventListener("click", close);

  return {
    open,
    close,
    isOpen,
    render,
    restart,
    getState: () => ({ open: isOpen(), currentIdx, score, total: QUESTIONS.length, best: getBestScore() }),
  };
}
