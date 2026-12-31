// Proxmox VE 8.3 Virtualization Layer, Telemetry, PSU 1+1 Failover,
// Live Migration (pve1 <-> pve2) + 3 Cluster Scenarios: HA Failover, Ceph 3x Replication, ZFS Mirror Boot

import * as THREE from "three";
import { SYSTEM_META, PROXMOX_VMS } from "../hardware_data.js";
import { getLang, t } from "./i18n.js";
import { SLIDE_OUT_PCT } from "./model.js";

function easeOutCubic(tVal) {
  return 1 - Math.pow(1 - tVal, 3);
}

const ACTIVITY_PARTS = [
  { id: "SM_NVMe_Caddies_10x", color: 0x38bdf8, freq: 5.2 },
  { id: "SM_PCIe_AIOM_Networking", color: 0x38bdf8, freq: 6.4 },
  { id: "SM_CPU_EPYC_SP5", color: 0xf97316, freq: 3.1 },
  { id: "SM_DDR5_DIMMs_12x", color: 0xa78bfa, freq: 3.8 },
];

export function createProxmoxController({
  renderer,
  scene,
  pveOrangeLight,
  model,
  dom,
  callbacks,
}) {
  const proxmoxGroup = new THREE.Group();
  proxmoxGroup.name = "ProxmoxVE_Virtualization_Layer";
  if (scene) scene.add(proxmoxGroup);

  const pveState = {
    visible: false,
    psuFailover: false,
    vms: PROXMOX_VMS.map((v) => ({
      ...v,
      running: v.defaultOn,
      host: v.initialHost,
    })),
    migration: {
      active: false,
      progress: 0,
      fromHost: "pve1",
      toHost: "pve2",
      startTime: 0,
      durationMs: 3600,
    },
    ha: {
      active: false, // true = pve1 failed, VMs evacuated to pve2 & pve3
      evacuating: false,
      startTime: 0,
      durationMs: 2600,
    },
    ceph: {
      active: false,
      startTime: 0,
      durationMs: 5200,
    },
    zfs: {
      status: "online", // "online" | "degraded" | "resilvering"
      active: false,
      startTime: 0,
      durationMs: 6000,
    },
    telemetry: {
      totalWatts: 261,
      iopsK: 114,
      netGbps: 9.6,
      loadRatio: 0.2,
      cpuTemp: 47,
    },
  };

  const visuals = {
    slabGroup: null,
    vmScreens: new Map(),
    beams: [],
    psuAlertMarker: null,
    migrationGroup: null,
    migrationArcMesh: null,
    migrationPulses: [],
    migrationCurve: null,
    arrivalBarMesh: null,
    // Extra 3D FX for HA Failover, Ceph 3x Replication, and ZFS Mirror Boot
    haGroup: null,
    haArcs: [],
    haPulses: [],
    haAlertBar: null,
    cephGroup: null,
    cephArcs: [],
    cephPulses: [],
    zfsGroup: null,
    zfsRing: null,
    zfsBeam: null,
    zfsPulse: null,
  };

  let activityGlowWasActive = false;

  function makePlaqueTexture(title, subtitle, borderColor, badgeBg) {
    const c = document.createElement("canvas");
    c.width = 1024;
    c.height = 176;
    const ctx = c.getContext("2d");

    ctx.fillStyle = "#0b1220";
    ctx.fillRect(0, 0, c.width, c.height);

    ctx.strokeStyle = borderColor;
    ctx.lineWidth = 10;
    ctx.strokeRect(8, 8, c.width - 16, c.height - 16);

    ctx.fillStyle = badgeBg;
    ctx.fillRect(28, 30, 22, c.height - 60);

    const textMaxW = c.width - 108;
    ctx.fillStyle = "#ffffff";
    ctx.font = "700 48px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
    ctx.fillText(title, 70, 82, textMaxW);

    ctx.fillStyle = borderColor;
    ctx.font = "600 22px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
    ctx.fillText(subtitle, 72, 130, textMaxW);

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer ? Math.min(8, renderer.capabilities.getMaxAnisotropy()) : 4;
    return tex;
  }

  function drawVmScreenCanvas(ctx, canvasEl, vm) {
    const w = canvasEl.width;
    const h = canvasEl.height;

    ctx.fillStyle = "#0a101b";
    ctx.fillRect(0, 0, w, h);

    ctx.fillStyle = vm.headerBg;
    ctx.fillRect(0, 0, w, 54);

    ctx.fillStyle = "#ffffff";
    ctx.font = "700 25px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
    ctx.fillText(vm.name, 18, 35);

    const hostTxt = `HOST: ${vm.host.toUpperCase()}`;
    const pillW = 148;
    const isPeer = vm.host !== "pve1";
    ctx.fillStyle = vm.host === "pve3" ? "#7c3aed" : isPeer ? "#0284c7" : "#0f172a";
    ctx.fillRect(w - pillW - 14, 10, pillW, 34);
    ctx.strokeStyle = isPeer ? "#7dd3fc" : "#fb923c";
    ctx.lineWidth = 2;
    ctx.strokeRect(w - pillW - 14, 10, pillW, 34);
    ctx.fillStyle = "#ffffff";
    ctx.font = "700 17px ui-monospace, Menlo, monospace";
    ctx.fillText(hostTxt, w - pillW - 2, 33);

    ctx.fillStyle = "#060b13";
    ctx.fillRect(14, 68, w - 28, h - 84);
    ctx.strokeStyle = "rgba(148,163,184,0.28)";
    ctx.lineWidth = 2;
    ctx.strokeRect(14, 68, w - 28, h - 84);

    ctx.font = "600 20px ui-monospace, SFMono-Regular, Menlo, monospace";
    vm.screenLines.forEach((line, idx) => {
      ctx.fillStyle = line.color;
      ctx.fillText(line.text, 28, 106 + idx * 42);
    });

    ctx.fillStyle = vm.accent;
    ctx.fillRect(0, h - 6, w, 6);
  }

  function refreshVmScreenTexture(vm) {
    const entry = visuals.vmScreens.get(vm.id);
    if (!entry) return;
    drawVmScreenCanvas(entry.ctx, entry.canvas, vm);
    entry.tex.needsUpdate = true;
  }

  function build3DLayer() {
    if (!scene) return;

    // 1. Translucent Bevelled Hypervisor Slab
    const slabGroup = new THREE.Group();
    const slabGeo = new THREE.BoxGeometry(0.45, 0.018, 0.34);
    const slabMat = new THREE.MeshPhysicalMaterial({
      color: 0x0d1626,
      emissive: 0xe57000,
      emissiveIntensity: 0.14,
      metalness: 0.45,
      roughness: 0.22,
      transparent: true,
      opacity: 0.86,
    });
    slabGroup.add(new THREE.Mesh(slabGeo, slabMat));

    const edgesMat = new THREE.LineBasicMaterial({ color: 0xf97316, transparent: true, opacity: 0.95 });
    slabGroup.add(new THREE.LineSegments(new THREE.EdgesGeometry(slabGeo), edgesMat));

    const plaqueTex = makePlaqueTexture(
      "PROXMOX VE 8.3  •  KVM + LXC",
      "ONE SHARED HARDWARE POOL • EPYC SP5 + 12× DDR5 + 10× NVMe Gen5",
      "#f97316",
      "#e57000"
    );
    const plaqueMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(0.43, 0.072),
      new THREE.MeshBasicMaterial({ map: plaqueTex, transparent: true })
    );
    plaqueMesh.position.set(0, 0.011, 0.115);
    plaqueMesh.rotation.x = -Math.PI * 0.42;
    slabGroup.add(plaqueMesh);

    const topPlaque = new THREE.Mesh(
      new THREE.PlaneGeometry(0.42, 0.16),
      new THREE.MeshBasicMaterial({ map: plaqueTex, transparent: true, opacity: 0.92 })
    );
    topPlaque.position.set(0, 0.0105, -0.04);
    topPlaque.rotation.x = -Math.PI / 2;
    slabGroup.add(topPlaque);

    proxmoxGroup.add(slabGroup);
    visuals.slabGroup = slabGroup;
    visuals.slabMat = slabMat;
    visuals.slabEdgesMat = edgesMat;
    visuals.plaqueMeshes = [plaqueMesh, topPlaque];
    visuals.plaqueTex = plaqueTex;

    // 2. 4 Holographic VM/LXC Monitor Panels
    const screenLayout = [
      { id: "vm101", x: -0.255, y: 0.165, z: 0.06, rotY: 0.24 },
      { id: "vm102", x: -0.088, y: 0.195, z: -0.02, rotY: 0.08 },
      { id: "ct103", x: 0.088, y: 0.195, z: -0.02, rotY: -0.08 },
      { id: "vm104", x: 0.255, y: 0.165, z: 0.06, rotY: -0.24 },
    ];

    screenLayout.forEach((slot) => {
      const vm = pveState.vms.find((v) => v.id === slot.id);
      if (!vm) return;

      const vmGroup = new THREE.Group();
      vmGroup.userData.vmId = vm.id;

      const bezelGeo = new THREE.BoxGeometry(0.162, 0.106, 0.008);
      const bezelMat = new THREE.MeshStandardMaterial({
        color: 0x101827,
        metalness: 0.72,
        roughness: 0.28,
      });
      const bezel = new THREE.Mesh(bezelGeo, bezelMat);
      bezel.userData.vmId = vm.id;
      vmGroup.add(bezel);

      const borderMat = new THREE.LineBasicMaterial({ color: new THREE.Color(vm.accent) });
      vmGroup.add(new THREE.LineSegments(new THREE.EdgesGeometry(bezelGeo), borderMat));

      const c = document.createElement("canvas");
      c.width = 640;
      c.height = 400;
      const ctx = c.getContext("2d");
      drawVmScreenCanvas(ctx, c, vm);

      const tex = new THREE.CanvasTexture(c);
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = renderer ? Math.min(8, renderer.capabilities.getMaxAnisotropy()) : 4;

      const screenMat = new THREE.MeshBasicMaterial({ map: tex, side: THREE.DoubleSide });
      const screenPlane = new THREE.Mesh(new THREE.PlaneGeometry(0.152, 0.096), screenMat);
      screenPlane.position.z = 0.0046;
      screenPlane.userData.vmId = vm.id;
      vmGroup.add(screenPlane);

      const backGlow = new THREE.Mesh(
        new THREE.PlaneGeometry(0.152, 0.096),
        new THREE.MeshBasicMaterial({
          color: new THREE.Color(vm.accent),
          transparent: true,
          opacity: 0.16,
        })
      );
      backGlow.position.z = -0.0046;
      backGlow.rotation.y = Math.PI;
      vmGroup.add(backGlow);

      vmGroup.rotation.y = slot.rotY;
      proxmoxGroup.add(vmGroup);

      visuals.vmScreens.set(vm.id, {
        group: vmGroup,
        screenMat,
        borderMat,
        canvas: c,
        ctx,
        tex,
        slotOffset: new THREE.Vector3(slot.x, slot.y, slot.z),
        slotRotY: slot.rotY,
      });

      vm.targetParts.forEach((partId, pIdx) => {
        const beamMat = new THREE.LineBasicMaterial({
          color: partId === "SM_PCIe_AIOM_Networking" ? 0x38bdf8 : 0xe57000,
          transparent: true,
          opacity: 0.78,
        });
        const lineGeo = new THREE.BufferGeometry().setFromPoints([
          new THREE.Vector3(),
          new THREE.Vector3(),
          new THREE.Vector3(),
        ]);
        const line = new THREE.Line(lineGeo, beamMat);
        proxmoxGroup.add(line);

        const pulseGeo = new THREE.SphereGeometry(0.0075, 10, 10);
        const pulseMat = new THREE.MeshBasicMaterial({
          color: partId === "SM_PCIe_AIOM_Networking" ? 0x7dd3fc : 0xff922b,
        });
        const pulseMesh = new THREE.Mesh(pulseGeo, pulseMat);
        proxmoxGroup.add(pulseMesh);

        visuals.beams.push({
          vmId: vm.id,
          targetPartId: partId,
          line,
          mat: beamMat,
          pulseMesh,
          phase: (pIdx * 0.27 + vm.vmid * 0.13) % 1,
        });
      });
    });

    // 3. PSU 1 Failover 3D Warning Beacon
    const psuAlertMarker = new THREE.Mesh(
      new THREE.SphereGeometry(0.018, 16, 16),
      new THREE.MeshBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.85 })
    );
    psuAlertMarker.visible = false;
    scene.add(psuAlertMarker);
    visuals.psuAlertMarker = psuAlertMarker;

    // 4. Live Migration FX Group
    const migGroup = new THREE.Group();
    migGroup.visible = false;
    const pulseMat = new THREE.MeshBasicMaterial({ color: 0xff8c1a });
    const pulseGeo = new THREE.SphereGeometry(0.015, 12, 12);
    for (let i = 0; i < 8; i++) {
      const pm = new THREE.Mesh(pulseGeo, pulseMat);
      migGroup.add(pm);
      visuals.migrationPulses.push(pm);
    }
    const arrivalBarMesh = new THREE.Mesh(
      new THREE.BoxGeometry(0.45, 0.046, 0.012),
      new THREE.MeshBasicMaterial({ color: 0x34d399, transparent: true, opacity: 0.0 })
    );
    migGroup.add(arrivalBarMesh);
    visuals.arrivalBarMesh = arrivalBarMesh;
    scene.add(migGroup);
    visuals.migrationGroup = migGroup;

    // 5. HA Failover FX Group (red alert bar on pve1 + dual amber/red evacuation arcs to pve2 & pve3)
    const haGroup = new THREE.Group();
    haGroup.visible = false;
    const haAlertBar = new THREE.Mesh(
      new THREE.BoxGeometry(0.46, 0.048, 0.014),
      new THREE.MeshBasicMaterial({ color: 0xef4444, transparent: true, opacity: 0.72 })
    );
    haGroup.add(haAlertBar);
    visuals.haAlertBar = haAlertBar;
    scene.add(haGroup);
    visuals.haGroup = haGroup;

    // 6. Ceph 3x Replication FX Group (twin cyan/amber 25GbE replication streams pve1 -> ToR -> pve2 & pve3)
    const cephGroup = new THREE.Group();
    cephGroup.visible = false;
    scene.add(cephGroup);
    visuals.cephGroup = cephGroup;

    // 7. ZFS Mirror Boot FX Group (glowing emerald/amber sync ring + beam on SM_M2_Boot_SSDs_2x)
    const zfsGroup = new THREE.Group();
    zfsGroup.visible = false;
    const zfsRing = new THREE.Mesh(
      new THREE.RingGeometry(0.032, 0.046, 28),
      new THREE.MeshBasicMaterial({ color: 0x34d399, side: THREE.DoubleSide, transparent: true, opacity: 0.85 })
    );
    zfsRing.rotation.x = -Math.PI / 2;
    zfsGroup.add(zfsRing);

    const zfsBeamGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-0.04, 0, -0.07),
      new THREE.Vector3(0.04, 0, 0.07),
    ]);
    const zfsBeam = new THREE.Line(
      zfsBeamGeo,
      new THREE.LineBasicMaterial({ color: 0x34d399, transparent: true, opacity: 0.92 })
    );
    zfsGroup.add(zfsBeam);

    const zfsPulse = new THREE.Mesh(
      new THREE.SphereGeometry(0.012, 12, 12),
      new THREE.MeshBasicMaterial({ color: 0x6ee7b7 })
    );
    zfsGroup.add(zfsPulse);

    scene.add(zfsGroup);
    visuals.zfsGroup = zfsGroup;
    visuals.zfsRing = zfsRing;
    visuals.zfsBeam = zfsBeam;
    visuals.zfsPulse = zfsPulse;

    proxmoxGroup.visible = false;
  }

  function buildPeerCurve(targetAnchor, xSideOffset = 0.31) {
    const useSlid = callbacks.getTargetExplodeNorm() >= 0.25 && !model.runtimeBounds.pve1Slid.isEmpty();
    const pve1Box = useSlid ? model.runtimeBounds.pve1Slid : model.getPve1LiveBox();
    const torBox = model.runtimeBounds.tor;

    const pve1Center = new THREE.Vector3();
    pve1Box.getCenter(pve1Center);
    const torCenter = new THREE.Vector3();
    torBox.getCenter(torCenter);

    const pve1Port = new THREE.Vector3(
      pve1Box.min.x + 0.08,
      pve1Center.y,
      Math.min(pve1Box.max.z + 0.01, pve1Center.z + 0.22)
    );
    const torFrontZ = (torBox.isEmpty() ? 0.38 : torBox.max.z) + 0.025;
    const torY = torBox.isEmpty() ? 0.788 : torCenter.y;

    return new THREE.CatmullRomCurve3([
      pve1Port,
      new THREE.Vector3(-xSideOffset, pve1Port.y + 0.07, Math.max(pve1Port.z + 0.05, torFrontZ + 0.06)),
      new THREE.Vector3(-xSideOffset - 0.01, (pve1Port.y + torY) * 0.5 + 0.04, torFrontZ + 0.06),
      new THREE.Vector3(-0.18, torY, torFrontZ + 0.015),
      new THREE.Vector3(0.0, torY + 0.015, torFrontZ + 0.02),
      new THREE.Vector3(0.18, torY, torFrontZ + 0.015),
      new THREE.Vector3(xSideOffset, (torY + targetAnchor.y) * 0.5, torFrontZ + 0.06),
      new THREE.Vector3(0.24, targetAnchor.y, targetAnchor.z + 0.03),
      new THREE.Vector3(0.12, targetAnchor.y, targetAnchor.z + 0.015),
    ]);
  }

  function rebuildMigrationCurve(fromHost, toHost) {
    if (!visuals.migrationGroup) return;
    if (visuals.migrationArcMesh) {
      visuals.migrationGroup.remove(visuals.migrationArcMesh);
      visuals.migrationArcMesh.geometry.dispose();
      visuals.migrationArcMesh.material.dispose();
      visuals.migrationArcMesh = null;
    }

    const baseCurve = buildPeerCurve(model.runtimeBounds.pve2Anchor, 0.31);
    const pts = baseCurve.getPoints(16);
    const curve = new THREE.CatmullRomCurve3(fromHost === "pve1" ? pts : [...pts].reverse());
    visuals.migrationCurve = curve;

    const tubeMesh = new THREE.Mesh(
      new THREE.TubeGeometry(curve, 64, 0.0065, 10, false),
      new THREE.MeshBasicMaterial({ color: 0xf97316, transparent: true, opacity: 0.78 })
    );
    visuals.migrationGroup.add(tubeMesh);
    visuals.migrationArcMesh = tubeMesh;

    if (visuals.arrivalBarMesh) {
      const pve2Pos = model.runtimeBounds.pve2Anchor;
      const pve1Box = model.getPve1LiveBox();
      const pve1Center = new THREE.Vector3();
      pve1Box.getCenter(pve1Center);
      if (toHost === "pve2") {
        visuals.arrivalBarMesh.position.set(0, pve2Pos.y, pve2Pos.z + 0.012);
      } else {
        visuals.arrivalBarMesh.position.set(pve1Center.x, pve1Center.y, pve1Box.max.z + 0.012);
      }
    }
  }

  function rebuildDualPeerFX(group, arcsArr, pulsesArr, colors) {
    arcsArr.forEach((m) => {
      group.remove(m);
      m.geometry.dispose();
      m.material.dispose();
    });
    arcsArr.length = 0;
    pulsesArr.forEach((p) => {
      group.remove(p.mesh);
      p.mesh.geometry.dispose();
      p.mesh.material.dispose();
    });
    pulsesArr.length = 0;

    const curves = [
      buildPeerCurve(model.runtimeBounds.pve2Anchor, 0.30),
      buildPeerCurve(model.runtimeBounds.pve3Anchor, 0.35),
    ];

    curves.forEach((curve, idx) => {
      const col = colors[idx % colors.length];
      const tube = new THREE.Mesh(
        new THREE.TubeGeometry(curve, 56, 0.0055, 8, false),
        new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.76 })
      );
      group.add(tube);
      arcsArr.push(tube);

      const pGeo = new THREE.SphereGeometry(0.013, 10, 10);
      const pMat = new THREE.MeshBasicMaterial({ color: col });
      for (let k = 0; k < 5; k++) {
        const mesh = new THREE.Mesh(pGeo, pMat);
        group.add(mesh);
        pulsesArr.push({ mesh, curve, offset: k / 5 });
      }
    });
  }

  // ==================== UI RENDER & TELEMETRY ====================
  function renderUI() {
    const lang = getLang();
    if (dom.vmListEl) {
      dom.vmListEl.innerHTML = "";
      pveState.vms.forEach((vm) => {
        const card = document.createElement("div");
        const isPeer = vm.host !== "pve1";
        card.className = `vm-card${vm.running ? " running" : ""}${isPeer ? " migrated-pve2" : ""}`;
        card.dataset.vmId = vm.id;
        const svc = lang === "en" && vm.services_en ? vm.services_en : vm.services;

        card.innerHTML = `
          <div class="vm-top">
            <div class="vm-identity">
              <span class="vm-status-dot" aria-hidden="true"></span>
              <div class="vm-title-wrap">
                <span class="vm-name">${vm.name}</span>
                <span class="vm-os">
                  ${vm.os}
                  <span class="vm-host-pill${isPeer ? " on-pve2" : ""}">${vm.host}</span>
                </span>
              </div>
            </div>
            <button class="btn-vm-power${vm.running ? " on" : ""}" type="button" aria-pressed="${vm.running}">
              ${vm.running ? "ON" : "OFF"}
            </button>
          </div>
          <div class="vm-meta-row">
            <span class="vm-chip">${vm.vcpu} vCPU</span>
            <span class="vm-chip">${vm.ramGb} GB DDR5</span>
            <span class="vm-chip">${vm.storage}</span>
            <span class="vm-chip">${vm.netGbps.toFixed(1)} Gbps</span>
          </div>
          <div class="vm-services">${t("vmServicesPrefix")} ${svc}</div>
        `;

        card.querySelector(".btn-vm-power").addEventListener("click", () => toggleVm(vm.id));
        dom.vmListEl.appendChild(card);
      });
    }

    updateTelemetry();
    syncScenarioButtons();
  }

  function syncScenarioButtons() {
    if (dom.btnHaFailover) {
      dom.btnHaFailover.classList.toggle("active", pveState.ha.active);
      dom.btnHaFailover.textContent = pveState.ha.active ? t("btnHaRecover") : t("btnHaFailover");
    }
    if (dom.btnCephRep) {
      dom.btnCephRep.classList.toggle("active", pveState.ceph.active);
      dom.btnCephRep.textContent = t("btnCephRep");
    }
    if (dom.btnZfsMirror) {
      dom.btnZfsMirror.classList.toggle("active", pveState.zfs.active);
      dom.btnZfsMirror.textContent = t("btnZfsMirror");
    }
    if (dom.quorumPill) {
      dom.quorumPill.textContent = pveState.ha.active ? t("quorumDegraded") : t("quorumOk");
      dom.quorumPill.classList.toggle("degraded", pveState.ha.active);
    }
  }

  function updateTelemetry() {
    const cap = SYSTEM_META.hostCapacity;
    const lang = getLang();
    const activeOnPve1 = pveState.vms.filter((v) => v.running && v.host === "pve1");
    const totalRunning = pveState.vms.filter((v) => v.running).length;

    const usedVcpu = pveState.ha.active ? 0 : activeOnPve1.reduce((acc, v) => acc + v.vcpu, 0);
    const usedRam = pveState.ha.active ? 0 : activeOnPve1.reduce((acc, v) => acc + v.ramGb, 0);
    const cephIopsBoost = pveState.ceph.active ? 240 : 0;
    const cephNetBoost = pveState.ceph.active ? 14.2 : 0;
    const usedIops = (pveState.ha.active ? 0 : activeOnPve1.reduce((acc, v) => acc + v.iopsK, 0)) + cephIopsBoost;
    const usedNet = (pveState.ha.active ? 0 : activeOnPve1.reduce((acc, v) => acc + v.netGbps, 0)) + cephNetBoost;
    const vmWatts = pveState.ha.active ? 0 : activeOnPve1.reduce((acc, v) => acc + v.watts, 0);

    const totalWatts = pveState.ha.active ? 22 : cap.idleWatts + vmWatts + (pveState.ceph.active ? 35 : 0);
    const loadRatio = Math.min(1, usedVcpu / cap.totalVcpu);
    const fanRpm = pveState.ha.active
      ? 0
      : Math.round(cap.baseFanRpm + loadRatio * 7400 + (pveState.psuFailover ? 1400 : 0) + (pveState.ceph.active ? 900 : 0));
    const cpuTemp = pveState.ha.active
      ? 28
      : Math.round(cap.baseTempC + loadRatio * 34 + (pveState.psuFailover ? 3 : 0) + (pveState.ceph.active ? 4 : 0));

    pveState.telemetry = {
      usedVcpu,
      usedRamGb: usedRam,
      totalWatts,
      iopsK: usedIops,
      netGbps: usedNet,
      loadRatio,
      cpuTemp,
      fanRpm,
    };

    if (dom.telVcpuVal) dom.telVcpuVal.textContent = `${usedVcpu} / ${cap.totalVcpu} vCPU`;
    if (dom.telVcpuBar) dom.telVcpuBar.style.width = `${Math.round((usedVcpu / cap.totalVcpu) * 100)}%`;
    if (dom.telRamVal) dom.telRamVal.textContent = `${usedRam} / ${cap.totalRamGb} GB`;
    if (dom.telRamBar) dom.telRamBar.style.width = `${Math.round((usedRam / cap.totalRamGb) * 100)}%`;

    if (dom.telIopsVal) dom.telIopsVal.textContent = `${usedIops}k IOPS`;
    if (dom.telNetVal) {
      const formattedNet = lang === "cs" ? usedNet.toFixed(1).replace(".", ",") : usedNet.toFixed(1);
      dom.telNetVal.textContent = `${formattedNet} Gbps`;
    }
    if (dom.telFanVal) dom.telFanVal.textContent = `${fanRpm.toLocaleString(lang === "cs" ? "cs-CZ" : "en-US")} RPM`;
    if (dom.telTempVal) dom.telTempVal.textContent = `${cpuTemp} °C`;

    if (dom.telPsuTotal) dom.telPsuTotal.textContent = `${totalWatts} W`;
    if (dom.tabVmCount) dom.tabVmCount.textContent = `${totalRunning}/${pveState.vms.length}`;
    if (dom.btnAllVms) {
      dom.btnAllVms.textContent = totalRunning === pveState.vms.length ? t("btnAllVmsOff") : t("btnAllVmsOn");
    }

    if (dom.psuCardEl) {
      if (pveState.psuFailover) {
        dom.psuCardEl.classList.add("failover-active");
        dom.psu1Box.classList.add("fault");
        dom.psu2Box.classList.add("boost");
        dom.psu1Dot.className = "psu-dot fault";
        dom.psu2Dot.className = "psu-dot warn";
        dom.telPsu1Val.textContent = "0 W (FAULT)";
        dom.telPsu2Val.textContent = `${totalWatts} W (100%)`;
        dom.psuFailoverNote.textContent = t("psuFaultNote");
      } else {
        dom.psuCardEl.classList.remove("failover-active");
        dom.psu1Box.classList.remove("fault");
        dom.psu2Box.classList.remove("boost");
        dom.psu1Dot.className = "psu-dot ok";
        dom.psu2Dot.className = "psu-dot ok";
        dom.telPsu1Val.textContent = `${Math.ceil(totalWatts / 2)} W`;
        dom.telPsu2Val.textContent = `${Math.floor(totalWatts / 2)} W`;
        dom.psuFailoverNote.textContent = t("psuNormalNote");
      }
    }

    const vm101 = pveState.vms.find((v) => v.id === "vm101");
    if (vm101 && !pveState.migration.active && dom.btnLiveMigrationText && dom.migrationStatusEl) {
      if (vm101.host === "pve1") {
        dom.btnLiveMigrationText.textContent = t("btnMigToPve2");
        dom.migrationStatusEl.innerHTML = t("migDescToPve2");
      } else {
        dom.btnLiveMigrationText.textContent = t("btnMigToPve1");
        dom.migrationStatusEl.innerHTML = t("migDescToPve1");
      }
    }

    if (callbacks.onTelemetryUpdated) callbacks.onTelemetryUpdated();
  }

  // ==================== ACTIONS ====================
  function toggleVm(vmId, forceState = null) {
    const vm = pveState.vms.find((v) => v.id === vmId);
    if (!vm) return null;
    vm.running = forceState !== null ? Boolean(forceState) : !vm.running;
    if (vm.running) {
      pveState.visible = true;
      if (callbacks.getTargetExplodeNorm() < 0.25) callbacks.setTargetExplode(SLIDE_OUT_PCT);
    }
    refreshVmScreenTexture(vm);
    renderUI();
    callbacks.requestRender();
    return vm;
  }

  function toggleAllVms() {
    const allOn = pveState.vms.every((v) => v.running);
    pveState.vms.forEach((v) => {
      v.running = !allOn;
      refreshVmScreenTexture(v);
    });
    if (!allOn) {
      pveState.visible = true;
      if (callbacks.getTargetExplodeNorm() < 0.25) callbacks.setTargetExplode(SLIDE_OUT_PCT);
    }
    renderUI();
    callbacks.requestRender();
  }

  function setPsuFailover(val, fromPowerEngine = false) {
    pveState.psuFailover = Boolean(val);
    if (dom.psuFailoverToggle) dom.psuFailoverToggle.checked = pveState.psuFailover;
    if (!fromPowerEngine && callbacks.onPsuFailoverChanged) {
      callbacks.onPsuFailoverChanged(pveState.psuFailover);
    }
    updateTelemetry();
    callbacks.requestRender();
    return pveState.psuFailover;
  }

  function applyLivePhysicsTelemetry(physicsSnap, powerSnap) {
    if (!physicsSnap || !powerSnap) return;
    const lang = getLang();
    const p1 = powerSnap.devices?.pve1;
    const acTotal = p1 ? Math.round(p1.acTotalW) : pveState.telemetry.totalWatts;
    const psu1Ac = p1 ? Math.round(p1.psu1.acW) : 0;
    const psu2Ac = p1 ? Math.round(p1.psu2.acW) : 0;

    pveState.telemetry.totalWatts = acTotal;
    pveState.telemetry.cpuTemp = Math.round(physicsSnap.cpuTempC);
    pveState.telemetry.fanRpm = Math.round(physicsSnap.fanRpm);

    if (dom.telFanVal) {
      dom.telFanVal.textContent = `${Math.round(physicsSnap.fanRpm).toLocaleString(lang === "cs" ? "cs-CZ" : "en-US")} RPM`;
    }
    if (dom.telTempVal) {
      dom.telTempVal.textContent = `${Math.round(physicsSnap.cpuTempC)} °C`;
    }
    if (dom.telPsuTotal) {
      dom.telPsuTotal.textContent = `${acTotal} W`;
    }
    if (dom.psuCardEl && p1) {
      const p1Dead = !p1.psu1.alive;
      const p2Dead = !p1.psu2.alive;
      const anyFail = p1Dead || p2Dead || pveState.psuFailover;
      dom.psuCardEl.classList.toggle("failover-active", anyFail);
      dom.psu1Box.classList.toggle("fault", p1Dead);
      dom.psu1Box.classList.toggle("boost", !p1Dead && p2Dead);
      dom.psu2Box.classList.toggle("fault", p2Dead);
      dom.psu2Box.classList.toggle("boost", p1Dead && !p2Dead);
      dom.psu1Dot.className = `psu-dot ${p1Dead ? "fault" : p2Dead ? "warn" : "ok"}`;
      dom.psu2Dot.className = `psu-dot ${p2Dead ? "fault" : p1Dead ? "warn" : "ok"}`;
      dom.telPsu1Val.textContent = p1Dead ? "0 W (FAULT)" : `${psu1Ac} W${p2Dead ? " (100%)" : ""}`;
      dom.telPsu2Val.textContent = p2Dead ? "0 W (FAULT)" : `${psu2Ac} W${p1Dead ? " (100%)" : ""}`;
    }
  }

  function gracefulShutdownAllVms() {
    let anyChanged = false;
    pveState.vms.forEach((v) => {
      if (v.running) {
        v.running = false;
        refreshVmScreenTexture(v);
        anyChanged = true;
      }
    });
    if (anyChanged) {
      renderUI();
      callbacks.requestRender();
    }
    return anyChanged;
  }

  function triggerLiveMigration() {
    if (pveState.migration.active) return false;
    const vm101 = pveState.vms.find((v) => v.id === "vm101");
    if (!vm101) return false;

    if (pveState.ha.active) {
      // Recover HA first if active so migration has healthy pve1
      triggerHA();
    }

    if (!vm101.running) {
      vm101.running = true;
      refreshVmScreenTexture(vm101);
    }
    pveState.visible = true;
    if (callbacks.getTargetExplodeNorm() < 0.25) callbacks.setTargetExplode(SLIDE_OUT_PCT);

    const fromHost = vm101.host;
    const toHost = fromHost === "pve1" ? "pve2" : "pve1";

    pveState.migration.active = true;
    pveState.migration.progress = 0;
    pveState.migration.fromHost = fromHost;
    pveState.migration.toHost = toHost;
    pveState.migration.startTime = performance.now();

    if (dom.btnLiveMigration) dom.btnLiveMigration.disabled = true;
    if (dom.btnLiveMigrationText) {
      dom.btnLiveMigrationText.textContent = t("migRunningBtn", { from: fromHost, to: toHost });
    }
    if (dom.migrationProgressWrap) dom.migrationProgressWrap.classList.remove("hidden");
    if (dom.migrationProgressBar) dom.migrationProgressBar.style.width = "0%";

    callbacks.closeMobileSheetIfNarrow();
    callbacks.setCameraPreset("proxmox");
    rebuildMigrationCurve(fromHost, toHost);
    callbacks.onTelemetryUpdated();
    callbacks.requestRender();
    return true;
  }

  function finishLiveMigration() {
    const vm101 = pveState.vms.find((v) => v.id === "vm101");
    if (vm101) {
      vm101.host = pveState.migration.toHost;
      refreshVmScreenTexture(vm101);
    }

    pveState.migration.active = false;
    pveState.migration.progress = 1;
    if (dom.btnLiveMigration) dom.btnLiveMigration.disabled = false;
    if (dom.migrationProgressLabel) {
      dom.migrationProgressLabel.textContent = t("migDone", { to: pveState.migration.toHost });
    }
    setTimeout(() => {
      if (!pveState.migration.active && dom.migrationProgressWrap) {
        dom.migrationProgressWrap.classList.add("hidden");
      }
    }, 2400);

    renderUI();
    callbacks.requestRender();
  }

  // Scenario 1: HA Failover (pve1 fault -> automatic evacuation to pve2 & pve3, toggle again to recover)
  function triggerHA() {
    if (!pveState.ha.active) {
      pveState.ha.active = true;
      pveState.ha.evacuating = true;
      pveState.ha.startTime = performance.now();
      pveState.visible = true;
      if (callbacks.getTargetExplodeNorm() < 0.25) callbacks.setTargetExplode(SLIDE_OUT_PCT);

      // Ensure at least vm101 & ct103 are running to demonstrate dual-peer evacuation
      pveState.vms.forEach((vm) => {
        if (vm.id === "vm101" || vm.id === "ct103") vm.running = true;
        if (vm.running) {
          vm.host = vm.haTarget || "pve2";
          refreshVmScreenTexture(vm);
        }
      });

      if (visuals.haGroup) {
        rebuildDualPeerFX(visuals.haGroup, visuals.haArcs, visuals.haPulses, [0xef4444, 0xf59e0b]);
      }
      if (dom.scenarioStatusEl) dom.scenarioStatusEl.innerHTML = t("haStatusActive");
      callbacks.closeMobileSheetIfNarrow();
      callbacks.setCameraPreset("proxmox");
    } else {
      // Recover pve1 back to Quorum 3/3
      pveState.ha.active = false;
      pveState.ha.evacuating = false;
      pveState.vms.forEach((vm) => {
        vm.host = "pve1";
        refreshVmScreenTexture(vm);
      });
      if (visuals.haGroup) visuals.haGroup.visible = false;
      if (dom.scenarioStatusEl) dom.scenarioStatusEl.innerHTML = t("haStatusRecovered");
    }
    renderUI();
    callbacks.requestRender();
    return pveState.ha.active;
  }

  // Scenario 2: Ceph 3x Replication (NVMe write burst on pve1 -> 25GbE ToR -> pve2 & pve3)
  function triggerCeph() {
    pveState.ceph.active = true;
    pveState.ceph.startTime = performance.now();
    pveState.visible = true;
    if (callbacks.getTargetExplodeNorm() < 0.25) callbacks.setTargetExplode(SLIDE_OUT_PCT);

    if (visuals.cephGroup) {
      rebuildDualPeerFX(visuals.cephGroup, visuals.cephArcs, visuals.cephPulses, [0x22d3ee, 0xf59e0b]);
    }
    if (dom.scenarioStatusEl) dom.scenarioStatusEl.innerHTML = t("cephStatusActive");
    callbacks.closeMobileSheetIfNarrow();
    callbacks.setCameraPreset("proxmox");
    renderUI();
    callbacks.requestRender();
    return true;
  }

  // Scenario 3: ZFS Mirror Boot (M.2-C1 <-> M.2-C2 degraded -> resilvering -> online)
  function triggerZfs() {
    pveState.zfs.active = true;
    pveState.zfs.status = "degraded";
    pveState.zfs.startTime = performance.now();

    if (callbacks.getTargetExplodeNorm() < 0.9) {
      callbacks.setTargetExplode(100);
    }
    callbacks.selectPart("SM_M2_Boot_SSDs_2x", false);
    callbacks.setCameraPreset("board");
    callbacks.closeMobileSheetIfNarrow();

    if (dom.scenarioStatusEl) dom.scenarioStatusEl.innerHTML = t("zfsDegraded");
    syncScenarioButtons();
    callbacks.requestRender();
    return pveState.zfs.status;
  }

  function resetAll() {
    pveState.visible = false;
    pveState.psuFailover = false;
    if (dom.psuFailoverToggle) dom.psuFailoverToggle.checked = false;
    pveState.ha.active = false;
    pveState.ha.evacuating = false;
    pveState.ceph.active = false;
    pveState.zfs.active = false;
    pveState.zfs.status = "online";
    pveState.vms.forEach((v) => {
      v.host = v.initialHost;
      refreshVmScreenTexture(v);
    });
    if (visuals.haGroup) visuals.haGroup.visible = false;
    if (visuals.cephGroup) visuals.cephGroup.visible = false;
    if (visuals.zfsGroup) visuals.zfsGroup.visible = false;
    if (dom.scenarioStatusEl) dom.scenarioStatusEl.textContent = t("scenarioIdleNote");
    renderUI();
  }

  // ==================== FRAME UPDATE ====================
  function update(timeSec, nowMs, selectedPartId, reducedMotion = false) {
    if (!model.getRootModel() || !visuals.slabGroup) return false;

    const anyVmRunning = pveState.vms.some((v) => v.running);
    const activeOnPve1Count = pveState.vms.filter((v) => v.running && v.host === "pve1").length;
    const shouldShow = pveState.visible && anyVmRunning;
    proxmoxGroup.visible = shouldShow;

    let hasActiveFx = shouldShow || pveState.psuFailover || pveState.ha.active || pveState.ceph.active || pveState.zfs.active;

    // PSU 1 Failover 3D beacon
    if (visuals.psuAlertMarker) {
      const psuCenter = model.getPartWorldCenter("SM_PSU_Redundant_2x");
      if (pveState.psuFailover && psuCenter && !model.isPartHidden("SM_PSU_Redundant_2x")) {
        visuals.psuAlertMarker.visible = true;
        visuals.psuAlertMarker.position.set(psuCenter.x - 0.025, psuCenter.y + 0.032, psuCenter.z);
        visuals.psuAlertMarker.scale.setScalar(reducedMotion ? 1.0 : 0.85 + 0.35 * Math.sin(timeSec * 8.0));
      } else {
        visuals.psuAlertMarker.visible = false;
      }
    }

    // HA Failover 3D FX
    if (visuals.haGroup) {
      visuals.haGroup.visible = pveState.ha.active;
      if (pveState.ha.active) {
        const pve1Box = model.getPve1LiveBox();
        const c = new THREE.Vector3();
        pve1Box.getCenter(c);
        if (visuals.haAlertBar) {
          visuals.haAlertBar.position.set(c.x, c.y, pve1Box.max.z + 0.014);
          visuals.haAlertBar.material.opacity = 0.45 + 0.45 * Math.abs(Math.sin(timeSec * 5.0));
        }
        visuals.haPulses.forEach((p) => {
          const u = (timeSec * 0.58 + p.offset) % 1;
          p.mesh.position.copy(p.curve.getPointAt(u));
        });
      }
    }

    // Ceph 3x Replication 3D FX
    if (visuals.cephGroup) {
      if (pveState.ceph.active) {
        const elapsed = nowMs - pveState.ceph.startTime;
        if (elapsed >= pveState.ceph.durationMs) {
          pveState.ceph.active = false;
          visuals.cephGroup.visible = false;
          if (dom.scenarioStatusEl) dom.scenarioStatusEl.innerHTML = t("cephStatusDone");
          updateTelemetry();
          syncScenarioButtons();
        } else {
          visuals.cephGroup.visible = true;
          visuals.cephPulses.forEach((p) => {
            const u = (timeSec * 0.92 + p.offset) % 1;
            p.mesh.position.copy(p.curve.getPointAt(u));
          });
        }
      } else {
        visuals.cephGroup.visible = false;
      }
    }

    // ZFS Mirror Boot 3D FX (M.2-C1 <-> M.2-C2)
    if (visuals.zfsGroup) {
      if (pveState.zfs.active) {
        const elapsed = nowMs - pveState.zfs.startTime;
        const m2Center = model.getPartWorldCenter("SM_M2_Boot_SSDs_2x");
        if (m2Center) {
          visuals.zfsGroup.visible = true;
          visuals.zfsGroup.position.set(m2Center.x, m2Center.y + 0.018, m2Center.z);
          const prog = elapsed / pveState.zfs.durationMs;
          let colorHex = 0x34d399;
          if (prog < 0.35) {
            pveState.zfs.status = "degraded";
            colorHex = 0xf59e0b;
          } else if (prog < 0.85) {
            if (pveState.zfs.status !== "resilvering") {
              pveState.zfs.status = "resilvering";
              if (dom.scenarioStatusEl) dom.scenarioStatusEl.innerHTML = t("zfsResilvering");
            }
            colorHex = 0x38bdf8;
          } else {
            pveState.zfs.status = "online";
            colorHex = 0x34d399;
          }
          visuals.zfsRing.material.color.setHex(colorHex);
          visuals.zfsBeam.material.color.setHex(colorHex);
          visuals.zfsPulse.material.color.setHex(colorHex);
          visuals.zfsRing.scale.setScalar(1.0 + 0.22 * Math.sin(timeSec * 6.0));
          const u = 0.5 + 0.5 * Math.sin(timeSec * 5.0);
          visuals.zfsPulse.position.set(
            THREE.MathUtils.lerp(-0.04, 0.04, u),
            0.005,
            THREE.MathUtils.lerp(-0.07, 0.07, u)
          );
        }
        if (elapsed >= pveState.zfs.durationMs) {
          pveState.zfs.active = false;
          pveState.zfs.status = "online";
          visuals.zfsGroup.visible = false;
          if (dom.scenarioStatusEl) dom.scenarioStatusEl.innerHTML = t("zfsOnline");
          syncScenarioButtons();
        }
      } else {
        visuals.zfsGroup.visible = false;
      }
    }

    // Reactive hardware activity glow when VMs run on pve1
    if (shouldShow && activeOnPve1Count > 0 && !pveState.ha.active) {
      activityGlowWasActive = true;
      const loadBoost = Math.min(1, activeOnPve1Count / 4);
      ACTIVITY_PARTS.forEach((ap) => {
        if (selectedPartId === ap.id) return;
        const meshes = model.partMeshes.get(ap.id) || [];
        const pulse = (0.06 + 0.12 * loadBoost) * (0.55 + 0.45 * Math.sin(timeSec * ap.freq));
        meshes.forEach((m) => model.applyMeshEmissive(m, ap.color, pulse));
      });
    } else if (activityGlowWasActive) {
      activityGlowWasActive = false;
      callbacks.restoreHighlights();
    }

    if (pveOrangeLight) {
      pveOrangeLight.intensity = shouldShow ? 1.8 + 0.4 * Math.sin(timeSec * 2.5) : 0.0;
    }

    if (!shouldShow) {
      if (visuals.migrationGroup) visuals.migrationGroup.visible = false;
      return hasActiveFx;
    }

    const pve1Box = model.getPve1LiveBox();
    const pve1Center = new THREE.Vector3();
    pve1Box.getCenter(pve1Center);

    const slabAnchor = new THREE.Vector3(
      pve1Center.x,
      Math.max(pve1Box.max.y + 0.095, 0.72),
      pve1Center.z
    );
    visuals.slabGroup.position.copy(slabAnchor);
    if (pveOrangeLight) {
      pveOrangeLight.position.set(slabAnchor.x, slabAnchor.y + 0.14, slabAnchor.z + 0.06);
    }

    // Live Migration animation progress
    if (pveState.migration.active) {
      const elapsed = nowMs - pveState.migration.startTime;
      const rawT = THREE.MathUtils.clamp(elapsed / pveState.migration.durationMs, 0, 1);
      pveState.migration.progress = rawT;

      const pct = Math.round(rawT * 100);
      if (dom.migrationProgressBar) dom.migrationProgressBar.style.width = `${pct}%`;
      if (dom.migrationProgressLabel) {
        if (rawT < 0.35) dom.migrationProgressLabel.textContent = t("migStep1", { pct });
        else if (rawT < 0.78) dom.migrationProgressLabel.textContent = t("migStep2", { to: pveState.migration.toHost, pct });
        else if (rawT < 1.0) dom.migrationProgressLabel.textContent = t("migStep3", { to: pveState.migration.toHost, pct });
      }

      if (visuals.migrationGroup && visuals.migrationCurve) {
        visuals.migrationGroup.visible = true;
        visuals.migrationPulses.forEach((pm, idx) => {
          const u = (timeSec * 0.72 + idx / visuals.migrationPulses.length) % 1;
          pm.position.copy(visuals.migrationCurve.getPointAt(u));
          pm.scale.setScalar(0.8 + 0.45 * Math.sin(timeSec * 10 + idx));
        });
        if (visuals.arrivalBarMesh) {
          visuals.arrivalBarMesh.material.opacity =
            rawT > 0.72 ? Math.sin(((rawT - 0.72) / 0.28) * Math.PI) * 0.85 : 0;
        }
      }

      if (rawT >= 1.0) finishLiveMigration();
    } else if (visuals.migrationGroup) {
      visuals.migrationGroup.visible = false;
    }

    const pve2HomePos = new THREE.Vector3(
      model.runtimeBounds.pve2Anchor.x + 0.22,
      model.runtimeBounds.pve2Anchor.y + 0.085,
      model.runtimeBounds.pve2Anchor.z + 0.14
    );
    const pve3HomePos = new THREE.Vector3(
      model.runtimeBounds.pve3Anchor.x - 0.22,
      model.runtimeBounds.pve3Anchor.y + 0.075,
      model.runtimeBounds.pve3Anchor.z + 0.14
    );

    pveState.vms.forEach((vm, idx) => {
      const entry = visuals.vmScreens.get(vm.id);
      if (!entry) return;
      entry.group.visible = vm.running;
      if (!vm.running) return;

      const bob = reducedMotion ? 0 : Math.sin(timeSec * 2.1 + idx * 1.4) * 0.008;
      const pve1Pos = slabAnchor.clone().add(entry.slotOffset);
      pve1Pos.y += bob;

      if (vm.id === "vm101" && pveState.migration.active) {
        const ease = easeOutCubic(pveState.migration.progress);
        const fromPos = pveState.migration.fromHost === "pve1" ? pve1Pos : pve2HomePos;
        const toPos = pveState.migration.toHost === "pve2" ? pve2HomePos : pve1Pos;
        const flyPos = fromPos.clone().lerp(toPos, ease);
        flyPos.y += Math.sin(ease * Math.PI) * 0.18;
        entry.group.position.copy(flyPos);
        entry.group.rotation.y = THREE.MathUtils.lerp(
          pveState.migration.fromHost === "pve1" ? entry.slotRotY : -0.18,
          pveState.migration.toHost === "pve2" ? -0.18 : entry.slotRotY,
          ease
        );
      } else if (vm.host === "pve2") {
        entry.group.position.copy(pve2HomePos).add(new THREE.Vector3(idx * 0.03, bob, 0));
        entry.group.rotation.y = -0.18;
      } else if (vm.host === "pve3") {
        entry.group.position.copy(pve3HomePos).add(new THREE.Vector3(idx * 0.03, bob, 0));
        entry.group.rotation.y = 0.18;
      } else {
        entry.group.position.copy(pve1Pos);
        entry.group.rotation.y = entry.slotRotY;
      }
    });

    // Glowing resource energy beams & pulse spheres
    visuals.beams.forEach((b) => {
      const vm = pveState.vms.find((v) => v.id === b.vmId);
      const vmEntry = visuals.vmScreens.get(b.vmId);
      const showBeam = Boolean(
        vm &&
          vm.running &&
          vm.host === "pve1" &&
          !pveState.ha.active &&
          !(pveState.migration.active && vm.id === "vm101")
      );
      b.line.visible = showBeam;
      b.pulseMesh.visible = showBeam;
      if (!showBeam || !vmEntry) return;

      const targetCenter = model.getPartWorldCenter(b.targetPartId) || pve1Center;
      const pStart = vmEntry.group.position.clone().add(new THREE.Vector3(0, -0.055, 0));
      const pMid = new THREE.Vector3(
        THREE.MathUtils.lerp(pStart.x, targetCenter.x, 0.45),
        slabAnchor.y - 0.008,
        THREE.MathUtils.lerp(pStart.z, targetCenter.z, 0.45)
      );
      const pEnd = targetCenter.clone();

      const posAttr = b.line.geometry.attributes.position;
      posAttr.setXYZ(0, pStart.x, pStart.y, pStart.z);
      posAttr.setXYZ(1, pMid.x, pMid.y, pMid.z);
      posAttr.setXYZ(2, pEnd.x, pEnd.y, pEnd.z);
      posAttr.needsUpdate = true;

      const u = (timeSec * 0.65 + b.phase) % 1;
      if (u < 0.5) b.pulseMesh.position.lerpVectors(pStart, pMid, u * 2);
      else b.pulseMesh.position.lerpVectors(pMid, pEnd, (u - 0.5) * 2);
    });

    return hasActiveFx;
  }

  return {
    state: pveState,
    proxmoxGroup,
    visuals,
    build3DLayer,
    renderUI,
    updateTelemetry,
    update,
    toggleVm,
    toggleAllVms,
    setPsuFailover,
    applyLivePhysicsTelemetry,
    gracefulShutdownAllVms,
    triggerLiveMigration,
    triggerHA,
    triggerCeph,
    triggerZfs,
    resetAll,
    setOsBrand: (stack) => {
      if (!visuals.plaqueMeshes || !visuals.plaqueMeshes.length) return stack;
      const isAlma = stack === "almalinux";
      const accentHex = isAlma ? "#38bdf8" : "#f97316";
      const badgeHex = isAlma ? "#0284c7" : "#e57000";
      const nextTex = makePlaqueTexture(
        isAlma ? "ALMALINUX 9.5  •  KVM + PODMAN" : "PROXMOX VE 8.3  •  KVM + LXC",
        isAlma
          ? "COCKPIT :9090 • LIBVIRT/KVM + SYSTEMD QUADLET • EPYC SP5"
          : "SHARED POOL • EPYC SP5 + 12× DDR5 + 10× NVMe Gen5",
        accentHex,
        badgeHex
      );
      if (visuals.plaqueTex && visuals.plaqueTex.dispose) visuals.plaqueTex.dispose();
      visuals.plaqueTex = nextTex;
      visuals.plaqueMeshes.forEach((m) => {
        m.material.map = nextTex;
        m.material.needsUpdate = true;
      });
      if (visuals.slabEdgesMat) visuals.slabEdgesMat.color.set(accentHex);
      if (visuals.slabMat) visuals.slabMat.emissive.set(badgeHex);
      callbacks.requestRender();
      return isAlma ? "almalinux" : "proxmox";
    },
    setVisible: (v) => {
      pveState.visible = Boolean(v);
      callbacks.requestRender();
    },
    getPickableScreens: () => {
      if (!proxmoxGroup.visible) return [];
      const arr = [];
      visuals.vmScreens.forEach((entry) => {
        if (entry.group.visible) arr.push(entry.group);
      });
      return arr;
    },
  };
}
