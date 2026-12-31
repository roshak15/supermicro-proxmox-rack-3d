"""Shared M3 Dark Datacenter Studio Lighting, AgX Color Management, Proxmox VE
Virtualization Stage (Floating Tier Slabs + Glowing #E57000 Beams + 4 Illuminated
VM/LXC 3D Screens), and PIL Broadcast Typography Overlay helpers.

Runs exclusively in Google Colab Blender 4.5 LTS (Cycles OPTIX + OpenImageDenoise).
"""

import json
import math
import os
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

if "/content/sm_build" not in sys.path:
    sys.path.insert(0, "/content/sm_build")
if "__file__" in globals():
    _here = str(Path(__file__).resolve().parent)
    if _here not in sys.path:
        sys.path.insert(0, _here)

import sm_materials as sm

MASTER_BLEND = Path("/content/sm_build/supermicro_master.blend")
M3_TEX_DIR = Path("/content/sm_build/m3_textures")


def load_master_blend() -> dict:
    """Open /content/sm_build/supermicro_master.blend (rebuilding if Colab reset)."""
    if not MASTER_BLEND.exists():
        import build_master_scene as bms
        bms.build_master_scene()
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    return sm.load_spec()


def import_calibrated_sister_gear(variant: str = "mikrotik_paloalto") -> list[str]:
    """Import calibrated real sister-repo GLBs into the active Cycles render scene using
    /content/sm_build/gear_alignment.json, and toggle variant blanking/cable layers cleanly.
    Variants: 'mikrotik_only', 'mikrotik_fortigate', 'mikrotik_paloalto'.
    """
    align_path = Path("/content/sm_build/gear_alignment.json")
    if not align_path.exists():
        return []
    align = json.loads(align_path.read_text(encoding="utf-8"))
    gear_map = align.get("gear", {})

    # Toggle U17 blanking & variant front jumper layers
    is_ngfw = variant in ("mikrotik_fortigate", "mikrotik_paloalto")
    for nm, hide in [
        ("Rack_Blanking_U17", is_ngfw),
        ("Cables_Var_MikroTik", is_ngfw),
        ("Cables_Var_NGFW", not is_ngfw),
    ]:
        if nm in bpy.data.objects:
            bpy.data.objects[nm].hide_render = hide
            bpy.data.objects[nm].hide_viewport = hide

    # Remove any previously mounted sister gear
    for obj in list(bpy.data.objects):
        if obj.name.startswith("GearMount_"):
            for ch in list(obj.children_recursive):
                bpy.data.objects.remove(ch, do_unlink=True)
            bpy.data.objects.remove(obj, do_unlink=True)

    loaded = []
    scene = bpy.context.scene
    cur_frame = scene.frame_current
    for gid, ginfo in gear_map.items():
        if variant not in ginfo.get("variants", []):
            continue
        dec_glb = Path(f"/content/sm_build/gear_decoded/{gid}_decoded.glb")
        raw_glb = Path(f"/content/sm_build/gear/{gid}.glb")
        src = dec_glb if dec_glb.exists() else raw_glb
        if not src.exists():
            continue

        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(src))
        new_objs = [o for o in bpy.data.objects if o not in before]
        # Pin sister gear in resting assembled Frame 1 pose so pve1 Frame 60 explode doesn't explode U16-U18 gear!
        scene.frame_set(1)
        bpy.context.view_layer.update()
        for o in new_objs:
            if o.animation_data:
                o.animation_data_clear()

        mount = bpy.data.objects.new(f"GearMount_{gid}", None)
        scene.collection.objects.link(mount)
        bt = ginfo["blender_transform"]
        mount.location = Vector(bt["location_m"])
        mount.rotation_euler = (0.0, 0.0, float(bt["rotation_z_rad"]))
        mount.scale = Vector(bt["scale"])
        for o in new_objs:
            if o.parent is None:
                o.parent = mount
        loaded.append(gid)

    scene.frame_set(cur_frame)
    bpy.context.view_layer.update()
    return loaded


def configure_cycles_optix(width: int, height: int, samples: int, fmt: str = "PNG", quality: int = 90) -> str:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.transmission_bounces = 2
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_indirect = 8.0

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = fmt
    if fmt == "JPEG":
        scene.render.image_settings.quality = quality
    elif fmt == "PNG":
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.compression = 15

    # AgX Punchy / Medium High Contrast (Blender 4.5 LTS standard — crisp dark datacenter look)
    vs = scene.view_settings
    try:
        vs.view_transform = "AgX"
    except Exception:
        pass
    for look_name in ("AgX - Punchy", "AgX - Medium High Contrast", "AgX - High Contrast", "None"):
        try:
            vs.look = look_name
            break
        except Exception:
            continue
    vs.exposure = 0.28
    vs.gamma = 1.0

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

    # Use GPU-accelerated OpenImageDenoise (Colab L4 lacks standalone OptiX denoiser .so)
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        if hasattr(scene.cycles, "denoising_use_gpu"):
            scene.cycles.denoising_use_gpu = True
        if hasattr(scene.cycles, "denoising_prefilter"):
            scene.cycles.denoising_prefilter = "ACCURATE"
    except Exception:
        pass
    return backend


def _remove_obj_if_exists(name: str) -> None:
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)


def setup_datacenter_studio(
    focus_center=(0.0, -0.35, 0.55),
    scale: float = 1.15,
    orange_accent: bool = False,
) -> None:
    """Configure dramatic dark datacenter studio backdrop, glossy floor, and crisp cool-key/cyan-rim lighting."""
    scene = bpy.context.scene
    fc = Vector(focus_center)

    # Remove old preview lights/cameras/floor
    for nm in list(bpy.data.objects.keys()):
        if nm.startswith(("KeyLight", "FillLight", "RimLight", "Studio_", "PreviewCam", "HeroCam")):
            bpy.data.objects.remove(bpy.data.objects[nm], do_unlink=True)

    # Deep dramatic datacenter void (#060A12 linear) — eliminates any warm beige wash
    if scene.world is None:
        scene.world = bpy.data.worlds.new("DatacenterWorld")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.0018, 0.0036, 0.0085, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    # Glossy dark slate datacenter floor at Z = -0.001 m for crisp subtle reflections
    mat_floor = sm._make_pbr(
        "Mat_Studio_DarkFloor",
        base_color=(0.007, 0.011, 0.019, 1.0),
        metallic=0.28,
        roughness=0.14,
        coat_weight=0.55,
    )
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=8.0)
    mesh = bpy.data.meshes.new("Studio_DarkFloor")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat_floor)
    floor = bpy.data.objects.new("Studio_DarkFloor", mesh)
    floor.location = (0.0, -0.35, -0.001)
    scene.collection.objects.link(floor)

    # Dramatic Dark Datacenter Studio Lighting (crisp steel key + cyan/blue rims + cold-aisle overhead)
    s = max(scale, 0.5)
    lights = [
        # Crisp cool-neutral hero key catching brushed aluminum streaks, bevels & copper heatpipes
        ("Studio_Key", "AREA", fc + Vector((-1.55 * s, -1.95 * s, 1.48 * s)), 380.0 * s * s, 1.15 * s, (0.94, 0.97, 1.0)),
        # Vibrant cool cyan-blue rim light from rear-right carving rack & chassis silhouettes
        ("Studio_RimCyan", "AREA", fc + Vector((1.70 * s, 1.55 * s, 1.30 * s)), 520.0 * s * s, 1.10 * s, (0.14, 0.62, 1.0)),
        # Secondary steel-blue edge kicker from rear-left illuminating Rack_Cabling DAC/IPMI bundle
        ("Studio_RimLeft", "AREA", fc + Vector((-1.75 * s, 1.25 * s, 1.10 * s)), 260.0 * s * s, 1.00 * s, (0.32, 0.68, 1.0)),
        # Controlled cool front-right fill keeping PCB/DIMMs/NVMe decals crisp without flattening shadows
        ("Studio_Fill", "AREA", fc + Vector((1.85 * s, -1.50 * s, 0.85 * s)), 130.0 * s * s, 1.45 * s, (0.72, 0.85, 1.0)),
        # Cold-aisle overhead linear LED softbox catching top cover & PCB normal detail
        ("Studio_TopStrip", "AREA", fc + Vector((0.0, -0.50 * s, 2.00 * s)), 185.0 * s * s, 0.95 * s, (0.86, 0.94, 1.0)),
    ]
    if orange_accent:
        lights.append(
            ("Studio_ProxmoxOrange", "AREA", fc + Vector((0.0, -0.58 * s, 0.10 * s)), 32.0 * s * s, 0.45 * s, (1.0, 0.30, 0.01))
        )

    for lname, ltype, pos, energy, sz, col in lights:
        ld = bpy.data.lights.new(name=lname, type=ltype)
        ld.energy = energy
        ld.size = sz
        ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        lo.location = pos
        lo.rotation_euler = (fc - pos).normalized().to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)


def set_camera(name: str, loc, target, lens_mm: float = 42.0, dof_fstop: float = 0.0):
    _remove_obj_if_exists(name)
    cd = bpy.data.cameras.new(name)
    cd.lens = lens_mm
    cd.clip_start = 0.005
    cd.clip_end = 100.0
    if dof_fstop > 0.0:
        cd.dof.use_dof = True
        cd.dof.focus_distance = (Vector(target) - Vector(loc)).length
        cd.dof.aperture_fstop = dof_fstop
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(co)
    bpy.context.scene.camera = co
    return co


def _make_vm_screen_textures() -> dict:
    """Generate 4 crisp illuminated VM/LXC screen textures + 2 hypervisor slab plaques via PIL."""
    M3_TEX_DIR.mkdir(parents=True, exist_ok=True)
    Image, ImageDraw, ImageFont = sm._ensure_pil()
    paths = {}
    if Image is None:
        return paths

    f_xl = sm._get_font(ImageFont, 46)
    f_lg = sm._get_font(ImageFont, 32)
    f_md = sm._get_font(ImageFont, 24)
    f_sm = sm._get_font(ImageFont, 19)

    # 1. Debian 13 — docker-host (LXC 104)
    p1 = M3_TEX_DIR / "vm_debian_docker.png"
    img = Image.new("RGB", (800, 500), (14, 18, 26))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, 800, 56], fill=(168, 24, 58))
    dr.text((22, 12), "Debian 13  •  docker-host  (LXC 104)", fill=(255, 255, 255), font=f_lg)
    dr.rectangle([16, 72, 784, 484], fill=(10, 14, 20), outline=(56, 72, 96), width=2)
    lines = [
        ("root@docker-host:~# docker compose ps", (120, 224, 255)),
        ("NAME            STATUS          PORTS", (160, 178, 200)),
        ("traefik-edge    Up 42 days      0.0.0.0:443->443/tcp", (92, 236, 140)),
        ("grafana-obs     Up 42 days      0.0.0.0:3000->3000/tcp", (92, 236, 140)),
        ("prometheus      Up 42 days      9090/tcp (healthy)", (92, 236, 140)),
        ("redis-cache     Up 42 days      6379/tcp (healthy)", (92, 236, 140)),
        ("api-gateway     Up 42 days      8080/tcp (3 replicas)", (92, 236, 140)),
        ("", (0, 0, 0)),
        ("HOST: pve1 (EPYC SP5) | 4 vCPU | 8 GB ECC | NVMe ZFS", (240, 142, 48)),
    ]
    for idx, (txt, col) in enumerate(lines):
        dr.text((34, 92 + idx * 42), txt, fill=col, font=f_md)
    img.save(p1)
    paths["vm_debian"] = str(p1)

    # 2. Proxmox VE Web UI — Cluster Dashboard
    p2 = M3_TEX_DIR / "vm_proxmox_ui.png"
    img = Image.new("RGB", (800, 500), (22, 26, 34))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, 800, 56], fill=(229, 112, 0))
    dr.text((22, 12), "PROXMOX VE 8.3  •  Datacenter Cluster (3/3)", fill=(255, 255, 255), font=f_lg)
    # Left sidebar tree
    dr.rectangle([12, 68, 224, 486], fill=(16, 20, 28), outline=(48, 58, 74), width=2)
    tree = [
        ("Datacenter (Quorum)", (235, 240, 248)),
        ("  > pve1 [AS-1115CS]", (245, 148, 48)),
        ("     101 DC01 (KVM)", (98, 232, 146)),
        ("     102 pg-db (KVM)", (98, 232, 146)),
        ("     104 docker (LXC)", (98, 232, 146)),
        ("  > pve2 [U9 Online]", (130, 210, 250)),
        ("  > pve3 [U7 Online]", (130, 210, 250)),
        ("  > ceph-nvme5 (38TB)", (190, 200, 216)),
    ]
    for i, (t, c) in enumerate(tree):
        dr.text((22, 84 + i * 46), t, fill=c, font=f_sm)
    # Right KPI telemetry cards + CPU/RAM sparklines
    dr.rectangle([240, 68, 786, 264], fill=(15, 20, 28), outline=(48, 58, 74), width=2)
    dr.text((258, 82), "CPU EPYC SP5: 34.2%    |    RAM DDR5: 312 / 768 GB", fill=(230, 240, 250), font=f_md)
    pts_cpu = [(260 + k * 28, 235 - int(55 + 32 * math.sin(k * 0.65) + (k % 3) * 8)) for k in range(18)]
    dr.line(pts_cpu, fill=(245, 130, 32), width=5)
    pts_ram = [(260 + k * 28, 215 - int(45 + 12 * math.cos(k * 0.4))) for k in range(18)]
    dr.line(pts_ram, fill=(64, 196, 255), width=4)
    dr.rectangle([240, 280, 786, 486], fill=(15, 20, 28), outline=(48, 58, 74), width=2)
    dr.text((258, 296), "CEPH NVMe Gen5 Pool: HEALTH_OK  (10x 3.84 TB)", fill=(92, 236, 146), font=f_md)
    dr.text((258, 342), "AIOM 25GbE LACP: 18.4 Gbps  |  Corosync: 0.18 ms", fill=(130, 214, 255), font=f_md)
    dr.text((258, 388), "Redundant PSU: 2x 860W Titanium  |  Load: 410 W", fill=(210, 222, 236), font=f_md)
    dr.text((258, 434), "HA Status: ACTIVE  •  Live Migration Ready", fill=(245, 152, 48), font=f_md)
    img.save(p2)
    paths["vm_pve_ui"] = str(p2)

    # 3. Windows Server 2025 — DC01 (VM 101 KVM)
    p3 = M3_TEX_DIR / "vm_win2025.png"
    img = Image.new("RGB", (800, 500), (14, 34, 68))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, 800, 56], fill=(16, 108, 204))
    dr.text((22, 12), "Windows Server 2025  •  DC01  (VM 101 KVM)", fill=(255, 255, 255), font=f_lg)
    tiles = [
        (24, 84, 386, 258, (22, 54, 104), "Active Directory DS", "ONLINE  •  corp.local"),
        (414, 84, 776, 258, (20, 74, 88), "DNS & Kerberos", "0.2ms Latency • Healthy"),
        (24, 282, 386, 466, (28, 62, 74), "VirtIO-SCSI NVMe", "QEMU Guest Agent OK"),
        (414, 282, 776, 466, (56, 44, 92), "Resources (KVM)", "8 vCPU • 32 GB ECC RAM"),
    ]
    for x0, y0, x1, y1, bgc, title, sub in tiles:
        dr.rectangle([x0, y0, x1, y1], fill=bgc, outline=(72, 168, 245), width=3)
        dr.text((x0 + 22, y0 + 28), title, fill=(242, 248, 255), font=f_lg)
        dr.text((x0 + 22, y0 + 96), sub, fill=(116, 240, 178), font=f_md)
    img.save(p3)
    paths["vm_windows"] = str(p3)

    # 4. Ubuntu 24.04 — pg-analytics (VM 102 KVM)
    p4 = M3_TEX_DIR / "vm_ubuntu_pg.png"
    img = Image.new("RGB", (800, 500), (38, 14, 34))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, 800, 56], fill=(224, 82, 32))
    dr.text((22, 12), "Ubuntu 24.04 LTS  •  pg-analytics  (VM 102)", fill=(255, 255, 255), font=f_lg)
    dr.rectangle([16, 72, 784, 484], fill=(22, 10, 20), outline=(140, 68, 110), width=2)
    pg_lines = [
        ("postgres@pg-analytics:~$ pg_stat_monitor --live", (255, 174, 96)),
        ("PostgreSQL 17.2  •  TimescaleDB Analytics Node", (236, 224, 240)),
        ("Throughput:    48,420 TPS   (99.9p: 1.4 ms)", (104, 242, 156)),
        ("NVMe Gen5 I/O: 6.82 GB/s read  |  3.95 GB/s write", (112, 212, 255)),
        ("Shared Buffers: 48 GB DDR5-6400 ECC (NPS4)", (226, 214, 236)),
        ("Replication:   sync -> pve2 (25GbE AIOM: 0.11ms)", (104, 242, 156)),
        ("Allocated:     16 vCPU (EPYC) • 64 GB RAM • 4 TB", (255, 152, 64)),
    ]
    for idx, (txt, col) in enumerate(pg_lines):
        dr.text((34, 96 + idx * 50), txt, fill=col, font=f_md)
    img.save(p4)
    paths["vm_ubuntu"] = str(p4)

    # 5. Hypervisor Tier Slab 1 Plaque (PROXMOX VE)
    p5 = M3_TEX_DIR / "slab_proxmox_ve.png"
    img = Image.new("RGB", (1024, 192), (18, 22, 30))
    dr = ImageDraw.Draw(img)
    dr.rectangle([6, 6, 1018, 186], outline=(229, 112, 0), width=8)
    dr.rectangle([28, 36, 68, 156], fill=(229, 112, 0))
    dr.text((96, 40), "PROXMOX VE 8.3", fill=(255, 255, 255), font=sm._get_font(ImageFont, 62))
    dr.text((98, 118), "ONE SHARED HARDWARE POOL  •  AMD EPYC SP5 + DDR5 + NVMe Gen5", fill=(255, 158, 66), font=f_md)
    img.save(p5)
    paths["slab_pve"] = str(p5)

    # 6. Hypervisor Tier Slab 2 Plaque (KVM + LXC)
    p6 = M3_TEX_DIR / "slab_kvm_lxc.png"
    img = Image.new("RGB", (1024, 192), (16, 24, 34))
    dr = ImageDraw.Draw(img)
    dr.rectangle([6, 6, 1018, 186], outline=(52, 192, 255), width=8)
    dr.rectangle([28, 36, 68, 156], fill=(52, 192, 255))
    dr.text((96, 40), "KVM HYPERVISOR  +  LXC", fill=(240, 248, 255), font=sm._get_font(ImageFont, 58))
    dr.text((98, 118), "ISOLATED VIRTUAL MACHINES & CONTAINERS  •  LIVE MIGRATION", fill=(122, 218, 255), font=f_md)
    img.save(p6)
    paths["slab_kvm"] = str(p6)

    return paths


def build_proxmox_vm_stage(
    anchor_mm=(0.0, -720.0, 585.0),
    collection=None,
) -> dict:
    """Build floating Proxmox VE + KVM/LXC slabs, glowing #E57000 beams, and 4 illuminated 3D VM screens."""
    tex = _make_vm_screen_textures()
    col = collection or bpy.context.scene.collection

    mat_slab = sm._make_pbr("Mat_PVE_SlabBody", (0.024, 0.030, 0.042, 1.0), metallic=0.68, roughness=0.34, coat_weight=0.20)
    mat_bezel = sm._make_pbr("Mat_PVE_ScreenBezel", (0.018, 0.022, 0.030, 1.0), metallic=0.72, roughness=0.35)
    mat_orange = sm._make_pbr(
        "Mat_PVE_OrangeGlow",
        (0.88, 0.24, 0.005, 1.0),
        roughness=0.25,
        emission_color=(1.0, 0.24, 0.004, 1.0),
        emission_strength=3.4,
    )
    mat_cyan = sm._make_pbr(
        "Mat_PVE_CyanGlow",
        (0.05, 0.58, 0.95, 1.0),
        roughness=0.25,
        emission_color=(0.06, 0.62, 1.0, 1.0),
        emission_strength=3.2,
    )
    mat_slab_pve = sm._make_pbr("Mat_PVE_Plaque1", (0.02, 0.02, 0.02, 1.0), roughness=0.65, emission_strength=0.95, image_path=tex.get("slab_pve", ""))
    mat_slab_kvm = sm._make_pbr("Mat_PVE_Plaque2", (0.02, 0.02, 0.02, 1.0), roughness=0.65, emission_strength=0.95, image_path=tex.get("slab_kvm", ""))

    screen_mats = {}
    for k in ("vm_debian", "vm_pve_ui", "vm_windows", "vm_ubuntu"):
        screen_mats[k] = sm._make_pbr(
            f"Mat_Screen_{k}", (0.015, 0.015, 0.015, 1.0), roughness=0.72, coat_weight=0.0,
            emission_strength=0.95, image_path=tex.get(k, "")
        )

    fx_mats = {
        "slab": mat_slab,
        "bezel": mat_bezel,
        "orange": mat_orange,
        "cyan": mat_cyan,
        "slab_pve": mat_slab_pve,
        "slab_kvm": mat_slab_kvm,
        **screen_mats,
    }

    ax, ay, az = anchor_mm
    root = bpy.data.objects.new("PVE_Virtualization_Stage", None)
    root.location = Vector((ax, ay, az)) * sm.MM
    col.objects.link(root)

    # 1. Floating Slab 1 (PROXMOX VE) at local Z = +175 mm
    mb1 = sm.MeshBuilder("PVE_Slab_Proxmox", [0.0, 0.0, 175.0], fx_mats)
    mb1.add_box([0.0, 0.0, 175.0], [450.0, 250.0, 24.0], "slab", bevel_mm=2.5)
    mb1.add_box([0.0, -125.6, 175.0], [420.0, 1.5, 22.0], "slab", front_mat="slab_pve")
    # Glowing #E57000 orange perimeter accent strips
    mb1.add_box([0.0, 0.0, 162.5], [454.0, 254.0, 2.6], "orange")
    mb1.add_box([0.0, 0.0, 187.5], [454.0, 254.0, 2.2], "orange")
    o_slab1 = mb1.finalize(parent=root, collection=col)

    # 2. Floating Slab 2 (KVM + LXC) at local Z = +265 mm
    mb2 = sm.MeshBuilder("PVE_Slab_KvmLxc", [0.0, 0.0, 265.0], fx_mats)
    mb2.add_box([0.0, 0.0, 265.0], [430.0, 220.0, 20.0], "slab", bevel_mm=2.0)
    mb2.add_box([0.0, -110.6, 265.0], [400.0, 1.5, 19.0], "slab", front_mat="slab_kvm")
    mb2.add_box([0.0, 0.0, 254.5], [434.0, 224.0, 2.2], "cyan")
    o_slab2 = mb2.finalize(parent=root, collection=col)

    # 3. Glowing #E57000 Orange Energy Beams linking Hardware (Z=0) -> Slab 1 -> Slab 2 -> 4 VMs
    mbb = sm.MeshBuilder("PVE_Energy_Beams", [0.0, 0.0, 180.0], fx_mats)
    # 6 vertical/angled beams rising from hardware (NVMe, DDR5, CPU SP5, AIOM) into PROXMOX VE slab
    hw_sources = [
        ([-150.0, -180.0, 0.0], [-145.0, -60.0, 162.0]),
        ([-60.0, -40.0, 5.0],   [-55.0, -20.0, 162.0]),
        ([55.0, -40.0, 5.0],    [55.0, -20.0, 162.0]),
        ([145.0, -120.0, 0.0],  [145.0, -60.0, 162.0]),
        ([-120.0, 110.0, 5.0],  [-110.0, 75.0, 162.0]),
        ([110.0, 110.0, 5.0],   [110.0, 75.0, 162.0]),
    ]
    for p0, p1 in hw_sources:
        mid = [(p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, (p0[2] + p1[2]) * 0.5]
        mbb.add_tube_path([p0, mid, p1], radius_mm=3.6, mat_key="orange", segments=10)
    # 4 vertical connectors Slab 1 -> Slab 2
    for bx in (-150.0, -50.0, 50.0, 150.0):
        mbb.add_tube_path([[bx, 0.0, 188.0], [bx, 0.0, 254.0]], radius_mm=3.4, mat_key="orange", segments=10)
    # 4 glowing stalks Slab 2 -> 4 Floating VM/LXC Screens
    screen_cfgs = [
        ("PVE_Screen_Debian",  "vm_debian",  [-255.0, -55.0, 405.0], 0.24),
        ("PVE_Screen_PveUI",   "vm_pve_ui",  [-85.0,  -15.0, 420.0], 0.08),
        ("PVE_Screen_Win2025", "vm_windows", [85.0,   -15.0, 420.0], -0.08),
        ("PVE_Screen_Ubuntu",  "vm_ubuntu",  [255.0,  -55.0, 405.0], -0.24),
    ]
    for (_, _, spos, _), sx_base in zip(screen_cfgs, (-165.0, -55.0, 55.0, 165.0)):
        mbb.add_tube_path(
            [[sx_base, 0.0, 276.0], [sx_base * 1.15, spos[1] * 0.4, 316.0], [spos[0], spos[1], spos[2] - 62.0]],
            radius_mm=3.0,
            mat_key="orange",
            segments=10,
        )
    o_beams = mbb.finalize(parent=root, collection=col)

    # 4. Four Crisp Illuminated 3D VM/LXC Monitor Screens in heroic curved arc
    screens = []
    for sname, mkey, spos, yaw in screen_cfgs:
        mbs = sm.MeshBuilder(sname, spos, fx_mats)
        sw, sd, sh = 160.0, 10.0, 106.0
        # Sleek dark metallic screen housing + glowing orange bottom chin bar
        mbs.add_box(spos, [sw, sd, sh], "bezel", bevel_mm=1.8, rot_euler=(0.0, 0.0, yaw))
        # Emissive textured display plane on front (-Y) face (rotated in sync)
        off_n = Vector((math.sin(yaw), -math.cos(yaw), 0.0)) * (sd * 0.5 + 0.6)
        sc_pos = [spos[0] + off_n.x, spos[1] + off_n.y, spos[2]]
        mbs.add_box(sc_pos, [sw - 10.0, 1.2, sh - 10.0], "bezel", front_mat=mkey, rot_euler=(0.0, 0.0, yaw))
        # Glowing bottom accent bar
        chin = [spos[0] + off_n.x * 0.8, spos[1] + off_n.y * 0.8, spos[2] - sh * 0.5 - 2.0]
        mbs.add_box(chin, [sw - 24.0, 3.0, 2.8], "orange", rot_euler=(0.0, 0.0, yaw))
        screens.append(mbs.finalize(parent=root, collection=col))

    return {
        "root": root,
        "slab1": o_slab1,
        "slab2": o_slab2,
        "beams": o_beams,
        "screens": screens,
    }


def make_contact_sheet(image_paths: list, out_jpg: Path, cols: int, rows: int, max_width: int = 512) -> dict:
    """Stitch images into a compact <=512px wide JPEG contact sheet for token-efficient QA."""
    Image, ImageDraw, ImageFont = sm._ensure_pil()
    cell_w = max_width // cols
    # Keep 16:9 aspect ratio per cell
    cell_h = int(round(cell_w * 9.0 / 16.0))
    W = cell_w * cols
    H = cell_h * rows
    sheet = Image.new("RGB", (W, H), (10, 14, 22))
    dr = ImageDraw.Draw(sheet)
    font = sm._get_font(ImageFont, 13)

    for idx, (label, path) in enumerate(image_paths):
        if idx >= cols * rows or not os.path.exists(path):
            continue
        r, c = divmod(idx, cols)
        im = Image.open(path).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        sheet.paste(im, (c * cell_w, r * cell_h))
        # Subtle label pill in bottom-left
        dr.rectangle([c * cell_w + 4, (r + 1) * cell_h - 20, c * cell_w + min(cell_w - 4, 8 + len(label) * 7), (r + 1) * cell_h - 3], fill=(10, 14, 22))
        dr.text((c * cell_w + 7, (r + 1) * cell_h - 19), label, fill=(245, 165, 65), font=font)

    sheet.save(out_jpg, format="JPEG", quality=88)
    return {"path": str(out_jpg), "width_px": W, "height_px": H, "bytes": out_jpg.stat().st_size}
