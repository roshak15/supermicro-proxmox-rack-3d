// 3D GPU Particle Airflow Visualization (THREE.Points)
// Cold Intake Blue (#38bdf8) -> 10x NVMe Bays -> 6x FAN-0163L4 -> SP5 Heatsink -> Hot Exhaust Orange/Red (#f97316/#ef4444)
// Speed and thermal exhaust tint dynamically respond to active Proxmox VM wattage!

import * as THREE from "three";

function createSoftParticleTexture() {
  const c = document.createElement("canvas");
  c.width = 64;
  c.height = 64;
  const ctx = c.getContext("2d");
  const grad = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
  grad.addColorStop(0.0, "rgba(255, 255, 255, 1.0)");
  grad.addColorStop(0.35, "rgba(255, 255, 255, 0.72)");
  grad.addColorStop(0.75, "rgba(255, 255, 255, 0.16)");
  grad.addColorStop(1.0, "rgba(255, 255, 255, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const COLD_BLUE = new THREE.Color("#38bdf8");
const MID_CYAN = new THREE.Color("#67e8f9");
const WARM_AMBER = new THREE.Color("#fbbf24");
const HOT_ORANGE = new THREE.Color("#f97316");
const HOT_RED = new THREE.Color("#ef4444");

export function createAirflowSystem(scene, initialCount = 600) {
  let enabled = false;
  let count = Math.max(100, initialCount);

  const spriteTex = createSoftParticleTexture();
  const group = new THREE.Group();
  group.name = "SM_Airflow_Particles";
  group.visible = false;
  if (scene) scene.add(group);

  let points = null;
  let geometry = null;
  let material = null;

  // Per-particle parametric state (normalized progress u in [0, 1] front->rear)
  let pU = new Float32Array(0);
  let pLaneX = new Float32Array(0); // normalized X across chassis [-0.46, +0.46]
  let pLaneY = new Float32Array(0); // normalized Y inside 1U height [-0.36, +0.36]
  let pSpeed = new Float32Array(0);
  let pPhase = new Float32Array(0);

  const tmpColor = new THREE.Color();

  function buildGeometry(particleCount) {
    if (points) {
      group.remove(points);
      geometry.dispose();
      material.dispose();
    }

    count = Math.max(100, Math.round(particleCount));
    pU = new Float32Array(count);
    pLaneX = new Float32Array(count);
    pLaneY = new Float32Array(count);
    pSpeed = new Float32Array(count);
    pPhase = new Float32Array(count);

    const positions = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);

    for (let i = 0; i < count; i++) {
      pU[i] = Math.random();
      // Concentrate 75% across H13SSW compute/fan zone (-0.45..+0.22), 25% across PSU right zone (+0.24..+0.46)
      if (Math.random() < 0.76) {
        pLaneX[i] = -0.45 + Math.random() * 0.67;
      } else {
        pLaneX[i] = 0.24 + Math.random() * 0.22;
      }
      pLaneY[i] = (Math.random() - 0.5) * 0.72;
      pSpeed[i] = 0.72 + Math.random() * 0.56;
      pPhase[i] = Math.random() * Math.PI * 2;
    }

    geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));

    material = new THREE.PointsMaterial({
      size: 0.022,
      map: spriteTex,
      vertexColors: true,
      transparent: true,
      opacity: 0.88,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      sizeAttenuation: true,
    });

    points = new THREE.Points(geometry, material);
    points.frustumCulled = false;
    group.add(points);
  }

  buildGeometry(count);

  function setEnabled(on) {
    enabled = Boolean(on);
    group.visible = enabled;
    return enabled;
  }

  function setParticleCount(newCount) {
    if (Math.abs(newCount - count) < 10) return;
    buildGeometry(newCount);
  }

  /**
   * Update particle positions & temperatures relative to pve1 live world box.
   * Note glTF Y-up: front of pve1 is +Z (max.z), rear exhaust is -Z (min.z)!
   */
  function update(
    dt,
    timeSec,
    pve1Box,
    thermalLoad01 = 0.35,
    reducedMotion = false,
    coverRemoved = false
  ) {
    if (!enabled || !points || !pve1Box || pve1Box.isEmpty()) return;

    const posAttr = geometry.attributes.position;
    const colAttr = geometry.attributes.color;
    const posArr = posAttr.array;
    const colArr = colAttr.array;

    const cx = (pve1Box.min.x + pve1Box.max.x) * 0.5;
    const cy = pve1Box.min.y + 0.024; // 1U chassis airflow core height
    const widthX = Math.min(0.44, Math.max(0.36, pve1Box.max.x - pve1Box.min.x));
    const frontZ = pve1Box.max.z + 0.095; // Cold intake in front of 10x NVMe bays
    const rearZ = pve1Box.min.z - 0.14; // Hot exhaust exiting rear I/O & PSU
    const spanZ = frontZ - rearZ; // positive distance

    const load = THREE.MathUtils.clamp(thermalLoad01, 0, 1);
    const emergencyBoost = coverRemoved ? 1.55 : 1.0;
    const speedScale = (reducedMotion ? 0.35 : 1.0) * (0.42 + load * 0.55) * emergencyBoost;

    for (let i = 0; i < count; i++) {
      let u = pU[i] + dt * speedScale * pSpeed[i];
      if (u > 1.0) u -= 1.0;
      pU[i] = u;

      const inFanZone = u > 0.28 && u < 0.46;
      const afterFans = u >= 0.46;
      const inCpuZone = u >= 0.46 && u < 0.78;
      const isComputeStream = pLaneX[i] < 0.23;
      const escapesOpenLid = coverRemoved && isComputeStream && i % 7 !== 0; // ~86% of air bypasses upward when 1U lid is off!

      let x = cx + pLaneX[i] * widthX;
      let y = cy + pLaneY[i] * 0.032;
      let z = frontZ - u * spanZ;

      if (inFanZone && isComputeStream) {
        const swirl = Math.sin(timeSec * 14.0 + pPhase[i] + u * 20.0) * 0.008;
        y += swirl;
        x += Math.cos(timeSec * 11.0 + pPhase[i]) * 0.006;
      } else if (afterFans && escapesOpenLid) {
        // Static-pressure collapse: air erupts UPWARD (+Y) out of the open 1U chassis before cooling SP5 heatsink!
        const leakProg = (u - 0.46) / 0.54;
        y += Math.pow(leakProg, 1.12) * 0.24;
        x += Math.sin(pPhase[i] + leakProg * 7.0) * leakProg * 0.065;
        // Forward travel stalls because horizontal static pressure collapsed
        z = frontZ - (0.46 + leakProg * 0.26) * spanZ;
      } else if (inCpuZone && isComputeStream) {
        y += 0.006 + Math.sin(u * Math.PI) * 0.009;
      } else if (u >= 0.78) {
        const ex = (u - 0.78) / 0.22;
        y += ex * (0.025 + load * 0.035);
        x += Math.sin(pPhase[i] + u * 6.0) * ex * 0.028;
      }

      const i3 = i * 3;
      posArr[i3] = x;
      posArr[i3 + 1] = y;
      posArr[i3 + 2] = z;

      if (u < 0.35) {
        tmpColor.copy(COLD_BLUE).lerp(MID_CYAN, u / 0.35);
      } else if (afterFans && escapesOpenLid) {
        // Escaping un-channeled air flashes cyan-to-amber warning plume while heatsink starves below
        const leakProg = (u - 0.46) / 0.54;
        tmpColor.copy(MID_CYAN).lerp(HOT_RED, Math.min(1, leakProg * 1.15));
      } else if (u < 0.62) {
        const k = (u - 0.35) / 0.27;
        tmpColor.copy(MID_CYAN).lerp(WARM_AMBER, k * (0.65 + load * 0.35));
      } else {
        const k = (u - 0.62) / 0.38;
        const hotTarget = load > 0.45 || coverRemoved ? HOT_RED : HOT_ORANGE;
        tmpColor.copy(WARM_AMBER).lerp(HOT_ORANGE, Math.min(1, k * 1.2));
        if (k > 0.45) {
          tmpColor.lerp(hotTarget, (k - 0.45) / 0.55);
        }
      }

      const edgeAlpha =
        u < 0.08 ? u / 0.08 : u > 0.88 ? (1.0 - u) / 0.12 : 1.0;

      colArr[i3] = tmpColor.r * edgeAlpha;
      colArr[i3 + 1] = tmpColor.g * edgeAlpha;
      colArr[i3 + 2] = tmpColor.b * edgeAlpha;
    }

    posAttr.needsUpdate = true;
    colAttr.needsUpdate = true;
  }

  return {
    group,
    setEnabled,
    isEnabled: () => enabled,
    setParticleCount,
    update,
  };
}
