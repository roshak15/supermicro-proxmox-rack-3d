"""M3 Deliverable A: Export mobile-optimized Draco-compressed GLB from master .blend.

Runs exclusively in Google Colab Blender 4.5 LTS via scripts/colab_task.py.
Verifies:
- Zero KHR_materials_transmission extensions (glb_safe=True)
- KHR_draco_mesh_compression enabled (level 6)
- All 18 interactive GLB nodes + PVE1_SlideRoot present in exported glTF JSON chunk
- Animations exported cleanly (Frame 1..60 slide-out + explode)
- Total tris <= 300,000 and GLB size <= 8.0 MB
"""

import json
import struct
import sys
import time
from pathlib import Path

import bpy

if "/content/sm_build" not in sys.path:
    sys.path.insert(0, "/content/sm_build")
if "__file__" in globals():
    _here = str(Path(__file__).resolve().parent)
    if _here not in sys.path:
        sys.path.insert(0, _here)

import sm_materials as sm
import m3_studio_fx as fx


def _inspect_glb_json(glb_path: Path) -> dict:
    data = glb_path.read_bytes()
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise RuntimeError(f"Invalid GLB magic: {magic!r}")
    chunk_len, chunk_type = struct.unpack_from("<I4s", data, 12)
    if chunk_type != b"JSON":
        raise RuntimeError(f"Expected JSON chunk, got {chunk_type!r}")
    return json.loads(data[20 : 20 + chunk_len].decode("utf-8"))


def export_glb() -> None:
    t0 = time.time()
    job_dir = sm.get_job_dir()
    spec = fx.load_master_blend()

    # Remove any preview/studio helper cameras, lights, floors so GLB contains ONLY rack + server nodes
    keep_names = {"PVE1_SlideRoot"} | {c["glb_node"] for c in spec["components"]}
    for obj in list(bpy.data.objects):
        if obj.name not in keep_names:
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

    # Count total triangles in exported meshes
    total_tris = 0
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            obj.data.calc_loop_triangles()
            total_tris += len(obj.data.loop_triangles)

    # Ensure Frame 1 is active for clean default resting pose in Three.js
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 60
    scene.frame_set(1)
    bpy.context.view_layer.update()

    out_glb = job_dir / "supermicro_rack_as1115cs.glb"
    colab_glb = Path("/content/sm_build/supermicro_rack_as1115cs.glb")

    # Export with Blender 4.5 LTS glTF 2.0 + Draco mesh compression
    export_kwargs = dict(
        filepath=str(out_glb),
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_animation_mode="SCENE",
        export_frame_range=True,
        export_frame_step=1,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_cameras=False,
        export_lights=False,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
    )
    bpy.ops.export_scene.gltf(**export_kwargs)

    colab_glb.write_bytes(out_glb.read_bytes())
    glb_bytes = out_glb.stat().st_size
    glb_mb = round(glb_bytes / (1024 * 1024), 3)

    # Parse exported GLB binary header + JSON chunk to hard-verify nodes, extensions, animations
    gltf = _inspect_glb_json(out_glb)
    glb_node_names = [n.get("name", "") for n in gltf.get("nodes", [])]
    expected_nodes = ["PVE1_SlideRoot"] + [c["glb_node"] for c in spec["components"]]
    missing_nodes = [n for n in expected_nodes if n not in glb_node_names]
    ext_used = gltf.get("extensionsUsed", [])
    has_transmission = "KHR_materials_transmission" in ext_used
    has_draco = "KHR_draco_mesh_compression" in ext_used
    anim_names = [a.get("name", "") for a in gltf.get("animations", [])]
    anim_channels = sum(len(a.get("channels", [])) for a in gltf.get("animations", []))

    qa = spec.get("qa_limits", {})
    warnings = []
    if missing_nodes:
        warnings.append(f"Missing GLB nodes: {missing_nodes}")
    if has_transmission:
        warnings.append("KHR_materials_transmission present in GLB!")
    if not has_draco:
        warnings.append("KHR_draco_mesh_compression missing from GLB!")
    if glb_mb > float(qa.get("max_glb_mb", 8.0)):
        warnings.append(f"GLB size {glb_mb} MB > limit {qa.get('max_glb_mb', 8.0)} MB")
    if total_tris > int(qa.get("max_tris", 300000)):
        warnings.append(f"total_tris {total_tris} > limit {qa.get('max_tris', 300000)}")
    if max_tex_px > int(qa.get("max_texture_px", 2048)):
        warnings.append(f"max_tex_px {max_tex_px} > limit {qa.get('max_texture_px', 2048)}")
    if anim_channels == 0:
        warnings.append("No animation channels exported in GLB!")

    status = {
        "stage": "M3_A_GLB_Export",
        "status": "ok" if not warnings else "err",
        "duration_sec": round(time.time() - t0, 2),
        "glb_path": str(out_glb),
        "glb_bytes": glb_bytes,
        "glb_mb": glb_mb,
        "total_tris": total_tris,
        "max_texture_px": max_tex_px,
        "expected_nodes_count": len(expected_nodes),
        "glb_nodes_count": len(glb_node_names),
        "missing_nodes": missing_nodes,
        "extensions_used": ext_used,
        "has_draco": has_draco,
        "has_transmission": has_transmission,
        "animations_count": len(anim_names),
        "animation_channels": anim_channels,
        "animation_names": anim_names,
        "warnings": warnings,
    }
    (job_dir / "status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    export_glb()
