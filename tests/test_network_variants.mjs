import test from "node:test";
import assert from "node:assert/strict";

import {
  createNetworkVariantController,
  RECIRCULATION_DELTA_C_NO_BLANKING,
} from "../src/network-variants.js";
import { createPowerUpsEngine } from "../src/power-ups.js";
import { createThermalPhysicsEngine } from "../src/physics-engine.js";

test("Network variants switch U17 gear, cable variant layers, and 2N power/UPS runtime", () => {
  const net = createNetworkVariantController("mikrotik_only");
  const snapA = net.getSnapshot(14.0);
  assert.deepEqual(snapA.activeGearIds, ["ccr2216", "crs518"]);
  assert.equal(snapA.nodeVisibility.Rack_Blanking_U17, true);
  assert.equal(snapA.nodeVisibility.Cables_Var_MikroTik, true);
  assert.equal(snapA.nodeVisibility.Cables_Var_NGFW, false);
  assert.equal(snapA.powerLoads.ngfwDcW, 0);

  // Switch to Variant B: MikroTik + FortiGate 200G
  const snapB = net.setVariant("mikrotik_fortigate");
  assert.deepEqual(snapB.activeGearIds, ["ccr2216", "fg200g", "crs518"]);
  assert.equal(snapB.nodeVisibility.Rack_Blanking_U17, false);
  assert.equal(snapB.nodeVisibility.Cables_Var_MikroTik, false);
  assert.equal(snapB.nodeVisibility.Cables_Var_NGFW, true);
  assert.ok(snapB.powerLoads.ngfwDcW >= 145);

  // Switch to Variant C: MikroTik + Palo Alto PA-3410
  const snapC = net.setVariant("mikrotik_paloalto");
  assert.deepEqual(snapC.activeGearIds, ["ccr2216", "pa3410", "crs518"]);
  assert.ok(snapC.powerLoads.ngfwDcW >= 133 && snapC.powerLoads.ngfwDcW < snapB.powerLoads.ngfwDcW);

  // Verify adding NGFW increases rack AC draw and reduces 2U UPS Peukert runtime
  const pwrA = createPowerUpsEngine();
  const pwrB = createPowerUpsEngine();
  const resA = pwrA.step(1.0, {
    pve1DcW: 300,
    torDcW: snapA.powerLoads.switchDcW,
    routerDcW: snapA.powerLoads.routerDcW,
    ngfwDcW: snapA.powerLoads.ngfwDcW,
    oobDcW: snapA.powerLoads.oobDcW,
  });
  const resB = pwrB.step(1.0, {
    pve1DcW: 300,
    torDcW: snapB.powerLoads.switchDcW,
    routerDcW: snapB.powerLoads.routerDcW,
    ngfwDcW: snapB.powerLoads.ngfwDcW,
    oobDcW: snapB.powerLoads.oobDcW,
  });
  assert.ok(resB.rack.equipmentAcW > resA.rack.equipmentAcW + 130);
  assert.ok(resB.ups.runtimeSec < resA.ups.runtimeSec);
});

test("Granular cable & blanking panel hiding + +2.8C recirculation physics", () => {
  const net = createNetworkVariantController("mikrotik_paloalto");
  net.setLayerVisible("patchcordsFront", false);
  let snap = net.getSnapshot();
  assert.equal(snap.nodeVisibility.Cables_Patchcords_Front, false);
  assert.equal(snap.nodeVisibility.Cables_Var_NGFW, false);
  assert.equal(snap.nodeVisibility.Cables_Power_2N_PE, true);

  net.setLayerVisible("blankingPanels", false);
  snap = net.getSnapshot();
  assert.equal(snap.nodeVisibility.Rack_Blanking_Panels, false);
  assert.equal(snap.powerLoads.recirculationDeltaC, RECIRCULATION_DELTA_C_NO_BLANKING);

  const thSealed = createThermalPhysicsEngine({ ambientTempC: 22, cpuTempC: 45 });
  const thOpen = createThermalPhysicsEngine({ ambientTempC: 22, cpuTempC: 45 });
  let sSealed, sOpen;
  for (let i = 0; i < 20; i++) {
    sSealed = thSealed.step(1.0, { serverPowered: true, cpuLoad01: 0.5, blankingPanelsInstalled: true });
    sOpen = thOpen.step(1.0, { serverPowered: true, cpuLoad01: 0.5, blankingPanelsInstalled: false });
  }
  assert.equal(sOpen.recirculationDeltaC, 2.8);
  assert.ok(sOpen.effectiveAmbientC > sSealed.effectiveAmbientC + 2.5);
  assert.ok(sOpen.cpuTempC > sSealed.cpuTempC);
  assert.ok(sOpen.fanRpm > sSealed.fanRpm);
  assert.ok(sOpen.exhaustTempC > sSealed.exhaustTempC + 1.0);
});
