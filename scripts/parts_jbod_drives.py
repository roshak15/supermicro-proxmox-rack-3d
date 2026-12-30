"""M10 Enterprise Hot-Swap Storage & Western Digital Drive Anatomy Builder:
1. SM_NVMe_Caddies_10x -> 10 individual hot-swap bays (SM_NVMe_Bay_0 .. SM_NVMe_Bay_9)
   - SM_NVMe_Bay_0 = Explodable 4-layer WD Ultrastar DC SN861 (16 TB, 2.5" U.3 PCIe Gen5 x4,
     exact SFF-8201 69.85 x 100.45 x 15.00 mm):
       * WD_SN861_Caddy
       * WD_SN861_TopCover_TIM
       * WD_SN861_PCB_PLP
       * WD_SN861_BaseTray
   - SM_NVMe_Bay_1..9 = Individual slideable hot-swap 2.5" NVMe carriers.
2. Rack_JBOD_2U_12Bay (U4-U5, Supermicro CSE-826 2U 12-Bay 3.5" LFF SAS4 JBOD)
   -> 12 individual hot-swap slots (JBOD_LFF_Slot_0 .. JBOD_LFF_Slot_11, 4 cols x 3 rows)
   - JBOD_LFF_Slot_0 (top-left bay) = Explodable 4-layer WD Ultrastar DC HC590 (26 TB, 3.5" LFF
     HelioSeal 7200 RPM SAS, exact SFF-8301 101.6 x 147.0 x 26.1 mm):
       * WD_HC590_Caddy_PCB
       * WD_HC590_HelioCover
       * WD_HC590_Platters_11x  (local origin centered on exact FDB spindle axis for runtime spin!)
       * WD_HC590_HSA_VCM
   - JBOD_LFF_Slot_1..11 = Individual slideable hot-swap 3.5" LFF carriers.
"""

import math
import sys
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


def _make_empty(name: str, loc_mm, parent=None, collection=None):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.025
    obj.location = Vector(loc_mm) * sm.MM
    col = collection or bpy.context.scene.collection
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


# ---------------------------------------------------------------------------
# 1. SM_NVMe_Caddies_10x -> SM_NVMe_Bay_0..9 + 4-Layer WD Ultrastar DC SN861
# ---------------------------------------------------------------------------
def _build_wd_sn861_layers(bay_root, mats: dict, collection=None) -> list:
    """Build 4 explodable child mesh layers of WD Ultrastar DC SN861 (16TB U.3 SFF-8201)
    inside SM_NVMe_Bay_0 (local origin [0, 0, 0] = bay center: X in [-39,+39], Y in [-62.5,+62.5], Z in [-8.75,+8.75]).
    Drive body occupies exact SFF-8201 [69.85, 100.45, 15.00] mm centered at [0, +6.8, 0] (Y in [-43.4, +57.05], Z in [-7.5, +7.5]).
    """
    bezel_w, ch = 78.0, 17.5
    dw, dd, dh = 69.85, 100.45, 15.00
    dy_c = 6.8  # leaves front bezel Y in [-62.5, -48.5] and rear SFF-8639 at Y = +57..+62.5

    # Layer 1: WD_SN861_Caddy (2.5" Supermicro tool-less hot-swap carrier + LEDs)
    mb1 = sm.MeshBuilder("WD_SN861_Caddy", [0.0, 0.0, 0.0], mats)
    mb1.add_box([0.0, -55.5, 0.0], [bezel_w, 14.0, ch], "plastic_black", bevel_mm=0.7, front_mat="nvme_caddy_front")
    mb1.add_box([-6.0, -61.8, 0.0], [46.0, 1.5, 4.8], "chassis_dark", bevel_mm=0.4)
    mb1.add_box([25.5, -61.7, 0.0], [11.5, 2.2, 11.2], "caddy_red", bevel_mm=0.5)
    mb1.add_box([35.0, -62.0, 3.8], [2.4, 1.4, 2.4], "led_nvme_act")
    mb1.add_box([35.0, -62.0, -3.8], [2.4, 1.4, 2.4], "led_drive_fault_red")
    for sx in (-1.0, 1.0):
        mb1.add_box([sx * 36.2, 6.7, 0.0], [1.8, 110.5, 14.5], "chassis_steel", bevel_mm=0.3)
        mb1.add_box([sx * 37.2, -14.5, 0.0], [1.2, 12.0, 7.0], "aluminum", bevel_mm=0.2)
        mb1.add_box([sx * 37.2, 33.5, 0.0], [1.2, 12.0, 7.0], "aluminum", bevel_mm=0.2)
    o1 = mb1.finalize(parent=bay_root, collection=collection)

    # Layer 2: WD_SN861_TopCover_TIM (Finned CNC anodized top heatsink + underside pink/blue TIM pads)
    mb2 = sm.MeshBuilder("WD_SN861_TopCover_TIM", [0.0, 0.0, 0.0], mats)
    # Main CNC dark aluminum lid plate (Z = +4.4 .. +6.7)
    mb2.add_box([0.0, dy_c, 5.55], [dw, dd, 2.3], "chassis_dark", bevel_mm=0.5)
    # 7 machined CNC longitudinal top cooling fins (Z = +6.7 .. +7.5)
    for fx in (-27.0, -18.0, -9.0, 0.0, 9.0, 18.0, 27.0):
        mb2.add_box([fx, dy_c, 7.1], [3.2, dd - 6.0, 0.8], "aluminum", bevel_mm=0.2)
    # Corner recessed Torx screws on lid
    for sx in (-30.5, 30.5):
        for sy in (dy_c - 45.0, dy_c + 45.0):
            mb2.add_cylinder([sx, sy, 6.8], 1.8, 1.0, "aluminum", axis="Z", segments=10)
    # Thermal Interface Material (TIM) pads adhered to underside of cover (Z = +3.3 .. +4.4)
    mb2.add_box([0.0, dy_c + 14.0, 3.85], [24.0, 24.0, 1.1], "tim_pad_pink", bevel_mm=0.2)   # Controller TIM pad
    mb2.add_box([0.0, dy_c - 14.0, 3.95], [52.0, 36.0, 0.9], "tim_pad_blue", bevel_mm=0.2)   # 8x BiCS NAND TIM pad
    mb2.add_box([-18.0, dy_c + 14.0, 3.95], [10.0, 16.0, 0.9], "tim_pad_pink", bevel_mm=0.2) # DRAM TIM pad
    o2 = mb2.finalize(parent=bay_root, collection=collection)

    # Layer 3: WD_SN861_PCB_PLP (Internal Gen5 NVMe PCB + SFF-8639 + Controller + 2x DRAM + 8x BiCS NAND + PLP Caps)
    mb3 = sm.MeshBuilder("WD_SN861_PCB_PLP", [0.0, 0.0, 0.0], mats)
    # Main emerald enterprise PCB (66.4 x 96.8 x 1.4 mm, Z = -1.2 .. +0.2)
    mb3.add_box([0.0, dy_c, -0.5], [66.4, 96.8, 1.4], "pcb_green", top_mat="wd_sn861_pcb")
    # Rear SFF-8639 (U.3) connector block + gold edge fingers reaching Y = +62.5
    mb3.add_box([0.0, 59.4, -1.8], [38.0, 6.2, 4.8], "plastic_black", bevel_mm=0.3)
    mb3.add_box([0.0, 61.7, -1.8], [34.0, 1.6, 2.6], "gold")
    # Silver-capped WD PCIe Gen5 x4 NVMe Controller ASIC
    mb3.add_box([0.0, dy_c + 14.0, 1.3], [22.0, 22.0, 2.2], "silicon_ic", bevel_mm=0.3)
    mb3.add_box([0.0, dy_c + 14.0, 2.55], [19.5, 19.5, 0.6], "aluminum", bevel_mm=0.15)
    # 2x LPDDR4 DRAM Cache ICs flanking controller
    for dx in (-20.0, 20.0):
        mb3.add_box([dx, dy_c + 14.0, 1.0], [10.5, 15.0, 1.6], "silicon_ic", bevel_mm=0.2)
    # 8x BiCS 3D TLC NAND Flash packages (4 cols x 2 rows = 16 TB)
    for nx in (-22.5, -7.5, 7.5, 22.5):
        for ny in (dy_c - 6.0, dy_c - 22.0):
            mb3.add_box([nx, ny, 1.05], [12.5, 13.5, 1.7], "silicon_ic", bevel_mm=0.2)
    # Prominent Bank of 8x Enterprise Power-Loss Protection (PLP) Capacitors along front edge!
    for idx, cx in enumerate([-26.0, -18.5, -11.0, -3.5, 3.5, 11.0, 18.5, 26.0]):
        cap_mat = "plp_cap_yellow" if idx % 2 == 0 else "chassis_dark"
        mb3.add_box([cx, dy_c - 38.5, 1.55], [5.8, 9.6, 2.7], cap_mat, bevel_mm=0.4)
        mb3.add_box([cx, dy_c - 42.8, 1.55], [5.8, 1.2, 2.5], "aluminum")
        mb3.add_box([cx, dy_c - 34.2, 1.55], [5.8, 1.2, 2.5], "aluminum")
    # PMIC power stage & gold test pads near rear
    mb3.add_box([0.0, dy_c + 34.0, 1.0], [14.0, 10.0, 1.6], "silicon_ic")
    for gx in (-24.0, -16.0, 16.0, 24.0):
        mb3.add_cylinder([gx, dy_c + 34.0, 1.1], 2.2, 1.8, "aluminum", axis="Z", segments=10)
    o3 = mb3.finalize(parent=bay_root, collection=collection)

    # Layer 4: WD_SN861_BaseTray (Milled aluminum bottom tray + 1024px WD Ultrastar DC SN861 label)
    mb4 = sm.MeshBuilder("WD_SN861_BaseTray", [0.0, 0.0, 0.0], mats)
    # Solid milled aluminum base plate (Z = -7.5 .. -3.7) with crisp WD SN861 label on top/bottom
    mb4.add_box([0.0, dy_c, -5.6], [dw, dd, 3.8], "aluminum", bevel_mm=0.5, top_mat="wd_sn861_label")
    # Low perimeter milled housing rails (Z = -3.7 .. +4.1)
    for sx in (-1.0, 1.0):
        mb4.add_box([sx * (dw * 0.5 - 0.8), dy_c, 0.2], [1.6, dd, 7.8], "aluminum", bevel_mm=0.25)
    mb4.add_box([0.0, dy_c - dd * 0.5 + 1.0, 0.2], [dw - 3.2, 2.0, 7.8], "aluminum", bevel_mm=0.25)
    o4 = mb4.finalize(parent=bay_root, collection=collection)

    return [o1, o2, o3, o4]


def _build_nvme_bay_simple(name: str, rel_loc_mm, mats: dict, parent, collection=None):
    """Build a single-mesh hot-swap 2.5" NVMe carrier + WD Ultrastar DC SN861 drive for Bays 1..9."""
    bezel_w, ch = 78.0, 17.5
    dw, dd, dh = 69.85, 100.45, 15.00
    dy_c = 6.8

    mb = sm.MeshBuilder(name, rel_loc_mm, mats)
    rx, ry, rz = rel_loc_mm
    # Front perforated bezel + handle + maroon release latch + dual LEDs
    mb.add_box([rx, ry - 55.5, rz], [bezel_w, 14.0, ch], "plastic_black", bevel_mm=0.7, front_mat="nvme_caddy_front")
    mb.add_box([rx - 6.0, ry - 61.8, rz], [46.0, 1.5, 4.8], "chassis_dark", bevel_mm=0.4)
    mb.add_box([rx + 25.5, ry - 61.7, rz], [11.5, 2.2, 11.2], "caddy_red", bevel_mm=0.5)
    mb.add_box([rx + 35.0, ry - 62.0, rz + 3.8], [2.4, 1.4, 2.4], "led_nvme_act")
    mb.add_box([rx + 35.0, ry - 62.0, rz - 3.8], [2.4, 1.4, 2.4], "led_drive_fault_red")
    # Tool-less stainless steel carrier side rails
    for sx in (-1.0, 1.0):
        mb.add_box([rx + sx * 36.2, ry + 6.7, rz], [1.8, 110.5, 14.5], "chassis_steel", bevel_mm=0.3)
        mb.add_box([rx + sx * 37.2, ry - 14.5, rz], [1.2, 12.0, 7.0], "aluminum", bevel_mm=0.2)
        mb.add_box([rx + sx * 37.2, ry + 33.5, rz], [1.2, 12.0, 7.0], "aluminum", bevel_mm=0.2)
    # Exact SFF-8201 2.5" 15mm WD Ultrastar DC SN861 body + U.3 gold connector
    mb.add_box([rx, ry + dy_c, rz], [dw, dd, dh], "aluminum", bevel_mm=0.6, top_mat="wd_sn861_label")
    mb.add_box([rx, ry + 59.4, rz - 2.2], [38.0, 6.2, 4.8], "plastic_black")
    mb.add_box([rx, ry + 61.7, rz - 2.2], [34.0, 1.6, 2.6], "gold")
    return mb.finalize(parent=parent, collection=collection)


def build_sm_nvme_caddies_10x(spec: dict, mats: dict, parent=None):
    """Build SM_NVMe_Caddies_10x parent with 10 individual hot-swap child bays SM_NVMe_Bay_0..9."""
    cs = sm.get_comp_spec(spec, "SM_NVMe_Caddies_10x")
    ox, oy, oz = cs["local_pos_mm"]  # [-18.0, 62.5, 21.0]
    grid = cs["layout_grid"]
    col_xs = grid["col_x_centers_mm"]  # [-176, -97, -18, 61, 140]
    row_zs = grid["row_z_centers_mm"]  # [11.75, 30.25]

    root = _make_empty("SM_NVMe_Caddies_10x", [ox, oy, oz], parent=parent)

    for c_idx, cx in enumerate(col_xs):
        for r_idx, rz in enumerate(row_zs):
            bay_idx = c_idx * 2 + r_idx  # 0=bottom-left, 1=top-left .. 9=top-right
            rel_loc = [cx - ox, 0.0, rz - oz]
            bay_name = f"SM_NVMe_Bay_{bay_idx}"
            if bay_idx == 0:
                bay0_root = _make_empty(bay_name, rel_loc, parent=root)
                _build_wd_sn861_layers(bay0_root, mats)
            else:
                _build_nvme_bay_simple(bay_name, rel_loc, mats, parent=root)

    return root


# ---------------------------------------------------------------------------
# 2. Rack_JBOD_2U_12Bay (U4-U5, CSE-826) -> JBOD_LFF_Slot_0..11 + WD HC590
# ---------------------------------------------------------------------------
def _build_wd_hc590_layers(slot_root, mats: dict, collection=None) -> list:
    """Build 4 explodable child mesh layers of WD Ultrastar DC HC590 (26TB 3.5" LFF HelioSeal)
    inside JBOD_LFF_Slot_0 (local origin [0, 0, 0] = bay center: X in [-51.75,+51.75], Y in [-82,+82], Z in [-13.7,+13.7]).
    Drive body occupies exact SFF-8301 [101.6, 147.0, 26.1] mm centered at [0, +8.5, 0] (Y in [-65.0, +82.0], Z in [-13.05, +13.05]).
    """
    dw, dd, dh = 101.6, 147.0, 26.1
    dy_c = 8.5
    spindle_y = -14.0  # exact spindle axis center inside SFF-8301 drive (platter radius 47.5mm -> Y in [-61.5, +33.5])

    # Layer 1: WD_HC590_Caddy_PCB (3.5" Supermicro LFF carrier + cast base deck + bottom controller PCB)
    mb1 = sm.MeshBuilder("WD_HC590_Caddy_PCB", [0.0, 0.0, 0.0], mats)
    # Front 3.5" LFF perforated bezel (Y = -82.0 .. -67.0)
    mb1.add_box([0.0, -74.5, 0.0], [103.5, 15.0, 27.4], "plastic_black", bevel_mm=0.8, front_mat="jbod_lff_front")
    mb1.add_box([-8.0, -81.4, 0.0], [60.0, 1.8, 7.0], "chassis_dark", bevel_mm=0.5)
    mb1.add_box([33.5, -81.2, 0.0], [14.5, 2.4, 16.5], "caddy_red", bevel_mm=0.6)
    mb1.add_box([46.0, -81.6, 6.2], [3.0, 1.6, 3.0], "led_nvme_act")
    mb1.add_box([46.0, -81.6, -6.2], [3.0, 1.6, 3.0], "led_drive_fault_red")
    # Stainless steel 3.5" LFF side carrier rails
    for sx in (-1.0, 1.0):
        mb1.add_box([sx * 51.4, 7.5, 0.0], [1.6, 149.0, 23.0], "chassis_steel", bevel_mm=0.3)
    # Cast matte-black aluminum HelioSeal base deck + perimeter chamber walls (Z = -13.05 .. +9.5)
    mb1.add_box([0.0, dy_c, -10.75], [dw, dd, 4.6], "chassis_dark", bevel_mm=0.6)
    for sx in (-1.0, 1.0):
        mb1.add_box([sx * (dw * 0.5 - 1.2), dy_c, 0.5], [2.4, dd, 18.0], "chassis_dark", bevel_mm=0.3)
    mb1.add_box([0.0, dy_c - dd * 0.5 + 1.4, 0.5], [dw - 4.8, 2.8, 18.0], "chassis_dark", bevel_mm=0.3)
    mb1.add_box([0.0, dy_c + dd * 0.5 - 1.4, 0.5], [dw - 4.8, 2.8, 18.0], "chassis_dark", bevel_mm=0.3)
    # Bottom enterprise HDD controller PCB (wd_hc590_pcb) + SoC + DRAM + gold SFF-8482 SAS connector
    mb1.add_box([0.0, dy_c + 18.0, -12.2], [86.0, 96.0, 1.6], "pcb_green", top_mat="wd_hc590_pcb")
    mb1.add_box([0.0, dy_c + 24.0, -10.8], [18.0, 18.0, 1.6], "silicon_ic")  # SAS controller SoC
    mb1.add_box([-22.0, dy_c + 10.0, -10.9], [14.0, 14.0, 1.4], "silicon_ic")  # VCM/FDB motor driver
    mb1.add_box([22.0, dy_c + 10.0, -10.9], [12.0, 16.0, 1.4], "silicon_ic")  # 512MB DRAM cache
    mb1.add_box([0.0, dy_c + dd * 0.5 - 2.0, -9.8], [44.0, 5.0, 5.2], "plastic_black")
    mb1.add_box([0.0, dy_c + dd * 0.5 - 0.5, -9.8], [40.0, 1.6, 2.4], "gold")
    o1 = mb1.finalize(parent=slot_root, collection=collection)

    # Layer 2: WD_HC590_HelioCover (Hermetically laser-welded silver HelioSeal lid + perimeter gasket + 1024px label)
    mb2 = sm.MeshBuilder("WD_HC590_HelioCover", [0.0, 0.0, 0.0], mats)
    # Laser-welded silver aluminum top lid (Z = +9.85 .. +13.05) with crisp WD HC590 26TB HelioSeal label
    mb2.add_box([0.0, dy_c, 11.45], [dw, dd, 3.2], "aluminum", bevel_mm=0.6, top_mat="wd_hc590_label")
    # Black perimeter hermetic seal gasket on underside (Z = +8.7 .. +9.85)
    for sx in (-1.0, 1.0):
        mb2.add_box([sx * (dw * 0.5 - 2.4), dy_c, 9.25], [2.4, dd - 4.0, 1.1], "rubber_black")
    for sy in (dy_c - dd * 0.5 + 2.4, dy_c + dd * 0.5 - 2.4):
        mb2.add_box([0.0, sy, 9.25], [dw - 6.0, 2.4, 1.1], "rubber_black")
    # 6 silver hermetic lid retention screws
    for sx in (-45.0, 45.0):
        for sy in (dy_c - 64.0, dy_c, dy_c + 64.0):
            mb2.add_cylinder([sx, sy, 12.6], 2.2, 1.2, "chassis_steel", axis="Z", segments=10)
    o2 = mb2.finalize(parent=slot_root, collection=collection)

    # Layer 3: WD_HC590_Platters_11x (Local origin at EXACT FDB spindle center [0, spindle_y, 0] for smooth runtime spin!)
    mb3 = sm.MeshBuilder("WD_HC590_Platters_11x", [0.0, spindle_y, 0.0], mats)
    # 11 mirror-polished 95 mm (radius = 47.5 mm) magnetic platters stacked at 1.48 mm pitch
    n_platters = 11
    z_start = -7.4
    pitch = 1.48
    for i in range(n_platters):
        pz = z_start + i * pitch
        mb3.add_cylinder([0.0, spindle_y, pz], 47.5, 0.65, "mirror_platter", axis="Z", segments=36, smooth=True)
        # Brushed aluminum inter-platter spacer ring
        if i < n_platters - 1:
            mb3.add_cylinder([0.0, spindle_y, pz + pitch * 0.5], 15.8, pitch - 0.65, "aluminum", axis="Z", segments=24)
    # Precision FDB spindle motor hub & top clamp ring with 6 Torx clamp screws
    mb3.add_cylinder([0.0, spindle_y, 0.0], 13.0, 17.6, "chassis_steel", axis="Z", segments=24)
    mb3.add_cylinder([0.0, spindle_y, 8.4], 15.5, 1.4, "aluminum", axis="Z", segments=24)
    for k in range(6):
        ang = k * math.pi / 3.0
        mb3.add_cylinder(
            [math.cos(ang) * 9.5, spindle_y + math.sin(ang) * 9.5, 9.2],
            1.4, 0.8, "chassis_dark", axis="Z", segments=8,
        )
    o3 = mb3.finalize(parent=slot_root, collection=collection)

    # Layer 4: WD_HC590_HSA_VCM (Head Stack Assembly: Nickel Neodymium VCM yoke, actuator comb, copper coil, orange ramp)
    mb4 = sm.MeshBuilder("WD_HC590_HSA_VCM", [0.0, 0.0, 0.0], mats)
    piv_x, piv_y = -27.0, 42.0
    # Precision rotary actuator pivot bearing hub
    mb4.add_cylinder([piv_x, piv_y, 0.2], 7.4, 17.0, "chassis_steel", axis="Z", segments=20)
    mb4.add_cylinder([piv_x, piv_y, 8.8], 4.8, 1.2, "aluminum", axis="Z", segments=16)
    # Shiny nickel-plated neodymium VCM magnet yoke (lower + upper plates + rear spacer posts)
    mb4.add_box([-22.0, 62.0, -6.8], [42.0, 26.0, 3.0], "aluminum", bevel_mm=0.6, rot_euler=(0.0, 0.0, -0.32))
    mb4.add_box([-22.0, 62.0, 7.2], [42.0, 26.0, 3.0], "aluminum", bevel_mm=0.6, rot_euler=(0.0, 0.0, -0.32))
    for px, py in [(-40.0, 65.0), (-4.0, 56.0)]:
        mb4.add_cylinder([px, py, 0.2], 3.4, 13.5, "chassis_steel", axis="Z", segments=12)
    # Copper flat Voice Coil winding sweeping into VCM magnet air-gap
    mb4.add_box([-23.5, 58.0, 0.2], [24.0, 16.0, 4.2], "copper", bevel_mm=0.5, rot_euler=(0.0, 0.0, -0.32))
    # Multi-arm stacked aluminum actuator comb interleaving the 11 platters (6 visible arms + micro sliders)
    arm_yaw = -0.68  # aims diagonally from pivot (-27, +42) onto platter data zone (+8, +4)
    for az in (-6.6, -4.0, -1.4, 1.2, 3.8, 6.4):
        # Tapered aluminum E-block actuator arm
        mb4.add_box([-13.0, 27.0, az], [7.2, 38.0, 0.9], "aluminum", bevel_mm=0.15, rot_euler=(0.0, 0.0, arm_yaw))
        # Stainless micro-suspension flexure + black magnetic read/write head slider tip
        mb4.add_box([4.5, 8.5, az], [2.6, 16.0, 0.45], "chassis_steel", rot_euler=(0.0, 0.0, arm_yaw))
        mb4.add_box([10.5, 2.2, az], [2.2, 3.2, 0.65], "silicon_ic", rot_euler=(0.0, 0.0, arm_yaw))
    # Flexible golden Kapton preamp ribbon curving from pivot to feedthrough connector
    mb4.add_smooth_cable(
        [[-22.0, 38.0, 0.0], [-4.0, 38.0, 0.0], [18.0, 52.0, -2.0], [34.0, 62.0, -6.0]],
        radius_mm=1.6, mat_key="gold", subdivs_per_seg=4, segments=8,
    )
    mb4.add_box([36.0, 64.0, -5.0], [12.0, 10.0, 6.0], "plastic_black", bevel_mm=0.4)
    # Bright Orange Load/Unload Head Parking Ramp right at the outer platter edge!
    mb4.add_box([38.5, 16.5, 0.2], [12.5, 26.0, 15.2], "ramp_orange", bevel_mm=0.8, rot_euler=(0.0, 0.0, 0.28))
    o4 = mb4.finalize(parent=slot_root, collection=collection)

    return [o1, o2, o3, o4]


def _build_jbod_slot_simple(name: str, rel_loc_mm, mats: dict, parent, collection=None):
    """Build a single-mesh hot-swap 3.5" LFF carrier + WD Ultrastar DC HC590 body for Slots 1..11."""
    dw, dd, dh = 101.6, 147.0, 26.1
    dy_c = 8.5
    rx, ry, rz = rel_loc_mm
    mb = sm.MeshBuilder(name, rel_loc_mm, mats)

    # Front 3.5" LFF perforated bezel + handle + maroon release latch + dual LEDs
    mb.add_box([rx, ry - 74.5, rz], [103.5, 15.0, 27.4], "plastic_black", bevel_mm=0.8, front_mat="jbod_lff_front")
    mb.add_box([rx - 8.0, ry - 81.4, rz], [60.0, 1.8, 7.0], "chassis_dark", bevel_mm=0.5)
    mb.add_box([rx + 33.5, ry - 81.2, rz], [14.5, 2.4, 16.5], "caddy_red", bevel_mm=0.6)
    mb.add_box([rx + 46.0, ry - 81.6, rz + 6.2], [3.0, 1.6, 3.0], "led_nvme_act")
    mb.add_box([rx + 46.0, ry - 81.6, rz - 6.2], [3.0, 1.6, 3.0], "led_drive_fault_red")
    # Side rails
    for sx in (-1.0, 1.0):
        mb.add_box([rx + sx * 51.4, ry + 7.5, rz], [1.6, 149.0, 23.0], "chassis_steel", bevel_mm=0.3)
    # Exact SFF-8301 3.5" WD Ultrastar DC HC590 drive body
    mb.add_box([rx, ry + dy_c, rz], [dw, dd, dh], "chassis_dark", bevel_mm=0.6, top_mat="wd_hc590_label")
    mb.add_box([rx, ry + dy_c + dd * 0.5 - 1.5, rz - 9.8], [42.0, 3.0, 4.4], "gold")
    return mb.finalize(parent=parent, collection=collection)


def build_rack_jbod_2u_12bay(spec: dict, mats: dict):
    """Build Rack_JBOD_2U_12Bay (Supermicro CSE-826 2U 12-Bay 3.5" LFF SAS4 JBOD at U4-U5)
    with 12 individual hot-swap child slots JBOD_LFF_Slot_0..11 (Slot 0 = top-left explodable WD HC590).
    """
    cs = sm.get_comp_spec(spec, "Rack_JBOD_2U_12Bay")
    W, D, H = cs["dimensions_mm"]    # [482.6, 648.0, 88.0]
    ox, oy, oz = cs["local_pos_mm"]  # [0.0, -68.0, 277.35]
    # Exact envelope: X in [-241.3, +241.3], Y in [-392.0, +256.0], Z in [233.35, 321.35]
    y_front_rail = -380.0
    y_rear = 256.0
    body_d = y_rear - y_front_rail  # 636.0
    body_yc = (y_front_rail + y_rear) * 0.5  # -62.0
    z_bot = oz - H * 0.5  # 233.35
    z_top = oz + H * 0.5  # 321.35

    mb = sm.MeshBuilder("Rack_JBOD_2U_12Bay", [ox, oy, oz], mats)

    # 1. CSE-826 2U Brushed Steel Outer Enclosure (bottom pan, top cover, left/right sidewalls, rear wall)
    mb.add_box([0.0, body_yc, z_bot + 1.2], [437.0, body_d, 2.4], "chassis_steel", bevel_mm=0.5)
    mb.add_box([0.0, body_yc, z_top - 1.2], [437.0, body_d, 2.4], "chassis_steel", bevel_mm=0.5)
    for sx in (-1.0, 1.0):
        mb.add_box([sx * 217.5, body_yc, oz], [2.0, body_d, H], "chassis_steel", bevel_mm=0.4)
        mb.add_box([sx * 217.8, body_yc, oz], [1.4, body_d - 60.0, 32.0], "aluminum", bevel_mm=0.3)

    # 2. Front 19" 2U Rack Ears (exact 482.6 mm span) + sculpted pull handles reaching Y = -392.0 + Status LEDs
    for sx in (-1.0, 1.0):
        mb.add_box([sx * 229.9, y_front_rail + 5.0, oz], [22.8, 10.0, H], "chassis_steel", bevel_mm=0.8)
        mb.add_box([sx * 234.5, y_front_rail - 6.0, z_top - 6.0], [13.0, 12.0, 8.0], "chassis_dark", bevel_mm=0.8)
        mb.add_box([sx * 234.5, y_front_rail - 6.0, z_bot + 6.0], [13.0, 12.0, 8.0], "chassis_dark", bevel_mm=0.8)
        mb.add_box([sx * 234.5, y_front_rail - 9.5, oz], [13.0, 5.0, H - 14.0], "aluminum", bevel_mm=0.8)
        for sz in (oz + 22.0, oz - 22.0):
            mb.add_cylinder([sx * 227.0, y_front_rail - 2.5, sz], 3.4, 5.0, "aluminum", axis="Y", segments=12)
    # Right ear front JBOD Power / UID / Fault status LEDs
    mb.add_box([225.0, y_front_rail - 0.5, oz + 34.0], [3.4, 1.4, 3.4], "led_power_green")
    mb.add_box([225.0, y_front_rail - 0.5, oz + 27.0], [3.4, 1.4, 3.4], "led_uid_blue")
    mb.add_box([225.0, y_front_rail - 0.5, oz + 20.0], [3.4, 1.4, 3.4], "led_drive_fault_red")

    # 3. Internal 4x3 LFF Drive Cage Dividers (Y = -380 .. -215)
    for dx in (-105.0, 0.0, 105.0):
        mb.add_box([dx, -297.5, oz], [1.4, 165.0, H - 4.8], "chassis_inner")
    for dz in (262.85, 291.85):
        mb.add_box([0.0, -297.5, dz], [420.0, 165.0, 1.2], "chassis_inner")

    # 4. Internal 12-Bay SAS4 Backplane (Y = -205.0) & 3x 80mm Mid-Chassis Cooling Fans (Y = -120.0)
    mb.add_box([0.0, -205.0, oz], [426.0, 4.0, H - 8.0], "pcb_green", bevel_mm=0.3)
    for fx in (-130.0, 0.0, 130.0):
        mb.add_box([fx, -120.0, oz], [80.0, 38.0, 80.0], "plastic_black", bevel_mm=0.6)
        mb.add_cylinder([fx, -120.0, oz], 18.0, 40.0, "chassis_dark", axis="Y", segments=16)
        mb.add_box([fx, -120.0, z_top - 4.0], [26.0, 14.0, 3.0], "sm_blue", bevel_mm=0.3)

    # 5. Rear Redundant 2x PWS-920P-SQ 920W PSUs (+X right) & Dual SAS4 SFF-8644 Expander Modules (-X/center)
    mb.add_box([0.0, y_rear - 1.5, oz], [437.0, 3.0, H], "chassis_steel")
    # 2x PWS-920P-SQ PSUs at X = +124 and +182 (Y = +16 .. +256)
    for px in (124.0, 182.0):
        mb.add_box([px, 136.0, oz], [54.0, 236.0, 78.0], "chassis_steel", bevel_mm=0.8, top_mat="psu_920p_label")
        mb.add_box([px, y_rear - 2.0, oz], [54.0, 4.0, 78.0], "chassis_dark", bevel_mm=0.5)
        mb.add_box([px - 10.0, y_rear - 0.5, oz + 14.0], [22.0, 1.5, 36.0], "hex_perf")
        # IEC C14 AC inlet
        mb.add_box([px + 10.0, y_rear - 2.0, oz - 14.0], [22.0, 4.5, 16.0], "plastic_black", bevel_mm=0.4)
        for pin_x, pin_z in [(6.0, -17.0), (14.0, -17.0), (10.0, -11.0)]:
            mb.add_box([px + pin_x, y_rear - 1.0, oz + pin_z], [2.2, 2.5, 4.0], "gold")
        mb.add_box([px - 20.0, y_rear - 1.2, oz - 24.0], [7.0, 2.6, 16.0], "psu_green_latch", bevel_mm=0.5)
        mb.add_box([px - 20.0, y_rear - 0.4, oz + 28.0], [3.6, 1.2, 3.6], "led_psu_ok")
        mb.add_box([px + 10.0, y_rear - 1.0, oz + 28.0], [24.0, 2.2, 3.6], "aluminum", bevel_mm=0.5)

    # Dual SAS4 External Expander Modules (SFF-8644 Mini-SAS HD ports at X = -126, -86, -46, -6)
    mb.add_box([-86.0, y_rear - 1.5, oz], [210.0, 3.5, 76.0], "chassis_dark", bevel_mm=0.5)
    mb.add_box([-168.0, y_rear - 0.8, oz], [40.0, 2.0, 64.0], "hex_perf")
    for idx, sx in enumerate([-126.0, -86.0, -46.0, -6.0]):
        mb.add_box([sx, y_rear - 10.0, oz + 12.0], [18.0, 20.0, 12.5], "aluminum", bevel_mm=0.4)
        mb.add_box([sx, y_rear - 0.4, oz + 12.0], [14.5, 1.2, 9.2], "plastic_black")
        mb.add_box([sx, y_rear - 0.3, oz + 22.0], [3.2, 1.0, 2.4], "led_nic_link" if idx < 2 else "led_power_green")
    # Secondary rear exhaust honeycomb grille
    mb.add_box([48.0, y_rear - 0.8, oz], [66.0, 2.0, 68.0], "hex_perf")

    jbod_obj = mb.finalize()

    # 6. Build 12 individual hot-swap child slots JBOD_LFF_Slot_0 .. JBOD_LFF_Slot_11
    # Top row (row 2, Z=306.35): Slots 0..3 -> Slot 0 is TOP-LEFT for completely unobstructed upward explode!
    # Mid row (row 1, Z=277.35): Slots 4..7
    # Bot row (row 0, Z=248.35): Slots 8..11
    grid = cs["layout_grid"]
    col_xs = grid["col_x_centers_mm"]            # [-157.5, -52.5, 52.5, 157.5]
    row_zs_top_down = list(reversed(grid["row_z_centers_mm"]))  # [306.35, 277.35, 248.35]
    slot_y_world = -302.0  # front bezel at -384.0 (inside -392 handles), rear SAS at -220.0

    slot_idx = 0
    for rz in row_zs_top_down:
        for cx in col_xs:
            rel_loc = [cx - ox, slot_y_world - oy, rz - oz]
            sname = f"JBOD_LFF_Slot_{slot_idx}"
            if slot_idx == 0:
                s0_root = _make_empty(sname, rel_loc, parent=jbod_obj)
                _build_wd_hc590_layers(s0_root, mats)
            else:
                _build_jbod_slot_simple(sname, rel_loc, mats, parent=jbod_obj)
            slot_idx += 1

    return jbod_obj
