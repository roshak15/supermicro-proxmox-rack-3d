// Unified Server & Rack Thermodynamics, Airflow Static Pressure (JL1 Chassis Cover Intrusion),
// Fan Acoustics (FAN-0163L4 23,500 RPM), and Component DC Power Physics Engine
// Pure ES module (browser & Node.js unit-test compatible)

export const FAN_MIN_RPM = 5400;
export const FAN_MAX_RPM = 23500;
export const FAN_MAX_TOTAL_WATTS = 81.0; // 6x FAN-0163L4 counter-rotating 40x56mm @ 100% PWM
export const HEATSINK_THERMAL_CAP_JK = 420.0; // 1U SP5 passive copper/aluminum heatsink SNK-P0087P
export const CPU_PROCHOT_TEMP_C = 95.0;
export const AIR_DENSITY_KG_M3 = 1.19;
export const AIR_CP_J_KGK = 1005.0;
export const CFM_TO_M3S = 0.000471947;

export function createThermalPhysicsEngine(initial = {}) {
  const state = {
    ambientTempC: initial.ambientTempC ?? 22.0, // Cold aisle T_in [16..38 °C]
    cpuTempC: initial.cpuTempC ?? 44.0,
    fanRpm: initial.fanRpm ?? 6800,
    maintenanceMode: Boolean(initial.maintenanceMode ?? false), // Servisní pauza / Maintenance power-off
    coverOpenThresholdPct: 45.0,
  };

  /**
   * Advance server thermal, fan, acoustic, and DC power physics by dtSec.
   */
  function step(
    dtSec,
    {
      serverPowered = true,
      cpuLoad01 = 0.25,
      ramUsedGb = 128,
      totalRamGb = 512,
      nvmeDcW = 105,
      fabricId = "2x25g",
      explodePct = 0,
      singlePsuBoost = false,
      blankingPanelsInstalled = true,
    } = {}
  ) {
    const dt = Math.max(0.001, Math.min(2.0, dtSec));
    const coverRemoved = explodePct > state.coverOpenThresholdPct;
    const recirculationDeltaC = blankingPanelsInstalled ? 0.0 : 2.8;
    const effectiveAmbientC = state.ambientTempC + recirculationDeltaC;

    // Maintenance power-off or unpowered server -> S5 standby (AST2600 BMC alive at 14W if AC exists, fans 0 RPM)
    if (!serverPowered || state.maintenanceMode) {
      const targetCool = effectiveAmbientC + (serverPowered ? 4.0 : 0.5);
      const alpha = 1 - Math.exp(-dt / 8.0);
      state.cpuTempC = state.cpuTempC + (targetCool - state.cpuTempC) * alpha;
      state.fanRpm = 0;

      return {
        powered: false,
        maintenanceMode: state.maintenanceMode,
        coverRemoved,
        chassisIntrusionAlarm: false,
        thermalThrottling: false,
        throttleFactor: 1.0,
        ambientTempC: state.ambientTempC,
        recirculationDeltaC,
        effectiveAmbientC: Math.round(effectiveAmbientC * 10) / 10,
        cpuTempC: Math.round(state.cpuTempC * 10) / 10,
        exhaustTempC: Math.round((effectiveAmbientC + 0.8) * 10) / 10,
        deltaTAirC: 0.8,
        fanRpm: 0,
        fanPwmPct: 0,
        totalCfm: 0,
        effectiveHeatsinkCfm: 0,
        ductEfficiency: coverRemoved ? 0.12 : 1.0,
        noiseDba: 32.0, // quiet datacenter background
        dcBreakdownW: {
          bmcBoard: serverPowered ? 14.0 : 0,
          cpu: 0,
          ddr5: 0,
          nvme: 0,
          m2Boot: 0,
          nicHba: 0,
          fans: 0,
          totalDcW: serverPowered ? 14.0 : 0,
        },
      };
    }

    const chassisIntrusionAlarm = coverRemoved && !state.maintenanceMode;
    const clampedLoad = Math.max(0, Math.min(1, cpuLoad01));

    // PROCHOT# thermal throttling when CPU approaches/exceeds 95 °C
    const overTemp = Math.max(0, state.cpuTempC - (CPU_PROCHOT_TEMP_C - 3.0));
    const throttleFactor = overTemp > 0 ? Math.max(0.42, 1.0 - overTemp * 0.065) : 1.0;
    const thermalThrottling = throttleFactor < 0.96;

    // 1. Sub-system DC power breakdown inside Supermicro AS-1115CS-TNR (H13SSW)
    const bmcBoardW = 28.0; // AST2600 BMC + H13SSW VRM quiescent
    // AMD EPYC 9554P (64C, 360W TDP): 68W package C-state idle -> up to 360W full load
    const cpuW = (68.0 + Math.pow(clampedLoad, 1.08) * 292.0) * throttleFactor;
    // 12x DDR5-4800 ECC RDIMM: 2.4W idle + up to 3.9W active per DIMM
    const ramRatio = Math.max(0, Math.min(1, ramUsedGb / Math.max(1, totalRamGb)));
    const ddr5W = 12 * (2.4 + ramRatio * 3.9);
    const m2BootW = 5.6; // 2x M.2 NVMe ZFS mirror
    // Dual 25GbE AIOM (18W) + SAS4 HBA in RWIO (14W) + optional Dual 100GbE QSFP28 (+22W)
    const nicHbaW = 32.0 + (fabricId === "2x100g" ? 22.0 : 0.0);

    // 2. AST2600 BMC Fan Control Law + JL1 Chassis Intrusion Emergency Override
    let targetRpm;
    if (chassisIntrusionAlarm) {
      // Open 1U lid trips JL1 Chassis Intrusion -> BMC forces 100% emergency PWM (23,500 RPM)
      targetRpm = FAN_MAX_RPM;
    } else {
      const tempDemand = Math.max(0, (state.cpuTempC - 46.0) / 38.0);
      const ambientBoost = Math.max(0, (effectiveAmbientC - 24.0) * 320.0);
      const psuBoost = singlePsuBoost ? 1800.0 : 0.0;
      targetRpm = Math.min(
        FAN_MAX_RPM,
        FAN_MIN_RPM + Math.max(clampedLoad * 0.65, tempDemand) * 14200.0 + ambientBoost + psuBoost
      );
    }

    // Smooth rotor inertia (tau ~ 0.9s)
    const fanAlpha = 1 - Math.exp(-dt / 0.9);
    state.fanRpm = state.fanRpm + (targetRpm - state.fanRpm) * fanAlpha;
    const fanPwmPct = Math.round((state.fanRpm / FAN_MAX_RPM) * 100);

    // Cubic fan affinity power law: P ~ (RPM / RPM_max)^3
    const rpmNorm = state.fanRpm / FAN_MAX_RPM;
    const fansW = Math.max(3.2, FAN_MAX_TOTAL_WATTS * Math.pow(rpmNorm, 3));

    const totalDcW = bmcBoardW + cpuW + ddr5W + nvmeDcW + m2BootW + nicHbaW + fansW;

    // 3. Airflow CFM & 1U Static-Pressure Duct Collapse when SM_Top_Cover is removed
    const totalCfm = 96.0 * rpmNorm; // 6x FAN-0163L4 deliver ~96 CFM in 1U impedance at 23,500 RPM
    // Without SM_Top_Cover + SM_Air_Shroud sealing the 43mm 1U tunnel, ~88% of air takes the zero-impedance path into open air instead of dense 1U heatsink fins!
    const ductEfficiency = coverRemoved ? 0.12 : 1.0;
    const effectiveHeatsinkCfm = Math.max(2.5, totalCfm * ductEfficiency);

    // 4. Heatsink thermal resistance R_theta(CFM_eff) & ODE integration: C_th * dT/dt = P_cpu - (T_cpu - T_local)/R_theta
    // Front NVMe bays pre-heat intake air slightly before reaching CPU heatsink
    const preheatFromNvmeC = (nvmeDcW / Math.max(12.0, totalCfm)) * 1.65;
    const localInletTempC = effectiveAmbientC + Math.min(6.5, preheatFromNvmeC);

    // R_theta: ~0.095 K/W at high sealed CFM, rising to ~0.27 K/W when static pressure collapses
    const rThetaKW = 0.068 + 1.85 / Math.pow(effectiveHeatsinkCfm, 0.78);
    const steadyCpuTempC = localInletTempC + cpuW * rThetaKW;

    // Effective thermal time constant tau = R_theta * C_th (scaled slightly so UI responsiveness feels immediate yet physical: ~4-7s)
    const tauSec = Math.max(1.8, (rThetaKW * HEATSINK_THERMAL_CAP_JK) / 10.0);
    const tempAlpha = 1 - Math.exp(-dt / tauSec);
    state.cpuTempC = state.cpuTempC + (steadyCpuTempC - state.cpuTempC) * tempAlpha;

    // 5. Bulk Server Exhaust Air Temperature: Q = m_dot * c_p * dT
    const volumeFlowM3s = Math.max(0.004, totalCfm * CFM_TO_M3S);
    const massFlowKgS = AIR_DENSITY_KG_M3 * volumeFlowM3s;
    const deltaTAirC = Math.min(34.0, (totalDcW * 1.055) / (massFlowKgS * AIR_CP_J_KGK));
    const exhaustTempC = effectiveAmbientC + deltaTAirC;

    // 6. Fan Acoustic Sound Pressure Level @ 1m: Lp = Lp0 + 50 * log10(RPM / RPM0) (+3.2 dB with open cover!)
    const baseNoise = 54.5 + 46.0 * Math.log10(Math.max(1, state.fanRpm) / FAN_MIN_RPM);
    const noiseDba = Math.max(42.0, baseNoise + (coverRemoved ? 3.2 : 0));

    return {
      powered: true,
      maintenanceMode: state.maintenanceMode,
      coverRemoved,
      chassisIntrusionAlarm,
      thermalThrottling,
      throttleFactor: Math.round(throttleFactor * 1000) / 1000,
      ambientTempC: Math.round(state.ambientTempC * 10) / 10,
      recirculationDeltaC,
      effectiveAmbientC: Math.round(effectiveAmbientC * 10) / 10,
      cpuTempC: Math.round(state.cpuTempC * 10) / 10,
      steadyCpuTempC: Math.round(steadyCpuTempC * 10) / 10,
      exhaustTempC: Math.round(exhaustTempC * 10) / 10,
      deltaTAirC: Math.round(deltaTAirC * 10) / 10,
      fanRpm: Math.round(state.fanRpm),
      fanPwmPct,
      totalCfm: Math.round(totalCfm * 10) / 10,
      effectiveHeatsinkCfm: Math.round(effectiveHeatsinkCfm * 10) / 10,
      ductEfficiency,
      noiseDba: Math.round(noiseDba * 10) / 10,
      ashraeWarning: state.ambientTempC > 35.0,
      dcBreakdownW: {
        bmcBoard: Math.round(bmcBoardW * 10) / 10,
        cpu: Math.round(cpuW * 10) / 10,
        ddr5: Math.round(ddr5W * 10) / 10,
        nvme: Math.round(nvmeDcW * 10) / 10,
        m2Boot: m2BootW,
        nicHba: nicHbaW,
        fans: Math.round(fansW * 10) / 10,
        totalDcW: Math.round(totalDcW * 10) / 10,
      },
    };
  }

  return {
    state,
    step,
    setAmbientTempC: (tC) => {
      state.ambientTempC = Math.max(15, Math.min(40, Number(tC) || 22));
      return state.ambientTempC;
    },
    setMaintenanceMode: (on) => {
      state.maintenanceMode = Boolean(on);
      return state.maintenanceMode;
    },
  };
}
