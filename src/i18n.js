// Bilingual CZ / EN Internationalization Module (default: cs)
// Reads ?lang=en|cs query param and localStorage('sm3d_lang'), updates DOM data-i18n attributes live.

const STORAGE_KEY = "sm3d_lang";

export const DICT = {
  cs: {
    // Loading & Errors
    loaderTitle: "Načítám 3D datacentrový rack…",
    loaderErrTitle: "Nepodařilo se načíst 3D model",
    loaderErrSub: "Zkontrolujte připojení nebo soubor assets/supermicro_rack_as1115cs.glb",
    webglErrTitle: "3D WebGL akcelerace není k dispozici",
    webglErrDesc:
      "Váš prohlížeč nebo zařízení nepodporuje WebGL kontext. Stále si můžete prohlédnout předrenderované 1080p Cycles snímky, 360° video a blokové schéma desky H13SSW.",
    btnErrGallery: "🎬 Otevřít Videa & Rendery",
    btnErrSchematic: "📐 Schéma H13SSW",

    // Header & Modes
    modeHardware: "Rack & Díly",
    modeProxmox: "Hypervisor & VM",
    modeOsWeb: "OS Web UI",
    modeDriveAnatomy: "Rozborka WD",
    modeSchematic: "Schéma H13SSW",
    modeGallery: "Videa & Rendery",
    modeTour: "Prohlídka",
    modeQuiz: "Kvíz",
    qsbNetLabel: "Síť",
    qsbOpenGear: "Rozložit FW / Router",
    qsbPatch: "U15 Patch & šachtička",
    qsbOsLabel: "OS",
    ariaModes: "Režimy aplikace",
    ariaSidebarToggle: "Zobrazit nebo skrýt boční panel",
    ariaSidebarClose: "Zavřít panel",
    ariaAudioToggle: "Zapnout nebo ztlumit zvuk ventilátorů a UPS",
    ariaQualityCycle: "Přepnout kvalitu renderu (Ultra AO 2x / Crisp 2x / Balanced / Low)",
    ariaEnvCycle: "Přepnout HDRI prostředí (Datacenter / Studio)",
    mobileSheetDefault: "Detail & Fyzika",
    mobileSheetTitle: "Supermicro H13SSW • PVE / AlmaLinux • Fyzika",

    // Sidebar Tabs & Hardware Detail
    tabHardware: "Díly",
    tabProxmox: "Hypervisor",
    tabPhysics: "Fyzika",
    defaultTitle: "18U Rack & Server pve1",
    defaultDesc:
      "Klikněte přímo na server <strong>pve1</strong> v pozici U11 pro vysunutí po teleskopických kolejnicích <code>MCP-290-00063-0N</code>, nebo použijte posuvník dole pro plynulý Exploded View všech 15 komponent desky <strong>H13SSW</strong>.",
    defaultSourceRef: "Dokumentace: MNL-2579 Rev 1.0c • MNL-2564 Rev 1.0d",
    docPrefix: "Dokumentace:",
    btnFocusPart: "Zaměřit kamerou",
    btnHidePart: "Skrýt díl",
    btnShowPart: "Zobrazit díl",
    btnOpenSchematicPart: "Zobrazit ve schématu",
    partsHeading: "Komponenty (25)",
    btnHideRack: "Skrýt rám racku",
    btnShowRack: "Zobrazit rám racku",
    btnShowAll: "Zobrazit vše",

    // M12 + M16 Physics, 2N Power/UPS, Network Topology, 7 Cable Layers, Thermal JL1 & Storage Array Tab
    physNetTitle: "Síťová topologie U16–U18 (Sesterské 3D modely)",
    netVarMikrotik: "MikroTik (bez FW)",
    netVarForti: "MikroTik + FortiGate 200G",
    netVarPalo: "MikroTik + Palo Alto PA-3410",
    netExplodeCover: "Otevřít kryt",
    netCloseCover: "Zavřít kryt",
    netGearRepo: "GitHub 3D Repo ↗",
    cableLayersTitle: "7 vrstev kabeláže & záslepky 1U",
    layerPatchcords: "Patchcordy",
    layerDac: "25G / 100G DAC",
    layerOob: "IPMI OOB",
    layerSas4: "SAS4 JBOD",
    layerPower2n: "2N Power + PE",
    layerBlanking: "Záslepky 1U",
    btnAllCablesOn: "Všechny kabely ON",
    btnAllCablesOff: "Všechny kabely OFF",
    blankingRecircWarn: "Záslepky vyjmuty: +2,8 °C recirkulace horkého vzduchu!",
    btnJbodCoverOpen: "Odklopit víko 2U JBODu",
    btnJbodCoverClose: "Zavřít víko 2U JBODu",
    btnHddSeek: "Seek (I/O)",
    btnHddPark: "Park (Rampa)",
    physPowerTitle: "2N Napájení (PDU-A/B) & 2U UPS 3000 VA",
    physMains: "230 V Síť",
    physFeedA: "PDU-A (UPS)",
    physFeedB: "PDU-B (ATS)",
    physPsu1: "pve1 PSU1",
    physPsu2: "pve1 PSU2",
    physWarp: "15× Demo",
    physThermalTitle: "Termodynamika (Q = ṁ·cₚ·ΔT) & JL1 Kryt",
    physAmbientLabel: "Cold Aisle T_in",
    physMaintLabel: "Servisní pauza (Power-Off)",
    physJl1Alarm: "JL1 KRYT OTEVŘEN — Ztráta statického tlaku! 23 500 RPM / ~86 dBA",
    physStorageTitle: "Úložiště: 10× WD SN861 NVMe + 12× WD HC590 JBOD",
    physNvmePool: "10× WD SN861 16 TB NVMe (Bay 0–9)",
    physJbodPool: "12× WD HC590 26 TB 2U JBOD (Slot 0–11)",
    physHybridVdev: "Hybrid SN861 PLP Special VDEV + SLOG",
    physRepairAll: "Opravit vše",
    physDissectSn861: "Rozebrat WD SN861 (9L)",
    physDissectHc590: "Rozebrat WD HC590 (10L)",
    driveAnatomyTitle: "Hloubková rozborka WD Enterprise",
    driveExplodeLabel: "Rozklad vrstev disku",
    driveFocusCam: "Zaměřit makro",
    driveClose: "Zavřít rozborku",

    // Proxmox Panel
    pveClusterTitle: "Proxmox VE 8.3 • Cluster",
    pveClusterSub: "Host: <strong>pve1</strong> (U11) • Peers: pve2 (U9), pve3 (U7)",
    quorumOk: "Quorum 3/3",
    quorumDegraded: "Quorum 2/3 (HA)",
    telVcpu: "EPYC SP5 vCPU",
    telRam: "DDR5 ECC RAM (12-Ch)",
    telIops: "NVMe Gen5 IOPS",
    telNet: "AIOM 25GbE",
    telFan: "6× FAN-0163L4",
    telTemp: "Teplota CPU",
    psuTitle: "Napájení 1+1 • 2× 860W PWS-861A-1R",
    psuFailoverLabel: "PSU 1 Failover Test",
    psuNormalNote: "1+1 aktivní sdílení zátěže (50 / 50 %)",
    psuFaultNote: "PSU 1 odpojen — PSU 2 převzal 100 % zátěže (0 ms výpadek!)",
    vmHeading: "KVM Virtuální stroje & LXC (4)",
    btnAllVmsOn: "Zapnout vše",
    btnAllVmsOff: "Vypnout vše",
    vmServicesPrefix: "Služby:",

    // Live Migration & Extra Cluster Scenarios
    btnMigToPve2: "Live Migration (pve1 → pve2)",
    btnMigToPve1: "Live Migration (pve2 → pve1)",
    migRunningBtn: "Migruji VM 101 ({from} → {to})…",
    migDescToPve2:
      "Přenese běžící <strong>VM 101 • docker-host</strong> přes 25GbE ToR switch (U16) na uzel <strong>pve2 (U9)</strong> bez výpadku.",
    migDescToPve1:
      "<strong>VM 101 • docker-host</strong> aktuálně běží na <strong>pve2 (U9)</strong>. Kliknutím jej přenesete zpět na <strong>pve1 (U11)</strong>.",
    migStep1: "1/3 Pre-copy RAM stránek (32 GB) přes 25GbE ToR U16… {pct} %",
    migStep2: "2/3 Iterativní synchronizace dirty pages na {to}… {pct} %",
    migStep3: "3/3 Atomické přepnutí CPU stavu na {to} (0 ms výpadek)… {pct} %",
    migDone: "Hotovo! VM 101 přenesen na {to} (0 ms výpadek).",
    scenariosHeading: "Clusterové scénáře (HA • Ceph • ZFS)",
    btnHaFailover: "HA Failover (pád pve1)",
    btnHaRecover: "Obnovit pve1 (HA Recovery)",
    btnCephRep: "Ceph 3× Replikace",
    btnZfsMirror: "ZFS Mirror Boot (M.2)",
    scenarioIdleNote: "Spusťte výukovou simulaci HA failoveru, Ceph 3× NVMe replikace nebo ZFS M.2 mirroru.",
    haStatusActive: "⚡ <strong>HA Failover:</strong> pve1 ztratil heartbeat! Proxmox HA Manager automaticky restartuje VM na <strong>pve2 (U9)</strong> a <strong>pve3 (U7)</strong> (Quorum 2/3).",
    haStatusRecovered: "✅ <strong>HA Recovery:</strong> Uzel pve1 je zpět online (Quorum 3/3), služby navráceny na pve1.",
    cephStatusActive: "💾 <strong>Ceph 3× Replication:</strong> Zápisový burst NVMe OSD.0 (pve1) → synchronní 3× replikace přes 25GbE ToR (U16) na pve2 (OSD.1) & pve3 (OSD.2).",
    cephStatusDone: "✅ <strong>Ceph 3× OK:</strong> Všechny PG (active+clean), 3 kopie potvrzeny přes 25GbE fabric.",
    zfsDegraded: "⚠️ <strong>ZFS rpool DEGRADED:</strong> Výpadek M.2-C1! Boot mirror běží bez přerušení z M.2-C2, probíhá resilver…",
    zfsResilvering: "🔄 <strong>ZFS rpool RESILVER:</strong> Synchronizace bloků M.2-C2 → M.2-C1 (PCIe 3.0 x2), 0 chyb checksum.",
    zfsOnline: "✅ <strong>ZFS rpool ONLINE:</strong> M.2-C1 ↔ M.2-C2 mirror synchronní (scrub: 0 chyb, 100% redundance).",

    // Dock Controls
    stageRack: "V racku",
    stageSlide: "Vysunout",
    stageExplode: "Rozložit",
    camRack: "Celý Rack",
    camPve1: "Server pve1",
    camFront: "Čelo NVMe",
    camBoard: "Deska H13SSW",
    camRear: "Zadní I/O & PSU",
    camTop: "Shora",
    camProxmox: "Proxmox VM",
    btnLabels: "Popisky",
    btnRackFrame: "Rám racku",
    btnCabling: "Kabeláž",
    btnAirflow: "Airflow",
    btnAutorotate: "Rotace",
    btnReset: "Reset",
    hintDesktop: "Klik na pve1 vysune server • Tažením otáčet • Kolečkem přiblížit • Dvojklik reset",

    // Context Pill
    pillSeated: "Klikněte na server <strong>pve1 (U11)</strong> pro vysunutí z racku →",
    pillSlid: "Server <strong>pve1</strong> vysunutý • Klikněte pro <strong>Exploded View (100 %)</strong>",
    pillProxmox: "Proxmox VE 8.3 aktivní • <strong>{running}/4</strong> VM online • VM 101 na <strong>{host}</strong>",
    pillMigrating: "⚡ Probíhá Live Migration <strong>VM 101</strong> ({from} → {to}) přes 25GbE ToR…",
    pillAirflow: "💨 Aktivní 3D proudění vzduchu (Cold Intake → 6× FAN → SP5 → Hot Exhaust)",

    // Schematic Modal
    schematicTitle: "Interaktivní blokové schéma Supermicro H13SSW",
    schematicSub: "Podle MNL-2564 (Obr. 1-3) & MNL-2579 • Animovaný tok 128× PCIe 5.0 linek & 12× DDR5 kanálů • Kliknutím zaměříte blok ve 3D",
    btnSchematicPng: "Originální PNG z manuálu",
    btnSchematicSvg: "Interaktivní SVG schéma",
    zoneRack: "RACK 25GbE CLUSTER FABRIC & ZADNÍ I/O",
    zoneBoard: "ZÁKLADNÍ DESKA SUPERMICRO H13SSW (312,16 × 340,36 mm • SOCKET SP5 • 128× PCIe 5.0 • 12× DDR5)",
    zoneStorage: "PŘEDNÍ ÚLOŽNÁ ZÓNA — BPN-NVME5-LB16A-S10 & 10× 2,5\" HOT-SWAP",
    cpuHeroHint: "Kliknutím zaměříte Socket SP5 ve 3D →",

    // Gallery Modal
    galleryTitle: "Videa, Cycles FullHD rendery & oficiální dokumentace",
    gallerySub: "Renderováno v Blender 4.5 LTS (Cycles OPTIX + AgX) přímo ze zdroje <code>Supermicro_AS1115CS_Proxmox_Rack.blend</code>",
    tabShowcase: "🎬 Výukové video (4 akty)",
    tabTurntable: "🔄 360° Turntable",
    tabRenders: "🖼️ Cycles Rendery (4× WebP)",
    tabDocs: "📄 Manuály & .blend",
    turntableCaption: "360° plynulá orbitální animace vysunutého a rozloženého serveru Supermicro AS-1115CS-TNR před 18U rackem.",
    refStripTitle: "Referenční výkresy extrahované z oficiálních PDF manuálů:",
    refFront: "Čelní pohled (Obr. 1-1)",
    refRear: "Zadní pohled (Obr. 1-3)",
    refTop: "Pohled shora (Obr. 1-4)",
    refLayout: "Deska H13SSW (Obr. 1-6)",

    // Tour UI
    tourBadge: "Řízená prohlídka",
    tourPrev: "← Zpět",
    tourNext: "Další →",
    tourFinish: "Dokončit ✓",
    tourExit: "Ukončit",
    tourSwipeHint: "Tip: šipky ←/→ nebo přejetí prstem",

    // Quiz Modal
    quizTitle: "Technický kvíz — Supermicro AS-1115CS-TNR & Proxmox VE",
    quizSub: "10 ověřených otázek přímo z manuálů MNL-2579, MNL-2564 a architektury Proxmox VE",
    quizQuestionOf: "Otázka {n} z {total}",
    quizBestScore: "Nejlepší skóre: {best}/{total}",
    quizNext: "Další otázka →",
    quizResultsBtn: "Zobrazit výsledek",
    quizRestart: "Spustit kvíz znovu",
    quizScoreTitle: "Výsledek technického kvízu",
    quizScorePerfect: "Excelentní! Znáte Supermicro H13SSW i Proxmox VE cluster do posledního šroubku Torx T20.",
    quizScoreGood: "Skvělá práce! Většinu hardwarové i virtualizační architektury máte v malíku.",
    quizScoreTryAgain: "Dobrý začátek — projděte si Řízenou prohlídku a blokové schéma H13SSW a zkuste to znovu!",
  },

  en: {
    // Loading & Errors
    loaderTitle: "Loading 3D Datacenter Rack…",
    loaderErrTitle: "Failed to load 3D model",
    loaderErrSub: "Check network connection or assets/supermicro_rack_as1115cs.glb",
    webglErrTitle: "3D WebGL acceleration unavailable",
    webglErrDesc:
      "Your browser or device does not support WebGL. You can still explore pre-rendered 1080p Cycles images, 360° video, and the interactive H13SSW block diagram.",
    btnErrGallery: "🎬 Open Videos & Renders",
    btnErrSchematic: "📐 H13SSW Diagram",

    // Header & Modes
    modeHardware: "Rack & Parts",
    modeProxmox: "Proxmox & VMs",
    modeOsWeb: "OS Web UI",
    modeDriveAnatomy: "WD Anatomy",
    modeSchematic: "H13SSW Diagram",
    modeGallery: "Videos & Renders",
    modeTour: "Guided Tour",
    modeQuiz: "Quiz",
    qsbNetLabel: "Net",
    qsbOpenGear: "Open FW / Router",
    qsbPatch: "U15 Patch & Duct",
    qsbOsLabel: "OS",
    ariaModes: "Application modes",
    ariaSidebarToggle: "Toggle inspector sidebar",
    ariaSidebarClose: "Close panel",
    ariaAudioToggle: "Toggle synthesized fan and UPS sound",
    ariaQualityCycle: "Cycle render quality (Ultra AO 2x / Crisp 2x / Balanced / Low)",
    ariaEnvCycle: "Switch HDRI environment (Datacenter / Studio)",
    mobileSheetDefault: "Details & Physics",
    mobileSheetTitle: "Supermicro H13SSW • PVE / AlmaLinux • Physics",

    // Sidebar Tabs & Hardware Detail
    tabHardware: "Parts",
    tabProxmox: "Hypervisor",
    tabPhysics: "Physics",
    defaultTitle: "18U Rack & Server pve1",
    defaultDesc:
      "Click directly on server <strong>pve1</strong> in U11 to slide it out on telescopic rails <code>MCP-290-00063-0N</code>, or use the bottom slider for a continuous Exploded View of all 15 <strong>H13SSW</strong> subassemblies.",
    defaultSourceRef: "Documentation: MNL-2579 Rev 1.0c • MNL-2564 Rev 1.0d",
    docPrefix: "Source:",
    btnFocusPart: "Focus Camera",
    btnHidePart: "Hide Part",
    btnShowPart: "Show Part",
    btnOpenSchematicPart: "Show in Diagram",
    partsHeading: "Components (25)",
    btnHideRack: "Hide Rack Frame",
    btnShowRack: "Show Rack Frame",
    btnShowAll: "Show All",

    // M12 + M16 Physics, 2N Power/UPS, Network Topology, 7 Cable Layers, Thermal JL1 & Storage Array Tab
    physNetTitle: "Network Topology U16–U18 (Sister 3D Models)",
    netVarMikrotik: "1× MikroTik",
    netVarForti: "+ FortiGate 200G",
    netVarPalo: "+ Palo Alto PA-3410",
    netExplodeCover: "Open Cover",
    netCloseCover: "Close Cover",
    netGearRepo: "GitHub 3D Repo ↗",
    cableLayersTitle: "7 Cable Layers & 1U Blanking Panels",
    layerPatchcords: "Patchcords",
    layerDac: "25G/100G DAC",
    layerOob: "IPMI OOB",
    layerSas4: "SAS4 JBOD",
    layerPower2n: "2N Power + PE",
    layerBlanking: "Blanking U",
    btnAllCablesOn: "All Cables ON",
    btnAllCablesOff: "All Cables OFF",
    blankingRecircWarn: "⚠️ Blanking removed: +2.8 °C hot-aisle air recirculation!",
    btnJbodCoverOpen: "📂 Lift 2U JBOD Cover",
    btnJbodCoverClose: "📁 Close 2U JBOD Cover",
    btnHddSeek: "⚡ Seek (I/O)",
    btnHddPark: "🅿️ Park (Ramp)",
    physPowerTitle: "2N Power (PDU-A/B) & 2U UPS 3000 VA",
    physMains: "230V Mains",
    physFeedA: "PDU-A (UPS)",
    physFeedB: "PDU-B (Blue)",
    physPsu1: "pve1 PSU1",
    physPsu2: "pve1 PSU2",
    physWarp: "15× Demo",
    physThermalTitle: "Thermodynamics (Q = ṁ·cₚ·ΔT) & JL1 Lid",
    physAmbientLabel: "Cold Aisle T_in",
    physMaintLabel: "🛠 Maintenance Power-Off",
    physJl1Alarm: "⚠️ JL1 LID OPEN — Static Pressure Collapse! 23,500 RPM / ~86 dBA",
    physStorageTitle: "Storage: 10× WD SN861 NVMe + 12× WD HC590 JBOD",
    physNvmePool: "10× WD SN861 16TB NVMe (Bays 0–9)",
    physJbodPool: "12× WD HC590 26TB 2U JBOD (Slots 0–11)",
    physHybridVdev: "Hybrid SN861 PLP Special VDEV + SLOG",
    physRepairAll: "🔧 Repair All",
    physDissectSn861: "🔬 Dissect WD SN861 (9L)",
    physDissectHc590: "🔬 Dissect WD HC590 (10L)",
    driveAnatomyTitle: "Deep WD Enterprise Drive Teardown",
    driveExplodeLabel: "Drive Layer Explode",
    driveFocusCam: "Focus Macro",
    driveClose: "Close Anatomy",

    // Proxmox Panel
    pveClusterTitle: "Proxmox VE 8.3 • Cluster",
    pveClusterSub: "Host: <strong>pve1</strong> (U11) • Peers: pve2 (U9), pve3 (U7)",
    quorumOk: "Quorum 3/3",
    quorumDegraded: "Quorum 2/3 (HA)",
    telVcpu: "EPYC SP5 vCPU",
    telRam: "DDR5 ECC RAM (12-Ch)",
    telIops: "NVMe Gen5 IOPS",
    telNet: "AIOM 25GbE",
    telFan: "6× FAN-0163L4",
    telTemp: "CPU Temp",
    psuTitle: "1+1 Power • 2× 860W PWS-861A-1R",
    psuFailoverLabel: "PSU 1 Failover Test",
    psuNormalNote: "1+1 active load sharing (50 / 50%)",
    psuFaultNote: "PSU 1 offline — PSU 2 carrying 100% load (0 ms outage!)",
    vmHeading: "KVM Virtual Machines & LXC (4)",
    btnAllVmsOn: "Start All",
    btnAllVmsOff: "Stop All",
    vmServicesPrefix: "Services:",

    // Live Migration & Extra Cluster Scenarios
    btnMigToPve2: "Live Migration (pve1 → pve2)",
    btnMigToPve1: "Live Migration (pve2 → pve1)",
    migRunningBtn: "Migrating VM 101 ({from} → {to})…",
    migDescToPve2:
      "Migrates running <strong>VM 101 • docker-host</strong> across the 25GbE ToR switch (U16) to peer <strong>pve2 (U9)</strong> with zero downtime.",
    migDescToPve1:
      "<strong>VM 101 • docker-host</strong> is currently running on <strong>pve2 (U9)</strong>. Click to live-migrate it back to <strong>pve1 (U11)</strong>.",
    migStep1: "1/3 Pre-copying RAM pages (32 GB) via 25GbE ToR U16… {pct}%",
    migStep2: "2/3 Iterative dirty-page sync to {to}… {pct}%",
    migStep3: "3/3 Atomic CPU state handoff on {to} (0 ms downtime)… {pct}%",
    migDone: "Done! VM 101 migrated to {to} (0 ms downtime).",
    scenariosHeading: "Cluster Scenarios (HA • Ceph • ZFS)",
    btnHaFailover: "HA Failover (pve1 Fault)",
    btnHaRecover: "Recover pve1 (HA Restore)",
    btnCephRep: "Ceph 3× Replication",
    btnZfsMirror: "ZFS Mirror Boot (M.2)",
    scenarioIdleNote: "Run interactive simulations for Proxmox HA failover, Ceph 3× NVMe replication, or ZFS M.2 mirror.",
    haStatusActive: "⚡ <strong>HA Failover:</strong> pve1 lost heartbeat! Proxmox HA Manager automatically evacuates & restarts VMs on <strong>pve2 (U9)</strong> & <strong>pve3 (U7)</strong> (Quorum 2/3).",
    haStatusRecovered: "✅ <strong>HA Recovery:</strong> Node pve1 is back online (Quorum 3/3), workloads restored to pve1.",
    cephStatusActive: "💾 <strong>Ceph 3× Replication:</strong> NVMe write burst on OSD.0 (pve1) → 3× synchronous replication over 25GbE ToR (U16) to pve2 (OSD.1) & pve3 (OSD.2).",
    cephStatusDone: "✅ <strong>Ceph 3× OK:</strong> All PGs active+clean, 3 replicas committed over 25GbE fabric.",
    zfsDegraded: "⚠️ <strong>ZFS rpool DEGRADED:</strong> M.2-C1 fault injected! Boot mirror keeps running on M.2-C2, initiating resilver…",
    zfsResilvering: "🔄 <strong>ZFS rpool RESILVER:</strong> Syncing blocks M.2-C2 → M.2-C1 (PCIe 3.0 x2), 0 checksum errors.",
    zfsOnline: "✅ <strong>ZFS rpool ONLINE:</strong> M.2-C1 ↔ M.2-C2 mirror healthy (scrub: 0 errors, 100% redundant).",

    // Dock Controls
    stageRack: "In Rack",
    stageSlide: "Slide Out",
    stageExplode: "Explode",
    camRack: "Full Rack",
    camPve1: "Server pve1",
    camFront: "NVMe Front",
    camBoard: "H13SSW Board",
    camRear: "Rear I/O & PSU",
    camTop: "Top View",
    camProxmox: "Proxmox VMs",
    btnLabels: "Labels",
    btnRackFrame: "Rack Frame",
    btnCabling: "Cabling",
    btnAirflow: "Airflow",
    btnAutorotate: "Rotate",
    btnReset: "Reset",
    hintDesktop: "Click pve1 to slide out • Drag to orbit • Scroll to zoom • Double-click reset",

    // Context Pill
    pillSeated: "Click server <strong>pve1 (U11)</strong> to slide out of rack →",
    pillSlid: "Server <strong>pve1</strong> slid out • Click for <strong>Exploded View (100%)</strong>",
    pillProxmox: "Proxmox VE 8.3 active • <strong>{running}/4</strong> VMs online • VM 101 on <strong>{host}</strong>",
    pillMigrating: "⚡ Live Migration active: <strong>VM 101</strong> ({from} → {to}) over 25GbE ToR…",
    pillAirflow: "💨 3D Thermal Airflow active (Cold Intake → 6× FAN → SP5 → Hot Exhaust)",

    // Schematic Modal
    schematicTitle: "Interactive Supermicro H13SSW Block Diagram",
    schematicSub: "Per MNL-2564 (Fig. 1-3) & MNL-2579 • Animated 128× PCIe 5.0 lanes & 12× DDR5 channels • Click any block to focus in 3D",
    btnSchematicPng: "Original Manual PNG",
    btnSchematicSvg: "Interactive SVG Diagram",
    zoneRack: "RACK 25GbE CLUSTER FABRIC & REAR I/O",
    zoneBoard: "SUPERMICRO H13SSW MOTHERBOARD (312.16 × 340.36 mm • SOCKET SP5 • 128× PCIe 5.0 • 12× DDR5)",
    zoneStorage: "FRONT STORAGE ZONE — BPN-NVME5-LB16A-S10 & 10× 2.5\" HOT-SWAP",
    cpuHeroHint: "Click to focus Socket SP5 in 3D →",

    // Gallery Modal
    galleryTitle: "Videos, Cycles FullHD Renders & Official Documentation",
    gallerySub: "Rendered in Blender 4.5 LTS (Cycles OPTIX + AgX) directly from <code>Supermicro_AS1115CS_Proxmox_Rack.blend</code>",
    tabShowcase: "🎬 Showcase Video (4 Acts)",
    tabTurntable: "🔄 360° Turntable",
    tabRenders: "🖼️ Cycles Renders (4× WebP)",
    tabDocs: "📄 Manuals & .blend",
    turntableCaption: "Smooth 360° orbital animation of the slid-out and exploded Supermicro AS-1115CS-TNR server in front of the 18U rack.",
    refStripTitle: "Reference drawings extracted from official PDF manuals:",
    refFront: "Front View (Fig 1-1)",
    refRear: "Rear View (Fig 1-3)",
    refTop: "Top View (Fig 1-4)",
    refLayout: "H13SSW Layout (Fig 1-6)",

    // Tour UI
    tourBadge: "Guided Tour",
    tourPrev: "← Prev",
    tourNext: "Next →",
    tourFinish: "Finish ✓",
    tourExit: "Exit",
    tourSwipeHint: "Tip: ←/→ keys or swipe on mobile",

    // Quiz Modal
    quizTitle: "Technical Quiz — Supermicro AS-1115CS-TNR & Proxmox VE",
    quizSub: "10 verified questions grounded in MNL-2579, MNL-2564, and Proxmox VE cluster architecture",
    quizQuestionOf: "Question {n} of {total}",
    quizBestScore: "Best score: {best}/{total}",
    quizNext: "Next Question →",
    quizResultsBtn: "Show Results",
    quizRestart: "Restart Quiz",
    quizScoreTitle: "Technical Quiz Results",
    quizScorePerfect: "Outstanding! You know Supermicro H13SSW and Proxmox VE down to the Torx T20 torque spec.",
    quizScoreGood: "Great job! You have a strong grasp of the hardware and virtualization stack.",
    quizScoreTryAgain: "Good start — try the Guided Tour and H13SSW Block Diagram, then give it another shot!",
  },
};

function detectInitialLang() {
  try {
    const urlLang = new URLSearchParams(window.location.search).get("lang");
    if (urlLang === "en" || urlLang === "cs") return urlLang;
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === "en" || saved === "cs") return saved;
  } catch {
    // ignore storage access issues
  }
  return "cs";
}

let currentLang = detectInitialLang();
const listeners = new Set();

export function getLang() {
  return currentLang;
}

export function t(key, vars = null) {
  const table = DICT[currentLang] || DICT.cs;
  let str = table[key] ?? DICT.cs[key] ?? key;
  if (vars) {
    Object.entries(vars).forEach(([k, v]) => {
      str = str.replaceAll(`{${k}}`, String(v));
    });
  }
  return str;
}

export function applyDomTranslations() {
  document.documentElement.lang = currentLang;

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (!key) return;
    const val = t(key);
    if (el.hasAttribute("data-i18n-html")) {
      el.innerHTML = val;
    } else {
      el.textContent = val;
    }
  });

  document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
    const key = el.getAttribute("data-i18n-aria");
    if (key) el.setAttribute("aria-label", t(key));
  });

  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    const key = el.getAttribute("data-i18n-title");
    if (key) el.setAttribute("title", t(key));
  });

  document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
    const isAct = btn.getAttribute("data-lang-btn") === currentLang;
    btn.classList.toggle("active", isAct);
    btn.setAttribute("aria-pressed", String(isAct));
  });
}

export function setLang(lang) {
  const normalized = lang === "en" ? "en" : "cs";
  currentLang = normalized;
  try {
    window.localStorage.setItem(STORAGE_KEY, normalized);
  } catch {
    // ignore
  }
  applyDomTranslations();
  listeners.forEach((fn) => {
    try {
      fn(normalized);
    } catch (e) {
      console.error("i18n listener error:", e);
    }
  });
  return normalized;
}

export function onLangChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
