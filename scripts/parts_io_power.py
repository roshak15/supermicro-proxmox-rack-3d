"""Batch 4: PCIe 5.0 x16 Risers (RSC-D-6G5 / RSC-DR-6G5) & Dual OCP 3.0 AIOM NICs,
ASPEED AST2600 BMC + Rear I/O Cluster (exact MNL-2579 Rear View order), and
2x Hot-Swap Redundant 860W Titanium PSUs (PWS-861A-1R, 54.5 x 322 x 40.25 mm) + PDB.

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


def build_sm_pcie_aiom_networking(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_PCIe_AIOM_Networking")
    ox, oy, oz = cs["local_pos_mm"]  # [-58.0, 516.0, 24.75]
    subs = cs["sub_positions_mm"]

    mb = sm.MeshBuilder("SM_PCIe_AIOM_Networking", [ox, oy, oz], mats)

    # 1. Dual OCP 3.0 AIOM Network Modules (AIOM1 Slot A1 on -X, AIOM2 Slot A2 on +X)
    for key in ("AIOM1_slot_A1", "AIOM2_slot_A2"):
        sub = subs[key]
        sx, sy, sz = sub["pos_mm"]
        sw, sd, sh = sub["dimensions_mm"]  # [76.0, 115.0, 11.5]
        y_front = sy - sd * 0.5  # 480.5
        y_rear = sy + sd * 0.5   # 595.5
        z_bot = sz - sh * 0.5    # 8.5

        # Black high-speed OCP 3.0 NIC PCB + front gold edge fingers + laser-etched Broadcom OCP3 PHY & SMD MLCCs
        mb.add_box([sx, sy, z_bot + 1.4], [sw - 2.0, sd - 2.0, 1.8], "pcb_black")
        mb.add_box([sx, y_front + 2.5, z_bot + 1.4], [58.0, 5.0, 1.6], "gold")
        mb.add_box(
            [sx - 18.0, sy + 28.0, z_bot + 3.0], [14.0, 14.0, 1.6], "silicon_ic",
            bevel_mm=0.15, top_mat="ic_laser_atlas", top_uv_rect=(0.5, 0.0, 1.0, 0.5),
        )
        for mx_off in (-26.0, -14.0, -2.0, 10.0, 22.0):
            mb.add_box([sx + mx_off, y_front + 14.0, z_bot + 2.8], [2.4, 1.6, 1.0], "ceramic_mlcc")
        # Anodized black 25GbE NIC ASIC heatsink (finned ridges)
        mb.add_box([sx, sy - 6.0, z_bot + 5.8], [46.0, 48.0, 6.2], "chassis_dark", bevel_mm=0.3)
        for rx in range(-18, 22, 6):
            mb.add_box([sx + float(rx), sy - 6.0, z_bot + 9.4], [2.2, 46.0, 2.2], "chassis_dark")
        # Steel rear OCP 3.0 faceplate (Y = y_rear - 1.5 .. y_rear) + EMI gasket bezel
        mb.add_box([sx, y_rear - 1.2, sz], [sw, 2.4, sh], "chassis_steel", bevel_mm=0.4)
        for px_off in (-16.0, 6.0):
            mb.add_box([sx + px_off, y_rear - 24.0, sz], [15.0, 46.0, 9.6], "aluminum", bevel_mm=0.4)
            mb.add_box([sx + px_off, y_rear - 1.4, sz], [16.2, 1.0, 10.4], "emi_copper_finger")
            mb.add_box([sx + px_off, y_rear - 0.5, sz], [12.5, 1.2, 7.6], "plastic_black")
            mb.add_box([sx + px_off - 5.0, y_rear - 0.3, sz + 4.4], [2.2, 0.8, 1.6], "led_nic_link")
            mb.add_box([sx + px_off + 5.0, y_rear - 0.3, sz + 4.4], [2.2, 0.8, 1.6], "led_power_green")
        # Tool-less captive thumbscrew on right edge of OCP 3.0 faceplate (MNL-2579 Fig 3-23)
        mb.add_cylinder([sx + sw * 0.5 - 7.0, y_rear - 1.8, sz], 4.2, 3.6, "aluminum", axis="Y", segments=14)

    # 2. Dual PCIe 5.0 x16 FHHL Riser Assemblies: Slot 1 LWIO (RSC-D-6G5) & Slot 2 RWIO (RSC-DR-6G5)
    for key, riser_x, card_sign in (
        ("LWIO_slot_1_RSC-D-6G5", -104.0, -1.0),
        ("RWIO_slot_2_RSC-DR-6G5", -8.0, 1.0),
    ):
        sub = subs[key]
        sx, sy, sz = sub["pos_mm"]
        sw, sd, sh = sub["dimensions_mm"]  # [108/106, 160, 20], Z in [21.0, 41.0]
        y_front = sy - sd * 0.5  # 436.0
        y_rear = sy + sd * 0.5   # 596.0
        z_bot = sz - sh * 0.5    # 21.0
        z_top = sz + sh * 0.5    # 41.0

        # Vertical green riser card PCB (RSC-D-6G5 / RSC-DR-6G5) seated over motherboard WIO slot
        mb.add_box([riser_x, sy - 14.0, sz], [2.4, 108.0, sh - 2.0], "pcb_green")
        mb.add_box([riser_x, sy - 14.0, z_bot + 1.5], [2.0, 88.0, 3.0], "gold")
        mb.add_box([riser_x + card_sign * 5.0, sy - 14.0, sz + 2.0], [8.0, 92.0, 7.5], "plastic_black", bevel_mm=0.3)

        # Galvanized steel 1U riser bracket cage (side rail + rear expansion bracket + blue pull tab)
        mb.add_box([sx, y_rear - 1.5, sz], [sw, 3.0, sh], "chassis_steel", bevel_mm=0.5)
        mb.add_box([sx + card_sign * (sw * 0.5 - 1.5), sy, sz], [3.0, sd, sh], "chassis_steel", bevel_mm=0.5)
        mb.add_box([sx, y_front + 2.0, z_top - 3.5], [sw - 8.0, 4.0, 7.0], "chassis_steel", bevel_mm=0.4)
        mb.add_box([riser_x + card_sign * 14.0, sy - 58.0, z_top - 1.2], [22.0, 14.0, 2.4], "sm_blue", bevel_mm=0.4)

        # Populated FHHL PCIe 5.0 x16 Expansion Card (Dual 100GbE QSFP28 / SmartNIC) mounted horizontally
        card_cx = sx + card_sign * 4.0
        mb.add_box([card_cx, sy + 2.0, sz + 2.0], [sw - 18.0, sd - 14.0, 2.0], "pcb_black")
        mb.add_box([card_cx, sy - 6.0, sz - 3.0], [56.0, 68.0, 8.0], "aluminum", bevel_mm=0.5)
        for fy in range(-28, 32, 7):
            mb.add_box([card_cx, sy - 6.0 + float(fy), sz - 7.5], [54.0, 1.8, 3.2], "chassis_dark")
        for q_off in (-22.0, 12.0):
            mb.add_box([card_cx + q_off, y_rear - 26.0, sz - 1.0], [19.0, 50.0, 11.5], "aluminum", bevel_mm=0.4)
            mb.add_box([card_cx + q_off, y_rear - 0.6, sz - 1.0], [16.0, 1.4, 9.0], "plastic_black")
            mb.add_box([card_cx + q_off, y_rear - 0.4, sz + 6.5], [3.5, 1.0, 2.0], "led_nic_link")

    return mb.finalize(parent=parent)


def build_sm_bmc_ast2600_io(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_BMC_AST2600_IO")
    W, D, H = cs["dimensions_mm"]    # [84.0, 120.0, 25.8]
    ox, oy, oz = cs["local_pos_mm"]  # [-56.0, 536.0, 21.1]
    z_pcb = oz - H * 0.5             # 8.2
    y_rear = oy + D * 0.5            # 596.0
    ports = cs["rear_io_ports_x_mm"]

    mb = sm.MeshBuilder("SM_BMC_AST2600_IO", [ox, oy, oz], mats)

    # 1. Laser-Etched ASPEED AST2600A3-GP BMC Package (Q2 of ic_laser_atlas) + Perimeter Ceramic MLCCs & Crystal Can
    q2_ast = (0.0, 0.0, 0.5, 0.5)
    mb.add_box(
        [ox, 512.0, z_pcb + 1.6], [24.0, 24.0, 3.2], "silicon_ic",
        bevel_mm=0.3, top_mat="ic_laser_atlas", top_uv_rect=q2_ast,
    )
    # Compact brushed aluminum perimeter thermal frame around AST2600 leaving laser-etched center legible!
    for sx_r in (-11.2, 11.2):
        mb.add_box([ox + sx_r, 512.0, z_pcb + 3.8], [2.2, 23.0, 1.4], "aluminum", bevel_mm=0.2)
    # 25 MHz metallic crystal oscillator can + SMD MLCC decoupling ring
    mb.add_box([ox + 16.5, 512.0, z_pcb + 1.3], [5.0, 3.6, 2.2], "aluminum", bevel_mm=0.2)
    for dy_m in (-10.0, -5.0, 0.0, 5.0, 10.0):
        mb.add_box([ox - 15.0, 512.0 + dy_m, z_pcb + 0.65], [1.8, 2.4, 1.1], "ceramic_mlcc")
        mb.add_box([ox + 15.0, 512.0 + dy_m, z_pcb + 0.65], [1.8, 2.4, 1.1], "ceramic_mlcc")

    # 2. Supporting BMC ICs (DDR4 DRAM, SPI Flash, RTL8211F PHY, uPD720202 USB3 controller)
    mb.add_box([-56.0, 548.0, z_pcb + 1.2], [10.0, 10.0, 2.4], "silicon_ic", bevel_mm=0.15)
    mb.add_box([-36.0, 546.0, z_pcb + 1.2], [11.0, 11.0, 2.4], "silicon_ic", bevel_mm=0.15)
    mb.add_box([-80.0, 512.0, z_pcb + 1.2], [12.0, 16.0, 2.4], "silicon_ic", bevel_mm=0.15)
    mb.add_box([-80.0, 484.0, z_pcb + 1.2], [12.0, 16.0, 2.4], "silicon_ic", bevel_mm=0.15)
    mb.add_box([-32.0, 492.0, z_pcb + 1.1], [10.0, 10.0, 2.2], "silicon_ic", bevel_mm=0.15)

    # 3. Rear EMI I/O Shield Frame with Beryllium-Copper EMI Spring Fingers
    mb.add_box([ox, y_rear - 2.0, z_pcb + 11.5], [W, 1.8, 23.0], "chassis_steel", bevel_mm=0.3)
    for ex in (-88.0, -68.0, -44.0, -22.0):
        mb.add_box([ex, y_rear - 1.2, z_pcb + 22.6], [10.0, 1.2, 1.6], "emi_copper_finger")

    # 4a. UID Switch + Animated Blue UID LED (SM_LED_UID_Blue) at X = -92
    x_uid = ports["UID_SW_LED8"]
    mb.add_box([x_uid, y_rear - 5.5, z_pcb + 7.0], [8.0, 10.0, 12.0], "chassis_dark", bevel_mm=0.3)
    mb.add_cylinder([x_uid, y_rear - 0.8, z_pcb + 6.0], 2.2, 1.6, "aluminum", axis="Y", segments=12)
    mb.add_box([x_uid, y_rear - 0.5, z_pcb + 11.5], [3.6, 1.0, 3.6], "led_uid_blue")

    # 4b. COM1 DB-9 Serial Port with Gold Pin Array at X = -76
    x_com = ports["COM1_DB9"]
    mb.add_box([x_com, y_rear - 8.5, z_pcb + 7.5], [16.5, 16.0, 11.0], "chassis_steel", bevel_mm=0.3)
    mb.add_box([x_com, y_rear - 0.6, z_pcb + 7.5], [12.5, 1.2, 7.2], "plastic_black")
    for p_i in range(5):
        mb.add_cylinder([x_com - 4.4 + p_i * 2.2, y_rear - 0.3, z_pcb + 8.8], 0.4, 1.0, "gold", axis="Y", segments=6)
    for sx in (-1.0, 1.0):
        mb.add_cylinder([x_com + sx * 9.8, y_rear - 0.8, z_pcb + 7.5], 1.8, 1.6, "aluminum", axis="Y", segments=10)

    # 4c. Stacked Dedicated IPMI LAN RJ45 (top) + Dual USB 3.0 (bottom) Tower at X = -56
    x_lan = ports["IPMI_LAN_RJ45_top_USB45_2xUSB3_bottom"]
    mb.add_box([x_lan, y_rear - 12.5, z_pcb + 12.9], [18.0, 23.0, 25.8], "chassis_steel", bevel_mm=0.4)
    mb.add_box([x_lan, y_rear - 0.6, z_pcb + 19.5], [13.6, 1.2, 10.4], "plastic_black")
    mb.add_box([x_lan - 6.0, y_rear - 0.4, z_pcb + 24.2], [2.8, 0.8, 2.0], "led_nic_link")
    mb.add_box([x_lan + 6.0, y_rear - 0.4, z_pcb + 24.2], [2.8, 0.8, 2.0], "led_amber")
    for uz in (z_pcb + 4.8, z_pcb + 11.2):
        mb.add_box([x_lan, y_rear - 0.7, uz], [14.0, 1.2, 5.2], "plastic_black")
        mb.add_box([x_lan, y_rear - 0.4, uz + 0.6], [12.4, 0.8, 2.0], "usb3_blue")

    # 4d. VGA DE-15 Video Port (signature blue + 3-row contact pin matrix) at X = -32
    x_vga = ports["VGA_DSUB15"]
    mb.add_box([x_vga, y_rear - 9.0, z_pcb + 7.5], [22.0, 16.0, 12.0], "chassis_steel", bevel_mm=0.3)
    mb.add_box([x_vga, y_rear - 0.5, z_pcb + 7.5], [17.2, 1.0, 8.6], "vga_blue")
    for row_z in (z_pcb + 5.6, z_pcb + 7.5, z_pcb + 9.4):
        for p_i in range(5):
            mb.add_cylinder([x_vga - 4.8 + p_i * 2.4, y_rear - 0.1, row_z], 0.38, 0.7, "gold", axis="Y", segments=6)
    for sx in (-1.0, 1.0):
        mb.add_cylinder([x_vga + sx * 12.0, y_rear - 0.8, z_pcb + 7.5], 1.8, 1.6, "aluminum", axis="Y", segments=10)

    return mb.finalize(parent=parent)


def build_sm_psu_redundant_2x(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_PSU_Redundant_2x")
    ox, oy, oz = cs["local_pos_mm"]  # [158.0, 426.0, 21.625]
    subs = cs["sub_positions_mm"]

    mb = sm.MeshBuilder("SM_PSU_Redundant_2x", [ox, oy, oz], mats)

    # 1. Two Redundant Hot-Swap 860W Platinum/Titanium Modules (PWS-860P-1R2 / PWS-861A-1R)
    for key in ("PWS1_inner", "PWS2_outer"):
        sub = subs[key]
        sx, sy, sz = sub["pos_mm"]
        sw, sd, sh = sub["dimensions_mm"]  # [54.5, 322.0, 40.25]
        y_front = sy - sd * 0.5            # 278.0
        y_rear = sy + sd * 0.5             # 600.0

        # Brushed steel PSU module shell with crisp PWS-860P-1R2 spec label on top & beveled edges
        mb.add_box([sx, sy - 2.0, sz], [sw, sd - 4.0, sh], "chassis_steel", bevel_mm=0.8, top_mat="psu_label")
        mb.add_box([sx, y_front + 2.5, sz - 6.0], [32.0, 5.0, 3.2], "pcb_green")
        mb.add_box([sx, y_front + 1.0, sz - 6.0], [28.0, 2.0, 2.6], "gold")

        # Rear PSU faceplate (Y = 596..600) with realistic hexagonal honeycomb exhaust grille
        mb.add_box([sx, y_rear - 2.0, sz], [sw, 4.0, sh], "chassis_dark", bevel_mm=0.5)
        mb.add_box([sx - 10.5, y_rear - 0.5, sz], [17.5, 1.5, 32.0], "hex_perf", bevel_mm=0.2)
        # Recessed IEC C14 3-pin AC Inlet on right-center of rear PSU face
        mb.add_box([sx + 10.0, y_rear - 2.5, sz - 1.0], [22.0, 5.0, 15.5], "plastic_black", bevel_mm=0.4)
        for pin_x, pin_z in [(6.0, -4.0), (14.0, -4.0), (10.0, 2.5)]:
            mb.add_box([sx + pin_x, y_rear - 1.5, sz + pin_z], [2.2, 3.0, 4.0], "gold")
        # Emerald green hot-swap release tab (beveled)
        mb.add_box([sx - 22.0, y_rear - 1.5, sz + 11.0], [6.5, 3.0, 14.0], "psu_green_latch", bevel_mm=0.6)
        # Animated Solid Green Power Supply OK LED (SM_LED_PSU_OK)
        mb.add_box([sx - 22.0, y_rear - 0.5, sz - 12.0], [3.5, 1.2, 3.5], "led_psu_ok")
        # Sculpted folding metal extraction handle loop flush within Y <= 600.0
        mb.add_box([sx + 10.0, y_rear - 1.0, sz + 14.5], [24.0, 2.2, 3.4], "aluminum", bevel_mm=0.6)
        for hx in (-1.0, 1.0):
            mb.add_box([sx + 10.0 + hx * 11.0, y_rear - 2.2, sz + 10.0], [2.4, 2.0, 9.0], "aluminum", bevel_mm=0.4)

    # 2. Front Power Distribution Board (PDB) at Y = 252.0 .. 278.0
    pdb = subs["PDB_front_distributor"]
    px, py, pz = pdb["pos_mm"]        # [158.0, 265.0, 21.5]
    pw, pd, ph = pdb["dimensions_mm"] # [108.0, 26.0, 36.0]
    mb.add_box([px, py + 4.0, pz], [pw, 4.0, ph], "pcb_green")
    # 2x black card-edge power docking slots receiving PWS1 & PWS2 gold fingers
    for dx in (130.0, 186.0):
        mb.add_box([dx, py + 9.0, pz - 6.0], [36.0, 8.0, 10.0], "plastic_black")
        mb.add_box([dx, py + 11.5, pz - 6.0], [30.0, 3.0, 4.0], "gold")
    # High-current copper busbars & filter capacitors on front of PDB
    mb.add_box([px, py - 2.0, pz + 6.0], [88.0, 4.0, 8.0], "copper")
    for cx in (120.0, 140.0, 176.0, 196.0):
        mb.add_cylinder([cx, py - 6.0, pz - 6.0], 5.0, 10.0, "aluminum", axis="Y", segments=12)
    # 24-pin & 8-pin output harness stub block reaching Y = 252.0
    mb.add_box([px - 34.0, py - 9.0, pz], [24.0, 8.0, 16.0], "plastic_white")

    return mb.finalize(parent=parent)


def build_batch4(spec: dict, mats: dict, pve1_root=None) -> list:
    return [
        build_sm_pcie_aiom_networking(spec, mats, parent=pve1_root),
        build_sm_bmc_ast2600_io(spec, mats, parent=pve1_root),
        build_sm_psu_redundant_2x(spec, mats, parent=pve1_root),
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

    built = build_batch4(spec, mats, pve1_root=pve1_root)
    qa = sm.compute_batch_qa(built, spec, batch_name="M2_Batch4_IO_Power", t0=t0)

    # View from REAR 3/4 (+Y, slightly +X/+Z) so we directly verify Rear View layout against MNL-2579 Fig 1-3:
    # PSUs on LEFT of rear view, Slot2/A2, VGA -> IPMI+USB3 -> COM1 -> UID, Slot1/A1 on RIGHT!
    prev_info = sm.render_batch_preview(
        built,
        job_dir / "m2_b4_preview.jpg",
        cam_dir=(0.35, 1.35, 0.62),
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
