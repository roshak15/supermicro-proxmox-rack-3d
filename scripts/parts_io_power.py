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

        # Black high-speed OCP 3.0 NIC PCB + front gold edge fingers
        mb.add_box([sx, sy, z_bot + 1.4], [sw - 2.0, sd - 2.0, 1.8], "pcb_black")
        mb.add_box([sx, y_front + 2.5, z_bot + 1.4], [58.0, 5.0, 1.6], "gold")
        # Anodized black 25GbE NIC ASIC heatsink (finned ridges)
        mb.add_box([sx, sy - 6.0, z_bot + 5.8], [46.0, 48.0, 6.2], "chassis_dark", bevel_mm=0.3)
        for rx in range(-18, 22, 6):
            mb.add_box([sx + float(rx), sy - 6.0, z_bot + 9.4], [2.2, 46.0, 2.2], "chassis_dark")
        # Steel rear OCP 3.0 faceplate (Y = y_rear - 1.5 .. y_rear)
        mb.add_box([sx, y_rear - 1.2, sz], [sw, 2.4, sh], "chassis_steel")
        # 2x SFP28 25GbE metallic port cages + glowing cyan/green link LEDs
        for px_off in (-16.0, 6.0):
            mb.add_box([sx + px_off, y_rear - 24.0, sz], [15.0, 46.0, 9.6], "aluminum")
            mb.add_box([sx + px_off, y_rear - 0.5, sz], [12.5, 1.2, 7.6], "plastic_black")
            mb.add_box([sx + px_off - 5.0, y_rear - 0.3, sz + 4.4], [2.2, 0.8, 1.6], "led_cyan")
            mb.add_box([sx + px_off + 5.0, y_rear - 0.3, sz + 4.4], [2.2, 0.8, 1.6], "led_green")
        # Tool-less captive thumbscrew on right edge of OCP 3.0 faceplate (MNL-2579 Fig 3-23)
        mb.add_cylinder([sx + sw * 0.5 - 7.0, y_rear - 1.8, sz], 4.2, 3.6, "aluminum", axis="Y", segments=12)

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
        # Horizontal PCIe 5.0 x16 right-angle slot on riser card facing outward into cage
        mb.add_box([riser_x + card_sign * 5.0, sy - 14.0, sz + 2.0], [8.0, 92.0, 7.5], "plastic_black")

        # Galvanized steel 1U riser bracket cage (side rail + rear expansion bracket + blue pull tab)
        mb.add_box([sx, y_rear - 1.5, sz], [sw, 3.0, sh], "chassis_steel")
        mb.add_box([sx + card_sign * (sw * 0.5 - 1.5), sy, sz], [3.0, sd, sh], "chassis_steel")
        mb.add_box([sx, y_front + 2.0, z_top - 3.5], [sw - 8.0, 4.0, 7.0], "chassis_steel")
        # Supermicro blue tool-less riser pull tab on top
        mb.add_box([riser_x + card_sign * 14.0, sy - 58.0, z_top - 1.2], [22.0, 14.0, 2.4], "sm_blue")

        # Populated FHHL PCIe 5.0 x16 Expansion Card (Dual 100GbE QSFP28 / SmartNIC) mounted horizontally
        card_cx = sx + card_sign * 4.0
        mb.add_box([card_cx, sy + 2.0, sz + 2.0], [sw - 18.0, sd - 14.0, 2.0], "pcb_black")
        # Copper/aluminum low-profile PCIe 5.0 card heatsink fins
        mb.add_box([card_cx, sy - 6.0, sz - 3.0], [56.0, 68.0, 8.0], "aluminum", bevel_mm=0.3)
        for fy in range(-28, 32, 7):
            mb.add_box([card_cx, sy - 6.0 + float(fy), sz - 7.5], [54.0, 1.8, 3.2], "chassis_dark")
        # 2x Rear QSFP28 100GbE cages on rear expansion bracket (Y = y_rear)
        for q_off in (-22.0, 12.0):
            mb.add_box([card_cx + q_off, y_rear - 26.0, sz - 1.0], [19.0, 50.0, 11.5], "aluminum")
            mb.add_box([card_cx + q_off, y_rear - 0.6, sz - 1.0], [16.0, 1.4, 9.0], "plastic_black")
            mb.add_box([card_cx + q_off, y_rear - 0.4, sz + 6.5], [3.5, 1.0, 2.0], "led_green")

    return mb.finalize(parent=parent)


def build_sm_bmc_ast2600_io(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_BMC_AST2600_IO")
    W, D, H = cs["dimensions_mm"]    # [84.0, 120.0, 25.8]
    ox, oy, oz = cs["local_pos_mm"]  # [-56.0, 536.0, 21.1]
    # Envelope: X in [-98.0, -14.0], Y in [476.0, 596.0], Z in [8.2, 34.0]
    z_pcb = oz - H * 0.5             # 8.2
    y_rear = oy + D * 0.5            # 596.0
    ports = cs["rear_io_ports_x_mm"]

    mb = sm.MeshBuilder("SM_BMC_AST2600_IO", [ox, oy, oz], mats)

    # 1. ASPEED AST2600 BMC Package + Micro Anodized Heatsink (center rear tongue)
    mb.add_box([ox, 512.0, z_pcb + 1.4], [24.0, 24.0, 2.8], "silicon_ic", bevel_mm=0.2)
    mb.add_box([ox, 512.0, z_pcb + 4.8], [22.0, 22.0, 4.0], "aluminum")
    for fx in (-8.0, -4.0, 0.0, 4.0, 8.0):
        mb.add_box([ox + fx, 512.0, z_pcb + 8.0], [1.6, 21.0, 3.0], "aluminum")

    # 2. Supporting BMC ICs: Realtek RTL8211F PHY, uPD720202 USB3, BMC DDR4, eMMC & BMC SPI ROM
    mb.add_box([-56.0, 548.0, z_pcb + 1.2], [10.0, 10.0, 2.4], "silicon_ic")  # RTL8211F 1GbE PHY
    mb.add_box([-36.0, 546.0, z_pcb + 1.2], [11.0, 11.0, 2.4], "silicon_ic")  # uPD720202 USB 3.0
    mb.add_box([-80.0, 512.0, z_pcb + 1.2], [12.0, 16.0, 2.4], "silicon_ic")  # BMC DDR4 DRAM
    mb.add_box([-80.0, 484.0, z_pcb + 1.2], [12.0, 16.0, 2.4], "silicon_ic")  # BMC eMMC (hits Y=476!)
    mb.add_box([-32.0, 492.0, z_pcb + 1.1], [10.0, 10.0, 2.2], "silicon_ic")  # BMC SPI Flash

    # 3. Rear EMI I/O Shield Frame spanning exact X in [-98.0, -14.0] at Y = 594.0
    mb.add_box([ox, y_rear - 2.0, z_pcb + 11.5], [W, 1.8, 23.0], "chassis_steel")

    # 4. Rear I/O Ports in EXACT MNL-2579 p.14 Fig 1-3 & p.18 Fig 1-6 Order:
    # Front-view X (-X -> +X): UID_SW (-92) -> COM1 (-76) -> IPMI LAN + 2x USB3 (-56) -> VGA (-32)
    # (Looking from Rear +Y toward -Y, this reads left-to-right: VGA -> IPMI+USB3 -> COM1 -> UID!)

    # 4a. UID Switch + Blue UID LED (LED8) at X = -92
    x_uid = ports["UID_SW_LED8"]
    mb.add_box([x_uid, y_rear - 5.5, z_pcb + 7.0], [8.0, 10.0, 12.0], "chassis_dark")
    mb.add_cylinder([x_uid, y_rear - 0.8, z_pcb + 6.0], 2.2, 1.6, "aluminum", axis="Y", segments=10)
    mb.add_box([x_uid, y_rear - 0.5, z_pcb + 11.5], [3.6, 1.0, 3.6], "led_blue")

    # 4b. COM1 DB-9 Serial Port at X = -76
    x_com = ports["COM1_DB9"]
    mb.add_box([x_com, y_rear - 8.5, z_pcb + 7.5], [16.5, 16.0, 11.0], "chassis_steel")
    mb.add_box([x_com, y_rear - 0.6, z_pcb + 7.5], [12.5, 1.2, 7.2], "plastic_black")
    for sx in (-1.0, 1.0):
        mb.add_cylinder([x_com + sx * 9.8, y_rear - 0.8, z_pcb + 7.5], 1.8, 1.6, "aluminum", axis="Y", segments=8)

    # 4c. Stacked Dedicated IPMI LAN RJ45 (top) + Dual USB 3.0 (bottom) Tower at X = -56
    # Reaches exact Z_top = 34.0 mm (H = 25.8 mm)
    x_lan = ports["IPMI_LAN_RJ45_top_USB45_2xUSB3_bottom"]
    mb.add_box([x_lan, y_rear - 12.5, z_pcb + 12.9], [18.0, 23.0, 25.8], "chassis_steel", bevel_mm=0.3)
    # Upper RJ45 IPMI LAN cavity + green/amber link LEDs
    mb.add_box([x_lan, y_rear - 0.6, z_pcb + 19.5], [13.6, 1.2, 10.4], "plastic_black")
    mb.add_box([x_lan - 6.0, y_rear - 0.4, z_pcb + 24.2], [2.8, 0.8, 2.0], "led_green")
    mb.add_box([x_lan + 6.0, y_rear - 0.4, z_pcb + 24.2], [2.8, 0.8, 2.0], "led_amber")
    # Lower 2x Stacked USB 3.0 Type-A cavities with bright blue SuperSpeed tongues
    for uz in (z_pcb + 4.8, z_pcb + 11.2):
        mb.add_box([x_lan, y_rear - 0.7, uz], [14.0, 1.2, 5.2], "plastic_black")
        mb.add_box([x_lan, y_rear - 0.4, uz + 0.6], [12.4, 0.8, 2.0], "usb3_blue")

    # 4d. VGA DE-15 Video Port (signature blue) at X = -32
    x_vga = ports["VGA_DSUB15"]
    mb.add_box([x_vga, y_rear - 9.0, z_pcb + 7.5], [22.0, 16.0, 12.0], "chassis_steel")
    mb.add_box([x_vga, y_rear - 0.5, z_pcb + 7.5], [17.2, 1.0, 8.6], "vga_blue")
    for sx in (-1.0, 1.0):
        mb.add_cylinder([x_vga + sx * 12.0, y_rear - 0.8, z_pcb + 7.5], 1.8, 1.6, "aluminum", axis="Y", segments=8)

    return mb.finalize(parent=parent)


def build_sm_psu_redundant_2x(spec: dict, mats: dict, parent=None):
    cs = sm.get_comp_spec(spec, "SM_PSU_Redundant_2x")
    ox, oy, oz = cs["local_pos_mm"]  # [158.0, 426.0, 21.625]
    subs = cs["sub_positions_mm"]

    mb = sm.MeshBuilder("SM_PSU_Redundant_2x", [ox, oy, oz], mats)

    # 1. Two Redundant Hot-Swap 860W 80Plus Titanium Modules (PWS-861A-1R: 54.5 x 322.0 x 40.25 mm each)
    # Located on +X right side of chassis (appears on LEFT in MNL-2579 Rear View!)
    for key in ("PWS1_inner", "PWS2_outer"):
        sub = subs[key]
        sx, sy, sz = sub["pos_mm"]
        sw, sd, sh = sub["dimensions_mm"]  # [54.5, 322.0, 40.25]
        y_front = sy - sd * 0.5            # 278.0
        y_rear = sy + sd * 0.5             # 600.0

        # Brushed steel PSU module shell with crisp Titanium spec label on top
        mb.add_box([sx, sy - 2.0, sz], [sw, sd - 4.0, sh], "chassis_steel", bevel_mm=0.6, top_mat="psu_label")
        # Front gold-finger power & SMBus card-edge tongue plugging into PDB (Y = 278..284)
        mb.add_box([sx, y_front + 2.5, sz - 6.0], [32.0, 5.0, 3.2], "pcb_green")
        mb.add_box([sx, y_front + 1.0, sz - 6.0], [28.0, 2.0, 2.6], "gold")

        # Rear PSU faceplate (Y = 596..600):
        mb.add_box([sx, y_rear - 2.0, sz], [sw, 4.0, sh], "chassis_dark")
        # Perforated exhaust honeycomb grille on left half of rear PSU face
        for gx in (-17.0, -11.0, -5.0):
            for gz in (-11.0, -4.0, 3.0, 10.0):
                mb.add_box([sx + gx, y_rear - 0.5, sz + gz], [4.2, 1.5, 4.8], "plastic_black")
        # Recessed IEC C14 3-pin AC Inlet on right-center of rear PSU face
        mb.add_box([sx + 10.0, y_rear - 2.5, sz - 1.0], [22.0, 5.0, 15.5], "plastic_black")
        for pin_x, pin_z in [(6.0, -4.0), (14.0, -4.0), (10.0, 2.5)]:
            mb.add_box([sx + pin_x, y_rear - 1.5, sz + pin_z], [2.2, 3.0, 4.0], "gold")
        # Emerald green hot-swap release tab (per MNL-2579 p.50 Fig 3-21)
        mb.add_box([sx - 22.0, y_rear - 1.5, sz + 11.0], [6.5, 3.0, 14.0], "psu_green_latch", bevel_mm=0.4)
        # Solid green Power Supply OK LED (per MNL-2579 p.15)
        mb.add_box([sx - 22.0, y_rear - 0.5, sz - 12.0], [3.5, 1.2, 3.5], "led_green")
        # Compact folding metal extraction handle loop flush within Y <= 600.0
        mb.add_box([sx + 10.0, y_rear - 1.0, sz + 14.5], [24.0, 2.0, 3.2], "aluminum")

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
