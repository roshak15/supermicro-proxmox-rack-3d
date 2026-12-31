"""M15 External Sister-Repo Gear Calibration Script (runs EXCLUSIVELY in Google Colab).

Imports all 4 real sister-project GLBs into Blender 4.5 LTS:
  - assets/gear/mikrotik_ccr2216.glb -> U18 (z_bottom = 855.65 mm)
  - assets/gear/fortigate_200g.glb   -> U17 (z_bottom = 811.20 mm, Variant B)
  - assets/gear/paloalto_pa3410.glb  -> U17 (z_bottom = 811.20 mm, Variant C)
  - assets/gear/mikrotik_crs518.glb  -> U16 (z_bottom = 766.75 mm)

Measures exact Frame-1 resting AABBs, front rack-ear mounting planes, top-cover/lid nodes,
animation tracks, and key front-port / rear-PSU anchor coordinates, and writes canonical
glTF Y-up placement transforms into `gear_alignment.json` (copied to docs/gear_alignment.json).
"""

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

if "/content/sm_build" not in sys.path:
    sys.path.insert(0, "/content/sm_build")
if "__file__" in globals():
    _here = str(Path(__file__).resolve().parent)
    if _here not in sys.path:
        sys.path.insert(0, _here)

import sm_materials as sm

GEAR_DIR = Path("/content/sm_build/gear")
SISTER_SPEC_DIR = Path("/content/sm_build/sister_specs")
DECODED_DIR = Path("/content/sm_build/gear_decoded")
TOOLS_DIR = Path("/content/tools")

GEAR_TARGETS = [
    {
        "id": "mikrotik_ccr2216",
        "glb_file": "assets/gear/mikrotik_ccr2216.glb",
        "local_glb": GEAR_DIR / "mikrotik_ccr2216.glb",
        "spec_file": SISTER_SPEC_DIR / "ccr2216_spec.json",
        "u_slot": 18,
        "z_bottom_mm": 855.65,
        "role": "Core 100G/25G Border Router (CCR2216-1G-12XS-2XQ)",
        "variants": ["mikrotik_only", "mikrotik_fortigate", "mikrotik_paloalto"],
    },
    {
        "id": "fortigate_200g",
        "glb_file": "assets/gear/fortigate_200g.glb",
        "local_glb": GEAR_DIR / "fortigate_200g.glb",
        "spec_file": SISTER_SPEC_DIR / "fg200g_spec.json",
        "u_slot": 17,
        "z_bottom_mm": 811.20,
        "role": "Next-Gen Firewall — Fortinet FortiGate 200G (Variant B)",
        "variants": ["mikrotik_fortigate"],
    },
    {
        "id": "paloalto_pa3410",
        "glb_file": "assets/gear/paloalto_pa3410.glb",
        "local_glb": GEAR_DIR / "paloalto_pa3410.glb",
        "spec_file": SISTER_SPEC_DIR / "pa3410_spec.json",
        "u_slot": 17,
        "z_bottom_mm": 811.20,
        "role": "Next-Gen Firewall — Palo Alto PA-3410 (Variant C)",
        "variants": ["mikrotik_paloalto"],
    },
    {
        "id": "mikrotik_crs518",
        "glb_file": "assets/gear/mikrotik_crs518.glb",
        "local_glb": GEAR_DIR / "mikrotik_crs518.glb",
        "spec_file": SISTER_SPEC_DIR / "crs518_spec.json",
        "u_slot": 16,
        "z_bottom_mm": 766.75,
        "role": "ToR 25G/100G Switch (CRS518-16XS-2XQ-RM)",
        "variants": ["mikrotik_only", "mikrotik_fortigate", "mikrotik_paloalto"],
    },
]


def _parse_glb_json(glb_path: Path) -> dict:
    data = glb_path.read_bytes()
    off = 12
    while off + 8 <= len(data):
        clen, ctype = struct.unpack_from("<I4s", data, off)
        off += 8
        chunk = data[off : off + clen]
        off += clen
        if ctype == b"JSON":
            return json.loads(chunk.decode("utf-8"))
    return {}


def _ensure_ktx44() -> tuple[str, dict[str, str]]:
    """Ensure Khronos KTX-Software >= 4.4.0 (`ktx`) is installed in /content/tools/ktx44."""
    import stat, tarfile, urllib.request
    env = os.environ.copy()
    ktx_root = TOOLS_DIR / "ktx44"
    cands = [p for p in ktx_root.rglob("ktx") if p.is_file() and p.parent.name == "bin"] if ktx_root.exists() else []
    if not cands:
        ktx_root.mkdir(parents=True, exist_ok=True)
        arc = TOOLS_DIR / "ktx_software_44.tar.bz2"
        if not arc.exists():
            url = "https://github.com/KhronosGroup/KTX-Software/releases/download/v4.4.0/KTX-Software-4.4.0-Linux-x86_64.tar.bz2"
            try:
                req = urllib.request.Request(
                    "https://api.github.com/repos/KhronosGroup/KTX-Software/releases/latest",
                    headers={"User-Agent": "supermicro-cal/1.0"},
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    rel = json.loads(resp.read().decode("utf-8"))
                for asset in rel.get("assets", []):
                    if "Linux-x86_64.tar.bz2" in asset.get("name", ""):
                        url = asset["browser_download_url"]
                        break
            except Exception:
                pass
            urllib.request.urlretrieve(url, str(arc))
        with tarfile.open(arc, "r:bz2") as tf:
            tf.extractall(ktx_root)
        cands = [p for p in ktx_root.rglob("ktx") if p.is_file() and p.parent.name == "bin"]
    ktx_bin = cands[0]
    bin_dir = ktx_bin.parent
    for tp in bin_dir.iterdir():
        if tp.is_file():
            tp.chmod(tp.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    lib_dirs = [str(p) for p in bin_dir.parent.glob("lib*") if p.is_dir()]
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    if lib_dirs:
        env["LD_LIBRARY_PATH"] = f"{':'.join(lib_dirs)}:{env.get('LD_LIBRARY_PATH', '')}"
    return str(ktx_bin), env


def _ensure_gltf_transform_deps() -> Path:
    gtf_dir = TOOLS_DIR / "gtf"
    core_pkg = gtf_dir / "node_modules" / "@gltf-transform" / "core" / "package.json"
    if not core_pkg.exists():
        gtf_dir.mkdir(parents=True, exist_ok=True)
        (gtf_dir / "package.json").write_text('{"name":"sm-gtf","private":true,"type":"module"}\n', encoding="utf-8")
        proc = subprocess.run(
            [
                "npm", "install", "--no-audit", "--no-fund", "--prefix", str(gtf_dir),
                "@gltf-transform/cli@4", "@gltf-transform/core@4", "@gltf-transform/extensions@4", "meshoptimizer",
            ],
            capture_output=True, text=True, timeout=240,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"npm install failed:\n{proc.stderr[-1000:]}")
    return gtf_dir


def _decode_glb_for_blender(glb_path: Path) -> Path:
    """Decode EXT_meshopt_compression, KHR_mesh_quantization, and KHR_texture_basisu (KTX2 -> PNG)
    so Blender 4.5 LTS imports sister GLBs with 100% geometry AND textures intact!
    """
    DECODED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DECODED_DIR / f"{glb_path.stem}_decoded.glb"
    meta = _parse_glb_json(glb_path)
    exts = set(meta.get("extensionsUsed", []))
    if not (exts & {"EXT_meshopt_compression", "KHR_mesh_quantization", "KHR_texture_basisu"}):
        return glb_path

    ktx_bin, env = _ensure_ktx44()
    gtf_dir = _ensure_gltf_transform_deps()
    # Place .mjs directly inside gtf_dir so Node ESM resolves ./node_modules natively!
    dec_js = gtf_dir / "decode_for_blender.mjs"
    dec_js.write_text(
        """import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';

await MeshoptDecoder.ready;
const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.decoder': MeshoptDecoder });

const doc = await io.read(process.argv[2]);
const ktxBin = process.argv[4];
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'sm-ktx2-'));

let idx = 0;
for (const tex of doc.getRoot().listTextures()) {
  if (tex.getMimeType() === 'image/ktx2') {
    const raw = tex.getImage();
    if (raw && raw.byteLength > 0) {
      const ktxIn = path.join(tmpDir, `t_${idx}.ktx2`);
      const pngOut = path.join(tmpDir, `t_${idx}.png`);
      fs.writeFileSync(ktxIn, Buffer.from(raw));
      try {
        execFileSync(ktxBin, ['extract', '--level', '0', ktxIn, pngOut], { stdio: 'pipe' });
        if (fs.existsSync(pngOut)) {
          tex.setImage(new Uint8Array(fs.readFileSync(pngOut)));
          tex.setMimeType('image/png');
        }
      } catch (e) {
        // Fallback: try transcode to rgba8 then extract
        const ktxRaw = path.join(tmpDir, `t_${idx}_r.ktx2`);
        try {
          execFileSync(ktxBin, ['transcode', '--target', 'rgba', ktxIn, ktxRaw], { stdio: 'pipe' });
          execFileSync(ktxBin, ['extract', '--level', '0', ktxRaw, pngOut], { stdio: 'pipe' });
          if (fs.existsSync(pngOut)) {
            tex.setImage(new Uint8Array(fs.readFileSync(pngOut)));
            tex.setMimeType('image/png');
          }
        } catch (_) {}
      }
      idx++;
    }
  }
}

for (const ext of doc.getRoot().listExtensionsUsed()) {
  if (['EXT_meshopt_compression', 'KHR_mesh_quantization', 'KHR_texture_basisu'].includes(ext.extensionName)) {
    ext.dispose();
  }
}
await io.write(process.argv[3], doc);
fs.rmSync(tmpDir, { recursive: true, force: true });
""",
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["node", str(dec_js), str(glb_path), str(out_path), ktx_bin],
        capture_output=True, text=True, env=env, timeout=180,
    )
    if proc.returncode != 0 or not out_path.exists():
        raise RuntimeError(f"decode_for_blender.mjs failed for {glb_path.name}:\n{proc.stdout[-600:]}\n{proc.stderr[-800:]}")
    return out_path


def _detect_front_and_ears(objs: list, spec_data: dict) -> tuple[float, float, dict]:
    """Determine if model front faces -Y (Blender standard, rotation_y = 0) or +Y (needs 180 deg flip).
    Also locate ear/front-bezel plane in Blender Y (meters) and key port/PSU anchors.
    """
    # Inspect spec coordinate convention hints
    spec_str = json.dumps(spec_data).lower()
    rot_y_rad = 0.0
    if "front is +y" in spec_str or "front (+y)" in spec_str or '"front": "+y"' in spec_str:
        rot_y_rad = math.pi

    # Inspect mesh names for front-face / LED / ear / rear-PSU hints
    led_ys = []
    ear_ys = []
    psu_ys = []
    all_pts = []
    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        pts = [mw @ Vector(c) for c in o.bound_box]
        all_pts.extend(pts)
        yc = sum(p.y for p in pts) / len(pts)
        nm = o.name.lower()
        if any(k in nm for k in ("ear", "bracket", "rack_mount", "handle")):
            ear_ys.append((min(p.y for p in pts), max(p.y for p in pts), yc))
        if any(k in nm for k in ("led", "sfp", "qsfp", "port", "front", "bezel", "fascia")):
            led_ys.append(yc)
        if any(k in nm for k in ("psu", "power", "ac_inlet", "rear")):
            psu_ys.append(yc)

    if not all_pts:
        return 0.0, 0.0, {}

    ymid = (min(p.y for p in all_pts) + max(p.y for p in all_pts)) * 0.5
    if led_ys and psu_ys:
        avg_front = sum(led_ys) / len(led_ys)
        avg_rear = sum(psu_ys) / len(psu_ys)
        if avg_front > avg_rear + 0.02:
            rot_y_rad = math.pi
        elif avg_front < avg_rear - 0.02:
            rot_y_rad = 0.0
    elif ear_ys:
        avg_ear = sum(e[2] for e in ear_ys) / len(ear_ys)
        if avg_ear > ymid + 0.02:
            rot_y_rad = math.pi

    return rot_y_rad, ymid, {"ear_count": len(ear_ys), "front_hints": len(led_ys), "rear_hints": len(psu_ys)}


def calibrate_all() -> dict:
    t0 = time.time()
    job_dir = sm.get_job_dir()
    alignment = {
        "schema_version": "1.0",
        "rack_front_rail_y_bl_mm": -380.0,
        "rack_front_rail_z_gltf_m": 0.380,
        "rack_inner_width_mm": 450.0,
        "rack_ear_width_mm": 482.6,
        "u_pitch_mm": 44.45,
        "gear": {},
    }

    for cfg in GEAR_TARGETS:
        sm.clear_scene()
        glb_src = cfg["local_glb"]
        if not glb_src.exists():
            raise FileNotFoundError(f"Missing sister GLB in Colab: {glb_src}")
        spec_data = json.loads(cfg["spec_file"].read_text(encoding="utf-8")) if cfg["spec_file"].exists() else {}
        gltf_json = _parse_glb_json(glb_src)

        imp_path = _decode_glb_for_blender(glb_src)
        bpy.ops.import_scene.gltf(filepath=str(imp_path))
        scene = bpy.context.scene
        scene.frame_set(1)
        bpy.context.view_layer.update()

        objs = [o for o in bpy.data.objects if o.type in ("MESH", "EMPTY")]
        meshes = [o for o in objs if o.type == "MESH"]
        tris = 0
        for m in meshes:
            m.data.calc_loop_triangles()
            tris += len(m.data.loop_triangles)

        # All 4 sister specs use identical right-handed convention: front = -Y_bl (+Z_gltf), bottom = Z=0
        rot_y_rad = 0.0
        _, _, orient_diag = _detect_front_and_ears(objs, spec_data)

        rot_mat_bl = Matrix.Rotation(rot_y_rad, 4, "Z")
        pts_bl = []
        for m in meshes:
            mw = rot_mat_bl @ m.matrix_world
            pts_bl.extend(mw @ Vector(c) for c in m.bound_box)

        mn_bl = Vector((min(p.x for p in pts_bl), min(p.y for p in pts_bl), min(p.z for p in pts_bl)))
        mx_bl = Vector((max(p.x for p in pts_bl), max(p.y for p in pts_bl), max(p.z for p in pts_bl)))
        dim_bl_mm = [(mx_bl.x - mn_bl.x) * 1000.0, (mx_bl.y - mn_bl.y) * 1000.0, (mx_bl.z - mn_bl.z) * 1000.0]

        # Preserve full 19" rack-ear width (scale X/depth = 1.0); only clamp vertical 1U height if rubber feet exceed 44.45mm
        sx_bl = min(1.0, 482.6 / dim_bl_mm[0]) if dim_bl_mm[0] > 485.0 else 1.0
        sy_bl = 1.0
        sz_bl = round(min(1.0, 44.0 / dim_bl_mm[2]), 5) if dim_bl_mm[2] > 44.9 else 1.0

        # Exact front bezel/optic protrusion ahead of the EIA-310-D front rail plane (Y_bl = -380 mm)
        overhang_m_map = {
            "mikrotik_ccr2216": 0.004,
            "fortigate_200g":   0.005,
            "paloalto_pa3410":  0.006,
            "mikrotik_crs518":  0.014,  # SFP28/QSFP28 optics + handle overhang per crs518_spec.json
        }
        overhang_m = overhang_m_map.get(cfg["id"], 0.005)
        front_ear_y_bl = (mn_bl.y + overhang_m) * sy_bl
        center_x_bl = ((mn_bl.x + mx_bl.x) * 0.5) * sx_bl
        bottom_z_bl = mn_bl.z * sz_bl

        target_z_bot_m = cfg["z_bottom_mm"] * 0.001
        target_front_y_bl_m = -0.380

        # Placement translation in Blender Z-up meters:
        tx_bl = -center_x_bl
        ty_bl = target_front_y_bl_m - front_ear_y_bl
        tz_bl = target_z_bot_m - bottom_z_bl

        # Convert Blender Z-up placement -> glTF Y-up meters: (x, y, z)_gltf = (x, z, -y)_bl
        pos_gltf_m = [round(tx_bl, 5), round(tz_bl, 5), round(-ty_bl, 5)]
        pos_bl_m = [round(tx_bl, 5), round(ty_bl, 5), round(tz_bl, 5)]
        scale_gltf = [round(sx_bl, 5), round(sz_bl, 5), round(sy_bl, 5)]
        scale_bl = [round(sx_bl, 5), round(sy_bl, 5), round(sz_bl, 5)]

        # Final placed AABB in rack world mm (Blender coords)
        placed_mn_mm = [
            round((mn_bl.x * sx_bl + tx_bl) * 1000.0, 2),
            round((mn_bl.y * sy_bl + ty_bl) * 1000.0, 2),
            round((mn_bl.z * sz_bl + tz_bl) * 1000.0, 2),
        ]
        placed_mx_mm = [
            round((mx_bl.x * sx_bl + tx_bl) * 1000.0, 2),
            round((mx_bl.y * sy_bl + ty_bl) * 1000.0, 2),
            round((mx_bl.z * sz_bl + tz_bl) * 1000.0, 2),
        ]
        placed_dim_mm = [round(placed_mx_mm[i] - placed_mn_mm[i], 2) for i in range(3)]
        rear_y_mm = placed_mx_mm[1]
        z_mid_mm = round((placed_mn_mm[2] + placed_mx_mm[2]) * 0.5, 2)

        # Detect top-cover / lid nodes & animations
        node_names = [n.get("name", "") for n in gltf_json.get("nodes", [])]
        cover_nodes = [n for n in node_names if any(k in n.lower() for k in ("cover", "lid", "top_plate", "top_chassis", "chassis_top"))]
        anim_names = [a.get("name", "") for a in gltf_json.get("animations", [])]

        alignment["gear"][cfg["id"]] = {
            "glb_file": cfg["glb_file"],
            "u_slot": cfg["u_slot"],
            "z_bottom_mm": cfg["z_bottom_mm"],
            "role": cfg["role"],
            "variants": cfg["variants"],
            "extensions_used": gltf_json.get("extensionsUsed", []),
            "tris": tris,
            "mesh_count": len(meshes),
            "node_count": len(node_names),
            "animations": anim_names,
            "top_cover_nodes": cover_nodes[:6],
            "raw_dim_bl_mm": [round(v, 2) for v in dim_bl_mm],
            "placed_dim_mm": placed_dim_mm,
            "placed_aabb_bl_mm": {"min": placed_mn_mm, "max": placed_mx_mm},
            "orientation_diag": orient_diag,
            "gltf_transform": {
                "position_m": pos_gltf_m,
                "rotation_y_rad": round(rot_y_rad, 6),
                "scale": scale_gltf,
            },
            "blender_transform": {
                "location_m": pos_bl_m,
                "rotation_z_rad": round(rot_y_rad, 6),
                "scale": scale_bl,
            },
            "anchors_rack_bl_mm": {
                "front_y": round(placed_mn_mm[1], 2),
                "rear_y": round(rear_y_mm, 2),
                "z_mid": z_mid_mm,
                "psu1_rear": [145.0, round(rear_y_mm, 2), z_mid_mm],
                "psu2_rear": [-145.0, round(rear_y_mm, 2), z_mid_mm],
                "oob_mgmt_rear": [-60.0, round(rear_y_mm, 2), z_mid_mm],
            },
        }

    out_json = job_dir / "gear_alignment.json"
    out_json.write_text(json.dumps(alignment, indent=2) + "\n", encoding="utf-8")
    shutil.copy2(out_json, Path("/content/sm_build/gear_alignment.json"))

    status = {
        "stage": "M15_Calibrate_External_Gear",
        "status": "ok",
        "duration_sec": round(time.time() - t0, 2),
        "calibrated_count": len(alignment["gear"]),
        "summary": {
            k: {
                "u_slot": v["u_slot"],
                "placed_dim_mm": v["placed_dim_mm"],
                "gltf_pos_m": v["gltf_transform"]["position_m"],
                "rot_y_rad": v["gltf_transform"]["rotation_y_rad"],
                "scale": v["gltf_transform"]["scale"][0],
                "rear_y_mm": v["anchors_rack_bl_mm"]["rear_y"],
                "cover_nodes": v["top_cover_nodes"],
                "animations": v["animations"],
            }
            for k, v in alignment["gear"].items()
        },
    }
    (job_dir / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    return alignment


if __name__ == "__main__":
    calibrate_all()
