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
import parts_jbod_drives as jd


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

    # Rear detail (Y <= y_front_rail + 600): 2x PSUs on +X right, AIOM & I/O on -X/center
    yr = y_front_rail + 596.4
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
    # Top hex perforated exhaust fan decks & cable entry brush strips (raised +0.8mm to prevent coplanar Z-fighting)
    for by in (-220.0, 60.0, 300.0):
        mb.add_box([0.0, by, H - 2.7], [400.0, 110.0, 7.0], "hex_perf", bevel_mm=0.6)
    # Front roof Proxmox/datacenter brushed aluminum trim badge strip
    mb.add_box([0.0, -D * 0.5 + 2.5, z_u18_top + roof_h * 0.5], [W - 96.0, 5.0, 18.0], "chassis_dark", bevel_mm=0.6)
    mb.add_box([0.0, -D * 0.5 + 0.2, z_u18_top + roof_h * 0.5 + 14.0], [W - 110.0, 2.0, 3.0], "sm_blue")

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
        # Hexagonal honeycomb perforation vents raised +0.8mm outward from side steel face
        mb.add_box([sx * (W * 0.5 - 0.7), 0.0, 215.0], [3.0, D - 160.0, 165.0], "hex_perf", bevel_mm=0.4)
        mb.add_box([sx * (W * 0.5 - 0.7), 0.0, 785.0], [3.0, D - 160.0, 165.0], "hex_perf", bevel_mm=0.4)
        # Mid tinted smoked inspection window (Alpha+BLEND, ZERO transmission!)
        mb.add_box([sx * (W * 0.5 - 4.0), 0.0, 500.0], [4.0, D - 110.0, 320.0], "rack_glass")
        # Slim structural side mullions framing inspection window
        for mz in (340.0, 660.0):
            mb.add_box([sx * (W * 0.5 - 3.5), 0.0, mz], [7.0, D - 90.0, 12.0], "chassis_dark", bevel_mm=0.6)

    # 5. Tinted Smoked Perforated Front Frame Vertical Accent Trim (front opening stays 100% open & clickable!)
    for sx in (-1.0, 1.0):
        # Outer perforated steel vertical bezel strip offset -0.8mm forward from post face
        mb.add_box([sx * (W * 0.5 - 18.0), -D * 0.5 + 7.2, post_zc], [32.0, 16.0, post_h], "hex_perf", bevel_mm=1.0)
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

    # 8. Supermicro Outer Telescopic Rack Rails MCP-290-00063-0N (at U11 pve1, U9 pve2, U7 pve3, U4 JBOD, U1 UPS)
    rail_depth = y_rr - y_fr  # 700 mm
    rail_yc = (y_fr + y_rr) * 0.5
    for u_slot in (11, 9, 7, 4, 1):
        uz_mid = u1_z + (u_slot - 1) * u_pitch + 21.5
        for sx in (-1.0, 1.0):
            mb.add_box([sx * 222.5, rail_yc, uz_mid], [5.0, rail_depth, 36.0], "rack_rail", bevel_mm=0.6)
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


def build_rack_patch_panel_1u(spec: dict, mats: dict):
    """Build Rack_Patch_Panel_1U (U15): 24-port CAT6A Shielded + 6-port Aqua OM4 LC-Duplex Fiber Cassette,
    front horizontal finger-duct organizer comb, and rear 110/Keystone termination support bar.
    """
    cs = sm.get_comp_spec(spec, "Rack_Patch_Panel_1U")
    W, D, H = cs["dimensions_mm"]    # [482.6, 160.0, 43.5]
    ox, oy, oz = cs["local_pos_mm"]  # [0.0, -312.0, 744.05] -> Y in [-392.0, -232.0]
    y_front = -380.0
    y_rear = oy + D * 0.5            # -232.0

    mb = sm.MeshBuilder("Rack_Patch_Panel_1U", [ox, oy, oz], mats)

    # 1. Main 1U steel patch faceplate (482.6 x 8 x 43.5 mm) flush on front rail Y = -380.0
    mb.add_box([0.0, y_front + 4.0, oz], [440.0, 8.0, H], "chassis_dark", bevel_mm=0.7, front_mat="patch_panel_front")
    for sx in (-1.0, 1.0):
        mb.add_box([sx * (W * 0.5 - 10.65), y_front + 4.0, oz], [21.3, 8.0, H], "rack_rail", bevel_mm=0.6)
        for sz in (oz + 12.0, oz - 12.0):
            mb.add_cylinder([sx * 232.5, y_front + 0.5, sz], 2.8, 1.8, "aluminum", axis="Y", segments=10)

    # 2. 24x 3D Recessed Keystone Jacks (01-18 Shielded Metallic CAT6A + 19-24 Aqua OM4 LC Duplex Fiber)
    for i in range(24):
        px = -200.0 + i * 17.4
        is_fiber = i >= 18
        mb.add_box([px, y_front + 6.0, oz - 1.5], [13.2, 12.0, 14.5], "cable_fiber_aqua" if is_fiber else "chassis_steel", bevel_mm=0.25)
        mb.add_box([px, y_front + 0.5, oz - 1.5], [10.0, 1.4, 10.5], "plastic_black")
        # Rear Keystone punch-down block
        mb.add_box([px, y_front + 24.0, oz - 1.5], [12.0, 26.0, 13.0], "plastic_black")

    # 3. Sleek Horizontal Front Finger-Duct Cable Organizer Bar (Y = -392.0 .. -380.0)
    mb.add_box([0.0, y_front - 6.0, oz - 18.5], [434.0, 12.0, 4.0], "chassis_dark", bevel_mm=0.4)
    for fx in range(-196, 204, 24):
        mb.add_box([float(fx), y_front - 6.0, oz - 11.0], [3.5, 11.5, 14.0], "plastic_black", bevel_mm=0.3)

    # 4. Rear Steel Cable Management Support Bar & Termination Shelf reaching Y = y_rear (-232.0)
    for sx in (-1.0, 1.0):
        mb.add_box([sx * 212.0, (y_front + y_rear) * 0.5, oz], [4.0, y_rear - y_front, 26.0], "rack_rail", bevel_mm=0.4)
    mb.add_box([0.0, y_rear - 4.0, oz], [428.0, 8.0, 22.0], "chassis_dark", bevel_mm=0.5)

    return mb.finalize()


def build_rack_oob_switch_1u(spec: dict, mats: dict):
    """Build Rack_OOB_Switch_1U (U14): 1U 24-Port 1GbE RJ45 + 2x 10G SFP+ Out-of-Band Mgmt Switch."""
    cs = sm.get_comp_spec(spec, "Rack_OOB_Switch_1U")
    W, D, H = cs["dimensions_mm"]    # [482.6, 240.0, 43.5]
    ox, oy, oz = cs["local_pos_mm"]  # [0.0, -260.0, 699.6] -> Y in [-380.0, -140.0]
    y_front = oy - D * 0.5           # -380.0
    y_rear = oy + D * 0.5            # -140.0

    mb = sm.MeshBuilder("Rack_OOB_Switch_1U", [ox, oy, oz], mats)

    # Main 1U enclosure (440 x 240 x 43.5 mm)
    mb.add_box([ox, oy, oz], [440.0, D, H], "chassis_dark", bevel_mm=0.9, front_mat="oob_switch_front")
    for sx in (-1.0, 1.0):
        mb.add_box([sx * (W * 0.5 - 10.65), y_front + 6.0, oz], [21.3, 12.0, H], "rack_rail", bevel_mm=0.7)
        for sz in (oz + 12.0, oz - 12.0):
            mb.add_cylinder([sx * 232.5, y_front + 1.0, sz], 2.8, 1.8, "aluminum", axis="Y", segments=10)

    # 24x 1GbE RJ45 Ports (12 cols x 2 rows) + status LEDs
    for col in range(12):
        px = -102.0 + col * 20.5
        for row, pz in enumerate((oz + 8.5, oz - 8.5)):
            mb.add_box([px, y_front + 1.8, pz], [15.0, 4.0, 11.5], "chassis_steel", bevel_mm=0.25)
            mb.add_box([px, y_front + 0.6, pz], [12.0, 1.8, 8.8], "plastic_black")
            led_m = "led_power_green" if col < 6 else "led_nic_link"
            mb.add_box([px - 4.0, y_front + 0.2, pz + (6.6 if row == 0 else -6.6)], [2.4, 0.8, 1.6], led_m)

    # 2x 10G SFP+ Uplink Cages on front right
    for sx in (158.0, 184.0):
        mb.add_box([sx, y_front + 1.8, oz], [16.5, 4.5, 11.5], "aluminum", bevel_mm=0.3)
        mb.add_box([sx, y_front + 0.6, oz], [13.5, 2.0, 8.8], "plastic_black")
        mb.add_box([sx, y_front + 0.2, oz + 8.0], [3.0, 0.8, 1.8], "led_nic_link")

    # Front left PWR/SYS LEDs
    mb.add_box([-200.0, y_front + 0.2, oz + 12.0], [3.5, 1.0, 3.5], "led_power_green")
    mb.add_box([-192.0, y_front + 0.2, oz + 12.0], [3.5, 1.0, 3.5], "led_uid_blue")

    # Rear AC Inlet (+X right, Y = y_rear = -140) & hex exhaust grille
    mb.add_box([145.0, y_rear - 2.0, oz], [28.0, 4.0, 18.0], "plastic_black", bevel_mm=0.4)
    for pin_x in (139.0, 145.0, 151.0):
        mb.add_box([pin_x, y_rear - 0.8, oz], [2.0, 2.2, 4.5], "gold")
    mb.add_box([-120.0, y_rear - 1.2, oz], [140.0, 2.4, 32.0], "hex_perf", bevel_mm=0.3)

    return mb.finalize()


def build_rack_blanking_panels(spec: dict, mats: dict):
    """Build Rack_Blanking_Panels (fixed 1U panels in U03, U06, U08, U10, U12, U13)
    + toggleable child node Rack_Blanking_U17 (visible in Variant 1 MikroTik Only, hidden when NGFW occupies U17).
    """
    cs = sm.get_comp_spec(spec, "Rack_Blanking_Panels")
    rack = spec["rack"]
    u1_z = rack["u1_bottom_z_mm"]  # 100.0
    u_pitch = rack["u_pitch_mm"]   # 44.45
    ox, oy, oz = cs["local_pos_mm"]  # [0.0, -375.0, 521.95]

    def _add_1u_blank(mb_obj: sm.MeshBuilder, z_center: float, y_center: float):
        # Matte-black snap-in steel 1U blanking plate (482.6 x 14.0 x 43.8 mm, MCP-210-00084-0B)
        mb_obj.add_box([0.0, y_center - 4.0, z_center], [482.6, 6.0, 43.8], "rack_frame", bevel_mm=0.8)
        # Rear stiffening return flange (reaches y_center + 7.0 -> exact 14.0 mm depth!)
        mb_obj.add_box([0.0, y_center + 2.5, z_center + 19.5], [442.0, 9.0, 3.0], "chassis_dark")
        mb_obj.add_box([0.0, y_center + 2.5, z_center - 19.5], [442.0, 9.0, 3.0], "chassis_dark")
        # Subtle recessed brushed horizontal airflow-dam ribs + snap-in ear clips
        for dz in (-10.0, 0.0, 10.0):
            mb_obj.add_box([0.0, y_center - 6.8, z_center + dz], [418.0, 0.8, 3.8], "chassis_dark", bevel_mm=0.2)
        for sx in (-1.0, 1.0):
            mb_obj.add_box([sx * 232.0, y_center - 6.5, z_center], [10.0, 1.4, 24.0], "plastic_black", bevel_mm=0.3)

    mb = sm.MeshBuilder("Rack_Blanking_Panels", [ox, oy, oz], mats)
    for u_slot in (3, 6, 8, 10, 12, 13):
        zc = u1_z + (u_slot - 1) * u_pitch + 21.9
        _add_1u_blank(mb, zc, oy)
    parent_obj = mb.finalize()

    # Dedicated toggleable child node Rack_Blanking_U17 (U17: z_bottom = 811.20 -> z_center = 833.10)
    z_u17 = u1_z + (17 - 1) * u_pitch + 21.9  # 833.10
    rel_u17 = [0.0, 0.0, z_u17 - oz]
    mb17 = sm.MeshBuilder("Rack_Blanking_U17", rel_u17, mats)
    _add_1u_blank(mb17, rel_u17[2], 0.0)
    mb17.finalize(parent=parent_obj)

    return parent_obj


def build_rack_cluster_nodes(spec: dict, mats: dict):
    """Build ONLY Proxmox cluster peer servers pve2 (U9) & pve3 (U7)."""
    cs = sm.get_comp_spec(spec, "Rack_Cluster_Nodes")
    rack = spec["rack"]
    y_fr = rack["front_rail_y_mm"]  # -380.0
    u1_z = rack["u1_bottom_z_mm"]   # 100.0
    u_pitch = rack["u_pitch_mm"]    # 44.45
    origin = cs["local_pos_mm"]     # [0.0, -88.0, 432.65]

    mb = sm.MeshBuilder("Rack_Cluster_Nodes", origin, mats)
    for u_slot in (9, 7):
        z_bot = u1_z + (u_slot - 1) * u_pitch
        _add_server_1u_peer(mb, z_bottom=z_bot, y_front_rail=y_fr)

    return mb.finalize()


def build_rack_ups_2u(spec: dict, mats: dict):
    """Build standalone Rack_UPS_2U (U1-U2, 3000 VA / 2700 W Online Double-Conversion)
    with crisp 1024px front LCD + detailed rear panel (IEC C20 16A in, 2x C19 + 8x C13 out, EPO, SNMP/USB NUT).
    """
    cs = sm.get_comp_spec(spec, "Rack_UPS_2U")
    uw, ud, uh = cs["dimensions_mm"]  # [482.6, 580.0, 87.5]
    ux, uy, uz = cs["local_pos_mm"]   # [0.0, -90.0, 143.75]
    uy_front = uy - ud * 0.5          # -380.0
    uy_rear = uy + ud * 0.5           # +200.0

    mb = sm.MeshBuilder("Rack_UPS_2U", [ux, uy, uz], mats)

    # 1. Main 2U powder-coated black steel enclosure (438 x 576 x 87.5 mm, recessed 2mm at front/rear for flush controls)
    mb.add_box([ux, uy, uz], [438.0, ud - 4.0, uh], "chassis_dark", bevel_mm=1.2)
    # 19" 2U mounting ears spanning exact 482.6 mm, flush at Y = uy_front = -380.0
    for sx in (-1.0, 1.0):
        mb.add_box([sx * (uw * 0.5 - 11.15), uy_front + 8.0, uz], [22.3, 16.0, uh], "rack_frame", bevel_mm=0.9)
        for sz in (uz + 22.0, uz - 22.0):
            mb.add_cylinder([sx * 232.5, uy_front + 1.2, sz], 3.2, 2.0, "aluminum", axis="Y", segments=12)

    # 2. Front Panel (flush within Y >= uy_front): Hex honeycomb intakes, backlit 1024px LCD, Feed A badge, power controls
    for sx in (-145.0, 145.0):
        mb.add_box([sx, uy_front + 1.6, uz], [118.0, 1.8, 66.0], "hex_perf", bevel_mm=0.5)
    mb.add_box([-18.0, uy_front + 2.4, uz + 2.0], [110.0, 3.6, 58.0], "plastic_black", bevel_mm=1.0)
    mb.add_box([-18.0, uy_front + 1.0, uz + 2.0], [98.0, 1.6, 48.0], "chassis_dark", front_mat="ups_lcd")
    mb.add_box([54.0, uy_front + 1.0, uz + 18.0], [18.0, 1.6, 8.0], "pdu_red_accent", bevel_mm=0.3)
    mb.add_box([54.0, uy_front + 1.0, uz + 6.0], [12.0, 1.6, 8.0], "led_power_green")
    mb.add_cylinder([54.0, uy_front + 1.2, uz - 14.0], 7.0, 2.4, "aluminum", axis="Y", segments=18)

    # 3. Detailed Rear Panel (flush within Y <= uy_rear = +200.0):
    for fx in (-178.0, -118.0):
        mb.add_box([fx, uy_rear - 1.5, uz], [48.0, 2.0, 62.0], "hex_perf", bevel_mm=0.4)
    mb.add_box([-46.0, uy_rear - 1.8, uz + 12.0], [66.0, 2.4, 34.0], "chassis_steel", bevel_mm=0.4)
    mb.add_box([-62.0, uy_rear - 1.0, uz + 12.0], [14.0, 1.6, 12.0], "plastic_black")  # SNMP RJ45
    mb.add_box([-62.0, uy_rear - 0.8, uz + 20.0], [3.0, 1.0, 2.2], "led_nic_link")
    mb.add_box([-42.0, uy_rear - 1.0, uz + 12.0], [10.0, 1.6, 10.0], "usb3_blue")      # USB NUT
    mb.add_box([-22.0, uy_rear - 1.0, uz + 12.0], [12.0, 1.8, 12.0], "caddy_red", bevel_mm=0.3)  # Red EPO block
    mb.add_box([46.0, uy_rear - 1.8, uz], [102.0, 2.4, 66.0], "plastic_black", bevel_mm=0.4)
    for col in range(4):
        ox_c13 = 10.0 + col * 24.0
        for row_z in (uz + 15.0, uz - 15.0):
            mb.add_box([ox_c13, uy_rear - 1.0, row_z], [18.0, 1.6, 22.0], "rack_frame")
            mb.add_box([ox_c13, uy_rear - 0.5, row_z], [12.0, 1.0, 14.0], "plastic_black")
    for oz_c19 in (uz + 16.0, uz - 16.0):
        mb.add_box([126.0, uy_rear - 1.8, oz_c19], [28.0, 2.4, 22.0], "pdu_red_accent", bevel_mm=0.4)
        mb.add_box([126.0, uy_rear - 0.8, oz_c19], [20.0, 1.4, 14.0], "plastic_black")
    mb.add_box([176.0, uy_rear - 1.8, uz + 10.0], [32.0, 2.4, 24.0], "plastic_black", bevel_mm=0.4)
    for px in (-8.0, 0.0, 8.0):
        mb.add_box([176.0 + px, uy_rear - 1.0, uz + 10.0], [2.4, 2.0, 6.0], "gold")
    mb.add_cylinder([176.0, uy_rear - 1.2, uz - 18.0], 7.0, 2.4, "caddy_red", axis="Y", segments=12)  # 16A breaker

    return mb.finalize()


def _build_pdu_0u(spec: dict, mats: dict, node_name: str, inward_sign: float, accent_mat: str, meter_mat: str):
    cs = sm.get_comp_spec(spec, node_name)
    px, py, pz = cs["local_pos_mm"]   # [+-248.0, 385.0, 500.0]
    pw, pd, ph = cs["dimensions_mm"]  # [56.0, 52.0, 760.0]

    mb = sm.MeshBuilder(node_name, [px, py, pz], mats)
    # Main vertical 0U powder-coated aluminum/steel bar
    mb.add_box([px, py, pz], [pw, pd, ph], "chassis_dark", bevel_mm=1.4)
    # Full-height color-coded Feed A (Red) or Feed B (Blue) identification rail along rear edge
    mb.add_box([px, py + pd * 0.5 - 1.5, pz], [pw - 8.0, 3.0, ph - 12.0], accent_mat, bevel_mm=0.4)
    # Glowing Digital Ammeter Display mounted visibly on rear (+Y) AND inward face near top (Z = 805)
    mb.add_box([px, py + pd * 0.5 - 0.8, 805.0], [34.0, 2.0, 68.0], "plastic_black", bevel_mm=0.5, rear_mat=meter_mat)
    mb.add_box([px + inward_sign * (pw * 0.5 - 1.2), py, 805.0], [2.4, 28.0, 54.0], accent_mat)
    # 2x IEC C19 high-current outlets near bottom (Z = 155, 200)
    in_x = px + inward_sign * (pw * 0.5 - 1.6)
    for oz in (155.0, 200.0):
        mb.add_box([in_x, py, oz], [3.2, 32.0, 28.0], accent_mat, bevel_mm=0.3)
        mb.add_box([in_x + inward_sign * 0.8, py, oz], [1.6, 22.0, 18.0], "plastic_black")
    # 12x IEC C13 outlets running up the PDU bar (Z = 250 .. 745)
    for k in range(12):
        oz = 250.0 + k * 45.0
        mb.add_box([in_x, py, oz], [3.2, 28.0, 22.0], accent_mat, bevel_mm=0.2)
        mb.add_box([in_x + inward_sign * 0.8, py, oz], [1.6, 18.0, 13.0], "plastic_black")
    return mb.finalize()


def build_rack_pdu_a_0u(spec: dict, mats: dict):
    """Build Rack_PDU_A_0U (Feed A — UPS-backed, Rear Right +X, inward face -X)."""
    return _build_pdu_0u(spec, mats, "Rack_PDU_A_0U", inward_sign=-1.0, accent_mat="pdu_red_accent", meter_mat="pdu_meter_a")


def build_rack_pdu_b_0u(spec: dict, mats: dict):
    """Build Rack_PDU_B_0U (Feed B — Utility/ATS, Rear Left -X, inward face +X)."""
    return _build_pdu_0u(spec, mats, "Rack_PDU_B_0U", inward_sign=+1.0, accent_mat="pdu_blue_accent", meter_mat="pdu_meter_b")


def build_rack_cabling(spec: dict, mats: dict):
    """Build Rack_Cabling parent EMPTY containing 7 independently toggleable child cable mesh layers:
      1. Cables_Patchcords_Front  (U15 Patch Panel <-> U14 OOB Switch RJ45 + Aqua OM4 Fiber -> U18 CCR2216)
      2. Cables_Var_MikroTik      (Variant 1 direct 2x 100G QSFP28 DAC U18 CCR2216 <-> U16 CRS518)
      3. Cables_Var_NGFW          (Variant 2/3 cascade U18 -> U17 NGFW -> U16 CRS518 + U17 Mgmt -> U15)
      4. Cables_DAC_25G_100G      (ALL 6x 25GbE SFP28 DACs from pve1, pve2, pve3 -> U16 CRS518)
      5. Cables_OOB_IPMI_Rear     (Yellow CAT6A rear OOB/IPMI harness from all 9 devices -> rear U15 Patch Panel)
      6. Cables_SAS4_Multipath    (4x External Mini-SAS HD / SAS4 SFF-8644 braided violet JBOD -> pve1 & pve2)
      7. Cables_Power_2N_PE       (True 2N black PDU-A + blue PDU-B for all 8 devices + UPS C19/C20 + CEE 16A wall + PE ground)
    """
    cs = sm.get_comp_spec(spec, "Rack_Cabling")
    origin = cs["local_pos_mm"]  # parent origin in rack mm
    ox, oy, oz = origin

    root = bpy.data.objects.new("Rack_Cabling", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.03
    root.location = Vector(origin) * sm.MM
    bpy.context.scene.collection.objects.link(root)

    def _new_layer(name: str) -> sm.MeshBuilder:
        # Local mesh origin = [0,0,0] relative to root; pass world `origin` to MeshBuilder so all add_box/add_smooth_cable use rack world mm!
        return sm.MeshBuilder(name, origin, mats)

    def _finish_layer(mb_l: sm.MeshBuilder):
        obj = mb_l.finalize(parent=root)
        obj.location = Vector((0.0, 0.0, 0.0))
        return obj

    def _add_rj45_plug(mb_l: sm.MeshBuilder, pos_xyz, y_dir: float, boot_mat: str):
        """Sculpted RJ45 plug: metallic/clear nose, top locking latch tab, and tapered strain-relief boot."""
        px, py, pz = pos_xyz
        mb_l.add_box([px, py, pz], [9.4, 8.0, 7.6], "aluminum", bevel_mm=0.35)
        mb_l.add_box([px, py + y_dir * 0.6, pz + 4.4], [4.2, 6.2, 1.4], "plastic_white", bevel_mm=0.2)  # locking latch tab
        mb_l.add_box([px, py + y_dir * 6.5, pz], [8.2, 6.0, 7.2], boot_mat, bevel_mm=0.6)               # molded boot
        mb_l.add_box([px, py + y_dir * 10.2, pz], [5.8, 3.2, 5.4], boot_mat, bevel_mm=0.5)              # strain-relief step

    def _add_lc_duplex_plug(mb_l: sm.MeshBuilder, pos_xyz, y_dir: float):
        """Sculpted Aqua OM4 LC-Duplex optical connector with dual white ceramic ferrules & duplex clip."""
        px, py, pz = pos_xyz
        mb_l.add_box([px, py, pz], [10.4, 9.5, 7.6], "cable_fiber_aqua", bevel_mm=0.35)
        mb_l.add_box([px, py + y_dir * 5.8, pz], [9.0, 4.0, 6.2], "plastic_white", bevel_mm=0.3)        # duplex clip
        # Dual protruding white ceramic optical ferrules at nose
        for dx_f in (-2.6, 2.6):
            mb_l.add_cylinder([px + dx_f, py - y_dir * 4.8, pz], 0.9, 2.6, "ferrule_white", axis="Y", segments=8)

    def _add_sfp_transceiver(mb_l: sm.MeshBuilder, pos_xyz, y_dir: float, w: float, d: float, h: float, tab_mat: str):
        """Sculpted metallic SFP28/QSFP28 backshell with colored pull-tab bail & strain-relief collar."""
        px, py, pz = pos_xyz
        mb_l.add_box([px, py, pz], [w, d, h], "aluminum", bevel_mm=0.4)
        mb_l.add_box([px, py + y_dir * (d * 0.5 + 1.8), pz], [w * 0.72, 4.2, h * 0.80], "chassis_dark", bevel_mm=0.35)
        mb_l.add_box([px, py + y_dir * (d * 0.5 + 1.0), pz - h * 0.52], [w * 0.84, 5.5, 1.4], tab_mat, bevel_mm=0.25)

    # --- Layer 1: Cables_Patchcords_Front ---
    mb1 = _new_layer("Cables_Patchcords_Front")
    for i in range(8):
        x_pp = -200.0 + i * 17.4
        x_ob = -102.0 + (i // 2) * 20.5
        z_ob = 708.1 if (i % 2 == 0) else 691.1
        cmat = "cable_ipmi_yellow" if i < 6 else "cable_patch_blue"
        _add_rj45_plug(mb1, [x_pp, -382.5, 742.5], -1.0, cmat)
        _add_rj45_plug(mb1, [x_ob, -382.5, z_ob], -1.0, cmat)
        arc_y = -396.0 - (i % 3) * 3.5
        pts = [
            [x_pp, -391.5, 742.5],
            [x_pp, arc_y, 734.0],
            [(x_pp + x_ob) * 0.5, arc_y - 3.0, (734.0 + z_ob) * 0.5],
            [x_ob, arc_y, z_ob + 4.0],
            [x_ob, -391.5, z_ob],
        ]
        mb1.add_smooth_cable(pts, radius_mm=2.2, mat_key=cmat, subdivs_per_seg=4, segments=8)
    # 2x Aqua OM4 LC-Duplex Fiber Patchcords (ports 23-24 -> U18 CCR2216 WAN SFP28) with ceramic ferrules!
    for f_idx, (fx_pp, fx_ccr) in enumerate([(182.8, 158.0), (200.2, 180.0)]):
        _add_lc_duplex_plug(mb1, [fx_pp, -384.0, 742.5], -1.0)
        _add_lc_duplex_plug(mb1, [fx_ccr, -386.5, 877.6], -1.0)
        pts_f = [
            [fx_pp, -391.5, 742.5],
            [224.0 + f_idx * 6.0, -398.0, 748.0],
            [226.0 + f_idx * 6.0, -398.0, 872.0],
            [fx_ccr + 8.0, -398.0, 877.6],
            [fx_ccr, -393.0, 877.6],
        ]
        mb1.add_smooth_cable(pts_f, radius_mm=1.8, mat_key="cable_fiber_aqua", subdivs_per_seg=4, segments=8)
    _finish_layer(mb1)

    # --- Layer 2: Cables_Var_MikroTik (Variant 1 ONLY: Direct 2x 100GbE QSFP28 DAC U18 CCR2216 <-> U16 CRS518) ---
    mb2 = _new_layer("Cables_Var_MikroTik")
    for idx, qx in enumerate([-152.0, -124.0]):
        _add_sfp_transceiver(mb2, [qx, -387.0, 877.6], -1.0, 16.5, 13.0, 10.2, "cable_dac")
        _add_sfp_transceiver(mb2, [qx, -392.0, 788.7], -1.0, 16.5, 13.0, 10.2, "cable_dac")
        arc_y = -401.0 - idx * 3.0
        pts_q = [
            [qx, -395.5, 877.6],
            [qx - 4.0, arc_y, 862.0],
            [qx - 6.0, arc_y - 1.5, 833.0],
            [qx - 4.0, arc_y, 804.0],
            [qx, -399.5, 788.7],
        ]
        mb2.add_smooth_cable(pts_q, radius_mm=3.6, mat_key="cable_dac", subdivs_per_seg=5, segments=10)
    _finish_layer(mb2)

    # --- Layer 3: Cables_Var_NGFW (Variant 2/3 Cascade: U18->U17 Orange + U17->U16 Cyan + U17 Mgmt Yellow->U15) ---
    mb3 = _new_layer("Cables_Var_NGFW")
    for idx, tx in enumerate([58.0, 84.0]):
        _add_sfp_transceiver(mb3, [tx, -387.0, 877.6], -1.0, 13.0, 10.5, 8.4, "cable_dac_amber")
        _add_sfp_transceiver(mb3, [tx, -389.0, 833.0], -1.0, 13.0, 10.5, 8.4, "cable_dac_amber")
        ay = -400.0 - idx * 3.5
        mb3.add_smooth_cable(
            [[tx, -393.5, 877.6], [tx, ay, 865.0], [tx, ay, 845.0], [tx, -395.0, 833.0]],
            radius_mm=2.8, mat_key="cable_dac_amber", subdivs_per_seg=4, segments=8,
        )
    for idx, lx in enumerate([112.0, 138.0]):
        _add_sfp_transceiver(mb3, [lx, -389.0, 833.0], -1.0, 13.0, 10.5, 8.4, "cable_dac")
        _add_sfp_transceiver(mb3, [lx, -392.0, 788.7], -1.0, 13.0, 10.5, 8.4, "cable_dac")
        ay = -401.0 - idx * 3.5
        mb3.add_smooth_cable(
            [[lx, -395.0, 833.0], [lx, ay, 821.0], [lx, ay, 801.0], [lx, -398.0, 788.7]],
            radius_mm=2.8, mat_key="cable_dac", subdivs_per_seg=4, segments=8,
        )
    _add_rj45_plug(mb3, [-175.0, -385.5, 833.0], -1.0, "cable_ipmi_yellow")
    _add_rj45_plug(mb3, [-43.4, -382.5, 742.5], -1.0, "cable_ipmi_yellow")
    mb3.add_smooth_cable(
        [[-175.0, -394.5, 833.0], [-212.0, -399.0, 826.0], [-214.0, -399.0, 748.0], [-43.4, -396.0, 742.5], [-43.4, -391.5, 742.5]],
        radius_mm=2.4, mat_key="cable_ipmi_yellow", subdivs_per_seg=4, segments=8,
    )
    _finish_layer(mb3)

    # --- Layer 4: Cables_DAC_25G_100G (ALL 6x 25GbE SFP28 DACs from pve1 U11, pve2 U9, pve3 U7 -> U16 CRS518!) ---
    mb4 = _new_layer("Cables_DAC_25G_100G")
    server_dacs = [
        (558.8, -86.0, -65.0, -256.0, -264.0, 248.0, 260.0),  # pve1 (U11)
        (469.9, -44.0, -23.0, -258.0, -266.0, 250.0, 262.0),  # pve2 (U9)
        (381.0,  -2.0,  19.0, -260.0, -268.0, 252.0, 264.0),  # pve3 (U7)
    ]
    for z_aiom, dx_c, dx_a, dux_c, dux_a, ry_c, ry_a in server_dacs:
        for src_x, dst_x, dst_z, duct_x, rear_y, cmat in [
            (-190.0, dx_c, 795.5, dux_c, ry_c, "cable_dac"),
            (29.0,   dx_a, 781.5, dux_a, ry_a, "cable_dac_amber"),
        ]:
            _add_sfp_transceiver(mb4, [src_x, 226.0, z_aiom], +1.0, 13.0, 16.0, 8.4, cmat)
            _add_sfp_transceiver(mb4, [dst_x, -390.5, dst_z], -1.0, 13.0, 10.0, 8.2, cmat)
            pts = [
                [src_x, 238.0, z_aiom],
                [src_x, rear_y, z_aiom],
                [duct_x + 22.0, rear_y, z_aiom],
                [duct_x, rear_y - 12.0, z_aiom + 24.0],
                [duct_x, rear_y - 24.0, dst_z - 16.0],
                [duct_x, 60.0, dst_z],
                [duct_x, -335.0, dst_z],
                [duct_x + 12.0, -397.5, dst_z],
                [dst_x, -397.5, dst_z],
            ]
            mb4.add_smooth_cable(pts, radius_mm=2.9, mat_key=cmat, subdivs_per_seg=3, segments=8)
    for tz in (440.0, 560.0, 680.0, 760.0):
        mb4.add_box([-262.0, 242.0, tz], [18.0, 22.0, 8.0], "plastic_black", bevel_mm=0.4)
    for ty in (-240.0, -60.0, 120.0):
        mb4.add_box([-262.0, ty, 788.0], [18.0, 8.0, 28.0], "plastic_black", bevel_mm=0.4)
    _finish_layer(mb4)

    # --- Layer 5: Cables_OOB_IPMI_Rear (Yellow CAT6A rear OOB/IPMI harness with sculpted RJ45 boots -> U15 Patch Panel!) ---
    mb5 = _new_layer("Cables_OOB_IPMI_Rear")
    oob_sources = [
        ([-56.0, 218.0, 572.2], -200.0),   # pve1 IPMI
        ([-56.0, 218.0, 482.0], -182.6),   # pve2 IPMI
        ([-56.0, 218.0, 393.0], -165.2),   # pve3 IPMI
        ([-148.0, 256.0, 277.3], -147.8),  # JBOD BMC/Expander Mgmt
        ([-62.0, 200.0, 155.7], -130.4),   # UPS SNMP/NUT
        ([220.0, 370.0, 785.0], -113.0),   # PDU-A Network Mgmt
        ([-220.0, 370.0, 785.0], -95.6),   # PDU-B Network Mgmt
        ([-60.0, -14.0, 877.6], -78.2),    # CCR2216 Mgmt
        ([-60.0, -106.5, 788.7], -60.8),   # CRS518 Mgmt
    ]
    for src, pp_x in oob_sources:
        _add_rj45_plug(mb5, [src[0], src[1] + 4.5, src[2]], +1.0, "cable_ipmi_yellow")
        _add_rj45_plug(mb5, [pp_x, -236.0, 744.0], +1.0, "cable_ipmi_yellow")
        if src[1] < 0.0:
            pts = [
                [src[0], src[1] + 13.0, src[2]],
                [-234.0, src[1] + 24.0, src[2]],
                [-234.0, -210.0, 744.0],
                [pp_x, -222.0, 744.0],
                [pp_x, -227.0, 744.0],
            ]
        else:
            pts = [
                [src[0], src[1] + 13.0, src[2]],
                [src[0], min(src[1] + 26.0, 355.0), src[2]],
                [-238.0, 228.0, src[2]],
                [-238.0, 224.0, 744.0],
                [-238.0, -212.0, 744.0],
                [pp_x, -224.0, 744.0],
                [pp_x, -227.0, 744.0],
            ]
        mb5.add_smooth_cable(pts, radius_mm=2.3, mat_key="cable_ipmi_yellow", subdivs_per_seg=3, segments=7)
    _finish_layer(mb5)

    # --- Layer 6: Cables_SAS4_Multipath (4x Braided Violet SFF-8644 Mini-SAS HD + Blue Pull-Ribbons + Heat-Shrink ID Sleeves!) ---
    mb6 = _new_layer("Cables_SAS4_Multipath")
    sas_routes = [
        (-126.0, 25.0, 216.0, 574.5, 280.0),  # JBOD Exp A -> pve1 RWIO Port 1
        (-86.0,  59.0, 216.0, 574.5, 290.0),  # JBOD Exp B -> pve1 RWIO Port 2
        (-46.0,  25.0, 220.0, 485.0, 300.0),  # JBOD Exp A -> pve2 HBA Port 1
        (-6.0,   59.0, 220.0, 485.0, 308.0),  # JBOD Exp B -> pve2 HBA Port 2
    ]
    for src_x, dst_x, dst_y, dst_z, lane_y in sas_routes:
        # Metallic SFF-8644 Mini-SAS HD housings + blue release pull-ribbons + yellow/white printed ID sleeves!
        for hx, hy, hz in [(src_x, 267.0, 289.35), (dst_x, dst_y + 11.0, dst_z)]:
            mb6.add_box([hx, hy, hz], [15.0, 20.0, 9.8], "aluminum", bevel_mm=0.5)
            mb6.add_box([hx, hy + 11.5, hz], [11.0, 4.5, 8.2], "plastic_black", bevel_mm=0.4)       # strain boot
            mb6.add_box([hx, hy + 7.5, hz + 5.4], [11.5, 14.0, 1.4], "sm_blue", bevel_mm=0.2)       # blue SFF-8644 pull ribbon
        # Printed yellow heat-shrink ID label sleeves along cable midpoint
        mb6.add_cylinder([src_x, lane_y, 326.0], 5.1, 16.0, "cable_label_sleeve", axis="Z", segments=10)
        mb6.add_cylinder([dst_x, lane_y, dst_z - 26.0], 5.1, 16.0, "cable_label_sleeve", axis="Z", segments=10)
        pts_sas = [
            [src_x, 279.0, 289.35],
            [src_x, lane_y, 314.0],
            [(src_x + dst_x) * 0.5, lane_y + 4.0, (289.35 + dst_z) * 0.5],
            [dst_x, lane_y, dst_z - 16.0],
            [dst_x, dst_y + 23.0, dst_z],
        ]
        mb6.add_smooth_cable(pts_sas, radius_mm=4.2, mat_key="cable_sas_violet", subdivs_per_seg=4, segments=8)
    _finish_layer(mb6)

    # --- Layer 7: Cables_Power_2N_PE (True 2N A+B with Locking IEC Plugs, Red/Blue Collars, CEE 16A Wall & PE Ground!) ---
    mb7 = _new_layer("Cables_Power_2N_PE")
    power_devices = [
        ([145.0, -14.1, 877.7],  [-145.0, -14.1, 877.7],  745.0, 745.0, 320.0),  # U18 CCR2216
        ([145.0,  27.5, 833.0],  [-145.0,  27.5, 833.0],  700.0, 700.0, 322.0),  # U17 NGFW (PA-3410 / FG-200G)
        ([145.0, -106.5, 788.8], [-145.0, -106.5, 788.8], 655.0, 655.0, 324.0),  # U16 CRS518
        ([145.0, -140.0, 699.6], None,                    610.0, None,  326.0),  # U14 OOB Switch (single PSU -> PDU-A)
        ([140.0, 220.0, 565.1],  [196.0, 220.0, 565.1],   565.0, 565.0, 328.0),  # U11 pve1
        ([130.0, 220.0, 477.1],  [186.0, 220.0, 477.1],   475.0, 475.0, 332.0),  # U9 pve2
        ([130.0, 220.0, 388.2],  [186.0, 220.0, 388.2],   385.0, 385.0, 336.0),  # U7 pve3
        ([124.0, 256.0, 263.35], [182.0, 256.0, 263.35],  295.0, 295.0, 340.0),  # U4-U5 2U JBOD
    ]
    for p1, p2, za, zb, cross_y in power_devices:
        # Feed A (Black Locking IEC C13/C14 with Red Marker Collar -> PDU-A on +X right)
        mb7.add_box([p1[0], p1[1] + 12.0, p1[2]], [18.0, 22.0, 13.5], "plastic_black", bevel_mm=0.8)
        mb7.add_box([p1[0], p1[1] + 24.5, p1[2]], [11.5, 4.5, 10.5], "pdu_red_accent", bevel_mm=0.4)  # Feed-A red collar
        mb7.add_box([210.0, 385.0, za], [18.0, 15.0, 13.5], "plastic_black", bevel_mm=0.8)
        mb7.add_box([199.0, 385.0, za], [4.5, 11.5, 10.5], "pdu_red_accent", bevel_mm=0.4)
        if p1[1] < 100.0:
            pts_a = [
                [p1[0], p1[1] + 26.0, p1[2]],
                [202.0, max(p1[1] + 75.0, 60.0), p1[2]],
                [204.0, 340.0, (p1[2] + za) * 0.5],
                [197.0, 385.0, za],
            ]
        else:
            pts_a = [
                [p1[0], p1[1] + 26.0, p1[2]],
                [p1[0] + 18.0, 310.0, p1[2]],
                [182.0, 362.0, (p1[2] + za) * 0.5],
                [197.0, 385.0, za],
            ]
        mb7.add_smooth_cable(pts_a, radius_mm=4.0, mat_key="cable_power", subdivs_per_seg=3, segments=8)

        # Feed B (Blue Locking IEC C13/C14 with Blue Marker Collar -> PDU-B on -X left)
        if p2 is not None and zb is not None:
            mb7.add_box([p2[0], p2[1] + 12.0, p2[2]], [18.0, 22.0, 13.5], "plastic_black", bevel_mm=0.8)
            mb7.add_box([p2[0], p2[1] + 24.5, p2[2]], [11.5, 4.5, 10.5], "pdu_blue_accent", bevel_mm=0.4)
            mb7.add_box([-210.0, 385.0, zb], [18.0, 15.0, 13.5], "plastic_black", bevel_mm=0.8)
            mb7.add_box([-199.0, 385.0, zb], [4.5, 11.5, 10.5], "pdu_blue_accent", bevel_mm=0.4)
            if p2[1] < 100.0:
                pts_b = [
                    [p2[0], p2[1] + 26.0, p2[2]],
                    [-202.0, max(p2[1] + 75.0, 60.0), p2[2]],
                    [-204.0, 340.0, (p2[2] + zb) * 0.5],
                    [-197.0, 385.0, zb],
                ]
            else:
                pts_b = [
                    [p2[0], p2[1] + 26.0, p2[2]],
                    [p2[0] - 8.0, cross_y, p2[2]],
                    [0.0, cross_y + 4.0, (p2[2] + zb) * 0.5],
                    [-176.0, cross_y + 8.0, zb],
                    [-197.0, 385.0, zb],
                ]
            mb7.add_smooth_cable(pts_b, radius_mm=4.0, mat_key="cable_power_blue", subdivs_per_seg=3, segments=8)

    # Heavy Locking IEC C19/C20 UPS -> PDU-A feeder with red lock collars + yellow printed ID sleeve
    mb7.add_box([126.0, 214.0, 159.75], [24.0, 26.0, 18.0], "pdu_red_accent", bevel_mm=1.0)
    mb7.add_box([126.0, 228.5, 159.75], [15.0, 5.0, 13.5], "plastic_black", bevel_mm=0.5)
    mb7.add_box([208.0, 385.0, 155.0], [22.0, 18.0, 18.0], "pdu_red_accent", bevel_mm=1.0)
    mb7.add_cylinder([136.0, 305.0, 158.0], 7.2, 16.0, "cable_label_sleeve", axis="Y", segments=10)
    mb7.add_smooth_cable(
        [[126.0, 230.0, 159.75], [136.0, 305.0, 158.0], [182.0, 365.0, 156.0], [196.0, 385.0, 155.0]],
        radius_mm=6.2, mat_key="cable_power", subdivs_per_seg=4, segments=8,
    )
    # Wall Utility CEE 16A -> IEC C20 Mains Input Cord into Rack_UPS_2U (+176, +200, 153.75 -> rear exit +445, Z=68)
    mb7.add_box([176.0, 214.0, 153.75], [26.0, 26.0, 20.0], "plastic_black", bevel_mm=0.9)
    mb7.add_cylinder([176.0, 442.0, 68.0], 18.0, 36.0, "pdu_blue_accent", axis="Y", segments=16)
    mb7.add_cylinder([176.0, 422.0, 68.0], 12.5, 10.0, "plastic_white", axis="Y", segments=14)  # CEE collar ring
    mb7.add_smooth_cable(
        [[176.0, 228.0, 153.75], [176.0, 330.0, 128.0], [176.0, 390.0, 82.0], [176.0, 426.0, 68.0]],
        radius_mm=6.8, mat_key="cable_power", subdivs_per_seg=4, segments=8,
    )
    # Striped Green-Yellow Protective Earth (PE) Grounding Wire + Copper Ground Busbar bonded to Rack Frame, PDU-A, PDU-B & UPS!
    mb7.add_box([0.0, 420.0, 118.0], [120.0, 12.0, 14.0], "copper", bevel_mm=0.4)  # Copper rack PE ground busbar
    for gx, gy, gz in [(248.0, 412.0, 128.0), (-248.0, 412.0, 128.0), (-90.0, 204.0, 126.0)]:
        mb7.add_cylinder([gx, gy, gz], 5.5, 4.0, "copper", axis="Y", segments=10)
    mb7.add_smooth_cable(
        [[52.0, 420.0, 118.0], [150.0, 422.0, 122.0], [248.0, 414.0, 128.0]],
        radius_mm=3.0, mat_key="cable_pe_ground", subdivs_per_seg=3, segments=8,
    )
    mb7.add_smooth_cable(
        [[-52.0, 420.0, 118.0], [-150.0, 422.0, 122.0], [-248.0, 414.0, 128.0]],
        radius_mm=3.0, mat_key="cable_pe_ground", subdivs_per_seg=3, segments=8,
    )
    mb7.add_smooth_cable(
        [[-18.0, 420.0, 118.0], [-60.0, 315.0, 120.0], [-90.0, 206.0, 126.0]],
        radius_mm=3.0, mat_key="cable_pe_ground", subdivs_per_seg=3, segments=8,
    )
    _finish_layer(mb7)

    return root


def build_sm_chassis_base(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_Chassis_Base")
    W, D, H = cs["dimensions_mm"]  # 437.0, 600.0, 41.5
    origin = cs["local_pos_mm"]    # [0.0, 300.0, 20.75]
    hw = W * 0.5                   # 218.5
    wall_t = 1.6

    mb = sm.MeshBuilder("SM_Chassis_Base", origin, mats)

    # 1. Bottom SECC galvanized steel pan (Z = 0 .. 1.6) + stamped interior stiffening ribs (strictly inside Z <= 3.0)
    mb.add_box([0.0, D * 0.5, 0.8], [W, D, 1.6], "secc_galvanized", bevel_mm=0.4)
    for rx_rib in (-150.0, -58.0, 34.0, 145.0):
        mb.add_box([rx_rib, 340.0, 2.0], [8.0, 420.0, 0.9], "secc_galvanized", bevel_mm=0.25)

    # 2. Left & right outer sidewalls (X = +-218.5) + flush inner telescopic slide rail + interior rivets + EMI fingers
    for sx in (-1.0, 1.0):
        mb.add_box([sx * (hw - wall_t * 0.5), D * 0.5, H * 0.5], [wall_t, D, H], "chassis_steel", bevel_mm=0.4)
        mb.add_box([sx * (hw - 0.6), 310.0, 21.0], [1.2, 540.0, 20.0], "aluminum", bevel_mm=0.3)
        mb.add_box([sx * (hw - 0.5), 110.0, 21.0], [1.0, 24.0, 14.0], "sm_blue", bevel_mm=0.2)
        # Flush stamped chassis rivets along interior sidewall (strictly inside X in [-217, +217])
        for ry_r in range(80, 580, 60):
            mb.add_cylinder([sx * (hw - 2.0), float(ry_r), 10.0], 1.6, 0.9, "aluminum", axis="X", segments=8)
            mb.add_cylinder([sx * (hw - 2.0), float(ry_r), 32.0], 1.6, 0.9, "aluminum", axis="X", segments=8)
        # Row of beryllium-copper EMI spring fingers along upper lid-contact rim (Z = 39.8..41.0)
        for ry_e in range(56, 588, 28):
            mb.add_box([sx * (hw - 2.6), float(ry_e), 40.3], [2.0, 12.0, 1.2], "emi_copper_finger", bevel_mm=0.2)

    # 3. Front drive bay top bridge strip (Y = 0..40, Z = 39.5..41.5) & cage dividers (Y = 0..125)
    mb.add_box([0.0, 20.0, 40.5], [W - 3.2, 40.0, 2.0], "chassis_steel", bevel_mm=0.4)
    for dx in (-136.5, -57.5, 21.5, 100.5, 180.5):
        mb.add_box([dx, 62.5, 20.5], [1.4, 124.0, 38.0], "secc_galvanized")
    mb.add_box([-18.0, 62.5, 21.0], [395.0, 122.0, 1.0], "secc_galvanized")

    # 4. Internal PSU bay divider wall at X = +100.0 + front PSU silver cable duct/baffle
    mb.add_box([100.0, 424.0, 20.8], [1.8, 352.0, 39.0], "secc_galvanized")
    mb.add_box([158.0, 209.0, 21.0], [114.0, 82.0, 38.0], "chassis_steel", bevel_mm=0.8)
    mb.add_box([158.0, 439.0, 20.8], [1.6, 322.0, 39.0], "secc_galvanized")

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
            mb.add_cylinder([sx, sy, 3.9], 3.2, 4.6, "gold", axis="Z", segments=12)

    return mb.finalize(parent=parent)


def build_sm_top_cover(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_Top_Cover")
    W, D, H = cs["dimensions_mm"]  # 437.0, 560.0, 3.0
    ox, oy, oz = cs["local_pos_mm"]  # [0.0, 320.0, 41.5]
    y0 = oy - D * 0.5  # 40.0

    mb = sm.MeshBuilder("SM_Top_Cover", [ox, oy, oz], mats)

    # Main brushed steel top lid (Z = 41.5..43.0) with service schematic decal & subtle bevel
    mb.add_box([ox, oy, 42.25], [W, D, 1.5], "chassis_steel", bevel_mm=0.5, top_mat="top_cover_decal")
    # Folded side hem lips (Z = 40.0..41.5) + underside EMI contact dimples
    for sx in (-1.0, 1.0):
        mb.add_box([sx * (W * 0.5 - 1.5), oy, 40.75], [3.0, D, 1.5], "chassis_steel", bevel_mm=0.3)
        for ey in range(72, 576, 48):
            mb.add_box([sx * (W * 0.5 - 4.2), float(ey), 40.9], [2.4, 10.0, 0.9], "emi_copper_finger")
    # Front, mid, and rear underside SECC stiffening ribs (strictly inside Z = 40.0..41.5)
    mb.add_box([ox, y0 + 4.0, 40.75], [W - 6.0, 8.0, 1.5], "secc_galvanized")
    mb.add_box([ox, oy, 41.0], [W - 14.0, 6.0, 1.0], "secc_galvanized")
    mb.add_box([ox, oy + D * 0.5 - 4.0, 40.75], [W - 6.0, 8.0, 1.5], "secc_galvanized")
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
        build_rack_patch_panel_1u(spec, mats),
        build_rack_oob_switch_1u(spec, mats),
        build_rack_blanking_panels(spec, mats),
        build_rack_cluster_nodes(spec, mats),
        jd.build_rack_jbod_2u_12bay(spec, mats),
        build_rack_ups_2u(spec, mats),
        build_rack_pdu_a_0u(spec, mats),
        build_rack_pdu_b_0u(spec, mats),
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
