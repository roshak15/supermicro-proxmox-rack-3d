import test from "node:test";
import assert from "node:assert/strict";

import {
  psuEfficiencyTitanium,
  evaluateDualPsuLoad,
  computePeukertRuntimeSec,
  createPowerUpsEngine,
  BATTERY_PROFILES,
} from "../src/power-ups.js";
import { createStorageEngine, DRIVE_SPECS } from "../src/storage-engine.js";
import { createThermalPhysicsEngine, FAN_MAX_RPM } from "../src/physics-engine.js";

test("80 PLUS Titanium curve & 2N A/B PSU load sharing vs failover", () => {
  // Peak efficiency at 50% load (96%) > 10% load (90%) and 100% load (94%)
  assert.equal(psuEfficiencyTitanium(0.5), 0.96);
  assert.equal(psuEfficiencyTitanium(0.1), 0.90);
  assert.equal(psuEfficiencyTitanium(1.0), 0.94);

  // Redundant 50/50 split on 820W DC -> 410W DC per PSU (~47.7% load, right at ~95.9% Titanium peak!)
  const dual = evaluateDualPsuLoad({ dcWatts: 820, feedAAvailable: true, feedBAvailable: true });
  assert.equal(dual.powered, true);
  assert.equal(dual.redundant, true);
  assert.equal(dual.psu1.dcW, 410);
  assert.equal(dual.psu2.dcW, 410);
  assert.ok(dual.acTotalW > dual.dcTotalW);
  assert.ok(dual.vaTotal > dual.acTotalW);

  // Feed A failure -> PSU1 = 0W, PSU2 = 820W DC (~95.3% load -> eff drops to ~94.2%, higher AC draw & heat in PSU2!)
  const failA = evaluateDualPsuLoad({ dcWatts: 820, feedAAvailable: false, feedBAvailable: true });
  assert.equal(failA.powered, true);
  assert.equal(failA.redundant, false);
  assert.equal(failA.psu1.acW, 0);
  assert.equal(failA.psu2.dcW, 820);
  assert.ok(failA.acTotalW > dual.acTotalW);

  // Both Feed A and Feed B lost -> unpowered
  const blackoutNoUps = evaluateDualPsuLoad({ dcWatts: 600, feedAAvailable: false, feedBAvailable: false });
  assert.equal(blackoutNoUps.powered, false);
});

test("Peukert battery physics & 2U UPS Blackout -> NUT graceful shutdown", () => {
  // Peukert non-linearity on VRLA (k=1.18): doubling load cuts runtime by MORE than 2x!
  const t400 = computePeukertRuntimeSec({ loadWatts: 400, soc: 1.0, profile: BATTERY_PROFILES.vrla });
  const t800 = computePeukertRuntimeSec({ loadWatts: 800, soc: 1.0, profile: BATTERY_PROFILES.vrla });
  assert.ok(t800 < t400 * 0.46, `Expected Peukert non-linear drop: t800=${t800}s vs t400=${t400}s`);

  const eng = createPowerUpsEngine({ batteryProfileId: "lifepo4", timeWarp: 30 });
  let snap = eng.step(1.0, { pve1DcW: 320, pve2DcW: 220, pve3DcW: 210, torDcW: 68, jbodDcW: 120 });
  assert.equal(snap.ups.mode, "ONLINE");
  assert.ok(snap.pduA.online && snap.pduB.online);

  // Trigger utility blackout: PDU-B drops immediately, PDU-A stays alive via 2U UPS!
  eng.setGridMains(false);
  let fsdCalled = false;
  snap = eng.step(2.0, { pve1DcW: 320, pve2DcW: 220, pve3DcW: 210, torDcW: 68, jbodDcW: 120 });
  assert.equal(snap.pduB.online, false);
  assert.equal(snap.pduA.online, true);
  assert.equal(snap.devices.pve1.powered, true);
  assert.equal(snap.ups.mode, "ON_BATTERY");
  assert.ok(snap.ups.soc < 1.0);

  // Drain below 20% SoC -> NUT FSD graceful shutdown fires!
  eng.setBatterySoc(0.205);
  snap = eng.step(3.0, { pve1DcW: 320 }, { onNutGracefulShutdown: () => { fsdCalled = true; } });
  assert.equal(fsdCalled, true);
  assert.equal(snap.ups.nutFsdTriggered, true);
  assert.equal(snap.ups.mode, "LOW_BATTERY_FSD");
});

test("Storage Array Engine: ZFS RAID10 vs RAIDZ2 vs Ceph 3x & 25GbE bottleneck", () => {
  const st = createStorageEngine();
  assert.equal(DRIVE_SPECS.wd_sn861.capacityTb, 16.0);
  assert.equal(DRIVE_SPECS.wd_hc590.capacityTb, 26.0);

  // Default RAIDZ2 on 10x 16TB WD SN861: survives any 2 drives pulled, faults on 3rd!
  let s = st.evaluateAll();
  assert.equal(s.nvme.health, "ONLINE");
  assert.equal(s.nvme.rawTb, 160);

  st.ejectDrive("nvme", 0);
  s = st.ejectDrive("nvme", 1);
  assert.equal(s.nvme.health, "DEGRADED");
  assert.equal(s.nvme.remainingFaultTolerance, 0);

  s = st.ejectDrive("nvme", 2);
  assert.equal(s.nvme.health, "FAULTED");
  assert.equal(s.nvme.maxWriteGBs, 0);

  // Switch to ZFS RAID10: pulling Bay 0 + Bay 2 (different pairs) -> DEGRADED; pulling Bay 0 + Bay 1 (same pair) -> FAULTED!
  st.repairAllDrives();
  st.setNvmeTopology("zfs_raid10");
  st.ejectDrive("nvme", 0);
  s = st.ejectDrive("nvme", 2);
  assert.equal(s.nvme.health, "DEGRADED");

  st.repairAllDrives();
  st.ejectDrive("nvme", 0);
  s = st.ejectDrive("nvme", 1);
  assert.equal(s.nvme.health, "FAULTED");

  // Re-insert drives -> RESILVERING -> step to completion -> ONLINE
  st.repairAllDrives();
  st.setNvmeTopology("zfs_raidz2");
  st.ejectDrive("nvme", 4);
  s = st.insertDrive("nvme", 4);
  assert.equal(s.nvme.health, "RESILVERING");
  s = st.step(10.0, 0.4, 22);
  assert.equal(s.nvme.health, "ONLINE");

  // Ceph 3x Replicated: 2x 25GbE bottlenecks 10x Gen5 NVMe; upgrading to 2x 100GbE unlocks ~4x write bandwidth!
  st.setNvmeTopology("ceph_3x");
  st.setFabric("2x25g");
  const ceph25 = st.evaluateAll();
  assert.equal(ceph25.nvme.bottleneckCode, "NET_25G_BOTTLENECK");
  assert.ok(ceph25.nvme.networkStrandedPct > 50);

  const ceph100 = st.setFabric("2x100g");
  assert.ok(ceph100.nvme.maxWriteGBs > ceph25.nvme.maxWriteGBs * 3.5);
});

test("Thermodynamics: Q = m*cp*dT & JL1 Open Chassis Cover Static-Pressure Collapse", () => {
  const th = createThermalPhysicsEngine({ ambientTempC: 22, cpuTempC: 45 });

  // Normal sealed 1U run at 65% CPU load
  let closedSnap;
  for (let i = 0; i < 20; i++) {
    closedSnap = th.step(1.0, { serverPowered: true, cpuLoad01: 0.65, explodePct: 0 });
  }
  assert.equal(closedSnap.chassisIntrusionAlarm, false);
  assert.ok(closedSnap.exhaustTempC > closedSnap.ambientTempC);
  assert.ok(closedSnap.fanRpm < FAN_MAX_RPM);

  // Remove SM_Top_Cover while running (explodePct = 80%) -> JL1 alarm, 23,500 RPM, duct collapse -> CPU heats up!
  let openSnap;
  for (let i = 0; i < 25; i++) {
    openSnap = th.step(1.0, { serverPowered: true, cpuLoad01: 0.65, explodePct: 80 });
  }
  assert.equal(openSnap.chassisIntrusionAlarm, true);
  assert.ok(openSnap.fanRpm >= 23400, `Expected emergency 23,500 RPM, got ${openSnap.fanRpm}`);
  assert.ok(openSnap.ductEfficiency < 0.4);
  assert.ok(openSnap.cpuTempC > closedSnap.cpuTempC + 10, `Expected higher CPU temp with open cover (${openSnap.cpuTempC} vs ${closedSnap.cpuTempC})`);
  assert.ok(openSnap.noiseDba > 83);

  // Enabling Maintenance Mode silences JL1 alarm and powers down fans to 0 RPM
  th.setMaintenanceMode(true);
  const maintSnap = th.step(1.0, { serverPowered: true, cpuLoad01: 0.65, explodePct: 80 });
  assert.equal(maintSnap.chassisIntrusionAlarm, false);
  assert.equal(maintSnap.fanRpm, 0);
});
