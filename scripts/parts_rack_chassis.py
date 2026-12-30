"""Batch 1: 18U Rack Cabinet, ToR 25GbE Switch, Proxmox Cluster Peers (pve2/pve3/UPS/PDU),
and pve1 Hero Server Chassis Base, Top Cover & Front Control Panel / Rack Ears.

Reads all dimensions and positions dynamically from /content/sm_build/spec.json.
Can be imported by build_master_scene.py OR run standalone in Colab for Batch 1 QA + <=512px preview.
"""

import json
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


def _add_server_1u_peer(mb: sm.MeshBuilder, z_bottom: float, y_front_rail: float) -> None:
    """Add a realistic 1U Supermicro AS-1115CS-TNR peer server (pve2 / pve3) into mb."""
    zc = z_bottom + 21.5
    # Main brushed steel body: 437 x 600 x 43 mm (Y in [y_front_rail, y_front_rail + 600])
    mb.add_box([0.0, y_front_rail + 300.0, zc], [437.0, 600.0, 43.0], "chassis_steel", bevel_mm=0.9)
    # Dark powder-coated front bezel fascia
    mb.add_box([0.0, y_front_rail + 2.0, zc], [435.0, 6.0, 41.0], "chassis_dark", bevel_mm=0.5)
    # 19" rack ears (482.6 mm span) + pull handles protruding to y_front_rail - 16
    for sx in (-1.0, 1.0):
        mb.add_box([sx * 229.9, y_front_rail + 6.0, zc], [22.8, 16.0, 43.0], "chassis_steel", bevel_mm=0.8)
        mb.add_box([sx * 233.0, y_front_rail - 8.0, zc], [12.0, 16.0, 38.0], "chassis_dark", bevel_mm=1.0)
        mb.add_cylinder([sx * 232.0, y_front_rail - 13.0, zc], 3.5, 6.0, "aluminum", axis="Y", segments=14)

    # 5x2 = 10 front 2.5" NVMe drive bezels with photorealistic caddy front decal, red latch & NVMe LEDs
    col_xs = [-176.0, -97.0, -18.0, 61.0, 140.0]
    row_zs = [z_bottom + 11.75, z_bottom + 30.25]
    for cx in col_xs:
        for rz in row_zs:
            mb.add_box([cx, y_front_rail - 2.5, rz], [74.0, 7.0, 16.2], "plastic_black", bevel_mm=0.6, front_mat="nvme_caddy_front")
            # Maroon/red 3D release latch button on right side of carrier
            mb.add_box([cx + 25.5, y_front_rail - 6.3, rz], [11.0, 2.0, 10.5], "caddy_red", bevel_mm=0.5)
            # Active NVMe LED & drive power LED
            mb.add_box([cx + 34.0, y_front_rail - 6.4, rz + 3.0], [2.2, 1.4, 2.2], "led_nvme_act")
            mb.add_box([cx + 34.0, y_front_rail - 6.4, rz - 3.0], [2.2, 1.4, 2.2], "led_power_green")

    # Right Control Panel
    mb.add_box([198.5, y_front_rail - 1.5, zc], [32.0, 8.0, 38.0], "chassis_dark", bevel_mm=0.6)
    mb.add_box([190.0, y_front_rail - 5.8, zc + 12.0], [3.0, 1.2, 3.0], "led_power_green")
    mb.add_box([196.0, y_front_rail - 5.8, zc + 12.0], [3.0, 1.2, 3.0], "led_uid_blue")
    mb.add_box([202.0, y_front_rail - 5.8, zc + 12.0], [3.0, 1.2, 3.0], "led_nic_link")
    mb.add_cylinder([192.0, y_front_rail - 6.0, zc + 2.0], 3.2, 2.0, "aluminum", axis="Y", segments=14)
    mb.add_box([198.5, y_front_rail - 5.6, zc - 10.0], [14.0, 1.8, 12.0], "chassis_dark")

    # Rear detail (Y = y_front_rail + 600): 2x PSUs on +X right, AIOM & I/O on -X/center
    yr = y_front_rail + 599.0
    for px in (130.0, 186.0):
        mb.add_box([px, yr, zc], [52.0, 4.0, 38.0], "chassis_dark", rear_mat="hex_perf")
        mb.add_box([px - 10.0, yr + 2.2, zc], [22.0, 2.0, 16.0], "plastic_black")
        mb.add_box([px + 18.0, yr + 2.2, zc + 10.0], [6.0, 2.0, 14.0], "psu_green_latch", bevel_mm=0.4)
        mb.add_box([px + 18.0, yr + 2.4, zc - 10.0], [3.0, 1.5, 3.0], "led_psu_ok")
    # Rear I/O block & AIOM cages
    mb.add_box([-56.0, yr + 1.0, zc], [80.0, 3.0, 26.0], "chassis_inner")
    mb.add_box([-32.0, yr + 2.6, zc], [16.0, 2.0, 10.0], "vga_blue")
    mb.add_box([-56.0, yr + 2.6, zc - 5.0], [13.0, 2.0, 11.0], "usb3_blue")
    mb.add_box([-168.0, yr + 1.0, zc - 8.0], [72.0, 3.0, 14.0], "chassis_dark")
    mb.add_box([45.0, yr + 1.0, zc - 8.0], [72.0, 3.0, 14.0], "chassis_dark")


def build_rack_cabinet_18u(spec: dict, mats: dict):
    cs = sm.get_comp_spec(spec, "Rack_Cabinet_18U")
    rack = spec["rack"]
    W, D, H = cs["dimensions_mm"]  # 600, 950, 1000
    origin = cs["local_pos_mm"]    # [0, 0, 500]
    y_fr = rack["front_rail_y_mm"] # -380
    y_rr = rack["rear_rail_y_mm"]  # +320
    u1_z = rack["u1_bottom_z_mm"]  # 100
    u_pitch = rack["u_pitch_mm"]   # 44.45
    z_u18_top = u1_z + rack["total_u"] * u_pitch  # 900.1

    mb = sm.MeshBuilder("Rack_Cabinet_18U", origin, mats)

    # 1. Bottom Plinth (Z = 38..100) + 4 heavy leveling feet/casters touching Z = 0
    mb.add_box([0.0, 0.0, 69.0], [W, D, 62.0], "rack_frame", bevel_mm=2.2)
    # Recessed lower front plinth grille strip with hex honeycomb vent
    mb.add_box([0.0, -D * 0.5 + 2.0, 69.0], [W - 110.0, 4.0, 30.0], "hex_perf", bevel_mm=0.5)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            fx, fy = sx * (W * 0.5 - 55.0), sy * (D * 0.5 - 65.0)
            mb.add_cylinder([fx, fy, 10.0], 22.0, 20.0, "rubber_black", axis="Z", segments=18)
            mb.add_cylinder([fx, fy, 29.0], 11.0, 18.0, "rack_rail", axis="Z", segments=14)

    # 2. Top Roof Header (Z = 900.1..1000) with hexagonal fan exhaust grilles & cable brush bays
    roof_h = H - z_u18_top
    mb.add_box([0.0, 0.0, z_u18_top + roof_h * 0.5], [W, D, roof_h], "rack_frame", bevel_mm=2.4)
    # Top hex perforated exhaust fan decks & cable entry brush strips
    for by in (-220.0, 60.0, 300.0):
        mb.add_box([0.0, by, H - 3.5], [400.0, 110.0, 7.0], "hex_perf", bevel_mm=0.6)
    # Front roof Proxmox/datacenter brushed aluminum trim badge strip
    mb.add_box([0.0, -D * 0.5 + 2.5, z_u18_top + roof_h * 0.5], [W - 96.0, 5.0, 18.0], "chassis_dark", bevel_mm=0.6)
    mb.add_box([0.0, -D * 0.5 + 1.0, z_u18_top + roof_h * 0.5 + 14.0], [W - 110.0, 2.0, 3.0], "sm_blue")

    # 3. Four Outer Corner Structural Posts (42x42 mm) with crisp chamfered edges
    post_w = 42.0
    post_h = z_u18_top - 100.0
    post_zc = 100.0 + post_h * 0.5
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px = sx * (W * 0.5 - post_w * 0.5)
            py = sy * (D * 0.5 - post_w * 0.5)
            mb.add_box([px, py, post_zc], [post_w, post_w, post_h], "rack_frame", bevel_mm=1.6)

    # 4. Vented Side Panels (powder-coated steel upper/lower + hex honeycomb intake bands + smoked inspection strip)
    for sx in (-1.0, 1.0):
        # Upper and lower matte powder-coated side trim frames
        mb.add_box([sx * (W * 0.5 - 3.0), 0.0, 220.0], [6.0, D - 90.0, 240.0], "rack_frame", bevel_mm=0.8)
        mb.add_box([sx * (W * 0.5 - 3.0), 0.0, 780.0], [6.0, D - 90.0, 240.0], "rack_frame", bevel_mm=0.8)
        # Hexagonal honeycomb perforation vents inset on upper & lower side bands
        mb.add_box([sx * (W * 0.5 - 1.5), 0.0, 215.0], [3.0, D - 160.0, 165.0], "hex_perf", bevel_mm=0.4)
        mb.add_box([sx * (W * 0.5 - 1.5), 0.0, 785.0], [3.0, D - 160.0, 165.0], "hex_perf", bevel_mm=0.4)
        # Mid tinted smoked inspection window (Alpha+BLEND, ZERO transmission!)
        mb.add_box([sx * (W * 0.5 - 4.0), 0.0, 500.0], [4.0, D - 110.0, 320.0], "rack_glass")
        # Slim structural side mullions framing inspection window
        for mz in (340.0, 660.0):
            mb.add_box([sx * (W * 0.5 - 3.5), 0.0, mz], [7.0, D - 90.0, 12.0], "chassis_dark", bevel_mm=0.6)

    # 5. Tinted Smoked Perforated Front Frame Vertical Accent Trim (front opening stays 100% open & clickable!)
    for sx in (-1.0, 1.0):
        # Outer perforated steel vertical bezel strip framing the front opening
        mb.add_box([sx * (W * 0.5 - 18.0), -D * 0.5 + 8.0, post_zc], [32.0, 16.0, post_h], "hex_perf", bevel_mm=1.0)
        # Subtle smoked glass accent trim + Supermicro blue datacenter pinstripe
        mb.add_box([sx * (W * 0.5 - 36.0), -D * 0.5 + 14.0, post_zc], [10.0, 14.0, post_h], "rack_glass")
        mb.add_box([sx * (W * 0.5 - 42.0), -D * 0.5 + 18.0, post_zc], [4.0, 8.0, post_h], "sm_blue")

    # 6. Rear Structural Cross-Braces & Perforated Rear Upper/Lower Aprons (open service back)
    for rz in (180.0, 500.0, 820.0):
        mb.add_box([0.0, D * 0.5 - 14.0, rz], [W - 84.0, 14.0, 22.0], "rack_frame", bevel_mm=0.8)
    for rz in (128.0, 872.0):
        mb.add_box([0.0, D * 0.5 - 6.0, rz], [W - 92.0, 6.0, 46.0], "hex_perf", bevel_mm=0.5)

    # 7. Four EIA-310-D 19" Galvanized Mounting Rails with realistic cage-nut holes & U01..U18 numbering strips!
    rail_h = z_u18_top - u1_z  # exact 800.1 mm (18U)
    rail_zc = u1_z + rail_h * 0.5
    for ry in (y_fr, y_rr):
        for sx in (-1.0, 1.0):
            # Front mounting flange uses textured rack_eia_rail (square cage-nut holes + U01..U18 labels!)
            if ry < 0:
                mb.add_box([sx * 233.15, ry, rail_zc], [16.3, 4.0, rail_h], "rack_rail", bevel_mm=0.5, front_mat="rack_eia_rail")
            else:
                mb.add_box([sx * 233.15, ry, rail_zc], [16.3, 4.0, rail_h], "rack_rail", bevel_mm=0.5, rear_mat="rack_eia_rail")
            # Side return web
            mb.add_box([sx * 243.0, ry + (14.0 if ry < 0 else -14.0), rail_zc], [3.5, 28.0, rail_h], "rack_rail", bevel_mm=0.5)

    # 8. Supermicro Outer Telescopic Rack Rails MCP-290-00063-0N (at U11 pve1, U9 pve2, U7 pve3)
    rail_depth = y_rr - y_fr  # 700 mm
    rail_yc = (y_fr + y_rr) * 0.5
    for u_slot in (11, 9, 7):
        uz_mid = u1_z + (u_slot - 1) * u_pitch + 21.5
        for sx in (-1.0, 1.0):
            # Outer C-channel rail bolted between front and rear EIA posts
            mb.add_box([sx * 222.5, rail_yc, uz_mid], [5.0, rail_depth, 36.0], "rack_rail", bevel_mm=0.6)
            # Mid telescoping bearing track for pve1 (U11)
            if u_slot == 11:
                mb.add_box([sx * 220.0, rail_yc - 60.0, uz_mid], [3.0, rail_depth - 40.0, 24.0], "aluminum", bevel_mm=0.4)

    # 9. Horizontal Rack Side Tie-Bars & Left Vertical Cable Management Finger Duct (cables live in Rack_Cabling!)
    for tz in (280.0, 560.0, 790.0):
        for sx in (-1.0, 1.0):
            mb.add_box([sx * 256.0, rail_yc, tz], [10.0, rail_depth + 40.0, 18.0], "rack_frame", bevel_mm=0.8)
    # Left rear cable management ring anchors
    for cz in (420.0, 560.0, 700.0, 810.0):
        mb.add_box([-262.0, 255.0, cz], [22.0, 8.0, 10.0], "chassis_dark", bevel_mm=0.5)

    return mb.finalize()


def build_rack_tor_switch_1u(spec: dict, mats: dict):
    cs = sm.get_comp_spec(spec, "Rack_ToR_Switch_1U")
    W, D, H = cs["dimensions_mm"]  # 482.6, 400.0, 43.5
    ox, oy, oz = cs["local_pos_mm"]  # [0, -180, 788.5]
    y_front = oy - D * 0.5  # -380.0
    y_rear = oy + D * 0.5   # +20.0

    mb = sm.MeshBuilder("Rack_ToR_Switch_1U", [ox, oy, oz], mats)

    # Main 1U switch enclosure (440 x 400 x 43.5 mm) with powder-coat steel & crisp ToR fascia
    mb.add_box([ox, oy, oz], [440.0, D, H], "chassis_dark", bevel_mm=1.0, front_mat="tor_fascia")
    # Galvanized 19" rack ears spanning full W = 482.6 mm
    for sx in (-1.0, 1.0):
        mb.add_box([sx * (W * 0.5 - 10.65), y_front + 6.0, oz], [21.3, 12.0, H], "rack_rail", bevel_mm=0.7)
        mb.add_cylinder([sx * 232.5, y_front + 1.0, oz + 12.0], 3.0, 2.0, "aluminum", axis="Y", segments=12)
        mb.add_cylinder([sx * 232.5, y_front + 1.0, oz - 12.0], 3.0, 2.0, "aluminum", axis="Y", segments=12)

    # 24x SFP28 25GbE cages (12 cols x 2 rows) on front panel (Y = y_front)
    for col in range(12):
        px = -108.0 + col * 20.5
        for row, pz in enumerate((oz + 9.0, oz - 9.0)):
            mb.add_box([px, y_front + 1.5, pz], [15.5, 4.0, 11.0], "chassis_steel", bevel_mm=0.3)
            mb.add_box([px, y_front + 0.5, pz], [12.5, 2.0, 8.2], "plastic_black")
            # Active link LEDs using SM_LED_NIC_Link / SM_LED_Power_Green
            led_m = "led_nic_link" if col < 8 else "led_power_green"
            mb.add_box([px, y_front + 0.1, pz + (6.8 if row == 0 else -6.8)], [2.8, 1.0, 1.8], led_m)
            # Populate first 4 columns with SFP28 transceivers + metallic pull bails
            if col < 4:
                mb.add_box([px, y_front + 4.0, pz], [13.5, 10.0, 8.5], "aluminum", bevel_mm=0.3)
                mb.add_box([px, y_front + 1.0, pz], [10.0, 3.0, 5.5], "cable_dac" if row == 0 else "cable_dac_amber")

    # 4x QSFP28 100GbE uplink cages on right
    for q in range(4):
        qx = 148.0 + q * 22.0
        mb.add_box([qx, y_front + 1.5, oz], [18.5, 4.0, 12.5], "chassis_steel", bevel_mm=0.3)
        mb.add_box([qx, y_front + 0.5, oz], [15.5, 2.0, 9.5], "plastic_black")
        mb.add_box([qx, y_front + 0.1, oz + 8.5], [3.5, 1.0, 2.0], "led_amber" if q < 2 else "led_nic_link")

    # Front left status LEDs & Mgmt RJ45
    mb.add_box([-202.0, y_front + 0.2, oz + 10.0], [3.5, 1.2, 3.5], "led_power_green")
    mb.add_box([-194.0, y_front + 0.2, oz + 10.0], [3.5, 1.2, 3.5], "led_nic_link")
    mb.add_box([-198.0, y_front + 1.0, oz - 7.0], [14.0, 3.0, 12.0], "chassis_steel", bevel_mm=0.3)

    # Rear redundant switch PSUs & 4 hex-perforated exhaust fan modules
    for sx in (-165.0, 165.0):
        mb.add_box([sx, y_rear - 2.0, oz], [76.0, 4.0, 36.0], "chassis_steel", bevel_mm=0.4, rear_mat="hex_perf")
        mb.add_box([sx, y_rear - 0.8, oz], [24.0, 2.0, 16.0], "plastic_black")
        mb.add_box([sx + 28.0, y_rear - 0.5, oz + 10.0], [4.0, 1.5, 4.0], "led_psu_ok")
    for fx in (-75.0, -25.0, 25.0, 75.0):
        mb.add_box([fx, y_rear - 1.5, oz], [42.0, 3.0, 34.0], "hex_perf", bevel_mm=0.4)

    return mb.finalize()


def build_rack_cluster_nodes(spec: dict, mats: dict):
    cs = sm.get_comp_spec(spec, "Rack_Cluster_Nodes")
    rack = spec["rack"]
    y_fr = rack["front_rail_y_mm"]  # -380.0
    u1_z = rack["u1_bottom_z_mm"]   # 100.0
    u_pitch = rack["u_pitch_mm"]    # 44.45
    origin = cs["local_pos_mm"]     # [17.35, 7.5, 490.0]

    mb = sm.MeshBuilder("Rack_Cluster_Nodes", origin, mats)

    # 1. Peer Node pve2 (U9) & Peer Node pve3 (U7)
    for u_slot in (9, 7):
        z_bot = u1_z + (u_slot - 1) * u_pitch
        _add_server_1u_peer(mb, z_bottom=z_bot, y_front_rail=y_fr)

    # 2. 2U Online Double-Conversion Rack UPS (U1-U2: Z = 100.0 .. 187.5)
    ups = cs["sub_elements"]["ups_2u_u1_u2"]
    ux, uy, uz = ups["local_pos_mm"]
    uw, ud, uh = ups["dimensions_mm"]  # 482.6, 580.0, 87.5
    uy_front = uy - ud * 0.5  # -380.0
    mb.add_box([ux, uy, uz], [438.0, ud, uh], "chassis_dark", bevel_mm=1.2)
    # 19" 2U mounting ears (482.6 mm span)
    for sx in (-1.0, 1.0):
        mb.add_box([sx * (uw * 0.5 - 11.15), uy_front + 8.0, uz], [22.3, 16.0, uh], "rack_frame", bevel_mm=0.9)
    # Front UPS honeycomb intake panels left & right
    for sx in (-145.0, 145.0):
        mb.add_box([sx, uy_front - 0.5, uz], [118.0, 2.0, 66.0], "hex_perf", bevel_mm=0.5)
    # Recessed LCD display bezel + glowing LCD texture
    mb.add_box([-18.0, uy_front + 0.5, uz + 2.0], [108.0, 4.0, 56.0], "plastic_black", bevel_mm=1.0)
    mb.add_box([-18.0, uy_front - 1.0, uz + 2.0], [96.0, 2.0, 46.0], "chassis_dark", front_mat="ups_lcd")
    # UPS Control buttons & status LEDs to right of LCD
    mb.add_box([54.0, uy_front - 0.8, uz + 14.0], [16.0, 2.0, 10.0], "led_power_green")
    mb.add_cylinder([54.0, uy_front - 1.0, uz - 10.0], 7.0, 3.0, "aluminum", axis="Y", segments=18)

    # 3. 0U Vertical Metered Rack PDU (rear-right post: X in [220, 276], Y in [359, 411], Z in [120, 880])
    pdu = cs["sub_elements"]["pdu_0u_vertical_rear_right"]
    px, py, pz = pdu["local_pos_mm"]  # [248.0, 385.0, 500.0]
    pw, pd, ph = pdu["dimensions_mm"] # [56.0, 52.0, 760.0]
    mb.add_box([px, py, pz], [pw, pd, ph], "chassis_dark", bevel_mm=1.5)
    # Digital current meter near top of PDU
    mb.add_box([px - pw * 0.5 + 1.0, py, 810.0], [3.0, 26.0, 48.0], "led_nic_link")
    # 12x IEC C13 outlets facing inward (-X)
    for k in range(12):
        oz = 175.0 + k * 50.0
        mb.add_box([px - pw * 0.5 + 1.5, py, oz], [4.0, 28.0, 22.0], "plastic_black")
        mb.add_box([px - pw * 0.5 + 0.2, py, oz], [1.5, 18.0, 12.0], "rack_frame")

    # Neat IEC C13/C14 black power cords from 0U PDU to pve2 (U9), pve3 (U7), and 2U UPS (U1-U2)
    cord_routes = [
        [[186.0, 220.0, 477.1], [186.0, 315.0, 477.1], [216.0, 360.0, 475.0], [222.0, 385.0, 475.0]],
        [[130.0, 220.0, 477.1], [130.0, 335.0, 477.1], [216.0, 372.0, 525.0], [222.0, 385.0, 525.0]],
        [[186.0, 220.0, 388.2], [186.0, 315.0, 388.2], [216.0, 360.0, 375.0], [222.0, 385.0, 375.0]],
        [[130.0, 220.0, 388.2], [130.0, 335.0, 388.2], [216.0, 372.0, 425.0], [222.0, 385.0, 425.0]],
        [[140.0, 200.0, 145.0], [140.0, 310.0, 145.0], [216.0, 360.0, 175.0], [222.0, 385.0, 175.0]],
    ]
    for pts in cord_routes:
        mb.add_smooth_cable(pts, radius_mm=4.2, mat_key="cable_power", subdivs_per_seg=4, segments=10)

    return mb.finalize()


def build_rack_cabling(spec: dict, mats: dict):
    """Build interactive Rack_Cabling node for hero server pve1 (U11):
    - 2x C13/C14 redundant power cords (Black A-feed PSU1 + Blue B-feed PSU2 -> 0U PDU) with molded plugs
    - 2x 25GbE SFP28 DAC twinax cables (Cyan AIOM1 + Amber AIOM2 -> U16 ToR Switch) with SFP28 transceivers
    - 1x Yellow CAT6A IPMI cable (AST2600 Rear IPMI LAN -> U16 ToR Switch Mgmt RJ45) with molded boots
    """
    cs = sm.get_comp_spec(spec, "Rack_Cabling")
    origin = cs["local_pos_mm"]
    mb = sm.MeshBuilder("Rack_Cabling", origin, mats)

    # Hero pve1 seated at U11: origin = [0, -380, 544.5], rear face Y = +220.0 mm
    # 1. Two C13/C14 Redundant Power Cords (PSU1 Black A-feed + PSU2 Blue B-feed -> 0U PDU at X=220, Y=385)
    psu_cords = [
        # (psu_inlet_x, pdu_outlet_z, cable_mat, boot_mat)
        (140.0, 625.0, "cable_power", "plastic_black"),
        (196.0, 575.0, "cable_power_blue", "sm_blue"),
    ]
    for inlet_x, pdu_z, cmat, bmat in psu_cords:
        z_in = 565.1
        # Molded IEC C13 female plug seated at PSU rear AC inlet (Y = 220..248)
        mb.add_box([inlet_x, 234.0, z_in], [20.0, 28.0, 14.5], "plastic_black", bevel_mm=1.0)
        mb.add_box([inlet_x, 252.0, z_in], [11.0, 10.0, 10.0], bmat, bevel_mm=0.8)
        # Molded IEC C14 male plug seated at 0U PDU inward face (X = 200..220, Y = 385)
        mb.add_box([210.0, 385.0, pdu_z], [20.0, 15.0, 14.5], "plastic_black", bevel_mm=1.0)
        mb.add_box([196.0, 385.0, pdu_z], [10.0, 10.0, 10.0], bmat, bevel_mm=0.8)
        # Smooth organic Catmull-Rom power cord curve
        mid_y = 318.0 if inlet_x < 160.0 else 296.0
        pts = [
            [inlet_x, 255.0, z_in],
            [inlet_x + 8.0, mid_y, z_in + (pdu_z - z_in) * 0.25],
            [176.0, 362.0, z_in + (pdu_z - z_in) * 0.72],
            [193.0, 385.0, pdu_z],
        ]
        mb.add_smooth_cable(pts, radius_mm=4.4, mat_key=cmat, subdivs_per_seg=6, segments=10)

    # 2. Two 25GbE SFP28 DAC Twinax Cables (AIOM1 Cyan + AIOM2 Amber -> ToR Switch U16 front ports)
    # AIOM1 port 1: (-190, 215.5, 558.8) -> ToR Port 1: (-108.0, -380.0, 797.5)
    # AIOM2 port 1: (+29, 215.5, 558.8)  -> ToR Port 2: (-87.5,  -380.0, 779.5)
    dac_specs = [
        # (src_x, dst_x, dst_z, duct_x, rear_y, cmat)
        (-190.0, -108.0, 797.5, -258.0, 252.0, "cable_dac"),
        (29.0, -87.5, 779.5, -266.0, 268.0, "cable_dac_amber"),
    ]
    for src_x, dst_x, dst_z, duct_x, rear_y, cmat in dac_specs:
        z_aiom = 558.8
        # Rear AIOM SFP28 metal transceiver shell + colored strain-relief boot (Y = 216..242)
        mb.add_box([src_x, 226.0, z_aiom], [13.2, 20.0, 8.6], "aluminum", bevel_mm=0.5)
        mb.add_box([src_x, 239.0, z_aiom], [9.5, 10.0, 7.6], cmat, bevel_mm=0.5)
        # Front ToR Switch SFP28 metal transceiver shell + pull-tab boot (Y = -380..-394)
        mb.add_box([dst_x, -385.5, dst_z], [13.0, 11.0, 8.2], "aluminum", bevel_mm=0.4)
        mb.add_box([dst_x, -392.5, dst_z], [9.0, 6.0, 7.0], cmat, bevel_mm=0.4)
        # Smooth structured Catmull-Rom cable path: rear AIOM -> rear tray -> left duct -> rise to U16 -> ToR front
        pts = [
            [src_x, 242.0, z_aiom],
            [src_x, rear_y, z_aiom],
            [duct_x + 20.0, rear_y, z_aiom],
            [duct_x, rear_y - 12.0, z_aiom + 22.0],
            [duct_x, rear_y - 24.0, dst_z - 16.0],
            [duct_x, 60.0, dst_z],
            [duct_x, -330.0, dst_z],
            [duct_x + 8.0, -392.0, dst_z],
            [dst_x - 16.0, -393.0, dst_z],
            [dst_x, -393.0, dst_z],
        ]
        mb.add_smooth_cable(pts, radius_mm=3.2, mat_key=cmat, subdivs_per_seg=4, segments=10)

    # 3. One Yellow CAT6A IPMI Management Cable (AST2600 IPMI LAN -> ToR Switch U16 Mgmt RJ45)
    # Rear IPMI RJ45: (-56.0, 216.0, 572.2) -> ToR Mgmt RJ45: (-198.0, -380.0, 781.5)
    mb.add_box([-56.0, 224.0, 572.2], [11.5, 16.0, 9.0], "cable_ipmi_yellow", bevel_mm=0.6)
    mb.add_box([-198.0, -387.0, 781.5], [11.5, 14.0, 9.0], "cable_ipmi_yellow", bevel_mm=0.6)
    ipmi_pts = [
        [-56.0, 232.0, 572.2],
        [-56.0, 260.0, 572.2],
        [-242.0, 260.0, 572.2],
        [-262.0, 246.0, 594.0],
        [-262.0, 238.0, 774.0],
        [-262.0, 40.0, 781.5],
        [-262.0, -335.0, 781.5],
        [-252.0, -391.0, 781.5],
        [-214.0, -391.0, 781.5],
        [-198.0, -391.0, 781.5],
    ]
    mb.add_smooth_cable(ipmi_pts, radius_mm=2.9, mat_key="cable_ipmi_yellow", subdivs_per_seg=4, segments=10)

    # 4. Crisp black Velcro cable management ties bundling the left duct & rear tray
    for tz in (620.0, 700.0, 760.0):
        mb.add_box([-262.0, 242.0, tz], [18.0, 22.0, 8.0], "plastic_black", bevel_mm=0.5)
    for ty in (-240.0, -60.0, 120.0):
        mb.add_box([-262.0, ty, 788.0], [18.0, 8.0, 28.0], "plastic_black", bevel_mm=0.5)

    return mb.finalize()


def build_sm_chassis_base(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_Chassis_Base")
    W, D, H = cs["dimensions_mm"]  # 437.0, 600.0, 41.5
    origin = cs["local_pos_mm"]    # [0.0, 300.0, 20.75]
    hw = W * 0.5                   # 218.5
    wall_t = 1.6

    mb = sm.MeshBuilder("SM_Chassis_Base", origin, mats)

    # 1. Bottom steel pan (Z = 0 .. 1.6) with crisp beveled edges
    mb.add_box([0.0, D * 0.5, 0.8], [W, D, 1.6], "chassis_steel", bevel_mm=0.4)

    # 2. Left & right outer sidewalls (X = +-218.5) + flush inner telescopic slide rail MCP-290-00063-0N
    for sx in (-1.0, 1.0):
        mb.add_box([sx * (hw - wall_t * 0.5), D * 0.5, H * 0.5], [wall_t, D, H], "chassis_steel", bevel_mm=0.4)
        mb.add_box([sx * (hw - 0.6), 310.0, 21.0], [1.2, 540.0, 20.0], "aluminum", bevel_mm=0.3)
        mb.add_box([sx * (hw - 0.5), 110.0, 21.0], [1.0, 24.0, 14.0], "sm_blue", bevel_mm=0.2)

    # 3. Front drive bay top bridge strip (Y = 0..40, Z = 39.5..41.5) & cage dividers (Y = 0..125)
    mb.add_box([0.0, 20.0, 40.5], [W - 3.2, 40.0, 2.0], "chassis_steel", bevel_mm=0.4)
    for dx in (-136.5, -57.5, 21.5, 100.5, 180.5):
        mb.add_box([dx, 62.5, 20.5], [1.4, 124.0, 38.0], "chassis_inner")
    mb.add_box([-18.0, 62.5, 21.0], [395.0, 122.0, 1.0], "chassis_inner")

    # 4. Internal PSU bay divider wall at X = +100.0 + front PSU silver cable duct/baffle
    mb.add_box([100.0, 424.0, 20.8], [1.8, 352.0, 39.0], "chassis_inner")
    mb.add_box([158.0, 209.0, 21.0], [114.0, 82.0, 38.0], "chassis_steel", bevel_mm=0.8)
    mb.add_box([158.0, 439.0, 20.8], [1.6, 322.0, 39.0], "chassis_inner")

    # 5. Fan wall mounting channel floor/side flanges (Y = 166..226)
    mb.add_box([-59.0, 166.5, 20.5], [310.0, 2.0, 38.0], "chassis_dark", bevel_mm=0.3)
    mb.add_box([-59.0, 225.5, 20.5], [310.0, 2.0, 38.0], "chassis_dark", bevel_mm=0.3)

    # 6. Rear chassis wall (Y = 598.4..600.0) with REAL cutouts for PSUs, Slot 2/A2, Rear I/O, Slot 1/A1
    yr = D - 0.8
    mb.add_box([0.0, yr, 2.0], [W, 1.6, 4.0], "chassis_steel")
    mb.add_box([0.0, yr, 40.25], [W, 1.6, 2.5], "chassis_steel")
    for mx, mw in [(-215.2, 6.5), (-100.0, 4.0), (-12.0, 4.0), (99.0, 6.0), (216.2, 4.5)]:
        mb.add_box([mx, yr, 20.75], [mw, 1.6, 39.0], "chassis_steel")
    mb.add_box([-156.0, yr, 20.5], [108.0, 1.6, 2.2], "chassis_steel")
    mb.add_box([43.0, yr, 20.5], [106.0, 1.6, 2.2], "chassis_steel")

    # 7. Brass standoffs under H13SSW (Z = 1.6..6.2)
    for sx in (-204.0, -58.0, 88.0):
        for sy in (268.0, 426.0, 584.0):
            mb.add_cylinder([sx, sy, 3.9], 3.2, 4.6, "gold", axis="Z", segments=10)

    return mb.finalize(parent=parent)


def build_sm_top_cover(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_Top_Cover")
    W, D, H = cs["dimensions_mm"]  # 437.0, 560.0, 3.0
    ox, oy, oz = cs["local_pos_mm"]  # [0.0, 320.0, 41.5]
    y0 = oy - D * 0.5  # 40.0

    mb = sm.MeshBuilder("SM_Top_Cover", [ox, oy, oz], mats)

    # Main brushed steel top lid (Z = 41.5..43.0) with service schematic decal & subtle bevel
    mb.add_box([ox, oy, 42.25], [W, D, 1.5], "chassis_steel", bevel_mm=0.5, top_mat="top_cover_decal")
    # Folded side hem lips (Z = 40.0..41.5)
    for sx in (-1.0, 1.0):
        mb.add_box([sx * (W * 0.5 - 1.5), oy, 40.75], [3.0, D, 1.5], "chassis_steel", bevel_mm=0.3)
    # Front and rear stiffening lips
    mb.add_box([ox, y0 + 4.0, 40.75], [W - 6.0, 8.0, 1.5], "chassis_inner")
    mb.add_box([ox, oy + D * 0.5 - 4.0, 40.75], [W - 6.0, 8.0, 1.5], "chassis_inner")
    # Signature Supermicro blue tool-less release thumb buttons recessed near front of cover
    for sx in (-148.0, 148.0):
        mb.add_box([sx, y0 + 36.0, 42.6], [28.0, 16.0, 0.8], "sm_blue", bevel_mm=0.3)

    return mb.finalize(parent=parent)


def build_sm_front_control_ears(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_Front_Control_Ears")
    W, D, H = cs["dimensions_mm"]  # 482.6, 40.0, 43.0
    ox, oy, oz = cs["local_pos_mm"]  # [0.0, 4.0, 21.5]

    mb = sm.MeshBuilder("SM_Front_Control_Ears", [ox, oy, oz], mats)

    # 1. Left & Right 19" Rack-Mount Ears with beveled C-handles & knurled retention thumbscrews
    for sx in (-1.0, 1.0):
        mb.add_box([sx * 220.5, 12.0, 21.5], [4.0, 24.0, 43.0], "chassis_steel", bevel_mm=0.5)
        mb.add_box([sx * 229.9, -1.0, 21.5], [22.8, 6.0, 43.0], "chassis_steel", bevel_mm=0.9)
        mb.add_box([sx * 235.5, -10.0, 38.0], [11.6, 12.0, 6.0], "chassis_dark", bevel_mm=0.9)
        mb.add_box([sx * 235.5, -10.0, 5.0], [11.6, 12.0, 6.0], "chassis_dark", bevel_mm=0.9)
        mb.add_box([sx * 235.5, -13.5, 21.5], [11.6, 5.0, 36.0], "aluminum", bevel_mm=0.9)
        mb.add_cylinder([sx * 227.5, -6.5, 21.5], 3.8, 7.0, "aluminum", axis="Y", segments=16)

    # 2. Left Pull-Out Service Tag Tab (above Bay 1, per MNL-2579 p.11 Fig 1-1)
    mb.add_box([-176.0, 2.0, 40.5], [56.0, 28.0, 2.4], "plastic_white", bevel_mm=0.4)
    mb.add_box([-176.0, -12.5, 40.5], [28.0, 3.0, 2.6], "sm_blue", bevel_mm=0.4)

    # 3. Right Front Control Panel (MNL-2579 p.13 Fig 1-2) with dedicated animated LED materials
    mb.add_box([198.5, 9.0, 21.5], [34.0, 22.0, 39.0], "chassis_dark", bevel_mm=0.9)
    # 5 status LEDs along top row: Power, HDD/NVMe, NIC1, NIC2, Info/UID
    led_specs = [
        (186.5, "led_power_green"),
        (192.5, "led_nvme_act"),
        (198.5, "led_nic_link"),
        (204.5, "led_nic_link"),
        (210.5, "led_uid_blue"),
    ]
    for lx, lm in led_specs:
        mb.add_box([lx, -2.2, 34.5], [3.2, 1.2, 2.8], lm)

    # Tactile Power button (left) & UID / BMC Reset button (right)
    mb.add_cylinder([191.5, -2.4, 23.0], 4.2, 2.0, "aluminum", axis="Y", segments=16)
    mb.add_cylinder([191.5, -3.2, 23.0], 2.2, 0.8, "led_power_green", axis="Y", segments=14)
    mb.add_box([206.0, -2.3, 23.0], [7.5, 2.0, 5.5], "sm_blue", bevel_mm=0.5)

    # 2x Stacked Front USB 2.0 Type-A Ports at bottom
    for uz in (13.0, 6.2):
        mb.add_box([198.5, -1.5, uz], [15.0, 3.0, 5.2], "chassis_steel", bevel_mm=0.3)
        mb.add_box([198.5, -2.3, uz], [12.5, 1.6, 3.4], "plastic_black")
        mb.add_box([198.5, -2.4, uz + 0.6], [11.0, 1.4, 1.2], "plastic_white")

    return mb.finalize(parent=parent)


def build_batch1(spec: dict, mats: dict, pve1_root=None) -> list:
    objs = [
        build_rack_cabinet_18u(spec, mats),
        build_rack_tor_switch_1u(spec, mats),
        build_rack_cluster_nodes(spec, mats),
        build_rack_cabling(spec, mats),
        build_sm_chassis_base(spec, mats, parent=pve1_root),
        build_sm_top_cover(spec, mats, parent=pve1_root),
        build_sm_front_control_ears(spec, mats, parent=pve1_root),
    ]
    return objs


def run_standalone() -> None:
    t0 = time.time()
    job_dir = sm.get_job_dir()
    sm.clear_scene()
    spec = sm.load_spec()
    mats = sm.build_materials(glb_safe=True)

    # Create PVE1_SlideRoot at exact spec origin so rack + hero chassis align cleanly
    pve1_origin_mm = spec["coordinate_convention"]["pve1_origin_in_rack_mm"]
    pve1_root = bpy.data.objects.new("PVE1_SlideRoot", None)
    pve1_root.location = Vector(pve1_origin_mm) * sm.MM
    bpy.context.scene.collection.objects.link(pve1_root)

    built = build_batch1(spec, mats, pve1_root=pve1_root)

    # Slide pve1 slightly out (-220 mm) ONLY for preview clarity AFTER computing spec QA at rest!
    qa = sm.compute_batch_qa(built, spec, batch_name="M2_Batch1_Rack_Chassis", t0=t0)

    # Preview framing: slide pve1 out 220mm & lift top cover 80mm visually so all 6 Batch 1 parts shine
    pve1_root.location.y -= 0.220
    for o in built:
        if o.name == "SM_Top_Cover":
            o.location.z += 0.080

    prev_info = sm.render_batch_preview(
        built,
        job_dir / "m2_b1_preview.jpg",
        cam_dir=(-0.78, -1.18, 0.56),
        width=512,
        height=384,
        samples=36,
        dist_mult=2.35,
    )
    qa["preview"] = prev_info
    qa["duration_sec"] = round(time.time() - t0, 2)
    (job_dir / "status.json").write_text(json.dumps(qa, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run_standalone()
