// 2N A+B Datacenter Power Distribution (230 V / 50 Hz), 80 PLUS Titanium PSU Curve,
// and 2U 3000 VA / 2700 W Online Double-Conversion Rack UPS (Peukert Battery + NUT upsmon)
// Pure ES module (browser & Node.js unit-test compatible)

export const MAINS_VOLTAGE_V = 230.0;
export const PSU_RATED_DC_W = 860.0; // Supermicro PWS-861A-1R (80 PLUS Titanium) / PWS-860P-1R2
export const PSU_OCP_LIMIT_DC_W = 989.0; // 115% over-current protection trip
export const UPS_RATED_VA = 3000.0;
export const UPS_RATED_W = 2700.0;

export const BATTERY_PROFILES = {
  lifepo4: {
    id: "lifepo4",
    label: "LiFePO4 76.8V 10Ah (768 Wh)",
    nominalWh: 768.0,
    peukertK: 1.05,
    refHours: 1.0,
    inverterEff: 0.94,
    chargeWatts: 125.0,
  },
  vrla: {
    id: "vrla",
    label: "VRLA AGM 6×12V 9Ah (648 Wh)",
    nominalWh: 648.0,
    peukertK: 1.18,
    refHours: 1.0,
    inverterEff: 0.93,
    chargeWatts: 95.0,
  },
};

// 80 PLUS Titanium (230V Internal Redundant) efficiency curve
const TITANIUM_EFF_CURVE = [
  [0.0, 0.68],
  [0.05, 0.86],
  [0.10, 0.90],
  [0.20, 0.94],
  [0.50, 0.96],
  [0.80, 0.95],
  [1.00, 0.94],
  [1.15, 0.922],
];

// Active PFC power factor curve vs PSU load fraction
const PFC_CURVE = [
  [0.0, 0.78],
  [0.05, 0.88],
  [0.10, 0.93],
  [0.20, 0.965],
  [0.50, 0.988],
  [1.00, 0.993],
];

function interpCurve(curve, x) {
  if (x <= curve[0][0]) return curve[0][1];
  const last = curve[curve.length - 1];
  if (x >= last[0]) return last[1];
  for (let i = 0; i < curve.length - 1; i++) {
    const [x0, y0] = curve[i];
    const [x1, y1] = curve[i + 1];
    if (x >= x0 && x <= x1) {
      const t = (x - x0) / (x1 - x0);
      return y0 + t * (y1 - y0);
    }
  }
  return last[1];
}

export function psuEfficiencyTitanium(loadFrac) {
  return interpCurve(TITANIUM_EFF_CURVE, Math.max(0, loadFrac));
}

export function psuPowerFactor(loadFrac) {
  return interpCurve(PFC_CURVE, Math.max(0, loadFrac));
}

/**
 * Evaluate a dual-PSU device connected to PDU-A (PSU1) and PDU-B (PSU2).
 */
export function evaluateDualPsuLoad({
  dcWatts,
  ratedDcWatts = PSU_RATED_DC_W,
  ocpDcWatts = PSU_OCP_LIMIT_DC_W,
  feedAAvailable = true,
  feedBAvailable = true,
  psu1Enabled = true,
  psu2Enabled = true,
}) {
  const psu1Alive = Boolean(feedAAvailable && psu1Enabled);
  const psu2Alive = Boolean(feedBAvailable && psu2Enabled);

  if (!psu1Alive && !psu2Alive) {
    return {
      powered: false,
      redundant: false,
      ocpTripped: false,
      throttled: false,
      dcTotalW: 0,
      acTotalW: 0,
      vaTotal: 0,
      lossTotalW: 0,
      psu1: { alive: false, loadFrac: 0, dcW: 0, acW: 0, va: 0, amps: 0, eff: 0, pf: 0, lossW: 0 },
      psu2: { alive: false, loadFrac: 0, dcW: 0, acW: 0, va: 0, amps: 0, eff: 0, pf: 0, lossW: 0 },
    };
  }

  const activeCount = (psu1Alive ? 1 : 0) + (psu2Alive ? 1 : 0);
  const perPsuDcRaw = dcWatts / activeCount;
  const ocpTripped = perPsuDcRaw > ocpDcWatts;

  if (ocpTripped) {
    return {
      powered: false,
      redundant: false,
      ocpTripped: true,
      throttled: true,
      dcTotalW: 0,
      acTotalW: 0,
      vaTotal: 0,
      lossTotalW: 0,
      psu1: { alive: psu1Alive, loadFrac: perPsuDcRaw / ratedDcWatts, dcW: 0, acW: 0, va: 0, amps: 0, eff: 0, pf: 0, lossW: 0 },
      psu2: { alive: psu2Alive, loadFrac: perPsuDcRaw / ratedDcWatts, dcW: 0, acW: 0, va: 0, amps: 0, eff: 0, pf: 0, lossW: 0 },
    };
  }

  // PMBus PROCHOT# / power-capping above 100% rated capacity (between 860W and 989W on single surviving PSU)
  const throttled = perPsuDcRaw > ratedDcWatts;
  const perPsuDc = Math.min(perPsuDcRaw, ratedDcWatts * 1.08);

  function calcUnit(alive) {
    if (!alive) {
      return { alive: false, loadFrac: 0, dcW: 0, acW: 0, va: 0, amps: 0, eff: 0, pf: 0, lossW: 0 };
    }
    const loadFrac = perPsuDc / ratedDcWatts;
    const eff = psuEfficiencyTitanium(loadFrac);
    const pf = psuPowerFactor(loadFrac);
    const acW = perPsuDc / eff;
    const va = acW / pf;
    const amps = va / MAINS_VOLTAGE_V;
    const lossW = acW - perPsuDc;
    return {
      alive: true,
      loadFrac,
      dcW: perPsuDc,
      acW,
      va,
      amps,
      eff,
      pf,
      lossW,
    };
  }

  const psu1 = calcUnit(psu1Alive);
  const psu2 = calcUnit(psu2Alive);

  return {
    powered: true,
    redundant: psu1Alive && psu2Alive,
    ocpTripped: false,
    throttled,
    dcTotalW: psu1.dcW + psu2.dcW,
    acTotalW: psu1.acW + psu2.acW,
    vaTotal: psu1.va + psu2.va,
    lossTotalW: psu1.lossW + psu2.lossW,
    psu1,
    psu2,
  };
}

/**
 * Compute remaining UPS battery runtime in seconds using Peukert's Law:
 *   t_hours = H * ((E_nom * eta_inv) / (P_load * H)) ^ k * SoC
 */
export function computePeukertRuntimeSec({
  loadWatts,
  soc = 1.0,
  profile = BATTERY_PROFILES.lifepo4,
}) {
  const clampedSoc = Math.max(0, Math.min(1, soc));
  if (clampedSoc <= 0) return 0;
  const effectiveWatts = Math.max(25.0, loadWatts);
  const usableFullWh = profile.nominalWh * profile.inverterEff;
  const ratio = usableFullWh / (effectiveWatts * profile.refHours);
  const fullRuntimeHours = profile.refHours * Math.pow(ratio, profile.peukertK);
  return Math.max(0, fullRuntimeHours * 3600.0 * clampedSoc);
}

export function createPowerUpsEngine(initialOptions = {}) {
  const state = {
    gridMainsOnline: true, // Building 230V AC supply
    feedABreakerOn: true,  // Breaker between 2U UPS output and 0U PDU-A (Black/Red)
    feedBBreakerOn: true,  // Breaker on independent B-branch / ATS to 0U PDU-B (Blue)
    pve1Psu1On: true,      // Hero server pve1 PSU1 (inner -> PDU-A)
    pve1Psu2On: true,      // Hero server pve1 PSU2 (outer -> PDU-B)
    jbodPoweredOn: true,   // U4-U5 2U 12-bay JBOD shelf power switch
    batteryProfileId: initialOptions.batteryProfileId || "lifepo4",
    batterySoc: 1.0,       // 0.0 .. 1.0
    nutLowBattSoc: 0.20,   // 20% triggers NUT upsmon FSD graceful VM shutdown
    nutCriticalSoc: 0.05,  // 5% powers down nodes into S5
    nutFsdTriggered: false,
    nutNodesHalted: false,
    timeWarp: initialOptions.timeWarp || 1.0, // e.g. 12x during blackout demo
    upsMode: "ONLINE",     // ONLINE | ON_BATTERY | LOW_BATTERY_FSD | BYPASS_OVERLOAD | DEPLETED | CHARGING
    events: [],
  };

  function pushEvent(code, messageCs, messageEn) {
    state.events.unshift({
      ts: Date.now(),
      code,
      cs: messageCs,
      en: messageEn,
    });
    if (state.events.length > 24) state.events.length = 24;
  }

  /**
   * Step power & UPS state over dtSec (real seconds) given DC demands of rack equipment.
   */
  function step(dtSec, loads = {}, callbacks = {}) {
    const profile = BATTERY_PROFILES[state.batteryProfileId] || BATTERY_PROFILES.lifepo4;
    const pve1DcDemand = Math.max(0, loads.pve1DcW ?? 240);
    const pve2DcDemand = state.nutNodesHalted ? 14 : Math.max(0, loads.pve2DcW ?? 205);
    const pve3DcDemand = state.nutNodesHalted ? 14 : Math.max(0, loads.pve3DcW ?? 195);
    const torDcDemand = Math.max(0, loads.torDcW ?? 68);
    const jbodDcDemand = state.jbodPoweredOn ? Math.max(0, loads.jbodDcW ?? 118) : 6;
    const routerDcDemand = Math.max(0, loads.routerDcW ?? 0);
    const ngfwDcDemand = Math.max(0, loads.ngfwDcW ?? 0);
    const oobDcDemand = Math.max(0, loads.oobDcW ?? 0);

    // Determine if UPS has AC input or battery energy left to energize Feed A
    const upsHasBattery = state.batterySoc > 0.0005;
    const upsOutputAlive = state.gridMainsOnline || upsHasBattery;
    const feedAAvailable = upsOutputAlive && state.feedABreakerOn;
    // Feed B is independent utility / ATS branch (drops during full building blackout, survives UPS/PDU-A fault!)
    const feedBAvailable = state.gridMainsOnline && state.feedBBreakerOn;

    const pve1Power = evaluateDualPsuLoad({
      dcWatts: state.nutNodesHalted ? 14 : pve1DcDemand,
      ratedDcWatts: PSU_RATED_DC_W,
      feedAAvailable,
      feedBAvailable,
      psu1Enabled: state.pve1Psu1On,
      psu2Enabled: state.pve1Psu2On,
    });
    const pve2Power = evaluateDualPsuLoad({
      dcWatts: pve2DcDemand,
      ratedDcWatts: PSU_RATED_DC_W,
      feedAAvailable,
      feedBAvailable,
    });
    const pve3Power = evaluateDualPsuLoad({
      dcWatts: pve3DcDemand,
      ratedDcWatts: PSU_RATED_DC_W,
      feedAAvailable,
      feedBAvailable,
    });
    const torPower = evaluateDualPsuLoad({
      dcWatts: torDcDemand,
      ratedDcWatts: 250,
      ocpDcWatts: 310,
      feedAAvailable,
      feedBAvailable,
    });
    const jbodPower = evaluateDualPsuLoad({
      dcWatts: jbodDcDemand,
      ratedDcWatts: 920, // Supermicro PWS-920P-SQ
      ocpDcWatts: 1060,
      feedAAvailable,
      feedBAvailable,
    });
    const routerPower =
      routerDcDemand > 0
        ? evaluateDualPsuLoad({
            dcWatts: routerDcDemand,
            ratedDcWatts: 150, // MikroTik CCR2216 dual hot-swap PSU
            ocpDcWatts: 190,
            feedAAvailable,
            feedBAvailable,
          })
        : null;
    const ngfwPower =
      ngfwDcDemand > 0
        ? evaluateDualPsuLoad({
            dcWatts: ngfwDcDemand,
            ratedDcWatts: 450, // FortiGate 200G / Palo Alto PA-3410 dual PSU
            ocpDcWatts: 520,
            feedAAvailable,
            feedBAvailable,
          })
        : null;
    const oobPower =
      oobDcDemand > 0
        ? evaluateDualPsuLoad({
            dcWatts: oobDcDemand,
            ratedDcWatts: 65,
            ocpDcWatts: 85,
            feedAAvailable,
            feedBAvailable,
          })
        : null;

    const devices = {
      pve1: pve1Power,
      pve2: pve2Power,
      pve3: pve3Power,
      tor: torPower,
      jbod: jbodPower,
      ...(routerPower ? { router: routerPower } : {}),
      ...(ngfwPower ? { ngfw: ngfwPower } : {}),
      ...(oobPower ? { oob: oobPower } : {}),
    };
    const list = Object.values(devices);

    // Aggregate 0U PDU-A (all PSU1 legs) and 0U PDU-B (all PSU2 legs)
    const pduAAcW = list.reduce((s, d) => s + d.psu1.acW, 0);
    const pduAVa = list.reduce((s, d) => s + d.psu1.va, 0);
    const pduAAmps = pduAVa / MAINS_VOLTAGE_V;
    const pduAPf = pduAVa > 1 ? pduAAcW / pduAVa : 0.98;

    const pduBAcW = list.reduce((s, d) => s + d.psu2.acW, 0);
    const pduBVa = list.reduce((s, d) => s + d.psu2.va, 0);
    const pduBAmps = pduBVa / MAINS_VOLTAGE_V;
    const pduBPf = pduBVa > 1 ? pduBAcW / pduBVa : 0.98;

    // 2U UPS (U1-U2) backs PDU-A (+ its own 18W double-conversion control overhead)
    const upsSelfW = upsOutputAlive ? 18.0 : 0.0;
    const upsOutW = pduAAcW;
    const upsOutVa = pduAVa;
    const upsLoadPct = Math.max((upsOutW / UPS_RATED_W) * 100, (upsOutVa / UPS_RATED_VA) * 100);
    const upsOverload = upsOutW > UPS_RATED_W || upsOutVa > UPS_RATED_VA;

    const simDt = Math.max(0, dtSec) * Math.max(1, state.timeWarp);

    if (!state.gridMainsOnline) {
      if (state.batterySoc > 0) {
        // Discharge battery according to Peukert's Law
        const fullSecAtLoad = computePeukertRuntimeSec({
          loadWatts: upsOutW + upsSelfW,
          soc: 1.0,
          profile,
        });
        const dSoc = fullSecAtLoad > 0 ? simDt / fullSecAtLoad : 1;
        state.batterySoc = Math.max(0, state.batterySoc - dSoc);

        if (state.batterySoc <= state.nutLowBattSoc && !state.nutFsdTriggered) {
          state.nutFsdTriggered = true;
          pushEvent(
            "NUT_FSD",
            "NUT upsmon: Baterie UPS ≤ 20 % (OB LB) — spouštím řízené vypnutí VM/kontejnerů (FSD)!",
            "NUT upsmon: UPS battery ≤ 20% (OB LB) — executing graceful VM/container shutdown (FSD)!"
          );
          if (callbacks.onNutGracefulShutdown) callbacks.onNutGracefulShutdown();
        }
        if (state.batterySoc <= state.nutCriticalSoc && !state.nutNodesHalted) {
          state.nutNodesHalted = true;
          pushEvent(
            "NUT_HALT",
            "NUT upsmon: Baterie ≤ 5 % — ZFS/Ceph sync dokončen, uzly přepnuty do S5 Standby.",
            "NUT upsmon: Battery ≤ 5% — ZFS/Ceph sync complete, cluster nodes parked in S5 Standby."
          );
          if (callbacks.onNutNodesHalt) callbacks.onNutNodesHalt();
        }
        state.upsMode = state.nutFsdTriggered ? "LOW_BATTERY_FSD" : "ON_BATTERY";
      } else {
        state.batterySoc = 0;
        state.upsMode = "DEPLETED";
      }
    } else {
      // Mains online: reset NUT flags if battery recharged above 25% or immediately allow recovery
      if (state.nutNodesHalted && state.batterySoc >= 0.08) {
        state.nutNodesHalted = false;
      }
      if (state.nutFsdTriggered && state.batterySoc >= 0.25) {
        state.nutFsdTriggered = false;
      }
      if (state.batterySoc < 0.999) {
        const chargeDelta = (profile.chargeWatts * 0.9 * (simDt / 3600.0)) / profile.nominalWh;
        state.batterySoc = Math.min(1.0, state.batterySoc + chargeDelta);
        state.upsMode = upsOverload ? "BYPASS_OVERLOAD" : "CHARGING";
      } else {
        state.batterySoc = 1.0;
        state.upsMode = upsOverload ? "BYPASS_OVERLOAD" : "ONLINE";
      }
    }

    const upsRuntimeSec = computePeukertRuntimeSec({
      loadWatts: upsOutW + upsSelfW,
      soc: state.batterySoc,
      profile,
    });

    const upsAcInputW = state.gridMainsOnline
      ? upsOutW / 0.955 + upsSelfW + (state.batterySoc < 0.999 ? profile.chargeWatts : 0)
      : 0;

    const rackTotalDcW = list.reduce((s, d) => s + d.dcTotalW, 0);
    const rackEquipmentAcW = pduAAcW + pduBAcW;
    const rackMainsAcW = upsAcInputW + pduBAcW;
    const rackTotalVa = pduAVa + pduBVa;
    const rackTotalAmps = rackTotalVa / MAINS_VOLTAGE_V;
    const rackHeatBtuHr = (rackEquipmentAcW + upsSelfW) * 3.41214;

    return {
      breakers: {
        gridMainsOnline: state.gridMainsOnline,
        feedABreakerOn: state.feedABreakerOn,
        feedBBreakerOn: state.feedBBreakerOn,
        feedAAvailable,
        feedBAvailable,
        pve1Psu1On: state.pve1Psu1On,
        pve1Psu2On: state.pve1Psu2On,
        jbodPoweredOn: state.jbodPoweredOn,
      },
      devices,
      pduA: {
        online: feedAAvailable,
        acW: pduAAcW,
        va: pduAVa,
        amps: pduAAmps,
        pf: pduAPf,
      },
      pduB: {
        online: feedBAvailable,
        acW: pduBAcW,
        va: pduBVa,
        amps: pduBAmps,
        pf: pduBPf,
      },
      ups: {
        mode: state.upsMode,
        profileId: profile.id,
        profileLabel: profile.label,
        soc: state.batterySoc,
        socPct: Math.round(state.batterySoc * 1000) / 10,
        runtimeSec: upsRuntimeSec,
        runtimeMin: Math.round((upsRuntimeSec / 60) * 10) / 10,
        outW: upsOutW,
        outVa: upsOutVa,
        loadPct: Math.round(upsLoadPct * 10) / 10,
        overload: upsOverload,
        nutFsdTriggered: state.nutFsdTriggered,
        nutNodesHalted: state.nutNodesHalted,
        inputVoltageV: state.gridMainsOnline ? MAINS_VOLTAGE_V : 0,
        outputVoltageV: upsOutputAlive ? MAINS_VOLTAGE_V : 0,
        timeWarp: state.timeWarp,
      },
      rack: {
        dcW: rackTotalDcW,
        equipmentAcW: rackEquipmentAcW,
        mainsAcW: rackMainsAcW,
        va: rackTotalVa,
        amps: rackTotalAmps,
        btuPerHour: rackHeatBtuHr,
      },
      events: state.events,
    };
  }

  function setGridMains(online) {
    const next = Boolean(online);
    if (state.gridMainsOnline !== next) {
      state.gridMainsOnline = next;
      if (!next) {
        pushEvent(
          "GRID_BLACKOUT",
          "Výpadek sítě 230 V! Větev PDU-B bez napětí, 2U UPS přebírá větev PDU-A z baterie (0 ms).",
          "230V Utility Blackout! PDU-B de-energized, 2U UPS sustaining PDU-A on battery (0 ms transfer)."
        );
      } else {
        state.nutFsdTriggered = false;
        state.nutNodesHalted = false;
        pushEvent(
          "GRID_RESTORED",
          "Síť 230 V obnovena — PDU-B opět aktivní, 2U UPS přepnuta do ONLINE + nabíjení baterie.",
          "230V Utility restored — PDU-B re-energized, 2U UPS back ONLINE + recharging battery."
        );
      }
    }
    return state.gridMainsOnline;
  }

  function setFeedA(on) {
    state.feedABreakerOn = Boolean(on);
    pushEvent(
      state.feedABreakerOn ? "FEEDA_ON" : "FEEDA_OFF",
      state.feedABreakerOn ? "Jistič PDU-A (Černá větev) zapnut." : "Jistič PDU-A vypnut — servery přecházejí 100 % na PSU2 (PDU-B).",
      state.feedABreakerOn ? "PDU-A breaker (Black feed) closed." : "PDU-A breaker opened — servers shifting 100% load to PSU2 (PDU-B)."
    );
    return state.feedABreakerOn;
  }

  function setFeedB(on) {
    state.feedBBreakerOn = Boolean(on);
    pushEvent(
      state.feedBBreakerOn ? "FEEDB_ON" : "FEEDB_OFF",
      state.feedBBreakerOn ? "Jistič PDU-B (Modrá větev) zapnut." : "Jistič PDU-B vypnut — servery přecházejí 100 % na PSU1 (PDU-A / UPS).",
      state.feedBBreakerOn ? "PDU-B breaker (Blue feed) closed." : "PDU-B breaker opened — servers shifting 100% load to PSU1 (PDU-A / UPS)."
    );
    return state.feedBBreakerOn;
  }

  function setPve1Psu(psuIndex, on) {
    if (psuIndex === 1) state.pve1Psu1On = Boolean(on);
    else state.pve1Psu2On = Boolean(on);
  }

  function setBatteryProfile(profileId) {
    if (BATTERY_PROFILES[profileId]) state.batteryProfileId = profileId;
  }

  function setBatterySoc(soc) {
    state.batterySoc = Math.max(0, Math.min(1, Number(soc)));
    if (state.batterySoc > state.nutLowBattSoc) state.nutFsdTriggered = false;
    if (state.batterySoc > state.nutCriticalSoc) state.nutNodesHalted = false;
  }

  function setTimeWarp(mult) {
    state.timeWarp = Math.max(1, Math.min(60, Number(mult) || 1));
  }

  function setJbodPowered(on) {
    state.jbodPoweredOn = Boolean(on);
  }

  function reset() {
    state.gridMainsOnline = true;
    state.feedABreakerOn = true;
    state.feedBBreakerOn = true;
    state.pve1Psu1On = true;
    state.pve1Psu2On = true;
    state.jbodPoweredOn = true;
    state.batterySoc = 1.0;
    state.nutFsdTriggered = false;
    state.nutNodesHalted = false;
    state.upsMode = "ONLINE";
  }

  return {
    state,
    step,
    setGridMains,
    setFeedA,
    setFeedB,
    setPve1Psu,
    setBatteryProfile,
    setBatterySoc,
    setTimeWarp,
    setJbodPowered,
    reset,
  };
}
