"""M14 Deep Internal Enterprise Storage & Western Digital Drive Teardown Builder:
1. SM_NVMe_Caddies_10x -> 10 individual hot-swap bays (SM_NVMe_Bay_0 .. SM_NVMe_Bay_9)
   - SM_NVMe_Bay_0 = Deep 9-part explodable WD Ultrastar DC SN861 (16 TB, 2.5" U.3 PCIe Gen5 x4,
     exact SFF-8201 69.85 x 100.45 x 15.00 mm):
       1. WD_SN861_Caddy
       2. WD_SN861_BaseTray
       3. WD_SN861_PCB_Core          (incl. exposed iridescent Gen5 NVMe Controller silicon die!)
       4. WD_SN861_Controller_IHS    (removable nickel-plated copper IHS lid)
       5. WD_SN861_NAND_Cutaway      (front-left BiCS 3D TLC NAND cutaway: 16 staggered silicon dies + gold wire-bonds!)
       6. WD_SN861_PLP_Bank          (liftable bank of 8x yellow/black PLP capacitors + hold-up busbar)
       7. WD_SN861_TIM_Pads          (separate pink & blue thermal interface pads)
       8. WD_SN861_TopCover          (finned CNC anodized aluminum heatsink cover)
       9. WD_SN861_Screws_4x         (4x corner stainless M2 Torx fasteners)
   - SM_NVMe_Bay_1..9 = Individual slideable hot-swap 2.5" NVMe carriers.

2. Rack_JBOD_2U_12Bay (U4-U5, Supermicro CSE-826 2U 12-Bay 3.5" LFF SAS4 JBOD)
   - JBOD_Top_Cover = Hinged/removable rear 2/3 service lid (437 x 430 x 2.4 mm) exposing backplane & 3x 80mm fans
   - 12 individual hot-swap slots (JBOD_LFF_Slot_0 .. JBOD_LFF_Slot_11, 4 cols x 3 rows)
   - JBOD_LFF_Slot_0 (top-left bay) = Deep 10-part explodable WD Ultrastar DC HC590 (26 TB, 3.5" LFF
     HelioSeal 7200 RPM SAS, exact SFF-8301 101.6 x 147.0 x 26.1 mm):
       1. WD_HC590_Caddy             (standalone 3.5" Supermicro LFF carrier)
       2. WD_HC590_Bottom_PCB        (standalone controller PCB + OptiNAND iNAND UFS + acoustic foam + 20-pin gold HDA pads)
       3. WD_HC590_HDA_BaseDeck      (cast aluminum chamber + HelioSeal desiccant filter + 12-pole copper FDB spindle stator!)
       4. WD_HC590_PlatterStack_10x  (lower 10 mirror platters, local origin on exact spindle axis [0, spindle_y, 0]!)
       5. WD_HC590_TopPlatter_Single (1 standalone mirror top platter + spacer, local origin on exact spindle axis!)
       6. WD_HC590_Spindle_Clamp     (stainless spindle clamp ring + 6 Torx screws, local origin on exact spindle axis!)
       7. WD_HC590_HSA_Actuator      (rotary E-block, local origin on exact pivot axis [piv_x, piv_y, 0] for seek animation!)
       8. WD_HC590_VCM_TopMagnet     (removable upper nickel-plated neodymium VCM magnet yoke!)
       9. WD_HC590_ParkingRamp       (bright orange polymer Load/Unload Head Parking Ramp!)
      10. WD_HC590_HelioCover        (laser-welded silver HelioSeal lid + gasket + underside shroud damper + 1024px label)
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
# 1. SM_NVMe_Caddies_10x -> SM_NVMe_Bay_0..9 + Deep 9-Part WD Ultrastar DC SN861
# ---------------------------------------------------------------------------
def _build_wd_sn861_layers(bay_root, mats: dict, collection=None) -> list:
    """Build 9 distinct explodable child mesh nodes of WD Ultrastar DC SN861 (16TB U.3 SFF-8201)
    inside SM_NVMe_Bay_0 (local origin [0, 0, 0] = bay center: X in [-39,+39], Y in [-62.5,+62.5], Z in [-8.75,+8.75]).
    Closed drive occupies exact SFF-8201 [69.85, 100.45, 15.00] mm centered at [0, +6.8, 0] (Z in [-7.5, +7.5]).
    """
    bezel_w, ch = 78.0, 17.5
    dw, dd = 69.85, 100.45
    dy_c = 6.8

    # 1. WD_SN861_Caddy — 2.5" Supermicro tool-less hot-swap carrier + latch + EMI springs + dual LEDs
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

    # 2. WD_SN861_BaseTray — CNC-milled aluminum lower housing + crisp 1024px wd_sn861_label
    mb2 = sm.MeshBuilder("WD_SN861_BaseTray", [0.0, 0.0, 0.0], mats)
    mb2.add_box([0.0, dy_c, -5.6], [dw, dd, 3.8], "aluminum", bevel_mm=0.5, top_mat="wd_sn861_label")
    for sx in (-1.0, 1.0):
        mb2.add_box([sx * (dw * 0.5 - 0.8), dy_c, 0.2], [1.6, dd, 7.8], "aluminum", bevel_mm=0.25)
    mb2.add_box([0.0, dy_c - dd * 0.5 + 1.0, 0.2], [dw - 3.2, 2.0, 7.8], "aluminum", bevel_mm=0.25)
    o2 = mb2.finalize(parent=bay_root, collection=collection)

    # 3. WD_SN861_PCB_Core — Emerald 10-layer PCB, segmented gold SFF-8639 fingers, 2x DRAM, 7x laser-etched BiCS8 NAND,
    #    PMIC, 3D ceramic SMD MLCCs, AND exposed rainbow-iridescent PCIe Gen5 x4 NVMe Controller Silicon Die!
    q0_nand = (0.0, 0.5, 0.5, 1.0)  # SanDisk/WD BiCS8 2Tb QDP quadrant in ic_laser_atlas
    q1_ctrl = (0.5, 0.5, 1.0, 1.0)  # Western Digital WD-G5-CTRL metallic IHS quadrant
    mb3 = sm.MeshBuilder("WD_SN861_PCB_Core", [0.0, 0.0, 0.0], mats)
    mb3.add_box([0.0, dy_c, -0.5], [66.4, 96.8, 1.4], "pcb_green", top_mat="wd_sn861_pcb")
    # Segmented gold SFF-8639 (U.3) rear edge connector fingers (18 visible gold pins)
    mb3.add_box([0.0, 59.4, -1.8], [38.0, 6.2, 4.8], "plastic_black", bevel_mm=0.3)
    for pin_i in range(18):
        px_u3 = -15.3 + pin_i * 1.8
        mb3.add_box([px_u3, 61.7, -1.8], [1.0, 1.6, 2.6], "gold")
    # Controller BGA green substrate + exposed rainbow-iridescent metallic Gen5 Controller Silicon Die!
    mb3.add_box([0.0, dy_c + 14.0, 0.65], [22.0, 22.0, 0.9], "pcb_green", bevel_mm=0.15)
    mb3.add_box([0.0, dy_c + 14.0, 1.50], [14.5, 14.5, 0.8], "silicon_die_irid", bevel_mm=0.15, top_mat="silicon_die_irid")
    # Micro SMD ceramic MLCC decoupling caps encircling controller die on substrate
    for sx in (-9.2, 9.2):
        for dy_s in (-6.0, -2.0, 2.0, 6.0):
            mb3.add_box([sx, dy_c + 14.0 + dy_s, 1.25], [1.2, 2.0, 0.5], "ceramic_mlcc")
    # 2x LPDDR4 ECC DRAM cache packages flanking controller
    for dx in (-20.0, 20.0):
        mb3.add_box([dx, dy_c + 14.0, 1.0], [10.5, 15.0, 1.6], "silicon_ic", bevel_mm=0.2, top_mat="ic_laser_atlas", top_uv_rect=q0_nand)
    # 7x Solid Laser-Etched BiCS8 3D TLC NAND BGA packages (front-left [-22.5, dy_c - 22.0] is separate cutaway node!)
    for nx in (-22.5, -7.5, 7.5, 22.5):
        for ny in (dy_c - 6.0, dy_c - 22.0):
            if nx == -22.5 and ny == dy_c - 22.0:
                continue
            mb3.add_box([nx, ny, 1.05], [12.5, 13.5, 1.7], "silicon_ic", bevel_mm=0.2, top_mat="ic_laser_atlas", top_uv_rect=q0_nand)
        # Tiny 3D SMD MLCC decoupling caps along NAND power bus
        mb3.add_box([nx - 2.5, dy_c - 14.0, 0.6], [1.4, 2.2, 0.8], "ceramic_mlcc")
        mb3.add_box([nx + 2.5, dy_c - 14.0, 0.6], [1.4, 2.2, 0.8], "ceramic_mlcc")
    # PMIC power controller & rear SMD inductors + decoupling array
    mb3.add_box([0.0, dy_c + 34.0, 1.0], [14.0, 10.0, 1.6], "silicon_ic", bevel_mm=0.2)
    for gx in (-24.0, -16.0, 16.0, 24.0):
        mb3.add_cylinder([gx, dy_c + 34.0, 1.1], 2.2, 1.8, "aluminum", axis="Z", segments=10)
        mb3.add_box([gx, dy_c + 28.0, 0.6], [2.2, 1.4, 0.8], "ceramic_mlcc")
    o3 = mb3.finalize(parent=bay_root, collection=collection)

    # 4. WD_SN861_Controller_IHS — Removable nickel-plated copper IHS with laser-etched "WD-G5-CTRL" marking
    mb4 = sm.MeshBuilder("WD_SN861_Controller_IHS", [0.0, 0.0, 0.0], mats)
    mb4.add_box([0.0, dy_c + 14.0, 2.40], [19.8, 19.8, 0.9], "aluminum", bevel_mm=0.25, top_mat="ic_laser_atlas", top_uv_rect=q1_ctrl)
    for sx in (-1.0, 1.0):
        mb4.add_box([sx * 9.8, dy_c + 14.0, 1.55], [1.2, 19.8, 0.9], "copper", bevel_mm=0.15)
    for sy in (-1.0, 1.0):
        mb4.add_box([0.0, dy_c + 14.0 + sy * 9.8, 1.55], [18.4, 1.2, 0.9], "copper", bevel_mm=0.15)
    o4 = mb4.finalize(parent=bay_root, collection=collection)

    # 5. WD_SN861_NAND_Cutaway — Front-left BiCS 3D TLC NAND package with open cutaway window revealing
    #    16 staggered micro-thin silicon NAND dies + fine gold wire-bond loops!
    mb5 = sm.MeshBuilder("WD_SN861_NAND_Cutaway", [0.0, 0.0, 0.0], mats)
    cx_n, cy_n = -22.5, dy_c - 22.0
    # Lower BGA substrate base + cut-back epoxy walls on rear/right sides leaving front-left cutaway open
    mb5.add_box([cx_n, cy_n, 0.45], [12.5, 13.5, 0.5], "pcb_green", bevel_mm=0.1)
    mb5.add_box([cx_n + 4.8, cy_n, 1.35], [2.9, 13.5, 1.35], "silicon_ic", bevel_mm=0.15)
    mb5.add_box([cx_n - 1.4, cy_n + 5.2, 1.35], [9.7, 3.1, 1.35], "silicon_ic", bevel_mm=0.15)
    # 16 staggered ultra-thin BiCS 3D TLC silicon NAND dies stacked inside the cutaway cavity!
    for layer_i in range(16):
        z_die = 0.72 + layer_i * 0.075
        shift_x = (layer_i % 4) * 0.28 - 0.8
        shift_y = (layer_i // 4) * 0.22 - 0.6
        mb5.add_box([cx_n - 1.5 + shift_x, cy_n - 1.1 + shift_y, z_die], [6.8, 7.6, 0.055], "silicon_die_irid")
    # Fine gold wire-bond loops arcing from stepped silicon die edges down to golden substrate bond fingers!
    for w_idx in range(6):
        wy = cy_n - 4.2 + w_idx * 1.45
        mb5.add_tube_path(
            [
                [cx_n - 4.6, wy, 1.75 - (w_idx % 3) * 0.25],
                [cx_n - 5.4, wy, 1.98 - (w_idx % 3) * 0.20],
                [cx_n - 5.85, wy, 0.72],
            ],
            radius_mm=0.12, mat_key="gold", segments=6,
        )
    mb5.add_box([cx_n - 5.85, cy_n - 0.8, 0.72], [0.7, 9.6, 0.14], "gold")
    o5 = mb5.finalize(parent=bay_root, collection=collection)

    # 6. WD_SN861_PLP_Bank — Liftable bank of 8x yellow/black tantalum/polymer PLP capacitors + hold-up busbar
    mb6 = sm.MeshBuilder("WD_SN861_PLP_Bank", [0.0, 0.0, 0.0], mats)
    # Copper/gold power hold-up busbar strip connecting all 8 capacitors along front edge
    mb6.add_box([0.0, dy_c - 38.5, 0.45], [58.5, 11.2, 0.45], "copper", bevel_mm=0.1)
    for idx, cx in enumerate([-26.0, -18.5, -11.0, -3.5, 3.5, 11.0, 18.5, 26.0]):
        cap_mat = "plp_cap_yellow" if idx % 2 == 0 else "chassis_dark"
        mb6.add_box([cx, dy_c - 38.5, 1.65], [5.8, 9.6, 2.5], cap_mat, bevel_mm=0.4)
        mb6.add_box([cx, dy_c - 42.8, 1.65], [5.8, 1.2, 2.3], "aluminum")
        mb6.add_box([cx, dy_c - 34.2, 1.65], [5.8, 1.2, 2.3], "aluminum")
    o6 = mb6.finalize(parent=bay_root, collection=collection)

    # 7. WD_SN861_TIM_Pads — Separate layer of molded pink & blue Thermal Interface Material pads
    mb7 = sm.MeshBuilder("WD_SN861_TIM_Pads", [0.0, 0.0, 0.0], mats)
    mb7.add_box([0.0, dy_c + 14.0, 3.70], [22.0, 22.0, 1.2], "tim_pad_pink", bevel_mm=0.25)   # Controller TIM pad
    mb7.add_box([0.0, dy_c - 14.0, 3.85], [54.0, 34.0, 0.9], "tim_pad_blue", bevel_mm=0.25)   # 8x BiCS NAND TIM pad
    mb7.add_box([-20.0, dy_c + 14.0, 3.85], [10.0, 15.0, 0.9], "tim_pad_pink", bevel_mm=0.2)  # DRAM L TIM pad
    mb7.add_box([20.0, dy_c + 14.0, 3.85], [10.0, 15.0, 0.9], "tim_pad_pink", bevel_mm=0.2)   # DRAM R TIM pad
    o7 = mb7.finalize(parent=bay_root, collection=collection)

    # 8. WD_SN861_TopCover — Finned CNC anodized aluminum heatsink top cover (7 longitudinal cooling fins)
    mb8 = sm.MeshBuilder("WD_SN861_TopCover", [0.0, 0.0, 0.0], mats)
    mb8.add_box([0.0, dy_c, 5.55], [dw, dd, 2.3], "chassis_dark", bevel_mm=0.5)
    for fx in (-27.0, -18.0, -9.0, 0.0, 9.0, 18.0, 27.0):
        mb8.add_box([fx, dy_c, 7.1], [3.2, dd - 6.0, 0.8], "aluminum", bevel_mm=0.2)
    o8 = mb8.finalize(parent=bay_root, collection=collection)

    # 9. WD_SN861_Screws_4x — 4x corner stainless M2 Torx fasteners
    mb9 = sm.MeshBuilder("WD_SN861_Screws_4x", [0.0, 0.0, 0.0], mats)
    for sx in (-30.5, 30.5):
        for sy in (dy_c - 45.0, dy_c + 45.0):
            mb9.add_cylinder([sx, sy, 6.8], 2.0, 1.0, "aluminum", axis="Z", segments=12)
            mb9.add_cylinder([sx, sy, 5.2], 1.1, 2.8, "chassis_steel", axis="Z", segments=10)
    o9 = mb9.finalize(parent=bay_root, collection=collection)

    return [o1, o2, o3, o4, o5, o6, o7, o8, o9]


def _build_nvme_bay_simple(name: str, rel_loc_mm, mats: dict, parent, collection=None):
    """Build a single-mesh hot-swap 2.5" NVMe carrier + WD Ultrastar DC SN861 drive for Bays 1..9."""
    bezel_w, ch = 78.0, 17.5
    dw, dd, dh = 69.85, 100.45, 15.00
    dy_c = 6.8

    mb = sm.MeshBuilder(name, rel_loc_mm, mats)
    rx, ry, rz = rel_loc_mm
    mb.add_box([rx, ry - 55.5, rz], [bezel_w, 14.0, ch], "plastic_black", bevel_mm=0.7, front_mat="nvme_caddy_front")
    mb.add_box([rx - 6.0, ry - 61.8, rz], [46.0, 1.5, 4.8], "chassis_dark", bevel_mm=0.4)
    mb.add_box([rx + 25.5, ry - 61.7, rz], [11.5, 2.2, 11.2], "caddy_red", bevel_mm=0.5)
    mb.add_box([rx + 35.0, ry - 62.0, rz + 3.8], [2.4, 1.4, 2.4], "led_nvme_act")
    mb.add_box([rx + 35.0, ry - 62.0, rz - 3.8], [2.4, 1.4, 2.4], "led_drive_fault_red")
    for sx in (-1.0, 1.0):
        mb.add_box([rx + sx * 36.2, ry + 6.7, rz], [1.8, 110.5, 14.5], "chassis_steel", bevel_mm=0.3)
        mb.add_box([rx + sx * 37.2, ry - 14.5, rz], [1.2, 12.0, 7.0], "aluminum", bevel_mm=0.2)
        mb.add_box([rx + sx * 37.2, ry + 33.5, rz], [1.2, 12.0, 7.0], "aluminum", bevel_mm=0.2)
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
            bay_idx = c_idx * 2 + r_idx
            rel_loc = [cx - ox, 0.0, rz - oz]
            bay_name = f"SM_NVMe_Bay_{bay_idx}"
            if bay_idx == 0:
                bay0_root = _make_empty(bay_name, rel_loc, parent=root)
                _build_wd_sn861_layers(bay0_root, mats)
            else:
                _build_nvme_bay_simple(bay_name, rel_loc, mats, parent=root)

    return root


# ---------------------------------------------------------------------------
# 2. Rack_JBOD_2U_12Bay (U4-U5, CSE-826) -> JBOD_Top_Cover + JBOD_LFF_Slot_0..11 + Deep 10-Part WD HC590
# ---------------------------------------------------------------------------
def _build_wd_hc590_layers(slot_root, mats: dict, collection=None) -> list:
    """Build 10 distinct explodable child mesh nodes of WD Ultrastar DC HC590 (26TB 3.5" LFF HelioSeal)
    inside JBOD_LFF_Slot_0 (local origin [0, 0, 0] = bay center: X in [-51.75,+51.75], Y in [-82,+82], Z in [-13.7,+13.7]).
    Closed drive occupies exact SFF-8301 [101.6, 147.0, 26.1] mm centered at [0, +8.5, 0] (Z in [-13.05, +13.05]).
    """
    dw, dd = 101.6, 147.0
    dy_c = 8.5
    spindle_y = -14.0
    piv_x, piv_y = -27.0, 42.0

    # 1. WD_HC590_Caddy — Standalone 3.5" Supermicro LFF hot-swap carrier bezel/rails/latch/LEDs
    mb1 = sm.MeshBuilder("WD_HC590_Caddy", [0.0, 0.0, 0.0], mats)
    mb1.add_box([0.0, -74.5, 0.0], [103.5, 15.0, 27.4], "plastic_black", bevel_mm=0.8, front_mat="jbod_lff_front")
    mb1.add_box([-8.0, -81.4, 0.0], [60.0, 1.8, 7.0], "chassis_dark", bevel_mm=0.5)
    mb1.add_box([33.5, -81.2, 0.0], [14.5, 2.4, 16.5], "caddy_red", bevel_mm=0.6)
    mb1.add_box([46.0, -81.6, 6.2], [3.0, 1.6, 3.0], "led_nvme_act")
    mb1.add_box([46.0, -81.6, -6.2], [3.0, 1.6, 3.0], "led_drive_fault_red")
    for sx in (-1.0, 1.0):
        mb1.add_box([sx * 51.4, 7.5, 0.0], [1.6, 149.0, 23.0], "chassis_steel", bevel_mm=0.3)
    o1 = mb1.finalize(parent=slot_root, collection=collection)

    # 2. WD_HC590_Bottom_PCB — Standalone bottom enterprise HDD controller PCB:
    #    wd_hc590_pcb, SFF-8482 SAS connector, SAS SoC, VCM/FDB motor driver, 512MB DRAM,
    #    OptiNAND iNAND UFS flash chip, white acoustic foam isolator pad, and 20-pin gold HDA feedthrough pads!
    mb2 = sm.MeshBuilder("WD_HC590_Bottom_PCB", [0.0, 0.0, 0.0], mats)
    mb2.add_box([0.0, dy_c + 18.0, -12.25], [88.0, 98.0, 1.6], "pcb_green", top_mat="wd_hc590_pcb")
    # Dual-port gold SFF-8482 SAS 12Gb/s connector at rear
    mb2.add_box([0.0, dy_c + dd * 0.5 - 2.4, -10.5], [44.0, 5.2, 4.8], "plastic_black", bevel_mm=0.3)
    mb2.add_box([0.0, dy_c + dd * 0.5 - 0.5, -10.5], [40.0, 1.6, 2.4], "gold")
    # SAS Controller SoC, VCM/FDB Motor Driver, 512MB DRAM, OptiNAND iNAND UFS & SMD MLCCs
    mb2.add_box([0.0, dy_c + 24.0, -10.8], [19.0, 19.0, 1.6], "silicon_ic", bevel_mm=0.2, top_mat="ic_laser_atlas", top_uv_rect=(0.5, 0.0, 1.0, 0.5))
    mb2.add_box([-24.0, dy_c + 10.0, -10.9], [14.0, 14.0, 1.4], "silicon_ic", bevel_mm=0.2)
    mb2.add_box([24.0, dy_c + 10.0, -10.9], [12.0, 16.0, 1.4], "silicon_ic", bevel_mm=0.2)
    mb2.add_box([-24.0, dy_c + 34.0, -10.9], [13.0, 15.0, 1.4], "chassis_dark", bevel_mm=0.2, top_mat="ic_laser_atlas", top_uv_rect=(0.0, 0.5, 0.5, 1.0))
    for smx in (-12.0, -4.0, 4.0, 12.0):
        mb2.add_box([smx, dy_c + 40.0, -11.1], [2.2, 1.4, 0.8], "ceramic_mlcc")
    # White acoustic foam isolator pad seated between PCB and HDA deck
    mb2.add_box([2.0, dy_c - 6.0, -11.0], [56.0, 26.0, 1.2], "acoustic_foam_white", bevel_mm=0.2)
    # 20-pin gold elastomeric HDA feedthrough contact pad array (2 rows x 10 gold pads!)
    for pi in range(10):
        px_pad = 12.0 + pi * 2.8
        mb2.add_box([px_pad, dy_c + 44.0, -11.2], [1.8, 2.2, 0.5], "gold")
        mb2.add_box([px_pad, dy_c + 48.0, -11.2], [1.8, 2.2, 0.5], "gold")
    o2 = mb2.finalize(parent=slot_root, collection=collection)

    # 3. WD_HC590_HDA_BaseDeck — Cast matte-black aluminum HDA base chamber, white HelioSeal recirculation
    #    filter/desiccant capsule, AND exposed 12-pole copper-wound brushless FDB spindle stator ring!
    mb3 = sm.MeshBuilder("WD_HC590_HDA_BaseDeck", [0.0, 0.0, 0.0], mats)
    mb3.add_box([0.0, dy_c, -9.8], [dw, dd, 2.8], "chassis_dark", bevel_mm=0.5)
    for sx in (-1.0, 1.0):
        mb3.add_box([sx * (dw * 0.5 - 1.4), dy_c, 0.5], [2.8, dd, 18.2], "chassis_dark", bevel_mm=0.3)
    mb3.add_box([0.0, dy_c - dd * 0.5 + 1.6, 0.5], [dw - 5.6, 3.2, 18.2], "chassis_dark", bevel_mm=0.3)
    mb3.add_box([0.0, dy_c + dd * 0.5 - 1.6, 0.5], [dw - 5.6, 3.2, 18.2], "chassis_dark", bevel_mm=0.3)
    # Lower VCM steel backing plate fixed inside base deck at rear-left corner
    mb3.add_box([-22.0, 62.0, -6.8], [42.0, 26.0, 2.8], "aluminum", bevel_mm=0.5, rot_euler=(0.0, 0.0, -0.32))
    # White HelioSeal recirculation filter / desiccant capsule in front-right chamber corner
    mb3.add_box([37.5, -52.0, -3.2], [16.0, 18.0, 10.5], "desiccant_white", bevel_mm=0.8, rot_euler=(0.0, 0.0, -0.55))
    # Exposed 12-pole copper-wound brushless FDB spindle stator ring at [0, spindle_y, -8.0]!
    mb3.add_cylinder([0.0, spindle_y, -8.2], 14.5, 1.8, "chassis_steel", axis="Z", segments=24)
    for pole in range(12):
        ang = 2.0 * math.pi * pole / 12.0
        px = math.cos(ang) * 10.8
        py = spindle_y + math.sin(ang) * 10.8
        mb3.add_cylinder([px, py, -7.2], 2.2, 2.8, "copper", axis="Z", segments=10)
    mb3.add_cylinder([0.0, spindle_y, -7.0], 5.2, 3.6, "aluminum", axis="Z", segments=16)
    o3 = mb3.finalize(parent=slot_root, collection=collection)

    # 4. WD_HC590_PlatterStack_10x — Lower 10 mirror-polished 95mm platters + spacers on FDB hub
    #    Local origin at EXACT spindle center [0, spindle_y, 0] for wobble-free runtime spin!
    mb4 = sm.MeshBuilder("WD_HC590_PlatterStack_10x", [0.0, spindle_y, 0.0], mats)
    z_start = -7.4
    pitch = 1.48
    for i in range(10):
        pz = z_start + i * pitch
        mb4.add_cylinder([0.0, spindle_y, pz], 47.5, 0.65, "mirror_platter", axis="Z", segments=36, smooth=True)
        if i < 9:
            mb4.add_cylinder([0.0, spindle_y, pz + pitch * 0.5], 15.8, pitch - 0.65, "aluminum", axis="Z", segments=24)
    mb4.add_cylinder([0.0, spindle_y, -0.7], 13.0, 15.6, "chassis_steel", axis="Z", segments=24)
    o4 = mb4.finalize(parent=slot_root, collection=collection)

    # 5. WD_HC590_TopPlatter_Single — Standalone 11th top mirror-polished 95mm ePMR platter + spacer
    #    Local origin at EXACT spindle center [0, spindle_y, 0]!
    mb5 = sm.MeshBuilder("WD_HC590_TopPlatter_Single", [0.0, spindle_y, 0.0], mats)
    pz_top = z_start + 10 * pitch  # +7.4 mm
    mb5.add_cylinder([0.0, spindle_y, pz_top - pitch * 0.5], 15.8, pitch - 0.65, "aluminum", axis="Z", segments=24)
    mb5.add_cylinder([0.0, spindle_y, pz_top], 47.5, 0.65, "mirror_platter", axis="Z", segments=36, smooth=True)
    o5 = mb5.finalize(parent=slot_root, collection=collection)

    # 6. WD_HC590_Spindle_Clamp — Top stainless spindle clamp ring + 6 Torx screws with recessed star sockets
    mb6 = sm.MeshBuilder("WD_HC590_Spindle_Clamp", [0.0, spindle_y, 0.0], mats)
    mb6.add_cylinder([0.0, spindle_y, 8.4], 15.8, 1.4, "aluminum", axis="Z", segments=28)
    for k in range(6):
        ang = k * math.pi / 3.0
        sx_t, sy_t = math.cos(ang) * 9.8, spindle_y + math.sin(ang) * 9.8
        mb6.add_cylinder([sx_t, sy_t, 9.15], 1.55, 0.75, "chassis_steel", axis="Z", segments=10)
        mb6.add_cylinder([sx_t, sy_t, 9.48], 0.72, 0.25, "chassis_dark", axis="Z", segments=6)  # Torx star recess
    o6 = mb6.finalize(parent=slot_root, collection=collection)

    # 7. WD_HC590_HSA_Actuator — Head Stack Assembly rotary E-Block!
    #    Local origin at EXACT rotary pivot axis [piv_x, piv_y, 0] for Three.js seek oscillation & park-to-ramp!
    mb7 = sm.MeshBuilder("WD_HC590_HSA_Actuator", [piv_x, piv_y, 0.0], mats)
    mb7.add_cylinder([piv_x, piv_y, 0.2], 7.4, 17.0, "chassis_steel", axis="Z", segments=24)
    mb7.add_cylinder([piv_x, piv_y, 8.8], 4.8, 1.2, "aluminum", axis="Z", segments=18)
    # Flat Copper Voice Coil winding projecting into rear VCM air-gap
    mb7.add_box([-23.5, 58.0, 0.2], [24.0, 16.0, 4.2], "copper", bevel_mm=0.5, rot_euler=(0.0, 0.0, -0.32))
    mb7.add_box([-23.5, 58.0, 0.2], [14.0, 9.0, 4.6], "chassis_dark", rot_euler=(0.0, 0.0, -0.32))
    # Multi-arm stacked aluminum actuator comb + dual-stage tapered stainless suspension flexures & micro sliders
    arm_yaw = -0.68
    for az in (-6.6, -4.4, -2.2, 0.0, 2.2, 4.4, 6.6):
        mb7.add_box([-13.0, 27.0, az], [6.8, 38.0, 0.78], "aluminum", bevel_mm=0.14, rot_euler=(0.0, 0.0, arm_yaw))
        # Tapered stainless micro-suspension flexure + gold trace bus + read/write head gimbal slider
        mb7.add_box([4.2, 8.8, az], [2.2, 16.5, 0.38], "chassis_steel", rot_euler=(0.0, 0.0, arm_yaw))
        mb7.add_box([3.2, 9.8, az + 0.24], [0.8, 15.0, 0.14], "gold", rot_euler=(0.0, 0.0, arm_yaw))
        mb7.add_box([10.6, 2.0, az], [2.1, 3.0, 0.58], "silicon_ic", rot_euler=(0.0, 0.0, arm_yaw))
    # Golden Kapton flexible preamp ribbon cable with parallel fine copper signal traces curving to feedthrough
    for r_off, r_mat in [(0.0, "gold"), (1.2, "copper"), (-1.2, "copper")]:
        mb7.add_smooth_cable(
            [[-22.0, 38.0, r_off], [-4.0, 38.0, r_off], [18.0, 52.0, -2.0 + r_off], [34.0, 62.0, -5.0 + r_off * 0.5]],
            radius_mm=1.3 if r_off == 0.0 else 0.45, mat_key=r_mat, subdivs_per_seg=4, segments=8,
        )
    mb7.add_box([36.0, 64.0, -4.8], [12.0, 10.0, 5.5], "plastic_black", bevel_mm=0.4)
    o7 = mb7.finalize(parent=slot_root, collection=collection)

    # 8. WD_HC590_VCM_TopMagnet — Removable upper nickel-plated neodymium VCM magnet yoke
    mb8 = sm.MeshBuilder("WD_HC590_VCM_TopMagnet", [0.0, 0.0, 0.0], mats)
    mb8.add_box([-22.0, 62.0, 6.8], [42.0, 26.0, 3.2], "aluminum", bevel_mm=0.6, rot_euler=(0.0, 0.0, -0.32))
    mb8.add_box([-22.0, 62.0, 4.6], [34.0, 19.0, 1.4], "chassis_steel", bevel_mm=0.3, rot_euler=(0.0, 0.0, -0.32))
    for px, py in [(-40.0, 65.0), (-4.0, 56.0)]:
        mb8.add_cylinder([px, py, 3.0], 3.2, 7.2, "chassis_steel", axis="Z", segments=12)
    o8 = mb8.finalize(parent=slot_root, collection=collection)

    # 9. WD_HC590_ParkingRamp — Bright orange polymer Load/Unload Head Parking Ramp
    mb9 = sm.MeshBuilder("WD_HC590_ParkingRamp", [0.0, 0.0, 0.0], mats)
    mb9.add_box([38.5, 16.5, 0.2], [12.5, 26.0, 15.2], "ramp_orange", bevel_mm=0.8, rot_euler=(0.0, 0.0, 0.28))
    o9 = mb9.finalize(parent=slot_root, collection=collection)

    # 10. WD_HC590_HelioCover — Hermetically laser-welded silver HelioSeal lid + gasket + underside damper + Torx screws
    mb10 = sm.MeshBuilder("WD_HC590_HelioCover", [0.0, 0.0, 0.0], mats)
    mb10.add_box([0.0, dy_c, 11.45], [dw, dd, 3.2], "aluminum", bevel_mm=0.6, top_mat="wd_hc590_label")
    mb10.add_cylinder([0.0, spindle_y, 9.4], 44.0, 0.9, "chassis_steel", axis="Z", segments=32)
    for sx in (-1.0, 1.0):
        mb10.add_box([sx * (dw * 0.5 - 2.4), dy_c, 9.25], [2.4, dd - 4.0, 1.1], "rubber_black")
    for sy in (dy_c - dd * 0.5 + 2.4, dy_c + dd * 0.5 - 2.4):
        mb10.add_box([0.0, sy, 9.25], [dw - 6.0, 2.4, 1.1], "rubber_black")
    for sx in (-45.0, 45.0):
        for sy in (dy_c - 64.0, dy_c, dy_c + 64.0):
            mb10.add_cylinder([sx, sy, 12.6], 2.2, 1.0, "chassis_steel", axis="Z", segments=12)
            mb10.add_cylinder([sx, sy, 13.0], 1.0, 0.25, "chassis_dark", axis="Z", segments=6)  # Torx recess
    o10 = mb10.finalize(parent=slot_root, collection=collection)

    return [o1, o2, o3, o4, o5, o6, o7, o8, o9, o10]


def _build_jbod_slot_simple(name: str, rel_loc_mm, mats: dict, parent, collection=None):
    """Build a single-mesh hot-swap 3.5" LFF carrier + WD Ultrastar DC HC590 body for Slots 1..11."""
    dw, dd, dh = 101.6, 147.0, 26.1
    dy_c = 8.5
    rx, ry, rz = rel_loc_mm
    mb = sm.MeshBuilder(name, rel_loc_mm, mats)

    mb.add_box([rx, ry - 74.5, rz], [103.5, 15.0, 27.4], "plastic_black", bevel_mm=0.8, front_mat="jbod_lff_front")
    mb.add_box([rx - 8.0, ry - 81.4, rz], [60.0, 1.8, 7.0], "chassis_dark", bevel_mm=0.5)
    mb.add_box([rx + 33.5, ry - 81.2, rz], [14.5, 2.4, 16.5], "caddy_red", bevel_mm=0.6)
    mb.add_box([rx + 46.0, ry - 81.6, rz + 6.2], [3.0, 1.6, 3.0], "led_nvme_act")
    mb.add_box([rx + 46.0, ry - 81.6, rz - 6.2], [3.0, 1.6, 3.0], "led_drive_fault_red")
    for sx in (-1.0, 1.0):
        mb.add_box([rx + sx * 51.4, ry + 7.5, rz], [1.6, 149.0, 23.0], "chassis_steel", bevel_mm=0.3)
    mb.add_box([rx, ry + dy_c, rz], [dw, dd, dh], "chassis_dark", bevel_mm=0.6, top_mat="wd_hc590_label")
    mb.add_box([rx, ry + dy_c + dd * 0.5 - 1.5, rz - 9.8], [42.0, 3.0, 4.4], "gold")
    return mb.finalize(parent=parent, collection=collection)


def build_rack_jbod_2u_12bay(spec: dict, mats: dict):
    """Build Rack_JBOD_2U_12Bay (Supermicro CSE-826 2U 12-Bay 3.5" LFF SAS4 JBOD at U4-U5)
    with removable JBOD_Top_Cover + 12 individual hot-swap child slots JBOD_LFF_Slot_0..11.
    """
    cs = sm.get_comp_spec(spec, "Rack_JBOD_2U_12Bay")
    W, D, H = cs["dimensions_mm"]    # [482.6, 648.0, 88.0]
    ox, oy, oz = cs["local_pos_mm"]  # [0.0, -68.0, 277.35]
    y_front_rail = -380.0
    y_rear = 256.0
    body_d = y_rear - y_front_rail  # 636.0
    body_yc = (y_front_rail + y_rear) * 0.5  # -62.0
    z_bot = oz - H * 0.5  # 233.35
    z_top = oz + H * 0.5  # 321.35

    mb = sm.MeshBuilder("Rack_JBOD_2U_12Bay", [ox, oy, oz], mats)

    # 1. CSE-826 2U Brushed Steel Outer Enclosure (bottom pan, front drive-bay top bridge, left/right sidewalls)
    mb.add_box([0.0, body_yc, z_bot + 1.2], [437.0, body_d, 2.4], "chassis_steel", bevel_mm=0.5)
    # Fixed front drive-bay top bridge (Y = -380 .. -174, length 206 mm; rear 430 mm is removable JBOD_Top_Cover!)
    mb.add_box([0.0, -277.0, z_top - 1.2], [437.0, 206.0, 2.4], "chassis_steel", bevel_mm=0.5)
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
    mb.add_box([225.0, y_front_rail - 0.5, oz + 34.0], [3.4, 1.4, 3.4], "led_power_green")
    mb.add_box([225.0, y_front_rail - 0.5, oz + 27.0], [3.4, 1.4, 3.4], "led_uid_blue")
    mb.add_box([225.0, y_front_rail - 0.5, oz + 20.0], [3.4, 1.4, 3.4], "led_drive_fault_red")

    # 3. Internal 4x3 LFF Drive Cage Dividers (Y = -380 .. -215)
    for dx in (-105.0, 0.0, 105.0):
        mb.add_box([dx, -297.5, oz], [1.4, 165.0, H - 4.8], "chassis_inner")
    for dz in (262.85, 291.85):
        mb.add_box([0.0, -297.5, dz], [420.0, 165.0, 1.2], "chassis_inner")

    # 4. Internal 12-Bay SAS4 Backplane (Y = -205.0) & 3x 80mm Mid-Chassis PWM Cooling Fans (Y = -120.0)
    mb.add_box([0.0, -205.0, oz], [426.0, 4.0, H - 8.0], "pcb_green", bevel_mm=0.3)
    for fx in (-130.0, 0.0, 130.0):
        mb.add_box([fx, -120.0, oz], [80.0, 38.0, 80.0], "plastic_black", bevel_mm=0.6)
        mb.add_cylinder([fx, -120.0, oz], 18.0, 40.0, "chassis_dark", axis="Y", segments=16, cap_mat="fan_hub")
        mb.add_box([fx, -120.0, z_top - 4.0], [26.0, 14.0, 3.0], "sm_blue", bevel_mm=0.3)

    # 5. Rear Redundant 2x PWS-920P-SQ 920W PSUs (+X right) & Dual SAS4 SFF-8644 Expander Modules (-X/center)
    mb.add_box([0.0, y_rear - 1.5, oz], [437.0, 3.0, H], "chassis_steel")
    for px in (124.0, 182.0):
        mb.add_box([px, 136.0, oz], [54.0, 236.0, 78.0], "chassis_steel", bevel_mm=0.8, top_mat="psu_920p_label")
        mb.add_box([px, y_rear - 2.0, oz], [54.0, 4.0, 78.0], "chassis_dark", bevel_mm=0.5)
        mb.add_box([px - 10.0, y_rear - 0.5, oz + 14.0], [22.0, 1.5, 36.0], "hex_perf")
        mb.add_box([px + 10.0, y_rear - 2.0, oz - 14.0], [22.0, 4.5, 16.0], "plastic_black", bevel_mm=0.4)
        for pin_x, pin_z in [(6.0, -17.0), (14.0, -17.0), (10.0, -11.0)]:
            mb.add_box([px + pin_x, y_rear - 1.0, oz + pin_z], [2.2, 2.5, 4.0], "gold")
        mb.add_box([px - 20.0, y_rear - 1.2, oz - 24.0], [7.0, 2.6, 16.0], "psu_green_latch", bevel_mm=0.5)
        mb.add_box([px - 20.0, y_rear - 0.4, oz + 28.0], [3.6, 1.2, 3.6], "led_psu_ok")
        mb.add_box([px + 10.0, y_rear - 1.0, oz + 28.0], [24.0, 2.2, 3.6], "aluminum", bevel_mm=0.5)

    mb.add_box([-86.0, y_rear - 1.5, oz], [210.0, 3.5, 76.0], "chassis_dark", bevel_mm=0.5)
    mb.add_box([-168.0, y_rear - 0.8, oz], [40.0, 2.0, 64.0], "hex_perf")
    for idx, sx in enumerate([-126.0, -86.0, -46.0, -6.0]):
        mb.add_box([sx, y_rear - 10.0, oz + 12.0], [18.0, 20.0, 12.5], "aluminum", bevel_mm=0.4)
        mb.add_box([sx, y_rear - 0.4, oz + 12.0], [14.5, 1.2, 9.2], "plastic_black")
        mb.add_box([sx, y_rear - 0.3, oz + 22.0], [3.2, 1.0, 2.4], "led_nic_link" if idx < 2 else "led_power_green")
    mb.add_box([48.0, y_rear - 0.8, oz], [66.0, 2.0, 68.0], "hex_perf")

    jbod_obj = mb.finalize()

    # 6. Dedicated Hinged/Removable Service Lid JBOD_Top_Cover (437 x 430 x 2.4 mm over backplane & 3x 80mm fans!)
    #    Centered at world [0.0, +41.0, z_top - 1.2] -> relative to jbod_obj [0.0, -68.0, 277.35] = [0.0, +109.0, +42.8]
    lid_rel = [0.0, 41.0 - oy, (z_top - 1.2) - oz]
    mb_lid = sm.MeshBuilder("JBOD_Top_Cover", lid_rel, mats)
    mb_lid.add_box(lid_rel, [437.0, 430.0, 2.4], "chassis_steel", bevel_mm=0.5)
    # Recessed Supermicro blue tool-less release thumb buttons near front edge of service lid
    for sx in (-136.0, 136.0):
        mb_lid.add_box([lid_rel[0] + sx, lid_rel[1] - 182.0, lid_rel[2] + 1.0], [28.0, 16.0, 0.8], "sm_blue", bevel_mm=0.3)
    mb_lid.finalize(parent=jbod_obj)

    # 7. Build 12 individual hot-swap child slots JBOD_LFF_Slot_0 .. JBOD_LFF_Slot_11
    grid = cs["layout_grid"]
    col_xs = grid["col_x_centers_mm"]
    row_zs_top_down = list(reversed(grid["row_z_centers_mm"]))
    slot_y_world = -302.0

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
