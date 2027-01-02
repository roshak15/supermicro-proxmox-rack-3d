// Procedural True-HDR Datacenter & Studio PMREM Environment Generator (v2.0)
// Pure ES module (zero top-level 'three' import -> directly unit-testable in Node.js AND runs zero-build in browser!)
// Produces HalfFloat PMREM cubemaps with linear RGB > 1.0 so mirror HDD platters, brushed aluminum,
// copper busbars, and smoked rack glass exhibit crisp, photorealistic datacenter reflections with 0 external .hdr fetches.

export const STUDIO_ENV_PRESETS = ["datacenter", "studio"];

export const STUDIO_ENV_META = {
  datacenter: {
    id: "datacenter",
    shortLabel: "HDRI: DC",
    labelCs: "Datacenter HDRI (Cold/Hot Aisle)",
    labelEn: "Datacenter HDRI (Cold/Hot Aisle)",
    envIntensity: 1.05,
    exposure: 1.06,
  },
  studio: {
    id: "studio",
    shortLabel: "HDRI: Studio",
    labelCs: "Clean Studio HDRI (Softbox)",
    labelEn: "Clean Studio HDRI (Softbox)",
    envIntensity: 0.96,
    exposure: 1.08,
  },
};

export const QUALITY_PRESETS = {
  ultra: {
    tier: "ultra",
    label: "Ultra AO 2x",
    maxDpr: 2.0,
    shadows: true,
    shadowRes: 2048,
    gtao: true,
    airflowParticles: 1500,
    contactShadowOpacity: 0.24,
  },
  high: {
    tier: "high",
    label: "Crisp 2x",
    maxDpr: 2.0,
    shadows: true,
    shadowRes: 2048,
    gtao: false,
    airflowParticles: 1400,
    contactShadowOpacity: 0.22,
  },
  medium: {
    tier: "medium",
    label: "Balanced",
    maxDpr: 2.0, // Native crisp Retina/HiDPI up to 2x without expensive shadow/GTAO passes
    shadows: false,
    shadowRes: 1024,
    gtao: false,
    airflowParticles: 650,
    contactShadowOpacity: 0.65,
  },
  low: {
    tier: "low",
    label: "Low",
    maxDpr: 1.0,
    shadows: false,
    shadowRes: 512,
    gtao: false,
    airflowParticles: 300,
    contactShadowOpacity: 0.68,
  },
};

export function normalizeEnvPreset(preset) {
  const s = String(preset || "").trim().toLowerCase();
  if (s === "studio" || s === "softbox" || s === "clean") return "studio";
  if (s === "datacenter" || s === "dc" || s === "aisle") return "datacenter";
  return "datacenter";
}

export function normalizeQualityTier(q) {
  const s = String(q || "").trim().toLowerCase();
  if (s === "ultra" || s === "gtao" || s === "v2") return "ultra";
  if (s === "crisp" || s === "crisp2x" || s === "high") return "high";
  if (s === "balanced" || s === "medium" || s === "med") return "medium";
  if (s === "low") return "low";
  return null;
}

/**
 * Construct a procedural HDR Three.js environment Scene (linear RGB values > 1.0)
 * for PMREMGenerator.fromScene(envScene, 0.018).
 */
export function createStudioEnvScene(THREE, presetName = "datacenter") {
  const preset = normalizeEnvPreset(presetName);
  const envScene = new THREE.Scene();
  const disposables = [];

  const track = (geo, mat) => {
    disposables.push(geo, mat);
    return new THREE.Mesh(geo, mat);
  };

  const addHdrPanel = (w, h, r, g, b, pos, rot = [0, 0, 0], name = "hdr_panel") => {
    const geo = new THREE.PlaneGeometry(w, h);
    const col = new THREE.Color();
    col.setRGB(r, g, b); // True HDR linear RGB (> 1.0)
    const mat = new THREE.MeshBasicMaterial({
      color: col,
      side: THREE.DoubleSide,
      toneMapped: false,
    });
    const mesh = track(geo, mat);
    mesh.name = name;
    mesh.position.set(pos[0], pos[1], pos[2]);
    mesh.rotation.set(rot[0], rot[1], rot[2]);
    envScene.add(mesh);
    return mesh;
  };

  const addEnclosure = (w, h, d, r, g, b) => {
    const geo = new THREE.BoxGeometry(w, h, d);
    const col = new THREE.Color();
    col.setRGB(r, g, b);
    const mat = new THREE.MeshBasicMaterial({
      color: col,
      side: THREE.BackSide,
      toneMapped: false,
    });
    const box = track(geo, mat);
    box.name = "hdr_enclosure";
    envScene.add(box);
    return box;
  };

  if (preset === "studio") {
    // Clean neutral white/cool product-photography softbox studio
    addEnclosure(22, 14, 22, 0.032, 0.038, 0.048);

    // Primary overhead neutral softbox
    addHdrPanel(10.0, 5.2, 6.4, 6.6, 7.0, [0, 6.2, 0.6], [Math.PI / 2, 0, 0], "studio_overhead_softbox");
    // Secondary crisp rim bar overhead-rear
    addHdrPanel(9.5, 1.1, 7.8, 8.2, 9.0, [0, 5.8, -4.6], [Math.PI / 2.3, 0, 0], "studio_rear_rim_bar");
    // Angled left key softbox
    addHdrPanel(5.8, 4.2, 5.2, 5.05, 4.85, [-7.2, 2.2, 4.4], [0, Math.PI / 3.2, 0], "studio_key_left");
    // Cool right fill softbox
    addHdrPanel(5.4, 3.8, 2.4, 2.85, 3.4, [7.6, 1.9, 3.8], [0, -Math.PI / 3.2, 0], "studio_fill_right");
    // Subtle front bounce card
    addHdrPanel(6.5, 2.6, 1.35, 1.48, 1.65, [0, 0.8, 8.6], [0, Math.PI, 0], "studio_front_bounce");
    // Ground reflection deck so underside bevels reflect soft slate
    addHdrPanel(20, 20, 0.08, 0.095, 0.12, [0, -5.8, 0], [-Math.PI / 2, 0, 0], "studio_floor");
  } else {
    // Default v2 "datacenter": Cleanroom LED strip array + Cold-Aisle Cyan + Hot-Aisle Amber + Raised Floor
    addEnclosure(24, 14, 24, 0.018, 0.024, 0.038);

    // 4 overhead linear 6500K cleanroom LED strip diffusers aligned along rack axis
    const stripX = [-4.2, -1.4, 1.4, 4.2];
    stripX.forEach((xPos, idx) => {
      addHdrPanel(0.62, 13.5, 7.5, 7.8, 8.4, [xPos, 6.25, 0.0], [Math.PI / 2, 0, 0], `dc_led_strip_${idx}`);
    });

    // Overhead cross-fill bar catching perpendicular chamfer reflections
    addHdrPanel(11.0, 0.85, 4.2, 4.5, 5.0, [0, 6.1, 3.8], [Math.PI / 2, 0, 0], "dc_cross_fill_bar");

    // Front (+Z) Cold-Aisle cool cyan intake light bounce panel
    addHdrPanel(11.5, 5.2, 0.55, 1.45, 2.35, [0, 1.4, 9.6], [0, Math.PI, 0], "dc_cold_aisle_front");

    // Rear (-Z) Hot-Aisle warm amber/orange telemetry glow panel
    addHdrPanel(11.0, 4.8, 2.1, 0.85, 0.22, [0, 1.1, -9.6], [0, 0, 0], "dc_hot_aisle_rear");

    // Subtle left & right (±X) aisle rim accent strips
    addHdrPanel(9.5, 1.4, 1.25, 1.95, 2.85, [-9.5, 2.2, 1.2], [0, Math.PI / 2, 0], "dc_rim_left");
    addHdrPanel(9.5, 1.4, 2.2, 1.45, 0.85, [9.5, 2.0, -1.0], [0, -Math.PI / 2, 0], "dc_rim_right");

    // Dark raised-floor reflection plane + faint tile grid strips below (-Y)
    addHdrPanel(22, 22, 0.036, 0.048, 0.072, [0, -5.9, 0], [-Math.PI / 2, 0, 0], "dc_raised_floor");
    for (let g = -6; g <= 6; g += 3) {
      addHdrPanel(18, 0.14, 0.18, 0.28, 0.42, [0, -5.82, g], [-Math.PI / 2, 0, 0], `dc_floor_grid_z_${g}`);
      addHdrPanel(0.14, 18, 0.18, 0.28, 0.42, [g, -5.82, 0], [-Math.PI / 2, 0, 0], `dc_floor_grid_x_${g}`);
    }
  }

  return {
    preset,
    meta: STUDIO_ENV_META[preset],
    envScene,
    dispose() {
      disposables.forEach((d) => {
        if (d && typeof d.dispose === "function") d.dispose();
      });
    },
  };
}

/**
 * Compile procedural HDR environment into a PMREM cubemap texture on the active WebGLRenderer.
 */
export function buildStudioEnvironment(THREE, renderer, presetName = "datacenter") {
  const built = createStudioEnvScene(THREE, presetName);
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader?.();
  const renderTarget = pmrem.fromScene(built.envScene, 0.018);
  built.dispose();
  pmrem.dispose();

  return {
    preset: built.preset,
    meta: built.meta,
    renderTarget,
    texture: renderTarget.texture,
    dispose() {
      renderTarget.dispose();
    },
  };
}
