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
    """Generate full paired PBR textures (Albedo + Roughness/RM + Normal <=2048px) via textures_pbr."""
    import textures_pbr as tpbr
    return tpbr.generate_all_pbr_textures(TEX_DIR)


def _load_packed_image(image_path: str, colorspace: str = "sRGB"):
    if not image_path or not os.path.exists(image_path):
        return None
    img = bpy.data.images.load(image_path, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    try:
        img.pack()
    except Exception:
        pass
    return img


def _get_gltf_output_group():
    """Return or create Blender 4.5 LTS 'glTF Material Output' node group with 'Occlusion' input
    so io_scene_gltf2 exports real glTF 2.0 occlusionTexture (aoMap) from ORM Red channel.
    """
    ng = bpy.data.node_groups.get("glTF Material Output")
    if ng is None:
        ng = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        if hasattr(ng, "interface"):
            ng.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return ng


def _make_pbr(
    name: str,
    base_color=(0.5, 0.5, 0.5, 1.0),
    metallic: float = 0.0,
    roughness: float = 0.5,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.12,
    anisotropic: float = 0.0,
    anisotropic_rotation: float = 0.0,
    emission_color=None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    image_path: str = "",
    roughness_path: str = "",
    rm_path: str = "",
    normal_path: str = "",
    normal_strength: float = 0.6,
    use_occlusion: bool = True,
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
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = float(coat_roughness)
    if anisotropic > 0.0 and "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = float(anisotropic)
    if anisotropic_rotation != 0.0 and "Anisotropic Rotation" in bsdf.inputs:
        bsdf.inputs["Anisotropic Rotation"].default_value = float(anisotropic_rotation)
    bsdf.inputs["Alpha"].default_value = float(alpha)
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.0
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

    # Base Color (sRGB)
    img_col = _load_packed_image(image_path, "sRGB")
    if img_col is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img_col
        tex.location = (-420, 320)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_strength > 0.0 and emission_color is None:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])

    # Packed ORM map (R=Occlusion, G=Roughness, B=Metallic — native glTF 2.0 ORM convention!)
    img_rm = _load_packed_image(rm_path, "Non-Color")
    if img_rm is not None:
        tex_rm = nt.nodes.new("ShaderNodeTexImage")
        tex_rm.image = img_rm
        tex_rm.location = (-560, 20)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (-260, 20)
        nt.links.new(tex_rm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        if use_occlusion:
            gltf_grp = nt.nodes.new("ShaderNodeGroup")
            gltf_grp.node_tree = _get_gltf_output_group()
            gltf_grp.location = (80, -240)
            if "Occlusion" in gltf_grp.inputs:
                nt.links.new(sep.outputs["Red"], gltf_grp.inputs["Occlusion"])
    else:
        img_rgh = _load_packed_image(roughness_path, "Non-Color")
        if img_rgh is not None:
            tex_r = nt.nodes.new("ShaderNodeTexImage")
            tex_r.image = img_rgh
            tex_r.location = (-420, 20)
            nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    # Tangent-Space OpenGL Normal Map (Non-Color -> ShaderNodeNormalMap)
    img_nrm = _load_packed_image(normal_path, "Non-Color")
    if img_nrm is not None:
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img_nrm
        tex_n.location = (-560, -280)
        nrm_node = nt.nodes.new("ShaderNodeNormalMap")
        nrm_node.space = "TANGENT"
        nrm_node.inputs["Strength"].default_value = float(normal_strength)
        nrm_node.location = (-240, -280)
        nt.links.new(tex_n.outputs["Color"], nrm_node.inputs["Color"])
        nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_materials(glb_safe: bool = True) -> dict:
    """Build photorealistic Blender 4.5 LTS PBR material library (glb_safe: zero transmission)."""
    tex = _generate_procedural_textures()
    m = {}

    # Rack & Chassis powder-coated steel (ORM + micro orange-peel normal), brushed aluminum (anisotropic),
    # authentic Supermicro SECC galvanized zinc-spangle interior steel, and perforated honeycomb
    m["rack_frame"] = _make_pbr(
        "Mat_Rack_Frame", (0.022, 0.026, 0.034, 1.0), metallic=0.32, roughness=0.56,
        image_path=tex.get("powder_albedo", ""),
        rm_path=tex.get("powder_orm", ""),
        normal_path=tex.get("powder_normal", ""),
        normal_strength=0.52,
    )
    m["rack_rail"] = _make_pbr(
        "Mat_Rack_Rail", (0.54, 0.57, 0.61, 1.0), metallic=0.88, roughness=0.32,
        anisotropic=0.55, anisotropic_rotation=0.25,
        rm_path=tex.get("brushed_orm", ""),
        normal_path=tex.get("brushed_normal", ""),
        normal_strength=0.32,
    )
    m["rack_eia_rail"] = _make_pbr(
        "Mat_Rack_EIA_Rail", (0.58, 0.61, 0.65, 1.0), metallic=0.78, roughness=0.34,
        anisotropic=0.45,
        image_path=tex.get("rack_eia_rail", ""),
        roughness_path=tex.get("brushed_roughness", ""),
        normal_path=tex.get("rack_eia_rail_normal", ""),
        normal_strength=0.80,
    )
    m["hex_perf"] = _make_pbr(
        "Mat_Hex_Perforation", (0.08, 0.09, 0.11, 1.0), metallic=0.55, roughness=0.50,
        image_path=tex.get("hex_albedo", ""),
        rm_path=tex.get("hex_rm", ""),
        normal_path=tex.get("hex_normal", ""),
        normal_strength=0.88,
    )
    # Smoked rack side inspection accent (Alpha + BLEND ONLY, zero KHR_materials_transmission)
    m["rack_glass"] = _make_pbr(
        "Mat_Rack_Glass", (0.025, 0.045, 0.075, 1.0), metallic=0.10, roughness=0.12,
        coat_weight=0.55, alpha=0.22,
    )
    m["chassis_steel"] = _make_pbr(
        "Mat_Chassis_Steel", (0.64, 0.67, 0.71, 1.0), metallic=0.88, roughness=0.28,
        anisotropic=0.65, anisotropic_rotation=0.25,
        image_path=tex.get("brushed_albedo", ""),
        rm_path=tex.get("brushed_orm", ""),
        normal_path=tex.get("brushed_normal", ""),
        normal_strength=0.38,
    )
    m["chassis_dark"] = _make_pbr(
        "Mat_Chassis_Dark", (0.032, 0.037, 0.046, 1.0), metallic=0.42, roughness=0.52,
        image_path=tex.get("powder_albedo", ""),
        rm_path=tex.get("powder_orm", ""),
        normal_path=tex.get("powder_normal", ""),
        normal_strength=0.40,
    )
    # Authentic Supermicro SECC galvanized zinc-spangle interior chassis steel
    m["chassis_inner"] = _make_pbr(
        "Mat_Chassis_Inner", (0.56, 0.59, 0.64, 1.0), metallic=0.88, roughness=0.36,
        anisotropic=0.35, anisotropic_rotation=0.0,
        image_path=tex.get("secc_albedo", ""),
        rm_path=tex.get("secc_orm", ""),
        normal_path=tex.get("secc_normal", ""),
        normal_strength=0.42,
    )
    m["secc_galvanized"] = m["chassis_inner"]
    m["top_cover_decal"] = _make_pbr(
        "Mat_Top_Cover_Decal", (0.64, 0.67, 0.70, 1.0), metallic=0.42, roughness=0.34,
        coat_weight=0.14, anisotropic=0.58, anisotropic_rotation=0.25,
        image_path=tex.get("top_cover_decal", ""),
        roughness_path=tex.get("top_cover_roughness", ""),
        normal_path=tex.get("brushed_normal", ""),
        normal_strength=0.20,
    )

    # Supermicro hardware accents & plastics
    m["sm_blue"] = _make_pbr("Mat_Supermicro_Blue", (0.025, 0.24, 0.66, 1.0), metallic=0.04, roughness=0.32, coat_weight=0.15)
    m["caddy_red"] = _make_pbr("Mat_Caddy_Red", (0.58, 0.04, 0.05, 1.0), metallic=0.04, roughness=0.32, coat_weight=0.12)
    m["psu_green_latch"] = _make_pbr("Mat_PSU_Green_Latch", (0.04, 0.46, 0.16, 1.0), metallic=0.04, roughness=0.34)
    m["plastic_black"] = _make_pbr(
        "Mat_Plastic_Black", (0.026, 0.029, 0.035, 1.0), metallic=0.02, roughness=0.48,
        normal_path=tex.get("powder_normal", ""), normal_strength=0.22,
    )
    m["plastic_white"] = _make_pbr("Mat_Plastic_White", (0.78, 0.80, 0.84, 1.0), metallic=0.0, roughness=0.40)
    m["rubber_black"] = _make_pbr("Mat_Rubber_Black", (0.018, 0.020, 0.024, 1.0), metallic=0.0, roughness=0.76)

    # Air shroud (dark smoke translucent polycarbonate, Alpha+BLEND, ZERO transmission!)
    m["air_shroud"] = _make_pbr(
        "Mat_Air_Shroud", (0.03, 0.048, 0.078, 1.0), metallic=0.02, roughness=0.20, coat_weight=0.38, alpha=0.44
    )

    # Electronics, PCBs (with conformal clearcoat & full ORM contact AO), Metals & Laser-Etched ICs
    m["pcb_h13ssw"] = _make_pbr(
        "Mat_PCB_H13SSW", (0.025, 0.18, 0.085, 1.0), metallic=0.10, roughness=0.36,
        coat_weight=0.35, coat_roughness=0.14,
        image_path=tex.get("h13ssw_pcb_albedo", ""),
        rm_path=tex.get("h13ssw_pcb_rm", ""),
        normal_path=tex.get("h13ssw_pcb_normal", ""),
        normal_strength=0.72,
    )
    m["pcb_green"] = _make_pbr("Mat_PCB_Green", (0.022, 0.18, 0.085, 1.0), metallic=0.08, roughness=0.36, coat_weight=0.35, coat_roughness=0.14)
    m["pcb_black"] = _make_pbr("Mat_PCB_Black", (0.024, 0.028, 0.036, 1.0), metallic=0.08, roughness=0.34, coat_weight=0.28, coat_roughness=0.16)
    m["gold"] = _make_pbr("Mat_Gold_Contact", (0.86, 0.62, 0.16, 1.0), metallic=0.98, roughness=0.16)
    m["emi_copper_finger"] = _make_pbr("Mat_EMI_Beryllium_Copper", (0.82, 0.46, 0.20, 1.0), metallic=0.96, roughness=0.22, anisotropic=0.45)
    m["ceramic_mlcc"] = _make_pbr("Mat_SMD_Ceramic_MLCC", (0.58, 0.36, 0.18, 1.0), metallic=0.04, roughness=0.28, coat_weight=0.25)
    m["ferrule_white"] = _make_pbr("Mat_Fiber_Ceramic_Ferrule", (0.94, 0.95, 0.96, 1.0), metallic=0.0, roughness=0.14, coat_weight=0.40)
    m["copper"] = _make_pbr(
        "Mat_Copper_Heatpipe", (0.84, 0.36, 0.17, 1.0), metallic=0.96, roughness=0.22,
        anisotropic=0.55, anisotropic_rotation=0.25,
        roughness_path=tex.get("brushed_roughness", ""),
        normal_path=tex.get("brushed_normal", ""),
        normal_strength=0.24,
    )
    m["aluminum"] = _make_pbr(
        "Mat_Aluminum_Fin", (0.74, 0.77, 0.81, 1.0), metallic=0.94, roughness=0.24,
        anisotropic=0.68, anisotropic_rotation=0.25,
        rm_path=tex.get("brushed_orm", ""),
        normal_path=tex.get("brushed_normal", ""),
        normal_strength=0.28,
    )
    m["epyc_ihs"] = _make_pbr(
        "Mat_EPYC_IHS", (0.72, 0.75, 0.79, 1.0), metallic=0.90, roughness=0.24,
        anisotropic=0.55,
        image_path=tex.get("epyc_ihs", ""),
        roughness_path=tex.get("brushed_roughness", ""),
        normal_path=tex.get("brushed_normal", ""),
        normal_strength=0.20,
    )
    m["silicon_ic"] = _make_pbr("Mat_Silicon_IC", (0.036, 0.039, 0.046, 1.0), metallic=0.08, roughness=0.42)
    m["ic_laser_atlas"] = _make_pbr(
        "Mat_IC_Laser_Atlas", (0.14, 0.15, 0.17, 1.0), metallic=0.08, roughness=0.46,
        image_path=tex.get("ic_atlas_albedo", ""),
        rm_path=tex.get("ic_atlas_orm", ""),
        normal_path=tex.get("ic_atlas_normal", ""),
        normal_strength=0.65,
    )
    m["vrm_choke_r22"] = _make_pbr(
        "Mat_VRM_Choke_R22", (0.14, 0.15, 0.17, 1.0), metallic=0.22, roughness=0.44,
        image_path=tex.get("vrm_choke_r22", ""),
        normal_path=tex.get("powder_normal", ""),
        normal_strength=0.28,
    )
    m["nvme_caddy_front"] = _make_pbr(
        "Mat_NVMe_Caddy_Front", (0.14, 0.16, 0.19, 1.0), metallic=0.22, roughness=0.42,
        image_path=tex.get("nvme_caddy_front", ""),
        normal_path=tex.get("nvme_caddy_front_normal", ""),
        normal_strength=0.68,
    )
    m["nvme_label"] = _make_pbr(
        "Mat_NVMe_Label", (0.82, 0.85, 0.88, 1.0), metallic=0.10, roughness=0.38,
        image_path=tex.get("nvme_ssd_label", ""),
    )
    m["psu_label"] = _make_pbr(
        "Mat_PSU_Label", (0.64, 0.67, 0.71, 1.0), metallic=0.28, roughness=0.36,
        image_path=tex.get("psu_label", ""),
    )
    m["fan_hub"] = _make_pbr(
        "Mat_Fan_Hub_Sticker", (0.68, 0.70, 0.74, 1.0), metallic=0.08, roughness=0.42,
        image_path=tex.get("fan_hub_sticker", ""),
    )
    m["tor_fascia"] = _make_pbr(
        "Mat_ToR_Fascia", (0.12, 0.14, 0.18, 1.0), metallic=0.32, roughness=0.38,
        image_path=tex.get("tor_fascia", ""),
    )
    m["ups_lcd"] = _make_pbr(
        "Mat_UPS_LCD", (0.12, 0.45, 0.72, 1.0), metallic=0.0, roughness=0.18,
        emission_strength=1.6, image_path=tex.get("ups_lcd", ""),
    )
    m["pdu_meter_a"] = _make_pbr(
        "Mat_PDU_Meter_A", (0.85, 0.14, 0.12, 1.0), metallic=0.0, roughness=0.22,
        emission_strength=1.8, image_path=tex.get("pdu_meter_a", ""),
    )
    m["pdu_meter_b"] = _make_pbr(
        "Mat_PDU_Meter_B", (0.12, 0.56, 0.92, 1.0), metallic=0.0, roughness=0.22,
        emission_strength=1.8, image_path=tex.get("pdu_meter_b", ""),
    )
    m["pdu_red_accent"] = _make_pbr("Mat_PDU_Red_Accent", (0.68, 0.055, 0.065, 1.0), metallic=0.05, roughness=0.34, coat_weight=0.12)
    m["pdu_blue_accent"] = _make_pbr("Mat_PDU_Blue_Accent", (0.035, 0.30, 0.78, 1.0), metallic=0.05, roughness=0.34, coat_weight=0.12)
    m["psu_920p_label"] = _make_pbr(
        "Mat_PSU_920P_Label", (0.64, 0.67, 0.71, 1.0), metallic=0.28, roughness=0.36,
        image_path=tex.get("psu_920p_label", ""),
    )

    # Western Digital Ultrastar DC SN861 (16TB NVMe) & DC HC590 (26TB HelioSeal) + JBOD LFF materials
    m["wd_sn861_label"] = _make_pbr(
        "Mat_WD_SN861_Label", (0.84, 0.87, 0.90, 1.0), metallic=0.08, roughness=0.36,
        image_path=tex.get("wd_sn861_label", ""),
    )
    m["wd_sn861_pcb"] = _make_pbr(
        "Mat_WD_SN861_PCB", (0.024, 0.16, 0.10, 1.0), metallic=0.12, roughness=0.36,
        coat_weight=0.35, coat_roughness=0.14,
        image_path=tex.get("wd_sn861_pcb", ""),
        normal_path=tex.get("wd_sn861_pcb_normal", ""),
        normal_strength=0.65,
    )
    m["wd_hc590_label"] = _make_pbr(
        "Mat_WD_HC590_Label", (0.76, 0.79, 0.83, 1.0), metallic=0.32, roughness=0.30,
        coat_weight=0.14, anisotropic=0.45,
        image_path=tex.get("wd_hc590_label", ""),
        normal_path=tex.get("brushed_normal", ""),
        normal_strength=0.16,
    )
    m["wd_hc590_pcb"] = _make_pbr(
        "Mat_WD_HC590_PCB", (0.022, 0.17, 0.14, 1.0), metallic=0.12, roughness=0.36,
        coat_weight=0.35, coat_roughness=0.14,
        image_path=tex.get("wd_hc590_pcb", ""),
        normal_path=tex.get("wd_hc590_pcb_normal", ""),
        normal_strength=0.65,
    )
    m["jbod_lff_front"] = _make_pbr(
        "Mat_JBOD_LFF_Front", (0.14, 0.16, 0.19, 1.0), metallic=0.22, roughness=0.42,
        image_path=tex.get("jbod_lff_front", ""),
        normal_path=tex.get("jbod_lff_front_normal", ""),
        normal_strength=0.68,
    )
    m["mirror_platter"] = _make_pbr(
        "Mat_Mirror_Platter", (0.94, 0.96, 0.99, 1.0), metallic=1.0, roughness=0.04,
        coat_weight=0.28, anisotropic=0.85, anisotropic_rotation=0.0,
    )
    m["tim_pad_pink"] = _make_pbr("Mat_TIM_Pad_Pink", (0.88, 0.40, 0.56, 1.0), metallic=0.0, roughness=0.68)
    m["tim_pad_blue"] = _make_pbr("Mat_TIM_Pad_Blue", (0.20, 0.56, 0.86, 1.0), metallic=0.0, roughness=0.68)
    m["plp_cap_yellow"] = _make_pbr("Mat_PLP_Cap_Yellow", (0.94, 0.72, 0.06, 1.0), metallic=0.06, roughness=0.34, coat_weight=0.15)
    m["ramp_orange"] = _make_pbr("Mat_HSA_Ramp_Orange", (0.96, 0.34, 0.02, 1.0), metallic=0.0, roughness=0.32)
    m["silicon_die_irid"] = _make_pbr(
        "Mat_Silicon_Die_Iridescent", (0.14, 0.22, 0.36, 1.0), metallic=0.88, roughness=0.08,
        coat_weight=0.68, image_path=tex.get("silicon_die_irid", ""),
    )
    m["acoustic_foam_white"] = _make_pbr("Mat_Acoustic_Foam_White", (0.86, 0.87, 0.88, 1.0), metallic=0.0, roughness=0.84)
    m["desiccant_white"] = _make_pbr("Mat_Helio_Filter_White", (0.90, 0.91, 0.93, 1.0), metallic=0.0, roughness=0.62)
    m["patch_panel_front"] = _make_pbr(
        "Mat_Patch_Panel_Front", (0.14, 0.16, 0.19, 1.0), metallic=0.32, roughness=0.38,
        image_path=tex.get("patch_panel_front", ""),
    )
    m["oob_switch_front"] = _make_pbr(
        "Mat_OOB_Switch_Front", (0.14, 0.16, 0.20, 1.0), metallic=0.30, roughness=0.38,
        image_path=tex.get("oob_switch_front", ""),
    )

    # Ports & structured rack cables (with braided nylon sleeve normal + ORM on SAS4 & 2N Power)
    m["vga_blue"] = _make_pbr("Mat_VGA_Blue", (0.04, 0.22, 0.68, 1.0), metallic=0.04, roughness=0.36)
    m["usb3_blue"] = _make_pbr("Mat_USB3_Blue", (0.02, 0.28, 0.80, 1.0), metallic=0.04, roughness=0.30)
    m["cable_mcio"] = _make_pbr("Mat_Cable_MCIO", (0.045, 0.08, 0.13, 1.0), metallic=0.04, roughness=0.46)
    m["cable_dac"] = _make_pbr("Mat_Cable_DAC_Cyan", (0.02, 0.56, 0.86, 1.0), metallic=0.06, roughness=0.36, coat_weight=0.15)
    m["cable_dac_amber"] = _make_pbr("Mat_Cable_DAC_Amber", (0.90, 0.38, 0.02, 1.0), metallic=0.06, roughness=0.36, coat_weight=0.15)
    m["cable_sas_violet"] = _make_pbr(
        "Mat_Cable_SAS4_Violet", (0.34, 0.11, 0.68, 1.0), metallic=0.08, roughness=0.42, coat_weight=0.12,
        rm_path=tex.get("cable_braid_orm", ""),
        normal_path=tex.get("cable_braid_normal", ""),
        normal_strength=0.78,
    )
    m["cable_ipmi_yellow"] = _make_pbr("Mat_Cable_IPMI_Yellow", (0.92, 0.72, 0.04, 1.0), metallic=0.02, roughness=0.42)
    m["cable_fiber_aqua"] = _make_pbr("Mat_Cable_Fiber_OM4_Aqua", (0.04, 0.78, 0.86, 1.0), metallic=0.02, roughness=0.30, coat_weight=0.20)
    m["cable_patch_blue"] = _make_pbr("Mat_Cable_Patch_Blue", (0.05, 0.34, 0.84, 1.0), metallic=0.02, roughness=0.42)
    m["cable_power"] = _make_pbr(
        "Mat_Cable_Power_Black", (0.022, 0.024, 0.028, 1.0), metallic=0.04, roughness=0.52,
        rm_path=tex.get("cable_braid_orm", ""),
        normal_path=tex.get("cable_braid_normal", ""),
        normal_strength=0.55,
    )
    m["cable_power_blue"] = _make_pbr(
        "Mat_Cable_Power_Blue", (0.03, 0.20, 0.56, 1.0), metallic=0.04, roughness=0.48,
        rm_path=tex.get("cable_braid_orm", ""),
        normal_path=tex.get("cable_braid_normal", ""),
        normal_strength=0.55,
    )
    m["cable_pe_ground"] = _make_pbr(
        "Mat_Cable_PE_Ground", (0.55, 0.72, 0.12, 1.0), metallic=0.02, roughness=0.44,
        image_path=tex.get("cable_pe_ground", ""),
    )
    m["cable_label_sleeve"] = _make_pbr(
        "Mat_Cable_Label_Sleeve", (0.92, 0.82, 0.14, 1.0), metallic=0.02, roughness=0.44,
        image_path=tex.get("cable_labels", ""),
    )

    # 6 Dedicated Emissive Status LED Materials (exact names for Three.js runtime animation!)
    m["led_power_green"] = _make_pbr(
        "SM_LED_Power_Green", (0.08, 0.94, 0.28, 1.0), roughness=0.18,
        emission_color=(0.10, 1.0, 0.32, 1.0), emission_strength=4.8,
    )
    m["led_uid_blue"] = _make_pbr(
        "SM_LED_UID_Blue", (0.08, 0.48, 1.0, 1.0), roughness=0.18,
        emission_color=(0.10, 0.56, 1.0, 1.0), emission_strength=4.8,
    )
    m["led_nvme_act"] = _make_pbr(
        "SM_LED_NVMe_Act", (0.05, 0.78, 1.0, 1.0), roughness=0.18,
        emission_color=(0.06, 0.84, 1.0, 1.0), emission_strength=4.5,
    )
    m["led_psu_ok"] = _make_pbr(
        "SM_LED_PSU_OK", (0.06, 0.92, 0.34, 1.0), roughness=0.18,
        emission_color=(0.08, 1.0, 0.38, 1.0), emission_strength=4.6,
    )
    m["led_nic_link"] = _make_pbr(
        "SM_LED_NIC_Link", (0.04, 0.86, 0.96, 1.0), roughness=0.18,
        emission_color=(0.06, 0.92, 1.0, 1.0), emission_strength=4.6,
    )
    m["led_drive_fault_red"] = _make_pbr(
        "SM_LED_Drive_Fault_Red", (0.28, 0.02, 0.02, 1.0), roughness=0.22,
        emission_color=(1.0, 0.06, 0.04, 1.0), emission_strength=0.45,
    )
    m["led_amber"] = _make_pbr(
        "Mat_LED_Amber", (1.0, 0.52, 0.04, 1.0), roughness=0.20,
        emission_color=(1.0, 0.55, 0.05, 1.0), emission_strength=4.2,
    )
    # Backward-compatible aliases
    m["led_green"] = m["led_power_green"]
    m["led_blue"] = m["led_uid_blue"]
    m["led_cyan"] = m["led_nic_link"]

    return m


# Metric UV tile sizes (in meters) for world-consistent tiling PBR materials
_TILED_UV_SCALE_M = {
    "rack_frame": 0.16,
    "chassis_dark": 0.14,
    "plastic_black": 0.12,
    "chassis_steel": 0.18,
    "chassis_inner": 0.16,
    "secc_galvanized": 0.16,
    "rack_rail": 0.18,
    "aluminum": 0.15,
    "copper": 0.14,
    "hex_perf": 0.15,
    "cable_sas_violet": 0.045,
    "cable_power": 0.055,
    "cable_power_blue": 0.055,
}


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
        self._idx_to_key = {}

    def _get_mat_index(self, mat_key: str) -> int:
        if mat_key not in self._mat_idx:
            idx = len(self._mat_order)
            self._mat_idx[mat_key] = idx
            self._idx_to_key[idx] = mat_key
            self._mat_order.append(self.materials[mat_key])
        return self._mat_idx[mat_key]

    def _to_local_m(self, pt_mm) -> Vector:
        return (Vector(pt_mm) - self.origin) * MM

    def _assign_box_uvs(self, faces, min_v: Vector, size_v: Vector, top_planar: bool = False, front_planar: bool = False, top_uv_rect=None):
        sx = max(size_v.x, 1e-6)
        sy = max(size_v.y, 1e-6)
        sz = max(size_v.z, 1e-6)
        for f in faces:
            n = f.normal
            mkey = self._idx_to_key.get(f.material_index, "")
            tile_m = _TILED_UV_SCALE_M.get(mkey, 0.0)
            is_decal_face = (
                (top_planar and n.z > 0.85)
                or (front_planar and abs(n.y) > 0.85)
                or tile_m <= 0.0
            )
            for loop in f.loops:
                co = loop.vert.co
                if not is_decal_face and tile_m > 0.0:
                    if abs(n.z) >= abs(n.x) and abs(n.z) >= abs(n.y):
                        loop[self.uv_layer].uv = (co.x / tile_m, co.y / tile_m)
                    elif abs(n.y) >= abs(n.x):
                        loop[self.uv_layer].uv = (co.x / tile_m, co.z / tile_m)
                    else:
                        loop[self.uv_layer].uv = (co.y / tile_m, co.z / tile_m)
                else:
                    u_x = (co.x - min_v.x) / sx
                    u_y = (co.y - min_v.y) / sy
                    u_z = (co.z - min_v.z) / sz
                    if top_planar and abs(n.z) > 0.6:
                        if top_uv_rect is not None:
                            ru0, rv0, ru1, rv1 = top_uv_rect
                            loop[self.uv_layer].uv = (ru0 + u_x * (ru1 - ru0), rv0 + u_y * (rv1 - rv0))
                        else:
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
        top_uv_rect=None,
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
                        if top_uv_rect is not None:
                            ru0, rv0, ru1, rv1 = top_uv_rect
                            loop[self.uv_layer].uv = (ru0 + u_x * (ru1 - ru0), rv0 + u_y * (rv1 - rv0))
                        else:
                            loop[self.uv_layer].uv = (u_x, u_y)
                    elif abs(nl.z) >= abs(nl.x) and abs(nl.z) >= abs(nl.y):
                        loop[self.uv_layer].uv = (u_x, u_y)
                    elif abs(nl.y) >= abs(nl.x):
                        loop[self.uv_layer].uv = (u_x, u_z)
                    else:
                        loop[self.uv_layer].uv = (u_y, u_z)
        else:
            self._assign_box_uvs(
                faces, min_v, s_m,
                top_planar=bool(top_mat),
                front_planar=bool(front_mat or rear_mat),
                top_uv_rect=top_uv_rect,
            )

    def add_cylinder(
        self,
        center_mm,
        radius_mm: float,
        length_mm: float,
        mat_key: str,
        axis: str = "Z",
        segments: int = 16,
        smooth: bool = True,
        cap_mat: str = "",
    ):
        c_m = self._to_local_m(center_mm)
        r_m = max(radius_mm * MM, 1e-6)
        l_m = max(length_mm * MM, 1e-6)
        mat_i = self._get_mat_index(mat_key)
        cap_i = self._get_mat_index(cap_mat) if cap_mat else mat_i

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
            if axis == "Z":
                is_cap = abs(f.normal.z) >= 0.7
            elif axis == "Y":
                is_cap = abs(f.normal.y) >= 0.7
            else:
                is_cap = abs(f.normal.x) >= 0.7

            f.material_index = cap_i if (is_cap and cap_mat) else mat_i
            f.smooth = smooth and (not is_cap)

            for loop in f.loops:
                d = loop.vert.co - c_m
                if is_cap:
                    if axis == "Y":
                        loop[self.uv_layer].uv = (0.5 + d.x / (2.0 * r_m), 0.5 + d.z / (2.0 * r_m))
                    elif axis == "X":
                        loop[self.uv_layer].uv = (0.5 + d.y / (2.0 * r_m), 0.5 + d.z / (2.0 * r_m))
                    else:
                        loop[self.uv_layer].uv = (0.5 + d.x / (2.0 * r_m), 0.5 + d.y / (2.0 * r_m))
                else:
                    if axis == "Y":
                        ang = math.atan2(d.z, d.x) / (2.0 * math.pi) + 0.5
                        loop[self.uv_layer].uv = (ang, d.y / l_m + 0.5)
                    elif axis == "X":
                        ang = math.atan2(d.z, d.y) / (2.0 * math.pi) + 0.5
                        loop[self.uv_layer].uv = (ang, d.x / l_m + 0.5)
                    else:
                        ang = math.atan2(d.y, d.x) / (2.0 * math.pi) + 0.5
                        loop[self.uv_layer].uv = (ang, d.z / l_m + 0.5)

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

    def add_smooth_cable(
        self,
        waypoints_mm: list,
        radius_mm: float,
        mat_key: str,
        subdivs_per_seg: int = 5,
        segments: int = 10,
    ):
        """Evaluate a smooth Catmull-Rom spline through 3D waypoints and sweep a clean tube."""
        if len(waypoints_mm) < 2:
            return
        vecs = [Vector(p) for p in waypoints_mm]
        if len(vecs) == 2:
            self.add_tube_path(waypoints_mm, radius_mm=radius_mm, mat_key=mat_key, segments=segments)
            return

        # Clamp endpoints by extrapolating virtual start/end control points
        ext = [vecs[0] + (vecs[0] - vecs[1]) * 0.35] + vecs + [vecs[-1] + (vecs[-1] - vecs[-2]) * 0.35]
        sampled = []
        n_segs = len(vecs) - 1
        for i in range(n_segs):
            p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
            steps = subdivs_per_seg if i < n_segs - 1 else subdivs_per_seg + 1
            for s in range(steps):
                t = s / float(subdivs_per_seg)
                t2 = t * t
                t3 = t2 * t
                pt = 0.5 * (
                    (2.0 * p1)
                    + (-p0 + p2) * t
                    + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                    + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                sampled.append([pt.x, pt.y, pt.z])
        self.add_tube_path(sampled, radius_mm=radius_mm, mat_key=mat_key, segments=segments)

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


def _collect_mesh_descendants(obj) -> list:
    """Return obj (if MESH) plus all recursive child MESH descendants."""
    out = []
    if obj.type == "MESH":
        out.append(obj)
    for child in obj.children_recursive:
        if child.type == "MESH":
            out.append(child)
    return out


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
    """Render a single <=512px Cycles JPEG framing focus_objs (and all child meshes) tightly."""
    bpy.context.view_layer.update()
    pts = []
    for root in focus_objs:
        for obj in _collect_mesh_descendants(root):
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
    """Compute tris and per-component union bbox (including recursive child meshes) vs spec.json (in mm)."""
    bpy.context.view_layer.update()
    spec_by_node = {c["glb_node"]: c for c in spec.get("components", [])}
    tol = float(spec.get("qa_limits", {}).get("tolerance_mm", 2.0))

    total_tris = 0
    per_comp = {}
    max_dev = 0.0
    warnings = []

    for obj in built_objs:
        desc_meshes = _collect_mesh_descendants(obj)
        if not desc_meshes:
            continue
        tris = 0
        for dm in desc_meshes:
            dm.data.calc_loop_triangles()
            tris += len(dm.data.loop_triangles)
        total_tris += tris

        # Compute union bbox in obj.parent's local frame (or world frame if unparented)
        parent_inv = obj.parent.matrix_world.inverted() if obj.parent is not None else Matrix.Identity(4)
        corners_local = []
        for dm in desc_meshes:
            rel_m = parent_inv @ dm.matrix_world
            for c in dm.bound_box:
                corners_local.append(rel_m @ Vector(c))

        mn = Vector((min(p.x for p in corners_local), min(p.y for p in corners_local), min(p.z for p in corners_local))) * 1000.0
        mx = Vector((max(p.x for p in corners_local), max(p.y for p in corners_local), max(p.z for p in corners_local))) * 1000.0
        actual_dim = [round(mx.x - mn.x, 2), round(mx.y - mn.y, 2), round(mx.z - mn.z, 2)]
        actual_pos = [round((mn.x + mx.x) * 0.5, 2), round((mn.y + mx.y) * 0.5, 2), round((mn.z + mx.z) * 0.5, 2)]

        entry = {
            "tris": tris,
            "child_mesh_count": len(desc_meshes),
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
