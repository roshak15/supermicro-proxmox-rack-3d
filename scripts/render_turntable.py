"""M3 Deliverable C: Render 72-frame (24 fps, 3.0s seamless loop, 1280x720, 32-sample
Cycles OPTIX + OIDN + AgX) 360-degree turntable MP4 in safe chunks on Google Colab,
plus a 4-angle (0, 90, 180, 270 deg) <=512px contact strip.
"""

import json
import math
import os
import shutil
import subprocess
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

FRAMES_DIR = Path("/content/sm_build/turntable_frames")


def run_turntable_chunk(
    start_idx: int = 0,
    end_idx: int = 72,
    total_frames: int = 72,
    fps: int = 24,
    width: int = 1280,
    height: int = 720,
    samples: int = 32,
    encode: bool = True,
) -> dict:
    t0 = time.time()
    job_dir = sm.get_job_dir()
    if start_idx == 0 and FRAMES_DIR.exists():
        shutil.rmtree(FRAMES_DIR, ignore_errors=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)

    fx.load_master_blend()
    fx.import_calibrated_sister_gear("mikrotik_paloalto")
    scene = bpy.context.scene
    # Set exploded slid-out pose (Frame 60) so 360 orbit showcases full rack + exploded AS-1115CS-TNR
    scene.frame_set(60)
    bpy.context.view_layer.update()

    target = Vector((0.0, -0.46, 0.62))
    fx.setup_datacenter_studio(focus_center=target, scale=1.18, orange_accent=False)
    backend = fx.configure_cycles_optix(width=width, height=height, samples=samples, fmt="JPEG", quality=95)

    cam_obj = fx.set_camera("HeroCam", (0.0, -2.5, 1.05), target, lens_mm=38.0)

    radius = 2.08
    cam_z = 1.04
    base_angle = math.radians(-125.0)

    rendered = 0
    for i in range(start_idx, end_idx):
        out_frame = FRAMES_DIR / f"frame_{i:04d}.jpg"
        if start_idx > 0 and out_frame.exists() and out_frame.stat().st_size > 2000:
            continue
        ang = base_angle + (2.0 * math.pi * i / total_frames)
        cam_pos = Vector((
            target.x + radius * math.cos(ang),
            target.y + radius * math.sin(ang),
            cam_z,
        ))
        cam_obj.location = cam_pos
        cam_obj.rotation_euler = (target - cam_pos).normalized().to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()

        scene.render.filepath = str(out_frame)
        bpy.ops.render.render(write_still=True)
        rendered += 1

    status = {
        "stage": "M3_C_Turntable",
        "status": "ok",
        "chunk": [start_idx, end_idx],
        "frames_rendered": rendered,
        "resolution": [width, height],
        "samples": samples,
        "backend": backend,
        "duration_sec": round(time.time() - t0, 2),
        "warnings": [],
    }

    if encode:
        mp4_out = job_dir / "turntable_360.mp4"
        cmd = [
            "ffmpeg", "-y",
            "-framerate", str(fps),
            "-i", str(FRAMES_DIR / "frame_%04d.jpg"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "18",
            "-preset", "medium",
            "-movflags", "+faststart",
            str(mp4_out),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed:\n{proc.stderr[-1500:]}")

        shutil.copy2(mp4_out, Path("/content/sm_build/turntable_360.mp4"))
        mp4_bytes = mp4_out.stat().st_size
        status["mp4_bytes"] = mp4_bytes
        status["mp4_mb"] = round(mp4_bytes / (1024 * 1024), 3)

        # Build 4-angle (0, 90, 180, 270 deg) 512x288 contact strip
        strip_items = [
            ("0 deg", str(FRAMES_DIR / "frame_0000.jpg")),
            ("90 deg", str(FRAMES_DIR / "frame_0018.jpg")),
            ("180 deg", str(FRAMES_DIR / "frame_0036.jpg")),
            ("270 deg", str(FRAMES_DIR / "frame_0054.jpg")),
        ]
        strip_info = fx.make_contact_sheet(strip_items, job_dir / "m3_turntable_strip_512.jpg", cols=2, rows=2, max_width=512)
        status["contact_strip"] = strip_info

    (job_dir / "status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return status


if __name__ == "__main__":
    cfg_path = Path("/content/sm_build/turntable_job.json")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    run_turntable_chunk(
        start_idx=int(cfg.get("start", 0)),
        end_idx=int(cfg.get("end", 72)),
        total_frames=int(cfg.get("total_frames", 72)),
        fps=int(cfg.get("fps", 24)),
        width=int(cfg.get("width", 1280)),
        height=int(cfg.get("height", 720)),
        samples=int(cfg.get("samples", 32)),
        encode=bool(cfg.get("encode", True)),
    )
