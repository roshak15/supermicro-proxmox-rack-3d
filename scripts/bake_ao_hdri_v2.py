"""M18 v2 Colab GPU Cycles Ambient Occlusion Baker & ORM Compositor.

Runs exclusively inside Google Colab (NVIDIA A100/L4 OPTIX) during `build_master_scene.py`.
Bakes real 3D Cycles contact shadows (AO) onto unique-UV hero surfaces (primarily
`SM_Motherboard_H13SSW` top face & `SM_Top_Cover` underside/decal) and composites them
into the Red channel (`Occlusion`) of the corresponding packed ORM map so Three.js
receives physically accurate glTF 2.0 `occlusionTexture` (`aoMap`) without hangs.

Includes a strict fast fallback: if GPU Cycles is unavailable or any exception occurs,
the rich procedural contact-shadow AO already generated in `textures_pbr.py` is preserved.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import numpy as np


def _configure_fast_bake_cycles(scene, samples: int = 32) -> str:
    import bpy

    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(samples)
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 0
    scene.cycles.transmission_bounces = 0
    scene.cycles.volume_bounces = 0
    scene.render.bake.margin = 4
    scene.render.bake.use_clear = True

    backend = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpu_devs = [d for d in prefs.devices if d.type == dev_type]
                if gpu_devs:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    scene.cycles.device = "GPU"
                    backend = f"GPU:{dev_type}"
                    break
            except Exception:
                continue
    except Exception:
        pass
    return backend


def _bake_single_mesh_ao_to_orm(
    obj_name: str,
    mat_name: str,
    orm_img_path: Path,
    res_px: int = 1024,
    blend_weight: float = 0.48,
) -> dict:
    """Bake Cycles AO on obj_name and composite into R channel of orm_img_path."""
    import bpy
    from PIL import Image

    obj = bpy.data.objects.get(obj_name)
    mat = bpy.data.materials.get(mat_name)
    if obj is None or obj.type != "MESH" or mat is None or not orm_img_path.exists():
        return {"obj": obj_name, "status": "skipped", "reason": "missing_obj_or_orm"}

    t0 = time.time()
    bake_img = bpy.data.images.new(f"_tmp_ao_{obj_name}", width=res_px, height=res_px, alpha=False)
    try:
        bake_img.colorspace_settings.name = "Non-Color"
    except Exception:
        pass

    nt = mat.node_tree
    temp_node = nt.nodes.new("ShaderNodeTexImage")
    temp_node.image = bake_img
    temp_node.location = (-720, -480)

    # Set active selection & active image node ONLY on target material
    for n in nt.nodes:
        n.select = False
    temp_node.select = True
    nt.nodes.active = temp_node

    # Make sure obj is selected and active in Frame 1 assembled pose
    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    try:
        bpy.ops.object.bake(type="AO", margin=4, use_clear=True)
        raw_px = np.array(bake_img.pixels[:], dtype=np.float32).reshape((res_px, res_px, 4))
        # Flip vertically (Blender bottom-left -> PIL top-left) and extract grayscale AO
        ao_baked = np.flipud(raw_px[..., 0])
        ao_baked = np.clip(ao_baked, 0.28, 1.0)

        # Load existing procedural ORM map and blend baked Cycles AO into R channel
        orm_im = Image.open(orm_img_path).convert("RGB")
        ow, oh = orm_im.size
        orm_arr = np.asarray(orm_im, dtype=np.float32) / 255.0
        ao_pil = Image.fromarray(np.clip(ao_baked * 255.0, 0, 255).astype(np.uint8), mode="L")
        if (res_px, res_px) != (ow, oh):
            ao_pil = ao_pil.resize((ow, oh), Image.BILINEAR)
        ao_hi = np.asarray(ao_pil, dtype=np.float32) / 255.0

        # Preserve deep procedural contact footprints while enriching with real 3D Cycles shadows
        ao_proc = orm_arr[..., 0]
        ao_merged = np.clip(
            ao_proc * (1.0 - blend_weight) + np.minimum(ao_proc, ao_hi) * blend_weight,
            0.25,
            1.0,
        )
        orm_arr[..., 0] = ao_merged
        Image.fromarray(np.clip(orm_arr * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
            orm_img_path, optimize=True
        )

        # Reload updated ORM image inside Blender so packed .blend & GLB use the baked AO
        for img in bpy.data.images:
            if img.filepath and Path(bpy.path.abspath(img.filepath)).name == orm_img_path.name:
                img.reload()
                try:
                    img.pack()
                except Exception:
                    pass

        return {
            "obj": obj_name,
            "status": "baked",
            "res_px": res_px,
            "orm_file": orm_img_path.name,
            "ao_min": round(float(ao_merged.min()), 3),
            "ao_mean": round(float(ao_merged.mean()), 3),
            "duration_sec": round(time.time() - t0, 2),
        }
    finally:
        try:
            nt.nodes.remove(temp_node)
        except Exception:
            pass
        try:
            bpy.data.images.remove(bake_img)
        except Exception:
            pass


def bake_hero_ao_into_orm(
    tex_dir: Path | str = "/content/sm_build/textures",
    samples: int = 32,
    enabled: bool = True,
) -> dict:
    """Optionally bake real 3D Cycles AO on Colab GPU into unique-UV hero ORM maps.

    Controlled by `enabled` and env var `SM_BAKE_AO` (default enabled on GPU; skips cleanly on CPU
    so builds never stall and always fall back to the rich procedural ORM contact shadows).
    """
    t0 = time.time()
    if not enabled or os.environ.get("SM_BAKE_AO", "1").strip() in ("0", "false", "no"):
        return {"status": "skipped", "reason": "disabled", "duration_sec": 0.0}

    try:
        import bpy
    except ImportError:
        return {"status": "skipped", "reason": "no_bpy", "duration_sec": 0.0}

    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()

    backend = _configure_fast_bake_cycles(scene, samples=samples)
    if not backend.startswith("GPU:"):
        return {
            "status": "fallback_procedural",
            "backend": backend,
            "reason": "cpu_only_fast_fallback",
            "duration_sec": round(time.time() - t0, 2),
        }

    # Hide SM_Top_Cover temporarily during motherboard AO bake so H13SSW sees realistic ambient light
    # while keeping CPU/DIMMs/VRM/fans/risers visible to cast real 3D contact shadows onto the PCB!
    top_cover = bpy.data.objects.get("SM_Top_Cover")
    prev_hide = top_cover.hide_render if top_cover else False
    if top_cover:
        top_cover.hide_render = True

    results = []
    try:
        tdir = Path(tex_dir)
        # Hero target 1: SM_Motherboard_H13SSW (1:1 unique top-face UV [0,1] -> h13ssw_pcb_rm.png!)
        results.append(
            _bake_single_mesh_ao_to_orm(
                obj_name="SM_Motherboard_H13SSW",
                mat_name="Mat_PCB_H13SSW",
                orm_img_path=tdir / "h13ssw_pcb_rm.png",
                res_px=1024,
                blend_weight=0.48,
            )
        )
    except Exception as exc:
        return {
            "status": "fallback_procedural",
            "backend": backend,
            "error": str(exc)[:300],
            "duration_sec": round(time.time() - t0, 2),
        }
    finally:
        if top_cover:
            top_cover.hide_render = prev_hide

    return {
        "status": "ok",
        "backend": backend,
        "samples": samples,
        "bakes": results,
        "duration_sec": round(time.time() - t0, 2),
    }
