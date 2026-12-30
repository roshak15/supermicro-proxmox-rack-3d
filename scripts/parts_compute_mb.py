"""Batch 3: Supermicro H13SSW Motherboard (312.16 x 340.36 mm), AMD EPYC 9004/9005
Socket SP5 Processor, 1U Passive Copper-Heatpipe SP5 Heatsink, 12x DDR5 ECC RDIMMs
(DIMMA1-F1 & DIMMG1-L1), and 2x M.2 NVMe Boot SSDs (M.2-C1 & M.2-C2) + AOM-TPM-9670V.

Reads all dimensions and positions dynamically from /content/sm_build/spec.json.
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


def build_sm_motherboard_h13ssw(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_Motherboard_H13SSW")
    W, D, H = cs["dimensions_mm"]    # [312.16, 340.36, 16.0]
    ox, oy, oz = cs["local_pos_mm"]  # [-57.92, 425.82, 14.2]
    # Envelope: X in [-214.0, +98.16], Y in [255.64, 596.0], Z in [6.2, 22.2]
    x0, x1 = ox - W * 0.5, ox + W * 0.5
    y0, y1 = oy - D * 0.5, oy + D * 0.5
    z_pcb_bot = oz - H * 0.5         # 6.2
    z_pcb_top = z_pcb_bot + 2.0      # 8.2

    mb = sm.MeshBuilder("SM_Motherboard_H13SSW", [ox, oy, oz], mats)

    # 1. Exact 312.16 x 340.36 x 2.0 mm H13SSW Dark-Green FR-4 PCB with custom silkscreen texture
    mb.add_box([ox, oy, z_pcb_bot + 1.0], [W, D, 2.0], "pcb_green", top_mat="pcb_h13ssw")

    # 2. 12-Phase SP5 VRM Power Delivery (ferrite chokes + metallic polymer caps behind & ahead of SP5)
    for vy in (294.0, 408.0):
        for k in range(8):
            vx = -98.0 + k * 12.0
            mb.add_box([vx, vy, z_pcb_top + 3.2], [8.5, 8.5, 6.4], "silicon_ic", bevel_mm=0.3)
            mb.add_cylinder([vx, vy + (9.0 if vy > 350 else -9.0), z_pcb_top + 4.0], 3.2, 8.0, "aluminum", axis="Z", segments=10)

    # 3. 8x MCIO x8 PCIe 5.0 Receptacles per MNL-2579 Fig 1-6:
    # Left front: NVMe0/1, NVMe2/3, NVMe4/5, NVMe6/7 (X = -200..-178, Y = 264..304)
    for mx, my in [(-196.0, 272.0), (-180.0, 282.0), (-202.0, 294.0), (-186.0, 304.0)]:
        mb.add_box([mx, my, z_pcb_top + 3.8], [10.0, 26.0, 7.6], "chassis_steel")
        mb.add_box([mx, my, z_pcb_top + 7.2], [7.0, 22.0, 1.2], "plastic_black")
    # Right front: NVMe8/9, NVMe10/11, NVMe12/13 (SATA 0-7), NVMe14/15 (SATA 8-15)
    for mx, my in [(66.0, 272.0), (80.0, 282.0), (66.0, 306.0), (80.0, 326.0)]:
        mb.add_box([mx, my, z_pcb_top + 3.8], [10.0, 26.0, 7.6], "chassis_steel")
        mb.add_box([mx, my, z_pcb_top + 7.2], [7.0, 22.0, 1.2], "plastic_black")

    # 4. Power Connectors along front-right edge (facing PSU/PDB): JPWR3 (24-pin) & JPWR2 (8-pin)
    mb.add_box([88.5, 362.0, z_pcb_top + 5.8], [11.0, 52.0, 11.6], "plastic_white", bevel_mm=0.3)
    mb.add_box([88.5, 306.0, z_pcb_top + 5.8], [11.0, 20.0, 11.6], "plastic_white", bevel_mm=0.3)
    mb.add_box([88.5, 404.0, z_pcb_top + 3.5], [8.0, 12.0, 7.0], "plastic_black")  # PWRI2C SMBus

    # 5. 6x 4-Pin PWM Fan Headers along front edge (FAN6..FAN1 per MNL-2579 Fig 1-6)
    for fx in (-185.25, -134.75, -84.25, -33.75, 16.75, 67.25):
        mb.add_box([fx, y0 + 8.0, z_pcb_top + 4.0], [11.5, 6.0, 8.0], "plastic_black")
        mb.add_box([fx, y0 + 8.0, z_pcb_top + 6.0], [8.5, 2.0, 4.0], "gold")

    # 6. Dual PCIe 5.0 x16 WIO Riser Slots (LWIO & RWIO) + Dual AIOM Edge Sockets
    for rx in (-104.0, -8.0):
        mb.add_box([rx, 492.0, z_pcb_top + 4.8], [8.5, 92.0, 9.6], "plastic_black")
        mb.add_box([rx, 492.0, z_pcb_top + 9.2], [3.0, 86.0, 1.0], "gold")
    for ax in (-174.0, 45.0):
        mb.add_box([ax, 480.0, z_pcb_top + 3.5], [64.0, 8.0, 7.0], "plastic_black")
        mb.add_box([ax, 480.0, z_pcb_top + 6.6], [58.0, 3.0, 1.0], "gold")

    # 7. CMOS CR2032 Battery (BT1, rear-right behind right DIMMs per MNL-2579 Fig 1-6)
    mb.add_cylinder([36.0, 452.0, z_pcb_top + 2.8], 11.2, 5.6, "plastic_black", axis="Z", segments=20)
    mb.add_cylinder([36.0, 452.0, z_pcb_top + 4.2], 9.8, 3.2, "aluminum", axis="Z", segments=20)

    # 8. Vertical AOM-TPM-9670V TPM 2.0 Module plugged into JTPM1 (right edge per MNL-2579 Fig 1-6)
    mb.add_box([85.0, 434.0, z_pcb_top + 3.5], [8.0, 14.0, 7.0], "plastic_black")
    mb.add_box([85.0, 434.0, z_pcb_top + 8.5], [3.0, 18.0, 11.0], "pcb_green")
    mb.add_box([83.0, 434.0, z_pcb_top + 10.0], [1.6, 8.0, 8.0], "silicon_ic")

    # 9. SPI AMI BIOS Flash Chip, CPLD, and JF1 Front Panel Header
    mb.add_box([-152.0, 444.0, z_pcb_top + 1.8], [14.0, 14.0, 3.6], "silicon_ic")  # CPLD
    mb.add_box([-174.0, 444.0, z_pcb_top + 1.4], [8.0, 10.0, 2.8], "silicon_ic")   # 256Mb BIOS SPI
    mb.add_box([88.0, 470.0, z_pcb_top + 4.0], [7.0, 24.0, 8.0], "plastic_black")  # JF1
    # Gold screw pads on mounting holes
    for sx in (-204.0, -58.0, 88.0):
        for sy in (268.0, 426.0, 584.0):
            mb.add_cylinder([sx, sy, z_pcb_top + 0.6], 3.8, 1.2, "gold", axis="Z", segments=10)

    return mb.finalize(parent=parent)


def build_sm_cpu_epyc_sp5(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_CPU_EPYC_SP5")
    W, D, H = cs["dimensions_mm"]    # [108.0, 86.0, 10.0]
    ox, oy, oz = cs["local_pos_mm"]  # [-56.0, 351.0, 13.2]
    z0 = oz - H * 0.5                # 8.2

    mb = sm.MeshBuilder("SM_CPU_EPYC_SP5", [ox, oy, oz], mats)

    # 1. Socket SP5 LGA-6096 Retention Housing Base + Brushed Steel Force Frame Perimeter
    mb.add_box([ox, oy, z0 + 1.5], [W, D, 3.0], "plastic_black", bevel_mm=0.4)
    # Four perimeter rails of Force Frame (leaving clean recess for EPYC SP5 package)
    bar = 11.0
    mb.add_box([ox, oy - D * 0.5 + bar * 0.5, z0 + 4.2], [W, bar, 3.0], "chassis_steel", bevel_mm=0.4)
    mb.add_box([ox, oy + D * 0.5 - bar * 0.5, z0 + 4.2], [W, bar, 3.0], "chassis_steel", bevel_mm=0.4)
    mb.add_box([ox - W * 0.5 + bar * 0.5, oy, z0 + 4.2], [bar, D - 2.0 * bar, 3.0], "chassis_steel", bevel_mm=0.4)
    mb.add_box([ox + W * 0.5 - bar * 0.5, oy, z0 + 4.2], [bar, D - 2.0 * bar, 3.0], "chassis_steel", bevel_mm=0.4)
    # Orange/Blue SP5 carrier rail frame accent edge & 3 Torx T20 socket screws
    mb.add_box([ox, oy - D * 0.5 + 3.0, z0 + 6.2], [28.0, 4.0, 1.8], "sm_blue")
    for sx, sy in [(ox - 46.0, oy - 34.0), (ox + 46.0, oy - 34.0), (ox, oy + 35.0)]:
        mb.add_cylinder([sx, sy, z0 + 6.4], 3.2, 2.2, "aluminum", axis="Z", segments=12)

    # 2. AMD EPYC 9004/9005 LGA-6096 Organic Green Substrate (75.4 x 72.0 mm)
    mb.add_box([ox, oy, z0 + 4.4], [75.4, 72.0, 2.4], "pcb_green", bevel_mm=0.3)

    # 3. Large Nickel-Plated Copper IHS Heatspreader (66 x 60 mm, top flush at Z = 18.2 mm)
    mb.add_box([ox, oy, z0 + 7.2], [68.0, 62.0, 3.2], "aluminum", bevel_mm=0.6)
    mb.add_box([ox, oy, z0 + 9.2], [62.0, 56.0, 1.6], "aluminum", bevel_mm=0.4, top_mat="epyc_ihs")

    return mb.finalize(parent=parent)


def build_sm_heatsink_1u(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_Heatsink_1U")
    W, D, H = cs["dimensions_mm"]    # [118.0, 92.0, 21.8]
    ox, oy, oz = cs["local_pos_mm"]  # [-56.0, 351.0, 29.1]
    z0 = oz - H * 0.5                # 18.2
    z1 = oz + H * 0.5                # 40.0

    mb = sm.MeshBuilder("SM_Heatsink_1U", [ox, oy, oz], mats)

    # 1. Machined Pure Copper Coldplate resting directly on EPYC IHS (Z = 18.2..21.6)
    mb.add_box([ox, oy, z0 + 1.7], [78.0, 74.0, 3.4], "copper", bevel_mm=0.3)

    # 2. Steel 6-Screw Retention Flange Bracket (Torx T20 pattern per MNL-2579 p.38 Fig 3-12)
    mb.add_box([ox, oy, z0 + 3.2], [W - 4.0, 86.0, 2.0], "chassis_steel")
    screw_offsets = [
        (-52.0, -34.0), (0.0, -37.0), (52.0, -34.0),
        (-52.0, 34.0),  (0.0, 37.0),  (52.0, 34.0),
    ]
    for dx, dy in screw_offsets:
        mb.add_cylinder([ox + dx, oy + dy, z0 + 8.5], 3.4, 13.0, "chassis_steel", axis="Z", segments=10)
        mb.add_cylinder([ox + dx, oy + dy, z0 + 15.6], 4.4, 2.4, "aluminum", axis="Z", segments=12)

    # 3. Four Bent Copper Heatpipes sweeping from coldplate outward through aluminum fin wings
    for hp_idx, (dy_c, dy_w, z_top_hp) in enumerate([
        (-16.0, -24.0, z0 + 12.5),
        (-5.5, -9.0, z0 + 16.0),
        (5.5, 9.0, z0 + 16.0),
        (16.0, 24.0, z0 + 12.5),
    ]):
        pts = [
            [ox - 54.0, oy + dy_w, z_top_hp],
            [ox - 34.0, oy + dy_c, z0 + 4.8],
            [ox + 34.0, oy + dy_c, z0 + 4.8],
            [ox + 54.0, oy + dy_w, z_top_hp],
        ]
        mb.add_tube_path(pts, radius_mm=2.5, mat_key="copper", segments=10)

    # 4. 30 Densely Packed Aluminum Skived Cooling Fins running Front (-Y) -> Rear (+Y)
    # Fin thickness 0.85 mm across X in [-115.0 .. +3.0], Z = 21.4 .. 40.0
    n_fins = 30
    fin_h = z1 - (z0 + 3.2)  # 18.6 mm
    fin_zc = z0 + 3.2 + fin_h * 0.5
    x_start = ox - W * 0.5 + 0.5
    x_end = ox + W * 0.5 - 0.5
    for i in range(n_fins):
        fx = x_start + (x_end - x_start) * (i / (n_fins - 1))
        mb.add_box([fx, oy, fin_zc], [0.85, D, fin_h], "aluminum")

    # Top thin stamped retention tie-straps across fin tips (characteristic of 1U Supermicro sinks)
    for ty in (oy - 36.0, oy + 36.0):
        mb.add_box([ox, ty, z1 - 0.4], [W, 6.0, 0.8], "aluminum")

    return mb.finalize(parent=parent)


def build_sm_ddr5_dimms_12x(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_DDR5_DIMMs_12x")
    W, D, H = cs["dimensions_mm"]    # [224.0, 142.0, 31.3]
    ox, oy, oz = cs["local_pos_mm"]  # [-56.0, 351.0, 23.85]
    z0 = oz - H * 0.5                # 8.2
    banks = cs["banks"]
    all_xs = banks["left_bank_6_slots"]["x_centers_mm"] + banks["right_bank_6_slots"]["x_centers_mm"]
    dimm_y = banks["left_bank_6_slots"]["y_center_mm"]

    mb = sm.MeshBuilder("SM_DDR5_DIMMs_12x", [ox, oy, oz], mats)

    # 12x DDR5-6400 ECC RDIMM Channels (6 left DIMMA1-F1, 6 right DIMMG1-L1)
    for dx in all_xs:
        # 1. Black 288-pin DDR5 motherboard DIMM slot (4.0 x 142.0 x 6.8 mm, Z = 8.2..15.0)
        mb.add_box([dx, dimm_y, z0 + 3.4], [4.0, 136.0, 6.8], "plastic_black")
        # White snap-lock retention eject tabs at front (Y = dimm_y - 71) & rear (Y = dimm_y + 71)
        for sy in (-1.0, 1.0):
            mb.add_box([dx, dimm_y + sy * 69.0, z0 + 5.8], [4.0, 4.0, 11.6], "plastic_white")
            mb.add_box([dx, dimm_y + sy * 68.5, z0 + 13.0], [4.0, 3.0, 4.5], "plastic_white")

        # 2. Seated DDR5 ECC RDIMM Module (3.2 x 133.35 x 29.5 mm, top flush at Z = 39.5 mm)
        # Gold edge-finger strip peeking just above slot
        mb.add_box([dx, dimm_y, z0 + 7.4], [2.4, 132.0, 2.2], "gold")
        # Dark server PCB + matte black aluminum RDIMM heatspreader
        mb.add_box([dx, dimm_y, z0 + 19.6], [3.4, 133.35, 22.8], "pcb_black", bevel_mm=0.2)
        # Top silver thermal spine & central PMIC/RCD IC bump
        mb.add_box([dx, dimm_y, z0 + 30.8], [3.6, 132.0, 1.0], "aluminum")
        mb.add_box([dx, dimm_y, z0 + 20.0], [4.0, 16.0, 12.0], "chassis_dark")

    return mb.finalize(parent=parent)


def build_sm_m2_boot_ssds_2x(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_M2_Boot_SSDs_2x")
    ox, oy, oz = cs["local_pos_mm"]  # [-157.5, 432.5, 13.0]
    subs = cs["sub_positions_mm"]

    mb = sm.MeshBuilder("SM_M2_Boot_SSDs_2x", [ox, oy, oz], mats)

    for key in ("M.2-C1", "M.2-C2"):
        sub = subs[key]
        sx, sy, sz = sub["pos_mm"]
        sw, sd, sh = sub["dimensions_mm"]  # [22, 110, 4.5] and [22, 80, 4.5]
        y_front = sy - sd * 0.5
        y_rear = sy + sd * 0.5
        # M.2 M-Key motherboard connector socket at one end (Z = 10.0 .. 16.0)
        mb.add_box([sx, y_front + 3.5, 13.0], [sw, 7.0, 6.0], "plastic_black")
        mb.add_box([sx, y_front + 7.5, 12.8], [sw - 3.0, 2.5, 1.4], "gold")
        # M.2 NVMe PCB (22 x 80/110 x 1.2 mm)
        mb.add_box([sx, sy, 12.8], [sw, sd, 1.2], "pcb_black")
        # Controller IC + 2x NAND Flash packages on top of M.2 SSD
        mb.add_box([sx, y_front + 20.0, 14.3], [14.0, 14.0, 1.8], "aluminum")  # Controller heatpad
        mb.add_box([sx, sy + 2.0, 14.2], [17.0, 20.0, 1.6], "silicon_ic")      # NAND 1
        mb.add_box([sx, y_rear - 22.0, 14.2], [17.0, 20.0, 1.6], "silicon_ic") # NAND 2
        # Supermicro tool-less plastic retaining pin at opposite end (per MNL-2579 p.47)
        mb.add_cylinder([sx, y_rear - 2.5, 13.0], 3.0, 6.0, "plastic_white", axis="Z", segments=10)
        mb.add_cylinder([sx, y_rear - 2.5, 15.5], 4.2, 1.0, "sm_blue", axis="Z", segments=10)

    return mb.finalize(parent=parent)


def build_batch3(spec: dict, mats: dict, pve1_root=None) -> list:
    return [
        build_sm_motherboard_h13ssw(spec, mats, parent=pve1_root),
        build_sm_cpu_epyc_sp5(spec, mats, parent=pve1_root),
        build_sm_heatsink_1u(spec, mats, parent=pve1_root),
        build_sm_ddr5_dimms_12x(spec, mats, parent=pve1_root),
        build_sm_m2_boot_ssds_2x(spec, mats, parent=pve1_root),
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

    built = build_batch3(spec, mats, pve1_root=pve1_root)
    qa = sm.compute_batch_qa(built, spec, batch_name="M2_Batch3_Compute_MB", t0=t0)

    # Lift Heatsink slightly (+42mm) ONLY after QA so BOTH the laser-etched EPYC SP5 IHS AND the 4-heatpipe 1U Heatsink are clearly inspected!
    for o in built:
        if o.name == "SM_Heatsink_1U":
            o.location.z += 0.042

    prev_info = sm.render_batch_preview(
        built,
        job_dir / "m2_b3_preview.jpg",
        cam_dir=(-0.65, -0.95, 0.92),
        width=512,
        height=384,
        samples=36,
        dist_mult=2.20,
    )
    qa["preview"] = prev_info
    qa["duration_sec"] = round(time.time() - t0, 2)
    (job_dir / "status.json").write_text(json.dumps(qa, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run_standalone()
