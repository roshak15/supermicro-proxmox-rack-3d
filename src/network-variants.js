// Switchable Rack Network & Security Topology Engine (v1.3.0)
// Uses real 3D sister-project models calibrated into U16 / U17 / U18:
//   - Variant 1 ("mikrotik_only"):       U18 MikroTik CCR2216 + U17 1U Blanking Panel + U16 MikroTik CRS518
//   - Variant 2 ("mikrotik_fortigate"):  U18 MikroTik CCR2216 + U17 Fortinet FortiGate 200G + U16 MikroTik CRS518
//   - Variant 3 ("mikrotik_paloalto"):   U18 MikroTik CCR2216 + U17 Palo Alto PA-3410 + U16 MikroTik CRS518
// Also manages granular visibility of all 7 cable layers & 1U Blanking Panels (with thermal recirculation physics).
// Pure ES module (browser & Node.js unit-test compatible)

export const EXTERNAL_GEAR_CATALOG = {
  ccr2216: {
    id: "ccr2216",
    slot: "U18",
    glbUrl: "./assets/gear/mikrotik_ccr2216.glb",
    repoUrl: "https://github.com/roshak15/mikrotik-ccr2216-3d",
    vendor: "MikroTik",
    model: "CCR2216-1G-12XS-2XQ",
    roleCs: "WAN / eBGP Edge & Core Router (16-Core ARM64, 12× 25G SFP28 + 2× 100G QSFP28)",
    roleEn: "WAN / eBGP Edge & Core Router (16-Core ARM64, 12× 25G SFP28 + 2× 100G QSFP28)",
    dcAvgW: 82.0,
    dcMaxW: 127.0,
    dualPsu: true,
    ratedPsuW: 150.0,
    osName: "RouterOS v7.18",
  },
  crs518: {
    id: "crs518",
    slot: "U16",
    glbUrl: "./assets/gear/mikrotik_crs518.glb",
    repoUrl: "https://github.com/roshak15/mikrotik-crs518-3d",
    vendor: "MikroTik",
    model: "CRS518-16XS-2XQ-RM",
    roleCs: "ToR 25GbE/100GbE L2/L3HW Switch (16× 25G SFP28 + 2× 100G QSFP28, Marvell 98DX8525)",
    roleEn: "ToR 25GbE/100GbE L2/L3HW Switch (16× 25G SFP28 + 2× 100G QSFP28, Marvell 98DX8525)",
    dcAvgW: 48.0,
    dcMaxW: 77.0,
    dualPsu: true,
    ratedPsuW: 150.0,
    osName: "RouterOS v7.18 (L3HW)",
  },
  fg200g: {
    id: "fg200g",
    slot: "U17",
    glbUrl: "./assets/gear/fortigate_200g.glb",
    repoUrl: "https://github.com/roshak15/fortigate-200g-3d",
    vendor: "Fortinet",
    model: "FortiGate 200G (FG-200G)",
    roleCs: "Enterprise NGFW / UTM (SP5 / NP7Lite ASIC, 10G SFP+ / 5GBASE-T, Dual AC PSU)",
    roleEn: "Enterprise NGFW / UTM (SP5 / NP7Lite ASIC, 10G SFP+ / 5GBASE-T, Dual AC PSU)",
    dcAvgW: 145.0,
    dcMaxW: 175.0,
    dualPsu: true,
    ratedPsuW: 250.0,
    ngfwThroughputGbps: 7.0,
    threatPreventionGbps: 6.0,
    osName: "FortiOS 7.4",
  },
  pa3410: {
    id: "pa3410",
    slot: "U17",
    glbUrl: "./assets/gear/paloalto_pa3410.glb",
    repoUrl: "https://github.com/roshak15/paloalto-pa-3410-3d",
    vendor: "Palo Alto Networks",
    model: "PA-3410 ML-Powered NGFW",
    roleCs: "ML-Powered NGFW (SP3 12-Core, 4× 25G SFP28 + 10G HSCI, 2× 450W AC PSU)",
    roleEn: "ML-Powered NGFW (SP3 12-Core, 4× 25G SFP28 + 10G HSCI, 2× 450W AC PSU)",
    dcAvgW: 133.0,
    dcMaxW: 170.0,
    dualPsu: true,
    ratedPsuW: 450.0,
    ngfwThroughputGbps: 12.1,
    threatPreventionGbps: 7.5,
    osName: "PAN-OS 11.2",
  },
};

export const NETWORK_VARIANTS = {
  mikrotik_only: {
    id: "mikrotik_only",
    shortLabelCs: "1× MikroTik (CCR2216 + CRS518)",
    shortLabelEn: "MikroTik Only (CCR2216 + CRS518)",
    badge: "CCR2216 + CRS518",
    u18Gear: "ccr2216",
    u17Gear: null,
    u16Gear: "crs518",
    showBlankingU17: true,
    cableVariantNode: "Cables_Var_MikroTik",
    hiddenCableVariantNode: "Cables_Var_NGFW",
    oobDcW: 19.0,
    descCs:
      "Čistý MikroTik RouterOS v7 stack: CCR2216 (U18) dělá eBGP WAN, WireGuard a L3HW firewall, přímo propojený 2× 100G QSFP28 DAC do ToR switche CRS518 (U16). Pozice U17 je zaslepená 1U Blanking Panelem.",
    descEn:
      "Pure MikroTik RouterOS v7 stack: CCR2216 (U18) handles eBGP WAN, WireGuard, and L3HW stateful firewall, linked via 2× 100G QSFP28 DAC straight into CRS518 ToR (U16). U17 is sealed with a 1U Blanking Panel.",
  },
  mikrotik_fortigate: {
    id: "mikrotik_fortigate",
    shortLabelCs: "MikroTik + FortiGate 200G",
    shortLabelEn: "MikroTik + FortiGate 200G",
    badge: "CCR2216 + FG-200G + CRS518",
    u18Gear: "ccr2216",
    u17Gear: "fg200g",
    u16Gear: "crs518",
    showBlankingU17: false,
    cableVariantNode: "Cables_Var_NGFW",
    hiddenCableVariantNode: "Cables_Var_MikroTik",
    oobDcW: 21.0,
    descCs:
      "Dvouvrstvý enterprise perimetr: CCR2216 (U18) jako čistý BGP/WAN Edge router → kaskáda do Fortinet FortiGate 200G (U17, SP5/NP7Lite L7 IPS + SSL Deep Inspection + DMZ) → ToR CRS518 (U16, L2 Ceph/Live Migration bypass).",
    descEn:
      "Two-tier enterprise perimeter: CCR2216 (U18) as clean BGP/WAN Edge router → cascade into Fortinet FortiGate 200G (U17, SP5/NP7Lite L7 IPS + SSL Inspection + DMZ) → ToR CRS518 (U16, L2 Ceph/Live Migration bypass).",
  },
  mikrotik_paloalto: {
    id: "mikrotik_paloalto",
    shortLabelCs: "MikroTik + Palo Alto PA-3410",
    shortLabelEn: "MikroTik + Palo Alto PA-3410",
    badge: "CCR2216 + PA-3410 + CRS518",
    u18Gear: "ccr2216",
    u17Gear: "pa3410",
    u16Gear: "crs518",
    showBlankingU17: false,
    cableVariantNode: "Cables_Var_NGFW",
    hiddenCableVariantNode: "Cables_Var_MikroTik",
    oobDcW: 21.0,
    descCs:
      "High-speed 25GbE datacentrový perimetr: CCR2216 (U18) jako BGP border → 25G SFP28 kaskáda do Palo Alto Networks PA-3410 (U17, App-ID + Threat Prevention 7,5 Gbps, 2× 450W PSU) → ToR CRS518 (U16).",
    descEn:
      "High-speed 25GbE datacenter perimeter: CCR2216 (U18) BGP border → 25G SFP28 cascade into Palo Alto Networks PA-3410 (U17, App-ID + 7.5 Gbps Threat Prevention, 2× 450W PSU) → ToR CRS518 (U16).",
  },
};

export const CABLE_LAYER_KEYS = [
  "patchcordsFront",
  "dac25g100g",
  "oobIpmiRear",
  "sas4Multipath",
  "power2nPe",
  "blankingPanels",
];

export const RECIRCULATION_DELTA_C_NO_BLANKING = 2.8;

export function createNetworkVariantController(initialVariant = "mikrotik_paloalto") {
  const state = {
    variantId: NETWORK_VARIANTS[initialVariant] ? initialVariant : "mikrotik_paloalto",
    layers: {
      patchcordsFront: true,
      dac25g100g: true,
      oobIpmiRear: true,
      sas4Multipath: true,
      power2nPe: true,
      blankingPanels: true,
    },
    gearExploded: {
      ccr2216: false,
      crs518: false,
      fg200g: false,
      pa3410: false,
    },
  };

  function getVariant() {
    return NETWORK_VARIANTS[state.variantId] || NETWORK_VARIANTS.mikrotik_only;
  }

  function setVariant(id) {
    if (!NETWORK_VARIANTS[id]) return getSnapshot();
    state.variantId = id;
    return getSnapshot();
  }

  function setLayerVisible(layerKey, visible) {
    if (layerKey in state.layers) {
      state.layers[layerKey] = Boolean(visible);
    }
    return getSnapshot();
  }

  function toggleLayer(layerKey) {
    if (layerKey in state.layers) {
      state.layers[layerKey] = !state.layers[layerKey];
    }
    return getSnapshot();
  }

  function setAllCablesVisible(visible) {
    const v = Boolean(visible);
    state.layers.patchcordsFront = v;
    state.layers.dac25g100g = v;
    state.layers.oobIpmiRear = v;
    state.layers.sas4Multipath = v;
    state.layers.power2nPe = v;
    return getSnapshot();
  }

  function toggleGearExplode(gearId, force = null) {
    if (gearId in state.gearExploded) {
      state.gearExploded[gearId] = force !== null ? Boolean(force) : !state.gearExploded[gearId];
    }
    return getSnapshot();
  }

  function computeNetworkPowerLoads(netGbps = 12.0) {
    const v = getVariant();
    const loadFrac = Math.max(0.05, Math.min(1.0, netGbps / 50.0));

    const routerSpec = EXTERNAL_GEAR_CATALOG[v.u18Gear];
    const switchSpec = EXTERNAL_GEAR_CATALOG[v.u16Gear];
    const ngfwSpec = v.u17Gear ? EXTERNAL_GEAR_CATALOG[v.u17Gear] : null;

    const routerDcW = Math.round((routerSpec.dcAvgW + loadFrac * (routerSpec.dcMaxW - routerSpec.dcAvgW) * 0.45) * 10) / 10;
    const switchDcW = Math.round((switchSpec.dcAvgW + loadFrac * (switchSpec.dcMaxW - switchSpec.dcAvgW) * 0.45) * 10) / 10;
    const ngfwDcW = ngfwSpec
      ? Math.round((ngfwSpec.dcAvgW + loadFrac * (ngfwSpec.dcMaxW - ngfwSpec.dcAvgW) * 0.5) * 10) / 10
      : 0;
    const oobDcW = v.oobDcW;

    return {
      routerDcW,
      switchDcW,
      ngfwDcW,
      oobDcW,
      totalNetworkDcW: Math.round((routerDcW + switchDcW + ngfwDcW + oobDcW) * 10) / 10,
      recirculationDeltaC: state.layers.blankingPanels ? 0.0 : RECIRCULATION_DELTA_C_NO_BLANKING,
    };
  }

  function getNodeVisibilityMap() {
    const v = getVariant();
    const front = state.layers.patchcordsFront;
    return {
      Cables_Patchcords_Front: front,
      Cables_Var_MikroTik: front && v.id === "mikrotik_only",
      Cables_Var_NGFW: front && v.id !== "mikrotik_only",
      Cables_DAC_25G_100G: state.layers.dac25g100g,
      Cables_OOB_IPMI_Rear: state.layers.oobIpmiRear,
      Cables_SAS4_Multipath: state.layers.sas4Multipath,
      Cables_Power_2N_PE: state.layers.power2nPe,
      Rack_Blanking_Panels: state.layers.blankingPanels,
      Rack_Blanking_U17: state.layers.blankingPanels && v.showBlankingU17,
    };
  }

  function formatCliOutput(netGbps = 12.0, storageHealth = "ONLINE") {
    const v = getVariant();
    const pwr = computeNetworkPowerLoads(netGbps);

    if (v.id === "mikrotik_only") {
      return [
        `[admin@ccr2216-core] > /routing/bgp/session/print && /interface/ethernet/monitor qsfp28-1-1,qsfp28-2-1`,
        `  U18 Router : MikroTik CCR2216-1G-12XS-2XQ (RouterOS v7.18 • ${pwr.routerDcW} W DC • 2N PSU A+B)`,
        `  U17 Slot   : 1U Blanking Panel (${state.layers.blankingPanels ? "SEALED OK" : "REMOVED -> +2.8°C recirculation!"})`,
        `  U16 Switch : MikroTik CRS518-16XS-2XQ-RM (${pwr.switchDcW} W DC • L3HW Offload Active)`,
        `  Uplink     : 2× 100G QSFP28 LACP (qsfp28-1-1 + qsfp28-2-1 -> CRS518)`,
        `  Server LACP: 6× 25G SFP28 DAC (pve1 + pve2 + pve3) • Traffic: ${netGbps.toFixed(1)} Gbps • Storage: ${storageHealth}`,
      ].join("\n");
    }

    if (v.id === "mikrotik_fortigate") {
      return [
        `FG200G-DC1 # get system performance status && diagnose sys np7lite stats`,
        `  U18 Edge   : MikroTik CCR2216-1G-12XS-2XQ (eBGP Border • ${pwr.routerDcW} W DC)`,
        `  U17 NGFW   : Fortinet FortiGate 200G (FortiOS 7.4 • SP5/NP7Lite • ${pwr.ngfwDcW} W DC • 2N PSU A+B)`,
        `  U16 ToR    : MikroTik CRS518-16XS-2XQ-RM (${pwr.switchDcW} W DC • L2 Ceph/Migration Bypass)`,
        `  UTM Policy : North-South IPS/SSL-Inspection 6.0 Gbps | East-West Ceph VLAN 20 bypasses NGFW`,
        `  Patchcords : CCR2216 -> FG-200G -> CRS518 (${state.layers.patchcordsFront ? "VISIBLE" : "HIDDEN"}) • Blanking: ${state.layers.blankingPanels ? "SEALED" : "OPEN (+2.8°C)"}`,
      ].join("\n");
    }

    return [
      `admin@PA-3410-DC1> show system info && show high-availability state`,
      `  U18 Edge   : MikroTik CCR2216-1G-12XS-2XQ (eBGP Border • ${pwr.routerDcW} W DC)`,
      `  U17 NGFW   : Palo Alto Networks PA-3410 (PAN-OS 11.2 • SP3 12-Core • ${pwr.ngfwDcW} W DC • 2× 450W PSU)`,
      `  U16 ToR    : MikroTik CRS518-16XS-2XQ-RM (${pwr.switchDcW} W DC • 16× 25G SFP28 Fabric)`,
      `  Security   : App-ID + Threat Prevention 7.5 Gbps on 4× 25G SFP28 | Ceph VLAN 20 L2 Direct on CRS518`,
      `  Patchcords : CCR2216 -> PA-3410 (25G SFP28) -> CRS518 (${state.layers.patchcordsFront ? "VISIBLE" : "HIDDEN"}) • Blanking: ${state.layers.blankingPanels ? "SEALED" : "OPEN (+2.8°C)"}`,
    ].join("\n");
  }

  function getSnapshot(netGbps = 12.0) {
    const v = getVariant();
    return {
      variantId: v.id,
      variant: v,
      activeGearIds: [v.u18Gear, v.u17Gear, v.u16Gear].filter(Boolean),
      layers: { ...state.layers },
      gearExploded: { ...state.gearExploded },
      nodeVisibility: getNodeVisibilityMap(),
      powerLoads: computeNetworkPowerLoads(netGbps),
    };
  }

  return {
    state,
    getVariant,
    setVariant,
    setLayerVisible,
    toggleLayer,
    setAllCablesVisible,
    toggleGearExplode,
    computeNetworkPowerLoads,
    getNodeVisibilityMap,
    formatCliOutput,
    getSnapshot,
  };
}
