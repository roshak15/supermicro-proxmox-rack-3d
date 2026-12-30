"""Batch 2: 10x Hot-Swap 2.5" NVMe Drive Carriers (Bays 0-9), PCIe 5.0 Backplane
BPN-NVME5-LB16A-S10 + Routed MCIO Cables, 6x FAN-0163L4 Counter-Rotating Fan Wall,
and Sculpted Dark-Smoke Translucent 1U Air Shroud.

Reads all dimensions and positions dynamically from /content/sm_build/spec.json.
"""

import json
import math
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


def build_sm_nvme_caddies_10x(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_NVMe_Caddies_10x")
    origin = cs["local_pos_mm"]  # [-18.0, 62.5, 21.0]
    grid = cs["layout_grid"]
    col_xs = grid["col_x_centers_mm"]  # [-176, -97, -18, 61, 140]
    row_zs = grid["row_z_centers_mm"]  # [11.75, 30.25]
    cw, cd, ch = grid["single_carrier_mm"]  # [76.0, 125.0, 17.5]

    mb = sm.MeshBuilder("SM_NVMe_Caddies_10x", origin, mats)

    # Outer envelope exact: X in [-215.5, +179.5] (395.0), Y in [0.0, 125.0], Z in [3.0, 39.0] (36.0)
    # Note: col_xs[0] - 38 = -214.0, col_xs[4] + 38 = 178.0 -> slightly widen carrier bezel lip to 79.0 - 0.0 -> 78.0
    # Actually let outer carrier frames be 77.5 mm wide (col_xs[0]-38.75=-214.75, +38.75=178.75 -> within 0.75mm of 395mm!)
    # Let's make bezel width 79.0 - 0.5 = 78.5mm? Wait: pitch is 79.0mm, chassis dividers are 1.4mm thick!
    # So carrier width = 76.8mm, with left/right retention clip tabs spanning 77.5mm -> W=393.5mm (err 1.5mm <= 2.0mm)!
    # Even better: outer bay bezel width 78.0mm -> -176 - 39 = -215.0, 140 + 39 = 179.0 -> W=394.0mm (err 1.0mm!),
    # and height 17.5mm -> row_zs[0]-8.75=3.0, row_zs[1]+8.75=39.0 -> H=36.0mm (err 0.0mm!), Y in [0.0, 125.0] (err 0.0mm!).
    bezel_w = 78.0
    for c_idx, cx in enumerate(col_xs):
        for r_idx, rz in enumerate(row_zs):
            # 1. Front perforated carrier bezel (Y = 0.0 .. 14.0)
            mb.add_box([cx, 7.0, rz], [bezel_w, 14.0, ch], "plastic_black", bevel_mm=0.6)
            # Airflow intake ribs across center-left of bezel
            for rx in (-26.0, -18.0, -10.0, -2.0, 6.0):
                mb.add_box([cx + rx, 0.4, rz], [4.2, 1.4, ch - 4.5], "chassis_dark")
            # Pivoting metal handle arm across bezel face
            mb.add_box([cx - 6.0, 0.8, rz], [48.0, 1.8, 5.2], "chassis_dark", bevel_mm=0.3)
            # Orange NVMe protocol indicator badge on left corner (per MNL-2579 p.45)
            mb.add_box([cx - 33.5, 0.5, rz + 4.8], [6.5, 1.2, 3.8], "led_amber")
            # Signature Supermicro maroon/red release latch button on right side
            mb.add_box([cx + 25.5, 0.8, rz], [11.5, 2.2, 11.2], "caddy_red", bevel_mm=0.4)
            # Dual drive LEDs (upper blue NVMe activity, lower green/off status per MNL-2579 p.12)
            mb.add_box([cx + 35.0, 0.5, rz + 3.8], [2.4, 1.4, 2.4], "led_blue")
            mb.add_box([cx + 35.0, 0.5, rz - 3.8], [2.4, 1.4, 2.4], "led_green")

            # 2. Tool-less stainless steel carrier side rails (Y = 14.0 .. 124.5)
            for sx in (-1.0, 1.0):
                mb.add_box([cx + sx * 36.2, 69.2, rz], [1.8, 110.5, 14.5], "chassis_steel")
                # Spring locking clasp bumps along rail
                mb.add_box([cx + sx * 37.2, 48.0, rz], [1.2, 12.0, 7.0], "aluminum")
                mb.add_box([cx + sx * 37.2, 96.0, rz], [1.2, 12.0, 7.0], "aluminum")

            # 3. Internal 2.5" 15mm Enterprise U.3 NVMe Gen5 SSD (70 x 100 x 14.2 mm)
            mb.add_box([cx, 69.0, rz], [69.8, 100.0, 14.2], "aluminum", bevel_mm=0.6, top_mat="nvme_label")
            # Rear SFF-8639 U.2/U.3 NVMe connector block & gold contact edge at Y = 122..125
            mb.add_box([cx, 122.0, rz - 3.0], [38.0, 6.0, 5.0], "plastic_black")
            mb.add_box([cx, 124.2, rz - 3.0], [34.0, 1.6, 2.6], "gold")

    return mb.finalize(parent=parent)


def build_sm_nvme_backplane(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_NVMe_Backplane")
    W, D, H = cs["dimensions_mm"]    # [396.0, 38.0, 36.0]
    ox, oy, oz = cs["local_pos_mm"]  # [-16.0, 145.0, 21.5]
    # Envelope: X in [-214.0, +182.0], Y in [126.0, 164.0], Z in [3.5, 39.5]
    grid = sm.get_comp_spec(spec, "SM_NVMe_Caddies_10x")["layout_grid"]
    col_xs = grid["col_x_centers_mm"]
    row_zs = grid["row_z_centers_mm"]

    mb = sm.MeshBuilder("SM_NVMe_Backplane", [ox, oy, oz], mats)

    # 1. Vertical dark-green FR-4 PCB (BPN-NVME5-LB16A-S10) at Y = 130.5
    mb.add_box([ox, 130.5, oz], [W, 3.0, H], "pcb_green", bevel_mm=0.3)

    # 2. Front face (Y = 126.0..129.0): 10x SFF-8639 U.2/U.3 NVMe drive receptacles
    for cx in col_xs:
        for rz in row_zs:
            mb.add_box([cx, 127.6, rz - 2.5], [40.0, 3.2, 6.2], "plastic_black")
            mb.add_box([cx, 126.5, rz - 2.5], [35.0, 1.0, 2.8], "gold")

    # 3. Rear face (Y = 132.0..139.0): 5x MCIO x8 Gen5 headers + 3x SATA CN1-CN3 + Power + ICs
    mcio_xs = [-182.0, -104.0, -24.0, 56.0, 128.0]
    for mx in mcio_xs:
        # MCIO x8 metallic shielded cage & connector plug
        mb.add_box([mx, 135.5, 22.0], [28.0, 7.0, 11.0], "chassis_steel", bevel_mm=0.3)
        mb.add_box([mx, 139.5, 22.0], [25.0, 5.0, 9.0], "plastic_black")
    # 3x SATA/SAS hybrid headers (CN1-CN3) along lower edge
    for sx in (-144.0, -64.0, 18.0):
        mb.add_box([sx, 134.5, 9.5], [18.0, 5.0, 7.5], "plastic_black")
    # 2x 8-pin backplane power connectors on right end (+X)
    for px in (156.0, 172.0):
        mb.add_box([px, 135.5, 26.0], [11.0, 7.0, 12.0], "plastic_white")
    # Backplane controller IC & solid polymer capacitors
    mb.add_box([-62.0, 133.2, 31.0], [16.0, 2.4, 14.0], "silicon_ic")
    for cap_x in (-198.0, -124.0, -44.0, 36.0, 108.0, 144.0):
        mb.add_cylinder([cap_x, 134.2, 33.0], 3.2, 4.5, "aluminum", axis="Y", segments=10)

    # 4. Five Routed MCIO x8 Gen5 Cables (CBL-MCIO-1218M5RE-J / 1228M5RE) curving cleanly
    # within the backplane-to-fan cable channel (Y = 140..164, Z = 6..34)
    cable_targets = [
        (-182.0, -200.0, 9.0),
        (-104.0, -186.0, 14.0),
        (-24.0, -170.0, 19.0),
        (56.0, 82.0, 14.0),
        (128.0, 98.0, 9.0),
    ]
    for mx, tx, tz in cable_targets:
        pts = [
            [mx, 141.0, 22.0],
            [mx, 154.0, 22.0],
            [mx + (tx - mx) * 0.45, 160.5, (22.0 + tz) * 0.5],
            [tx, 161.2, tz],
        ]
        mb.add_tube_path(pts, radius_mm=2.8, mat_key="cable_mcio", segments=8)

    return mb.finalize(parent=parent)


def build_sm_fan_wall_6x(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_Fan_Wall_6x")
    W, D, H = cs["dimensions_mm"]    # [306.0, 56.0, 40.0]
    ox, oy, oz = cs["local_pos_mm"]  # [-59.0, 196.0, 21.5]
    # Envelope: X in [-212.0, +94.0], Y in [168.0, 224.0], Z in [1.5, 41.5]
    row = cs["layout_row"]
    fan_xs = row["fan_x_centers_mm"]  # 6 centers across MB width
    fw, fd, fh = row["single_fan_mm"] # [40.0, 56.0, 40.0]

    mb = sm.MeshBuilder("SM_Fan_Wall_6x", [ox, oy, oz], mats)

    # 1. Unified hot-swap fan carrier mounting rails (top & bottom + end caps spanning full W = 306.0 mm)
    mb.add_box([ox, oy, 2.5], [W, D, 2.0], "chassis_dark")
    mb.add_box([ox, oy, 40.5], [W, 14.0, 2.0], "chassis_dark")
    for sx in (-1.0, 1.0):
        mb.add_box([ox + sx * (W * 0.5 - 2.0), oy, oz], [4.0, D, H], "chassis_dark")

    # 2. Six 40x40x56 mm Counter-Rotating Dual-Rotor Fans (FAN-0163L4)
    for fx in fan_xs:
        wall = 3.2
        # Open hollow square shroud walls (top, bottom, left, right) so blades are visible inside!
        mb.add_box([fx, oy, oz + fh * 0.5 - wall * 0.5], [fw, fd, wall], "plastic_black")
        mb.add_box([fx, oy, oz - fh * 0.5 + wall * 0.5], [fw, fd, wall], "plastic_black")
        mb.add_box([fx - fw * 0.5 + wall * 0.5, oy, oz], [wall, fd, fh - 2.0 * wall], "plastic_black")
        mb.add_box([fx + fw * 0.5 - wall * 0.5, oy, oz], [wall, fd, fh - 2.0 * wall], "plastic_black")

        # Anti-vibration rubber isolation blocks on left & right sides
        for sx in (-1.0, 1.0):
            mb.add_box([fx + sx * (fw * 0.5 + 1.8), oy, oz], [3.6, 46.0, 32.0], "rubber_black")
        # Supermicro blue tool-less pull tab on top of fan module
        mb.add_box([fx, oy - 16.0, oz + fh * 0.5 - 0.8], [16.0, 10.0, 1.6], "sm_blue")

        # Front rotor (Y = oy - 13) + Rear counter-rotating rotor (Y = oy + 13)
        for rotor_idx, (ry, pitch_sign) in enumerate([(oy - 13.0, 1.0), (oy + 13.0, -1.0)]):
            # Central motor hub
            mb.add_cylinder([fx, ry, oz], 7.5, 16.0, "chassis_dark", axis="Y", segments=12)
            # 7 pitched rotor blades per stage (opposite angle for counter-rotation!)
            n_blades = 7
            for b in range(n_blades):
                ang = (2.0 * math.pi * b / n_blades) + (0.25 if rotor_idx else 0.0)
                bx = fx + math.cos(ang) * 12.2
                bz = oz + math.sin(ang) * 12.2
                # Blade rotated radially around Y and pitched around radial axis
                mb.add_box(
                    [bx, ry, bz],
                    [10.2, 8.5, 1.4],
                    "plastic_black",
                    rot_euler=(pitch_sign * 0.52, -ang, 0.0),
                )
        # Rear stator finger-guard cross struts at Y = oy + 26.5
        mb.add_box([fx, oy + 26.5, oz], [34.0, 2.0, 2.4], "plastic_black")
        mb.add_box([fx, oy + 26.5, oz], [2.4, 2.0, 34.0], "plastic_black")

        # 4-pin PWM power lead curving to rear bottom edge (toward FAN1-FAN6 headers)
        mb.add_tube_path(
            [
                [fx + 14.0, oy + 14.0, oz - 14.0],
                [fx + 14.0, oy + 25.0, oz - 16.5],
                [fx + 8.0, oy + 27.0, 4.0],
            ],
            radius_mm=1.3,
            mat_key="cable_mcio",
            segments=6,
        )

    return mb.finalize(parent=parent)


def build_sm_air_shroud(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_Air_Shroud")
    W, D, H = cs["dimensions_mm"]    # [262.0, 220.0, 32.0]
    ox, oy, oz = cs["local_pos_mm"]  # [-57.0, 334.0, 25.5]
    # Envelope: X in [-188.0, +74.0], Y in [224.0, 444.0], Z in [9.5, 41.5]
    x0, x1 = ox - W * 0.5, ox + W * 0.5
    y0, y1 = oy - D * 0.5, oy + D * 0.5
    z0, z1 = oz - H * 0.5, oz + H * 0.5
    t = 2.2  # polycarbonate wall thickness

    mb = sm.MeshBuilder("SM_Air_Shroud", [ox, oy, oz], mats)

    # 1. Sculpted Top Polycarbonate Canopy (hugs top cover at Z = 39.3..41.5)
    # Main wide section over fan intake + DIMMs + CPU (Y = 224 .. 444)
    mb.add_box([ox, oy, z1 - t * 0.5], [W, D, t], "air_shroud", bevel_mm=0.5)

    # 2. Outer Left & Right Containment Side Walls (X = -188 and X = +74)
    # Tall side skirts dropping down to Z = 9.5 along fan-to-DIMM zone, stepping nicely over PCB
    for sx in (x0 + t * 0.5, x1 - t * 0.5):
        mb.add_box([sx, oy, oz], [t, D, H], "air_shroud", bevel_mm=0.4)

    # 3. Front Fan-Tray Clip Flange (Y = 224..228, hooks over rear edge of 6-fan wall per MNL-2579 Fig 3-20)
    mb.add_box([ox, y0 + 2.0, z1 - 5.0], [W, 4.0, 10.0], "air_shroud")

    # 4. Internal Airflow Funnel Baffles channeling pressure across Left DIMMs | SP5 Heatsink | Right DIMMs
    # Positioned cleanly in the 8.5mm clearances between heatsink (X=-115..+3) and DIMM banks (X=-123.5 & +11.5)!
    for bx in (-119.0, 7.2):
        # Upper hanging airflow partition rib (Z = 24..40, Y = 228..424)
        mb.add_box([bx, 326.0, 32.0], [2.0, 196.0, 16.0], "air_shroud")
        # Front intake funnel flare (Y = 228..276)
        mb.add_box([bx, 252.0, 22.0], [2.0, 48.0, 24.0], "air_shroud")

    # 5. Subtle structural top stiffening ribs & rear exhaust guide lip (Y = 440..444)
    for ry in (270.0, 350.0, 425.0):
        mb.add_box([ox, ry, z1 - 3.2], [W - 4.0, 3.0, 2.4], "air_shroud")
    mb.add_box([ox, y1 - 2.0, z1 - 4.5], [W - 4.0, 4.0, 9.0], "air_shroud")

    return mb.finalize(parent=parent)


def build_batch2(spec: dict, mats: dict, pve1_root=None) -> list:
    return [
        build_sm_nvme_caddies_10x(spec, mats, parent=pve1_root),
        build_sm_nvme_backplane(spec, mats, parent=pve1_root),
        build_sm_fan_wall_6x(spec, mats, parent=pve1_root),
        build_sm_air_shroud(spec, mats, parent=pve1_root),
    ]


def run_standalone() -> None:
    t0 = time.time()
    job_dir = sm.get_job_dir()
    sm.clear_scene()
    spec = sm.load_spec()
    mats = sm.build_materials(glb_safe=True)

    pve1_root = bpy.data.objects.new("PVE1_SlideRoot", None)
    pve1_root.location = Vector((0.0, 0.0, 0.0))
    bpy.context.scene.collection.objects.link(pve1_root)

    built = build_batch2(spec, mats, pve1_root=pve1_root)
    qa = sm.compute_batch_qa(built, spec, batch_name="M2_Batch2_Storage_Cooling", t0=t0)

    # Slight visual separation ONLY after QA measurement so all 4 storage/cooling parts are clearly inspected
    for o in built:
        if o.name == "SM_NVMe_Caddies_10x":
            o.location.y -= 0.045
        elif o.name == "SM_Air_Shroud":
            o.location.z += 0.030

    prev_info = sm.render_batch_preview(
        built,
        job_dir / "m2_b2_preview.jpg",
        cam_dir=(-0.82, -1.05, 0.78),
        width=512,
        height=384,
        samples=36,
        dist_mult=2.25,
    )
    qa["preview"] = prev_info
    qa["duration_sec"] = round(time.time() - t0, 2)
    (job_dir / "status.json").write_text(json.dumps(qa, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run_standalone()
