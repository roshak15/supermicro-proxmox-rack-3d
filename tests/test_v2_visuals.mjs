import test from "node:test";
import assert from "node:assert/strict";

import {
  QUALITY_PRESETS,
  normalizeQualityTier,
  STUDIO_ENV_PRESETS,
  STUDIO_ENV_META,
  normalizeEnvPreset,
  createStudioEnvScene,
} from "../src/studio-env.js";

test("v2 Quality Tiers & normalizeQualityTier cover ultra, high, medium, low and aliases", () => {
  assert.equal(normalizeQualityTier("ultra"), "ultra");
  assert.equal(normalizeQualityTier("gtao"), "ultra");
  assert.equal(normalizeQualityTier("v2"), "ultra");
  assert.equal(normalizeQualityTier("high"), "high");
  assert.equal(normalizeQualityTier("crisp2x"), "high");
  assert.equal(normalizeQualityTier("medium"), "medium");
  assert.equal(normalizeQualityTier("balanced"), "medium");
  assert.equal(normalizeQualityTier("low"), "low");
  assert.equal(normalizeQualityTier("unknown"), null);

  assert.equal(QUALITY_PRESETS.ultra.gtao, true);
  assert.equal(QUALITY_PRESETS.ultra.maxDpr, 2.0);
  assert.equal(QUALITY_PRESETS.high.gtao, false);
  assert.equal(QUALITY_PRESETS.medium.maxDpr, 2.0);
  assert.equal(QUALITY_PRESETS.medium.gtao, false);
  assert.equal(QUALITY_PRESETS.low.maxDpr, 1.0);
});

test("v2 Procedural HDR Environment Presets normalize cleanly and emit true HDR RGB > 1.0", () => {
  assert.deepEqual(STUDIO_ENV_PRESETS, ["datacenter", "studio"]);
  assert.equal(normalizeEnvPreset("datacenter"), "datacenter");
  assert.equal(normalizeEnvPreset("dc"), "datacenter");
  assert.equal(normalizeEnvPreset("studio"), "studio");
  assert.equal(normalizeEnvPreset("softbox"), "studio");
  assert.equal(normalizeEnvPreset("anything-else"), "datacenter");

  assert.ok(STUDIO_ENV_META.datacenter.envIntensity > 0.9);
  assert.ok(STUDIO_ENV_META.studio.envIntensity > 0.8);

  // Minimal Three.js stub to verify procedural HDR light emitters without needing WebGL
  class MockColor {
    constructor() {
      this.r = 0;
      this.g = 0;
      this.b = 0;
    }
    setRGB(r, g, b) {
      this.r = r;
      this.g = g;
      this.b = b;
      return this;
    }
  }
  class MockVec3 {
    set(x, y, z) {
      this.x = x;
      this.y = y;
      this.z = z;
    }
  }
  class MockMesh {
    constructor(geo, mat) {
      this.geometry = geo;
      this.material = mat;
      this.position = new MockVec3();
      this.rotation = new MockVec3();
      this.name = "";
    }
  }
  const MockTHREE = {
    DoubleSide: 2,
    BackSide: 1,
    Color: MockColor,
    Scene: class {
      constructor() {
        this.children = [];
      }
      add(o) {
        this.children.push(o);
      }
    },
    PlaneGeometry: class {
      dispose() {}
    },
    BoxGeometry: class {
      dispose() {}
    },
    MeshBasicMaterial: class {
      constructor(opts) {
        Object.assign(this, opts);
      }
      dispose() {}
    },
    Mesh: MockMesh,
  };

  for (const preset of STUDIO_ENV_PRESETS) {
    const built = createStudioEnvScene(MockTHREE, preset);
    assert.equal(built.preset, preset);
    assert.ok(built.envScene.children.length >= 6);
    const hdrLights = built.envScene.children.filter(
      (m) => m.material.color.r > 1.0 || m.material.color.g > 1.0 || m.material.color.b > 1.0
    );
    assert.ok(hdrLights.length >= 4, `Expected >=4 true HDR (>1.0) emitters in ${preset} preset`);
    built.dispose();
  }
});
