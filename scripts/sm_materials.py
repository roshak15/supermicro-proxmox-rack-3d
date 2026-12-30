"""Shared Blender 4.5 LTS PBR materials, procedural PIL textures, bmesh builders,
and Colab Cycles QA/preview utilities for roshak15/supermicro-proxmox-rack-3d.

Strict Blender 4.5 LTS rules:
- Principled BSDF sockets accessed ONLY by Blender 4.0+ string names:
  "Base Color" (4-tuple RGBA), "Metallic", "Roughness", "Coat Weight",
  "Emission Color" (4-tuple RGBA), "Emission Strength", "Alpha".
- NEVER uses KHR_materials_transmission ("Transmission Weight" stays 0.0).
- Translucent materials use Alpha + BLEND only.
"""

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

MM = 0.001
SPEC_DEFAULT_PATH = "/content/sm_build/spec.json"
TEX_DIR = Path("/content/sm_build/textures")


def get_job_dir() -> Path:
    last = sys.argv[-1] if len(sys.argv) > 1 else ""
    if last and os.path.isdir(last):
        d = Path(last)
    elif last and os.path.dirname(last):
        d = Path(os.path.dirname(last))
    else:
        d = Path("/content/sm_build/out")
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_spec(path: str = SPEC_DEFAULT_PATH) -> dict:
    p = Path(path)
    if not p.exists():
        alt = Path(__file__).resolve().parent.parent / "docs" / "spec.json"
        if alt.exists():
            p = alt
    return json.loads(p.read_text(encoding="utf-8"))


def get_comp_spec(spec: dict, glb_node: str) -> dict:
    for item in spec.get("components", []):
        if item["glb_node"] == glb_node:
            return item
    raise KeyError(f"Component '{glb_node}' not found in spec.json")


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def _ensure_pil():
    try:
        from PIL import Image, ImageDraw, ImageFont
        return Image, ImageDraw, ImageFont
    except ImportError:
        pass
    deps_dir = Path("/content/py_deps")
    if str(deps_dir) not in sys.path:
        sys.path.insert(0, str(deps_dir))
    try:
        from PIL import Image, ImageDraw, ImageFont
        return Image, ImageDraw, ImageFont
    except ImportError:
        pass
    for cmd in (
        [sys.executable, "-m", "pip", "install", "-q", "pillow"],
        [sys.executable, "-m", "pip", "install", "-q", "--target", str(deps_dir), "pillow"],
    ):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode == 0:
            try:
                from PIL import Image, ImageDraw, ImageFont
                return Image, ImageDraw, ImageFont
            except ImportError:
                pass
    return None, None, None


def _get_font(ImageFont, size: int):
    for fp in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _generate_procedural_textures() -> dict:
    """Generate crisp <=1024px PNG textures using PIL and pack into Blender."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    Image, ImageDraw, ImageFont = _ensure_pil()
    paths = {}
    if Image is None:
        return paths

    # 1. H13SSW Motherboard Dark-Green PCB + Silkscreen (1024x1024)
    # UV mapping: u=0..1 maps left (-X) -> right (+X), v=0..1 maps front (-Y) -> rear (+Y)
    # PIL y=0 is TOP (v=1, rear +Y), PIL y=H is BOTTOM (v=0, front -Y)
    p_pcb = TEX_DIR / "h13ssw_pcb_silk.png"
    W, H = 1024, 1024
    img = Image.new("RGB", (W, H), (14, 72, 44))
    dr = ImageDraw.Draw(img)
    # Subtle fiberglass weave + copper bus traces
    for i in range(0, W, 16):
        dr.line([(i, 0), (i, H)], fill=(17, 82, 50), width=1)
    for j in range(0, H, 16):
        dr.line([(0, j), (W, j)], fill=(16, 78, 48), width=1)
    # Copper trace bundles CPU -> DIMMs, CPU -> MCIO, CPU -> WIO/AIOM
    trace_c = (24, 106, 62)
    for k in range(18):
        y_t = 530 + k * 14
        dr.line([(160, y_t), (860, y_t)], fill=trace_c, width=2)
    for k in range(16):
        x_t = 340 + k * 22
        dr.line([(x_t, 120), (x_t, 920)], fill=trace_c, width=2)
    # Mounting holes (gold annular rings)
    f_lg = _get_font(ImageFont, 30)
    f_md = _get_font(ImageFont, 20)
    f_sm = _get_font(ImageFont, 15)
    for mx, my in [(40, 40), (980, 40), (40, 980), (980, 980), (500, 40), (500, 980), (40, 520), (980, 520)]:
        dr.ellipse([mx - 14, my - 14, mx + 14, my + 14], fill=(198, 162, 66), outline=(235, 205, 110), width=2)
        dr.ellipse([mx - 6, my - 6, mx + 6, my + 6], fill=(12, 16, 18))
    # Silkscreen boxes matching H13SSW Fig 1-6 layout (top=rear +Y, bottom=front -Y)
    silk = (232, 240, 236)
    # SP5 CPU outline
    dr.rectangle([335, 550, 685, 830], outline=silk, width=3)
    dr.text((405, 515), "AMD SOCKET SP5", fill=silk, font=f_md)
    # DIMM banks
    dr.rectangle([155, 510, 315, 905], outline=silk, width=2)
    dr.text((165, 482), "DIMMA1-F1", fill=silk, font=f_sm)
    dr.rectangle([705, 510, 865, 905], outline=silk, width=2)
    dr.text((715, 482), "DIMMG1-L1", fill=silk, font=f_sm)
    # Rear WIO & AIOM & AST2600 zones (top half of image = rear +Y)
    dr.rectangle([35, 25, 245, 315], outline=silk, width=2)
    dr.text((68, 322), "AIOM1 (A1)", fill=silk, font=f_sm)
    dr.rectangle([285, 65, 365, 425], outline=silk, width=2)
    dr.text((292, 430), "LWIO", fill=silk, font=f_sm)
    dr.rectangle([660, 65, 740, 425], outline=silk, width=2)
    dr.text((665, 430), "RWIO", fill=silk, font=f_sm)
    dr.rectangle([765, 25, 985, 315], outline=silk, width=2)
    dr.text((805, 322), "AIOM2 (A2)", fill=silk, font=f_sm)
    dr.rectangle([420, 145, 600, 330], outline=silk, width=2)
    dr.text((442, 336), "AST2600 BMC", fill=silk, font=f_sm)
    # M.2-C1 & M.2-C2
    dr.rectangle([38, 540, 115, 865], outline=silk, width=2)
    dr.text((38, 515), "M.2-C1", fill=silk, font=f_sm)
    dr.rectangle([230, 85, 278, 335], outline=silk, width=2)
    dr.text((212, 342), "M.2-C2", fill=silk, font=f_sm)
    # Front MCIO & FAN headers (bottom edge = front -Y)
    dr.text((45, 945), "NVMe0-7 (JMCIO1-4)", fill=silk, font=f_sm)
    dr.text((740, 945), "NVMe8-15 / JPWR2-3", fill=silk, font=f_sm)
    dr.text((350, 962), "FAN6   FAN5   FAN4   FAN3   FAN2   FAN1", fill=silk, font=f_sm)
    # Supermicro branding block on left side
    dr.rectangle([26, 400, 146, 495], fill=(235, 240, 238), outline=silk, width=2)
    dr.text((34, 412), "SUPERO", fill=(16, 22, 28), font=f_md)
    dr.text((36, 440), "H13SSW", fill=(12, 76, 44), font=f_md)
    dr.text((34, 468), "REV 2.01", fill=(30, 36, 42), font=f_sm)
    img.save(p_pcb)
    paths["h13ssw_pcb"] = str(p_pcb)

    # 2. Top Cover Brushed Steel + Supermicro Service Diagram Decal (1024x1024)
    p_cov = TEX_DIR / "top_cover_decal.png"
    img = Image.new("RGB", (W, H), (176, 182, 190))
    dr = ImageDraw.Draw(img)
    for x in range(0, W, 3):
        c = 172 + (x * 7) % 12
        dr.line([(x, 0), (x, H)], fill=(c, c + 4, c + 8), width=1)
    # Recessed service label sticker in center
    dr.rectangle([170, 210, 854, 790], fill=(242, 245, 248), outline=(30, 42, 58), width=4)
    dr.rectangle([170, 210, 854, 290], fill=(15, 76, 140))
    dr.text((205, 228), "SUPERMICRO  A+ CloudDC  AS-1115CS-TNR", fill=(255, 255, 255), font=f_lg)
    dr.text((205, 308), "Motherboard: H13SSW (AMD EPYC 9004/9005 SP5)  |  Chassis: CSE-LB16TS-R860AWP-A", fill=(20, 28, 38), font=f_sm)
    dr.text((205, 336), "Backplane: BPN-NVME5-LB16A-S10 (10x 2.5\" NVMe/SATA)  |  PSU: 2x 860W PWS-861A-1R", fill=(20, 28, 38), font=f_sm)
    # Mini schematic diagram on sticker
    dr.rectangle([205, 375, 670, 695], outline=(35, 50, 70), width=3, fill=(230, 238, 245))
    dr.rectangle([685, 375, 825, 695], outline=(35, 50, 70), width=3, fill=(215, 222, 230))
    dr.text((712, 515), "2x PSU\n860W", fill=(25, 35, 48), font=f_md)
    dr.rectangle([360, 480, 515, 600], fill=(180, 196, 212), outline=(15, 76, 140), width=3)
    dr.text((385, 526), "EPYC SP5", fill=(15, 32, 52), font=f_md)
    dr.text((228, 525), "6x DDR5\nA1-F1", fill=(20, 40, 65), font=f_sm)
    dr.text((540, 525), "6x DDR5\nG1-L1", fill=(20, 40, 65), font=f_sm)
    dr.rectangle([220, 625, 655, 678], fill=(32, 42, 56))
    dr.text((285, 640), "6x FAN-0163L4  (4cm Counter-Rotating)", fill=(230, 240, 250), font=f_sm)
    dr.text((225, 392), "LWIO/AIOM1      AST2600 BMC      RWIO/AIOM2", fill=(20, 40, 65), font=f_sm)
    # Airflow arrows bottom -> top (front -> rear)
    for ax in (270, 435, 600):
        dr.line([(ax, 765), (ax, 712)], fill=(14, 118, 210), width=6)
        dr.polygon([(ax, 702), (ax - 12, 722), (ax + 12, 722)], fill=(14, 118, 210))
    dr.text((205, 745), "AIRFLOW: FRONT (-Y)  >>>  REAR (+Y)    |    TORX T20: 12.5-15.0 kgf-cm", fill=(14, 92, 168), font=f_sm)
    img.save(p_cov)
    paths["top_cover_decal"] = str(p_cov)

    # 3. PSU Titanium Spec Label (1024x512)
    p_psu = TEX_DIR / "psu_861a_label.png"
    img = Image.new("RGB", (1024, 512), (186, 192, 198))
    dr = ImageDraw.Draw(img)
    dr.rectangle([48, 48, 976, 464], fill=(246, 248, 250), outline=(40, 48, 58), width=4)
    dr.rectangle([48, 48, 976, 132], fill=(20, 56, 108))
    dr.text((76, 72), "SUPERMICRO  SWITCHING POWER SUPPLY", fill=(255, 255, 255), font=f_lg)
    dr.text((76, 155), "MODEL: PWS-861A-1R   |   860W REDUNDANT", fill=(18, 24, 32), font=f_lg)
    dr.rectangle([720, 150, 945, 232], fill=(32, 38, 46), outline=(180, 192, 204), width=3)
    dr.text((748, 162), "80 PLUS", fill=(240, 245, 250), font=f_md)
    dr.text((742, 194), "TITANIUM", fill=(180, 215, 245), font=f_md)
    dr.text((76, 240), "AC INPUT:  100-127Vac 800W  /  200-240Vac 860W  50-60Hz", fill=(32, 40, 50), font=f_md)
    dr.text((76, 282), "DC OUTPUT: +12V === 71.67A MAX   |   +5Vsb === 4.0A", fill=(32, 40, 50), font=f_md)
    dr.text((76, 328), "HOT-SWAP REDUNDANT CRPS  |  54.5 x 40.25 x 322 mm", fill=(55, 65, 78), font=f_md)
    dr.rectangle([76, 384, 945, 434], fill=(235, 200, 52))
    dr.text((100, 398), "CAUTION: HIGH ENERGY HAZARD  -  PULL GREEN LATCH TO REMOVE", fill=(24, 24, 24), font=f_md)
    img = img.transpose(Image.ROTATE_90)
    img.save(p_psu)
    paths["psu_label"] = str(p_psu)

    # 4. AMD EPYC SP5 Nickel IHS Texture (512x512)
    p_cpu = TEX_DIR / "epyc_sp5_ihs.png"
    img = Image.new("RGB", (512, 512), (192, 198, 205))
    dr = ImageDraw.Draw(img)
    for y in range(0, 512, 4):
        c = 188 + (y % 8)
        dr.line([(0, y), (512, y)], fill=(c, c + 3, c + 6), width=1)
    dr.rectangle([28, 28, 484, 484], outline=(130, 138, 148), width=6)
    dr.text((112, 118), "AMD EPYC", fill=(45, 52, 60), font=_get_font(ImageFont, 54))
    dr.text((118, 194), "9004 / 9005 SERIES", fill=(58, 65, 74), font=_get_font(ImageFont, 26))
    dr.text((146, 242), "SOCKET SP5 (LGA-6096)", fill=(72, 78, 86), font=_get_font(ImageFont, 20))
    dr.text((166, 286), "DIFFUSED IN USA", fill=(84, 90, 98), font=_get_font(ImageFont, 18))
    # Gold pin-1 triangle in corner
    dr.polygon([(46, 466), (46, 412), (100, 466)], fill=(214, 174, 62))
    img.save(p_cpu)
    paths["epyc_ihs"] = str(p_cpu)

    # 5. ToR 25GbE Switch Fascia (1024x256)
    p_tor = TEX_DIR / "tor_switch_fascia.png"
    img = Image.new("RGB", (1024, 256), (26, 30, 38))
    dr = ImageDraw.Draw(img)
    dr.rectangle([10, 10, 1014, 246], outline=(58, 68, 84), width=3)
    dr.rectangle([16, 18, 215, 238], fill=(16, 42, 74))
    dr.text((32, 46), "PROXMOX", fill=(245, 130, 42), font=_get_font(ImageFont, 32))
    dr.text((32, 92), "ToR 25GbE", fill=(235, 244, 252), font=_get_font(ImageFont, 28))
    dr.text((32, 136), "24x SFP28", fill=(120, 205, 248), font=_get_font(ImageFont, 22))
    dr.text((32, 170), "4x 100G QSFP28", fill=(150, 220, 180), font=_get_font(ImageFont, 18))
    for i in range(12):
        px = 236 + i * 48
        dr.text((px + 10, 26), f"{i*2+1:02d}", fill=(180, 195, 210), font=f_sm)
        dr.text((px + 10, 212), f"{i*2+2:02d}", fill=(180, 195, 210), font=f_sm)
    dr.text((836, 26), "100G UPLINKS", fill=(120, 210, 250), font=f_sm)
    img.save(p_tor)
    paths["tor_fascia"] = str(p_tor)

    # 6. 2U UPS Backlit LCD (512x256)
    p_ups = TEX_DIR / "ups_lcd.png"
    img = Image.new("RGB", (512, 256), (10, 34, 62))
    dr = ImageDraw.Draw(img)
    dr.rectangle([8, 8, 504, 248], outline=(48, 182, 242), width=5)
    dr.text((28, 28), "ONLINE UPS 3000VA  [OK]", fill=(96, 232, 255), font=_get_font(ImageFont, 30))
    dr.text((28, 84), "OUT: 230.2V   50.0Hz", fill=(210, 246, 255), font=_get_font(ImageFont, 30))
    dr.text((28, 138), "LOAD: 38% (1.14 kW)", fill=(116, 245, 168), font=_get_font(ImageFont, 28))
    dr.text((28, 192), "BATT: 100%  RUNTIME: 28m", fill=(140, 224, 255), font=_get_font(ImageFont, 26))
    img.save(p_ups)
    paths["ups_lcd"] = str(p_ups)

    # 7. NVMe Drive Caddy Label Strip (512x256)
    p_nvme = TEX_DIR / "nvme_ssd_label.png"
    img = Image.new("RGB", (512, 256), (236, 240, 244))
    dr = ImageDraw.Draw(img)
    dr.rectangle([12, 12, 500, 244], outline=(35, 45, 58), width=4)
    dr.rectangle([12, 12, 500, 74], fill=(18, 86, 152))
    dr.text((28, 28), "ENTERPRISE U.3 NVMe Gen5 SSD", fill=(255, 255, 255), font=_get_font(ImageFont, 26))
    dr.text((28, 94), "CAPACITY: 3.84 TB  |  PCIe 5.0 x4", fill=(22, 28, 36), font=_get_font(ImageFont, 24))
    dr.text((28, 136), "PROXMOX CEPH OSD / ZFS POOL", fill=(18, 94, 58), font=_get_font(ImageFont, 22))
    dr.text((28, 184), "2.5\" 15mm  |  SFF-8639  |  HOT-SWAP", fill=(72, 82, 94), font=_get_font(ImageFont, 20))
    img.save(p_nvme)
    paths["nvme_ssd_label"] = str(p_nvme)

    return paths


def _make_pbr(
    name: str,
    base_color=(0.5, 0.5, 0.5, 1.0),
    metallic: float = 0.0,
    roughness: float = 0.5,
    coat_weight: float = 0.0,
    emission_color=None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    image_path: str = "",
):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    bsdf.inputs["Base Color"].default_value = tuple(base_color)
    bsdf.inputs["Metallic"].default_value = float(metallic)
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Coat Weight"].default_value = float(coat_weight)
    bsdf.inputs["Alpha"].default_value = float(alpha)
    if emission_strength > 0.0:
        bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
        if emission_color is not None:
            bsdf.inputs["Emission Color"].default_value = tuple(emission_color)

    if alpha < 0.999:
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        if hasattr(mat, "use_backface_culling"):
            mat.use_backface_culling = False

    if image_path and os.path.exists(image_path):
        img = bpy.data.images.load(image_path, check_existing=True)
        try:
            img.pack()
        except Exception:
            pass
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.location = (-360, 260)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_strength > 0.0 and emission_color is None:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])

    return mat


def build_materials(glb_safe: bool = True) -> dict:
    """Build shared Blender 4.5 LTS PBR material library (glb_safe: zero transmission)."""
    tex = _generate_procedural_textures()
    m = {}

    # Rack & Chassis metals
    m["rack_frame"] = _make_pbr("Mat_Rack_Frame", (0.045, 0.052, 0.064, 1.0), metallic=0.72, roughness=0.44)
    m["rack_rail"] = _make_pbr("Mat_Rack_Rail", (0.48, 0.51, 0.55, 1.0), metallic=0.88, roughness=0.34)
    m["rack_glass"] = _make_pbr("Mat_Rack_Glass", (0.05, 0.09, 0.14, 1.0), metallic=0.05, roughness=0.14, coat_weight=0.5, alpha=0.22)
    m["chassis_steel"] = _make_pbr("Mat_Chassis_Steel", (0.58, 0.61, 0.65, 1.0), metallic=0.88, roughness=0.30)
    m["chassis_dark"] = _make_pbr("Mat_Chassis_Dark", (0.06, 0.068, 0.082, 1.0), metallic=0.48, roughness=0.42)
    m["chassis_inner"] = _make_pbr("Mat_Chassis_Inner", (0.44, 0.47, 0.51, 1.0), metallic=0.86, roughness=0.36)
    m["top_cover_decal"] = _make_pbr(
        "Mat_Top_Cover_Decal", (0.62, 0.65, 0.68, 1.0), metallic=0.45, roughness=0.32,
        coat_weight=0.15, image_path=tex.get("top_cover_decal", "")
    )

    # Supermicro hardware accents
    m["sm_blue"] = _make_pbr("Mat_Supermicro_Blue", (0.03, 0.24, 0.62, 1.0), metallic=0.05, roughness=0.34)
    m["caddy_red"] = _make_pbr("Mat_Caddy_Red", (0.58, 0.045, 0.055, 1.0), metallic=0.05, roughness=0.32)
    m["psu_green_latch"] = _make_pbr("Mat_PSU_Green_Latch", (0.05, 0.45, 0.16, 1.0), metallic=0.05, roughness=0.35)
    m["plastic_black"] = _make_pbr("Mat_Plastic_Black", (0.035, 0.038, 0.044, 1.0), metallic=0.02, roughness=0.48)
    m["plastic_white"] = _make_pbr("Mat_Plastic_White", (0.76, 0.78, 0.82, 1.0), metallic=0.0, roughness=0.42)
    m["rubber_black"] = _make_pbr("Mat_Rubber_Black", (0.022, 0.024, 0.028, 1.0), metallic=0.0, roughness=0.72)

    # Air shroud (dark smoke translucent polycarbonate, Alpha+BLEND, ZERO transmission!)
    m["air_shroud"] = _make_pbr(
        "Mat_Air_Shroud", (0.04, 0.06, 0.09, 1.0), metallic=0.02, roughness=0.22, coat_weight=0.35, alpha=0.46
    )

    # Electronics, PCBs, Metals
    m["pcb_h13ssw"] = _make_pbr(
        "Mat_PCB_H13SSW", (0.03, 0.22, 0.10, 1.0), metallic=0.08, roughness=0.38,
        coat_weight=0.25, image_path=tex.get("h13ssw_pcb", "")
    )
    m["pcb_green"] = _make_pbr("Mat_PCB_Green", (0.028, 0.20, 0.095, 1.0), metallic=0.08, roughness=0.40, coat_weight=0.22)
    m["pcb_black"] = _make_pbr("Mat_PCB_Black", (0.03, 0.034, 0.042, 1.0), metallic=0.08, roughness=0.36, coat_weight=0.20)
    m["gold"] = _make_pbr("Mat_Gold_Contact", (0.82, 0.58, 0.14, 1.0), metallic=0.98, roughness=0.20)
    m["copper"] = _make_pbr("Mat_Copper_Heatpipe", (0.78, 0.34, 0.16, 1.0), metallic=0.96, roughness=0.22)
    m["aluminum"] = _make_pbr("Mat_Aluminum_Fin", (0.70, 0.73, 0.77, 1.0), metallic=0.93, roughness=0.26)
    m["epyc_ihs"] = _make_pbr(
        "Mat_EPYC_IHS", (0.68, 0.71, 0.75, 1.0), metallic=0.88, roughness=0.24,
        image_path=tex.get("epyc_ihs", "")
    )
    m["silicon_ic"] = _make_pbr("Mat_Silicon_IC", (0.045, 0.048, 0.056, 1.0), metallic=0.08, roughness=0.44)
    m["nvme_label"] = _make_pbr(
        "Mat_NVMe_Label", (0.82, 0.85, 0.88, 1.0), metallic=0.12, roughness=0.38,
        image_path=tex.get("nvme_ssd_label", "")
    )
    m["psu_label"] = _make_pbr(
        "Mat_PSU_Label", (0.64, 0.67, 0.71, 1.0), metallic=0.35, roughness=0.34,
        image_path=tex.get("psu_label", "")
    )
    m["tor_fascia"] = _make_pbr(
        "Mat_ToR_Fascia", (0.14, 0.16, 0.20, 1.0), metallic=0.35, roughness=0.38,
        image_path=tex.get("tor_fascia", "")
    )
    m["ups_lcd"] = _make_pbr(
        "Mat_UPS_LCD", (0.12, 0.45, 0.72, 1.0), metallic=0.0, roughness=0.18,
        emission_strength=1.4, image_path=tex.get("ups_lcd", "")
    )

    # Ports & cables
    m["vga_blue"] = _make_pbr("Mat_VGA_Blue", (0.04, 0.22, 0.66, 1.0), metallic=0.04, roughness=0.38)
    m["usb3_blue"] = _make_pbr("Mat_USB3_Blue", (0.02, 0.28, 0.78, 1.0), metallic=0.04, roughness=0.32)
    m["cable_mcio"] = _make_pbr("Mat_Cable_MCIO", (0.05, 0.09, 0.15, 1.0), metallic=0.04, roughness=0.48)
    m["cable_dac"] = _make_pbr("Mat_Cable_DAC", (0.02, 0.44, 0.72, 1.0), metallic=0.05, roughness=0.40)
    m["cable_power"] = _make_pbr("Mat_Cable_Power", (0.028, 0.030, 0.034, 1.0), metallic=0.02, roughness=0.62)

    # Emissive status LEDs
    m["led_green"] = _make_pbr("Mat_LED_Green", (0.08, 0.92, 0.25, 1.0), roughness=0.2, emission_color=(0.10, 1.0, 0.30, 1.0), emission_strength=4.5)
    m["led_blue"] = _make_pbr("Mat_LED_Blue", (0.08, 0.48, 1.0, 1.0), roughness=0.2, emission_color=(0.10, 0.56, 1.0, 1.0), emission_strength=4.5)
    m["led_amber"] = _make_pbr("Mat_LED_Amber", (1.0, 0.55, 0.05, 1.0), roughness=0.2, emission_color=(1.0, 0.58, 0.06, 1.0), emission_strength=4.0)
    m["led_cyan"] = _make_pbr("Mat_LED_Cyan", (0.05, 0.82, 1.0, 1.0), roughness=0.2, emission_color=(0.08, 0.88, 1.0, 1.0), emission_strength=4.2)

    return m


class MeshBuilder:
    """High-precision millimeter-space bmesh builder that outputs ONE clean multi-material mesh."""

    def __init__(self, name: str, origin_mm, materials: dict):
        self.name = name
        self.origin = Vector(origin_mm)
        self.materials = materials
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self._mat_order = []
        self._mat_idx = {}

    def _get_mat_index(self, mat_key: str) -> int:
        if mat_key not in self._mat_idx:
            self._mat_idx[mat_key] = len(self._mat_order)
            self._mat_order.append(self.materials[mat_key])
        return self._mat_idx[mat_key]

    def _to_local_m(self, pt_mm) -> Vector:
        return (Vector(pt_mm) - self.origin) * MM

    def _assign_box_uvs(self, faces, min_v: Vector, size_v: Vector, top_planar: bool = False, front_planar: bool = False):
        sx = max(size_v.x, 1e-6)
        sy = max(size_v.y, 1e-6)
        sz = max(size_v.z, 1e-6)
        for f in faces:
            n = f.normal
            for loop in f.loops:
                co = loop.vert.co
                u_x = (co.x - min_v.x) / sx
                u_y = (co.y - min_v.y) / sy
                u_z = (co.z - min_v.z) / sz
                if top_planar and abs(n.z) > 0.6:
                    loop[self.uv_layer].uv = (u_x, u_y)
                elif front_planar and abs(n.y) > 0.6:
                    loop[self.uv_layer].uv = (u_x, u_z)
                elif abs(n.z) >= abs(n.x) and abs(n.z) >= abs(n.y):
                    loop[self.uv_layer].uv = (u_x, u_y)
                elif abs(n.y) >= abs(n.x):
                    loop[self.uv_layer].uv = (u_x, u_z)
                else:
                    loop[self.uv_layer].uv = (u_y, u_z)

    def add_box(
        self,
        center_mm,
        size_mm,
        mat_key: str,
        bevel_mm: float = 0.0,
        top_mat: str = "",
        front_mat: str = "",
        rear_mat: str = "",
        rot_euler=(0.0, 0.0, 0.0),
    ):
        """Add an exact box (optionally beveled) centered at center_mm with size_mm [W, D, H]."""
        c_m = self._to_local_m(center_mm)
        s_m = Vector(size_mm) * MM
        mat_i = self._get_mat_index(mat_key)
        top_i = self._get_mat_index(top_mat) if top_mat else mat_i
        front_i = self._get_mat_index(front_mat) if front_mat else mat_i
        rear_i = self._get_mat_index(rear_mat) if rear_mat else mat_i

        ret = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = ret["verts"]
        scale_m = Matrix.Diagonal((s_m.x, s_m.y, s_m.z, 1.0))
        if rot_euler != (0.0, 0.0, 0.0):
            rot_m = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
            xform = Matrix.Translation(c_m) @ rot_m @ scale_m
        else:
            xform = Matrix.Translation(c_m) @ scale_m
        bmesh.ops.transform(self.bm, matrix=xform, verts=verts)

        faces = list({f for v in verts for f in v.link_faces})
        if bevel_mm > 0.0:
            max_bev = min(s_m.x, s_m.y, s_m.z) * 0.24
            bev_w = min(bevel_mm * MM, max_bev)
            if bev_w > 1e-5:
                edges = list({e for v in verts for e in v.link_edges})
                res_b = bmesh.ops.bevel(
                    self.bm,
                    geom=edges,
                    offset=bev_w,
                    segments=1,
                    affect="EDGES",
                    clamp_overlap=True,
                )
                all_v = {v for v in (set(verts) | set(res_b.get("verts", []))) if v.is_valid}
                faces = list({f for v in all_v for f in v.link_faces if f.is_valid})

        for f in faces:
            f.smooth = False
            n = f.normal
            if top_mat and n.z > 0.85:
                f.material_index = top_i
            elif front_mat and n.y < -0.85:
                f.material_index = front_i
            elif rear_mat and n.y > 0.85:
                f.material_index = rear_i
            else:
                f.material_index = mat_i

        min_v = c_m - s_m * 0.5
        if rot_euler != (0.0, 0.0, 0.0):
            inv_r = Euler(rot_euler, "XYZ").to_matrix().inverted()
            sx, sy, sz = max(s_m.x, 1e-6), max(s_m.y, 1e-6), max(s_m.z, 1e-6)
            for f in faces:
                nl = inv_r @ f.normal
                for loop in f.loops:
                    cl = inv_r @ (loop.vert.co - c_m)
                    u_x = (cl.x / sx) + 0.5
                    u_y = (cl.y / sy) + 0.5
                    u_z = (cl.z / sz) + 0.5
                    if front_mat and abs(nl.y) > 0.6:
                        loop[self.uv_layer].uv = (u_x, u_z)
                    elif top_mat and abs(nl.z) > 0.6:
                        loop[self.uv_layer].uv = (u_x, u_y)
                    elif abs(nl.z) >= abs(nl.x) and abs(nl.z) >= abs(nl.y):
                        loop[self.uv_layer].uv = (u_x, u_y)
                    elif abs(nl.y) >= abs(nl.x):
                        loop[self.uv_layer].uv = (u_x, u_z)
                    else:
                        loop[self.uv_layer].uv = (u_y, u_z)
        else:
            self._assign_box_uvs(faces, min_v, s_m, top_planar=bool(top_mat), front_planar=bool(front_mat or rear_mat))

    def add_cylinder(
        self,
        center_mm,
        radius_mm: float,
        length_mm: float,
        mat_key: str,
        axis: str = "Z",
        segments: int = 16,
        smooth: bool = True,
    ):
        c_m = self._to_local_m(center_mm)
        r_m = radius_mm * MM
        l_m = length_mm * MM
        mat_i = self._get_mat_index(mat_key)

        ret = bmesh.ops.create_cone(
            self.bm,
            cap_ends=True,
            cap_tris=False,
            segments=segments,
            radius1=r_m,
            radius2=r_m,
            depth=l_m,
        )
        verts = ret["verts"]
        if axis == "Y":
            rot = Matrix.Rotation(math.radians(90.0), 4, "X")
        elif axis == "X":
            rot = Matrix.Rotation(math.radians(90.0), 4, "Y")
        else:
            rot = Matrix.Identity(4)
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation(c_m) @ rot, verts=verts)

        faces = list({f for v in verts for f in v.link_faces})
        for f in faces:
            f.material_index = mat_i
            # Keep end caps flat, cylinder wall smooth
            if axis == "Z":
                f.smooth = smooth and abs(f.normal.z) < 0.7
            elif axis == "Y":
                f.smooth = smooth and abs(f.normal.y) < 0.7
            else:
                f.smooth = smooth and abs(f.normal.x) < 0.7
            for loop in f.loops:
                loop[self.uv_layer].uv = (0.5, 0.5)

    def add_tube_path(
        self,
        points_mm: list,
        radius_mm: float,
        mat_key: str,
        segments: int = 10,
    ):
        """Sweep a clean smooth circular tube along a 3D polyline (for heatpipes & cables)."""
        if len(points_mm) < 2:
            return
        pts = [self._to_local_m(p) for p in points_mm]
        r_m = radius_mm * MM
        mat_i = self._get_mat_index(mat_key)

        rings = []
        prev_up = Vector((0.0, 0.0, 1.0))
        for i, p in enumerate(pts):
            if i == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif i == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                t1 = (pts[i] - pts[i - 1]).normalized()
                t2 = (pts[i + 1] - pts[i]).normalized()
                tang = (t1 + t2)
                tang = tang.normalized() if tang.length > 1e-6 else t1

            if abs(tang.dot(prev_up)) > 0.92:
                ref = Vector((1.0, 0.0, 0.0)) if abs(tang.x) < 0.8 else Vector((0.0, 1.0, 0.0))
            else:
                ref = prev_up
            side = tang.cross(ref).normalized()
            up = side.cross(tang).normalized()
            prev_up = up

            ring = []
            for s in range(segments):
                ang = 2.0 * math.pi * s / segments
                v = self.bm.verts.new(p + (side * math.cos(ang) + up * math.sin(ang)) * r_m)
                ring.append(v)
            rings.append(ring)

        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(segments):
                sn = (s + 1) % segments
                try:
                    f = self.bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                    f.material_index = mat_i
                    f.smooth = True
                    for loop in f.loops:
                        loop[self.uv_layer].uv = (s / segments, i / max(len(rings) - 1, 1))
                except ValueError:
                    pass

        # Cap ends
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            try:
                f = self.bm.faces.new(list(reversed(ring)) if rev else ring)
                f.material_index = mat_i
                f.smooth = False
                for loop in f.loops:
                    loop[self.uv_layer].uv = (0.5, 0.5)
            except ValueError:
                pass

    def finalize(self, parent=None, collection=None):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()

        for mat in self._mat_order:
            mesh.materials.append(mat)

        obj = bpy.data.objects.new(self.name, mesh)
        obj.location = self.origin * MM
        col = collection or bpy.context.scene.collection
        col.objects.link(obj)
        if parent is not None:
            obj.parent = parent
        return obj


def _configure_cycles_gpu(scene, width: int, height: int, samples: int = 36) -> str:
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transparent_max_bounces = 6
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88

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


def setup_studio_world_and_lights(focus_center: Vector, radius: float) -> None:
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("StudioWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.19, 1.0)
        bg.inputs["Strength"].default_value = 0.75

    # Clean 3-point studio lighting scaled to subassembly radius
    r = max(radius, 0.15)
    lights_cfg = [
        ("KeyLight", "AREA", focus_center + Vector((-1.3 * r, -1.6 * r, 1.5 * r)), 280.0 * r * r, 1.1 * r, (1.0, 0.98, 0.95)),
        ("FillLight", "AREA", focus_center + Vector((1.6 * r, -1.1 * r, 0.9 * r)), 135.0 * r * r, 1.3 * r, (0.85, 0.92, 1.0)),
        ("RimLight", "AREA", focus_center + Vector((0.3 * r, 1.7 * r, 1.4 * r)), 180.0 * r * r, 1.0 * r, (0.90, 0.95, 1.0)),
    ]
    for lname, ltype, pos, energy, sz, col in lights_cfg:
        if lname in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[lname], do_unlink=True)
        ldata = bpy.data.lights.new(name=lname, type=ltype)
        ldata.energy = max(energy, 18.0)
        ldata.size = sz
        ldata.color = col
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = pos
        direction = (focus_center - pos).normalized()
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lobj)


def render_batch_preview(
    focus_objs: list,
    out_jpg: Path,
    cam_dir=(-0.72, -1.15, 0.68),
    width: int = 512,
    height: int = 384,
    samples: int = 36,
    lens_mm: float = 42.0,
    dist_mult: float = 2.45,
) -> dict:
    """Render a single <=512px Cycles JPEG framing focus_objs tightly."""
    bpy.context.view_layer.update()
    pts = []
    for obj in focus_objs:
        if obj.type != "MESH":
            continue
        mw = obj.matrix_world
        for corner in obj.bound_box:
            pts.append(mw @ Vector(corner))

    if not pts:
        center = Vector((0.0, 0.0, 0.0))
        radius = 0.5
    else:
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        center = (mn + mx) * 0.5
        radius = max((mx - mn).length * 0.5, 0.06)

    setup_studio_world_and_lights(center, radius)

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = lens_mm
    cam_data.clip_start = 0.005
    cam_data.clip_end = 100.0
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    dvec = Vector(cam_dir).normalized()
    cam_obj.location = center + dvec * (radius * dist_mult)
    cam_obj.rotation_euler = (center - cam_obj.location).normalized().to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj

    scene = bpy.context.scene
    backend = _configure_cycles_gpu(scene, width=min(width, 512), height=min(height, 512), samples=samples)
    scene.render.filepath = str(out_jpg)
    bpy.ops.render.render(write_still=True)

    return {
        "preview_path": str(out_jpg),
        "width_px": min(width, 512),
        "height_px": min(height, 512),
        "bytes": out_jpg.stat().st_size if out_jpg.exists() else 0,
        "backend": backend,
    }


def compute_batch_qa(built_objs: list, spec: dict, batch_name: str, t0: float, extra: dict = None) -> dict:
    """Compute tris, per-component bbox vs spec.json (in mm), and max deviation."""
    bpy.context.view_layer.update()
    spec_by_node = {c["glb_node"]: c for c in spec.get("components", [])}
    tol = float(spec.get("qa_limits", {}).get("tolerance_mm", 2.0))

    total_tris = 0
    per_comp = {}
    max_dev = 0.0
    warnings = []

    for obj in built_objs:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        tris = len(mesh.loop_triangles)
        total_tris += tris

        # Compute local bbox relative to parent frame (in mm)
        ml = obj.matrix_local
        corners_local = [ml @ Vector(c) for c in obj.bound_box]
        mn = Vector((min(p.x for p in corners_local), min(p.y for p in corners_local), min(p.z for p in corners_local))) * 1000.0
        mx = Vector((max(p.x for p in corners_local), max(p.y for p in corners_local), max(p.z for p in corners_local))) * 1000.0
        actual_dim = [round(mx.x - mn.x, 2), round(mx.y - mn.y, 2), round(mx.z - mn.z, 2)]
        actual_pos = [round((mn.x + mx.x) * 0.5, 2), round((mn.y + mx.y) * 0.5, 2), round((mn.z + mx.z) * 0.5, 2)]

        entry = {
            "tris": tris,
            "actual_dim_mm": actual_dim,
            "actual_pos_mm": actual_pos,
        }
        sp = spec_by_node.get(obj.name)
        if sp:
            s_dim = sp["dimensions_mm"]
            s_pos = sp["local_pos_mm"]
            dim_err = [round(abs(actual_dim[i] - s_dim[i]), 2) for i in range(3)]
            pos_err = [round(abs(actual_pos[i] - s_pos[i]), 2) for i in range(3)]
            comp_max = max(max(dim_err), max(pos_err))
            max_dev = max(max_dev, comp_max)
            entry["spec_dim_mm"] = s_dim
            entry["spec_pos_mm"] = s_pos
            entry["dim_err_mm"] = dim_err
            entry["pos_err_mm"] = pos_err
            entry["max_err_mm"] = round(comp_max, 2)
            if comp_max > tol:
                warnings.append(f"{obj.name}: max deviation {comp_max:.2f} mm > tolerance {tol} mm")
        per_comp[obj.name] = entry

    max_tris_limit = int(spec.get("qa_limits", {}).get("max_tris", 300000))
    if total_tris > max_tris_limit:
        warnings.append(f"total_tris {total_tris} exceeds limit {max_tris_limit}")

    payload = {
        "batch": batch_name,
        "status": "ok" if not warnings else "warn",
        "duration_sec": round(time.time() - t0, 2),
        "object_count": len(per_comp),
        "total_tris": total_tris,
        "max_deviation_mm_vs_spec": round(max_dev, 2),
        "tolerance_mm": tol,
        "warnings": warnings,
        "per_component_bbox_mm": per_comp,
    }
    if extra:
        payload.update(extra)
    return payload
