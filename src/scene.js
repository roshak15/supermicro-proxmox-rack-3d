// Three.js Scene, Lighting, Procedural HDR Datacenter/Studio PMREM,
// WebGL2 4x MSAA HalfFloat EffectComposer + GTAOPass + OutputPass (Ultra v2 Tier),
// Contact Shadow, Render-on-Demand Scheduler, Camera Tweening & ?debug=1 FPS HUD

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { GTAOPass } from "three/addons/postprocessing/GTAOPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import {
  QUALITY_PRESETS,
  normalizeQualityTier,
  STUDIO_ENV_PRESETS,
  STUDIO_ENV_META,
  normalizeEnvPreset,
  buildStudioEnvironment,
} from "./studio-env.js";

export { QUALITY_PRESETS, normalizeQualityTier, STUDIO_ENV_PRESETS, normalizeEnvPreset };

export function detectDefaultQuality() {
  const params = new URLSearchParams(window.location.search);
  const explicit = normalizeQualityTier(params.get("quality"));
  if (explicit) return explicit;

  const isMobile =
    /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) || window.innerWidth <= 768;
  const mem = navigator.deviceMemory || 8;
  const cores = navigator.hardwareConcurrency || 8;

  if (isMobile) {
    if (mem <= 3 || cores <= 3) return "low";
    return "medium"; // Full 2x DPR crispness on modern phones with zero GTAO overhead
  }
  if (mem >= 8 && cores >= 6) return "ultra"; // Desktop v2 default: 4x MSAA HalfFloat GTAO + 2x DPR
  if (mem <= 4 && cores <= 4) return "medium";
  return "high";
}

function detectDefaultEnvPreset() {
  const params = new URLSearchParams(window.location.search);
  return normalizeEnvPreset(params.get("env") || "datacenter");
}

function easeOutCubic(t) {
  return 1 - Math.pow(1 - t, 3);
}

function makeContactShadowTexture() {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext("2d");
  const grad = ctx.createRadialGradient(128, 128, 18, 128, 128, 122);
  grad.addColorStop(0.0, "rgba(0, 0, 0, 0.85)");
  grad.addColorStop(0.52, "rgba(0, 0, 0, 0.45)");
  grad.addColorStop(0.82, "rgba(0, 0, 0, 0.14)");
  grad.addColorStop(1.0, "rgba(0, 0, 0, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function createSceneController({ canvas, onWebGLError, onQualityChange, onEnvChange }) {
  const prefersReducedMotion = Boolean(
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );

  let renderer = null;
  let scene = null;
  let camera = null;
  let controls = null;
  let keyLight = null;
  let pveOrangeLight = null;
  let contactShadowMesh = null;

  // Procedural HDR PMREM environment state
  let currentEnvPreset = detectDefaultEnvPreset();
  let envHandle = null;

  // Quality & WebGL2 4x MSAA HalfFloat GTAOPass composer state
  let currentQuality = detectDefaultQuality();
  let gtaoEnabled = Boolean(QUALITY_PRESETS[currentQuality]?.gtao);
  let gtaoFailedRuntime = false;
  let composer = null;
  let gtaoPass = null;
  let composerTarget = null;

  let camTween = null;
  let needsRender = true;
  let lastRenderMs = 0;
  let lastFrameMs = 16.6;

  // Rolling FPS telemetry (updated smoothly every 500ms)
  let fps = 60;
  let fpsFrames = 0;
  let fpsLastTime = performance.now();

  // Optional ?debug=1 FPS HUD
  const hudEl = document.getElementById("fps-hud");
  let hudVisible = new URLSearchParams(window.location.search).get("debug") === "1";
  let loaderSummary = "UASTC KTX2+Meshopt";

  function requestRender() {
    needsRender = true;
  }

  function ensureGtaoComposer() {
    if (composer || gtaoFailedRuntime || !renderer || !scene || !camera) return Boolean(composer);
    // Require WebGL2 for multisampled HalfFloat render targets
    if (!renderer.capabilities.isWebGL2) {
      gtaoFailedRuntime = true;
      gtaoEnabled = false;
      return false;
    }

    try {
      const w = Math.max(1, window.innerWidth);
      const h = Math.max(1, window.innerHeight);
      const dpr = renderer.getPixelRatio();
      const pw = Math.max(1, Math.round(w * dpr));
      const ph = Math.max(1, Math.round(h * dpr));

      composerTarget = new THREE.WebGLRenderTarget(pw, ph, {
        type: THREE.HalfFloatType,
        samples: 4,
      });

      composer = new EffectComposer(renderer, composerTarget);
      composer.setPixelRatio(dpr);
      composer.setSize(w, h);

      const renderPass = new RenderPass(scene, camera);
      composer.addPass(renderPass);

      gtaoPass = new GTAOPass(scene, camera, pw, ph);
      gtaoPass.output = GTAOPass.OUTPUT.Default;
      gtaoPass.updateGtaoMaterial({
        radius: 0.048,
        distanceExponent: 1.45,
        thickness: 0.14,
        scale: 1.0,
        samples: 16,
        distanceFallOff: 1.0,
        screenSpaceRadius: false,
      });
      gtaoPass.updatePdMaterial({
        lumaPhi: 10,
        depthPhi: 2,
        normalPhi: 3,
        radius: 4,
        radiusExponent: 1.5,
        rings: 2,
        samples: 12,
      });
      gtaoPass.blendIntensity = 0.72;
      composer.addPass(gtaoPass);

      const outputPass = new OutputPass();
      composer.addPass(outputPass);
      return true;
    } catch (err) {
      console.warn("GTAOPass initialization skipped, falling back to direct renderer:", err);
      gtaoFailedRuntime = true;
      gtaoEnabled = false;
      composer = null;
      gtaoPass = null;
      if (composerTarget) {
        composerTarget.dispose();
        composerTarget = null;
      }
      return false;
    }
  }

  function syncComposerSize() {
    if (!composer || !renderer) return;
    const w = Math.max(1, window.innerWidth);
    const h = Math.max(1, window.innerHeight);
    const dpr = renderer.getPixelRatio();
    composer.setPixelRatio(dpr);
    composer.setSize(w, h);
    if (gtaoPass) {
      gtaoPass.setSize(Math.max(1, Math.round(w * dpr)), Math.max(1, Math.round(h * dpr)));
    }
  }

  function setGtaoEnabled(enable) {
    const want = Boolean(enable);
    if (!want) {
      gtaoEnabled = false;
      requestRender();
      updateHudDom();
      return false;
    }
    if (gtaoFailedRuntime) {
      gtaoEnabled = false;
      return false;
    }
    const ok = ensureGtaoComposer();
    gtaoEnabled = ok;
    if (ok) syncComposerSize();
    requestRender();
    updateHudDom();
    return gtaoEnabled;
  }

  function setEnvPreset(presetName) {
    const resolved = normalizeEnvPreset(presetName);
    currentEnvPreset = resolved;
    if (renderer && scene) {
      const nextEnv = buildStudioEnvironment(THREE, renderer, resolved);
      if (envHandle) envHandle.dispose();
      envHandle = nextEnv;
      scene.environment = nextEnv.texture;
      scene.environmentIntensity = nextEnv.meta.envIntensity;
      if (typeof THREE.AgXToneMapping !== "undefined") {
        renderer.toneMappingExposure = nextEnv.meta.exposure;
      }
    }
    if (onEnvChange) onEnvChange(currentEnvPreset, STUDIO_ENV_META[currentEnvPreset]);
    requestRender();
    updateHudDom();
    return currentEnvPreset;
  }

  function applyQualityTier(tier) {
    const resolvedTier = normalizeQualityTier(tier) || "medium";
    const preset = QUALITY_PRESETS[resolvedTier] || QUALITY_PRESETS.medium;
    currentQuality = preset.tier;

    if (renderer) {
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, preset.maxDpr));
      renderer.shadowMap.enabled = preset.shadows;
      if (preset.shadows) {
        renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      }
      renderer.shadowMap.needsUpdate = true;
    }

    if (keyLight) {
      keyLight.castShadow = preset.shadows;
      if (keyLight.shadow.mapSize.x !== preset.shadowRes) {
        keyLight.shadow.mapSize.set(preset.shadowRes, preset.shadowRes);
        if (keyLight.shadow.map) {
          keyLight.shadow.map.dispose();
          keyLight.shadow.map = null;
        }
      }
    }

    if (contactShadowMesh) {
      contactShadowMesh.material.opacity = preset.contactShadowOpacity;
      contactShadowMesh.visible = true;
    }

    // Activate or deactivate WebGL2 4x MSAA HalfFloat GTAOPass per tier
    setGtaoEnabled(Boolean(preset.gtao));
    syncComposerSize();

    if (onQualityChange) onQualityChange(preset);
    requestRender();
    updateHudDom();
    return currentQuality;
  }

  function updateHudDom() {
    if (!hudEl) return;
    hudEl.classList.toggle("hidden", !hudVisible);
    if (!hudVisible || !renderer) return;

    const info = renderer.info.render;
    const trisK = (info.triangles / 1000).toFixed(1);
    const preset = QUALITY_PRESETS[currentQuality];
    const dprVal = renderer.getPixelRatio().toFixed(2);
    const envShort = currentEnvPreset === "studio" ? "Studio" : "DC";
    const aoTag = gtaoEnabled && composer ? "GTAO" : "Direct";

    hudEl.innerHTML = `
      <span class="hud-metric"><strong>${fps}</strong> FPS</span>
      <span class="hud-sep">·</span>
      <span class="hud-metric">${lastFrameMs.toFixed(1)} ms</span>
      <span class="hud-sep">·</span>
      <span class="hud-metric">DPR ${dprVal}</span>
      <span class="hud-sep">·</span>
      <span class="hud-metric">${info.calls} calls</span>
      <span class="hud-sep">·</span>
      <span class="hud-metric">${trisK}k tris</span>
      <span class="hud-sep">·</span>
      <button type="button" class="hud-tier-btn" data-hud-cycle title="Click to cycle quality tier">${preset.label}</button>
      <span class="hud-sep">·</span>
      <span class="hud-tag">${aoTag} · HDRI:${envShort}</span>
      <span class="hud-sep">·</span>
      <span class="hud-tag">${loaderSummary}</span>
    `;
    const btn = hudEl.querySelector("[data-hud-cycle]");
    if (btn) {
      btn.addEventListener("click", () => {
        const order = ["ultra", "high", "medium", "low"];
        const next = order[(order.indexOf(currentQuality) + 1) % order.length];
        applyQualityTier(next);
      });
    }
  }

  function toggleHud(force = null) {
    hudVisible = force !== null ? Boolean(force) : !hudVisible;
    updateHudDom();
    return hudVisible;
  }

  function setLoaderSummary(text) {
    loaderSummary = text;
    updateHudDom();
  }

  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: true,
      powerPreference: "high-performance",
    });
    const initPreset = QUALITY_PRESETS[currentQuality];
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, initPreset.maxDpr));
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    // AgX tone mapping with crisp studio contrast (no milky wash or bloom haze)
    renderer.toneMapping =
      typeof THREE.AgXToneMapping !== "undefined"
        ? THREE.AgXToneMapping
        : THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure =
      typeof THREE.AgXToneMapping !== "undefined"
        ? STUDIO_ENV_META[currentEnvPreset].exposure
        : 1.12;
    renderer.shadowMap.enabled = initPreset.shadows;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  } catch (err) {
    console.error("WebGL initialization failed:", err);
    if (onWebGLError) onWebGLError(err);
  }

  if (renderer) {
    scene = new THREE.Scene();

    // True-HDR procedural Datacenter / Studio PMREM environment (zero external .hdr fetches!)
    envHandle = buildStudioEnvironment(THREE, renderer, currentEnvPreset);
    scene.environment = envHandle.texture;
    scene.environmentIntensity = envHandle.meta.envIntensity;

    camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.01, 35);
    camera.position.set(1.25, 1.05, 1.95);

    controls = new OrbitControls(camera, canvas);
    controls.target.set(0, 0.52, 0.05);
    controls.enableDamping = true;
    controls.dampingFactor = 0.075;
    controls.minDistance = 0.09; // Allows razor-sharp macro close-up on WD SN861 PLP caps & HC590 platters
    controls.maxDistance = 5.5;
    controls.maxPolarAngle = Math.PI * 0.53;
    controls.autoRotateSpeed = 1.05;
    controls.addEventListener("change", requestRender);
    controls.update();

    // Crisp 4-Light Datacenter Studio Rig (complements HDR PMREM reflections)
    const hemiLight = new THREE.HemisphereLight(0xdbeafe, 0x0b111d, 0.52);
    scene.add(hemiLight);

    keyLight = new THREE.DirectionalLight(0xfff8f0, 2.45);
    keyLight.position.set(-1.55, 2.75, 2.35);
    const initPreset = QUALITY_PRESETS[currentQuality];
    keyLight.castShadow = initPreset.shadows;
    keyLight.shadow.mapSize.set(initPreset.shadowRes, initPreset.shadowRes);
    keyLight.shadow.camera.near = 0.2;
    keyLight.shadow.camera.far = 9.0;
    const sc = 1.45;
    keyLight.shadow.camera.left = -sc;
    keyLight.shadow.camera.right = sc;
    keyLight.shadow.camera.top = sc;
    keyLight.shadow.camera.bottom = -sc;
    keyLight.shadow.bias = -0.0004;
    keyLight.shadow.normalBias = 0.008;
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.85);
    rimLight.position.set(2.15, 1.8, -1.85);
    scene.add(rimLight);

    const fillLight = new THREE.DirectionalLight(0xdbeafe, 0.88);
    fillLight.position.set(1.85, 1.2, 2.15);
    scene.add(fillLight);

    pveOrangeLight = new THREE.PointLight(0xf97316, 0.0, 2.2, 1.8);
    pveOrangeLight.position.set(0, 0.92, 0.72);
    scene.add(pveOrangeLight);

    // Dark datacenter reflective floor + crisp tile grid
    const floorGeo = new THREE.CircleGeometry(3.4, 64);
    floorGeo.rotateX(-Math.PI / 2);
    const floorMat = new THREE.MeshStandardMaterial({
      color: 0x070c15,
      roughness: 0.22,
      metalness: 0.42,
    });
    const floorMesh = new THREE.Mesh(floorGeo, floorMat);
    floorMesh.position.set(0, -0.002, 0.22);
    floorMesh.receiveShadow = true;
    scene.add(floorMesh);

    const csGeo = new THREE.PlaneGeometry(1.02, 1.38);
    csGeo.rotateX(-Math.PI / 2);
    const csMat = new THREE.MeshBasicMaterial({
      map: makeContactShadowTexture(),
      transparent: true,
      opacity: initPreset.contactShadowOpacity,
      depthWrite: false,
    });
    contactShadowMesh = new THREE.Mesh(csGeo, csMat);
    contactShadowMesh.position.set(0, 0.0005, 0.02);
    scene.add(contactShadowMesh);

    const gridHelper = new THREE.GridHelper(4.8, 24, 0x243b59, 0x132033);
    gridHelper.position.set(0, -0.001, 0.22);
    gridHelper.material.transparent = true;
    gridHelper.material.opacity = 0.36;
    scene.add(gridHelper);

    // Lazily spin up 4x MSAA HalfFloat GTAO composer if default tier is "ultra"
    if (gtaoEnabled) {
      ensureGtaoComposer();
    }
  }

  function adjustPresetForViewport(posArr, targetArr) {
    const aspect = window.innerWidth / Math.max(1, window.innerHeight);
    const pos = new THREE.Vector3(...posArr);
    const target = new THREE.Vector3(...targetArr);
    if (aspect < 0.85) {
      const factor = THREE.MathUtils.clamp(1.05 / Math.max(aspect, 0.42), 1.28, 1.72);
      const offset = pos.clone().sub(target).multiplyScalar(factor);
      pos.copy(target).add(offset);
    }
    return { pos, target };
  }

  function tweenCamera(posArr, targetArr, durationMs = 700, applyPortraitAdapt = true) {
    if (!camera || !controls) return;
    const resolved = applyPortraitAdapt
      ? adjustPresetForViewport(posArr, targetArr)
      : { pos: new THREE.Vector3(...posArr), target: new THREE.Vector3(...targetArr) };

    if (prefersReducedMotion || durationMs <= 0) {
      camera.position.copy(resolved.pos);
      controls.target.copy(resolved.target);
      controls.update();
      camTween = null;
      requestRender();
      return;
    }

    camTween = {
      startPos: camera.position.clone(),
      endPos: resolved.pos,
      startTarget: controls.target.clone(),
      endTarget: resolved.target,
      startTime: performance.now(),
      duration: durationMs,
    };
    requestRender();
  }

  function flyCameraTo(posVec3, targetVec3, durationMs = 720) {
    tweenCamera(posVec3.toArray(), targetVec3.toArray(), durationMs, true);
  }

  function cancelCameraTween() {
    camTween = null;
  }

  function handleResize() {
    if (!renderer || !camera) return;
    const preset = QUALITY_PRESETS[currentQuality];
    camera.aspect = window.innerWidth / Math.max(1, window.innerHeight);
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, preset.maxDpr));
    renderer.setSize(window.innerWidth, window.innerHeight);
    syncComposerSize();
    requestRender();
  }

  window.addEventListener("resize", handleResize);

  // Render-on-Demand frame runner with graceful GTAOPass fallback
  function startLoop({ onTick }) {
    let prevNow = performance.now();

    function frame(nowMs) {
      requestAnimationFrame(frame);
      if (!renderer || !scene || !camera || !controls) return;

      const dt = Math.min(0.05, Math.max(0.001, (nowMs - prevNow) * 0.001));
      prevNow = nowMs;

      fpsFrames++;
      if (nowMs - fpsLastTime >= 500) {
        fps = Math.round((fpsFrames * 1000) / (nowMs - fpsLastTime));
        fpsFrames = 0;
        fpsLastTime = nowMs;
        if (hudVisible) updateHudDom();
      }

      if (document.hidden) return;

      let hasContinuousMotion = false;
      if (camTween) {
        const t = Math.min(1, (nowMs - camTween.startTime) / camTween.duration);
        const e = easeOutCubic(t);
        camera.position.lerpVectors(camTween.startPos, camTween.endPos, e);
        controls.target.lerpVectors(camTween.startTarget, camTween.endTarget, e);
        if (t >= 1) camTween = null;
        hasContinuousMotion = true;
      }

      const appActive = onTick ? Boolean(onTick(dt, nowMs)) : false;
      if (appActive || controls.autoRotate) {
        hasContinuousMotion = true;
      }

      controls.update();

      const idleHeartbeat =
        !hasContinuousMotion &&
        !prefersReducedMotion &&
        nowMs - lastRenderMs > 200;

      if (needsRender || hasContinuousMotion || idleHeartbeat) {
        const rStart = performance.now();
        if (gtaoEnabled && composer && !gtaoFailedRuntime) {
          try {
            composer.render();
          } catch (_err) {
            // Gracefully fall back on restricted headless/driver environments without console errors
            gtaoFailedRuntime = true;
            gtaoEnabled = false;
            renderer.render(scene, camera);
          }
        } else {
          renderer.render(scene, camera);
        }
        lastFrameMs = performance.now() - rStart;
        lastRenderMs = nowMs;
        needsRender = false;
      }
    }

    updateHudDom();
    requestAnimationFrame(frame);
  }

  return {
    renderer,
    scene,
    camera,
    controls,
    pveOrangeLight,
    prefersReducedMotion,
    requestRender,
    adjustPresetForViewport,
    tweenCamera,
    flyCameraTo,
    cancelCameraTween,
    applyQualityTier,
    getQualityTier: () => currentQuality,
    getQualityConfig: () => QUALITY_PRESETS[currentQuality],
    setGtaoEnabled,
    isGtaoEnabled: () => Boolean(gtaoEnabled && composer && !gtaoFailedRuntime),
    setEnvPreset,
    getEnvPreset: () => currentEnvPreset,
    getEnvMeta: () => STUDIO_ENV_META[currentEnvPreset],
    getPixelRatio: () => (renderer ? renderer.getPixelRatio() : 1),
    getMaxAnisotropy: () => (renderer ? renderer.capabilities.getMaxAnisotropy() : 1),
    toggleHud,
    isHudVisible: () => hudVisible,
    setLoaderSummary,
    getFps: () => fps,
    startLoop,
  };
}
