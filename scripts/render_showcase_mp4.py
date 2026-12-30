"""M3 Deliverable D: 20-second (600 frames @ 30 fps, 1280x720, Cycles OPTIX + OIDN + AgX)
Educational Showcase MP4: Supermicro AS-1115CS-TNR & Proxmox VE Cluster Live Migration.

4 Continuous Acts with crisp Czech/English broadcast captions (LiberationSans/DejaVuSans):
  - Act 1 (f 1..150,   0-5s) : 19" 18U Datacenter Rack -> smooth slide-out of pve1 on rails
  - Act 2 (f 151..300, 5-10s): Top cover lifts -> full Exploded View (H13SSW, EPYC SP5, 12x DDR5, 10x NVMe, 6x Fans, 2x PSU, AIOM)
  - Act 3 (f 301..450, 10-15s): ONE SHARED HARDWARE POOL -> Proxmox VE + KVM/LXC slabs, #E57000 beams & 4 illuminated VM/LXC screens
  - Act 4 (f 451..600, 15-20s): PROXMOX CLUSTER LIVE MIGRATION -> glowing VM 101 payload moves pve1 -> ToR 25GbE -> pve2 (zero downtime)

Supports safe chunk rendering via /content/sm_build/showcase_job.json so every Colab HTTP
call finishes in ~25-45s (well under Cloudflare 100s timeout).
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

FRAMES_DIR = Path("/content/sm_build/showcase_frames")


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _lerp_vec(va, vb, t: float) -> Vector:
    a, b = Vector(va), Vector(vb)
    return a.lerp(b, t)


def _eval_polyline(pts: list, t: float) -> Vector:
    t = max(0.0, min(1.0, t))
    vecs = [Vector(p) for p in pts]
    segs = [((vecs[i + 1] - vecs[i]).length, vecs[i], vecs[i + 1]) for i in range(len(vecs) - 1)]
    total = sum(s[0] for s in segs)
    if total <= 1e-6:
        return vecs[0]
    target_d = t * total
    acc = 0.0
    for length, p0, p1 in segs:
        if acc + length >= target_d or length <= 1e-6:
            lt = (target_d - acc) / max(length, 1e-6)
            return p0.lerp(p1, max(0.0, min(1.0, lt)))
        acc += length
    return vecs[-1]


def _build_live_migration_fx(collection):
    """Build glowing fiber migration path (pve1 U11 -> ToR U16 -> pve2 U9) + glowing VM 101 payload cube."""
    mat_arc = sm._make_pbr(
        "Mat_LM_FiberArc", (0.95, 0.44, 0.03, 1.0), roughness=0.2,
        emission_color=(1.0, 0.46, 0.04, 1.0), emission_strength=4.5, alpha=0.85
    )
    mat_pkt = sm._make_pbr(
        "Mat_LM_Payload", (1.0, 0.55, 0.08, 1.0), roughness=0.15,
        emission_color=(1.0, 0.52, 0.05, 1.0), emission_strength=11.0
    )
    mat_ring = sm._make_pbr(
        "Mat_LM_ArrivalGreen", (0.12, 0.95, 0.42, 1.0), roughness=0.2,
        emission_color=(0.14, 1.0, 0.46, 1.0), emission_strength=8.0
    )
    mats_lm = {"arc": mat_arc, "pkt": mat_pkt, "ring": mat_ring}

    # Path in world millimeters: pve1 front-left AIOM/ear -> ToR 25GbE switch U16 -> pve2 U9!
    path_mm = [
        [-140.0, -405.0, 566.0],  # pve1 (U11)
        [-285.0, -435.0, 625.0],
        [-295.0, -435.0, 720.0],
        [-195.0, -410.0, 788.5],  # ToR 25GbE Switch (U16)
        [-60.0,  -415.0, 788.5],
        [120.0,  -410.0, 788.5],
        [275.0,  -435.0, 680.0],
        [275.0,  -435.0, 540.0],
        [140.0,  -405.0, 477.1],  # pve2 (U9)
    ]

    mb_arc = sm.MeshBuilder("LM_Fiber_Arc", [0.0, -420.0, 630.0], mats_lm)
    mb_arc.add_tube_path(path_mm, radius_mm=5.5, mat_key="arc", segments=10)
    o_arc = mb_arc.finalize(collection=collection)

    # Glowing VM 101 Payload package (bevelled glowing core + bright inner shell)
    mb_pkt = sm.MeshBuilder("LM_VM101_Payload", [0.0, 0.0, 0.0], mats_lm)
    mb_pkt.add_box([0.0, 0.0, 0.0], [52.0, 36.0, 36.0], "pkt", bevel_mm=4.0)
    o_pkt = mb_pkt.finalize(collection=collection)

    # Arrival confirmation pulse bar on pve2 front face
    mb_arr = sm.MeshBuilder("LM_PVE2_ArrivalPulse", [0.0, -404.0, 477.1], mats_lm)
    mb_arr.add_box([0.0, -404.0, 477.1], [440.0, 6.0, 46.0], "ring", bevel_mm=1.5)
    o_arr = mb_arr.finalize(collection=collection)

    return {
        "arc": o_arc,
        "pkt": o_pkt,
        "arrival": o_arr,
        "path_m": [Vector(p) * sm.MM for p in path_mm],
    }


def _apply_broadcast_caption(frame_png: Path, frame_idx: int, total_frames: int = 600) -> None:
    """Composite crisp anti-aliased Czech/English educational title overlay onto frame PNG."""
    Image, ImageDraw, ImageFont = sm._ensure_pil()
    if Image is None:
        return

    acts = [
        (1,   150, "AKT 1/4", "Supermicro AS-1115CS-TNR  •  19\" Datacentrový Rack (18U)",
         "1U A+ CloudDC Server (pve1 · U11) — výsuv na teleskopických pojezdech MCP-290-00063-0N"),
        (151, 300, "AKT 2/4", "Explodovaný pohled  •  H13SSW · AMD EPYC SP5 · 12× DDR5",
         "10× 2,5\" NVMe Gen5 · BPN-NVME5-LB16A-S10 · 6× FAN-0163L4 · 2× 860W Titanium PSU · Dual AIOM"),
        (301, 450, "AKT 3/4", "ONE SHARED HARDWARE POOL  •  Proxmox VE 8.3 (KVM + LXC)",
         "Sdílený hardware EPYC SP5 + DDR5 + NVMe Gen5 rozdělený do 4 izolovaných VM a kontejnerů"),
        (451, 600, "AKT 4/4", "PROXMOX CLUSTER  •  LIVE MIGRATION (0 ms výpadek)",
         "Živá migrace VM 101 (Windows Server 2025 DC01) přes ToR 25GbE: pve1 (U11) → pve2 (U9)"),
    ]
    act_tag, title, sub = "", "", ""
    alpha_k = 1.0
    for f0, f1, tag, t, s in acts:
        if f0 <= frame_idx <= f1:
            act_tag, title, sub = tag, t, s
            fade_in = min(1.0, (frame_idx - f0) / 14.0)
            fade_out = min(1.0, (f1 - frame_idx) / 12.0)
            alpha_k = max(0.0, min(fade_in, fade_out))
            break

    base = Image.open(frame_png).convert("RGBA")
    W, H = base.size
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(overlay)

    # Prefer LiberationSans-Bold or DejaVuSans-Bold (both support full Czech diacritics!)
    f_title = sm._get_font(ImageFont, 27)
    f_sub = sm._get_font(ImageFont, 18)
    f_badge = sm._get_font(ImageFont, 15)

    # Lower-third glass bar
    bar_h = 88
    y0 = H - bar_h - 18
    x0, x1 = 26, W - 26
    bg_a = int(198 * alpha_k)
    fg_a = int(255 * alpha_k)
    accent_a = int(245 * alpha_k)

    dr.rounded_rectangle([x0, y0, x1, y0 + bar_h], radius=12, fill=(10, 15, 24, bg_a), outline=(58, 78, 108, int(150 * alpha_k)), width=2)
    # Proxmox Orange left vertical bar (#E57000)
    dr.rounded_rectangle([x0 + 10, y0 + 12, x0 + 18, y0 + bar_h - 12], radius=4, fill=(229, 112, 0, accent_a))
    # Act pill badge on top-right of bar
    dr.rounded_rectangle([x1 - 108, y0 + 12, x1 - 16, y0 + 38], radius=6, fill=(229, 112, 0, int(215 * alpha_k)))
    dr.text((x1 - 96, y0 + 16), act_tag, fill=(255, 255, 255, fg_a), font=f_badge)

    dr.text((x0 + 32, y0 + 14), title, fill=(246, 250, 255, fg_a), font=f_title)
    dr.text((x0 + 32, y0 + 50), sub, fill=(168, 206, 242, fg_a), font=f_sub)

    # Subtle bottom timeline progress line across entire 20s video
    prog_w = int((x1 - x0 - 24) * (frame_idx / float(total_frames)))
    dr.rectangle([x0 + 12, y0 + bar_h - 5, x1 - 12, y0 + bar_h - 2], fill=(45, 58, 78, int(160 * alpha_k)))
    dr.rectangle([x0 + 12, y0 + bar_h - 5, x0 + 12 + prog_w, y0 + bar_h - 2], fill=(229, 112, 0, accent_a))

    comp = Image.alpha_composite(base, overlay).convert("RGB")
    comp.save(frame_png, format="JPEG", quality=94)


def run_showcase_chunk(
    start_frame: int = 1,
    end_frame: int = 600,
    total_frames: int = 600,
    fps: int = 30,
    width: int = 1280,
    height: int = 720,
    samples: int = 24,
    encode: bool = False,
) -> dict:
    t0 = time.time()
    job_dir = sm.get_job_dir()
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)

    spec = fx.load_master_blend()
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()

    # Clear keyframe actions on PVE1_SlideRoot & SM_* so our procedural 4-act director controls every frame smoothly!
    pve1_root = bpy.data.objects["PVE1_SlideRoot"]
    pve1_root.animation_data_clear()
    spec_by_node = {c["glb_node"]: c for c in spec["components"]}
    sm_objs = {}
    for c in spec["components"]:
        if c["parent_frame"] == "pve1":
            o = bpy.data.objects[c["glb_node"]]
            o.animation_data_clear()
            sm_objs[c["glb_node"]] = (
                o,
                Vector(c["local_pos_mm"]) * sm.MM,
                Vector(c["explode_delta_mm"]) * sm.MM,
            )

    pve1_rest = Vector(spec["coordinate_convention"]["pve1_origin_in_rack_mm"]) * sm.MM
    slide_out_m = float(spec["coordinate_convention"].get("pve1_slide_out_mm", 630.0)) * sm.MM

    # Build Proxmox Virtualization Stage (used in Act 3) & Live Migration FX (used in Act 4)
    pve_stage = fx.build_proxmox_vm_stage(anchor_mm=(0.0, -720.0, 586.0))
    lm_fx = _build_live_migration_fx(scene.collection)

    fx.setup_datacenter_studio(focus_center=(0.0, -0.45, 0.58), scale=1.15, orange_accent=True)
    backend = fx.configure_cycles_optix(width=width, height=height, samples=samples, fmt="JPEG", quality=95)
    cam_obj = fx.set_camera("HeroCam", (-1.3, -1.9, 0.95), (0.0, -0.2, 0.52), lens_mm=40.0)
    orange_light = bpy.data.objects.get("Studio_ProxmoxOrange")

    def _set_stage_visibility(show: bool, scale_z: float = 1.0, z_drop: float = 0.0) -> None:
        pve_stage["root"].location = Vector((0.0, -0.720, 0.586 - z_drop))
        pve_stage["root"].scale = Vector((1.0, 1.0, max(scale_z, 0.001)))
        for obj in [pve_stage["slab1"], pve_stage["slab2"], pve_stage["beams"]] + pve_stage["screens"]:
            obj.hide_render = not show
            obj.hide_viewport = not show

    def _set_lm_visibility(show_arc: bool, show_pkt: bool, show_arr: bool) -> None:
        lm_fx["arc"].hide_render = not show_arc
        lm_fx["arc"].hide_viewport = not show_arc
        lm_fx["pkt"].hide_render = not show_pkt
        lm_fx["pkt"].hide_viewport = not show_pkt
        lm_fx["arrival"].hide_render = not show_arr
        lm_fx["arrival"].hide_viewport = not show_arr

    rendered = 0
    for f in range(start_frame, end_frame + 1):
        # Reset defaults
        slide_k = 0.0
        explode_k = 0.0
        hide_cover = False
        hide_shroud = False
        _set_stage_visibility(False)
        _set_lm_visibility(False, False, False)
        if orange_light:
            orange_light.data.energy = 15.0

        # ---- ACT 1 (f 1..150): 18U Rack -> smooth push-in & slide-out of pve1 ----
        if f <= 150:
            t_act = (f - 1) / 149.0
            slide_k = _smoothstep((f - 35) / 100.0)
            cam_loc = _lerp_vec((-1.32, -1.92, 0.98), (-0.72, -1.78, 0.88), _smoothstep(t_act))
            cam_tgt = _lerp_vec((0.0, -0.15, 0.50), (0.0, -0.72, 0.58), _smoothstep(t_act))
            cam_obj.data.lens = _lerp(38.0, 44.0, _smoothstep(t_act))

        # ---- ACT 2 (f 151..300): Top Cover lifts -> full Exploded View sweep ----
        elif f <= 300:
            slide_k = 1.0
            t_act = (f - 151) / 149.0
            explode_k = _smoothstep((f - 155) / 95.0)
            # Graceful orbit sweep from front-left 3/4 to front-right 3/4 showcasing all 15 SM_* parts
            ang = _lerp(math.radians(-116.0), math.radians(-62.0), _smoothstep(t_act))
            r_cam = _lerp(1.18, 1.30, _smoothstep(t_act))
            cam_tgt = _lerp_vec((0.0, -0.74, 0.62), (0.02, -0.82, 0.69), _smoothstep(t_act))
            cam_loc = Vector((cam_tgt.x + r_cam * math.cos(ang), cam_tgt.y + r_cam * math.sin(ang), _lerp(0.90, 1.08, _smoothstep(t_act))))
            cam_obj.data.lens = 42.0

        # ---- ACT 3 (f 301..450): ONE SHARED HARDWARE POOL -> Proxmox VE + KVM/LXC + 4 Screens ----
        elif f <= 450:
            slide_k = 1.0
            t_act = (f - 301) / 149.0
            # Re-seat hardware smoothly into open-top inspection state while top cover/shroud hide cleanly
            explode_k = 1.0 - _smoothstep((f - 301) / 42.0)
            if f >= 325:
                hide_cover = True
                hide_shroud = True
            # Raise Proxmox Virtualization Stage cleanly from f=330..390
            if f >= 330:
                vk = _smoothstep((f - 330) / 55.0)
                _set_stage_visibility(True, scale_z=max(0.05, vk), z_drop=(1.0 - vk) * 0.14)
                if orange_light:
                    orange_light.data.energy = 115.0 * vk
            cam_loc = _lerp_vec((0.45, -1.96, 1.04), (-0.18, -2.06, 0.93), _smoothstep(min(1.0, (f - 301) / 85.0)))
            cam_tgt = _lerp_vec((0.02, -0.80, 0.69), (0.0, -0.72, 0.79), _smoothstep(min(1.0, (f - 301) / 85.0)))
            # Subtle slow cinematic drift once deployed (f 390..450)
            if f > 390:
                dk = (f - 390) / 60.0
                cam_loc.x += math.sin(dk * math.pi * 0.6) * 0.16
            cam_obj.data.lens = 44.0

        # ---- ACT 4 (f 451..600): PROXMOX CLUSTER LIVE MIGRATION (pve1 -> ToR -> pve2) ----
        else:
            t_act = (f - 451) / 149.0
            # Slide pve1 smoothly back into U11 rack slot while camera pulls back to full 3-node cluster view
            slide_k = 1.0 - _smoothstep((f - 451) / 48.0)
            explode_k = 0.0
            if f < 478:
                vk = 1.0 - _smoothstep((f - 451) / 26.0)
                hide_cover = (f < 472)
                hide_shroud = (f < 472)
                _set_stage_visibility(vk > 0.05, scale_z=max(0.05, vk), z_drop=(1.0 - vk) * 0.12)

            cam_loc = _lerp_vec((-0.08, -2.04, 0.92), (-1.10, -2.02, 0.90), _smoothstep(min(1.0, (f - 451) / 55.0)))
            cam_tgt = _lerp_vec((0.0, -0.72, 0.78), (0.0, -0.22, 0.56), _smoothstep(min(1.0, (f - 451) / 55.0)))
            cam_obj.data.lens = _lerp(44.0, 39.0, _smoothstep(min(1.0, (f - 451) / 55.0)))

            # Live Migration glowing fiber arc & VM 101 payload traveling pve1 -> ToR U16 -> pve2 U9!
            if f >= 492:
                mig_t = _smoothstep((f - 498) / 80.0)
                show_arr = (f >= 574) and (((f - 574) // 4) % 2 == 0 or f >= 584)
                _set_lm_visibility(show_arc=True, show_pkt=(f <= 586), show_arr=show_arr)
                lm_fx["pkt"].location = _eval_polyline(lm_fx["path_m"], mig_t)
                lm_fx["pkt"].rotation_euler = (0.0, 0.0, mig_t * math.pi * 4.0)
                if orange_light:
                    orange_light.data.energy = 85.0

        # Apply slide-out & explosion transforms
        pve1_root.location = pve1_rest + Vector((0.0, -slide_out_m * slide_k, 0.0))
        for name, (o, base_loc, delta_loc) in sm_objs.items():
            o.location = base_loc + delta_loc * explode_k
            if name == "SM_Top_Cover":
                o.hide_render = hide_cover
                o.hide_viewport = hide_cover
            elif name == "SM_Air_Shroud":
                o.hide_render = hide_shroud
                o.hide_viewport = hide_shroud

        cam_obj.location = cam_loc
        cam_obj.rotation_euler = (cam_tgt - cam_loc).normalized().to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()

        out_frame = FRAMES_DIR / f"frame_{f:04d}.jpg"
        if out_frame.exists() and out_frame.stat().st_size > 2000:
            continue
        scene.render.filepath = str(out_frame)
        bpy.ops.render.render(write_still=True)
        _apply_broadcast_caption(out_frame, f, total_frames=total_frames)
        rendered += 1

    status = {
        "stage": "M3_D_Showcase_MP4",
        "status": "ok",
        "chunk": [start_frame, end_frame],
        "frames_rendered": rendered,
        "resolution": [width, height],
        "samples": samples,
        "backend": backend,
        "duration_sec": round(time.time() - t0, 2),
        "warnings": [],
    }

    if encode:
        mp4_out = job_dir / "proxmox_supermicro_showcase.mp4"
        cmd = [
            "ffmpeg", "-y",
            "-framerate", str(fps),
            "-start_number", "1",
            "-i", str(FRAMES_DIR / "frame_%04d.jpg"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "22",
            "-preset", "medium",
            "-movflags", "+faststart",
            str(mp4_out),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg showcase encode failed:\n{proc.stderr[-1500:]}")

        shutil.copy2(mp4_out, Path("/content/sm_build/proxmox_supermicro_showcase.mp4"))
        mp4_bytes = mp4_out.stat().st_size
        status["mp4_bytes"] = mp4_bytes
        status["mp4_mb"] = round(mp4_bytes / (1024 * 1024), 3)

        # Build 3x2 keyframe contact strip <=512px (f=60, 180, 270, 360, 450, 560)
        kf_items = [
            ("f60 Act1",  str(FRAMES_DIR / "frame_0060.jpg")),
            ("f180 Act2", str(FRAMES_DIR / "frame_0180.jpg")),
            ("f270 Act2", str(FRAMES_DIR / "frame_0270.jpg")),
            ("f360 Act3", str(FRAMES_DIR / "frame_0360.jpg")),
            ("f450 Act3", str(FRAMES_DIR / "frame_0450.jpg")),
            ("f560 Act4", str(FRAMES_DIR / "frame_0560.jpg")),
        ]
        strip_info = fx.make_contact_sheet(kf_items, job_dir / "m3_showcase_strip_512.jpg", cols=3, rows=2, max_width=512)
        status["contact_strip"] = strip_info

    (job_dir / "status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return status


if __name__ == "__main__":
    cfg_path = Path("/content/sm_build/showcase_job.json")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    run_showcase_chunk(
        start_frame=int(cfg.get("start", 1)),
        end_frame=int(cfg.get("end", 600)),
        total_frames=int(cfg.get("total_frames", 600)),
        fps=int(cfg.get("fps", 30)),
        width=int(cfg.get("width", 1280)),
        height=int(cfg.get("height", 720)),
        samples=int(cfg.get("samples", 24)),
        encode=bool(cfg.get("encode", False)),
    )
