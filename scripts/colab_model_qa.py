#!/usr/bin/env python3
"""Independent Colab Model, Sister-Gear & Media QA Suite (v1.3.0) for roshak15/supermicro-proxmox-rack-3d.

Runs EXCLUSIVELY inside Google Colab (Blender 4.5 LTS) via scripts/colab_task.py.
Validates:
  1. Main GLB assets/supermicro_rack_as1115cs.glb (SHA256 verified):
     - Khronos glTF-Validator (0 real errors, 0 real warnings, 0 MESH_PRIMITIVE_GENERATED_TANGENT_SPACE)
     - <= 10.0 MB, <= 300k tris, ALL-UASTC KTX2 <= 2048px, EXT_meshopt_compression, 0 KHR_materials_transmission,
       100% MikkTSpace TANGENT on textured primitives
     - All 76 unique named hierarchy nodes (PVE1_SlideRoot + 25 canonical spec components + JBOD_Top_Cover +
       Rack_Blanking_U17 + 10 SM_NVMe_Bay_* + 12 JBOD_LFF_Slot_* + 9 deep WD_SN861_* + 10 deep WD_HC590_* +
       7 hideable Cables_* layers)
     - 6/6 dedicated SM_LED_* materials, 25/25 spec +/-2.0 mm compliance, 11/11 BOM checks,
       Frame 20 slide-out (630.0 mm) & Frame 60 exploded 0 overlaps
  2. All 4 sister-project GLBs (assets/gear/mikrotik_ccr2216.glb, mikrotik_crs518.glb,
     fortigate_200g.glb, paloalto_pa3410.glb) against docs/gear_alignment.json:
     - Valid glTF 2.0, 0 KHR_materials_transmission, Khronos gltf_validator 0 errors,
       placed AABB fits cleanly in U18/U17/U16 within 482.6 mm rack width
  3. Media: 4x FullHD PNG + 4x FullHD q=90 WebP (<= 1.2 MB combined) + 2x H.264 yuv420p faststart MP4s.

Outputs ONE compact JSON report: <job_dir>/qa_model_report.json
"""

import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path
from typing import Any

import bpy
from mathutils import Vector

T0 = time.time()

# Resolve Colab job output directory served at /files/<job_id>/
_LAST_ARG = sys.argv[-1] if len(sys.argv) > 1 else ""
if _LAST_ARG and os.path.isdir(_LAST_ARG):
    JOB_DIR = Path(_LAST_ARG)
elif _LAST_ARG and os.path.dirname(_LAST_ARG):
    JOB_DIR = Path(os.path.dirname(_LAST_ARG))
else:
    JOB_DIR = Path("/content/sm_qa/out")
JOB_DIR.mkdir(parents=True, exist_ok=True)

QA_DIR = Path("/content/sm_qa")
BUILD_DIR = Path("/content/sm_build")
MIRROR_DIR = Path("/content/sm_repo_mirror")
TOOLS_DIR = Path("/content/tools")

EXPECTED_LED_MATERIALS = [
    "SM_LED_Power_Green",
    "SM_LED_UID_Blue",
    "SM_LED_NVMe_Act",
    "SM_LED_PSU_OK",
    "SM_LED_NIC_Link",
    "SM_LED_Drive_Fault_Red",
]

EXPECTED_STRUCTURAL_SUB_NODES = [
    "JBOD_Top_Cover",
    "Rack_Blanking_U17",
]
EXPECTED_NVME_BAY_NODES = [f"SM_NVMe_Bay_{i}" for i in range(10)]
EXPECTED_WD_SN861_NODES = [
    "WD_SN861_BaseTray",
    "WD_SN861_Caddy",
    "WD_SN861_Controller_IHS",
    "WD_SN861_NAND_Cutaway",
    "WD_SN861_PCB_Core",
    "WD_SN861_PLP_Bank",
    "WD_SN861_Screws_4x",
    "WD_SN861_TIM_Pads",
    "WD_SN861_TopCover",
]
EXPECTED_JBOD_SLOT_NODES = [f"JBOD_LFF_Slot_{i}" for i in range(12)]
EXPECTED_WD_HC590_NODES = [
    "WD_HC590_Bottom_PCB",
    "WD_HC590_Caddy",
    "WD_HC590_HDA_BaseDeck",
    "WD_HC590_HSA_Actuator",
    "WD_HC590_HelioCover",
    "WD_HC590_ParkingRamp",
    "WD_HC590_PlatterStack_10x",
    "WD_HC590_Spindle_Clamp",
    "WD_HC590_TopPlatter_Single",
    "WD_HC590_VCM_TopMagnet",
]
EXPECTED_CABLE_LAYER_NODES = [
    "Cables_DAC_25G_100G",
    "Cables_OOB_IPMI_Rear",
    "Cables_Patchcords_Front",
    "Cables_Power_2N_PE",
    "Cables_SAS4_Multipath",
    "Cables_Var_MikroTik",
    "Cables_Var_NGFW",
]
EXPECTED_SUB_HIERARCHY_NODES = (
    EXPECTED_STRUCTURAL_SUB_NODES
    + EXPECTED_NVME_BAY_NODES
    + EXPECTED_WD_SN861_NODES
    + EXPECTED_JBOD_SLOT_NODES
    + EXPECTED_WD_HC590_NODES
    + EXPECTED_CABLE_LAYER_NODES
)

GLTF_VALIDATOR_URLS = [
    "https://github.com/KhronosGroup/glTF-Validator/releases/download/2.0.0-dev.3.10/gltf_validator-2.0.0-dev.3.10-linux64.tar.xz",
]


def _ensure_repo_mirror() -> Path | None:
    """Clone or fast-update the exact committed repo in Colab so QA can read SHA256-verified assets."""
    repo_url = "https://github.com/roshak15/supermicro-proxmox-rack-3d.git"
    try:
        if (MIRROR_DIR / ".git").exists():
            subprocess.run(["git", "-C", str(MIRROR_DIR), "fetch", "--depth", "1", "origin", "main"], check=True, capture_output=True, timeout=30)
            subprocess.run(["git", "-C", str(MIRROR_DIR), "reset", "--hard", "origin/main"], check=True, capture_output=True, timeout=30)
        else:
            subprocess.run(["git", "clone", "--depth", "1", repo_url, str(MIRROR_DIR)], check=True, capture_output=True, timeout=60)
        return MIRROR_DIR
    except Exception:
        return MIRROR_DIR if MIRROR_DIR.exists() else None


def _decode_glb_for_blender(glb_path: Path) -> tuple[Path, str]:
    """Decode EXT_meshopt_compression & strip KTX2 textures into a temporary GLB for Blender 4.5 import.

    Preserves all geometry vertices, node names, transforms, materials/slots, and animations 1:1.
    """
    gtf_dir = TOOLS_DIR / "gtf"
    core_pkg = gtf_dir / "node_modules" / "@gltf-transform" / "core"
    if not core_pkg.exists():
        gtf_dir.mkdir(parents=True, exist_ok=True)
        pkg_json = gtf_dir / "package.json"
        if not pkg_json.exists():
            pkg_json.write_text('{"name":"sm-gtf","private":true}\n', encoding="utf-8")
        proc_npm = subprocess.run(
            ["npm", "install", "--no-audit", "--no-fund", "--prefix", str(gtf_dir), "@gltf-transform/cli@4"],
            capture_output=True,
            text=True,
            timeout=240,
        )
        if proc_npm.returncode != 0:
            raise RuntimeError(f"npm install @gltf-transform/cli failed: {proc_npm.stderr[-600:]}")

    out_decoded = QA_DIR / "decoded_for_blender.glb"
    out_decoded.parent.mkdir(parents=True, exist_ok=True)
    decoder_js = QA_DIR / "decode_for_blender.mjs"
    decoder_js.write_text(
        """
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';

const [inPath, outPath] = process.argv.slice(2);
await MeshoptDecoder.ready;
const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(inPath);
// Strip KTX2 textures (already audited directly on original GLB) & EXT_meshopt_compression
// so Blender 4.5 imports all decoded geometry, node hierarchy, material slots & animations cleanly.
for (const tex of doc.getRoot().listTextures()) {
  tex.dispose();
}
for (const ext of doc.getRoot().listExtensionsUsed()) {
  if (ext.extensionName === 'EXT_meshopt_compression' || ext.extensionName === 'KHR_texture_basisu') {
    ext.dispose();
  }
}
await io.write(outPath, doc);
""".strip() + "\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["NODE_PATH"] = str(gtf_dir / "node_modules")
    # Run with cwd=gtf_dir so ESM resolution finds @gltf-transform/* and meshoptimizer
    proc = subprocess.run(
        ["node", str(decoder_js), str(glb_path), str(out_decoded)],
        cwd=str(gtf_dir),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0 or not out_decoded.exists():
        # Retry with script located inside gtf_dir so Node ESM resolution always resolves node_modules
        local_mjs = gtf_dir / "_qa_decode.mjs"
        local_mjs.write_text(decoder_js.read_text(encoding="utf-8"), encoding="utf-8")
        proc2 = subprocess.run(
            ["node", str(local_mjs), str(glb_path), str(out_decoded)],
            cwd=str(gtf_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc2.returncode != 0 or not out_decoded.exists():
            tail = "\n".join((proc2.stdout + "\n" + proc2.stderr).splitlines()[-30:])
            raise RuntimeError(f"Meshopt decode for Blender failed:\n{tail}")
    return out_decoded, "meshopt_decoded_via_gltf_transform"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ensure_pil():
    try:
        from PIL import Image
        return Image
    except ImportError:
        pass
    deps_dir = Path("/content/py_deps")
    if str(deps_dir) not in sys.path:
        sys.path.insert(0, str(deps_dir))
    try:
        from PIL import Image
        return Image
    except ImportError:
        pass
    for cmd in (
        [sys.executable, "-m", "pip", "install", "-q", "pillow"],
        [sys.executable, "-m", "pip", "install", "-q", "--target", str(deps_dir), "pillow"],
    ):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode == 0:
            try:
                from PIL import Image
                return Image
            except ImportError:
                pass
    return None


def _parse_glb(glb_path: Path) -> tuple[dict[str, Any], bytes, dict[str, Any]]:
    data = glb_path.read_bytes()
    if len(data) < 20:
        raise RuntimeError(f"GLB file too small ({len(data)} bytes)")
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise RuntimeError(f"Invalid GLB magic: {magic!r}")
    if version != 2:
        raise RuntimeError(f"Unsupported glTF version: {version}")
    if total_len != len(data):
        raise RuntimeError(f"GLB header length {total_len} != actual file size {len(data)}")

    offset = 12
    json_chunk = None
    bin_chunk = b""
    chunks_seen = []
    while offset + 8 <= len(data):
        c_len, c_type = struct.unpack_from("<I4s", data, offset)
        offset += 8
        c_data = data[offset : offset + c_len]
        offset += c_len
        chunks_seen.append((c_type.decode("ascii", errors="replace").strip("\x00 "), c_len))
        if c_type == b"JSON" and json_chunk is None:
            json_chunk = json.loads(c_data.decode("utf-8"))
        elif c_type == b"BIN\x00" and not bin_chunk:
            bin_chunk = c_data

    if json_chunk is None:
        raise RuntimeError("Missing JSON chunk in GLB")
    header_info = {
        "version": version,
        "total_len": total_len,
        "chunks": chunks_seen,
    }
    return json_chunk, bin_chunk, header_info


def _ensure_gltf_validator() -> tuple[Path | None, str]:
    """Locate or download official KhronosGroup glTF-Validator Linux x64 binary."""
    TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    target = TOOLS_DIR / "gltf_validator"
    if target.exists() and os.access(target, os.X_OK):
        return target, "cached"

    which_bin = shutil.which("gltf_validator")
    if which_bin:
        return Path(which_bin), "system_path"

    urls = list(GLTF_VALIDATOR_URLS)
    # Also try discovering latest release via GitHub API if hardcoded URL fails
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/KhronosGroup/glTF-Validator/releases",
            headers={"User-Agent": "supermicro-qa/1.0"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            releases = json.loads(resp.read().decode("utf-8"))
            for rel in releases[:3]:
                for asset in rel.get("assets", []):
                    name = asset.get("name", "")
                    dl_url = asset.get("browser_download_url", "")
                    if "linux" in name.lower() and dl_url and dl_url not in urls:
                        urls.append(dl_url)
    except Exception:
        pass

    last_err = ""
    for url in urls:
        archive = TOOLS_DIR / Path(url).name
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "supermicro-qa/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                archive.write_bytes(resp.read())
            with tarfile.open(archive, "r:*") as tf:
                member = None
                for m in tf.getmembers():
                    if m.isfile() and os.path.basename(m.name) == "gltf_validator":
                        member = m
                        break
                if member is None:
                    last_err = f"gltf_validator binary not found in {archive.name}"
                    continue
                src_f = tf.extractfile(member)
                if src_f is None:
                    last_err = f"Could not extract {member.name}"
                    continue
                target.write_bytes(src_f.read())
            target.chmod(0o755)
            try:
                archive.unlink()
            except Exception:
                pass
            return target, f"downloaded:{url}"
        except Exception as exc:
            last_err = str(exc)

    return None, f"download_failed:{last_err[:160]}"


def _run_gltf_validator(glb_path: Path, gltf_json: dict[str, Any], header_info: dict[str, Any]) -> dict[str, Any]:
    """Run official KhronosGroup glTF-Validator (fallback to strict structural validation only on failure)."""
    val_bin, source = _ensure_gltf_validator()
    if val_bin is not None:
        report = None
        proc = subprocess.run(
            [str(val_bin), "-o", str(glb_path)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        raw_out = proc.stdout.strip()
        if raw_out.startswith("{"):
            try:
                report = json.loads(raw_out)
            except Exception:
                report = None
        if report is None:
            # Fallback to default <stem>_report.json output mode
            rep_file = glb_path.with_name(f"{glb_path.stem}_report.json")
            if rep_file.exists():
                rep_file.unlink()
            proc2 = subprocess.run(
                [str(val_bin), str(glb_path)],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if rep_file.exists():
                report = json.loads(rep_file.read_text(encoding="utf-8"))
                try:
                    rep_file.unlink()
                except Exception:
                    pass
            elif proc2.stdout.strip().startswith("{"):
                report = json.loads(proc2.stdout.strip())

        if report is not None:
            issues = report.get("issues", {})
            msgs = issues.get("messages", [])
            images_list = gltf_json.get("images", [])

            def _is_ktx2_meshopt_compat_msg(m: dict[str, Any]) -> bool:
                code = str(m.get("code") or "")
                text = str(m.get("message") or "")
                ptr = str(m.get("pointer") or "")
                if code in ("UNSUPPORTED_EXTENSION", "VALUE_NOT_IN_LIST"):
                    return any(tok in text for tok in ("KHR_texture_basisu", "EXT_meshopt_compression", "image/ktx2"))
                if code == "IMAGE_UNRECOGNIZED_FORMAT":
                    parts = ptr.strip("/").split("/")
                    if len(parts) >= 2 and parts[0] == "images" and parts[1].isdigit():
                        idx = int(parts[1])
                        if 0 <= idx < len(images_list) and images_list[idx].get("mimeType") == "image/ktx2":
                            return True
                return False

            ext_compat_infos = []
            real_errors = []
            real_warnings = []
            tangent_warnings = 0
            for m in msgs:
                item = {"code": m.get("code"), "pointer": m.get("pointer"), "message": m.get("message")}
                sev = m.get("severity")
                if m.get("code") == "MESH_PRIMITIVE_GENERATED_TANGENT_SPACE":
                    tangent_warnings += 1
                if _is_ktx2_meshopt_compat_msg(m):
                    ext_compat_infos.append(item)
                elif sev == 0:
                    real_errors.append(item)
                elif sev == 1:
                    real_warnings.append(item)

            info = report.get("info", {})
            raw_num_errors = int(issues.get("numErrors", 0))
            raw_num_warnings = int(issues.get("numWarnings", 0))
            num_errors = len(real_errors)
            num_warnings = len(real_warnings)
            warn_code_counts: dict[str, int] = {}
            for w in real_warnings:
                c = str(w.get("code") or "UNKNOWN")
                warn_code_counts[c] = warn_code_counts.get(c, 0) + 1
            err_code_counts: dict[str, int] = {}
            for e in real_errors:
                c = str(e.get("code") or "UNKNOWN")
                err_code_counts[c] = err_code_counts.get(c, 0) + 1
            return {
                "validator": "KhronosGroup/glTF-Validator",
                "binary_source": source,
                "validator_version": report.get("validatorVersion", "unknown"),
                "returncode": proc.returncode,
                "numErrors": num_errors,
                "numWarnings": num_warnings,
                "tangent_warnings": tangent_warnings,
                "raw_numErrors": raw_num_errors,
                "raw_numWarnings": raw_num_warnings,
                "error_codes_summary": err_code_counts,
                "warning_codes_summary": warn_code_counts,
                "ext_compat_infos_count": len(ext_compat_infos),
                "ext_compat_infos_sample": ext_compat_infos[:6],
                "numInfos": int(issues.get("numInfos", 0)) + len(ext_compat_infos),
                "numHints": int(issues.get("numHints", 0)),
                "errors": real_errors[:10],
                "warnings_sample": real_warnings[:10],
                "generator": info.get("generator"),
                "gltf_version": info.get("version"),
                "extensionsUsed": info.get("extensionsUsed", []),
                "extensionsRequired": info.get("extensionsRequired", []),
                "pass": (num_errors == 0) and (num_warnings == 0) and (tangent_warnings == 0),
            }

    # Strict fallback structural validation (only if official binary unavailable)
    errors = []
    asset = gltf_json.get("asset", {})
    if asset.get("version") != "2.0":
        errors.append(f"asset.version={asset.get('version')!r} != '2.0'")
    if not gltf_json.get("scenes"):
        errors.append("Missing scenes array")
    if not gltf_json.get("nodes"):
        errors.append("Missing nodes array")
    if not gltf_json.get("meshes"):
        errors.append("Missing meshes array")
    bvs = gltf_json.get("bufferViews", [])
    bufs = gltf_json.get("buffers", [])
    bin_len = next((ln for tp, ln in header_info["chunks"] if tp == "BIN"), 0)
    for i, bv in enumerate(bvs):
        bo = int(bv.get("byteOffset", 0))
        bl = int(bv.get("byteLength", 0))
        if bo + bl > bin_len:
            errors.append(f"bufferView[{i}] out of bounds ({bo + bl} > {bin_len})")
    for i, acc in enumerate(gltf_json.get("accessors", [])):
        if "bufferView" in acc and not (0 <= acc["bufferView"] < len(bvs)):
            errors.append(f"accessor[{i}] invalid bufferView {acc['bufferView']}")
    if bufs and int(bufs[0].get("byteLength", 0)) > bin_len:
        errors.append("buffer[0].byteLength > BIN chunk length")
    return {
        "validator": "fallback_structural_gltf2",
        "binary_source": source,
        "validator_version": "internal-1.0",
        "numErrors": len(errors),
        "numWarnings": 0,
        "numInfos": 0,
        "numHints": 0,
        "errors": errors[:10],
        "warnings_sample": [],
        "generator": asset.get("generator"),
        "gltf_version": asset.get("version"),
        "extensionsUsed": gltf_json.get("extensionsUsed", []),
        "extensionsRequired": gltf_json.get("extensionsRequired", []),
        "pass": len(errors) == 0,
    }


def _read_glb_animation_times(gltf_json: dict[str, Any], bin_chunk: bytes) -> dict[str, Any]:
    """Decode animation sampler input timestamps directly from GLB binary buffer."""
    anims = gltf_json.get("animations", [])
    accessors = gltf_json.get("accessors", [])
    buffer_views = gltf_json.get("bufferViews", [])
    all_times: list[float] = []
    anim_summaries = []

    for anim in anims:
        t_min, t_max = None, None
        for sampler in anim.get("samplers", []):
            acc_idx = sampler.get("input")
            if acc_idx is None or acc_idx >= len(accessors):
                continue
            acc = accessors[acc_idx]
            if acc.get("min") and acc.get("max"):
                a_min = float(acc["min"][0])
                a_max = float(acc["max"][0])
                t_min = a_min if t_min is None else min(t_min, a_min)
                t_max = a_max if t_max is None else max(t_max, a_max)
            bv_idx = acc.get("bufferView")
            if bv_idx is not None and bv_idx < len(buffer_views) and acc.get("componentType") == 5126:
                bv = buffer_views[bv_idx]
                start = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
                cnt = int(acc.get("count", 0))
                if start + cnt * 4 <= len(bin_chunk):
                    vals = struct.unpack_from(f"<{cnt}f", bin_chunk, start)
                    all_times.extend(vals)
        anim_summaries.append({
            "name": anim.get("name", ""),
            "channels": len(anim.get("channels", [])),
            "samplers": len(anim.get("samplers", [])),
            "t_min_sec": round(t_min, 4) if t_min is not None else None,
            "t_max_sec": round(t_max, 4) if t_max is not None else None,
        })

    return {
        "animations_count": len(anims),
        "total_channels": sum(a["channels"] for a in anim_summaries),
        "t_min_sec": round(min(all_times), 4) if all_times else None,
        "t_max_sec": round(max(all_times), 4) if all_times else None,
        "animations": anim_summaries,
    }


def _inspect_glb_textures(gltf_json: dict[str, Any], bin_chunk: bytes, Image) -> dict[str, Any]:
    """Decode every embedded GLB image directly from BIN chunk (KTX2/UASTC DFD + dims) to verify ALL-UASTC <= 2048px."""
    images = gltf_json.get("images", [])
    bvs = gltf_json.get("bufferViews", [])
    details = []
    max_px = 0
    max_dims = [0, 0]
    formats = set()
    ktx2_count = 0
    uastc_count = 0
    non_ktx2 = []
    non_uastc = []

    for idx, im in enumerate(images):
        bv_idx = im.get("bufferView")
        mime = im.get("mimeType", "")
        name = im.get("name") or f"image_{idx}"
        w, h, fmt, size_bytes = 0, 0, "unknown", 0
        ktx2_codec = None
        supercomp = None
        if bv_idx is not None and bv_idx < len(bvs):
            bv = bvs[bv_idx]
            start = int(bv.get("byteOffset", 0))
            length = int(bv.get("byteLength", 0))
            raw = bin_chunk[start : start + length]
            size_bytes = len(raw)
            if len(raw) >= 80 and raw[:12] == b"\xabKTX 20\xbb\r\n\x1a\n":
                # KTX2 header fields starting at byte 12:
                # vkFormat, typeSize, pixelWidth, pixelHeight, pixelDepth, layerCount,
                # faceCount, levelCount, supercompressionScheme, dfdByteOffset, dfdByteLength
                _vkf, _ts, w, h, _pd, _lc, _fc, _lv, sc, dfd_off, _dfd_len = struct.unpack_from("<11I", raw, 12)
                fmt = "KTX2"
                supercomp = int(sc)
                # KTX2 DFD basic descriptor block: byte offset dfd_off + 4 + 8 = dfd_off + 12 is colorModel
                # 166 (0xA6) = KHR_DF_MODEL_UASTC, 163 (0xA3) = KHR_DF_MODEL_ETC1S
                cm = raw[dfd_off + 12] if dfd_off + 13 <= len(raw) else -1
                if cm == 166:
                    ktx2_codec = "UASTC"
                elif cm == 163:
                    ktx2_codec = "ETC1S"
                else:
                    ktx2_codec = f"DFD_MODEL_{cm}"
            elif raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
                w, h = struct.unpack_from(">II", raw, 16)
                fmt = "PNG"
            elif Image is not None and raw:
                try:
                    with Image.open(io.BytesIO(raw)) as pil_im:
                        w, h = pil_im.size
                        fmt = str(pil_im.format or mime)
                except Exception:
                    fmt = mime or "unknown"
        if mime == "image/ktx2" and fmt == "KTX2":
            ktx2_count += 1
            if ktx2_codec == "UASTC":
                uastc_count += 1
            else:
                non_uastc.append({"name": name, "codec": ktx2_codec, "supercompression": supercomp})
        else:
            non_ktx2.append({"name": name, "mime": mime, "format": fmt})
            non_uastc.append({"name": name, "codec": fmt, "supercompression": supercomp})
        formats.add(fmt)
        if max(w, h) > max_px:
            max_px = max(w, h)
            max_dims = [w, h]
        details.append({
            "name": name,
            "width": w,
            "height": h,
            "format": fmt,
            "ktx2_codec": ktx2_codec,
            "supercompression": supercomp,
            "mime": mime,
            "kb": round(size_bytes / 1024.0, 2),
        })

    return {
        "count": len(details),
        "ktx2_count": ktx2_count,
        "uastc_count": uastc_count,
        "all_ktx2": len(details) > 0 and ktx2_count == len(details) and len(non_ktx2) == 0,
        "all_uastc": len(details) > 0 and uastc_count == len(details) and len(non_uastc) == 0,
        "non_ktx2": non_ktx2,
        "non_uastc": non_uastc,
        "max_texture_px": max_px,
        "max_texture_dims": max_dims,
        "formats": sorted(formats),
        "textures": details,
    }


def _collect_action_frames(obj) -> tuple[float | None, float | None]:
    """Extract min/max keyframe numbers from an object's action or NLA strips (Blender 4.5 compatible)."""
    frames: list[float] = []

    def _harvest_action(act):
        if act is None:
            return
        if hasattr(act, "frame_range"):
            fr = act.frame_range
            if fr[1] > fr[0]:
                frames.extend([float(fr[0]), float(fr[1])])
        if hasattr(act, "fcurves") and act.fcurves:
            for fc in act.fcurves:
                for kp in fc.keyframe_points:
                    frames.append(float(kp.co[0]))
        elif hasattr(act, "layers"):
            for layer in act.layers:
                for strip in getattr(layer, "strips", []):
                    for cb in getattr(strip, "channelbags", []):
                        for fc in getattr(cb, "fcurves", []):
                            for kp in fc.keyframe_points:
                                frames.append(float(kp.co[0]))

    ad = obj.animation_data
    if ad:
        _harvest_action(ad.action)
        for trk in ad.nla_tracks:
            for st in trk.strips:
                frames.extend([float(st.frame_start), float(st.frame_end)])
                _harvest_action(st.action)

    if not frames:
        return None, None
    return min(frames), max(frames)


def _collect_own_meshes(obj, stop_names: set[str] | None = None) -> list[Any]:
    """Collect MESH objects belonging to obj (handles both direct MESH nodes and quantized EMPTY->MESH wrappers)."""
    if obj is None:
        return []
    out: list[Any] = []
    if obj.type == "MESH" and obj.data and obj.data.vertices:
        out.append(obj)
    for ch in obj.children:
        if stop_names and ch.name in stop_names:
            continue
        out.extend(_collect_own_meshes(ch, stop_names))
    return out


def _mesh_verts_bbox_mm(
    obj,
    ref_inv_matrix=None,
    stop_names: set[str] | None = None,
) -> tuple[list[float], list[float], tuple[float, float, float, float, float, float]]:
    """Compute exact vertex-level AABB in millimeters in ref frame (supports direct MESH & wrapper hierarchies)."""
    mesh_objs = _collect_own_meshes(obj, stop_names=stop_names)
    if not mesh_objs:
        return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    xs, ys, zs = [], [], []
    for mo in mesh_objs:
        mw = mo.matrix_world
        mat = (ref_inv_matrix @ mw) if ref_inv_matrix is not None else mw
        for v in mo.data.vertices:
            p = (mat @ v.co) * 1000.0
            xs.append(p.x)
            ys.append(p.y)
            zs.append(p.z)

    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    z0, z1 = min(zs), max(zs)
    dims = [round(x1 - x0, 2), round(y1 - y0, 2), round(z1 - z0, 2)]
    center = [round((x0 + x1) * 0.5, 2), round((y0 + y1) * 0.5, 2), round((z0 + z1) * 0.5, 2)]
    return dims, center, (x0, x1, y0, y1, z0, z1)


def _cluster_material_polygons_mm(
    obj,
    ref_inv_matrix,
    mat_prefix: str | tuple[str, ...],
    gap_mm: float = 0.6,
    z_min_mm: float | None = None,
    z_max_mm: float | None = None,
    x_min_mm: float | None = None,
    x_max_mm: float | None = None,
    y_min_mm: float | None = None,
    y_max_mm: float | None = None,
) -> list[dict[str, Any]]:
    """Geometrically cluster polygons of a given material prefix(es) in ref-frame mm into distinct 3D sub-parts."""
    mesh_objs = _collect_own_meshes(obj)
    if not mesh_objs:
        return []
    prefixes = (mat_prefix,) if isinstance(mat_prefix, str) else tuple(mat_prefix)

    # Collect per-polygon AABBs matching material & optional spatial box filter across all owned meshes
    poly_boxes: list[tuple[float, float, float, float, float, float]] = []
    for mo in mesh_objs:
        mesh = mo.data
        if not mesh or not mesh.polygons:
            continue
        mat_slots = mo.material_slots
        valid_mat_indices = {
            i
            for i, sl in enumerate(mat_slots)
            if sl.material and any(sl.material.name.startswith(pfx) for pfx in prefixes)
        }
        if not valid_mat_indices:
            continue
        mat = (ref_inv_matrix @ mo.matrix_world) if ref_inv_matrix is not None else mo.matrix_world
        verts_mm = [(mat @ v.co) * 1000.0 for v in mesh.vertices]

        for poly in mesh.polygons:
            if poly.material_index not in valid_mat_indices:
                continue
            pts = [verts_mm[vi] for vi in poly.vertices]
            x0 = min(p.x for p in pts)
            x1 = max(p.x for p in pts)
            y0 = min(p.y for p in pts)
            y1 = max(p.y for p in pts)
            z0 = min(p.z for p in pts)
            z1 = max(p.z for p in pts)
            cx, cy, cz = (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5
            if z_min_mm is not None and cz < z_min_mm:
                continue
            if z_max_mm is not None and cz > z_max_mm:
                continue
            if x_min_mm is not None and cx < x_min_mm:
                continue
            if x_max_mm is not None and cx > x_max_mm:
                continue
            if y_min_mm is not None and cy < y_min_mm:
                continue
            if y_max_mm is not None and cy > y_max_mm:
                continue
            poly_boxes.append((x0, x1, y0, y1, z0, z1))

    if not poly_boxes:
        return []

    # Union-Find merging polygon AABBs within gap_mm
    n = len(poly_boxes)
    parent = list(range(n))

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for i in range(n):
        ax0, ax1, ay0, ay1, az0, az1 = poly_boxes[i]
        for j in range(i + 1, n):
            bx0, bx1, by0, by1, bz0, bz1 = poly_boxes[j]
            if (
                ax0 - gap_mm <= bx1 and ax1 + gap_mm >= bx0
                and ay0 - gap_mm <= by1 and ay1 + gap_mm >= by0
                and az0 - gap_mm <= bz1 and az1 + gap_mm >= bz0
            ):
                union(i, j)

    groups: dict[int, list[tuple[float, float, float, float, float, float]]] = {}
    for i, box in enumerate(poly_boxes):
        groups.setdefault(find(i), []).append(box)

    clusters = []
    for boxes in groups.values():
        x0 = min(b[0] for b in boxes)
        x1 = max(b[1] for b in boxes)
        y0 = min(b[2] for b in boxes)
        y1 = max(b[3] for b in boxes)
        z0 = min(b[4] for b in boxes)
        z1 = max(b[5] for b in boxes)
        clusters.append({
            "center_mm": [round((x0 + x1) * 0.5, 1), round((y0 + y1) * 0.5, 1), round((z0 + z1) * 0.5, 1)],
            "size_mm": [round(x1 - x0, 1), round(y1 - y0, 1), round(z1 - z0, 1)],
            "polys": len(boxes),
        })
    clusters.sort(key=lambda c: (c["center_mm"][0], c["center_mm"][1], c["center_mm"][2]))
    return clusters


def _check_bom_counts(pve1_inv) -> dict[str, Any]:
    """Independently verify all 11 required BOM counts directly from decoded GLB meshes."""
    checks: dict[str, dict[str, Any]] = {}

    def _get(name: str):
        return bpy.data.objects.get(name)

    # 1. 10x NVMe bays (10 individual SM_NVMe_Bay_0..9 nodes + red latches + WD SN861/NVMe labels)
    o_nvme = _get("SM_NVMe_Caddies_10x")
    c_latches = _cluster_material_polygons_mm(o_nvme, pve1_inv, "Mat_Caddy_Red", gap_mm=0.8) if o_nvme else []
    c_labels = _cluster_material_polygons_mm(o_nvme, pve1_inv, ("Mat_WD_SN861_Label", "Mat_NVMe_Label"), gap_mm=0.8) if o_nvme else []
    nvme_bay_nodes = [n for n in EXPECTED_NVME_BAY_NODES if _get(n) is not None]
    checks["nvme_bays_10x"] = {
        "expected": 10,
        "actual": len(c_latches),
        "secondary_check": {"nvme_ssd_labels": len(c_labels), "individual_bay_nodes": len(nvme_bay_nodes)},
        "pass": len(c_latches) == 10 and len(c_labels) == 10 and len(nvme_bay_nodes) == 10,
    }

    # 2. 6x 4cm counter-rotating fans (blue pull tabs + PWM leads)
    o_fans = _get("SM_Fan_Wall_6x")
    c_fan_tabs = _cluster_material_polygons_mm(o_fans, pve1_inv, "Mat_Supermicro_Blue", gap_mm=1.0) if o_fans else []
    c_fan_leads = _cluster_material_polygons_mm(o_fans, pve1_inv, "Mat_Cable_MCIO", gap_mm=1.5) if o_fans else []
    checks["fans_6x"] = {
        "expected": 6,
        "actual": len(c_fan_tabs),
        "secondary_check": {"pwm_leads": len(c_fan_leads)},
        "pass": len(c_fan_tabs) == 6 and len(c_fan_leads) == 6,
    }

    # 3. 12x DDR5 ECC RDIMMs (gold contact fingers + black RDIMM bodies, 6 left + 6 right)
    o_dimm = _get("SM_DDR5_DIMMs_12x")
    c_gold = _cluster_material_polygons_mm(o_dimm, pve1_inv, "Mat_Gold_Contact", gap_mm=0.5) if o_dimm else []
    c_pcb = _cluster_material_polygons_mm(o_dimm, pve1_inv, "Mat_PCB_Black", gap_mm=0.5) if o_dimm else []
    left_bank = sum(1 for c in c_gold if c["center_mm"][0] < -56.0)
    right_bank = sum(1 for c in c_gold if c["center_mm"][0] > -56.0)
    checks["ddr5_dimms_12x"] = {
        "expected": 12,
        "actual": len(c_gold),
        "secondary_check": {"rdimm_bodies": len(c_pcb), "left_bank_AF": left_bank, "right_bank_GL": right_bank},
        "pass": len(c_gold) == 12 and len(c_pcb) == 12 and left_bank == 6 and right_bank == 6,
    }

    # 4. 2x M.2 Boot NVMe SSDs (black M.2 PCBs + blue tool-less retaining pins)
    o_m2 = _get("SM_M2_Boot_SSDs_2x")
    c_m2_pcb = _cluster_material_polygons_mm(o_m2, pve1_inv, "Mat_PCB_Black", gap_mm=1.0) if o_m2 else []
    c_m2_pin = _cluster_material_polygons_mm(o_m2, pve1_inv, "Mat_Supermicro_Blue", gap_mm=1.0) if o_m2 else []
    checks["m2_boot_ssds_2x"] = {
        "expected": 2,
        "actual": len(c_m2_pcb),
        "secondary_check": {"retaining_pins": len(c_m2_pin)},
        "pass": len(c_m2_pcb) == 2 and len(c_m2_pin) == 2,
    }

    # 5. 2x 860W Redundant Hot-Swap PSUs (green release latches + PSU spec labels)
    o_psu = _get("SM_PSU_Redundant_2x")
    c_psu_latch = _cluster_material_polygons_mm(o_psu, pve1_inv, "Mat_PSU_Green_Latch", gap_mm=1.0) if o_psu else []
    c_psu_label = _cluster_material_polygons_mm(o_psu, pve1_inv, "Mat_PSU_Label", gap_mm=0.6) if o_psu else []
    checks["psu_2x"] = {
        "expected": 2,
        "actual": len(c_psu_latch),
        "secondary_check": {"psu_labels": len(c_psu_label)},
        "pass": len(c_psu_latch) == 2 and len(c_psu_label) == 2,
    }

    # 6. 2x PCIe 5.0 x16 Risers (vertical green riser PCBs + blue pull tabs inside SM_PCIe_AIOM_Networking)
    o_io = _get("SM_PCIe_AIOM_Networking")
    c_riser_pcb = _cluster_material_polygons_mm(o_io, pve1_inv, "Mat_PCB_Green", gap_mm=1.0) if o_io else []
    c_riser_tab = _cluster_material_polygons_mm(o_io, pve1_inv, "Mat_Supermicro_Blue", gap_mm=1.0) if o_io else []
    checks["pcie_risers_2x"] = {
        "expected": 2,
        "actual": len(c_riser_pcb),
        "secondary_check": {"riser_pull_tabs": len(c_riser_tab)},
        "pass": len(c_riser_pcb) == 2 and len(c_riser_tab) == 2,
    }

    # 7. 2x OCP 3.0 AIOM modules (low-Z gold card-edge fingers + SM_LED_NIC_Link LED groups inside SM_PCIe_AIOM_Networking)
    c_aiom_gold = _cluster_material_polygons_mm(o_io, pve1_inv, "Mat_Gold_Contact", gap_mm=1.0, z_max_mm=18.0) if o_io else []
    c_aiom_nic = _cluster_material_polygons_mm(o_io, pve1_inv, ("SM_LED_NIC_Link", "Mat_LED_Cyan"), gap_mm=30.0) if o_io else []
    checks["aiom_ocp3_2x"] = {
        "expected": 2,
        "actual": len(c_aiom_gold),
        "secondary_check": {"aiom_sfp28_led_groups": len(c_aiom_nic)},
        "pass": len(c_aiom_gold) == 2 and len(c_aiom_nic) == 2,
    }

    # 8. 1x AMD EPYC SP5 CPU (IHS top decal + green organic substrate inside SM_CPU_EPYC_SP5)
    o_cpu = _get("SM_CPU_EPYC_SP5")
    c_cpu_ihs = _cluster_material_polygons_mm(o_cpu, pve1_inv, "Mat_EPYC_IHS", gap_mm=1.0) if o_cpu else []
    c_cpu_sub = _cluster_material_polygons_mm(o_cpu, pve1_inv, "Mat_PCB_Green", gap_mm=1.0) if o_cpu else []
    checks["cpu_sp5_1x"] = {
        "expected": 1,
        "actual": len(c_cpu_ihs),
        "secondary_check": {"substrate_count": len(c_cpu_sub)},
        "pass": len(c_cpu_ihs) == 1 and len(c_cpu_sub) == 1,
    }

    # 9. 1x ASPEED AST2600 BMC & Rear I/O (AST2600 silicon IC at center [-56, 512], VGA blue port, SM_LED_UID_Blue LED)
    o_bmc = _get("SM_BMC_AST2600_IO")
    c_ast2600 = (
        _cluster_material_polygons_mm(
            o_bmc, pve1_inv, "Mat_Silicon_IC", gap_mm=1.0,
            x_min_mm=-72.0, x_max_mm=-40.0, y_min_mm=496.0, y_max_mm=528.0,
        )
        if o_bmc
        else []
    )
    c_vga = _cluster_material_polygons_mm(o_bmc, pve1_inv, "Mat_VGA_Blue", gap_mm=1.0) if o_bmc else []
    c_uid = _cluster_material_polygons_mm(o_bmc, pve1_inv, ("SM_LED_UID_Blue", "Mat_LED_Blue"), gap_mm=1.0) if o_bmc else []
    checks["bmc_ast2600_1x"] = {
        "expected": 1,
        "actual": len(c_ast2600),
        "secondary_check": {"vga_port": len(c_vga), "uid_led": len(c_uid)},
        "pass": len(c_ast2600) == 1 and len(c_vga) == 1 and len(c_uid) == 1,
    }

    # 10. 6x Structured Rack Cable Families (2N Power Black/Blue + Dual SAS4 Violet + 2x 25GbE DAC + CAT6A IPMI)
    o_cab = _get("Rack_Cabling")
    cable_mats = (
        "Mat_Cable_Power_Black",
        "Mat_Cable_Power_Blue",
        "Mat_Cable_DAC_Cyan",
        "Mat_Cable_DAC_Amber",
        "Mat_Cable_IPMI_Yellow",
        "Mat_Cable_SAS4_Violet",
    )
    cable_counts = {
        m: len(_cluster_material_polygons_mm(o_cab, None, m, gap_mm=4.0)) if o_cab else 0
        for m in cable_mats
    }
    cables_present = sum(1 for v in cable_counts.values() if v >= 1)
    checks["rack_cabling_6x"] = {
        "expected": 6,
        "actual": cables_present,
        "secondary_check": cable_counts,
        "pass": cables_present == 6,
    }

    # 11. 12x JBOD 3.5" LFF SAS4 Bays (12 individual JBOD_LFF_Slot_0..11 nodes + WD HC590 labels + red latches)
    o_jbod = _get("Rack_JBOD_2U_12Bay")
    jbod_slot_nodes = [n for n in EXPECTED_JBOD_SLOT_NODES if _get(n) is not None]
    c_jbod_labels = _cluster_material_polygons_mm(o_jbod, None, "Mat_WD_HC590_Label", gap_mm=0.8) if o_jbod else []
    c_jbod_latches = _cluster_material_polygons_mm(o_jbod, None, "Mat_Caddy_Red", gap_mm=0.8) if o_jbod else []
    checks["jbod_lff_bays_12x"] = {
        "expected": 12,
        "actual": len(jbod_slot_nodes),
        "secondary_check": {"hc590_labels": len(c_jbod_labels), "lff_red_latches": len(c_jbod_latches)},
        "pass": len(jbod_slot_nodes) == 12 and len(c_jbod_labels) == 12 and len(c_jbod_latches) == 12,
    }

    all_pass = all(v["pass"] for v in checks.values())
    return {"pass": all_pass, "items": checks}


def _check_mp4_faststart(mp4_path: Path) -> dict[str, Any]:
    """Parse ISO BMFF top-level boxes to verify moov atom exists BEFORE mdat (true faststart)."""
    file_size = mp4_path.stat().st_size
    atoms: list[tuple[str, int, int]] = []
    moov_offset = None
    mdat_offset = None
    with mp4_path.open("rb") as f:
        pos = 0
        while pos + 8 <= file_size:
            f.seek(pos)
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            size, box_type_b = struct.unpack(">I4s", hdr)
            box_type = box_type_b.decode("ascii", errors="replace")
            if size == 1:
                ext = f.read(8)
                if len(ext) < 8:
                    break
                size = struct.unpack(">Q", ext)[0]
            elif size == 0:
                size = file_size - pos
            if size < 8:
                break
            atoms.append((box_type, pos, size))
            if box_type == "moov" and moov_offset is None:
                moov_offset = pos
            elif box_type == "mdat" and mdat_offset is None:
                mdat_offset = pos
            pos += size

    faststart = (moov_offset is not None) and (mdat_offset is not None) and (moov_offset < mdat_offset)
    return {
        "top_level_atoms": [a[0] for a in atoms],
        "moov_offset": moov_offset,
        "mdat_offset": mdat_offset,
        "faststart": faststart,
    }


def _locate_media_file(filename: str, expected_hash: str | None) -> tuple[Path | None, str | None, bool]:
    candidates = [
        QA_DIR / filename,
        MIRROR_DIR / "assets" / filename,
        BUILD_DIR / filename,
        BUILD_DIR / "renders" / filename,
    ]
    found_path = None
    found_hash = None
    for cand in candidates:
        if cand.exists():
            h = _sha256(cand)
            if expected_hash is None or h == expected_hash:
                return cand, h, True
            found_path, found_hash = cand, h
    return found_path, found_hash, False


def _validate_media(expected_hashes: dict[str, str], Image) -> dict[str, Any]:
    """Validate 2x MP4 videos via ffprobe + ISO BMFF parser, 4x 1080p PNGs & 4x 1080p WebPs (combined <= 1.2 MB)."""
    mp4_files = ["turntable_360.mp4", "proxmox_supermicro_showcase.mp4"]
    png_files = [
        "render_rack_overview.png",
        "render_server_assembled.png",
        "render_server_exploded.png",
        "render_proxmox_vms.png",
    ]
    webp_files = [
        "render_rack_overview.webp",
        "render_server_assembled.webp",
        "render_server_exploded.webp",
        "render_proxmox_vms.webp",
    ]

    ffprobe_bin = shutil.which("ffprobe")
    mp4_results: dict[str, Any] = {}
    png_results: dict[str, Any] = {}
    webp_results: dict[str, Any] = {}
    failures: list[str] = []

    for fname in mp4_files:
        exp_h = expected_hashes.get(fname)
        path, act_h, hash_ok = _locate_media_file(fname, exp_h)
        if path is None or not path.exists():
            mp4_results[fname] = {"present_in_colab": False, "sha256_match": False, "pass": False}
            failures.append(f"MP4 missing in Colab: {fname}")
            continue

        size_bytes = path.stat().st_size
        size_mb = round(size_bytes / (1024.0 * 1024.0), 3)
        atom_info = _check_mp4_faststart(path)

        codec = None
        pix_fmt = None
        width = None
        height = None
        duration = 0.0
        fps_str = None
        if ffprobe_bin:
            proc = subprocess.run(
                [ffprobe_bin, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                probe = json.loads(proc.stdout)
                vstreams = [s for s in probe.get("streams", []) if s.get("codec_type") == "video"]
                if vstreams:
                    vs = vstreams[0]
                    codec = vs.get("codec_name")
                    pix_fmt = vs.get("pix_fmt")
                    width = vs.get("width")
                    height = vs.get("height")
                    fps_str = vs.get("r_frame_rate") or vs.get("avg_frame_rate")
                    if vs.get("duration"):
                        duration = float(vs["duration"])
                fmt_dur = probe.get("format", {}).get("duration")
                if fmt_dur:
                    duration = max(duration, float(fmt_dur))

        ok = (
            hash_ok
            and codec == "h264"
            and pix_fmt == "yuv420p"
            and atom_info["faststart"]
            and duration > 0.0
            and size_mb <= 15.0
        )
        mp4_results[fname] = {
            "path": str(path),
            "sha256": act_h,
            "sha256_match": hash_ok,
            "size_mb": size_mb,
            "codec": codec,
            "pix_fmt": pix_fmt,
            "resolution": [width, height],
            "fps": fps_str,
            "duration_sec": round(duration, 3),
            "faststart": atom_info["faststart"],
            "top_level_atoms": atom_info["top_level_atoms"],
            "pass": ok,
        }
        if not ok:
            failures.append(
                f"MP4 {fname} failed: hash_ok={hash_ok}, codec={codec}, pix_fmt={pix_fmt}, "
                f"faststart={atom_info['faststart']}, dur={duration:.2f}s, size={size_mb}MB"
            )

    for fname in png_files:
        exp_h = expected_hashes.get(fname)
        path, act_h, hash_ok = _locate_media_file(fname, exp_h)
        if path is None or not path.exists():
            png_results[fname] = {"present_in_colab": False, "sha256_match": False, "pass": False}
            failures.append(f"PNG missing in Colab: {fname}")
            continue

        size_kb = round(path.stat().st_size / 1024.0, 1)
        fmt = None
        w, h = 0, 0
        mode = None
        decode_ok = False
        if Image is not None:
            try:
                with Image.open(path) as im:
                    fmt = im.format
                    im.verify()
                with Image.open(path) as im2:
                    im2.load()
                    w, h = im2.size
                    mode = im2.mode
                    decode_ok = True
            except Exception:
                decode_ok = False
        else:
            raw = path.read_bytes()
            if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
                w, h = struct.unpack_from(">II", raw, 16)
                fmt = "PNG"
                decode_ok = True

        ok = hash_ok and decode_ok and fmt == "PNG" and w == 1920 and h == 1080
        png_results[fname] = {
            "path": str(path),
            "sha256": act_h,
            "sha256_match": hash_ok,
            "format": fmt,
            "resolution": [w, h],
            "mode": mode,
            "size_kb": size_kb,
            "decode_ok": decode_ok,
            "pass": ok,
        }
        if not ok:
            failures.append(
                f"PNG {fname} failed: hash_ok={hash_ok}, decode_ok={decode_ok}, fmt={fmt}, res={w}x{h}"
            )

    webp_total_bytes = 0
    for fname in webp_files:
        exp_h = expected_hashes.get(fname)
        path, act_h, hash_ok = _locate_media_file(fname, exp_h)
        if path is None or not path.exists():
            webp_results[fname] = {"present_in_colab": False, "sha256_match": False, "pass": False}
            failures.append(f"WebP missing in Colab: {fname}")
            continue

        sz_bytes = path.stat().st_size
        webp_total_bytes += sz_bytes
        size_kb = round(sz_bytes / 1024.0, 1)
        fmt = None
        w, h = 0, 0
        mode = None
        decode_ok = False
        if Image is not None:
            try:
                with Image.open(path) as im:
                    fmt = im.format
                    im.verify()
                with Image.open(path) as im2:
                    im2.load()
                    w, h = im2.size
                    mode = im2.mode
                    decode_ok = True
            except Exception:
                decode_ok = False

        ok = hash_ok and decode_ok and fmt == "WEBP" and w == 1920 and h == 1080
        webp_results[fname] = {
            "path": str(path),
            "sha256": act_h,
            "sha256_match": hash_ok,
            "format": fmt,
            "resolution": [w, h],
            "mode": mode,
            "size_kb": size_kb,
            "decode_ok": decode_ok,
            "pass": ok,
        }
        if not ok:
            failures.append(
                f"WebP {fname} failed: hash_ok={hash_ok}, decode_ok={decode_ok}, fmt={fmt}, res={w}x{h}"
            )

    webp_combined_mb = round(webp_total_bytes / (1024.0 * 1024.0), 3)
    webp_combined_pass = (len(webp_results) == 4) and (webp_combined_mb <= 1.2)
    if not webp_combined_pass:
        failures.append(f"WebP combined size {webp_combined_mb} MB > 1.2 MB limit")

    return {
        "pass": len(failures) == 0,
        "ffprobe_available": bool(ffprobe_bin),
        "pillow_available": Image is not None,
        "mp4": mp4_results,
        "png": png_results,
        "webp": webp_results,
        "webp_combined_mb": webp_combined_mb,
        "webp_combined_limit_mb": 1.2,
        "webp_combined_pass": webp_combined_pass,
        "failures": failures,
    }


def _validate_sister_gear(gear_align: dict[str, Any], expected_hashes: dict[str, str]) -> dict[str, Any]:
    """Validate all 4 sister-project network GLBs against docs/gear_alignment.json & Khronos gltf_validator."""
    rack_ear_w = float(gear_align.get("rack_ear_width_mm", 482.6))
    u_pitch = float(gear_align.get("u_pitch_mm", 44.45))
    u1_bottom_z = 100.0
    gear_entries = gear_align.get("gear", {})
    per_gear: dict[str, Any] = {}
    failures: list[str] = []

    for gid, cfg in gear_entries.items():
        rel_glb = cfg["glb_file"]
        fname = Path(rel_glb).name
        exp_h = expected_hashes.get(rel_glb) or expected_hashes.get(fname)
        candidates = [
            QA_DIR / fname,
            MIRROR_DIR / rel_glb,
            BUILD_DIR / "gear" / fname,
            BUILD_DIR / fname,
        ]
        gpath = None
        act_h = None
        hash_ok = False
        for c in candidates:
            if c.exists():
                h = _sha256(c)
                if exp_h is None or h == exp_h:
                    gpath, act_h, hash_ok = c, h, True
                    break
                gpath, act_h = c, h

        if gpath is None or not gpath.exists():
            per_gear[gid] = {"present": False, "pass": False}
            failures.append(f"Sister gear GLB missing: {rel_glb}")
            continue

        sz_mb = round(gpath.stat().st_size / (1024.0 * 1024.0), 3)
        gjson, _gbin, ghdr = _parse_glb(gpath)
        gltf_ver = str(gjson.get("asset", {}).get("version", ""))
        ext_used = gjson.get("extensionsUsed", [])
        trans_mats = [
            m.get("name", f"mat_{i}")
            for i, m in enumerate(gjson.get("materials", []))
            if "KHR_materials_transmission" in m.get("extensions", {})
        ]
        trans_cnt = len(trans_mats) + (1 if ("KHR_materials_transmission" in ext_used and not trans_mats) else 0)
        val = _run_gltf_validator(gpath, gjson, ghdr)
        val_zero_err = val.get("numErrors", 1) == 0

        # Verify placed AABB fits cleanly in assigned U18 / U17 / U16 slot within 482.6 mm rack width
        u_slot = int(cfg["u_slot"])
        expected_z_bot = round(u1_bottom_z + (u_slot - 1) * u_pitch, 2)
        aabb = cfg.get("placed_aabb_bl_mm", {})
        amin = aabb.get("min", [0, 0, 0])
        amax = aabb.get("max", [0, 0, 0])
        placed_w = round(float(amax[0]) - float(amin[0]), 2)
        placed_d = round(float(amax[1]) - float(amin[1]), 2)
        placed_h = round(float(amax[2]) - float(amin[2]), 2)
        z_bot_err = round(abs(float(amin[2]) - expected_z_bot), 2)
        width_ok = (placed_w <= rack_ear_w + 0.5) and (float(amin[0]) >= -rack_ear_w / 2.0 - 0.5) and (float(amax[0]) <= rack_ear_w / 2.0 + 0.5)
        u_slot_ok = (u_slot in (16, 17, 18)) and (z_bot_err <= 1.0) and (placed_h <= u_pitch + 1.2)

        ok = (
            hash_ok
            and gltf_ver == "2.0"
            and trans_cnt == 0
            and val_zero_err
            and width_ok
            and u_slot_ok
        )
        per_gear[gid] = {
            "glb_file": rel_glb,
            "path": str(gpath),
            "sha256_match": hash_ok,
            "size_mb": sz_mb,
            "gltf_version": gltf_ver,
            "u_slot": u_slot,
            "expected_z_bottom_mm": expected_z_bot,
            "placed_dim_mm": [placed_w, placed_d, placed_h],
            "z_bottom_err_mm": z_bot_err,
            "width_within_482_6_mm": width_ok,
            "u_slot_fit_pass": u_slot_ok,
            "khr_materials_transmission_count": trans_cnt,
            "gltf_validator": {
                "numErrors": val.get("numErrors"),
                "numWarnings": val.get("numWarnings"),
                "ext_compat_infos_count": val.get("ext_compat_infos_count", 0),
                "errors": val.get("errors", []),
            },
            "extensions_used": ext_used,
            "pass": ok,
        }
        if not ok:
            failures.append(
                f"Sister gear {gid} failed: hash_ok={hash_ok}, ver={gltf_ver}, trans={trans_cnt}, "
                f"val_err={val.get('numErrors')}, width_ok={width_ok} ({placed_w}mm), u_slot_ok={u_slot_ok} (z_err={z_bot_err}mm, h={placed_h}mm)"
            )

    return {
        "pass": len(failures) == 0 and len(per_gear) == 4,
        "count": len(per_gear),
        "passed_count": sum(1 for v in per_gear.values() if v.get("pass")),
        "gear": per_gear,
        "failures": failures,
    }


def main() -> None:
    Image = _ensure_pil()
    _ensure_repo_mirror()

    spec_path = QA_DIR / "spec.json"
    if not spec_path.exists():
        spec_path = MIRROR_DIR / "docs" / "spec.json"
    if not spec_path.exists():
        spec_path = BUILD_DIR / "spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    hashes_path = QA_DIR / "expected_hashes.json"
    expected_hashes: dict[str, str] = (
        json.loads(hashes_path.read_text(encoding="utf-8")) if hashes_path.exists() else {}
    )

    # 0. Verify EXACT committed GLB by SHA256
    expected_glb_sha256 = expected_hashes.get("supermicro_rack_as1115cs.glb")
    glb_path, glb_sha256, glb_sha256_match = _locate_media_file("supermicro_rack_as1115cs.glb", expected_glb_sha256)
    if glb_path is None or not glb_path.exists():
        raise RuntimeError("Could not locate supermicro_rack_as1115cs.glb in Colab")
    build_glb = BUILD_DIR / "supermicro_rack_as1115cs.glb"
    build_glb_match = build_glb.exists() and (_sha256(build_glb) == glb_sha256)

    glb_bytes = glb_path.stat().st_size
    glb_size_mb = round(glb_bytes / (1024.0 * 1024.0), 3)

    # Parse GLB JSON & BIN chunks directly on the EXACT committed KTX2+Meshopt GLB
    gltf_json, bin_chunk, header_info = _parse_glb(glb_path)
    anim_binary_info = _read_glb_animation_times(gltf_json, bin_chunk)

    # a) Official gltf-validator on the EXACT committed KTX2+Meshopt GLB
    validator_res = _run_gltf_validator(glb_path, gltf_json, header_info)

    # c) GLB binary/JSON-level v1.2.0 & mobile limit checks
    ext_used = gltf_json.get("extensionsUsed", [])
    ext_req = gltf_json.get("extensionsRequired", [])
    has_meshopt = "EXT_meshopt_compression" in ext_used
    meshopt_bvs = sum(
        1 for bv in gltf_json.get("bufferViews", [])
        if "EXT_meshopt_compression" in bv.get("extensions", {})
    )
    has_ktx2 = "KHR_texture_basisu" in ext_used
    ktx2_textures_ref = sum(
        1 for tex in gltf_json.get("textures", [])
        if "KHR_texture_basisu" in tex.get("extensions", {})
    )

    # Check MikkTSpace TANGENT coverage across all & textured primitives
    mats_json = gltf_json.get("materials", [])
    total_primitives = 0
    tangent_primitives = 0
    textured_primitives = 0
    textured_tangent_primitives = 0
    for m_def in gltf_json.get("meshes", []):
        for prim in m_def.get("primitives", []):
            total_primitives += 1
            has_tan = "TANGENT" in prim.get("attributes", {})
            if has_tan:
                tangent_primitives += 1
            mi = prim.get("material")
            is_tex = False
            if mi is not None and mi < len(mats_json):
                mat_d = mats_json[mi]
                pbr_d = mat_d.get("pbrMetallicRoughness", {})
                if (
                    "normalTexture" in mat_d
                    or "baseColorTexture" in pbr_d
                    or "metallicRoughnessTexture" in pbr_d
                ):
                    is_tex = True
            if is_tex:
                textured_primitives += 1
                if has_tan:
                    textured_tangent_primitives += 1

    khr_trans_materials = [
        m.get("name", f"mat_{i}")
        for i, m in enumerate(mats_json)
        if "KHR_materials_transmission" in m.get("extensions", {})
    ]
    khr_trans_count = len(khr_trans_materials) + (
        1 if ("KHR_materials_transmission" in ext_used and not khr_trans_materials) else 0
    )

    # 6/6 dedicated LED PBR materials
    glb_mat_names = [m.get("name", "") for m in mats_json]
    led_present = [n for n in EXPECTED_LED_MATERIALS if n in glb_mat_names]
    led_missing = [n for n in EXPECTED_LED_MATERIALS if n not in glb_mat_names]

    tex_info = _inspect_glb_textures(gltf_json, bin_chunk, Image)

    expected_interactive = [c["glb_node"] for c in spec["components"]]
    expected_top_nodes = ["PVE1_SlideRoot"] + expected_interactive
    expected_all_nodes = expected_top_nodes + EXPECTED_SUB_HIERARCHY_NODES
    gltf_node_names = [n.get("name", "") for n in gltf_json.get("nodes", [])]
    named_gltf_nodes = [n for n in gltf_node_names if n]
    missing_in_gltf = [n for n in expected_all_nodes if n not in gltf_node_names]
    dup_in_gltf = sorted({n for n in named_gltf_nodes if named_gltf_nodes.count(n) > 1})

    # b) Fresh Blender scene import of the EXACT GLB (decode Meshopt/KTX2 via MeshoptDecoder for Blender 4.5)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 24

    blender_import_path = glb_path
    blender_import_mode = "direct_glb"
    if has_meshopt or has_ktx2:
        blender_import_path, blender_import_mode = _decode_glb_for_blender(glb_path)
    bpy.ops.import_scene.gltf(filepath=str(blender_import_path))

    # Promote each node's matching action+slot onto obj.animation_data.action so all 15 GLB clips evaluate simultaneously.
    activated_tracks = 0
    for obj in bpy.data.objects:
        ad = obj.animation_data
        if ad is not None:
            ad.use_nla = True
            for trk in ad.nla_tracks:
                trk.mute = False
                for st in trk.strips:
                    st.mute = False
                    if ad.action is None and st.action is not None:
                        ad.action = st.action
                        if hasattr(ad, "action_slot"):
                            if getattr(st, "action_slot", None) is not None:
                                ad.action_slot = st.action_slot
                            elif getattr(st.action, "slots", None):
                                ad.action_slot = st.action.slots[0]
                        activated_tracks += 1
        elif obj.name in bpy.data.actions:
            ad = obj.animation_data_create()
            act = bpy.data.actions[obj.name]
            ad.action = act
            if hasattr(act, "slots") and act.slots and hasattr(ad, "action_slot"):
                ad.action_slot = act.slots[0]
            activated_tracks += 1
    bpy.context.view_layer.update()

    # Cross-check imported Blender objects & triangles
    imported_names = [o.name for o in bpy.data.objects]
    missing_in_blender = [n for n in expected_all_nodes if n not in imported_names]
    dup_in_blender = sorted({n for n in imported_names if n in expected_all_nodes and imported_names.count(n) > 1})

    total_tris = 0
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            obj.data.calc_loop_triangles()
            total_tris += len(obj.data.loop_triangles)

    # Cross-check Blender materials for transmission
    blender_trans_mats = []
    for mat in bpy.data.materials:
        if mat.use_nodes and mat.node_tree:
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf and "Transmission Weight" in bsdf.inputs:
                if float(bsdf.inputs["Transmission Weight"].default_value) > 0.0:
                    blender_trans_mats.append(mat.name)

    # Discover exact imported keyframe range
    pve1_root = bpy.data.objects.get("PVE1_SlideRoot")
    f_mins, f_maxs = [], []
    for o in bpy.data.objects:
        lo, hi = _collect_action_frames(o)
        if lo is not None and hi is not None:
            f_mins.append(lo)
            f_maxs.append(hi)
    imported_f_start = int(round(min(f_mins))) if f_mins else 1
    imported_f_end = int(round(max(f_maxs))) if f_maxs else 60

    f_offset = imported_f_start - 1  # 0 if imported 1..60, -1 if imported 0..59
    f_assembled = 1 + f_offset
    f_slide_out = 20 + f_offset
    f_exploded = 60 + f_offset

    # Evaluate Frame 1 (assembled) bounding boxes vs spec.json (+/-2.0 mm)
    scene.frame_set(f_assembled)
    bpy.context.view_layer.update()

    pve1_inv_f1 = pve1_root.matrix_world.inverted() if pve1_root else None
    pve1_pos_f1_mm = (pve1_root.matrix_world.translation * 1000.0) if pve1_root else Vector((0.0, 0.0, 0.0))

    qa_limits = spec.get("qa_limits", {})
    tol_mm = float(qa_limits.get("tolerance_mm", 2.0))
    max_tris_limit = int(qa_limits.get("max_tris", 300000))
    max_glb_mb_limit = float(qa_limits.get("max_glb_mb", 10.0))
    max_tex_limit = int(qa_limits.get("max_texture_px", 2048))

    # Stop recursion ONLY at other top-level spec components so parent nodes like SM_NVMe_Caddies_10x
    # and Rack_JBOD_2U_12Bay measure their full recursive subtree (all 10 NVMe bays / 12 JBOD slots + cutaways).
    stop_names = set(expected_top_nodes)
    comp_results: dict[str, Any] = {}
    dim_failures: list[str] = []
    max_dim_err_all = 0.0
    max_pos_err_all = 0.0
    for comp in spec["components"]:
        node = comp["glb_node"]
        obj = bpy.data.objects.get(node)
        own_meshes = _collect_own_meshes(obj, stop_names=stop_names) if obj is not None else []
        if obj is None or not own_meshes:
            comp_results[node] = {"present": False, "pass": False}
            dim_failures.append(f"Missing mesh object {node}")
            continue

        ref_inv = pve1_inv_f1 if comp.get("parent_frame") == "pve1" else None
        actual_dim, actual_pos, _ = _mesh_verts_bbox_mm(obj, ref_inv_matrix=ref_inv, stop_names=stop_names)
        spec_dim = comp["dimensions_mm"]
        spec_pos = comp["local_pos_mm"]
        dim_err = [round(abs(actual_dim[i] - spec_dim[i]), 2) for i in range(3)]
        pos_err = [round(abs(actual_pos[i] - spec_pos[i]), 2) for i in range(3)]
        comp_max_dim = max(dim_err)
        comp_max_pos = max(pos_err)
        comp_max = max(comp_max_dim, comp_max_pos)
        max_dim_err_all = max(max_dim_err_all, comp_max_dim)
        max_pos_err_all = max(max_pos_err_all, comp_max_pos)
        ok = comp_max <= tol_mm
        if not ok:
            dim_failures.append(f"{node}: dim_err={dim_err}, pos_err={pos_err} > {tol_mm} mm")
        comp_results[node] = {
            "spec_dim_mm": spec_dim,
            "actual_dim_mm": actual_dim,
            "dim_err_mm": dim_err,
            "pos_err_mm": pos_err,
            "max_err_mm": round(comp_max, 2),
            "pass": ok,
        }

    # Verify BOM counts directly on decoded GLB meshes at Frame 1 (assembled)
    bom_res = _check_bom_counts(pve1_inv_f1)

    # Evaluate Frame 20 slide-out displacement vs spec.json (pve1_slide_out_mm = 630.0 mm)
    scene.frame_set(f_slide_out)
    bpy.context.view_layer.update()
    expected_slide_mm = float(spec["coordinate_convention"].get("pve1_slide_out_mm", 630.0))
    pve1_pos_f20_mm = (pve1_root.matrix_world.translation * 1000.0) if pve1_root else Vector((0.0, 0.0, 0.0))
    slide_vec_mm = pve1_pos_f20_mm - pve1_pos_f1_mm
    slide_disp_y_mm = round(-slide_vec_mm.y, 2)  # front slide-out is along -Y in Blender Z-up
    slide_err_mm = round(abs(slide_disp_y_mm - expected_slide_mm), 2)

    o_top = bpy.data.objects.get("SM_Top_Cover")
    top_f20_z_delta = 0.0
    if o_top and pve1_root:
        _, top_pos_f20, _ = _mesh_verts_bbox_mm(o_top, ref_inv_matrix=pve1_root.matrix_world.inverted(), stop_names=stop_names)
        top_spec_pos = next(c["local_pos_mm"] for c in spec["components"] if c["glb_node"] == "SM_Top_Cover")
        top_f20_z_delta = round(abs(top_pos_f20[2] - top_spec_pos[2]), 2)

    slide_pass = (
        slide_err_mm <= tol_mm
        and abs(slide_vec_mm.x) <= tol_mm
        and abs(slide_vec_mm.z) <= tol_mm
        and top_f20_z_delta <= tol_mm
    )

    # Evaluate Frame 60 exploded view: verify explode deltas & ZERO inter-part overlaps
    scene.frame_set(f_exploded)
    bpy.context.view_layer.update()
    pve1_inv_f60 = pve1_root.matrix_world.inverted() if pve1_root else None

    sm_objs = []
    explode_delta_errors = {}
    max_explode_err = 0.0
    for comp in spec["components"]:
        if comp.get("parent_frame") != "pve1":
            continue
        node = comp["glb_node"]
        obj = bpy.data.objects.get(node)
        if obj is None or not _collect_own_meshes(obj, stop_names=stop_names):
            continue
        sm_objs.append(obj)
        _, pos_f60, _ = _mesh_verts_bbox_mm(obj, ref_inv_matrix=pve1_inv_f60, stop_names=stop_names)
        exp_pos = [comp["local_pos_mm"][i] + comp["explode_delta_mm"][i] for i in range(3)]
        e_err = [round(abs(pos_f60[i] - exp_pos[i]), 2) for i in range(3)]
        me = max(e_err)
        max_explode_err = max(max_explode_err, me)
        if me > tol_mm:
            explode_delta_errors[node] = {"expected_pos_mm": exp_pos, "actual_pos_mm": pos_f60, "err_mm": e_err}

    rack_neighbors = [
        o for name in (
            "Rack_Patch_Panel_1U",
            "Rack_OOB_Switch_1U",
            "Rack_Blanking_Panels",
            "Rack_Cluster_Nodes",
            "Rack_JBOD_2U_12Bay",
            "Rack_UPS_2U",
            "Rack_PDU_A_0U",
            "Rack_PDU_B_0U",
        )
        if (o := bpy.data.objects.get(name)) is not None
    ]
    world_boxes = {o.name: _mesh_verts_bbox_mm(o, ref_inv_matrix=None, stop_names=stop_names)[2] for o in sm_objs + rack_neighbors}

    overlaps = []
    margin_mm = 1.0
    sm_names = [o.name for o in sm_objs]
    for i in range(len(sm_names)):
        for j in range(i + 1, len(sm_names)):
            a, b = sm_names[i], sm_names[j]
            ax0, ax1, ay0, ay1, az0, az1 = world_boxes[a]
            bx0, bx1, by0, by1, bz0, bz1 = world_boxes[b]
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            oz = min(az1, bz1) - max(az0, bz0)
            if ox > margin_mm and oy > margin_mm and oz > margin_mm:
                overlaps.append({"pair": [a, b], "overlap_mm": [round(ox, 2), round(oy, 2), round(oz, 2)]})
    for a in sm_names:
        for b in [o.name for o in rack_neighbors]:
            ax0, ax1, ay0, ay1, az0, az1 = world_boxes[a]
            bx0, bx1, by0, by1, bz0, bz1 = world_boxes[b]
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            oz = min(az1, bz1) - max(az0, bz0)
            if ox > margin_mm and oy > margin_mm and oz > margin_mm:
                overlaps.append({"pair": [a, b], "overlap_mm": [round(ox, 2), round(oy, 2), round(oz, 2)]})

    exploded_pass = (len(overlaps) == 0) and (len(explode_delta_errors) == 0)

    # Mobile & v1.3.0 limits summary
    max_tex_px = tex_info["max_texture_px"]
    tangent_pass = (
        textured_primitives > 0
        and textured_tangent_primitives == textured_primitives
        and validator_res.get("tangent_warnings", 0) == 0
    )
    hierarchy_breakdown = {
        "top_level_present": sum(1 for n in expected_top_nodes if n in gltf_node_names),
        "top_level_expected": len(expected_top_nodes),
        "structural_sub_present": sum(1 for n in EXPECTED_STRUCTURAL_SUB_NODES if n in gltf_node_names),
        "nvme_bays_present": sum(1 for n in EXPECTED_NVME_BAY_NODES if n in gltf_node_names),
        "wd_sn861_layers_present": sum(1 for n in EXPECTED_WD_SN861_NODES if n in gltf_node_names),
        "jbod_slots_present": sum(1 for n in EXPECTED_JBOD_SLOT_NODES if n in gltf_node_names),
        "wd_hc590_layers_present": sum(1 for n in EXPECTED_WD_HC590_NODES if n in gltf_node_names),
        "cable_layers_present": sum(1 for n in EXPECTED_CABLE_LAYER_NODES if n in gltf_node_names),
    }
    mobile_limits = {
        "total_tris": total_tris,
        "max_tris_limit": max_tris_limit,
        "tris_pass": total_tris <= max_tris_limit,
        "glb_bytes": glb_bytes,
        "glb_size_mb": glb_size_mb,
        "max_glb_mb_limit": max_glb_mb_limit,
        "glb_size_pass": glb_size_mb <= max_glb_mb_limit,
        "has_meshopt": has_meshopt,
        "meshopt_required": "EXT_meshopt_compression" in ext_req,
        "meshopt_buffer_views": meshopt_bvs,
        "total_primitives": total_primitives,
        "tangent_primitives": tangent_primitives,
        "textured_primitives": textured_primitives,
        "textured_tangent_primitives": textured_tangent_primitives,
        "tangent_pass": tangent_pass,
        "meshopt_pass": has_meshopt and meshopt_bvs > 0,
        "has_ktx2": has_ktx2,
        "ktx2_required": "KHR_texture_basisu" in ext_req,
        "ktx2_textures_ref": ktx2_textures_ref,
        "ktx2_image_count": tex_info["ktx2_count"],
        "uastc_image_count": tex_info["uastc_count"],
        "all_ktx2": tex_info["all_ktx2"],
        "all_uastc": tex_info["all_uastc"],
        "non_uastc_images": tex_info["non_uastc"],
        "max_texture_px": max_tex_px,
        "max_texture_dims": tex_info["max_texture_dims"],
        "texture_formats": tex_info["formats"],
        "texture_count": tex_info["count"],
        "max_texture_limit": max_tex_limit,
        "ktx2_pass": (
            has_ktx2
            and tex_info["all_ktx2"]
            and tex_info["all_uastc"]
            and tex_info["uastc_count"] >= 34
            and (max_tex_px <= max_tex_limit)
            and (max_tex_px > 0)
        ),
        "texture_pass": max_tex_px <= max_tex_limit,
        "textures": tex_info["textures"],
        "khr_materials_transmission_count": khr_trans_count,
        "blender_transmission_materials": blender_trans_mats,
        "transmission_pass": (khr_trans_count == 0) and (len(blender_trans_mats) == 0),
        "expected_spec_components": len(expected_interactive),
        "expected_unique_nodes": len(expected_all_nodes),
        "named_gltf_nodes_count": len(named_gltf_nodes),
        "gltf_total_nodes_count": len(gltf_node_names),
        "hierarchy_breakdown": hierarchy_breakdown,
        "missing_nodes_gltf": missing_in_gltf,
        "duplicate_nodes_gltf": dup_in_gltf,
        "missing_nodes_blender": missing_in_blender,
        "duplicate_nodes_blender": dup_in_blender,
        "nodes_unique_pass": (
            len(expected_all_nodes) == 76
            and not missing_in_gltf
            and not dup_in_gltf
            and not missing_in_blender
            and not dup_in_blender
        ),
        "led_materials_expected": EXPECTED_LED_MATERIALS,
        "led_materials_present": led_present,
        "led_materials_missing": led_missing,
        "led_materials_pass": len(led_missing) == 0 and len(led_present) == 6,
    }
    limit_keys = (
        "tris_pass",
        "glb_size_pass",
        "meshopt_pass",
        "ktx2_pass",
        "tangent_pass",
        "texture_pass",
        "transmission_pass",
        "nodes_unique_pass",
        "led_materials_pass",
    )
    mobile_limits["pass"] = all(mobile_limits[k] for k in limit_keys)

    # d) Sister-project GLBs validation against docs/gear_alignment.json
    align_path = QA_DIR / "gear_alignment.json"
    if not align_path.exists():
        align_path = MIRROR_DIR / "docs" / "gear_alignment.json"
    gear_align = json.loads(align_path.read_text(encoding="utf-8"))
    sister_gear_res = _validate_sister_gear(gear_align, expected_hashes)

    # e) Media validation (2x MP4 + 4x PNG + 4x q=90 WebP <= 1.2 MB)
    media_res = _validate_media(expected_hashes, Image)

    # Aggregate failures & overall pass/fail
    failures: list[str] = []
    if not glb_sha256_match:
        failures.append(f"GLB SHA256 mismatch: {glb_sha256} != {expected_glb_sha256}")
    if not validator_res["pass"]:
        failures.append(
            f"glTF validator failed: {validator_res['numErrors']} real errors, "
            f"{validator_res['numWarnings']} real warnings, {validator_res.get('tangent_warnings', 0)} tangent warnings"
        )
    failures.extend(dim_failures)
    if not bom_res["pass"]:
        for k, v in bom_res["items"].items():
            if not v["pass"]:
                failures.append(f"BOM {k}: expected {v['expected']}, actual {v['actual']}, extra={v['secondary_check']}")
    if not slide_pass:
        failures.append(
            f"Frame 20 slide-out failed: actual_y={slide_disp_y_mm} mm vs expected {expected_slide_mm} mm "
            f"(err={slide_err_mm} mm, top_z_delta={top_f20_z_delta} mm)"
        )
    if overlaps:
        failures.append(f"Frame 60 exploded overlaps: {len(overlaps)}")
    if explode_delta_errors:
        failures.append(f"Frame 60 explode delta mismatch on {list(explode_delta_errors.keys())}")
    if not mobile_limits["pass"]:
        for k in limit_keys:
            if not mobile_limits[k]:
                failures.append(f"Mobile/v1.3.0 limit failed: {k}")
    failures.extend(sister_gear_res["failures"])
    failures.extend(media_res["failures"])

    overall_pass = len(failures) == 0
    results = {
        "suite": "colab_model_media_qa",
        "version": "1.3.0",
        "status": "PASS" if overall_pass else "FAIL",
        "pass": overall_pass,
        "duration_sec": round(time.time() - T0, 2),
        "blender_version": bpy.app.version_string,
        "blender_import_mode": blender_import_mode,
        "glb_identity": {
            "path": str(glb_path),
            "sha256": glb_sha256,
            "expected_sha256": expected_glb_sha256,
            "sha256_match": glb_sha256_match,
            "colab_sm_build_sha256_match": build_glb_match,
        },
        "gltf_validator": validator_res,
        "spec_compliance": {
            "pass": (len(dim_failures) == 0) and bom_res["pass"] and slide_pass and exploded_pass,
            "tolerance_mm": tol_mm,
            "max_dim_deviation_mm": round(max_dim_err_all, 2),
            "max_pos_deviation_mm": round(max_pos_err_all, 2),
            "max_deviation_mm": round(max(max_dim_err_all, max_pos_err_all), 2),
            "components_checked": len(comp_results),
            "components_passed": sum(1 for v in comp_results.values() if v["pass"]),
            "per_component": comp_results,
            "bom_counts": bom_res,
            "animation": {
                "glb_binary": anim_binary_info,
                "activated_nla_tracks": activated_tracks,
                "imported_frame_range": [imported_f_start, imported_f_end],
                "evaluated_frames": {
                    "assembled": f_assembled,
                    "slide_out": f_slide_out,
                    "exploded": f_exploded,
                },
                "frame20_slide_out": {
                    "expected_mm": expected_slide_mm,
                    "actual_y_mm": slide_disp_y_mm,
                    "delta_xyz_mm": [round(slide_vec_mm.x, 2), round(slide_vec_mm.y, 2), round(slide_vec_mm.z, 2)],
                    "error_mm": slide_err_mm,
                    "top_cover_local_z_delta_mm": top_f20_z_delta,
                    "pass": slide_pass,
                },
                "frame60_exploded": {
                    "max_explode_delta_err_mm": round(max_explode_err, 2),
                    "explode_delta_errors": explode_delta_errors,
                    "overlaps_count": len(overlaps),
                    "overlaps": overlaps,
                    "pass": exploded_pass,
                },
            },
        },
        "mobile_limits": mobile_limits,
        "sister_gear_validation": sister_gear_res,
        "media_validation": media_res,
        "failures": failures,
    }

    text = json.dumps(results, indent=2, ensure_ascii=False) + "\n"
    (JOB_DIR / "qa_model_report.json").write_text(text, encoding="utf-8")
    (JOB_DIR / "model_test_results.json").write_text(text, encoding="utf-8")
    (JOB_DIR / "status.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
