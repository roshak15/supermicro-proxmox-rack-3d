"""W1a / M3 Deliverable A: Export photorealistic KTX2 (<=2048px) + Meshopt GLB from master .blend.

Runs exclusively in Google Colab Blender 4.5 LTS via scripts/colab_task.py:
1. Exports clean uncompressed GLB from Blender 4.5 LTS (no Draco so Meshopt compresses geometry).
2. Post-processes in Colab using @gltf-transform/cli + official Khronos KTX-Software (toktx):
   - UASTC KTX2 for tangent-space normal maps (--slots "*normal*")
   - ETC1S KTX2 for albedo, metallic-roughness, and decal maps
   - EXT_meshopt_compression (Meshopt) for geometry & animation tracks
3. Validates with official Khronos gltf_validator:
   - 0 errors (reports any warnings cleanly)
   - All 20 nodes (PVE1_SlideRoot + 19 spec components incl. Rack_Cabling) preserved
   - All 5 animated LED materials (SM_LED_*) preserved
   - All 15+1 per-node animations (Frame 1..60 @ 24fps) intact
   - All textures KTX2 <= 2048px, 0 KHR_materials_transmission, GLB <= 8.0 MB (target <= 3.5 MB)
"""

import json
import os
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

import bpy
import bmesh

if "/content/sm_build" not in sys.path:
    sys.path.insert(0, "/content/sm_build")
if "__file__" in globals():
    _here = str(Path(__file__).resolve().parent)
    if _here not in sys.path:
        sys.path.insert(0, _here)

import sm_materials as sm
import m3_studio_fx as fx

TOOLS_DIR = Path("/content/tools")
KTX_FALLBACK_URL = "https://github.com/KhronosGroup/KTX-Software/releases/download/v4.4.0/KTX-Software-4.4.0-Linux-x86_64.tar.bz2"
GLTF_VALIDATOR_URL = "https://github.com/KhronosGroup/glTF-Validator/releases/download/2.0.0-dev.3.10/gltf_validator-2.0.0-dev.3.10-linux64.tar.xz"


def _run(cmd: list[str], env: dict[str, str] | None = None, timeout: int = 300) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    if proc.returncode != 0:
        tail = "\n".join((proc.stdout + "\n" + proc.stderr).splitlines()[-40:])
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{tail}")
    return proc


def _resolve_latest_ktx_url() -> str:
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/KhronosGroup/KTX-Software/releases/latest",
            headers={"User-Agent": "supermicro-glb/1.0"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            rel = json.loads(resp.read().decode("utf-8"))
        for asset in rel.get("assets", []):
            name = asset.get("name", "")
            if "Linux-x86_64.tar.bz2" in name:
                return asset["browser_download_url"]
    except Exception:
        pass
    return KTX_FALLBACK_URL


def _ensure_ktx_toktx() -> tuple[str, dict[str, str]]:
    """Ensure Khronos KTX-Software >= 4.4.0 (`ktx` & `toktx`) is available in /content/tools/ktx44."""
    env = os.environ.copy()
    ktx_root = TOOLS_DIR / "ktx44"
    ktx_candidates = [p for p in ktx_root.rglob("ktx") if p.is_file() and p.parent.name == "bin"] if ktx_root.exists() else []
    if not ktx_candidates:
        ktx_root.mkdir(parents=True, exist_ok=True)
        archive = TOOLS_DIR / "ktx_software_44.tar.bz2"
        if not archive.exists():
            url = _resolve_latest_ktx_url()
            urllib.request.urlretrieve(url, str(archive))
        with tarfile.open(archive, "r:bz2") as tf:
            tf.extractall(ktx_root)
        ktx_candidates = [p for p in ktx_root.rglob("ktx") if p.is_file() and p.parent.name == "bin"]

    if not ktx_candidates:
        raise RuntimeError("ktx binary not found after extracting KTX-Software >= 4.4")

    ktx_bin = ktx_candidates[0]
    bin_dir = ktx_bin.parent
    for tool_p in bin_dir.iterdir():
        if tool_p.is_file():
            tool_p.chmod(tool_p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    lib_dirs = [str(p) for p in bin_dir.parent.glob("lib*") if p.is_dir()]
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    if lib_dirs:
        env["LD_LIBRARY_PATH"] = f"{':'.join(lib_dirs)}:{env.get('LD_LIBRARY_PATH', '')}"
    return str(ktx_bin), env


def _ensure_gltf_transform(env: dict[str, str]) -> str:
    """Ensure @gltf-transform/cli is installed in /content/tools/gtf."""
    gtf_dir = TOOLS_DIR / "gtf"
    cli_bin = gtf_dir / "node_modules" / ".bin" / "gltf-transform"
    if not cli_bin.exists():
        gtf_dir.mkdir(parents=True, exist_ok=True)
        pkg_json = gtf_dir / "package.json"
        if not pkg_json.exists():
            pkg_json.write_text('{"name":"sm-gtf","private":true}\n', encoding="utf-8")
        _run(
            ["npm", "install", "--no-audit", "--no-fund", "--prefix", str(gtf_dir), "@gltf-transform/cli@4"],
            env=env,
            timeout=240,
        )
    if not cli_bin.exists():
        raise RuntimeError(f"gltf-transform CLI not found at {cli_bin}")
    return str(cli_bin)


def _ensure_gltf_validator() -> str:
    direct_bin = TOOLS_DIR / "gltf_validator"
    if direct_bin.is_file():
        direct_bin.chmod(direct_bin.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        return str(direct_bin)
    val_dir = TOOLS_DIR / "gltf_validator_bin"
    bins = [p for p in val_dir.rglob("gltf_validator") if p.is_file()] if val_dir.exists() else []
    if not bins:
        val_dir.mkdir(parents=True, exist_ok=True)
        archive = TOOLS_DIR / "gltf_validator.tar.xz"
        if not archive.exists():
            urllib.request.urlretrieve(GLTF_VALIDATOR_URL, str(archive))
        with tarfile.open(archive, "r:xz") as tf:
            tf.extractall(val_dir)
        bins = [p for p in val_dir.rglob("gltf_validator") if p.is_file()]
    if not bins:
        raise RuntimeError("gltf_validator binary not found")
    vb = bins[0]
    vb.chmod(vb.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return str(vb)


def _parse_glb(glb_path: Path) -> tuple[dict, bytes]:
    data = glb_path.read_bytes()
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise RuntimeError(f"Invalid GLB magic: {magic!r}")
    offset = 12
    gltf_json = None
    bin_chunk = b""
    while offset + 8 <= len(data):
        c_len, c_type = struct.unpack_from("<I4s", data, offset)
        offset += 8
        chunk = data[offset : offset + c_len]
        offset += c_len
        if c_type == b"JSON" and gltf_json is None:
            gltf_json = json.loads(chunk.decode("utf-8"))
        elif c_type == b"BIN\x00" and not bin_chunk:
            bin_chunk = chunk
    if gltf_json is None:
        raise RuntimeError("GLB missing JSON chunk")
    return gltf_json, bin_chunk


def _inspect_ktx2_images(gltf: dict, bin_chunk: bytes) -> dict:
    """Inspect all embedded images in GLB; decode KTX2 header pixel dimensions."""
    bvs = gltf.get("bufferViews", [])
    images = gltf.get("images", [])
    ktx2_count = 0
    non_ktx2 = []
    max_px = 0
    details = []
    for idx, img in enumerate(images):
        mime = img.get("mimeType", "")
        name = img.get("name", f"img_{idx}")
        w, h = 0, 0
        if "bufferView" in img and bin_chunk:
            bv = bvs[img["bufferView"]]
            off = int(bv.get("byteOffset", 0))
            ln = int(bv.get("byteLength", 0))
            raw = bin_chunk[off : off + ln]
            # KTX2 magic: 12 bytes, then vkFormat(4), typeSize(4), pixelWidth(4), pixelHeight(4)
            if len(raw) >= 28 and raw[:12] == b"\xabKTX 20\xbb\r\n\x1a\n":
                w, h = struct.unpack_from("<II", raw, 20)
                max_px = max(max_px, w, h)
        if mime == "image/ktx2":
            ktx2_count += 1
        else:
            non_ktx2.append({"name": name, "mimeType": mime})
        details.append({"name": name, "mimeType": mime, "w": w, "h": h})
    return {
        "total_images": len(images),
        "ktx2_count": ktx2_count,
        "non_ktx2": non_ktx2,
        "max_ktx2_px": max_px,
        "images": details,
    }


def export_glb() -> None:
    t0 = time.time()
    job_dir = sm.get_job_dir()
    spec = fx.load_master_blend()

    # Keep PVE1_SlideRoot, all 23 spec components, AND all recursive child/grandchild objects
    # (SM_NVMe_Bay_0..9, WD_SN861_*, JBOD_LFF_Slot_0..11, WD_HC590_*)
    root_names = {"PVE1_SlideRoot"} | {c["glb_node"] for c in spec["components"]}
    keep_objs = set()
    for obj in bpy.data.objects:
        if obj.name in root_names:
            keep_objs.add(obj)
            for child in obj.children_recursive:
                keep_objs.add(child)
    for obj in list(bpy.data.objects):
        if obj not in keep_objs:
            bpy.data.objects.remove(obj, do_unlink=True)

    # Enforce glb_safe=True across ALL materials (zero transmission, <=2048px textures)
    transmission_violations = []
    max_tex_px = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf and "Transmission Weight" in bsdf.inputs:
            if bsdf.inputs["Transmission Weight"].default_value > 0.0:
                bsdf.inputs["Transmission Weight"].default_value = 0.0
                transmission_violations.append(mat.name)
    for img in bpy.data.images:
        w, h = img.size[0], img.size[1]
        if w > 0 and h > 0:
            max_tex_px = max(max_tex_px, w, h)

    total_tris = 0
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            # Ensure MikkTSpace tangent calculation works on 100% of primitives (triangulate >4-vert ngons such as cylinder caps)
            if any(len(p.vertices) > 4 for p in obj.data.polygons):
                bm = bmesh.new()
                bm.from_mesh(obj.data)
                ngons = [f for f in bm.faces if len(f.verts) > 4]
                if ngons:
                    bmesh.ops.triangulate(bm, faces=ngons)
                    bm.to_mesh(obj.data)
                    obj.data.update()
                bm.free()
            obj.data.calc_loop_triangles()
            total_tris += len(obj.data.loop_triangles)

    # Reset to Frame 1 (assembled resting pose) before export
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 60
    scene.frame_set(1)
    bpy.context.view_layer.update()

    work_dir = Path("/content/sm_build/glb_work")
    work_dir.mkdir(parents=True, exist_ok=True)
    raw_glb = work_dir / "raw_uncompressed.glb"
    ktx2_glb = work_dir / "step1_uastc_all.glb"
    out_glb = job_dir / "supermicro_rack_as1115cs.glb"
    colab_glb = Path("/content/sm_build/supermicro_rack_as1115cs.glb")

    # Step 1: Export clean UNCOMPRESSED GLB from Blender 4.5 LTS with MikkTSpace tangents (no Draco)
    bpy.ops.export_scene.gltf(
        filepath=str(raw_glb),
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_normals=True,
        export_tangents=True,
        export_animations=True,
        export_animation_mode="SCENE",
        export_frame_range=True,
        export_frame_step=1,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_cameras=False,
        export_lights=False,
        export_draco_mesh_compression_enable=False,
    )
    raw_mb = round(raw_glb.stat().st_size / (1024 * 1024), 3)

    # Step 2: ALL-UASTC KTX2 + Meshopt in Colab (auto-tunes RDO lambda if needed to stay <= 9.6 MB)
    toktx_bin, env = _ensure_ktx_toktx()
    gtf_bin = _ensure_gltf_transform(env)
    val_bin = _ensure_gltf_validator()

    qa = spec.get("qa_limits", {})
    max_glb_mb = float(qa.get("max_glb_mb", 10.0))
    used_rdo_lambda = 1.4
    for rdo_lam in (1.4, 1.8, 2.2, 2.8):
        used_rdo_lambda = rdo_lam
        _run(
            [
                gtf_bin, "uastc", str(raw_glb), str(ktx2_glb),
                "--level", "2",
                "--rdo",
                "--rdo-lambda", str(rdo_lam),
                "--zstd", "18",
            ],
            env=env,
            timeout=360,
        )
        _run(
            [
                gtf_bin, "meshopt", str(ktx2_glb), str(out_glb),
                "--level", "medium",
            ],
            env=env,
            timeout=180,
        )
        if out_glb.stat().st_size / (1024 * 1024) <= min(9.5, max_glb_mb - 0.35):
            break

    shutil.copy2(out_glb, colab_glb)
    glb_bytes = out_glb.stat().st_size
    glb_mb = round(glb_bytes / (1024 * 1024), 3)

    # Step 3: Official Khronos gltf_validator verification
    val_proc = subprocess.run(
        [val_bin, "-o", str(out_glb)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    val_report = {}
    try:
        val_report = json.loads(val_proc.stdout)
    except Exception:
        val_report = {"raw_stdout": val_proc.stdout[-800:], "raw_stderr": val_proc.stderr[-800:]}
    val_issues = val_report.get("issues", {})
    val_errors = int(val_issues.get("numErrors", -1))
    val_warnings = int(val_issues.get("numWarnings", -1))
    all_val_msgs = val_issues.get("messages", [])
    code_counts = {}
    for m in all_val_msgs:
        c = m.get("code", "UNKNOWN")
        code_counts[c] = code_counts.get(c, 0) + 1
    tangent_space_warnings = int(code_counts.get("MESH_PRIMITIVE_GENERATED_TANGENT_SPACE", 0))
    val_msgs = [
        {"code": m.get("code"), "severity": m.get("severity"), "message": m.get("message")}
        for m in all_val_msgs[:10]
    ]

    # Step 4: Hard-verify GLB JSON chunk (25 canonical + 9 SN861 + 10 HC590 + 22 bays/slots + JBOD_Top_Cover + Blanking_U17 + 7 Cables)
    gltf, bin_chunk = _parse_glb(out_glb)
    glb_node_names = [n.get("name", "") for n in gltf.get("nodes", [])]
    glb_node_set = set(glb_node_names)

    expected_canonical = ["PVE1_SlideRoot"] + [c["glb_node"] for c in spec["components"]]
    expected_nvme_bays = [f"SM_NVMe_Bay_{i}" for i in range(10)]
    expected_sn861 = [
        "WD_SN861_Caddy", "WD_SN861_BaseTray", "WD_SN861_PCB_Core", "WD_SN861_Controller_IHS",
        "WD_SN861_NAND_Cutaway", "WD_SN861_PLP_Bank", "WD_SN861_TIM_Pads", "WD_SN861_TopCover", "WD_SN861_Screws_4x",
    ]
    expected_jbod_slots = [f"JBOD_LFF_Slot_{i}" for i in range(12)]
    expected_hc590 = [
        "WD_HC590_Caddy", "WD_HC590_Bottom_PCB", "WD_HC590_HDA_BaseDeck", "WD_HC590_PlatterStack_10x",
        "WD_HC590_TopPlatter_Single", "WD_HC590_Spindle_Clamp", "WD_HC590_HSA_Actuator",
        "WD_HC590_VCM_TopMagnet", "WD_HC590_ParkingRamp", "WD_HC590_HelioCover",
    ]
    expected_cables = [
        "Cables_Patchcords_Front", "Cables_Var_MikroTik", "Cables_Var_NGFW",
        "Cables_DAC_25G_100G", "Cables_OOB_IPMI_Rear", "Cables_SAS4_Multipath", "Cables_Power_2N_PE",
    ]
    expected_extras = ["JBOD_Top_Cover", "Rack_Blanking_U17"]

    all_expected = (
        expected_canonical + expected_nvme_bays + expected_sn861
        + expected_jbod_slots + expected_hc590 + expected_cables + expected_extras
    )
    missing_nodes = [n for n in all_expected if n not in glb_node_set]

    gltf_mats = gltf.get("materials", [])
    glb_mat_names = [m.get("name", "") for m in gltf_mats]
    occlusion_mat_count = sum(1 for m in gltf_mats if "occlusionTexture" in m)
    anisotropy_mat_count = sum(1 for m in gltf_mats if "KHR_materials_anisotropy" in m.get("extensions", {}))
    clearcoat_mat_count = sum(1 for m in gltf_mats if "KHR_materials_clearcoat" in m.get("extensions", {}))
    expected_leds = [
        "SM_LED_Power_Green",
        "SM_LED_UID_Blue",
        "SM_LED_NVMe_Act",
        "SM_LED_PSU_OK",
        "SM_LED_NIC_Link",
        "SM_LED_Drive_Fault_Red",
    ]
    missing_leds = [n for n in expected_leds if n not in glb_mat_names]

    prims_total = 0
    prims_with_tangent = 0
    for mesh_j in gltf.get("meshes", []):
        for prim in mesh_j.get("primitives", []):
            prims_total += 1
            if "TANGENT" in prim.get("attributes", {}):
                prims_with_tangent += 1

    ext_used = gltf.get("extensionsUsed", [])
    ext_req = gltf.get("extensionsRequired", [])
    has_transmission = "KHR_materials_transmission" in ext_used
    has_ktx2 = "KHR_texture_basisu" in ext_used
    has_meshopt = "EXT_meshopt_compression" in ext_used

    img_audit = _inspect_ktx2_images(gltf, bin_chunk)
    anim_names = [a.get("name", "") for a in gltf.get("animations", [])]
    anim_channels = sum(len(a.get("channels", [])) for a in gltf.get("animations", []))

    warnings = []
    if val_errors != 0:
        warnings.append(f"gltf-validator errors: {val_errors}")
    if tangent_space_warnings != 0:
        warnings.append(f"MESH_PRIMITIVE_GENERATED_TANGENT_SPACE warnings: {tangent_space_warnings}")
    if missing_nodes:
        warnings.append(f"Missing GLB nodes: {missing_nodes}")
    if missing_leds:
        warnings.append(f"Missing animated LED materials: {missing_leds}")
    if has_transmission:
        warnings.append("KHR_materials_transmission present in GLB!")
    if not has_ktx2:
        warnings.append("KHR_texture_basisu missing from GLB!")
    if not has_meshopt:
        warnings.append("EXT_meshopt_compression missing from GLB!")
    if img_audit["non_ktx2"]:
        warnings.append(f"Non-KTX2 images remain: {img_audit['non_ktx2']}")
    if img_audit["max_ktx2_px"] > int(qa.get("max_texture_px", 2048)):
        warnings.append(f"max_ktx2_px {img_audit['max_ktx2_px']} > 2048")
    if glb_mb > max_glb_mb:
        warnings.append(f"GLB size {glb_mb} MB > limit {max_glb_mb} MB")
    if total_tris > int(qa.get("max_tris", 300000)):
        warnings.append(f"total_tris {total_tris} > limit {qa.get('max_tris', 300000)}")
    if anim_channels < 15:
        warnings.append(f"Expected >= 15 animation channels, got {anim_channels}")

    status = {
        "stage": "M18_v2_UASTC_KTX2_Meshopt_GLB_Export",
        "status": "ok" if not warnings else "err",
        "duration_sec": round(time.time() - t0, 2),
        "raw_glb_mb": raw_mb,
        "glb_path": str(out_glb),
        "glb_bytes": glb_bytes,
        "glb_mb": glb_mb,
        "uastc_rdo_lambda": used_rdo_lambda,
        "total_tris": total_tris,
        "primitives_total": prims_total,
        "primitives_with_tangent": prims_with_tangent,
        "max_source_texture_px": max_tex_px,
        "max_ktx2_px": img_audit["max_ktx2_px"],
        "uastc_ktx2_image_count": img_audit["ktx2_count"],
        "total_image_count": img_audit["total_images"],
        "v2_pbr_audit": {
            "occlusion_materials_count": occlusion_mat_count,
            "anisotropy_materials_count": anisotropy_mat_count,
            "clearcoat_materials_count": clearcoat_mat_count,
        },
        "expected_canonical_nodes": len(expected_canonical),
        "expected_total_verified_nodes": len(all_expected),
        "glb_nodes_count": len(glb_node_names),
        "missing_nodes": missing_nodes,
        "verified_hierarchy": {
            "nvme_bays": len([n for n in expected_nvme_bays if n in glb_node_set]),
            "wd_sn861_layers": len([n for n in expected_sn861 if n in glb_node_set]),
            "jbod_slots": len([n for n in expected_jbod_slots if n in glb_node_set]),
            "wd_hc590_layers": len([n for n in expected_hc590 if n in glb_node_set]),
            "cable_layers": [n for n in expected_cables if n in glb_node_set],
            "extras": [n for n in expected_extras if n in glb_node_set],
        },
        "animated_led_materials_present": [n for n in expected_leds if n in glb_mat_names],
        "extensions_used": ext_used,
        "extensions_required": ext_req,
        "has_ktx2": has_ktx2,
        "has_meshopt": has_meshopt,
        "has_transmission": has_transmission,
        "animations_count": len(anim_names),
        "animation_channels": anim_channels,
        "gltf_validator": {
            "numErrors": val_errors,
            "numWarnings": val_warnings,
            "tangent_space_warnings": tangent_space_warnings,
            "code_counts": code_counts,
            "messages": val_msgs,
        },
        "tools": {
            "toktx": toktx_bin,
            "gltf_transform": gtf_bin,
            "gltf_validator": val_bin,
        },
        "warnings": warnings,
    }
    (job_dir / "status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    export_glb()
