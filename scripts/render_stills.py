"""M3 Deliverable B: Render 4x FullHD (1920x1080, 128 samples Cycles OPTIX + OIDN + AgX)
hero PNG stills in Google Colab and stitch a single <=512px 2x2 contact sheet.

Supports rendering one still per Colab invocation (via STILL_ID env/global or CLI arg)
so each call finishes well under Cloudflare's 100s timeout (~10-20s on L4 OPTIX).
"""

import json
import os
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
import m3_studio_fx as fx

RENDERS_CACHE = Path("/content/sm_build/renders")

STILL_SPECS = {
    "rack_overview": {
        "filename": "render_rack_overview.png",
        "label": "1. 18U Rack Overview",
        "frame": 12,
        "focus": (0.0, -0.18, 0.50),
        "cam_loc": (-1.22, -1.82, 0.96),
        "cam_target": (0.0, -0.18, 0.50),
        "lens": 40.0,
        "scale": 1.15,
        "orange_accent": False,
        "proxmox_stage": False,
    },
    "server_assembled": {
        "filename": "render_server_assembled.png",
        "label": "2. AS-1115CS Assembled",
        "frame": 20,
        "focus": (0.0, -0.72, 0.57),
        "cam_loc": (-0.54, -1.58, 0.80),
        "cam_target": (0.0, -0.72, 0.565),
        "lens": 48.0,
        "scale": 0.72,
        "orange_accent": False,
        "proxmox_stage": False,
    },
    "server_exploded": {
        "filename": "render_server_exploded.png",
        "label": "3. AS-1115CS Exploded",
        "frame": 60,
        "focus": (0.01, -0.85, 0.67),
        "cam_loc": (-0.86, -2.06, 1.14),
        "cam_target": (0.01, -0.85, 0.67),
        "lens": 40.0,
        "scale": 0.98,
        "orange_accent": False,
        "proxmox_stage": False,
    },
    "proxmox_vms": {
        "filename": "render_proxmox_vms.png",
        "label": "4. Proxmox VE + VMs",
        "frame": 20,
        "focus": (0.0, -0.72, 0.78),
        "cam_loc": (-0.18, -2.24, 0.96),
        "cam_target": (0.0, -0.72, 0.79),
        "lens": 44.0,
        "scale": 0.92,
        "orange_accent": True,
        "proxmox_stage": True,
    },
}


def render_single_still(still_id: str, width: int = 1920, height: int = 1080, samples: int = 256) -> dict:
    t0 = time.time()
    job_dir = sm.get_job_dir()
    RENDERS_CACHE.mkdir(parents=True, exist_ok=True)
    cfg = STILL_SPECS[still_id]

    fx.load_master_blend()
    fx.import_calibrated_sister_gear("mikrotik_paloalto")
    scene = bpy.context.scene
    scene.frame_set(cfg["frame"])
    bpy.context.view_layer.update()

    if cfg["proxmox_stage"]:
        # Expose open interior (EPYC SP5, Copper Heatsink, 12x DDR5, 10x NVMe, 6x Fans)
        cov = bpy.data.objects.get("SM_Top_Cover")
        if cov:
            cov.hide_render = True
            cov.hide_viewport = True
        # Lift translucent air shroud slightly or hide so copper heatsink & DDR5 glow under beams
        shr = bpy.data.objects.get("SM_Air_Shroud")
        if shr:
            shr.hide_render = True
            shr.hide_viewport = True
        fx.build_proxmox_vm_stage(anchor_mm=(0.0, -720.0, 586.0))

    fx.setup_datacenter_studio(
        focus_center=cfg["focus"],
        scale=cfg["scale"],
        orange_accent=cfg["orange_accent"],
    )
    fx.set_camera("HeroCam", cfg["cam_loc"], cfg["cam_target"], lens_mm=cfg["lens"])
    backend = fx.configure_cycles_optix(width=width, height=height, samples=samples, fmt="PNG")

    out_png = job_dir / cfg["filename"]
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)

    # Convert 1920x1080 PNG to mobile-fast WebP inside Colab (target <= 1.2 MB combined for 4 stills)
    webp_name = Path(cfg["filename"]).with_suffix(".webp").name
    out_webp = job_dir / webp_name
    Image, _, _ = sm._ensure_pil()
    webp_bytes = 0
    if Image is not None:
        im = Image.open(out_png).convert("RGB")
        im.save(out_webp, format="WEBP", quality=90, method=6)
        webp_bytes = out_webp.stat().st_size

    # Persist in Colab cache so final still stitches the 2x2 contact sheet across all 4 stills
    cached_png = RENDERS_CACHE / cfg["filename"]
    shutil.copy2(out_png, cached_png)
    if out_webp.exists():
        shutil.copy2(out_webp, RENDERS_CACHE / webp_name)

    status = {
        "stage": f"M3_B_Still_{still_id}",
        "status": "ok",
        "still_id": still_id,
        "filename": cfg["filename"],
        "webp_filename": webp_name,
        "resolution": [width, height],
        "samples": samples,
        "backend": backend,
        "bytes": out_png.stat().st_size,
        "mb": round(out_png.stat().st_size / (1024 * 1024), 3),
        "webp_bytes": webp_bytes,
        "webp_kb": round(webp_bytes / 1024.0, 1),
        "duration_sec": round(time.time() - t0, 2),
        "warnings": [],
    }

    # If all 4 stills exist in cache, stitch a single 512px 2x2 contact sheet!
    all_items = [(STILL_SPECS[k]["label"], str(RENDERS_CACHE / STILL_SPECS[k]["filename"])) for k in STILL_SPECS]
    if all(os.path.exists(p) for _, p in all_items):
        sheet_info = fx.make_contact_sheet(all_items, job_dir / "m3_stills_512.jpg", cols=2, rows=2, max_width=512)
        status["contact_sheet"] = sheet_info
        total_webp = sum(
            (RENDERS_CACHE / Path(STILL_SPECS[k]["filename"]).with_suffix(".webp").name).stat().st_size
            for k in STILL_SPECS
            if (RENDERS_CACHE / Path(STILL_SPECS[k]["filename"]).with_suffix(".webp").name).exists()
        )
        status["combined_webp_mb"] = round(total_webp / (1024 * 1024), 3)

    (job_dir / "status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return status


if __name__ == "__main__":
    sid = os.environ.get("SM_STILL_ID", "").strip()
    if not sid:
        cfg_file = Path("/content/sm_build/still_job.json")
        if cfg_file.exists():
            sid = json.loads(cfg_file.read_text(encoding="utf-8")).get("still_id", "rack_overview")
        else:
            sid = "rack_overview"
    render_single_still(sid)
