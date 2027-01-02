"""High-resolution procedural PBR texture generator (PIL + numpy) for
roshak15/supermicro-proxmox-rack-3d.

Generates paired Albedo + Roughness + Metallic/RM + OpenGL Tangent-Space Normal
maps (all <= 2048 px) for photorealistic Cycles AgX & Three.js KTX2 rendering:
  1. h13ssw_pcb (2048x2048): Albedo + RM (G=Roughness, B=Metallic) + Normal
     Strictly faithful to Supermicro MNL-2579 Fig 1-6 (ref_h13ssw_layout.png).
  2. brushed_aluminum (1024x1024): Albedo + Roughness + Normal
  3. powder_coat_black (1024x1024): Albedo + Roughness + Normal
  4. hex_perforation (1024x1024): Albedo + Roughness + Normal
  5. Crisp hardware decals:
     - top_cover_decal (1024x1024) + Roughness
     - nvme_caddy_front (1024x256) + Normal
     - nvme_ssd_label (512x256)
     - psu_label (1024x512 rotated) + Roughness
     - fan_hub_sticker (512x512)
     - tor_fascia (1024x256)
     - epyc_ihs (512x512)
     - ups_lcd (512x256)
     - rack_eia_rail (256x1024) + Normal
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np


def _ensure_pil():
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
        return Image, ImageDraw, ImageFilter, ImageFont
    except ImportError:
        pass
    deps_dir = Path("/content/py_deps")
    if str(deps_dir) not in sys.path:
        sys.path.insert(0, str(deps_dir))
    for cmd in (
        [sys.executable, "-m", "pip", "install", "-q", "pillow"],
        [sys.executable, "-m", "pip", "install", "-q", "--target", str(deps_dir), "pillow"],
    ):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode == 0:
            try:
                from PIL import Image, ImageDraw, ImageFilter, ImageFont
                return Image, ImageDraw, ImageFilter, ImageFont
            except ImportError:
                pass
    return None, None, None, None


def _get_font(ImageFont, size: int, mono: bool = False):
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if mono
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        ]
    )
    for fp in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _height_to_normal_rgb(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Convert float32 heightfield (H, W) in [0, 1] to OpenGL tangent-space RGB uint8 normal map.

    Convention: +X right, +Y up (increasing UV v = decreasing image row), +Z out.
    """
    h = height.astype(np.float32)
    dh_dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dh_dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -dh_dx
    ny = dh_dy
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    out = np.empty((h.shape[0], h.shape[1], 3), dtype=np.uint8)
    out[..., 0] = np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out[..., 1] = np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out[..., 2] = np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    return out


def _tileable_fbm(h: int, w: int, seed: int, octaves: list[tuple[int, int, float]]) -> np.ndarray:
    """Fast vectorized tileable multi-octave noise via bilinear FFT/upsampling in numpy."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for gh, gw, amp in octaves:
        grid = rng.random((gh, gw), dtype=np.float32)
        # Tileable bilinear interpolation
        y_idx = np.linspace(0, gh, h, endpoint=False, dtype=np.float32)
        x_idx = np.linspace(0, gw, w, endpoint=False, dtype=np.float32)
        y0 = np.floor(y_idx).astype(np.int32) % gh
        x0 = np.floor(x_idx).astype(np.int32) % gw
        y1 = (y0 + 1) % gh
        x1 = (x0 + 1) % gw
        fy = (y_idx - np.floor(y_idx))[:, None]
        fx = (x_idx - np.floor(x_idx))[None, :]
        # Smoothstep interpolation
        fy = fy * fy * (3.0 - 2.0 * fy)
        fx = fx * fx * (3.0 - 2.0 * fx)
        v00 = grid[y0[:, None], x0[None, :]]
        v01 = grid[y0[:, None], x1[None, :]]
        v10 = grid[y1[:, None], x0[None, :]]
        v11 = grid[y1[:, None], x1[None, :]]
        val = (v00 * (1.0 - fx) + v01 * fx) * (1.0 - fy) + (v10 * (1.0 - fx) + v11 * fx) * fy
        acc += val * amp
        wsum += amp
    if wsum > 0:
        acc /= wsum
    return acc


def _draw_barcode(dr, x0: int, y0: int, x1: int, y1: int, seed: int = 7):
    rng = np.random.default_rng(seed)
    x = x0 + 4
    while x < x1 - 4:
        bw = int(rng.choice([2, 3, 4, 6]))
        if x + bw >= x1 - 2:
            break
        dr.rectangle([x, y0 + 2, x + bw - 1, y1 - 2], fill=(16, 20, 24))
        x += bw + int(rng.choice([2, 3, 5]))


# ---------------------------------------------------------------------------
# 1. Brushed Aluminum / Anodized Chassis Metal (1024x1024 Albedo + ORM + Normal)
# ---------------------------------------------------------------------------
def _gen_brushed_aluminum(tex_dir: Path, Image) -> dict[str, str]:
    W, H = 1024, 1024
    # Fine anisotropic horizontal/longitudinal brush streaks + subtle broad sheet variation
    fine_streaks = _tileable_fbm(H, W, seed=101, octaves=[
        (256, 8, 0.45),
        (512, 16, 0.35),
        (1024, 32, 0.20),
    ])
    broad = _tileable_fbm(H, W, seed=102, octaves=[
        (8, 8, 0.55),
        (24, 12, 0.30),
        (64, 32, 0.15),
    ])
    rng = np.random.default_rng(103)
    micro = rng.normal(0.0, 0.032, (H, W)).astype(np.float32)

    height = np.clip(fine_streaks * 0.65 + broad * 0.25 + micro + 0.05, 0.0, 1.0)

    # Subtle metallic silver-steel albedo (192..224 sRGB) with cool brushed tint
    val = np.clip(194.0 + (height - 0.5) * 44.0, 166.0, 236.0)
    albedo = np.stack([
        np.clip(val * 0.97, 0, 255),
        np.clip(val * 0.99, 0, 255),
        np.clip(val * 1.02, 0, 255),
    ], axis=-1).astype(np.uint8)

    # Full 3-channel ORM: R=micro-groove cavity AO, G=roughness (0.18..0.40), B=metallic (0.90..0.96)
    ao = np.clip(0.87 + fine_streaks * 0.13, 0.84, 1.0)
    rough = np.clip(0.18 + (1.0 - fine_streaks) * 0.15 + broad * 0.07, 0.18, 0.40)
    metal = np.clip(0.90 + fine_streaks * 0.06, 0.88, 0.96)
    rough_u8 = np.clip(rough * 255.0, 0, 255).astype(np.uint8)
    orm = np.stack([
        np.clip(ao * 255.0, 0, 255).astype(np.uint8),
        rough_u8,
        np.clip(metal * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)

    normal = _height_to_normal_rgb(height, strength=1.55)

    p_alb = tex_dir / "brushed_aluminum_albedo.png"
    p_rgh = tex_dir / "brushed_aluminum_roughness.png"
    p_orm = tex_dir / "brushed_aluminum_orm.png"
    p_nrm = tex_dir / "brushed_aluminum_normal.png"
    Image.fromarray(albedo, mode="RGB").save(p_alb, optimize=True)
    Image.fromarray(rough_u8, mode="L").save(p_rgh, optimize=True)
    Image.fromarray(orm, mode="RGB").save(p_orm, optimize=True)
    Image.fromarray(normal, mode="RGB").save(p_nrm, optimize=True)
    return {
        "brushed_albedo": str(p_alb),
        "brushed_roughness": str(p_rgh),
        "brushed_orm": str(p_orm),
        "brushed_normal": str(p_nrm),
    }


# ---------------------------------------------------------------------------
# 1b. SECC Galvanized Zinc-Spangle Chassis Steel (1024x1024 Albedo + ORM + Normal)
# ---------------------------------------------------------------------------
def _gen_secc_galvanized(tex_dir: Path, Image) -> dict[str, str]:
    W, H = 1024, 1024
    # Fast vectorized tileable Voronoi crystalline zinc-spangle facets (authentic Supermicro interior SECC!)
    rng = np.random.default_rng(142)
    n_cells = 140
    pts_y = rng.random(n_cells).astype(np.float32)
    pts_x = rng.random(n_cells).astype(np.float32)
    cell_tone = rng.uniform(0.32, 0.94, n_cells).astype(np.float32)
    cell_rgh = rng.uniform(0.28, 0.44, n_cells).astype(np.float32)
    cell_ang = rng.uniform(0.0, math.tau, n_cells).astype(np.float32)

    # Compute nearest-cell map on a 256x256 tileable lattice then bilinearly crisp-upsample & sharpen
    S = 256
    gy, gx = np.mgrid[0:S, 0:S].astype(np.float32) / S
    best_d1 = np.full((S, S), 1e9, dtype=np.float32)
    best_d2 = np.full((S, S), 1e9, dtype=np.float32)
    best_id = np.zeros((S, S), dtype=np.int32)
    for idx in range(n_cells):
        dx = np.abs(gx - pts_x[idx])
        dx = np.minimum(dx, 1.0 - dx)
        dy = np.abs(gy - pts_y[idx])
        dy = np.minimum(dy, 1.0 - dy)
        d = dx * dx + dy * dy
        m1 = d < best_d1
        m2 = (~m1) & (d < best_d2)
        best_d2 = np.where(m1, best_d1, np.where(m2, d, best_d2))
        best_d1 = np.where(m1, d, best_d1)
        best_id = np.where(m1, idx, best_id)

    # Upsample nearest cell IDs and smooth border crevice cleanly to 1024x1024
    id_hi = np.repeat(np.repeat(best_id, 4, axis=0), 4, axis=1)
    edge_dist = np.sqrt(np.maximum(best_d2, 0.0)) - np.sqrt(np.maximum(best_d1, 0.0))
    edge_hi = np.asarray(Image.fromarray(np.clip(edge_dist * 28.0, 0.0, 1.0) * 255.0).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0

    # Directional cold-rolling streaks + subtle stamping oil smudges
    roll_streaks = _tileable_fbm(H, W, seed=143, octaves=[(192, 12, 0.55), (384, 24, 0.45)])
    oil_smudge = _tileable_fbm(H, W, seed=144, octaves=[(6, 6, 0.65), (16, 16, 0.35)])

    spangle_v = cell_tone[id_hi]
    spangle_r = cell_rgh[id_hi]
    # Anisotropic directional facet tilt per crystal grain
    fy, fx = np.mgrid[0:H, 0:W].astype(np.float32) / H
    ang_hi = cell_ang[id_hi]
    grain_sheen = 0.5 + 0.5 * np.sin((fx * np.cos(ang_hi) + fy * np.sin(ang_hi)) * 18.0)

    # Cool galvanized zinc-steel albedo (156..218 sRGB)
    base_v = 170.0 + (spangle_v - 0.5) * 34.0 + (roll_streaks - 0.5) * 18.0 + (grain_sheen - 0.5) * 10.0
    base_v *= (0.93 + 0.07 * np.clip(edge_hi, 0.0, 1.0))
    albedo = np.stack([
        np.clip(base_v * 0.96, 128, 232),
        np.clip(base_v * 0.99, 132, 236),
        np.clip(base_v * 1.03, 138, 244),
    ], axis=-1).astype(np.uint8)

    # ORM: R=spangle boundary cavity AO, G=roughness (0.28..0.46), B=zinc-steel metallic (0.84..0.93)
    ao = np.clip(0.84 + 0.16 * np.clip(edge_hi, 0.0, 1.0), 0.80, 1.0)
    rough = np.clip(spangle_r * 0.65 + (0.28 + oil_smudge * 0.18) * 0.35, 0.28, 0.46)
    metal = np.clip(0.85 + spangle_v * 0.08 - oil_smudge * 0.04, 0.80, 0.94)
    orm = np.stack([
        np.clip(ao * 255.0, 0, 255).astype(np.uint8),
        np.clip(rough * 255.0, 0, 255).astype(np.uint8),
        np.clip(metal * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)

    height = np.clip(spangle_v * 0.35 + roll_streaks * 0.45 + edge_hi * 0.20, 0.0, 1.0)
    normal = _height_to_normal_rgb(height, strength=1.6)

    p_alb = tex_dir / "secc_galvanized_albedo.png"
    p_orm = tex_dir / "secc_galvanized_orm.png"
    p_nrm = tex_dir / "secc_galvanized_normal.png"
    Image.fromarray(albedo, mode="RGB").save(p_alb, optimize=True)
    Image.fromarray(orm, mode="RGB").save(p_orm, optimize=True)
    Image.fromarray(normal, mode="RGB").save(p_nrm, optimize=True)
    return {
        "secc_albedo": str(p_alb),
        "secc_orm": str(p_orm),
        "secc_normal": str(p_nrm),
    }


# ---------------------------------------------------------------------------
# 2. Micro Orange-Peel Powder-Coated Black Steel (1024x1024 Albedo + ORM + Normal)
# ---------------------------------------------------------------------------
def _gen_powder_coat_black(tex_dir: Path, Image) -> dict[str, str]:
    W, H = 1024, 1024
    # Fine electrostatic orange-peel powder-coat stipple (Rittal / Supermicro rack finish)
    pebble = _tileable_fbm(H, W, seed=201, octaves=[
        (96, 96, 0.28),
        (192, 192, 0.36),
        (384, 384, 0.24),
        (512, 512, 0.12),
    ])
    broad = _tileable_fbm(H, W, seed=202, octaves=[
        (8, 8, 0.6),
        (24, 24, 0.4),
    ])
    height = np.clip(pebble * 0.82 + broad * 0.18, 0.0, 1.0)

    # Charcoal datacenter black-slate (preserves form & specular highlights under AgX)
    base = 24.0 + (height - 0.5) * 15.0 + (broad - 0.5) * 6.0
    albedo = np.stack([
        np.clip(base * 0.94, 12, 56),
        np.clip(base * 1.00, 14, 60),
        np.clip(base * 1.12, 16, 68),
    ], axis=-1).astype(np.uint8)

    # ORM: R=orange-peel valley cavity AO, G=roughness (0.46..0.66), B=metallic sheen (0.28..0.38)
    ao = np.clip(0.80 + pebble * 0.20, 0.78, 1.0)
    rough = np.clip(0.46 + (1.0 - pebble) * 0.14 + broad * 0.06, 0.46, 0.66)
    metal = np.clip(0.28 + pebble * 0.10, 0.26, 0.40)
    rough_u8 = np.clip(rough * 255.0, 0, 255).astype(np.uint8)
    orm = np.stack([
        np.clip(ao * 255.0, 0, 255).astype(np.uint8),
        rough_u8,
        np.clip(metal * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)

    normal = _height_to_normal_rgb(height, strength=3.1)

    p_alb = tex_dir / "powder_coat_black_albedo.png"
    p_rgh = tex_dir / "powder_coat_black_roughness.png"
    p_orm = tex_dir / "powder_coat_black_orm.png"
    p_nrm = tex_dir / "powder_coat_black_normal.png"
    Image.fromarray(albedo, mode="RGB").save(p_alb, optimize=True)
    Image.fromarray(rough_u8, mode="L").save(p_rgh, optimize=True)
    Image.fromarray(orm, mode="RGB").save(p_orm, optimize=True)
    Image.fromarray(normal, mode="RGB").save(p_nrm, optimize=True)
    return {
        "powder_albedo": str(p_alb),
        "powder_roughness": str(p_rgh),
        "powder_orm": str(p_orm),
        "powder_normal": str(p_nrm),
    }


# ---------------------------------------------------------------------------
# 3. Hexagonal Honeycomb Perforation Mesh (1024x1024)
# ---------------------------------------------------------------------------
def _gen_hex_perforation(tex_dir: Path, Image) -> dict[str, str]:
    W, H = 1024, 1024
    # Exact tileable hexagonal grid: nx=16, ny=18 for bold server-grade honeycomb perforations
    nx, ny = 16.0, 18.0
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u = x / W * nx
    v = y / H * ny

    # Two offset rectangular lattices form a perfect hexagonal lattice
    def _hex_dist(uu, vv):
        du = np.abs(uu - np.round(uu))
        dv = np.abs(vv - np.round(vv)) * (2.0 / math.sqrt(3.0)) * (nx / ny)
        return np.maximum(du, 0.5 * du + 0.8660254 * dv)

    d1 = _hex_dist(u, v)
    d2 = _hex_dist(u - 0.5, v - 0.5)
    d = np.minimum(d1, d2)

    hole_r = 0.365
    bevel_w = 0.055
    t = np.clip((d - hole_r) / bevel_w, 0.0, 1.0)
    web_mask = t * t * (3.0 - 2.0 * t)

    pebble = _tileable_fbm(H, W, seed=301, octaves=[(128, 128, 0.6), (256, 256, 0.4)])
    height = np.clip(web_mask * (0.88 + 0.12 * pebble), 0.0, 1.0)

    # Deep dark interior cavity (3,4,6) vs brushed dark gunmetal hex struts (58,66,78)
    c_in = np.array([3.0, 4.0, 6.0], dtype=np.float32)
    c_web = np.array([58.0, 66.0, 78.0], dtype=np.float32)
    albedo = c_in[None, None, :] * (1.0 - web_mask[..., None]) + (c_web[None, None, :] + (pebble[..., None] - 0.5) * 16.0) * web_mask[..., None]
    albedo = np.clip(albedo, 0, 255).astype(np.uint8)

    # Cavity very matte (0.92), steel web semi-matte (0.42..0.52)
    rough = np.clip(0.92 * (1.0 - web_mask) + (0.42 + 0.10 * (1.0 - pebble)) * web_mask, 0.30, 0.96)
    rough_u8 = np.clip(rough * 255.0, 0, 255).astype(np.uint8)

    # RM texture so metal web has Metallic=0.58 and dark cavities have Metallic=0.0!
    metallic = np.clip(0.62 * web_mask, 0.0, 1.0)
    rm = np.zeros((H, W, 3), dtype=np.uint8)
    rm[..., 0] = np.clip((0.25 + 0.75 * web_mask) * 255.0, 0, 255).astype(np.uint8)  # AO
    rm[..., 1] = rough_u8  # Roughness (G)
    rm[..., 2] = np.clip(metallic * 255.0, 0, 255).astype(np.uint8)  # Metallic (B)

    normal = _height_to_normal_rgb(height, strength=4.2)

    p_alb = tex_dir / "hex_perf_albedo.png"
    p_rm = tex_dir / "hex_perf_rm.png"
    p_nrm = tex_dir / "hex_perf_normal.png"
    Image.fromarray(albedo, mode="RGB").save(p_alb, optimize=True)
    Image.fromarray(rm, mode="RGB").save(p_rm, optimize=True)
    Image.fromarray(normal, mode="RGB").save(p_nrm, optimize=True)
    return {
        "hex_albedo": str(p_alb),
        "hex_rm": str(p_rm),
        "hex_normal": str(p_nrm),
    }


# ---------------------------------------------------------------------------
# 4. Supermicro H13SSW Motherboard PCB (2048x2048) — Albedo + RM + Normal
#    Strictly per docs/references/ref_h13ssw_layout.png
#    UV: u=0..1 -> -X..+X; v=0..1 -> front(-Y)..rear(+Y)
#    PIL: x=0..2047 -> -X..+X; y=0 -> rear(+Y), y=2047 -> front(-Y)
# ---------------------------------------------------------------------------
def _gen_h13ssw_pcb(tex_dir: Path, Image, ImageDraw, ImageFilter, ImageFont) -> dict[str, str]:
    W, H = 2048, 2048

    # Base FR-4 emerald/dark-green fiberglass weave
    weave_x = np.sin(np.linspace(0, 256 * math.pi, W, dtype=np.float32))[None, :]
    weave_y = np.sin(np.linspace(0, 256 * math.pi, H, dtype=np.float32))[:, None]
    weave = (weave_x * weave_y) * 0.5 + 0.5
    broad = _tileable_fbm(H, W, seed=401, octaves=[(12, 12, 0.6), (32, 32, 0.4)])

    # Rich deep Supermicro emerald solder mask
    base_rgb = np.zeros((H, W, 3), dtype=np.uint8)
    base_rgb[..., 0] = np.clip(9.0 + weave * 3.5 + broad * 4.0, 4, 24).astype(np.uint8)
    base_rgb[..., 1] = np.clip(54.0 + weave * 7.0 + broad * 10.0, 40, 82).astype(np.uint8)
    base_rgb[..., 2] = np.clip(31.0 + weave * 4.5 + broad * 6.0, 20, 50).astype(np.uint8)

    img_alb = Image.fromarray(base_rgb, mode="RGB")
    img_hgt = Image.new("L", (W, H), 96)      # Base solder mask height
    img_rgh = Image.new("L", (W, H), 98)      # ~0.38 solder mask roughness
    img_met = Image.new("L", (W, H), 18)      # ~0.07 dielectric solder mask

    da = ImageDraw.Draw(img_alb)
    dh = ImageDraw.Draw(img_hgt)
    drg = ImageDraw.Draw(img_rgh)
    dmt = ImageDraw.Draw(img_met)

    # Copper ground pour zones (slightly brighter emerald, raised height, slightly glossier)
    pour_col = (14, 72, 41)
    for box in [
        [70, 740, 280, 1940],
        [1760, 740, 1980, 1940],
        [560, 160, 1490, 820],
        [640, 1660, 1420, 1960],
    ]:
        da.rectangle(box, fill=pour_col)
        dh.rectangle(box, fill=106)
        drg.rectangle(box, fill=86)

    # Realistic copper bus routing traces (differential pairs + serpentine DDR5 traces)
    trace_alb = (22, 102, 56)
    trace_h = 152
    trace_r = 72
    trace_m = 48

    def draw_trace(pts, width=3):
        da.line(pts, fill=trace_alb, width=width)
        dh.line(pts, fill=trace_h, width=width)
        drg.line(pts, fill=trace_r, width=width)
        dmt.line(pts, fill=trace_m, width=width)

    # DDR5 12-channel horizontal routing fanout SP5 <-> DIMMA1..F1 & DIMMG1..L1
    for i in range(44):
        yt = 1040 + i * 16
        # Left bank fanout with subtle 45-deg jog
        draw_trace([(330, yt), (460, yt), (490, yt + (8 if i % 2 else -8)), (700, yt + (8 if i % 2 else -8))], width=3)
        # Right bank fanout
        draw_trace([(1348, yt + (8 if i % 2 else -8)), (1558, yt + (8 if i % 2 else -8)), (1588, yt), (1718, yt)], width=3)

    # PCIe 5.0 differential pair lanes: SP5 -> LWIO, RWIO, AIOM1, AIOM2 (rear +Y = top)
    for k in range(28):
        xt = 720 + k * 22
        draw_trace([(xt, 1040), (xt, 820), (xt + (-40 if k < 14 else 40), 760), (xt + (-40 if k < 14 else 40), 260)], width=3)
    # AIOM1 & AIOM2 fanout
    for k in range(14):
        draw_trace([(680 + k * 14, 1050), (340 + k * 18, 720), (140 + k * 24, 620), (140 + k * 24, 340)], width=3)
        draw_trace([(1220 + k * 14, 1050), (1560 + k * 18, 720), (1680 + k * 20, 620), (1680 + k * 20, 340)], width=3)
    # MCIO Gen5 NVMe routing bundles SP5 -> front left/right MCIO headers
    for k in range(16):
        draw_trace([(700 + k * 18, 1650), (600 + k * 12, 1790), (140 + k * 16, 1790), (140 + k * 16, 1920)], width=3)
        draw_trace([(1080 + k * 18, 1650), (1200 + k * 12, 1790), (1620 + k * 18, 1790), (1620 + k * 18, 1920)], width=3)

    # Gold ENIG vias & stitching grid along high-speed buses
    gold_alb = (212, 172, 68)
    gold_hi = (242, 212, 118)
    rng = np.random.default_rng(404)
    via_coords = []
    for vy in range(200, 1950, 48):
        for vx in (310, 665, 1385, 1735):
            via_coords.append((vx + int(rng.integers(-6, 7)), vy))
    for vx in range(380, 1680, 42):
        for vy in (960, 1710, 1860):
            via_coords.append((vx, vy + int(rng.integers(-6, 7))))
    for vx, vy in via_coords:
        da.ellipse([vx - 5, vy - 5, vx + 5, vy + 5], fill=gold_alb)
        da.ellipse([vx - 2, vy - 2, vx + 2, vy + 2], fill=(10, 14, 16))
        dh.ellipse([vx - 5, vy - 5, vx + 5, vy + 5], fill=178)
        drg.ellipse([vx - 5, vy - 5, vx + 5, vy + 5], fill=54)
        dmt.ellipse([vx - 5, vy - 5, vx + 5, vy + 5], fill=242)

    # SMD decoupling capacitor / resistor micro-pad arrays around VRM, DIMMs & BMC
    for rx in range(740, 1310, 26):
        for ry in (1002, 1686):
            da.rectangle([rx, ry, rx + 10, ry + 18], fill=(175, 152, 92))
            da.rectangle([rx + 2, ry + 4, rx + 8, ry + 14], fill=(42, 34, 28))
            dh.rectangle([rx, ry, rx + 10, ry + 18], fill=185)
            dmt.rectangle([rx, ry, rx + 10, ry + 18], fill=210)
            drg.rectangle([rx, ry, rx + 10, ry + 18], fill=68)

    # 9 Grounded ENIG Mounting Holes with 8-pad starburst vias
    for mx, my in [
        (68, 72), (1024, 72), (1980, 72),
        (68, 1024), (1980, 1024),
        (68, 1974), (1024, 1974), (1980, 1974),
        (560, 895), (1490, 895),
    ]:
        da.ellipse([mx - 26, my - 26, mx + 26, my + 26], fill=gold_alb, outline=gold_hi, width=3)
        da.ellipse([mx - 12, my - 12, mx + 12, my + 12], fill=(10, 13, 16))
        dh.ellipse([mx - 26, my - 26, mx + 26, my + 26], fill=188)
        dh.ellipse([mx - 12, my - 12, mx + 12, my + 12], fill=40)
        dmt.ellipse([mx - 26, my - 26, mx + 26, my + 26], fill=246)
        dmt.ellipse([mx - 12, my - 12, mx + 12, my + 12], fill=0)
        drg.ellipse([mx - 26, my - 26, mx + 26, my + 26], fill=52)

    # Crisp White Silkscreen (strictly matching ref_h13ssw_layout.png!)
    silk = (238, 244, 240)
    f_xl = _get_font(ImageFont, 48)
    f_lg = _get_font(ImageFont, 34)
    f_md = _get_font(ImageFont, 26)
    f_sm = _get_font(ImageFont, 21, mono=True)
    f_xs = _get_font(ImageFont, 17, mono=True)

    def silk_box(box, w=3):
        da.rectangle(box, outline=silk, width=w)
        dh.rectangle(box, outline=138, width=w)
        drg.rectangle(box, outline=120, width=w)

    def silk_text(xy, txt, font=f_sm, fill=silk):
        da.text(xy, txt, fill=fill, font=font)
        dh.text(xy, txt, fill=136, font=font)

    # Socket SP5 central frame & pin-1 indicator
    silk_box([682, 1085, 1366, 1630], w=5)
    silk_box([716, 1118, 1332, 1596], w=2)
    da.polygon([(706, 1612), (706, 1564), (754, 1612)], fill=silk)
    silk_text((826, 1044), "AMD SOCKET SP5 (LGA-6096)", font=f_md)

    # 12x DDR5 DIMM banks (6 left DIMMA1-F1, 6 right DIMMG1-L1)
    silk_box([302, 1008, 636, 1796], w=4)
    silk_text((314, 972), "DIMMA1  B1  C1  D1  E1  F1", font=f_xs)
    for i in range(6):
        dx = 324 + i * 54
        silk_box([dx, 1024, dx + 34, 1780], w=2)
    silk_box([1412, 1008, 1746, 1796], w=4)
    silk_text((1422, 972), "DIMMG1  H1  I1  J1  K1  L1", font=f_xs)
    for i in range(6):
        dx = 1434 + i * 54
        silk_box([dx, 1024, dx + 34, 1780], w=2)

    # Rear I/O tongue (top = rear +Y): UID SW, LED8, COM1, USB4/5, IPMI LAN, VGA, LED7, AST2600
    silk_box([676, 44, 1372, 650], w=3)
    silk_text((692, 64), "UID SW  LED8   COM1    USB4/5   IPMI LAN    VGA   LED7", font=f_xs)
    silk_box([880, 290, 1170, 565], w=4)
    silk_text((918, 574), "ASPEED AST2600", font=f_sm)
    silk_text((1205, 224), "JSEN1", font=f_xs)
    silk_text((1205, 290), "JIPMB1", font=f_xs)

    # LWIO & RWIO vertical PCIe 5.0 x16 slots
    silk_box([580, 148, 725, 845], w=4)
    silk_text((602, 856), "LWIO", font=f_md)
    silk_box([1322, 148, 1468, 845], w=4)
    silk_text((1342, 856), "RWIO", font=f_md)

    # AIOM1 (A1) & AIOM2 (A2) rear OCP 3.0 zones
    silk_box([70, 68, 505, 620], w=4)
    silk_text((145, 632), "AIOM1 (SLOT A1)", font=f_md)
    silk_box([1540, 68, 1978, 620], w=4)
    silk_text((1615, 632), "AIOM2 (SLOT A2)", font=f_md)

    # M.2-C2 (rear-left of tongue) & M.2-C1 (left side)
    silk_box([462, 168, 562, 668], w=3)
    silk_text((456, 678), "M.2-C2", font=f_sm)
    silk_box([68, 1080, 212, 1690], w=3)
    silk_text((76, 1046), "M.2-C1", font=f_sm)

    # CR2032 Battery BT1 & JBT1 (behind right DIMMs)
    da.ellipse([1495, 760, 1655, 920], outline=silk, width=3)
    silk_text((1550, 728), "BT1", font=f_sm)
    silk_text((1490, 926), "JBT1", font=f_xs)

    # Right-edge headers strictly per ref_h13ssw_layout.png
    silk_text((1862, 704), "JF1", font=f_sm)
    silk_text((1826, 822), "USB0/1", font=f_sm)
    silk_text((1826, 1068), "JTPM1", font=f_sm)
    silk_text((1804, 1236), "PWRI2C", font=f_sm)
    silk_text((1788, 1384), "NVMe12/13", font=f_xs)
    silk_text((1804, 1410), "SATA 0~7", font=f_xs)
    silk_text((1824, 1476), "JPWR3", font=f_sm)
    silk_text((1788, 1554), "NVMe14/15", font=f_xs)
    silk_text((1804, 1580), "SATA 8~15", font=f_xs)
    silk_text((1824, 1666), "JPWR2", font=f_sm)
    silk_text((1816, 1796), "NVMe8/9", font=f_xs)
    silk_text((1800, 1848), "NVMe10/11", font=f_xs)

    # Left-edge silkscreen: JNCSI, Supermicro branding + MAC/IPMI/BAR CODE stickers + NVMe0-7
    silk_text((62, 704), "JNCSI", font=f_sm)
    # White thermal barcode stickers (MAC CODE / IPMI CODE / BAR CODE)
    for sy, lbl, bseed in [
        (1140, "MAC CODE", 11),
        (1208, "IPMI CODE", 12),
        (1276, "BAR CODE", 13),
    ]:
        da.rectangle([220, sy, 294, sy + 54], fill=(238, 240, 242), outline=(180, 186, 192), width=2)
        _draw_barcode(da, 222, sy + 18, 292, sy + 50, seed=bseed)
        da.text((224, sy + 3), lbl[:8], fill=(22, 26, 32), font=_get_font(ImageFont, 11, mono=True))

    # Crisp SUPERO / H13SSW branding plate on left side
    da.rectangle([48, 780, 286, 980], fill=(238, 244, 242), outline=silk, width=3)
    da.text((64, 796), "SUPERO", fill=(16, 22, 30), font=f_lg)
    da.text((66, 844), "H13SSW", fill=(10, 72, 42), font=f_xl)
    da.text((66, 908), "REV 2.01", fill=(32, 40, 48), font=f_md)
    da.text((66, 944), "DESIGNED IN USA", fill=(48, 56, 66), font=f_xs)
    drg.rectangle([48, 780, 286, 980], fill=115)

    silk_text((62, 1730), "NVMe6/7  NVMe4/5", font=f_xs)
    silk_text((62, 1796), "JSATA1   NVMe2/3", font=f_xs)
    silk_text((62, 1860), "NVMe0/1  JL1", font=f_xs)

    # Bottom front edge (-Y): JFP1 + FAN6..FAN1
    silk_text((112, 1938), "JFP1", font=f_sm)
    for idx, fn in enumerate(["FAN6", "FAN5", "FAN4", "FAN3", "FAN2", "FAN1"]):
        fx = 250 + idx * 316
        silk_text((fx, 1938), fn, font=f_md)
        silk_box([fx - 8, 1974, fx + 72, 2016], w=2)

    # Smooth heightfield slightly before normal conversion for crisp anti-aliased copper traces & ENIG rings
    img_hgt_blur = img_hgt.filter(ImageFilter.GaussianBlur(radius=0.7))
    h_arr = np.asarray(img_hgt_blur, dtype=np.float32) / 255.0
    normal = _height_to_normal_rgb(h_arr, strength=2.9)

    # v2 High-Precision Contact AO + Trace Cavity Map (R channel of ORM -> glTF occlusionTexture!)
    img_ao = Image.new("L", (W, H), 248)
    dao = ImageDraw.Draw(img_ao)
    # Contact shadows under Socket SP5, 12x DDR5 banks, 16+2 VRM arrays, risers, AIOMs, AST2600, BT1, fans & MCIO
    ao_boxes = [
        ([680, 960, 1360, 1520], 92),    # Socket SP5 LGA-6096 retention frame
        ([290, 860, 645, 1680], 112),    # 6x Left DDR5 DIMM bank (A1-F1)
        ([1400, 860, 1755, 1680], 112),  # 6x Right DDR5 DIMM bank (G1-L1)
        ([645, 760, 1390, 935], 122),    # Rear VRM power phases + polymer caps
        ([645, 1535, 1390, 1720], 122),  # Front VRM power phases + polymer caps
        ([640, 110, 745, 760], 118),     # LWIO PCIe 5.0 x16 riser slot
        ([1280, 110, 1385, 760], 118),   # RWIO PCIe 5.0 x16 riser slot
        ([120, 480, 560, 640], 130),     # AIOM1 OCP 3.0 cage shadow
        ([1420, 480, 1860, 640], 130),   # AIOM2 OCP 3.0 cage shadow
        ([830, 200, 1200, 680], 128),    # AST2600 BMC & Rear I/O tower
        ([1485, 750, 1665, 930], 132),   # CR2032 BT1 holder
        ([68, 1080, 212, 1690], 148),    # M.2-C1 boot SSD
        ([462, 168, 562, 668], 148),     # M.2-C2 boot SSD
        ([48, 1680, 260, 1920], 136),    # Left MCIO PCIe 5.0 cages
        ([1770, 1360, 1990, 1910], 136), # Right MCIO + JPWR2/JPWR3 headers
        ([200, 1920, 1940, 2036], 142),  # Front FAN1-FAN6 PWM headers
    ]
    for rect, val in ao_boxes:
        dao.rectangle(rect, fill=val)
    # Soft multi-scale blur for physically realistic ambient occlusion penumbra
    ao_soft = img_ao.filter(ImageFilter.GaussianBlur(radius=24))
    ao_arr = np.asarray(ao_soft, dtype=np.float32)
    # Add fine copper trace-groove cavity occlusion so raised differential pairs pop under IBL
    trace_cav = np.clip(1.0 - np.abs(h_arr - 0.50) * 0.22, 0.86, 1.0)
    ao_final = np.clip(ao_arr * trace_cav, 72.0, 255.0).astype(np.uint8)

    # Pack full 3-channel ORM map (R=Contact+Cavity AO, G=Roughness, B=Metallic)
    rm = np.zeros((H, W, 3), dtype=np.uint8)
    rm[..., 0] = ao_final
    rm[..., 1] = np.asarray(img_rgh, dtype=np.uint8)
    rm[..., 2] = np.asarray(img_met, dtype=np.uint8)

    p_alb = tex_dir / "h13ssw_pcb_albedo.png"
    p_rm = tex_dir / "h13ssw_pcb_rm.png"
    p_nrm = tex_dir / "h13ssw_pcb_normal.png"
    img_alb.save(p_alb, optimize=True)
    Image.fromarray(rm, mode="RGB").save(p_rm, optimize=True)
    Image.fromarray(normal, mode="RGB").save(p_nrm, optimize=True)
    return {
        "h13ssw_pcb_albedo": str(p_alb),
        "h13ssw_pcb_rm": str(p_rm),
        "h13ssw_pcb_normal": str(p_nrm),
    }


# ---------------------------------------------------------------------------
# 5. Crisp Hardware Decals (<=1024px)
# ---------------------------------------------------------------------------
def _gen_decals(tex_dir: Path, Image, ImageDraw, ImageFont) -> dict[str, str]:
    paths: dict[str, str] = {}
    f_lg = _get_font(ImageFont, 30)
    f_md = _get_font(ImageFont, 21)
    f_sm = _get_font(ImageFont, 15)
    f_xs = _get_font(ImageFont, 13, mono=True)

    # 5a. Top Cover Brushed Steel + Supermicro Service Diagram Decal + Roughness (1024x1024)
    W, H = 1024, 1024
    streaks = _tileable_fbm(H, W, seed=501, octaves=[(16, 256, 0.55), (32, 512, 0.45)])
    steel = np.clip(178.0 + (streaks - 0.5) * 30.0, 152, 212)
    cov_arr = np.stack([steel * 0.97, steel * 0.99, steel * 1.02], axis=-1).astype(np.uint8)
    img = Image.fromarray(cov_arr, mode="RGB")
    dr = ImageDraw.Draw(img)
    rgh_img = Image.new("L", (W, H), 74)  # Brushed steel roughness ~0.29
    drg = ImageDraw.Draw(rgh_img)

    # Subtle recessed stamping channels + rear perforated airflow strips
    dr.rectangle([24, 24, W - 24, H - 24], outline=(130, 138, 148), width=3)
    for row_y in range(52, 165, 16):
        for col_x in range(80, 660, 20):
            dr.ellipse([col_x, row_y, col_x + 9, row_y + 9], fill=(22, 26, 32), outline=(112, 120, 130), width=1)
            drg.ellipse([col_x, row_y, col_x + 9, row_y + 9], fill=215)

    # Recessed Supermicro Service Label Sticker
    dr.rectangle([160, 210, 864, 800], fill=(240, 244, 248), outline=(28, 38, 52), width=4)
    drg.rectangle([160, 210, 864, 800], fill=128)  # Matte vinyl sticker ~0.50 roughness
    dr.rectangle([160, 210, 864, 294], fill=(12, 72, 138))
    dr.text((196, 230), "SUPERMICRO  A+ CloudDC  AS-1115CS-TNR", fill=(255, 255, 255), font=f_lg)
    dr.text((196, 310), "Motherboard: H13SSW (AMD EPYC 9004/9005 SP5)  |  Chassis: CSE-LB16TS-R860AWP-A", fill=(18, 26, 36), font=f_sm)
    dr.text((196, 336), "Backplane: BPN-NVME5-LB16A-S10 (10x 2.5\" NVMe)  |  PSU: 2x 860W PWS-860P-1R2", fill=(18, 26, 36), font=f_sm)
    dr.rectangle([196, 376, 668, 698], outline=(35, 50, 70), width=3, fill=(228, 236, 244))
    dr.rectangle([684, 376, 828, 698], outline=(35, 50, 70), width=3, fill=(214, 222, 232))
    dr.text((712, 515), "2x PSU\n860W", fill=(22, 32, 46), font=f_md)
    dr.rectangle([356, 480, 512, 602], fill=(178, 196, 214), outline=(12, 72, 138), width=3)
    dr.text((382, 526), "EPYC SP5", fill=(15, 32, 52), font=f_md)
    dr.text((222, 524), "6x DDR5\nA1-F1", fill=(18, 38, 62), font=f_sm)
    dr.text((536, 524), "6x DDR5\nG1-L1", fill=(18, 38, 62), font=f_sm)
    dr.rectangle([212, 628, 652, 682], fill=(28, 38, 52))
    dr.text((274, 644), "6x FAN-0163L4  (4cm Counter-Rotating)", fill=(232, 242, 252), font=f_sm)
    dr.text((218, 392), "LWIO/AIOM1      AST2600 BMC      RWIO/AIOM2", fill=(18, 38, 62), font=f_sm)
    for ax in (270, 435, 600):
        dr.line([(ax, 768), (ax, 712)], fill=(14, 118, 210), width=6)
        dr.polygon([(ax, 702), (ax - 12, 722), (ax + 12, 722)], fill=(14, 118, 210))
    dr.text((196, 750), "AIRFLOW: FRONT (-Y) >>> REAR (+Y)   |   TORX T20: 12.5-15.0 kgf-cm", fill=(12, 88, 162), font=f_sm)

    p_cov = tex_dir / "top_cover_decal.png"
    p_cov_r = tex_dir / "top_cover_roughness.png"
    img.save(p_cov, optimize=True)
    rgh_img.save(p_cov_r, optimize=True)
    paths["top_cover_decal"] = str(p_cov)
    paths["top_cover_roughness"] = str(p_cov_r)

    # 5b. NVMe 2.5" Caddy Front Bezel Decal + Normal (1024x256)
    CW, CH = 1024, 256
    img_c = Image.new("RGB", (CW, CH), (26, 30, 36))
    h_c = Image.new("L", (CW, CH), 120)
    dc = ImageDraw.Draw(img_c)
    dhc = ImageDraw.Draw(h_c)
    # Brushed charcoal frame border
    dc.rectangle([4, 4, CW - 5, CH - 5], outline=(58, 66, 76), width=6)
    dhc.rectangle([4, 4, CW - 5, CH - 5], outline=170, width=6)
    # Hexagonal perforated intake mesh across left 65%
    for ry in range(26, CH - 24, 26):
        off = 14 if ((ry // 26) % 2) else 0
        for rx in range(118 + off, 690, 28):
            dc.ellipse([rx - 9, ry - 9, rx + 9, ry + 9], fill=(8, 10, 14), outline=(44, 50, 58), width=2)
            dhc.ellipse([rx - 9, ry - 9, rx + 9, ry + 9], fill=28)
    # Left NVMe orange/amber protocol tag + capacity window
    dc.rectangle([18, 22, 102, 108], fill=(232, 118, 16), outline=(255, 166, 62), width=3)
    dc.text((26, 48), "NVMe", fill=(18, 18, 20), font=_get_font(ImageFont, 24))
    dc.rectangle([18, 124, 102, 234], fill=(18, 24, 32), outline=(68, 78, 92), width=2)
    dc.text((24, 142), "U.3", fill=(130, 210, 250), font=_get_font(ImageFont, 24))
    dc.text((24, 182), "16TB", fill=(224, 236, 248), font=_get_font(ImageFont, 22))
    # Metallic silver handle hinge bar across center
    dc.rectangle([118, 92, 704, 164], fill=(42, 48, 56), outline=(88, 98, 112), width=3)
    dc.text((152, 114), "SUPERMICRO  PCIe 5.0 NVMe  HOT-SWAP", fill=(175, 186, 200), font=_get_font(ImageFont, 22))
    dhc.rectangle([118, 92, 704, 164], fill=195)
    # Maroon/Red Supermicro release latch + grip serrations
    dc.rectangle([728, 32, 896, 224], fill=(166, 20, 28), outline=(212, 54, 62), width=4)
    dhc.rectangle([728, 32, 896, 224], fill=225)
    for gx in range(748, 882, 18):
        dc.line([(gx, 52), (gx, 204)], fill=(112, 12, 18), width=5)
        dhc.line([(gx, 52), (gx, 204)], fill=150, width=5)
    # Right LED light-pipe housing (Activity / Status)
    dc.rectangle([914, 24, 1004, 232], fill=(16, 20, 26), outline=(60, 68, 80), width=3)
    dc.ellipse([936, 48, 982, 94], fill=(24, 148, 255), outline=(120, 210, 255), width=2)
    dc.ellipse([936, 160, 982, 206], fill=(32, 198, 92), outline=(120, 240, 160), width=2)

    p_cad = tex_dir / "nvme_caddy_front.png"
    p_cad_n = tex_dir / "nvme_caddy_front_normal.png"
    img_c.save(p_cad, optimize=True)
    n_cad = _height_to_normal_rgb(np.asarray(h_c, dtype=np.float32) / 255.0, strength=2.6)
    Image.fromarray(n_cad, mode="RGB").save(p_cad_n, optimize=True)
    paths["nvme_caddy_front"] = str(p_cad)
    paths["nvme_caddy_front_normal"] = str(p_cad_n)

    # 5c. PSU PWS-860P-1R2 / PWS-861A-1R 860W Platinum Label (1024x512 rotated 90)
    img_p = Image.new("RGB", (1024, 512), (184, 190, 198))
    dp = ImageDraw.Draw(img_p)
    dp.rectangle([38, 38, 986, 474], fill=(244, 246, 250), outline=(36, 44, 56), width=4)
    dp.rectangle([38, 38, 986, 124], fill=(16, 54, 108))
    dp.text((66, 62), "SUPERMICRO   SWITCHING POWER SUPPLY", fill=(255, 255, 255), font=f_lg)
    dp.text((66, 142), "MODEL: PWS-860P-1R2 / PWS-861A-1R", fill=(16, 22, 30), font=f_lg)
    dp.text((66, 182), "860W REDUNDANT HOT-SWAP CRPS MODULE", fill=(42, 52, 66), font=f_md)
    # 80 PLUS PLATINUM / TITANIUM badge
    dp.rectangle([718, 138, 962, 232], fill=(24, 30, 38), outline=(182, 196, 212), width=3)
    dp.text((756, 150), "80 PLUS", fill=(244, 248, 252), font=f_md)
    dp.text((742, 186), "PLATINUM", fill=(170, 212, 250), font=_get_font(ImageFont, 26))
    dp.text((66, 234), "AC INPUT:  100-127Vac 9.8A (800W)  /  200-240Vac 4.5A (860W)  50-60Hz", fill=(26, 34, 44), font=f_sm)
    dp.text((66, 266), "DC OUTPUT: +12V === 71.67A MAX   |   +5Vsb === 4.0A   |   PMBus 1.2", fill=(26, 34, 44), font=f_sm)
    dp.text((66, 298), "CE  UL  FCC  RoHS   |   S/N: P860P2512041982   |   REV 2.1", fill=(62, 72, 86), font=f_xs)
    _draw_barcode(dp, 66, 326, 460, 376, seed=55)
    _draw_barcode(dp, 510, 326, 956, 376, seed=56)
    dp.rectangle([66, 392, 956, 448], fill=(238, 198, 42), outline=(40, 36, 18), width=2)
    dp.text((92, 408), "CAUTION: HIGH ENERGY HAZARD  -  PULL GREEN LATCH TO REMOVE", fill=(20, 20, 20), font=f_md)
    img_p = img_p.transpose(Image.ROTATE_90)
    p_psu = tex_dir / "psu_860p_label.png"
    img_p.save(p_psu, optimize=True)
    paths["psu_label"] = str(p_psu)

    # 5d. FAN-0163L4 Circular Fan Hub Sticker (512x512)
    FW = 512
    img_f = Image.new("RGB", (FW, FW), (24, 28, 34))
    df = ImageDraw.Draw(img_f)
    df.ellipse([18, 18, FW - 18, FW - 18], fill=(32, 36, 44), outline=(88, 96, 108), width=6)
    df.ellipse([48, 48, FW - 48, FW - 48], fill=(240, 244, 248), outline=(18, 72, 140), width=8)
    df.rectangle([72, 126, FW - 72, 186], fill=(16, 68, 138))
    df.text((112, 138), "SUPERMICRO", fill=(255, 255, 255), font=_get_font(ImageFont, 36))
    df.text((104, 206), "FAN-0163L4", fill=(18, 24, 34), font=_get_font(ImageFont, 44))
    df.text((116, 266), "DC 12V  1.86A  PWM", fill=(42, 52, 68), font=_get_font(ImageFont, 24))
    df.text((104, 304), "40x40x56 COUNTER-ROT", fill=(16, 86, 152), font=_get_font(ImageFont, 20))
    _draw_barcode(df, 138, 344, 374, 396, seed=71)
    p_fan = tex_dir / "fan_0163l4_hub.png"
    img_f.save(p_fan, optimize=True)
    paths["fan_hub_sticker"] = str(p_fan)

    # 5e. AMD EPYC SP5 Nickel IHS Texture (512x512)
    img_e = Image.new("RGB", (512, 512), (194, 200, 208))
    de = ImageDraw.Draw(img_e)
    for y in range(0, 512, 3):
        c = 190 + (y * 5) % 10
        de.line([(0, y), (512, y)], fill=(c, c + 3, c + 6), width=1)
    de.rectangle([22, 22, 490, 490], outline=(124, 132, 144), width=7)
    de.rectangle([38, 38, 474, 474], outline=(162, 168, 178), width=2)
    de.text((98, 108), "AMD EPYC", fill=(38, 44, 52), font=_get_font(ImageFont, 58))
    de.text((114, 184), "9004 / 9005 SERIES", fill=(52, 60, 70), font=_get_font(ImageFont, 26))
    de.text((132, 232), "SOCKET SP5 (LGA-6096)", fill=(66, 74, 84), font=_get_font(ImageFont, 21))
    de.text((156, 276), "100-000001484  400W", fill=(78, 86, 96), font=_get_font(ImageFont, 18, mono=True))
    de.text((158, 312), "DIFFUSED IN TAIWAN / USA", fill=(86, 92, 102), font=_get_font(ImageFont, 15))
    # 2D laser DataMatrix code
    rng_dm = np.random.default_rng(88)
    for r in range(10):
        for c in range(10):
            if r == 0 or c == 0 or rng_dm.random() > 0.45:
                de.rectangle([372 + c * 7, 364 + r * 7, 378 + c * 7, 370 + r * 7], fill=(54, 60, 68))
    de.polygon([(46, 466), (46, 408), (104, 466)], fill=(216, 176, 62))
    p_cpu = tex_dir / "epyc_sp5_ihs.png"
    img_e.save(p_cpu, optimize=True)
    paths["epyc_ihs"] = str(p_cpu)

    # 5f. ToR 25GbE Switch Faceplate (1024x256)
    img_t = Image.new("RGB", (1024, 256), (22, 26, 34))
    dt = ImageDraw.Draw(img_t)
    dt.rectangle([8, 8, 1016, 248], outline=(62, 74, 92), width=3)
    dt.rectangle([14, 16, 224, 240], fill=(14, 34, 62), outline=(44, 92, 148), width=2)
    dt.rectangle([14, 16, 224, 26], fill=(229, 112, 0))
    dt.text((28, 38), "PROXMOX", fill=(248, 134, 34), font=_get_font(ImageFont, 32))
    dt.text((28, 84), "ToR-25G-SFP28", fill=(238, 246, 254), font=_get_font(ImageFont, 22))
    dt.text((28, 122), "24x 25GbE SFP28", fill=(102, 212, 255), font=_get_font(ImageFont, 19))
    dt.text((28, 152), "4x 100GbE QSFP28", fill=(122, 232, 172), font=_get_font(ImageFont, 18))
    dt.text((28, 196), "PWR  SYS  FAN  PSU", fill=(168, 184, 202), font=_get_font(ImageFont, 14, mono=True))
    for i in range(12):
        px = 242 + i * 48
        dt.text((px + 10, 22), f"{i*2+1:02d}", fill=(184, 200, 218), font=f_xs)
        dt.text((px + 10, 218), f"{i*2+2:02d}", fill=(184, 200, 218), font=f_xs)
        # Subtle port bank group dividers every 4 pairs
        if i in (3, 7):
            dt.line([(px + 44, 26), (px + 44, 232)], fill=(54, 66, 82), width=2)
    dt.text((836, 22), "100G QSFP28  25-28", fill=(102, 212, 255), font=f_xs)
    p_tor = tex_dir / "tor_switch_fascia.png"
    img_t.save(p_tor, optimize=True)
    paths["tor_fascia"] = str(p_tor)

    # 5g. 2U Online UPS Backlit LCD (1024x512 ultra-crisp UASTC readout)
    img_u = Image.new("RGB", (1024, 512), (6, 24, 46))
    du = ImageDraw.Draw(img_u)
    du.rectangle([10, 10, 1014, 502], outline=(52, 196, 255), width=8)
    du.rectangle([26, 26, 998, 114], fill=(12, 52, 98), outline=(42, 152, 222), width=3)
    du.text((48, 44), "ONLINE  •  230V IN/OUT  •  BATT 100%  •  3000VA", fill=(116, 242, 255), font=_get_font(ImageFont, 34))
    du.text((48, 142), "UPS-3000VA-2U  DOUBLE-CONVERSION   [FEED A]", fill=(236, 248, 255), font=_get_font(ImageFont, 32))
    du.text((48, 196), "OUTPUT: 230.2V  50.0Hz   |   LOAD: 38% (1.14 kW)", fill=(104, 248, 168), font=_get_font(ImageFont, 34))
    # High-contrast segmented load bar graph
    du.rectangle([48, 258, 976, 316], outline=(82, 174, 228), width=4)
    for seg in range(20):
        sx0 = 58 + seg * 45
        col = (88, 242, 148) if seg < 8 else (22, 42, 66)
        du.rectangle([sx0, 268, sx0 + 36, 306], fill=col)
    du.text((48, 346), "BATTERY: 100%  (72V DC)   |   RUNTIME: 28 min", fill=(150, 228, 255), font=_get_font(ImageFont, 32))
    du.text((48, 412), "SNMP / USB NUT: PROXMOX CLUSTER PROTECTED  [OK]", fill=(250, 162, 56), font=_get_font(ImageFont, 28))
    p_ups = tex_dir / "ups_lcd.png"
    img_u.save(p_ups, optimize=True)
    paths["ups_lcd"] = str(p_ups)

    # 5h. NVMe Drive Internal Top Label (512x256)
    img_n = Image.new("RGB", (512, 256), (236, 240, 244))
    dn = ImageDraw.Draw(img_n)
    dn.rectangle([10, 10, 502, 246], outline=(32, 42, 56), width=4)
    dn.rectangle([10, 10, 502, 72], fill=(16, 82, 148))
    dn.text((24, 26), "ENTERPRISE U.3 NVMe Gen5 SSD", fill=(255, 255, 255), font=_get_font(ImageFont, 25))
    dn.text((24, 88), "CAPACITY: 3.84 TB  |  PCIe 5.0 x4", fill=(20, 26, 36), font=_get_font(ImageFont, 23))
    dn.text((24, 124), "PROXMOX CEPH OSD / ZFS POOL", fill=(14, 92, 54), font=_get_font(ImageFont, 21))
    dn.text((24, 158), "2.5\" 15mm  |  SFF-8639  |  HOT-SWAP", fill=(68, 78, 92), font=_get_font(ImageFont, 18))
    _draw_barcode(dn, 24, 192, 340, 234, seed=91)
    dn.text((366, 204), "CE FCC RoHS", fill=(48, 56, 68), font=f_xs)
    p_nvme = tex_dir / "nvme_ssd_label.png"
    img_n.save(p_nvme, optimize=True)
    paths["nvme_ssd_label"] = str(p_nvme)

    # 5i. EIA-310-D 18U Mounting Rail with Square Cage-Nut Perforations + U1..U18 Numbers (256x1024)
    # UV v=0 -> bottom (U1), v=1 -> top (U18); PIL y=H -> bottom (U1), y=0 -> top (U18)
    RW, RH = 256, 1024
    img_r = Image.new("RGB", (RW, RH), (156, 164, 174))
    h_r = Image.new("L", (RW, RH), 192)
    dr_r = ImageDraw.Draw(img_r)
    dh_r = ImageDraw.Draw(h_r)
    # Subtle brushed vertical steel lines
    for rx in range(0, RW, 3):
        c = 148 + (rx * 11) % 18
        dr_r.line([(rx, 0), (rx, RH)], fill=(c, c + 4, c + 8), width=1)
    f_u = _get_font(ImageFont, 24, mono=True)
    u_h = RH / 18.0
    for u in range(18):
        u_num = u + 1
        y_bot = int(round(RH - u * u_h))
        y_top = int(round(RH - (u + 1) * u_h))
        # Crisp dark etched 1U boundary line
        dr_r.line([(4, y_top), (RW - 4, y_top)], fill=(44, 52, 62), width=3)
        dh_r.line([(4, y_top), (RW - 4, y_top)], fill=120, width=2)
        # 3 EIA-310-D square cage-nut cutouts per U with realistic metallic edge-wear bevel highlights
        for frac in (0.20, 0.50, 0.80):
            cy = int(round(y_top + u_h * frac))
            sq = 10
            # Subtle bright zinc/steel edge-wear ring around cage-nut punch
            dr_r.rectangle([108 - sq - 3, cy - sq - 3, 108 + sq + 3, cy + sq + 3], outline=(218, 224, 232), width=2)
            dr_r.rectangle([108 - sq, cy - sq, 108 + sq, cy + sq], fill=(10, 14, 20), outline=(88, 96, 108), width=2)
            dh_r.rectangle([108 - sq - 2, cy - sq - 2, 108 + sq + 2, cy + sq + 2], outline=228, width=2)
            dh_r.rectangle([108 - sq, cy - sq, 108 + sq, cy + sq], fill=20)
        # High-contrast silkscreen U-number label (U01..U18) on right side of rail
        dr_r.rectangle([138, y_top + 10, 244, y_bot - 10], fill=(28, 34, 44))
        dr_r.text((152, y_top + int(u_h * 0.28)), f"U{u_num:02d}", fill=(238, 244, 250), font=f_u)

    p_rail = tex_dir / "rack_eia_rail.png"
    p_rail_n = tex_dir / "rack_eia_rail_normal.png"
    img_r.save(p_rail, optimize=True)
    n_rail = _height_to_normal_rgb(np.asarray(h_r, dtype=np.float32) / 255.0, strength=3.0)
    Image.fromarray(n_rail, mode="RGB").save(p_rail_n, optimize=True)
    paths["rack_eia_rail"] = str(p_rail)
    paths["rack_eia_rail_normal"] = str(p_rail_n)

    # 5j. WD Ultrastar DC SN861 16TB Enterprise Label (1024x512 rotated for 69.85 x 100.45mm tray)
    img_sn = Image.new("RGB", (1024, 512), (242, 246, 250))
    dsn = ImageDraw.Draw(img_sn)
    dsn.rectangle([16, 16, 1008, 496], outline=(24, 34, 48), width=5)
    dsn.rectangle([16, 16, 1008, 134], fill=(12, 34, 72))
    dsn.rectangle([16, 126, 1008, 140], fill=(0, 146, 224))
    dsn.text((44, 34), "Western Digital", fill=(255, 255, 255), font=_get_font(ImageFont, 42))
    dsn.text((44, 84), "Ultrastar  DC SN861", fill=(116, 212, 255), font=_get_font(ImageFont, 32))
    dsn.rectangle([756, 30, 984, 114], fill=(0, 118, 206), outline=(146, 222, 255), width=3)
    dsn.text((792, 48), "16 TB", fill=(255, 255, 255), font=_get_font(ImageFont, 46))
    dsn.text((44, 160), "U.3 PCIe Gen5 x4 NVMe 2.0 Enterprise SSD  |  2.5\" 15mm", fill=(18, 26, 38), font=_get_font(ImageFont, 28))
    dsn.text((44, 204), "MODEL: WUS5EA1A1ESP7E3   |   P/N: 0TS2412   |   TCG Opal 2.01", fill=(36, 46, 60), font=_get_font(ImageFont, 23, mono=True))
    dsn.text((44, 242), "POWER-LOSS PROTECTED (PLP)   |   DWPD 1.0   |   +12V === 2.1A MAX", fill=(16, 94, 56), font=_get_font(ImageFont, 22))
    dsn.text((44, 278), "SFF-8201 / SFF-8639   |   BiCS 3D TLC NAND   |   PROXMOX CEPH OSD", fill=(54, 64, 78), font=_get_font(ImageFont, 20))
    _draw_barcode(dsn, 44, 318, 540, 396, seed=108)
    _draw_barcode(dsn, 580, 318, 846, 396, seed=109)
    # 2D DataMatrix
    rng_sn = np.random.default_rng(110)
    for r in range(10):
        for c in range(10):
            if r == 0 or c == 0 or rng_sn.random() > 0.45:
                dsn.rectangle([886 + c * 9, 316 + r * 9, 894 + c * 9, 324 + r * 9], fill=(18, 22, 28))
    dsn.rectangle([44, 420, 980, 474], fill=(22, 30, 42))
    dsn.text((68, 434), "S/N: WDSN86125120001A   |   WWN: 5000CCA29B4F10A0   |   CE  UL  FCC  RoHS", fill=(216, 228, 242), font=_get_font(ImageFont, 20, mono=True))
    img_sn = img_sn.transpose(Image.ROTATE_90)
    p_sn_lbl = tex_dir / "wd_sn861_label.png"
    img_sn.save(p_sn_lbl, optimize=True)
    paths["wd_sn861_label"] = str(p_sn_lbl)

    # 5k. WD Ultrastar DC SN861 Internal NVMe PCB + Normal (1024x1024)
    PW, PH = 1024, 1024
    img_sp = Image.new("RGB", (PW, PH), (10, 52, 36))
    h_sp = Image.new("L", (PW, PH), 96)
    dsp = ImageDraw.Draw(img_sp)
    dhsp = ImageDraw.Draw(h_sp)
    # High-speed PCIe Gen5 copper differential traces
    for i in range(28):
        xt = 120 + i * 28
        dsp.line([(xt, 60), (xt, 960)], fill=(18, 88, 56), width=3)
        dhsp.line([(xt, 60), (xt, 960)], fill=142, width=3)
    for j in range(22):
        yt = 140 + j * 34
        dsp.line([(80, yt), (940, yt)], fill=(16, 82, 52), width=2)
        dhsp.line([(80, yt), (940, yt)], fill=136, width=2)
    # Gold SFF-8639 U.3 connector fingers along top edge (rear +Y)
    for gx in range(260, 760, 14):
        dsp.rectangle([gx, 14, gx + 8, 76], fill=(224, 182, 72))
        dhsp.rectangle([gx, 14, gx + 8, 76], fill=190)
    # Silkscreen zones: Controller, 8x BiCS NAND, DRAM, PLP Cap Bank
    silk = (232, 240, 238)
    dsp.rectangle([340, 260, 684, 540], outline=silk, width=4)
    dsp.text((370, 224), "WD PCIe Gen5 NVMe SoC", fill=silk, font=_get_font(ImageFont, 24))
    dsp.rectangle([90, 580, 934, 820], outline=silk, width=3)
    dsp.text((290, 548), "8x BiCS 3D TLC NAND FLASH (16 TB)", fill=silk, font=_get_font(ImageFont, 24))
    dsp.rectangle([86, 842, 938, 974], outline=(248, 212, 68), width=4)
    dsp.text((246, 892), "POWER-LOSS PROTECTION (PLP) CAP BANK", fill=(252, 220, 86), font=_get_font(ImageFont, 26))
    dsp.text((92, 118), "WD ULTRASTAR DC SN861  •  PCB REV 3.1  •  U.3 PCIe 5.0 x4", fill=silk, font=_get_font(ImageFont, 22, mono=True))
    p_sp = tex_dir / "wd_sn861_pcb.png"
    p_sp_n = tex_dir / "wd_sn861_pcb_normal.png"
    img_sp.save(p_sp, optimize=True)
    Image.fromarray(_height_to_normal_rgb(np.asarray(h_sp, dtype=np.float32) / 255.0, strength=2.2), mode="RGB").save(p_sp_n, optimize=True)
    paths["wd_sn861_pcb"] = str(p_sp)
    paths["wd_sn861_pcb_normal"] = str(p_sp_n)

    # 5l. WD Ultrastar DC HC590 26TB HelioSeal Top Lid Label (1024x1024)
    HW, HH = 1024, 1024
    # Brushed laser-welded silver HelioSeal lid backdrop
    st = _tileable_fbm(HH, HW, seed=610, octaves=[(16, 128, 0.5), (48, 256, 0.5)])
    lid_v = np.clip(188.0 + (st - 0.5) * 26.0, 165, 220)
    lid_arr = np.stack([lid_v * 0.98, lid_v * 0.99, lid_v * 1.01], axis=-1).astype(np.uint8)
    img_hc = Image.fromarray(lid_arr, mode="RGB")
    dhc2 = ImageDraw.Draw(img_hc)
    # Laser-welded hermetic HelioSeal perimeter bead + corner mounting screw bosses
    dhc2.rectangle([18, 18, HW - 18, HH - 18], outline=(82, 90, 100), width=10)
    dhc2.rectangle([34, 34, HW - 34, HH - 34], outline=(146, 154, 164), width=3)
    # Crisp Western Digital Enterprise white/blue sticker in upper/mid lid
    dhc2.rectangle([76, 104, 948, 916], fill=(246, 248, 252), outline=(34, 42, 54), width=5)
    dhc2.rectangle([76, 104, 948, 232], fill=(10, 34, 74))
    dhc2.rectangle([76, 222, 948, 238], fill=(0, 146, 224))
    dhc2.text((112, 124), "Western Digital", fill=(255, 255, 255), font=_get_font(ImageFont, 48))
    dhc2.text((112, 182), "Ultrastar  DC HC590   •   HelioSeal", fill=(116, 214, 255), font=_get_font(ImageFont, 28))
    dhc2.rectangle([684, 120, 918, 208], fill=(0, 118, 206), outline=(156, 226, 255), width=3)
    dhc2.text((714, 138), "26 TB", fill=(255, 255, 255), font=_get_font(ImageFont, 50))
    dhc2.text((112, 266), "3.5\" Enterprise Hard Drive  •  11-Platter HelioSeal ePMR", fill=(18, 26, 38), font=_get_font(ImageFont, 29))
    dhc2.text((112, 318), "INTERFACE: SAS 12Gb/s (SFF-8482)   |   7200 RPM   |   512MB", fill=(28, 38, 52), font=_get_font(ImageFont, 25))
    dhc2.text((112, 366), "MODEL: WUH722626AL5204   |   P/N: 0F62815   |   512e / 4Kn", fill=(36, 46, 62), font=_get_font(ImageFont, 24, mono=True))
    dhc2.text((112, 412), "RATING: +5V 0.52A  +12V 0.62A   |   MTBF: 2.5M HRS", fill=(54, 64, 78), font=_get_font(ImageFont, 22))
    _draw_barcode(dhc2, 112, 466, 620, 562, seed=201)
    _draw_barcode(dhc2, 112, 594, 620, 684, seed=202)
    rng_hc = np.random.default_rng(203)
    for r in range(12):
        for c in range(12):
            if r == 0 or c == 0 or rng_hc.random() > 0.45:
                dhc2.rectangle([710 + c * 14, 476 + r * 14, 722 + c * 14, 488 + r * 14], fill=(18, 22, 28))
    dhc2.rectangle([112, 722, 912, 786], fill=(238, 198, 42), outline=(48, 42, 18), width=3)
    dhc2.text((138, 740), "HERMETICALLY SEALED HELIUM ENCLOSURE - DO NOT PUNCTURE", fill=(20, 20, 20), font=_get_font(ImageFont, 23))
    dhc2.rectangle([112, 814, 912, 882], fill=(22, 30, 42))
    dhc2.text((136, 834), "S/N: WDHC59026TB0001  |  PROXMOX CEPH/ZFS JBOD  |  CE UL RoHS", fill=(214, 228, 242), font=_get_font(ImageFont, 21, mono=True))
    p_hc_lbl = tex_dir / "wd_hc590_label.png"
    img_hc.save(p_hc_lbl, optimize=True)
    paths["wd_hc590_label"] = str(p_hc_lbl)

    # 5m. WD Ultrastar DC HC590 Bottom Controller PCB + Normal (1024x1024)
    img_hp = Image.new("RGB", (1024, 1024), (10, 54, 46))
    h_hp = Image.new("L", (1024, 1024), 96)
    dhp = ImageDraw.Draw(img_hp)
    dhhp = ImageDraw.Draw(h_hp)
    for k in range(30):
        yt = 80 + k * 28
        dhp.line([(90, yt), (934, yt)], fill=(18, 92, 76), width=3)
        dhhp.line([(90, yt), (934, yt)], fill=140, width=3)
    for gx in range(280, 740, 16):
        dhp.rectangle([gx, 16, gx + 10, 84], fill=(224, 182, 72))
        dhhp.rectangle([gx, 16, gx + 10, 84], fill=190)
    dhp.rectangle([280, 260, 740, 620], outline=(232, 244, 240), width=4)
    dhp.text((322, 220), "WD SAS 12Gb/s CONTROLLER SoC", fill=(232, 244, 240), font=_get_font(ImageFont, 24))
    dhp.rectangle([120, 680, 480, 900], outline=(232, 244, 240), width=3)
    dhp.text((150, 770), "FDB SPINDLE & VCM DRIVER", fill=(232, 244, 240), font=_get_font(ImageFont, 22))
    dhp.rectangle([540, 680, 900, 900], outline=(232, 244, 240), width=3)
    dhp.text((590, 770), "512 MB DDR4 CACHE", fill=(232, 244, 240), font=_get_font(ImageFont, 22))
    p_hp = tex_dir / "wd_hc590_pcb.png"
    p_hp_n = tex_dir / "wd_hc590_pcb_normal.png"
    img_hp.save(p_hp, optimize=True)
    Image.fromarray(_height_to_normal_rgb(np.asarray(h_hp, dtype=np.float32) / 255.0, strength=2.2), mode="RGB").save(p_hp_n, optimize=True)
    paths["wd_hc590_pcb"] = str(p_hp)
    paths["wd_hc590_pcb_normal"] = str(p_hp_n)

    # 5n. Supermicro CSE-826 3.5" LFF JBOD Drive Caddy Front Bezel + Normal (1024x256)
    img_j = Image.new("RGB", (1024, 256), (24, 28, 34))
    h_j = Image.new("L", (1024, 256), 120)
    dj = ImageDraw.Draw(img_j)
    dhj = ImageDraw.Draw(h_j)
    dj.rectangle([4, 4, 1019, 251], outline=(62, 70, 82), width=6)
    dhj.rectangle([4, 4, 1019, 251], outline=175, width=6)
    for ry in range(28, 232, 28):
        off = 15 if ((ry // 28) % 2) else 0
        for rx in range(130 + off, 700, 30):
            dj.ellipse([rx - 10, ry - 10, rx + 10, ry + 10], fill=(6, 8, 12), outline=(48, 54, 64), width=2)
            dhj.ellipse([rx - 10, ry - 10, rx + 10, ry + 10], fill=24)
    dj.rectangle([18, 20, 114, 112], fill=(0, 118, 204), outline=(112, 206, 255), width=3)
    dj.text((28, 48), "SAS4", fill=(255, 255, 255), font=_get_font(ImageFont, 26))
    dj.rectangle([18, 126, 114, 236], fill=(16, 22, 30), outline=(66, 76, 92), width=2)
    dj.text((26, 142), "HC590", fill=(122, 212, 255), font=_get_font(ImageFont, 22))
    dj.text((26, 184), "26TB", fill=(232, 240, 248), font=_get_font(ImageFont, 24))
    dj.rectangle([128, 92, 712, 164], fill=(40, 46, 56), outline=(92, 102, 116), width=3)
    dj.text((158, 114), "SUPERMICRO  3.5\" LFF  HELIOSEAL 26TB", fill=(192, 202, 216), font=_get_font(ImageFont, 23))
    dhj.rectangle([128, 92, 712, 164], fill=200)
    dj.rectangle([736, 30, 898, 226], fill=(168, 22, 30), outline=(218, 58, 66), width=4)
    dhj.rectangle([736, 30, 898, 226], fill=228)
    for gx in range(756, 886, 18):
        dj.line([(gx, 50), (gx, 206)], fill=(110, 12, 18), width=5)
        dhj.line([(gx, 50), (gx, 206)], fill=148, width=5)
    dj.rectangle([916, 24, 1004, 232], fill=(14, 18, 24), outline=(58, 66, 78), width=3)
    dj.ellipse([938, 48, 984, 94], fill=(24, 152, 255), outline=(120, 212, 255), width=2)
    dj.ellipse([938, 162, 984, 208], fill=(210, 32, 36), outline=(255, 110, 110), width=2)
    p_jf = tex_dir / "jbod_lff_front.png"
    p_jf_n = tex_dir / "jbod_lff_front_normal.png"
    img_j.save(p_jf, optimize=True)
    Image.fromarray(_height_to_normal_rgb(np.asarray(h_j, dtype=np.float32) / 255.0, strength=2.6), mode="RGB").save(p_jf_n, optimize=True)
    paths["jbod_lff_front"] = str(p_jf)
    paths["jbod_lff_front_normal"] = str(p_jf_n)

    # 5o. 0U PDU Digital Ammeters (Feed A Red/UPS & Feed B Blue/Utility, 256x512)
    for key, title, sub, amps, kw, accent, bg in [
        ("pdu_meter_a", "FEED A", "UPS BACKED", "05.4 A", "1.24 kW", (255, 76, 62), (26, 8, 10)),
        ("pdu_meter_b", "FEED B", "AUX UTILITY", "05.2 A", "1.19 kW", (64, 188, 255), (8, 18, 32)),
    ]:
        im_m = Image.new("RGB", (256, 512), bg)
        dm = ImageDraw.Draw(im_m)
        dm.rectangle([8, 8, 248, 504], outline=accent, width=6)
        dm.rectangle([18, 22, 238, 104], fill=accent)
        dm.text((48, 42), title, fill=(14, 16, 20), font=_get_font(ImageFont, 40))
        dm.text((34, 128), sub, fill=(224, 234, 246), font=_get_font(ImageFont, 26))
        dm.rectangle([20, 188, 236, 312], fill=(6, 8, 12), outline=accent, width=3)
        dm.text((34, 220), amps, fill=accent, font=_get_font(ImageFont, 50, mono=True))
        dm.text((42, 342), "230.2 V", fill=(224, 238, 248), font=_get_font(ImageFont, 34, mono=True))
        dm.text((44, 402), kw, fill=(116, 246, 168), font=_get_font(ImageFont, 34, mono=True))
        dm.text((42, 460), "TRUE 2N [OK]", fill=(210, 220, 232), font=_get_font(ImageFont, 22))
        p_m = tex_dir / f"{key}.png"
        im_m.save(p_m, optimize=True)
        paths[key] = str(p_m)

    # 5p. JBOD PSU PWS-920P-SQ 920W Platinum Label (1024x512 rotated)
    img_p9 = Image.new("RGB", (1024, 512), (184, 190, 198))
    dp9 = ImageDraw.Draw(img_p9)
    dp9.rectangle([38, 38, 986, 474], fill=(244, 246, 250), outline=(36, 44, 56), width=4)
    dp9.rectangle([38, 38, 986, 124], fill=(16, 54, 108))
    dp9.text((66, 62), "SUPERMICRO   SUPER-QUIET JBOD PSU", fill=(255, 255, 255), font=f_lg)
    dp9.text((66, 142), "MODEL: PWS-920P-SQ   |   920W 80 PLUS PLATINUM", fill=(16, 22, 30), font=f_lg)
    dp9.text((66, 192), "CSE-826 2U 12-BAY REDUNDANT POWER MODULE", fill=(42, 52, 66), font=f_md)
    dp9.text((66, 242), "AC INPUT: 100-240Vac 11-4.5A 50-60Hz   |   DC +12V === 75.0A MAX", fill=(26, 34, 44), font=f_sm)
    _draw_barcode(dp9, 66, 304, 520, 368, seed=92)
    dp9.rectangle([66, 392, 956, 448], fill=(238, 198, 42), outline=(40, 36, 18), width=2)
    dp9.text((92, 408), "CAUTION: HIGH ENERGY HAZARD  -  PULL GREEN LATCH TO REMOVE", fill=(20, 20, 20), font=f_md)
    img_p9 = img_p9.transpose(Image.ROTATE_90)
    p_p9 = tex_dir / "psu_920p_label.png"
    img_p9.save(p_p9, optimize=True)
    paths["psu_920p_label"] = str(p_p9)

    # 5q. Iridescent Silicon NVMe Controller Die (256x256 micro-lithography pattern)
    SW = 256
    y_s, x_s = np.mgrid[0:SW, 0:SW].astype(np.float32) / SW
    die_rgb = np.zeros((SW, SW, 3), dtype=np.uint8)
    die_rgb[..., 0] = np.clip(38 + 42 * np.sin((x_s * 5.0 + y_s * 3.0) * math.pi), 14, 110).astype(np.uint8)
    die_rgb[..., 1] = np.clip(48 + 52 * np.sin((x_s * 4.0 - y_s * 6.0 + 0.8) * math.pi), 18, 128).astype(np.uint8)
    die_rgb[..., 2] = np.clip(82 + 78 * np.cos((x_s * 3.5 + y_s * 4.5) * math.pi), 34, 185).astype(np.uint8)
    img_die = Image.fromarray(die_rgb, mode="RGB")
    ddie = ImageDraw.Draw(img_die)
    # Fine die block macro-cells (CPU cores, PCIe Gen5 PHY, LDPC ECC engine, NAND channels)
    for bx0, by0, bx1, by1 in [
        (16, 16, 116, 116), (132, 16, 240, 116),
        (16, 132, 116, 240), (132, 132, 240, 240),
    ]:
        ddie.rectangle([bx0, by0, bx1, by1], outline=(165, 205, 235), width=2)
        for gx in range(bx0 + 10, bx1, 12):
            ddie.line([(gx, by0 + 4), (gx, by1 - 4)], fill=(90, 140, 185), width=1)
        for gy in range(by0 + 10, by1, 12):
            ddie.line([(bx0 + 4, gy), (bx1 - 4, gy)], fill=(75, 118, 165), width=1)
    p_die = tex_dir / "silicon_die_irid.png"
    img_die.save(p_die, optimize=True)
    paths["silicon_die_irid"] = str(p_die)

    # 5r. 1U 24-Port CAT6A Keystone + 6-Port Aqua OM4 Fiber Patch Panel Front (1024x256)
    img_pp = Image.new("RGB", (1024, 256), (22, 26, 32))
    dpp = ImageDraw.Draw(img_pp)
    dpp.rectangle([6, 6, 1018, 250], outline=(62, 72, 86), width=4)
    dpp.rectangle([16, 16, 1008, 72], fill=(232, 238, 244))
    dpp.text((28, 24), "1U 24-PORT CAT6A SHIELDED + OM4 FIBER PATCH PANEL (U15)", fill=(16, 22, 32), font=_get_font(ImageFont, 22))
    port_lbls = [
        "PV1", "PV2", "PV3", "JBD", "UPS", "PDA", "PDB", "CCR", "CRS", "FW",
        "M11", "M12", "M13", "M14", "M15", "M16", "M17", "M18",
        "OM1", "OM2", "OM3", "OM4", "ISP", "TRK",
    ]
    for i in range(24):
        px = 28 + i * 40
        is_fiber = i >= 18
        dpp.text((px + 4, 52), f"{i+1:02d}", fill=(12, 92, 132) if is_fiber else (20, 26, 34), font=_get_font(ImageFont, 14, mono=True))
        dpp.rectangle([px, 84, px + 34, 178], fill=(14, 124, 152) if is_fiber else (164, 172, 182), outline=(44, 52, 62), width=2)
        dpp.rectangle([px + 5, 96, px + 29, 166], fill=(10, 14, 18))
        dpp.rectangle([px, 192, px + 34, 234], fill=(236, 240, 246))
        dpp.text((px + 3, 204), port_lbls[i], fill=(18, 24, 34), font=_get_font(ImageFont, 12, mono=True))
    p_pp = tex_dir / "patch_panel_front.png"
    img_pp.save(p_pp, optimize=True)
    paths["patch_panel_front"] = str(p_pp)

    # 5s. 1U 24-Port 1GbE Out-of-Band Management Switch Front (1024x256, U14)
    img_ob = Image.new("RGB", (1024, 256), (26, 31, 39))
    dob = ImageDraw.Draw(img_ob)
    dob.rectangle([6, 6, 1018, 250], outline=(68, 78, 94), width=4)
    dob.rectangle([16, 18, 238, 238], fill=(18, 26, 40), outline=(54, 72, 98), width=2)
    dob.rectangle([16, 18, 238, 30], fill=(238, 188, 24))
    dob.text((28, 44), "OOB MGMT 1GbE", fill=(248, 206, 56), font=_get_font(ImageFont, 26))
    dob.text((28, 86), "CSS326-24G-2S+RM", fill=(228, 236, 248), font=_get_font(ImageFont, 21))
    dob.text((28, 126), "24x 1GbE RJ45", fill=(138, 196, 246), font=_get_font(ImageFont, 19))
    dob.text((28, 158), "2x 10G SFP+ UPLINK", fill=(128, 232, 174), font=_get_font(ImageFont, 17))
    dob.text((28, 200), "IPMI / BMC / UPS / PDU", fill=(186, 198, 214), font=_get_font(ImageFont, 15, mono=True))
    for col in range(12):
        px = 258 + col * 50
        dob.text((px + 10, 24), f"{col*2+1:02d}", fill=(190, 204, 222), font=_get_font(ImageFont, 14, mono=True))
        dob.text((px + 10, 216), f"{col*2+2:02d}", fill=(190, 204, 222), font=_get_font(ImageFont, 14, mono=True))
    dob.text((878, 24), "SFP+ 1   SFP+ 2", fill=(120, 220, 255), font=_get_font(ImageFont, 15, mono=True))
    p_ob = tex_dir / "oob_switch_front.png"
    img_ob.save(p_ob, optimize=True)
    paths["oob_switch_front"] = str(p_ob)

    # 5t. Striped Green-Yellow PE Grounding Wire (256x256)
    img_pe = Image.new("RGB", (256, 256), (235, 202, 18))
    dpe = ImageDraw.Draw(img_pe)
    for k in range(-256, 512, 32):
        dpe.polygon([(k, 0), (k + 16, 0), (k + 16 + 256, 256), (k + 256, 256)], fill=(18, 142, 42))
    p_pe = tex_dir / "cable_pe_ground.png"
    img_pe.save(p_pe, optimize=True)
    paths["cable_pe_ground"] = str(p_pe)

    # 5u. Laser-Etched IC Package Atlas (1024x1024 Albedo + ORM + Normal, 2x2 quadrants)
    #   Q0 (top-left,    u=[0.0,0.5], v=[0.5,1.0]): WD BiCS8 3D TLC NAND (SanDisk/WD BiCS8 2Tb QDP)
    #   Q1 (top-right,   u=[0.5,1.0], v=[0.5,1.0]): WD PCIe Gen5 x4 NVMe Enterprise Controller (WD-G5-CTRL)
    #   Q2 (bottom-left, u=[0.0,0.5], v=[0.0,0.5]): ASPEED AST2600A3-GP BMC
    #   Q3 (bottom-right,u=[0.5,1.0], v=[0.0,0.5]): Broadcom BCM57414 / OCP 3.0 25GbE & Renesas DrMOS
    AW, AH = 1024, 1024
    ic_grain = _tileable_fbm(AH, AW, seed=801, octaves=[(128, 128, 0.5), (256, 256, 0.5)])
    ic_base = np.clip(28.0 + (ic_grain - 0.5) * 14.0, 18, 44)
    img_ic = Image.fromarray(np.stack([ic_base * 0.96, ic_base, ic_base * 1.06], axis=-1).astype(np.uint8), mode="RGB")
    img_ic_rgh = Image.fromarray(np.clip((0.52 - (ic_grain - 0.5) * 0.10) * 255.0, 90, 170).astype(np.uint8), mode="L")
    img_ic_met = Image.new("L", (AW, AH), 14)
    img_ic_hgt = Image.fromarray(np.clip((0.50 + (ic_grain - 0.5) * 0.12) * 255.0, 0, 255).astype(np.uint8), mode="L")
    dic = ImageDraw.Draw(img_ic)
    dic_r = ImageDraw.Draw(img_ic_rgh)
    dic_m = ImageDraw.Draw(img_ic_met)
    dic_h = ImageDraw.Draw(img_ic_hgt)

    def _draw_ic_quad(qx: int, qy: int, vendor: str, part: str, sub1: str, sub2: str, metallic_lid: bool = False, qr_seed: int = 1):
        pad = 26
        x0, y0, x1, y1 = qx + pad, qy + pad, qx + 512 - pad, qy + 512 - pad
        if metallic_lid:
            dic.rectangle([qx + 8, qy + 8, qx + 504, qy + 504], fill=(162, 170, 180), outline=(92, 98, 108), width=6)
            dic_r.rectangle([qx + 8, qy + 8, qx + 504, qy + 504], fill=68)
            dic_m.rectangle([qx + 8, qy + 8, qx + 504, qy + 504], fill=232)
            ink = (36, 42, 50)
            ink_hi = (16, 22, 30)
        else:
            dic.rectangle([qx + 8, qy + 8, qx + 504, qy + 504], outline=(52, 58, 66), width=6)
            ink = (176, 184, 194)
            ink_hi = (214, 222, 232)
        dic_h.rectangle([qx + 12, qy + 12, qx + 500, qy + 500], outline=175, width=4)
        # Molded Pin-1 recessed dimple at bottom-left corner of IC package
        dic.ellipse([x0 + 6, y1 - 54, x0 + 48, y1 - 12], fill=(14, 18, 22) if not metallic_lid else (112, 118, 126), outline=ink, width=3)
        dic_h.ellipse([x0 + 6, y1 - 54, x0 + 48, y1 - 12], fill=42)
        # Laser-etched vendor & part typography (shallow etched groove in height + matte roughness)
        dic.text((x0 + 14, y0 + 24), vendor, fill=ink_hi, font=_get_font(ImageFont, 40))
        dic.text((x0 + 14, y0 + 92), part, fill=ink_hi, font=_get_font(ImageFont, 42, mono=True))
        dic.text((x0 + 14, y0 + 164), sub1, fill=ink, font=_get_font(ImageFont, 27, mono=True))
        dic.text((x0 + 14, y0 + 214), sub2, fill=ink, font=_get_font(ImageFont, 24, mono=True))
        dic_r.rectangle([x0 + 10, y0 + 20, x1 - 16, y0 + 260], fill=162 if not metallic_lid else 120)
        dic_h.rectangle([x0 + 12, y0 + 24, x1 - 18, y0 + 145], outline=108, width=2)
        # Laser-etched 2D DataMatrix QR square at bottom-right
        rng_q = np.random.default_rng(qr_seed)
        qr_x0, qr_y0 = x1 - 128, y1 - 128
        for rr in range(10):
            for cc in range(10):
                if rr == 0 or cc == 0 or rng_q.random() > 0.44:
                    dic.rectangle([qr_x0 + cc * 11, qr_y0 + rr * 11, qr_x0 + cc * 11 + 8, qr_y0 + rr * 11 + 8], fill=ink_hi)
                    dic_h.rectangle([qr_x0 + cc * 11, qr_y0 + rr * 11, qr_x0 + cc * 11 + 8, qr_y0 + rr * 11 + 8], fill=104)

    _draw_ic_quad(0, 0,     "SanDisk / WD", "BiCS8 2Tb QDP", "3D TLC NAND FLASH", "06035-256G  TW 2614", metallic_lid=False, qr_seed=811)
    _draw_ic_quad(512, 0,   "Western Digital", "WD-G5-CTRL", "PCIe 5.0 x4 NVMe 2.0", "16-CH LDPC  REV B2", metallic_lid=True,  qr_seed=812)
    _draw_ic_quad(0, 512,   "ASPEED", "AST2600A3-GP", "ARM Cortex-A7 Dual", "BMC / IPMI 2.0  2608", metallic_lid=False, qr_seed=813)
    _draw_ic_quad(512, 512, "BROADCOM", "BCM57414-OCP3", "2x25GbE SFP28 / DrMOS", "B0-P21  Renesas SPS", metallic_lid=False, qr_seed=814)

    ic_orm = np.stack([
        np.full((AH, AW), 238, dtype=np.uint8),
        np.asarray(img_ic_rgh, dtype=np.uint8),
        np.asarray(img_ic_met, dtype=np.uint8),
    ], axis=-1)
    ic_nrm = _height_to_normal_rgb(np.asarray(img_ic_hgt, dtype=np.float32) / 255.0, strength=2.4)
    p_ic_a = tex_dir / "ic_laser_atlas_albedo.png"
    p_ic_o = tex_dir / "ic_laser_atlas_orm.png"
    p_ic_n = tex_dir / "ic_laser_atlas_normal.png"
    img_ic.save(p_ic_a, optimize=True)
    Image.fromarray(ic_orm, mode="RGB").save(p_ic_o, optimize=True)
    Image.fromarray(ic_nrm, mode="RGB").save(p_ic_n, optimize=True)
    paths["ic_atlas_albedo"] = str(p_ic_a)
    paths["ic_atlas_orm"] = str(p_ic_o)
    paths["ic_atlas_normal"] = str(p_ic_n)

    # 5v. Molded Ferrite VRM Choke Decal ("R22", 256x256)
    img_r22 = Image.new("RGB", (256, 256), (40, 44, 50))
    dr22 = ImageDraw.Draw(img_r22)
    dr22.rectangle([10, 10, 246, 246], outline=(78, 84, 94), width=6)
    dr22.rectangle([16, 16, 240, 38], fill=(170, 178, 188))
    dr22.text((42, 74), "R22", fill=(216, 222, 232), font=_get_font(ImageFont, 84, mono=True))
    dr22.text((52, 184), "2614  MPS", fill=(154, 162, 174), font=_get_font(ImageFont, 26, mono=True))
    p_r22 = tex_dir / "vrm_choke_r22.png"
    img_r22.save(p_r22, optimize=True)
    paths["vrm_choke_r22"] = str(p_r22)

    # 5w. Woven Nylon/PET Braided Cable Sleeve Normal + ORM (512x512)
    BW, BH = 512, 512
    by, bx = np.mgrid[0:BH, 0:BW].astype(np.float32) / BW
    # Crisp 2-over-2 diagonal basketweave nylon tech-mesh
    u_d = (bx + by) * 28.0 * math.pi
    v_d = (bx - by) * 28.0 * math.pi
    strand_a = 0.5 + 0.5 * np.cos(u_d)
    strand_b = 0.5 + 0.5 * np.cos(v_d)
    checker = np.sin((bx + by) * 14.0 * math.pi) * np.sin((bx - by) * 14.0 * math.pi)
    braid_h = np.where(checker >= 0.0, 0.30 + 0.70 * strand_a, 0.30 + 0.70 * strand_b).astype(np.float32)
    braid_ao = np.clip(0.62 + 0.38 * braid_h, 0.58, 1.0)
    braid_rgh = np.clip(0.58 - 0.24 * braid_h, 0.32, 0.62)
    braid_met = np.full((BH, BW), 0.06, dtype=np.float32)
    braid_orm = np.stack([
        np.clip(braid_ao * 255.0, 0, 255).astype(np.uint8),
        np.clip(braid_rgh * 255.0, 0, 255).astype(np.uint8),
        np.clip(braid_met * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)
    braid_nrm = _height_to_normal_rgb(braid_h, strength=3.4)
    p_bo = tex_dir / "cable_braid_orm.png"
    p_bn = tex_dir / "cable_braid_normal.png"
    Image.fromarray(braid_orm, mode="RGB").save(p_bo, optimize=True)
    Image.fromarray(braid_nrm, mode="RGB").save(p_bn, optimize=True)
    paths["cable_braid_orm"] = str(p_bo)
    paths["cable_braid_normal"] = str(p_bn)

    # 5x. Printed Heat-Shrink Cable ID Sleeve Label (512x256)
    img_cl = Image.new("RGB", (512, 256), (242, 212, 34))
    dcl = ImageDraw.Draw(img_cl)
    dcl.rectangle([0, 0, 512, 26], fill=(22, 26, 32))
    dcl.rectangle([0, 230, 512, 256], fill=(22, 26, 32))
    dcl.text((22, 46), "SAS4-MP  JBOD <-> PVE1/2", fill=(16, 18, 22), font=_get_font(ImageFont, 32, mono=True))
    dcl.text((22, 108), "TRUE 2N  FEED-A / FEED-B", fill=(142, 18, 22), font=_get_font(ImageFont, 30, mono=True))
    dcl.text((22, 168), "25GbE SFP28  •  OOB IPMI", fill=(14, 52, 118), font=_get_font(ImageFont, 28, mono=True))
    p_cl = tex_dir / "cable_labels.png"
    img_cl.save(p_cl, optimize=True)
    paths["cable_labels"] = str(p_cl)

    return paths


def generate_all_pbr_textures(tex_dir: Path | str = "/content/sm_build/textures") -> dict[str, str]:
    """Generate the full v2 photorealistic PBR texture suite (ORM + Normal + Albedo <=2048px) and return {key: filepath}."""
    tex_dir = Path(tex_dir)
    tex_dir.mkdir(parents=True, exist_ok=True)
    Image, ImageDraw, ImageFilter, ImageFont = _ensure_pil()
    if Image is None:
        return {}

    out: dict[str, str] = {}
    out.update(_gen_brushed_aluminum(tex_dir, Image))
    out.update(_gen_secc_galvanized(tex_dir, Image))
    out.update(_gen_powder_coat_black(tex_dir, Image))
    out.update(_gen_hex_perforation(tex_dir, Image))
    out.update(_gen_h13ssw_pcb(tex_dir, Image, ImageDraw, ImageFilter, ImageFont))
    out.update(_gen_decals(tex_dir, Image, ImageDraw, ImageFont))
    return out
