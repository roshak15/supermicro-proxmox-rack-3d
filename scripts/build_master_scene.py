"""Batch 5: Master Scene Assembler for Supermicro AS-1115CS-TNR 19" Rack & Proxmox VE 3D.

Assembles all 18 uniquely named interactive GLB nodes from Batches 1-4:
  - Top-level rack nodes: Rack_Cabinet_18U, Rack_ToR_Switch_1U, Rack_Cluster_Nodes
  - PVE1_SlideRoot (U11) -> 15 SM_* sub-roots (SM_Chassis_Base .. SM_PSU_Redundant_2x)

Keyframes smooth 2-stage animation (24 fps, Frame 1..60):
  - Frame 1 : Seated inside 18U rack, assembled.
  - Frame 20: PVE1_SlideRoot slid forward (-Y) by pve1_slide_out_mm (580 mm).
  - Frame 60: All 15 SM_* parts exploded to explode_delta_mm (zero overlaps verified).

Saves compressed master .blend with packed textures to:
  - /content/sm_build/supermicro_master.blend
  - <job_dir>/Supermicro_AS1115CS_Proxmox_Rack.blend
Writes full-scene status.json + single <=512px exploded preview m2_b5_exploded_512.jpg.
"""

import json
import shutil
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

if "/content/sm_build" not in sys.path:
    sys.path.insert(0, "/content/sm_build")
if "__file__" in globals():
    _here = str(Path(__file__).resolve().parent)
    if _here not in sys.path:
        sys.path.insert(0, _here)

import sm_materials as sm
import parts_rack_chassis as b1
import parts_storage_cooling as b2
import parts_compute_mb as b3
import parts_io_power as b4


def _set_bezier_smooth(obj) -> None:
    if not obj.animation_data or not obj.animation_data.action:
        return
    act = obj.animation_data.action
    # Blender 4.4/4.5 compatible fcurve access (slotted actions or legacy action.fcurves)
    fcurves = []
    if hasattr(act, "fcurves") and act.fcurves:
        fcurves = list(act.fcurves)
    elif hasattr(act, "layers"):
        for layer in act.layers:
            for strip in getattr(layer, "strips", []):
                for cb in getattr(strip, "channelbags", []):
                    fcurves.extend(getattr(cb, "fcurves", []))
    for fc in fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def _world_aabb_mm(obj):
    pts = []
    for dm in sm._collect_mesh_descendants(obj):
        mw = dm.matrix_world
        for c in dm.bound_box:
            pts.append((mw @ Vector(c)) * 1000.0)
    if not pts:
        loc = obj.matrix_world.translation * 1000.0
        return (loc.x, loc.x, loc.y, loc.y, loc.z, loc.z)
    return (
        min(p.x for p in pts), max(p.x for p in pts),
        min(p.y for p in pts), max(p.y for p in pts),
        min(p.z for p in pts), max(p.z for p in pts),
    )


def _check_exploded_overlaps(sm_objs: list, rack_neighbors: list, margin_mm: float = 1.0) -> list:
    """Verify ZERO pairwise 3D AABB overlaps among all 15 SM_* parts & rack neighbors at Frame 60."""
    bpy.context.view_layer.update()
    boxes = {o.name: _world_aabb_mm(o) for o in sm_objs + rack_neighbors}
    overlaps = []

    sm_names = [o.name for o in sm_objs]
    for i in range(len(sm_names)):
        for j in range(i + 1, len(sm_names)):
            a, b = sm_names[i], sm_names[j]
            ax0, ax1, ay0, ay1, az0, az1 = boxes[a]
            bx0, bx1, by0, by1, bz0, bz1 = boxes[b]
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            oz = min(az1, bz1) - max(az0, bz0)
            if ox > margin_mm and oy > margin_mm and oz > margin_mm:
                overlaps.append({
                    "pair": [a, b],
                    "overlap_mm": [round(ox, 2), round(oy, 2), round(oz, 2)],
                })

    for a in sm_names:
        for b in [o.name for o in rack_neighbors]:
            ax0, ax1, ay0, ay1, az0, az1 = boxes[a]
            bx0, bx1, by0, by1, bz0, bz1 = boxes[b]
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            oz = min(az1, bz1) - max(az0, bz0)
            if ox > margin_mm and oy > margin_mm and oz > margin_mm:
                overlaps.append({
                    "pair": [a, b],
                    "overlap_mm": [round(ox, 2), round(oy, 2), round(oz, 2)],
                })
    return overlaps


def build_master_scene() -> None:
    t0 = time.time()
    job_dir = sm.get_job_dir()
    sm.clear_scene()
    spec = sm.load_spec()
    mats = sm.build_materials(glb_safe=True)

    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 60
    scene.frame_set(1)

    # Create PVE1_SlideRoot at exact U11 rack mounting origin
    pve1_origin_mm = Vector(spec["coordinate_convention"]["pve1_origin_in_rack_mm"])
    slide_out_mm = float(spec["coordinate_convention"].get("pve1_slide_out_mm", 580.0))

    pve1_root = bpy.data.objects.new("PVE1_SlideRoot", None)
    pve1_root.empty_display_type = "PLAIN_AXES"
    pve1_root.empty_display_size = 0.08
    pve1_root.location = pve1_origin_mm * sm.MM
    scene.collection.objects.link(pve1_root)

    # Assemble all 4 subassembly batches into one unified scene
    objs_b1 = b1.build_batch1(spec, mats, pve1_root=pve1_root)
    objs_b2 = b2.build_batch2(spec, mats, pve1_root=pve1_root)
    objs_b3 = b3.build_batch3(spec, mats, pve1_root=pve1_root)
    objs_b4 = b4.build_batch4(spec, mats, pve1_root=pve1_root)
    all_built = objs_b1 + objs_b2 + objs_b3 + objs_b4

    # Verify all 18 expected GLB nodes exist with exact unique names
    expected_nodes = [c["glb_node"] for c in spec["components"]]
    actual_names = [o.name for o in all_built]
    missing_nodes = [n for n in expected_nodes if n not in actual_names]
    duplicate_nodes = [n for n in set(actual_names) if actual_names.count(n) > 1]

    # Run Frame 1 assembled QA against spec.json BEFORE keyframing/exploding
    qa = sm.compute_batch_qa(all_built, spec, batch_name="M2_Batch5_Master_Scene", t0=t0)
    if missing_nodes:
        qa["warnings"].append(f"Missing GLB nodes: {missing_nodes}")
    if duplicate_nodes:
        qa["warnings"].append(f"Duplicate GLB nodes: {duplicate_nodes}")

    # Keyframe two-stage animation (Frame 1 -> Frame 20 Slide Out -> Frame 60 Explode)
    pve1_rest = pve1_origin_mm * sm.MM
    pve1_slid = (pve1_origin_mm + Vector((0.0, -slide_out_mm, 0.0))) * sm.MM

    pve1_root.location = pve1_rest
    pve1_root.keyframe_insert(data_path="location", frame=1)
    pve1_root.location = pve1_slid
    pve1_root.keyframe_insert(data_path="location", frame=20)
    pve1_root.location = pve1_slid
    pve1_root.keyframe_insert(data_path="location", frame=60)
    _set_bezier_smooth(pve1_root)

    spec_by_node = {c["glb_node"]: c for c in spec["components"]}
    sm_objs = [o for o in all_built if o.parent == pve1_root]
    rack_neighbors = []
    for o in all_built:
        if o.name in (
            "Rack_Patch_Panel_1U",
            "Rack_OOB_Switch_1U",
            "Rack_Blanking_Panels",
            "Rack_Cluster_Nodes",
            "Rack_JBOD_2U_12Bay",
            "Rack_UPS_2U",
            "Rack_PDU_A_0U",
            "Rack_PDU_B_0U",
        ):
            rack_neighbors.append(o)
        elif o.name == "Rack_Cabling":
            # Check physical overlap against each individual cable layer (not one giant hollow union AABB)
            for ch in o.children:
                if ch.type == "MESH":
                    rack_neighbors.append(ch)

    for obj in sm_objs:
        sp = spec_by_node[obj.name]
        base_loc = Vector(sp["local_pos_mm"]) * sm.MM
        delta_loc = Vector(sp["explode_delta_mm"]) * sm.MM

        obj.location = base_loc
        obj.keyframe_insert(data_path="location", frame=1)
        obj.keyframe_insert(data_path="location", frame=20)
        obj.location = base_loc + delta_loc
        obj.keyframe_insert(data_path="location", frame=60)
        _set_bezier_smooth(obj)

    # Evaluate Frame 60 and check ZERO exploded overlaps!
    scene.frame_set(60)
    overlaps = _check_exploded_overlaps(sm_objs, rack_neighbors, margin_mm=1.0)
    if overlaps:
        qa["warnings"].append(f"Exploded overlaps at Frame 60: {len(overlaps)}")

    # Render single <=512px exploded preview at Frame 60
    prev_info = sm.render_batch_preview(
        all_built,
        job_dir / "m2_b5_exploded_512.jpg",
        cam_dir=(-0.92, -1.08, 0.56),
        width=512,
        height=384,
        samples=48,
        lens_mm=38.0,
        dist_mult=2.20,
    )

    # Reset scene to Frame 1 (assembled) before optional GPU AO baking & saving canonical master .blend!
    scene.frame_set(1)
    bpy.context.view_layer.update()

    # Optional v2 Colab GPU Cycles AO bake into unique-UV hero ORM maps (fast procedural fallback if CPU)
    ao_bake_info = {"status": "skipped"}
    try:
        import bake_ao_hdri_v2 as bao
        ao_bake_info = bao.bake_hero_ao_into_orm(tex_dir=sm.TEX_DIR, samples=32, enabled=True)
    except Exception as exc:
        ao_bake_info = {"status": "fallback_procedural", "error": str(exc)[:240]}

    # Pack all procedural + baked textures inside the .blend
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass

    master_blend = Path("/content/sm_build/supermicro_master.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend), compress=True)
    job_blend = job_dir / "Supermicro_AS1115CS_Proxmox_Rack.blend"
    shutil.copy2(master_blend, job_blend)
    blend_bytes = job_blend.stat().st_size

    all_scene_names = sorted(o.name for o in bpy.data.objects if o.type in ("MESH", "EMPTY"))
    child_audit = {
        "nvme_bays": [n for n in all_scene_names if n.startswith("SM_NVMe_Bay_")],
        "wd_sn861_layers": [n for n in all_scene_names if n.startswith("WD_SN861_")],
        "jbod_slots": [n for n in all_scene_names if n.startswith("JBOD_LFF_Slot_")],
        "wd_hc590_layers": [n for n in all_scene_names if n.startswith("WD_HC590_")],
        "jbod_top_cover": "JBOD_Top_Cover" in all_scene_names,
        "blanking_u17": "Rack_Blanking_U17" in all_scene_names,
        "cable_layers": [n for n in all_scene_names if n.startswith("Cables_")],
    }

    qa.update({
        "status": "ok" if (not qa["warnings"] and not missing_nodes and not duplicate_nodes and not overlaps) else "warn",
        "duration_sec": round(time.time() - t0, 2),
        "expected_node_count": len(expected_nodes),
        "unique_nodes_verified": len(actual_names) == len(expected_nodes) and not missing_nodes and not duplicate_nodes,
        "total_scene_hierarchy_nodes": len(all_scene_names),
        "child_drive_nodes": child_audit,
        "ao_bake_v2": ao_bake_info,
        "animation_frames": {"start": 1, "slide_out_end": 20, "explode_end": 60, "fps": 24, "slide_out_mm": slide_out_mm},
        "exploded_overlaps_frame60": overlaps,
        "master_blend_colab": str(master_blend),
        "master_blend_mb": round(blend_bytes / (1024 * 1024), 3),
        "preview": prev_info,
    })
    (job_dir / "status.json").write_text(json.dumps(qa, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build_master_scene()
