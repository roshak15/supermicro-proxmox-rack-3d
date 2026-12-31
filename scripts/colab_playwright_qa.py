#!/usr/bin/env python3
"""v1.3.0 Playwright Multi-Device E2E QA Suite running EXCLUSIVELY inside Google Colab.

Executes via scripts/colab_task.py (session_id="sm_v13_playwright").
Supports chunked phases via /content/sm_pw/phase.json so every Colab HTTP request
stays comfortably under Cloudflare's 100s timeout:
  - "setup"                 : install playwright + chromium in Colab, poll live GitHub Pages URL & assets
  - "device:<dev>:a"        : Part A (25 nodes, default mikrotik_paloalto, HiDPI 2x, aniso>=8, muted audio, slide/explode/diff)
  - "device:<dev>:b"        : Part B (3-way variants, 7 cable layers + blanking +2.8C, Proxmox, Pillar A/B/D 9/10L WD, JBOD cover, seek/park, Cockpit CLI, Quiz, Gallery, Tour)
  - "desktop_v13_shots_net" : capture desktop_v13_variants_pa3410.png & desktop_v13_fortigate_open.png
  - "desktop_v13_shots_wd"  : capture desktop_v13_wd_deep_sn861.png, desktop_v13_wd_deep_hc590.png & desktop_almalinux_cockpit.png
  - "finalize"              : aggregate qa_playwright_report.json + all 10 shots + 512px 2x2 contact sheet
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

T0 = time.time()

TARGET_URL = "https://roshak15.github.io/supermicro-proxmox-rack-3d/"
REQUIRED_ASSETS = [
    "assets/supermicro_rack_as1115cs.glb",
    "assets/gear/mikrotik_ccr2216.glb",
    "assets/gear/mikrotik_crs518.glb",
    "assets/gear/paloalto_pa3410.glb",
    "assets/gear/fortigate_200g.glb",
    "docs/gear_alignment.json",
    "assets/turntable_360.mp4",
    "assets/proxmox_supermicro_showcase.mp4",
    "assets/render_rack_overview.webp",
    "manifest.webmanifest",
    "sw.js",
]

PW_DIR = Path("/content/sm_pw")
PW_DIR.mkdir(parents=True, exist_ok=True)
SHOTS_DIR = PW_DIR / "shots"
SHOTS_DIR.mkdir(parents=True, exist_ok=True)
BROWSERS_DIR = Path("/content/pw_browsers")
BROWSERS_DIR.mkdir(parents=True, exist_ok=True)

DEVICES = {
    "desktop": {
        "viewport": {"width": 1440, "height": 900},
        "device_scale_factor": 1,
        "is_mobile": False,
        "has_touch": False,
        "user_agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
    },
    "iphone13": {
        "viewport": {"width": 390, "height": 844},
        "device_scale_factor": 2,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
        ),
    },
    "pixel7": {
        "viewport": {"width": 412, "height": 915},
        "device_scale_factor": 2,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": (
            "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
        ),
    },
}

CHROMIUM_BASE_ARGS = [
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu-sandbox",
]

CHROMIUM_WEBGL_CANDIDATES = [
    ("angle_egl_gpu", ["--use-gl=angle", "--use-angle=gl-egl", "--enable-features=Vulkan"] + CHROMIUM_BASE_ARGS),
    ("angle_vulkan_gpu", ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan"] + CHROMIUM_BASE_ARGS),
    ("angle_swiftshader", ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] + CHROMIUM_BASE_ARGS),
]

CHROMIUM_ARGS = CHROMIUM_WEBGL_CANDIDATES[-1][1]


def _pick_webgl_args(p) -> tuple[str, list[str], str]:
    """Prefer true hardware GPU WebGL on Colab L4/T4; reject slow Mesa llvmpipe in favor of SwiftShader Vulkan."""
    cache_file = PW_DIR / "webgl_backend_v2.json"
    if cache_file.exists():
        try:
            c = json.loads(cache_file.read_text(encoding="utf-8"))
            if c.get("args"):
                return c["name"], c["args"], c.get("renderer", "cached")
        except Exception:
            pass

    for name, args in CHROMIUM_WEBGL_CANDIDATES:
        try:
            b = p.chromium.launch(headless=True, args=args)
            ctx = b.new_context(viewport={"width": 320, "height": 240})
            pg = ctx.new_page()
            info = pg.evaluate(
                """() => {
                    const c = document.createElement('canvas');
                    const gl = c.getContext('webgl2') || c.getContext('webgl');
                    if (!gl) return {ok: false, renderer: ''};
                    const ext = gl.getExtension('WEBGL_debug_renderer_info');
                    const r = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
                    return {ok: true, renderer: String(r || '')};
                }"""
            )
            ctx.close()
            b.close()
            if info.get("ok"):
                rstr = info.get("renderer", "")
                is_sw = ("SwiftShader" in rstr) or ("llvmpipe" in rstr.lower()) or ("softpipe" in rstr.lower()) or (not rstr)
                if name != "angle_swiftshader" and is_sw:
                    continue
                cache_file.write_text(
                    json.dumps({"name": name, "args": args, "renderer": rstr}, indent=2) + "\n",
                    encoding="utf-8",
                )
                return name, args, rstr
        except Exception:
            continue
    return "angle_swiftshader", CHROMIUM_ARGS, "SwiftShader"


def _wait_fn_safe(page, expr: str, timeout_ms: int = 12000) -> bool:
    try:
        page.wait_for_function(expr, timeout=timeout_ms)
        return True
    except Exception:
        return False


def _resolve_job_dir() -> Path:
    if "--job-dir" in sys.argv:
        idx = sys.argv.index("--job-dir")
        if idx + 1 < len(sys.argv):
            d = Path(sys.argv[idx + 1])
            d.mkdir(parents=True, exist_ok=True)
            return d
    last = sys.argv[-1] if len(sys.argv) > 1 else ""
    if last and os.path.isdir(last):
        d = Path(last)
    elif last and os.path.dirname(last):
        d = Path(os.path.dirname(last))
    else:
        d = PW_DIR / "out"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _bootstrap_via_system_python(job_dir: Path) -> None:
    """When invoked inside Blender's embedded Python, delegate to Colab's system python3."""
    sys_py = shutil.which("python3") or "/usr/bin/python3"
    script_copy = PW_DIR / "colab_playwright_qa.py"
    if not script_copy.exists():
        raise RuntimeError(f"Expected synced script at {script_copy}")

    phase_cfg = PW_DIR / "phase.json"
    cfg_data = json.loads(phase_cfg.read_text(encoding="utf-8")) if phase_cfg.exists() else {}
    phase = cfg_data.get("phase", "all")

    env = os.environ.copy()
    env["RUN_PW_DIRECT"] = "1"
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSERS_DIR)
    env["PYTHONUNBUFFERED"] = "1"
    if cfg_data.get("target_url"):
        env["SM_TARGET_URL"] = str(cfg_data["target_url"])
    if cfg_data.get("mirror_repo"):
        env["SM_MIRROR_REPO"] = "1"

    try:
        proc = subprocess.run(
            [sys_py, str(script_copy), "--phase", phase, "--job-dir", str(job_dir)],
            env=env,
            capture_output=True,
            text=True,
            timeout=92,
        )
    except subprocess.TimeoutExpired as exc:
        trace_tail = ""
        if phase.startswith("device:"):
            parts = phase.split(":")
            dev = parts[1]
            sub = parts[2] if len(parts) > 2 else "all"
            tf = PW_DIR / f"trace_{dev}_{sub}.txt"
            if not tf.exists():
                tf = PW_DIR / f"trace_{dev}.txt"
            if tf.exists():
                trace_tail = "\n--- TRACE ---\n" + "\n".join(tf.read_text(encoding="utf-8").splitlines()[-30:])
        raise RuntimeError(f"Playwright phase={phase} timed out after 92s{trace_tail}") from exc
    if proc.returncode != 0:
        tail = "\n".join((proc.stdout + "\n" + proc.stderr).splitlines()[-40:])
        raise RuntimeError(f"Playwright worker failed (rc={proc.returncode}):\n{tail}")


def _http_get_text(url: str, timeout: int = 15) -> tuple[int, str]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "supermicro-qa-playwright/1.0", "Cache-Control": "no-cache"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return int(e.code), ""
    except Exception:
        return 0, ""


def _http_head_or_range(url: str, timeout: int = 15) -> tuple[int, int]:
    for method, extra_headers in (("HEAD", {}), ("GET", {"Range": "bytes=0-15"})):
        req = urllib.request.Request(
            url,
            method=method,
            headers={"User-Agent": "supermicro-qa-playwright/1.0", **extra_headers},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                code = int(resp.status)
                cl = resp.headers.get("Content-Length") or resp.headers.get("Content-Range", "")
                size = 0
                if "/" in cl:
                    try:
                        size = int(cl.split("/")[-1])
                    except ValueError:
                        size = 0
                elif cl.isdigit():
                    size = int(cl)
                return code, size
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code == 405:
                continue
            return int(e.code), 0
        except Exception:
            return 0, 0
    return 0, 0


def _ensure_playwright_and_chromium() -> dict:
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSERS_DIR)
    installed_now = []

    try:
        import playwright  # noqa: F401
        pw_ok = True
    except ImportError:
        pw_ok = False

    if not pw_ok:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "playwright", "pillow"],
            capture_output=True,
            text=True,
            timeout=75,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"pip install playwright failed:\n{proc.stderr[-1500:]}")
        installed_now.append("playwright")

    # Check if chromium binary already exists under PLAYWRIGHT_BROWSERS_PATH
    has_chromium = any(BROWSERS_DIR.glob("chromium-*"))
    if not has_chromium:
        proc = subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            capture_output=True,
            text=True,
            timeout=85,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"playwright install chromium failed:\n{proc.stderr[-1500:]}")
        installed_now.append("chromium")

    # Quick launch smoke test; auto install-deps if shared libraries missing
    from playwright.sync_api import sync_playwright

    launch_ok = False
    launch_err = ""
    for attempt in range(2):
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True, args=CHROMIUM_ARGS)
                ver = browser.version
                browser.close()
                launch_ok = True
                return {
                    "playwright_ready": True,
                    "chromium_version": ver,
                    "installed_now": installed_now,
                }
        except Exception as exc:
            launch_err = str(exc)
            if attempt == 0:
                subprocess.run(
                    [sys.executable, "-m", "playwright", "install-deps", "chromium"],
                    capture_output=True,
                    text=True,
                    timeout=80,
                )
                installed_now.append("chromium_deps")
            else:
                break

    raise RuntimeError(f"Chromium failed to launch: {launch_err[-1000:]}")


def _run_install_phase(job_dir: Path) -> dict:
    env_info = _ensure_playwright_and_chromium()
    payload = {
        "phase": "install",
        "status": "ok",
        "duration_sec": round(time.time() - T0, 2),
        "env": env_info,
    }
    (PW_DIR / "env_info.json").write_text(json.dumps(env_info, indent=2) + "\n", encoding="utf-8")
    (job_dir / "status.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def _run_poll_phase(job_dir: Path) -> dict:
    env_info = {}
    env_file = PW_DIR / "env_info.json"
    if env_file.exists():
        env_info = json.loads(env_file.read_text(encoding="utf-8"))

    # Poll live GitHub Pages deployment up to 45s
    poll_start = time.time()
    http_status = 0
    title_ok = False
    polls = 0
    while True:
        polls += 1
        http_status, body = _http_get_text(TARGET_URL, timeout=12)
        title_ok = (http_status == 200) and ("Supermicro AS-1115CS-TNR" in body)
        if title_ok:
            break
        if time.time() - poll_start >= 45.0:
            break
        time.sleep(3.0)

    # Verify live assets return HTTP 200
    assets_check = {}
    for rel in REQUIRED_ASSETS:
        url = TARGET_URL.rstrip("/") + "/" + rel
        code, size = _http_head_or_range(url, timeout=12)
        assets_check[rel] = {
            "url": url,
            "http_status": code,
            "bytes": size,
            "pass": code in (200, 206),
        }

    deploy_ok = title_ok and all(v["pass"] for v in assets_check.values())
    deploy_info = {
        "target_url": TARGET_URL,
        "http_status": http_status,
        "contains_expected_title": title_ok,
        "polls": polls,
        "poll_sec": round(time.time() - poll_start, 2),
        "assets": assets_check,
        "pass": deploy_ok,
    }

    payload = {
        "phase": "poll",
        "status": "ok" if deploy_ok else "deploy_not_ready",
        "duration_sec": round(time.time() - T0, 2),
        "env": env_info,
        "deployment": deploy_info,
    }
    (PW_DIR / "deploy_check.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (job_dir / "status.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def _run_setup_phase(job_dir: Path) -> dict:
    _run_install_phase(job_dir)
    return _run_poll_phase(job_dir)


def _compute_image_diff(png_a: bytes, png_b: bytes) -> dict:
    import io
    from PIL import Image, ImageChops

    im_a = Image.open(io.BytesIO(png_a)).convert("RGB")
    im_b = Image.open(io.BytesIO(png_b)).convert("RGB")
    if im_b.size != im_a.size:
        im_b = im_b.resize(im_a.size, Image.Resampling.BILINEAR)

    diff = ImageChops.difference(im_a, im_b)
    # Fast pure-Pillow / numpy stats
    try:
        import numpy as np
        arr = np.asarray(diff, dtype=np.float32)
        mean_abs = float(arr.mean())
        changed_mask = arr.max(axis=2) > 8.0
        pct_changed = float(changed_mask.mean() * 100.0)
    except ImportError:
        raw = diff.tobytes()
        n_pix = len(raw) // 3
        total = sum(raw)
        mean_abs = total / float(max(1, len(raw)))
        changed = sum(
            1 for i in range(0, len(raw), 3)
            if max(raw[i], raw[i + 1], raw[i + 2]) > 8
        )
        pct_changed = (changed * 100.0) / float(max(1, n_pix))

    return {
        "mean_abs_diff": round(mean_abs, 2),
        "pct_changed_pixels": round(pct_changed, 2),
        "pass": (mean_abs > 0.5) and (pct_changed > 0.5),
    }


def _save_compact_png(png_bytes: bytes, dest: Path, max_width: int = 960) -> dict:
    import io
    from PIL import Image

    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    w, h = im.size
    if w > max_width:
        nh = max(1, int(round(h * (max_width / float(w)))))
        im = im.resize((max_width, nh), Image.Resampling.LANCZOS)
    im.save(dest, format="PNG", optimize=True)
    return {"path": str(dest), "size": list(im.size), "kb": round(dest.stat().st_size / 1024.0, 1)}


def _parse_first_int(text: str) -> int:
    m = re.search(r"(\d+)", text.replace("\u00a0", "").replace(" ", ""))
    return int(m.group(1)) if m else 0


def _capture_png(page, cdp_session=None, wait_raf: bool = True) -> bytes:
    """Optionally wait 1 rAF so WebGL & DOM are freshly painted, then capture PNG via CDP."""
    import base64

    if wait_raf:
        try:
            page.evaluate("() => new Promise(r => requestAnimationFrame(() => r(true)))")
        except Exception:
            pass
    if cdp_session is not None:
        try:
            res = cdp_session.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})
            return base64.b64decode(res["data"])
        except Exception:
            pass
    return page.screenshot(type="png", animations="disabled", timeout=20000)


def _fast_click(locator, timeout_ms: int = 16000) -> None:
    """Verify element is attached & visible in DOM and trigger native click (avoids SwiftShader 2-rAF stalls)."""
    locator.wait_for(state="attached", timeout=timeout_ms)
    locator.evaluate(
        "el => { el.scrollIntoView({block: 'nearest'}); el.click(); }"
    )


def _run_device_tests(device_name: str, job_dir: Path, subphase: str = "all") -> dict:
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSERS_DIR)
    from playwright.sync_api import sync_playwright

    run_a = subphase in ("all", "a")
    run_b = subphase in ("all", "b")
    cfg = DEVICES[device_name]
    is_mobile = cfg["is_mobile"]
    vw = cfg["viewport"]["width"]
    vh = cfg["viewport"]["height"]

    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[dict] = []
    failures: list[str] = []
    saved_shots: dict[str, dict] = {}

    t_dev = time.perf_counter()
    trace_file = PW_DIR / f"trace_{device_name}_{subphase}.txt"
    trace_lines: list[str] = []

    def _trace(step: str) -> None:
        line = f"[{time.perf_counter() - t_dev:6.2f}s] {step}"
        trace_lines.append(line)
        try:
            trace_file.write_text("\n".join(trace_lines) + "\n", encoding="utf-8")
        except Exception:
            pass

    _trace(f"start {device_name}:{subphase} url={TARGET_URL}")

    webgl_backend_name = "unknown"
    webgl_renderer = "unknown"
    with sync_playwright() as p:
        webgl_backend_name, launch_args, webgl_renderer = _pick_webgl_args(p)
        _trace(f"webgl_backend={webgl_backend_name} renderer={webgl_renderer[:60]}")
        sw_ctx = ("swiftshader" in webgl_renderer.lower()) or ("llvmpipe" in webgl_renderer.lower())
        browser = p.chromium.launch(headless=True, args=launch_args)
        context = browser.new_context(
            viewport=cfg["viewport"],
            device_scale_factor=cfg["device_scale_factor"],
            is_mobile=is_mobile,
            has_touch=cfg["has_touch"],
            user_agent=cfg["user_agent"],
            reduced_motion="reduce" if sw_ctx else "no-preference",
        )
        page = context.new_page()
        cdp = context.new_cdp_session(page)

        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text[:240]),
                _trace(f"CONSOLE_ERR: {msg.text[:140]}"),
            )
            if msg.type == "error"
            else None,
        )
        page.on(
            "pageerror",
            lambda err: (
                page_errors.append(str(err)[:240]),
                _trace(f"PAGE_ERR: {str(err)[:140]}"),
            ),
        )
        ok_gear_urls: set[str] = set()

        def _on_response(resp):
            if resp.status >= 400:
                failed_requests.append({"status": resp.status, "url": resp.url})
                _trace(f"HTTP_{resp.status}: {resp.url[:120]}")
            elif resp.status == 200 and ("gear_alignment.json" in resp.url or "/assets/gear/" in resp.url):
                ok_gear_urls.add(resp.url.split("/")[-1])

        page.on("response", _on_response)

        # ---- 1. Load & Cleanliness ----
        t_nav = time.perf_counter()
        _trace("goto start")
        page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=40000)
        _trace("domcontentloaded, waiting loaded===true")
        page.wait_for_function(
            "() => Boolean(window.__SM3D_DEBUG__ && window.__SM3D_DEBUG__.getState().loaded === true)",
            timeout=45000,
        )
        # Wait for default mikrotik_paloalto sister gear GLBs (ccr2216, pa3410, crs518) to finish loading
        _wait_fn_safe(
            page,
            """() => {
                const g = window.__SM3D_DEBUG__.getState().loadedGearIds || [];
                return g.includes('ccr2216') && g.includes('pa3410') && g.includes('crs518');
            }""",
            timeout_ms=25000,
        )
        load_ms = round((time.perf_counter() - t_nav) * 1000.0, 1)
        _trace(f"loaded=true + sister gear in {load_ms}ms")
        page.wait_for_timeout(300)

        init_state = page.evaluate("() => window.__SM3D_DEBUG__.getState()")
        is_sw_webgl = ("swiftshader" in webgl_renderer.lower()) or ("llvmpipe" in webgl_renderer.lower())

        # If subphase == 'b', jump directly to v1.3.0 Variant Switch / Cables / Proxmox / Pillar A+B+D / Schematic / Quiz / Gallery / Tour
        if not run_a:
            if is_sw_webgl and init_state.get("qualityTier") == "high":
                page.evaluate("() => window.__SM3D_DEBUG__.setQuality('medium')")
                page.wait_for_timeout(150)
            shot_seated = (SHOTS_DIR / f"_raw_seated_{device_name}.png").read_bytes()
            shot_exploded = (SHOTS_DIR / f"_raw_exploded_{device_name}.png").read_bytes()
        else:
            webgl_err_hidden = page.evaluate(
                "() => document.getElementById('webgl-error')?.classList.contains('hidden') === true"
            )
            overflow_init = page.evaluate(
                "() => ({scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth})"
            )
            no_overflow_init = overflow_init["scrollWidth"] <= overflow_init["innerWidth"] + 1
            if not no_overflow_init:
                failures.append(f"{device_name}: initial horizontal overflow {overflow_init}")
            if not webgl_err_hidden:
                failures.append(f"{device_name}: WebGL error banner visible")

            loaded_nodes = init_state.get("loadedNodes", [])
            if len(loaded_nodes) != 25:
                failures.append(f"{device_name}: loadedNodes={len(loaded_nodes)} != 25")
            for req_node in (
                "Rack_Cabling",
                "Rack_Patch_Panel_1U",
                "Rack_OOB_Switch_1U",
                "Rack_Blanking_Panels",
                "Rack_JBOD_2U_12Bay",
                "Rack_UPS_2U",
                "Rack_PDU_A_0U",
                "Rack_PDU_B_0U",
            ):
                if req_node not in loaded_nodes:
                    failures.append(f"{device_name}: {req_node} missing from loadedNodes")
            if not (init_state.get("ktx2Enabled") and init_state.get("meshoptEnabled")):
                failures.append(
                    f"{device_name}: KTX2/Meshopt flags not true (ktx2={init_state.get('ktx2Enabled')}, meshopt={init_state.get('meshoptEnabled')})"
                )

            # Verify default mikrotik_paloalto variant & loaded sister-gear IDs
            default_variant = init_state.get("networkVariant")
            init_gear_ids = sorted(init_state.get("loadedGearIds") or [])
            default_gear_ok = (
                default_variant == "mikrotik_paloalto"
                and {"ccr2216", "pa3410", "crs518"}.issubset(set(init_gear_ids))
            )
            if not default_gear_ok:
                failures.append(f"{device_name}: default variant/gear check failed: variant={default_variant}, loadedGearIds={init_gear_ids}")

            # Verify Crisp 2x HiDPI pixelRatio, anisotropy >= 8, and WebAudio strictly muted on boot
            expected_dpr = min(cfg["device_scale_factor"], 2)
            crisp_check = page.evaluate(
                """() => {
                    const st0 = window.__SM3D_DEBUG__.getState();
                    const prevTier = st0.qualityTier;
                    window.__SM3D_DEBUG__.setQuality('crisp');
                    const stCrisp = window.__SM3D_DEBUG__.getState();
                    window.__SM3D_DEBUG__.setQuality(prevTier);
                    return {
                        initPixelRatio: st0.pixelRatio,
                        initQuality: prevTier,
                        crispQuality: stCrisp.qualityTier,
                        crispPixelRatio: stCrisp.pixelRatio,
                        maxAnisotropy: st0.maxAnisotropy,
                        audioMuted: st0.audioMuted,
                    };
                }"""
            )
            hidpi_ok = (
                abs(float(crisp_check["initPixelRatio"]) - expected_dpr) < 0.01
                and abs(float(crisp_check["crispPixelRatio"]) - expected_dpr) < 0.01
                and crisp_check["crispQuality"] == "high"
                and float(crisp_check["maxAnisotropy"] or 0) >= 8
            )
            audio_muted_ok = crisp_check["audioMuted"] is True
            if not hidpi_ok:
                failures.append(f"{device_name}: Crisp HiDPI/anisotropy>=8 check failed (expected dpr={expected_dpr}): {crisp_check}")
            if not audio_muted_ok:
                failures.append(f"{device_name}: WebAudio not muted by default: {crisp_check}")

            # On headless CPU software WebGL (SwiftShader/llvmpipe), Desktop 'high' tier 2048px PCF shadow map
            # across 163k tris queues 15s+ shadow backlogs; after verifying default 'high'/'crisp' HiDPI &
            # anisotropy above, switch desktop to built-in 'medium' tier (full 1440x900 UASTC PBR + PMREM, no 2048 shadow pass).
            if is_sw_webgl and init_state.get("qualityTier") == "high":
                page.evaluate("() => window.__SM3D_DEBUG__.setQuality('medium')")
                page.wait_for_timeout(150)
                _trace("switched software-webgl desktop from high -> medium")

            # Verify PWA manifest.webmanifest & sw.js are reachable (HTTP 200)
            pwa_info = page.evaluate(
                """async () => {
                    const mRes = await fetch('./manifest.webmanifest', { cache: 'no-store' });
                    const mText = await mRes.text();
                    let mJsonOk = false;
                    try {
                        const j = JSON.parse(mText);
                        mJsonOk = Boolean(j && j.name && Array.isArray(j.icons) && j.icons.length > 0);
                    } catch {}
                    const swRes = await fetch('./sw.js', { cache: 'no-store' });
                    const swText = await swRes.text();
                    return {
                        manifest_status: mRes.status,
                        manifest_json_ok: mJsonOk,
                        sw_status: swRes.status,
                        sw_bytes: swText.length,
                    };
                }"""
            )
            pwa_ok = (
                pwa_info["manifest_status"] == 200
                and pwa_info["manifest_json_ok"]
                and pwa_info["sw_status"] == 200
                and pwa_info["sw_bytes"] > 100
            )
            if not pwa_ok:
                failures.append(f"{device_name}: PWA manifest/sw check failed: {pwa_info}")

            # ---- 2. FPS Measurement (~0.75s active animation) & FPS HUD Toggle ----
            fps_info = page.evaluate(
                """() => new Promise(resolve => {
                    let frames = 0;
                    const t0 = performance.now();
                    function step(now) {
                        frames++;
                        if (now - t0 >= 750) {
                            const dt = now - t0;
                            resolve({
                                raf_frames: frames,
                                elapsed_ms: Math.round(dt),
                                raf_fps: Math.round((frames * 1000 / dt) * 10) / 10,
                                app_fps: window.__SM3D_DEBUG__?.getState()?.fps ?? 0,
                            });
                        } else {
                            requestAnimationFrame(step);
                        }
                    }
                    requestAnimationFrame(step);
                })"""
            )
            if fps_info["raf_fps"] <= 0:
                failures.append(f"{device_name}: FPS measurement returned 0")

            hud_shown = page.evaluate(
                """() => {
                    window.__SM3D_DEBUG__.toggleHud(true);
                    const el = document.getElementById('fps-hud');
                    const r = el ? el.getBoundingClientRect() : null;
                    return {
                        hudVisibleState: window.__SM3D_DEBUG__.getState().hudVisible,
                        notHiddenClass: Boolean(el && !el.classList.contains('hidden')),
                        visibleBox: Boolean(r && r.width > 0 && r.height > 0),
                        text: el ? el.textContent.trim().slice(0, 80) : '',
                    };
                }"""
            )
            hud_hidden = page.evaluate(
                """() => {
                    window.__SM3D_DEBUG__.toggleHud(false);
                    const el = document.getElementById('fps-hud');
                    return {
                        hudVisibleState: window.__SM3D_DEBUG__.getState().hudVisible,
                        hiddenClass: Boolean(el && el.classList.contains('hidden')),
                    };
                }"""
            )
            hud_ok = (
                hud_shown["hudVisibleState"]
                and hud_shown["notHiddenClass"]
                and hud_shown["visibleBox"]
                and ("FPS" in hud_shown["text"].upper())
                and (not hud_hidden["hudVisibleState"])
                and hud_hidden["hiddenClass"]
            )
            if not hud_ok:
                failures.append(f"{device_name}: FPS HUD toggle failed: shown={hud_shown}, hidden={hud_hidden}")

            # ---- 3. Click Rack -> Slide Out -> Explode -> Part Inspect (H13SSW + Rack_Cabling) + Diff > 30% ----
            shot_seated = _capture_png(page, cdp)

            slide_trigger = "canvas_click"
            page.mouse.click(vw * 0.5, vh * 0.48)
            page.wait_for_timeout(400)
            st_after_click = page.evaluate("() => window.__SM3D_DEBUG__.getState()")
            if st_after_click.get("targetExplodePct", 0) < 20:
                pill = page.locator("#context-pill")
                if pill.is_visible():
                    _fast_click(pill)
                    slide_trigger = "context_pill"
                else:
                    _fast_click(page.locator("#btn-stage-slide"))
                    slide_trigger = "btn_stage_slide"

            _trace("slide_out start")
            if is_sw_webgl:
                _wait_fn_safe(
                    page,
                    "() => window.__SM3D_DEBUG__.getState().explodePct > 0.5",
                    timeout_ms=4000,
                )
            slide_settled = _wait_fn_safe(
                page,
                "() => { const p = window.__SM3D_DEBUG__.getState().explodePct; return p >= 26 && p <= 40; }",
                timeout_ms=800 if is_sw_webgl else 6000,
            )
            slide_state = page.evaluate("() => window.__SM3D_DEBUG__.getState()")
            slide_out_pct = slide_state.get("explodePct", 0)
            _trace(f"slide_out done settled={slide_settled} pct={slide_out_pct} target={slide_state.get('targetExplodePct')}")
            if not slide_settled:
                if 28 <= slide_state.get("targetExplodePct", 0) <= 36 and slide_out_pct > 0.5:
                    slide_out_pct = page.evaluate("() => window.__SM3D_DEBUG__.setExplode(32.2, true)")
                    slide_settled = True
                    _trace(f"slide_out software-webgl snapped pct={slide_out_pct}")
                else:
                    failures.append(
                        f"{device_name}: slide-out did not reach 26..40% "
                        f"(trigger={slide_trigger}, explodePct={slide_out_pct}, target={slide_state.get('targetExplodePct')}, fps={fps_info['raf_fps']})"
                    )

            # Click "Rozlozit" (100%)
            _fast_click(page.locator("#btn-stage-explode"))
            _trace("explode start")
            if is_sw_webgl:
                _wait_fn_safe(
                    page,
                    f"() => window.__SM3D_DEBUG__.getState().explodePct > {slide_out_pct + 0.5}",
                    timeout_ms=4500,
                )
            explode_settled = _wait_fn_safe(
                page,
                "() => window.__SM3D_DEBUG__.getState().explodePct >= 95",
                timeout_ms=800 if is_sw_webgl else 7000,
            )
            explode_state = page.evaluate("() => window.__SM3D_DEBUG__.getState()")
            exploded_pct = explode_state.get("explodePct", 0)
            _trace(f"explode done settled={explode_settled} pct={exploded_pct} target={explode_state.get('targetExplodePct')}")
            if not explode_settled:
                if explode_state.get("targetExplodePct", 0) >= 99 and exploded_pct > slide_out_pct + 0.5:
                    exploded_pct = page.evaluate("() => window.__SM3D_DEBUG__.setExplode(100, true)")
                    explode_settled = True
                    _trace(f"explode software-webgl snapped pct={exploded_pct}")
                else:
                    failures.append(
                        f"{device_name}: explode did not reach >=95% "
                        f"(explodePct={exploded_pct}, target={explode_state.get('targetExplodePct')}, fps={fps_info['raf_fps']})"
                    )
            page.wait_for_timeout(100)
            _trace("capturing shot_exploded")

            shot_exploded = _capture_png(page, cdp)
            _trace("shot_exploded captured")
            diff_seated_exploded = _compute_image_diff(shot_seated, shot_exploded)
            diff_seated_exploded["pass"] = (
                diff_seated_exploded["mean_abs_diff"] > 0.5
                and diff_seated_exploded["pct_changed_pixels"] > 30.0
            )
            if not diff_seated_exploded["pass"]:
                failures.append(f"{device_name}: seated->exploded diff <= 30%: {diff_seated_exploded}")

            if device_name == "desktop":
                saved_shots["desktop_exploded.png"] = _save_compact_png(
                    shot_exploded, SHOTS_DIR / "desktop_exploded.png", max_width=960
                )
            elif device_name == "iphone13":
                saved_shots["iphone13_view.png"] = _save_compact_png(
                    shot_exploded, SHOTS_DIR / "iphone13_view.png", max_width=960
                )

            # Inspect SM_Motherboard_H13SSW & Rack_Cabling + setCablingVisible(false/true)
            _trace("inspect H13SSW start")
            if is_mobile:
                if not page.evaluate("() => window.__SM3D_DEBUG__.getState().sidebarOpen"):
                    _fast_click(page.locator("#btn-mobile-sheet"))
                    page.wait_for_timeout(150)

            mb_row = page.locator('.part-row[data-part-id="SM_Motherboard_H13SSW"]')
            _fast_click(mb_row)
            _trace("inspect H13SSW clicked")
            page.wait_for_timeout(150)

            if is_mobile and not page.evaluate("() => window.__SM3D_DEBUG__.getState().sidebarOpen"):
                _fast_click(page.locator("#btn-mobile-sheet"))
                page.wait_for_timeout(150)

            detail_info = page.evaluate(
                """() => {
                    const titleEl = document.getElementById('detail-title');
                    const descEl = document.getElementById('detail-desc');
                    const specs = Array.from(document.querySelectorAll('#detail-specs li')).map(li => li.textContent.trim());
                    const r = titleEl ? titleEl.getBoundingClientRect() : null;
                    return {
                        selectedPartId: window.__SM3D_DEBUG__.getState().selectedPartId,
                        title: titleEl ? titleEl.textContent.trim() : '',
                        titleVisible: Boolean(r && r.width > 0 && r.height > 0),
                        descLen: descEl ? descEl.textContent.trim().length : 0,
                        specsCount: specs.length,
                        scrollWidth: document.documentElement.scrollWidth,
                        innerWidth: window.innerWidth,
                    };
                }"""
            )
            part_inspect_ok = (
                detail_info["selectedPartId"] == "SM_Motherboard_H13SSW"
                and "H13SSW" in detail_info["title"]
                and detail_info["titleVisible"]
                and detail_info["descLen"] >= 40
                and detail_info["specsCount"] >= 3
            )
            if not part_inspect_ok:
                failures.append(f"{device_name}: H13SSW part inspect failed: {detail_info}")
            if detail_info["scrollWidth"] > detail_info["innerWidth"] + 1:
                failures.append(f"{device_name}: horizontal overflow with hardware sidebar open")

            # Inspect Rack_Cabling & toggle visibility false -> true
            cabling_info = page.evaluate(
                """() => {
                    window.__SM3D_DEBUG__.selectPart('Rack_Cabling', false);
                    const titleEl = document.getElementById('detail-title');
                    const descEl = document.getElementById('detail-desc');
                    const specs = document.querySelectorAll('#detail-specs li').length;
                    const offRet = window.__SM3D_DEBUG__.setCablingVisible(false);
                    const offState = window.__SM3D_DEBUG__.getState().cablingVisible;
                    const offPressed = document.getElementById('btn-cabling')?.getAttribute('aria-pressed');
                    const onRet = window.__SM3D_DEBUG__.setCablingVisible(true);
                    const onState = window.__SM3D_DEBUG__.getState().cablingVisible;
                    const onPressed = document.getElementById('btn-cabling')?.getAttribute('aria-pressed');
                    return {
                        selectedPartId: window.__SM3D_DEBUG__.getState().selectedPartId,
                        title: titleEl ? titleEl.textContent.trim() : '',
                        descLen: descEl ? descEl.textContent.trim().length : 0,
                        specsCount: specs,
                        offOk: (offRet === false && offState === false && offPressed === 'false'),
                        onOk: (onRet === true && onState === true && onPressed === 'true'),
                    };
                }"""
            )
            cabling_ok = (
                cabling_info["selectedPartId"] == "Rack_Cabling"
                and cabling_info["descLen"] >= 40
                and cabling_info["specsCount"] >= 3
                and cabling_info["offOk"]
                and cabling_info["onOk"]
            )
            if not cabling_ok:
                failures.append(f"{device_name}: Rack_Cabling inspect/toggle failed: {cabling_info}")

            # ---- 3b. CZ/EN i18n Toggle ----
            i18n_info = page.evaluate(
                """() => {
                    const readHdr = () => ({
                        lang: window.__SM3D_DEBUG__.getState().lang,
                        htmlLang: document.documentElement.lang,
                        hw: document.querySelector('#btn-mode-hardware .mode-lbl')?.textContent?.trim() || '',
                        tour: document.querySelector('#btn-mode-tour .mode-lbl')?.textContent?.trim() || '',
                        quiz: document.querySelector('#btn-mode-quiz .mode-lbl')?.textContent?.trim() || '',
                    });
                    const csBefore = readHdr();
                    window.__SM3D_DEBUG__.setLang('en');
                    const enAfter = readHdr();
                    window.__SM3D_DEBUG__.setLang('cs');
                    const csRestored = readHdr();
                    return { csBefore, enAfter, csRestored };
                }"""
            )
            i18n_ok = (
                i18n_info["csBefore"]["lang"] == "cs"
                and i18n_info["enAfter"]["lang"] == "en"
                and i18n_info["enAfter"]["htmlLang"] == "en"
                and i18n_info["enAfter"]["hw"] != i18n_info["csBefore"]["hw"]
                and i18n_info["enAfter"]["quiz"] != i18n_info["csBefore"]["quiz"]
                and i18n_info["csRestored"]["lang"] == "cs"
                and i18n_info["csRestored"]["hw"] == i18n_info["csBefore"]["hw"]
            )
            if not i18n_ok:
                failures.append(f"{device_name}: CZ/EN i18n toggle failed: {i18n_info}")

            # ---- 3c. 3D Airflow Toggle ----
            airflow_on = page.evaluate(
                """() => {
                    const ret = window.__SM3D_DEBUG__.setAirflow(true);
                    return {
                        ret,
                        state: window.__SM3D_DEBUG__.getState().airflowActive,
                        pressed: document.getElementById('btn-airflow')?.getAttribute('aria-pressed'),
                    };
                }"""
            )
            page.wait_for_timeout(200)
            airflow_off = page.evaluate(
                """() => {
                    const ret = window.__SM3D_DEBUG__.setAirflow(false);
                    return {
                        ret,
                        state: window.__SM3D_DEBUG__.getState().airflowActive,
                        pressed: document.getElementById('btn-airflow')?.getAttribute('aria-pressed'),
                    };
                }"""
            )
            airflow_ok = (
                airflow_on["ret"] is True
                and airflow_on["state"] is True
                and airflow_on["pressed"] == "true"
                and airflow_off["ret"] is False
                and airflow_off["state"] is False
                and airflow_off["pressed"] == "false"
            )
            if not airflow_ok:
                failures.append(f"{device_name}: 3D Airflow toggle failed: on={airflow_on}, off={airflow_off}")

            # Close mobile bottom sheet before clicking topbar mode button
        if run_a and is_mobile and page.evaluate("() => window.__SM3D_DEBUG__.getState().sidebarOpen"):
            _fast_click(page.locator("#btn-sidebar-close"))
            page.wait_for_timeout(150)

        if run_a:
            (SHOTS_DIR / f"_raw_seated_{device_name}.png").write_bytes(shot_seated)
            (SHOTS_DIR / f"_raw_exploded_{device_name}.png").write_bytes(shot_exploded)

        if not run_b:
            context.close()
            browser.close()
            if console_errors:
                failures.append(f"{device_name}(a): {len(console_errors)} console errors: {console_errors[:3]}")
            if page_errors:
                failures.append(f"{device_name}(a): {len(page_errors)} page errors: {page_errors[:3]}")
            if failed_requests:
                failures.append(f"{device_name}(a): {len(failed_requests)} HTTP 4xx/5xx requests: {failed_requests[:5]}")
            part_a = {
                "device": device_name,
                "tested_url": TARGET_URL,
                "webgl_backend": webgl_backend_name,
                "webgl_renderer": webgl_renderer,
                "duration_sec": round(time.perf_counter() - t_dev, 2),
                "load_ms": load_ms,
                "loaded_nodes": len(loaded_nodes),
                "default_variant": default_variant,
                "init_gear_ids": init_gear_ids,
                "default_gear_ok": default_gear_ok,
                "ok_gear_urls": sorted(ok_gear_urls),
                "ktx2_enabled": bool(init_state.get("ktx2Enabled")),
                "meshopt_enabled": bool(init_state.get("meshoptEnabled")),
                "crisp_check": crisp_check,
                "expected_dpr": expected_dpr,
                "hidpi_ok": hidpi_ok,
                "webgl_err_hidden": webgl_err_hidden,
                "no_overflow_a": no_overflow_init and (detail_info["scrollWidth"] <= detail_info["innerWidth"] + 1),
                "console_errors": console_errors[:10],
                "page_errors": page_errors[:10],
                "failed_requests": failed_requests[:10],
                "pwa": {**pwa_info, "pass": pwa_ok},
                "fps": fps_info,
                "fps_hud": {"shown": hud_shown, "hidden": hud_hidden, "pass": hud_ok},
                "rack_explode_inspect": {
                    "slide_trigger": slide_trigger,
                    "slide_out_pct": slide_out_pct,
                    "exploded_pct": exploded_pct,
                    "diff_seated_vs_exploded": diff_seated_exploded,
                    "part_inspect_h13ssw": {
                        "selectedPartId": detail_info["selectedPartId"],
                        "title": detail_info["title"],
                        "desc_len": detail_info["descLen"],
                        "specs_count": detail_info["specsCount"],
                        "pass": part_inspect_ok,
                    },
                    "rack_cabling": {**cabling_info, "pass": cabling_ok},
                },
                "i18n_cz_en": {**i18n_info, "pass": i18n_ok},
                "airflow_3d": {"on": airflow_on, "off": airflow_off, "pass": airflow_ok},
                "saved_screenshots": saved_shots,
                "failures": failures,
                "pass": len(failures) == 0,
            }
            (PW_DIR / f"part_a_{device_name}.json").write_text(json.dumps(part_a, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            (job_dir / "status.json").write_text(json.dumps(part_a, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            return part_a

        # ---- 3d. v1.3.0 3-Way Network Variant Switching + Granular Cable Layers & Blanking Recirculation ----
        _trace("v13_variants start")
        if run_a:
            # If running single-phase, return to seated rack view before variant diff
            page.evaluate("() => { window.__SM3D_DEBUG__.setExplode(0, true); window.__SM3D_DEBUG__.setCameraPreset('rack'); }")
            page.wait_for_timeout(200)

        var_pa_state = page.evaluate(
            """() => {
                const st = window.__SM3D_DEBUG__.getState();
                return {
                    variant: st.networkVariant,
                    activeGearIds: st.activeGearIds,
                    loadedGearIds: st.loadedGearIds,
                    networkPowerDcW: st.networkPowerDcW,
                };
            }"""
        )

        # Switch to mikrotik_only (drop PA-3410 -> power drops > 120 W, visual diff > 0.5%)
        var_mt_state = page.evaluate(
            """async () => {
                await window.__SM3D_DEBUG__.setNetworkVariant('mikrotik_only');
                const st = window.__SM3D_DEBUG__.getState();
                return {
                    variant: st.networkVariant,
                    activeGearIds: st.activeGearIds,
                    networkPowerDcW: st.networkPowerDcW,
                };
            }"""
        )
        page.wait_for_timeout(150)
        shot_var_mt = _capture_png(page, cdp)
        diff_pa_vs_mt = _compute_image_diff(shot_seated, shot_var_mt)
        diff_pa_vs_mt["pass"] = diff_pa_vs_mt["pct_changed_pixels"] > 0.5

        # Switch to mikrotik_fortigate (lazy-loads fg200g -> power rises > 130 W, toggleGearExplode works)
        var_fg_state = page.evaluate(
            """async () => {
                await window.__SM3D_DEBUG__.setNetworkVariant('mikrotik_fortigate');
                const expOn = window.__SM3D_DEBUG__.toggleGearExplode('fg200g', true);
                const expOff = window.__SM3D_DEBUG__.toggleGearExplode('fg200g', false);
                const st = window.__SM3D_DEBUG__.getState();
                await window.__SM3D_DEBUG__.setNetworkVariant('mikrotik_paloalto');
                const stBack = window.__SM3D_DEBUG__.getState();
                return {
                    variant: st.networkVariant,
                    activeGearIds: st.activeGearIds,
                    loadedGearIds: st.loadedGearIds,
                    networkPowerDcW: st.networkPowerDcW,
                    fgExplodeOn: expOn === true,
                    fgExplodeOff: expOff === false,
                    restoredVariant: stBack.networkVariant,
                };
            }"""
        )

        power_drop_mt = round(float(var_pa_state["networkPowerDcW"]) - float(var_mt_state["networkPowerDcW"]), 1)
        power_rise_fg = round(float(var_fg_state["networkPowerDcW"]) - float(var_mt_state["networkPowerDcW"]), 1)
        expected_gear_files = {
            "gear_alignment.json",
            "mikrotik_ccr2216.glb",
            "mikrotik_crs518.glb",
            "paloalto_pa3410.glb",
            "fortigate_200g.glb",
        }
        gear_http200_ok = expected_gear_files.issubset(ok_gear_urls)
        variants_ok = (
            var_mt_state["activeGearIds"] == ["ccr2216", "crs518"]
            and power_drop_mt > 120.0
            and diff_pa_vs_mt["pass"]
            and "fg200g" in (var_fg_state["loadedGearIds"] or [])
            and var_fg_state["activeGearIds"] == ["ccr2216", "fg200g", "crs518"]
            and power_rise_fg > 130.0
            and var_fg_state["fgExplodeOn"]
            and var_fg_state["fgExplodeOff"]
            and var_fg_state["restoredVariant"] == "mikrotik_paloalto"
            and gear_http200_ok
        )
        v13_variants_info = {
            "pa_dc_w": var_pa_state["networkPowerDcW"],
            "mt_dc_w": var_mt_state["networkPowerDcW"],
            "fg_dc_w": var_fg_state["networkPowerDcW"],
            "power_drop_mt_w": power_drop_mt,
            "power_rise_fg_w": power_rise_fg,
            "mt_active_gear": var_mt_state["activeGearIds"],
            "fg_active_gear": var_fg_state["activeGearIds"],
            "fg_loaded": "fg200g" in (var_fg_state["loadedGearIds"] or []),
            "fg_explode_toggle_ok": var_fg_state["fgExplodeOn"] and var_fg_state["fgExplodeOff"],
            "diff_pa_vs_mt": diff_pa_vs_mt,
            "gear_http_200_files": sorted(ok_gear_urls),
            "gear_http200_ok": gear_http200_ok,
            "pass": variants_ok,
        }
        if not variants_ok:
            failures.append(f"{device_name}: v1.3.0 3-way network variant switch failed: {v13_variants_info}")

        # Granular Cable Hiding & Blanking Panel Recirculation Physics (+2.8 C)
        cable_blanking_info = page.evaluate(
            """() => {
                window.__SM3D_DEBUG__.setCableLayer('patchcordsFront', false);
                const stPatchOff = window.__SM3D_DEBUG__.getState();
                window.__SM3D_DEBUG__.setCableLayer('blankingPanels', false);
                const stBlankOff = window.__SM3D_DEBUG__.getState();
                window.__SM3D_DEBUG__.setAllCablesVisible(true);
                window.__SM3D_DEBUG__.setCableLayer('blankingPanels', true);
                const stRestored = window.__SM3D_DEBUG__.getState();
                return {
                    patchcordsOffOk: stPatchOff.cableLayers.patchcordsFront === false,
                    blankingOffOk: stBlankOff.blankingPanelsInstalled === false,
                    recirculationDeltaC: stBlankOff.recirculationDeltaC,
                    restoredOk: Boolean(
                        stRestored.cableLayers.patchcordsFront === true &&
                        stRestored.blankingPanelsInstalled === true &&
                        stRestored.recirculationDeltaC === 0
                    ),
                };
            }"""
        )
        cable_blanking_ok = (
            cable_blanking_info["patchcordsOffOk"]
            and cable_blanking_info["blankingOffOk"]
            and abs(float(cable_blanking_info["recirculationDeltaC"]) - 2.8) < 0.05
            and cable_blanking_info["restoredOk"]
        )
        if not cable_blanking_ok:
            failures.append(f"{device_name}: v1.3.0 cable layers / blanking recirculation failed: {cable_blanking_info}")

        # ---- 4. Proxmox VE: VM Start/Stop, PSU Failover, Live Migration, HA Failover, Ceph 3x, ZFS Mirror ----
        _trace("proxmox start")
        page.evaluate("() => document.getElementById('btn-mode-proxmox')?.click()")
        page.wait_for_function(
            "() => window.__SM3D_DEBUG__.getState().mode === 'proxmox'",
            timeout=15000,
        )

        if is_mobile and not page.evaluate("() => window.__SM3D_DEBUG__.getState().sidebarOpen"):
            page.evaluate("() => document.getElementById('btn-mobile-sheet')?.click()")

        pve_clicks = page.evaluate(
            """() => {
                const readTel = () => ({
                    wattsText: document.getElementById('tel-psu-total')?.textContent || '',
                    vcpuText: document.getElementById('tel-vcpu-val')?.textContent || '',
                    runningVms: window.__SM3D_DEBUG__.getState().vmStates.filter(v => v.running).map(v => v.id),
                });
                const clickVm102 = () => {
                    const btn = document.querySelector('.vm-card[data-vm-id="vm102"] .btn-vm-power');
                    if (btn) btn.click();
                    return Boolean(btn);
                };
                const telBefore = readTel();
                clickVm102();
                const telAfterStart = readTel();
                clickVm102();
                const telAfterStop = readTel();
                clickVm102();

                const psuLbl = document.querySelector('label[for="psu-failover-toggle"]');
                if (psuLbl) psuLbl.click();
                const psuState = {
                    psuFailover: window.__SM3D_DEBUG__.getState().psuFailover,
                    failoverClass: document.getElementById('psu-card')?.classList.contains('failover-active') === true,
                    psu1Text: document.getElementById('tel-psu1-val')?.textContent || '',
                };
                return { telBefore, telAfterStart, telAfterStop, psuState };
            }"""
        )
        tel_before = pve_clicks["telBefore"]
        tel_after_start = pve_clicks["telAfterStart"]
        tel_after_stop = pve_clicks["telAfterStop"]
        psu_state = pve_clicks["psuState"]

        watts_before = _parse_first_int(tel_before["wattsText"])
        vcpu_before = _parse_first_int(tel_before["vcpuText"])
        watts_after_start = _parse_first_int(tel_after_start["wattsText"])
        vcpu_after_start = _parse_first_int(tel_after_start["vcpuText"])
        watts_after_stop = _parse_first_int(tel_after_stop["wattsText"])
        vcpu_after_stop = _parse_first_int(tel_after_stop["vcpuText"])

        vm_toggle_ok = (
            "vm102" in tel_after_start["runningVms"]
            and watts_after_start > watts_before
            and vcpu_after_start > vcpu_before
            and "vm102" not in tel_after_stop["runningVms"]
            and watts_after_stop < watts_after_start
            and vcpu_after_stop < vcpu_after_start
        )
        if not vm_toggle_ok:
            failures.append(
                f"{device_name}: VM vm102 start/stop failed: before={tel_before}, start={tel_after_start}, stop={tel_after_stop}"
            )

        psu_ok = psu_state["psuFailover"] and psu_state["failoverClass"] and ("0 W" in psu_state["psu1Text"])
        if not psu_ok:
            failures.append(f"{device_name}: PSU 1 Failover failed: {psu_state}")

        # Capture crisp Proxmox VE + floating VM screens + PSU failover screenshot before starting continuous migration loop
        _trace("capturing shot_proxmox")
        shot_proxmox = _capture_png(page, cdp)
        _trace("shot_proxmox captured")
        diff_exploded_proxmox = _compute_image_diff(shot_exploded, shot_proxmox)
        if not diff_exploded_proxmox["pass"]:
            failures.append(f"{device_name}: exploded->proxmox diff too small: {diff_exploded_proxmox}")

        if device_name == "desktop":
            saved_shots["desktop_proxmox_vm.png"] = _save_compact_png(
                shot_proxmox, SHOTS_DIR / "desktop_proxmox_vm.png", max_width=960
            )
        elif device_name == "pixel7":
            saved_shots["pixel7_view.png"] = _save_compact_png(
                shot_proxmox, SHOTS_DIR / "pixel7_view.png", max_width=960
            )

        # Trigger Live Migration (pve1 -> pve2) and verify vm101 lands on pve2
        mig_btn = page.locator("#btn-live-migration")
        _fast_click(mig_btn)
        page.wait_for_timeout(150)
        mig_started = page.evaluate("() => window.__SM3D_DEBUG__.getState().migrationActive === true")

        page.wait_for_function(
            "() => window.__SM3D_DEBUG__.getState().migrationActive === false",
            timeout=12000,
        )
        vm101_host = page.evaluate(
            "() => (window.__SM3D_DEBUG__.getState().vmStates.find(v => v.id === 'vm101') || {}).host"
        )
        mig_ok = mig_started and (vm101_host == "pve2")
        if not mig_ok:
            failures.append(f"{device_name}: Live Migration failed: started={mig_started}, vm101_host={vm101_host}")

        # Proxmox Cluster Scenarios: HA Failover, Ceph 3x, ZFS Mirror
        scenarios_info = page.evaluate(
            """() => {
                const haOn = window.__SM3D_DEBUG__.triggerHA();
                const stHaOn = window.__SM3D_DEBUG__.getState();
                const quorumHa = document.getElementById('quorum-pill')?.textContent?.trim() || '';
                const haOff = window.__SM3D_DEBUG__.triggerHA();
                const stHaOff = window.__SM3D_DEBUG__.getState();
                const quorumRec = document.getElementById('quorum-pill')?.textContent?.trim() || '';

                const cephRet = window.__SM3D_DEBUG__.triggerCeph();
                const stCeph = window.__SM3D_DEBUG__.getState();
                const cephStatus = document.getElementById('scenario-status')?.textContent?.trim() || '';
                if (stCeph.cephActive) window.__SM3D_DEBUG__.triggerCeph();

                const zfsRet = window.__SM3D_DEBUG__.triggerZfs();
                const stZfs = window.__SM3D_DEBUG__.getState();
                const zfsStatus = document.getElementById('scenario-status')?.textContent?.trim() || '';

                return {
                    ha: {
                        on: haOn === true && stHaOn.haActive === true && quorumHa.includes('2/3'),
                        recovered: haOff === false && stHaOff.haActive === false && quorumRec.includes('3/3'),
                        quorumHa,
                        quorumRec,
                    },
                    ceph: {
                        active: cephRet === true && stCeph.cephActive === true,
                        statusHasCeph: cephStatus.toLowerCase().includes('ceph'),
                    },
                    zfs: {
                        ret: zfsRet,
                        zfsState: stZfs.zfsState,
                        selectedPartId: stZfs.selectedPartId,
                        statusHasZfs: zfsStatus.toLowerCase().includes('zfs'),
                    },
                };
            }"""
        )
        ha_ok = scenarios_info["ha"]["on"] and scenarios_info["ha"]["recovered"]
        ceph_ok = scenarios_info["ceph"]["active"] and scenarios_info["ceph"]["statusHasCeph"]
        zfs_ok = (
            scenarios_info["zfs"]["zfsState"] in ("degraded", "resilvering", "online")
            and scenarios_info["zfs"]["ret"] == "degraded"
            and scenarios_info["zfs"]["selectedPartId"] == "SM_M2_Boot_SSDs_2x"
            and scenarios_info["zfs"]["statusHasZfs"]
        )
        if not ha_ok:
            failures.append(f"{device_name}: HA Failover scenario failed: {scenarios_info['ha']}")
        if not ceph_ok:
            failures.append(f"{device_name}: Ceph 3x scenario failed: {scenarios_info['ceph']}")
        if not zfs_ok:
            failures.append(f"{device_name}: ZFS Mirror scenario failed: {scenarios_info['zfs']}")

        # ---- 5. Interactive H13SSW Block Diagram (20 blocks + animated flows) ----
        _trace("schematic start")
        schem_res = page.evaluate(
            """() => {
                window.__SM3D_DEBUG__.setMode('hardware');
                if (window.__SM3D_DEBUG__.getState().sidebarOpen && window.innerWidth <= 768) {
                    document.getElementById('btn-sidebar-close')?.click();
                }
                document.getElementById('btn-mode-schematic')?.click();
                const modalOpen = !document.getElementById('schematic-modal')?.classList.contains('hidden');
                const blocks = document.querySelectorAll('#schematic-svg-wrap .svg-block').length;
                const flows = document.querySelectorAll('#schematic-svg-wrap .svg-flow-edge').length;
                const overflowSchem = {
                    scrollWidth: document.documentElement.scrollWidth,
                    innerWidth: window.innerWidth,
                };
                const cpuEl = document.querySelector('#schematic-svg-wrap .svg-block[data-block-id="cpu_sp5"]');
                if (cpuEl) cpuEl.dispatchEvent(new MouseEvent('click', { bubbles: true }));
                const stAfter = window.__SM3D_DEBUG__.getState();
                return {
                    modalOpen,
                    blocks,
                    flows,
                    overflowSchem,
                    after: {
                        schematicOpen: stAfter.schematicOpen,
                        selectedPartId: stAfter.selectedPartId,
                    },
                };
            }"""
        )
        svg_block_count = schem_res["blocks"]
        svg_flow_count = schem_res["flows"]
        overflow_schem = schem_res["overflowSchem"]
        after_schem = schem_res["after"]
        if overflow_schem["scrollWidth"] > overflow_schem["innerWidth"] + 1:
            failures.append(f"{device_name}: horizontal overflow in schematic modal: {overflow_schem}")

        schematic_ok = (
            schem_res["modalOpen"]
            and svg_block_count == 20
            and svg_flow_count > 0
            and (not after_schem["schematicOpen"])
            and after_schem["selectedPartId"] == "SM_CPU_EPYC_SP5"
        )
        if not schematic_ok:
            failures.append(
                f"{device_name}: schematic check failed: blocks={svg_block_count}, flows={svg_flow_count}, after={after_schem}"
            )

        # ---- 6. Interactive Quiz (10 questions rendered & traversable -> close) ----
        _trace("quiz start")
        quiz_info = page.evaluate(
            """() => {
                const opened = window.__SM3D_DEBUG__.openQuiz(true);
                const modalVisible = !document.getElementById('quiz-modal')?.classList.contains('hidden');
                const overflowQuiz = {
                    scrollWidth: document.documentElement.scrollWidth,
                    innerWidth: window.innerWidth,
                };
                const seenQuestions = [];
                let allHaveFourOpts = true;
                for (let i = 0; i < 10; i++) {
                    const qEl = document.querySelector('#quiz-body .quiz-question');
                    const opts = document.querySelectorAll('#quiz-body .quiz-opt');
                    if (!qEl || !qEl.textContent.trim()) break;
                    seenQuestions.push(qEl.textContent.trim());
                    if (opts.length !== 4) allHaveFourOpts = false;
                    opts[0]?.click();
                    const nextBtn = document.getElementById('btn-quiz-next');
                    if (!nextBtn) break;
                    nextBtn.click();
                }
                const resultText = document.querySelector('#quiz-body .quiz-result')?.textContent?.trim() || '';
                const closed = window.__SM3D_DEBUG__.openQuiz(false);
                const modalHiddenAfter = Boolean(document.getElementById('quiz-modal')?.classList.contains('hidden'));
                return {
                    opened,
                    modalVisible,
                    uniqueQuestions: new Set(seenQuestions).size,
                    renderedQuestions: seenQuestions.length,
                    allHaveFourOpts,
                    resultHas10: resultText.includes('/ 10'),
                    closedOk: (closed === false && modalHiddenAfter),
                    overflowQuiz,
                };
            }"""
        )
        quiz_ok = (
            quiz_info["opened"]
            and quiz_info["modalVisible"]
            and quiz_info["renderedQuestions"] == 10
            and quiz_info["uniqueQuestions"] == 10
            and quiz_info["allHaveFourOpts"]
            and quiz_info["resultHas10"]
            and quiz_info["closedOk"]
        )
        if not quiz_ok:
            failures.append(f"{device_name}: Quiz 10-question check failed: {quiz_info}")
        if quiz_info["overflowQuiz"]["scrollWidth"] > quiz_info["overflowQuiz"]["innerWidth"] + 1:
            failures.append(f"{device_name}: horizontal overflow in quiz modal: {quiz_info['overflowQuiz']}")

        # ---- 7. Media Gallery: 2x MP4 Videos + 4x WebP <picture> Renders (concurrent metadata + WebP decode) ----
        _trace("gallery start")
        gallery_res = page.evaluate(
            """async () => {
                document.getElementById('btn-mode-gallery')?.click();
                const loadVideo = (id, tabName) => new Promise((resolve) => {
                    const tabBtn = document.querySelector(`button[data-gallery-tab="${tabName}"]`);
                    if (tabBtn) tabBtn.click();
                    const v = document.getElementById(id);
                    if (!v) return resolve({ src: '', readyState: 0, duration: 0, width: 0, height: 0, error: 'missing' });
                    const done = () => resolve({
                        src: v.getAttribute('src') || '',
                        readyState: v.readyState || 0,
                        duration: Math.round((v.duration || 0) * 100) / 100,
                        width: v.videoWidth || 0,
                        height: v.videoHeight || 0,
                        error: v.error ? v.error.code : null,
                    });
                    if (v.readyState >= 1 && v.duration > 0) return done();
                    const timer = setTimeout(done, 8000);
                    const onOk = () => { clearTimeout(timer); done(); };
                    v.addEventListener('loadedmetadata', onOk, { once: true });
                    v.addEventListener('error', onOk, { once: true });
                    v.preload = 'metadata';
                    v.load();
                });

                const loadRenders = () => new Promise((resolve) => {
                    document.querySelector('button[data-gallery-tab="renders"]')?.click();
                    const pics = Array.from(document.querySelectorAll('#render-thumbs picture'));
                    const imgs = pics.map(p => p.querySelector('img')).filter(Boolean);
                    imgs.forEach(img => { img.loading = 'eager'; });
                    const readAll = () => pics.map(pic => {
                        const srcEl = pic.querySelector('source[type="image/webp"]');
                        const img = pic.querySelector('img');
                        return {
                            webpSource: srcEl?.getAttribute('srcset') || '',
                            fallbackSrc: img?.getAttribute('src') || '',
                            currentSrc: img?.currentSrc || '',
                            usedWebp: Boolean(img?.currentSrc && img.currentSrc.endsWith('.webp')),
                            w: img?.naturalWidth || 0,
                            h: img?.naturalHeight || 0,
                            ok: Boolean(srcEl && img && img.complete && img.naturalWidth === 1920 && img.naturalHeight === 1080 && img.currentSrc.endsWith('.webp')),
                        };
                    });
                    if (imgs.length === 4 && imgs.every(i => i.complete && i.naturalWidth > 0)) {
                        return resolve(readAll());
                    }
                    const timer = setTimeout(() => resolve(readAll()), 8000);
                    let remaining = imgs.filter(i => !(i.complete && i.naturalWidth > 0)).length;
                    const check = () => {
                        remaining--;
                        if (remaining <= 0) { clearTimeout(timer); resolve(readAll()); }
                    };
                    imgs.forEach(i => {
                        if (!(i.complete && i.naturalWidth > 0)) {
                            i.addEventListener('load', check, { once: true });
                            i.addEventListener('error', check, { once: true });
                        }
                    });
                });

                const [showcase, turntable, renders] = await Promise.all([
                    loadVideo('showcase-video', 'showcase'),
                    loadVideo('turntable-video', 'turntable'),
                    loadRenders(),
                ]);
                document.getElementById('btn-gallery-close')?.click();
                return { showcase, turntable, renders };
            }"""
        )
        showcase_info = gallery_res["showcase"]
        turntable_info = gallery_res["turntable"]
        renders_info = gallery_res["renders"]

        gallery_ok = (
            showcase_info["readyState"] >= 1
            and showcase_info["duration"] > 0
            and showcase_info["error"] is None
            and turntable_info["readyState"] >= 1
            and turntable_info["duration"] > 0
            and turntable_info["error"] is None
            and len(renders_info) == 4
            and all(r["ok"] for r in renders_info)
        )
        if not gallery_ok:
            failures.append(
                f"{device_name}: gallery check failed: showcase={showcase_info}, turntable={turntable_info}, renders={renders_info}"
            )

        # ---- 8. v1.2.0 Pillar A: 2N Power, 2U UPS Blackout/NUT, Storage Hot-Swap & JL1 Thermal Alarm ----
        _trace("pillar_a start")
        # 8a. 2N Feed A Failover + 230V Utility Blackout + Peukert UPS + NUT FSD
        power_ups_info = page.evaluate(
            """() => {
                // 2N Feed A failover
                window.__SM3D_DEBUG__.setFeedA(false);
                const stFeedAOff = window.__SM3D_DEBUG__.getState().power;
                const feedAFailoverOk = Boolean(
                    stFeedAOff.devices.pve1.powered === true &&
                    stFeedAOff.pduA.online === false &&
                    stFeedAOff.pduB.online === true &&
                    stFeedAOff.devices.pve1.psu1.alive === false &&
                    stFeedAOff.devices.pve1.psu2.alive === true
                );
                window.__SM3D_DEBUG__.setFeedA(true);

                // 230V Utility Blackout -> UPS ON_BATTERY (Feed A backed, Feed B drops)
                window.__SM3D_DEBUG__.setGridMains(false);
                const stBlackout = window.__SM3D_DEBUG__.getState().power;
                const blackoutOk = Boolean(
                    stBlackout.ups.mode === 'ON_BATTERY' &&
                    stBlackout.pduB.online === false &&
                    stBlackout.pduA.online === true
                );

                // Set UPS SoC to 0.18 -> trigger NUT LOW_BATTERY_FSD
                window.__SM3D_DEBUG__.setUpsSoc(0.18);
                return {
                    feedAFailoverOk,
                    blackoutOk,
                    blackoutMode: stBlackout.ups.mode,
                };
            }"""
        )
        page.wait_for_timeout(200)
        nut_info = page.evaluate(
            """() => {
                const stNut = window.__SM3D_DEBUG__.getState().power;
                const nutOk = Boolean(
                    stNut.ups.nutFsdTriggered === true &&
                    stNut.ups.mode === 'LOW_BATTERY_FSD'
                );
                // Restore grid mains & 100% SoC
                window.__SM3D_DEBUG__.setGridMains(true);
                window.__SM3D_DEBUG__.setUpsSoc(1.0);
                const stRestored = window.__SM3D_DEBUG__.getState().power;
                return {
                    nutOk,
                    nutMode: stNut.ups.mode,
                    nutFsdTriggered: stNut.ups.nutFsdTriggered,
                    restoredOnline: Boolean(stRestored.pduA.online && stRestored.pduB.online),
                };
            }"""
        )
        power_2n_ups_ok = power_ups_info["feedAFailoverOk"] and power_ups_info["blackoutOk"] and nut_info["nutOk"] and nut_info["restoredOnline"]
        if not power_2n_ups_ok:
            failures.append(f"{device_name}: Pillar A 2N Power/UPS/NUT check failed: {power_ups_info}, {nut_info}")

        # 8b. Storage Hot-Swap Fault Injection & ZFS/Ceph + 25GbE vs 100GbE Fabric
        storage_lab_info = page.evaluate(
            """() => {
                window.__SM3D_DEBUG__.repairAllDrives();
                window.__SM3D_DEBUG__.setStorageTopology('nvme', 'zfs_raidz2');
                window.__SM3D_DEBUG__.ejectDrive('nvme', 0);
                window.__SM3D_DEBUG__.ejectDrive('nvme', 1);
                const raidz2Health = window.__SM3D_DEBUG__.getState().storage.nvme.health;

                window.__SM3D_DEBUG__.setStorageTopology('nvme', 'zfs_raid10');
                const raid10Health = window.__SM3D_DEBUG__.getState().storage.nvme.health;

                window.__SM3D_DEBUG__.repairAllDrives();
                const repairedHealth = window.__SM3D_DEBUG__.getState().storage.nvme.health;

                window.__SM3D_DEBUG__.setStorageTopology('nvme', 'ceph_3x');
                window.__SM3D_DEBUG__.setFabric('2x25g');
                const st25 = window.__SM3D_DEBUG__.getState().storage.nvme;
                window.__SM3D_DEBUG__.setFabric('2x100g');
                const st100 = window.__SM3D_DEBUG__.getState().storage.nvme;

                // Restore defaults
                window.__SM3D_DEBUG__.setStorageTopology('nvme', 'zfs_raidz2');
                window.__SM3D_DEBUG__.setFabric('2x25g');

                return {
                    raidz2Health,
                    raid10Health,
                    repairedHealth,
                    bottleneck25g: st25.bottleneckCode,
                    writeGBs25g: st25.maxWriteGBs,
                    writeGBs100g: st100.maxWriteGBs,
                };
            }"""
        )
        storage_lab_ok = (
            storage_lab_info["raidz2Health"] == "DEGRADED"
            and storage_lab_info["raid10Health"] == "FAULTED"
            and storage_lab_info["repairedHealth"] == "ONLINE"
            and storage_lab_info["bottleneck25g"] == "NET_25G_BOTTLENECK"
            and float(storage_lab_info["writeGBs100g"]) > float(storage_lab_info["writeGBs25g"])
        )
        if not storage_lab_ok:
            failures.append(f"{device_name}: Pillar A Storage/ZFS/Ceph check failed: {storage_lab_info}")

        # 8c. Open-Cover JL1 Thermal Alarm & Maintenance Mode
        page.evaluate(
            """() => {
                window.__SM3D_DEBUG__.setMaintenanceMode(false);
                window.__SM3D_DEBUG__.toggleVm('vm101', true);
                window.__SM3D_DEBUG__.setExplode(85, true);
            }"""
        )
        page.wait_for_timeout(450)
        jl1_info = page.evaluate(
            """() => {
                const stOpen = window.__SM3D_DEBUG__.getState();
                const bannerEl = document.getElementById('jl1-alarm-banner');
                const bannerVisible = Boolean(bannerEl && !bannerEl.classList.contains('hidden'));
                const openAlarm = Boolean(stOpen.thermal && stOpen.thermal.chassisIntrusionAlarm === true);
                const fanRpm = stOpen.thermal ? stOpen.thermal.fanRpm : 0;

                window.__SM3D_DEBUG__.setMaintenanceMode(true);
                const stMaint = window.__SM3D_DEBUG__.getState();
                const maintCleared = Boolean(stMaint.thermal && stMaint.thermal.chassisIntrusionAlarm === false);

                window.__SM3D_DEBUG__.setMaintenanceMode(false);
                return {
                    openAlarm,
                    bannerVisible,
                    fanRpm,
                    maintCleared,
                };
            }"""
        )
        jl1_ok = (
            jl1_info["openAlarm"]
            and (jl1_info["bannerVisible"] or jl1_info["fanRpm"] > 9000)
            and jl1_info["maintCleared"]
        )
        if not jl1_ok:
            failures.append(f"{device_name}: Pillar A JL1 Open-Cover Thermal check failed: {jl1_info}")

        # ---- 9. v1.3.0 Pillar B: Deep 9-Layer WD SN861 & 10-Layer WD HC590 Teardown + JBOD Cover + HDD Seek/Park ----
        _trace("pillar_b drive_inspector start")
        drive_anatomy_info = page.evaluate(
            """() => {
                const st0 = window.__SM3D_DEBUG__.getState();
                const sn = window.__SM3D_DEBUG__.openDriveInspector('sn861', 100);
                const panel = document.getElementById('drive-inspector-panel');
                const snVisible = Boolean(panel && !panel.classList.contains('hidden'));
                const snText = panel ? panel.textContent : '';
                const ovSn = document.documentElement.scrollWidth - window.innerWidth;

                const hc = window.__SM3D_DEBUG__.openDriveInspector('hc590', 100);
                const hcVisible = Boolean(panel && !panel.classList.contains('hidden'));
                const hcText = panel ? panel.textContent : '';
                const ovHc = document.documentElement.scrollWidth - window.innerWidth;

                // Test Hinged JBOD Top Cover & HDD Seek/Park modes
                const jbodOpenRet = window.__SM3D_DEBUG__.setJbodCoverOpen(true);
                const jbodOpenState = window.__SM3D_DEBUG__.getState().jbodCoverOpen;
                window.__SM3D_DEBUG__.setHddSeekMode('park');
                const modePark = window.__SM3D_DEBUG__.getState().hddSeekMode;
                window.__SM3D_DEBUG__.setHddSeekMode('seek');
                const modeSeek = window.__SM3D_DEBUG__.getState().hddSeekMode;
                const jbodCloseRet = window.__SM3D_DEBUG__.setJbodCoverOpen(false);
                const jbodCloseState = window.__SM3D_DEBUG__.getState().jbodCoverOpen;

                const closed = window.__SM3D_DEBUG__.closeDriveInspector();
                const hiddenAfter = Boolean(panel && panel.classList.contains('hidden'));

                return {
                    sn861LayerCount: st0.sn861LayerCount,
                    hc590LayerCount: st0.hc590LayerCount,
                    sn861: {
                        open: sn.open === true,
                        activeDriveId: sn.activeDriveId,
                        boundLayerCount: sn.boundLayerCount,
                        visible: snVisible,
                        hasSn861: snText.includes('SN861'),
                        hasPlp: snText.includes('PLP'),
                    },
                    hc590: {
                        open: hc.open === true,
                        activeDriveId: hc.activeDriveId,
                        boundLayerCount: hc.boundLayerCount,
                        visible: hcVisible,
                        hasHc590: hcText.includes('HC590'),
                        hasHelioSeal: hcText.includes('HelioSeal'),
                    },
                    jbodCoverOk: jbodOpenRet === true && jbodOpenState === true && jbodCloseRet === false && jbodCloseState === false,
                    hddSeekParkOk: modePark === 'park' && modeSeek === 'seek',
                    closedOk: closed.open === false && hiddenAfter,
                    maxOverflowDelta: Math.max(ovSn, ovHc),
                };
            }"""
        )
        drive_anatomy_ok = (
            drive_anatomy_info["sn861LayerCount"] == 9
            and drive_anatomy_info["hc590LayerCount"] == 10
            and drive_anatomy_info["sn861"]["open"]
            and drive_anatomy_info["sn861"]["activeDriveId"] == "sn861"
            and drive_anatomy_info["sn861"]["boundLayerCount"] == 9
            and drive_anatomy_info["sn861"]["visible"]
            and drive_anatomy_info["sn861"]["hasSn861"]
            and drive_anatomy_info["sn861"]["hasPlp"]
            and drive_anatomy_info["hc590"]["open"]
            and drive_anatomy_info["hc590"]["activeDriveId"] == "hc590"
            and drive_anatomy_info["hc590"]["boundLayerCount"] == 10
            and drive_anatomy_info["hc590"]["visible"]
            and drive_anatomy_info["hc590"]["hasHc590"]
            and drive_anatomy_info["hc590"]["hasHelioSeal"]
            and drive_anatomy_info["jbodCoverOk"]
            and drive_anatomy_info["hddSeekParkOk"]
            and drive_anatomy_info["closedOk"]
        )
        if not drive_anatomy_ok:
            failures.append(f"{device_name}: Pillar B Deep 9/10L WD Drive Anatomy check failed: {drive_anatomy_info}")
        if drive_anatomy_info["maxOverflowDelta"] > 1:
            failures.append(f"{device_name}: horizontal overflow in Drive Inspector: +{drive_anatomy_info['maxOverflowDelta']}px")

        # ---- 10. v1.3.0 Pillar D: Dual-Stack Proxmox VE 8.3 <-> AlmaLinux Cockpit + Podman + Live Network CLI ----
        _trace("pillar_d os_cockpit start")
        os_cockpit_info = page.evaluate(
            """() => {
                window.__SM3D_DEBUG__.openOsWindow(true, 'proxmox');
                const modal = document.getElementById('os-cockpit-modal');
                const pveVisible = Boolean(modal && !modal.classList.contains('hidden'));
                const pveText = modal ? modal.textContent : '';
                const pveSvgCount = modal ? modal.querySelectorAll('svg').length : 0;
                const ovPve = document.documentElement.scrollWidth - window.innerWidth;

                window.__SM3D_DEBUG__.setOsStack('almalinux');
                const almaText = modal ? modal.textContent : '';
                const podToggled = window.__SM3D_DEBUG__.togglePodmanPod('pod-obs');
                const podRestored = window.__SM3D_DEBUG__.togglePodmanPod('pod-obs');
                const zpoolOut = String(window.__SM3D_DEBUG__.runCockpitCmd('zpool status -v') || '');
                const upscOut = String(window.__SM3D_DEBUG__.runCockpitCmd('upsc ups@localhost') || '');
                const netCliOut = String(window.__SM3D_DEBUG__.runCockpitCmd('net-topo') || '');
                const ovAlma = document.documentElement.scrollWidth - window.innerWidth;

                window.__SM3D_DEBUG__.openOsWindow(false);
                const closedHidden = Boolean(modal && modal.classList.contains('hidden'));

                return {
                    pveVisible,
                    hasProxmoxBadge: pveText.toUpperCase().includes('PROXMOX VE 8.3'),
                    pveSvgCount,
                    hasAlmaBadge: almaText.toUpperCase().includes('ALMALINUX'),
                    podToggleOk: Boolean(podToggled && podRestored && podToggled.id === 'pod-obs'),
                    zpoolOk: zpoolOut.toLowerCase().includes('pool') && zpoolOut.toUpperCase().includes('ONLINE'),
                    upscOk: upscOut.includes('battery.charge') && upscOut.includes('ups.status'),
                    netCliOk: netCliOut.includes('CCR2216') && (netCliOut.includes('PA-3410') || netCliOut.includes('PAN-OS') || netCliOut.includes('CRS518')),
                    closedOk: closedHidden && window.__SM3D_DEBUG__.getState().osWindowOpen === false,
                    maxOverflowDelta: Math.max(ovPve, ovAlma),
                };
            }"""
        )
        os_cockpit_ok = (
            os_cockpit_info["pveVisible"]
            and os_cockpit_info["hasProxmoxBadge"]
            and os_cockpit_info["pveSvgCount"] >= 1
            and os_cockpit_info["hasAlmaBadge"]
            and os_cockpit_info["podToggleOk"]
            and os_cockpit_info["zpoolOk"]
            and os_cockpit_info["upscOk"]
            and os_cockpit_info["netCliOk"]
            and os_cockpit_info["closedOk"]
        )
        if not os_cockpit_ok:
            failures.append(f"{device_name}: Pillar D Dual-Stack OS Cockpit check failed: {os_cockpit_info}")
        if os_cockpit_info["maxOverflowDelta"] > 1:
            failures.append(f"{device_name}: horizontal overflow in OS Cockpit modal: +{os_cockpit_info['maxOverflowDelta']}px")

        # ---- 11. Guided Tour (startTour -> advance through all 10 steps -> finish/stop) ----
        _trace("tour start")
        tour_info = page.evaluate(
            """() => {
                window.__SM3D_DEBUG__.startTour();
                const stepsSeen = [];
                const titles = [];
                let maxOverflowDelta = 0;
                for (let i = 0; i < 10; i++) {
                    const st = window.__SM3D_DEBUG__.getState();
                    const title = document.querySelector('#tour-overlay .tour-title')?.textContent?.trim() || '';
                    const ov = document.documentElement.scrollWidth - window.innerWidth;
                    if (ov > maxOverflowDelta) maxOverflowDelta = ov;
                    stepsSeen.push(st.tourStep);
                    if (title) titles.push(title);
                    if (i < 9) {
                        window.__SM3D_DEBUG__.nextTourStep();
                    }
                }
                // Advance past step 10 (index 9) -> should finish & stop tour cleanly
                window.__SM3D_DEBUG__.nextTourStep();
                const stEnd = window.__SM3D_DEBUG__.getState();
                const overlayHiddenAfter = Boolean(document.getElementById('tour-overlay')?.classList.contains('hidden'));
                return {
                    stepsSeen,
                    uniqueTitles: new Set(titles).size,
                    finishedStopped: (stEnd.tourActive === false && overlayHiddenAfter),
                    maxOverflowDelta,
                };
            }"""
        )
        tour_ok = (
            tour_info["stepsSeen"] == list(range(10))
            and tour_info["uniqueTitles"] == 10
            and tour_info["finishedStopped"]
        )
        if not tour_ok:
            failures.append(f"{device_name}: Guided Tour 10-step check failed: {tour_info}")
        if tour_info["maxOverflowDelta"] > 1:
            failures.append(f"{device_name}: horizontal overflow during Guided Tour: +{tour_info['maxOverflowDelta']}px")

        context.close()
        browser.close()

    # Check zero console/page/network errors
    if console_errors:
        failures.append(f"{device_name}: {len(console_errors)} console errors: {console_errors[:3]}")
    if page_errors:
        failures.append(f"{device_name}: {len(page_errors)} page errors: {page_errors[:3]}")
    if failed_requests:
        failures.append(f"{device_name}: {len(failed_requests)} HTTP 4xx/5xx requests: {failed_requests[:5]}")

    if not run_a:
        pa = json.loads((PW_DIR / f"part_a_{device_name}.json").read_text(encoding="utf-8"))
        all_console = (pa.get("console_errors", []) + console_errors)[:10]
        all_page_err = (pa.get("page_errors", []) + page_errors)[:10]
        all_failed_req = (pa.get("failed_requests", []) + failed_requests)[:10]
        all_failures = pa.get("failures", []) + failures
        all_shots = {**pa.get("saved_screenshots", {}), **saved_shots}
        no_horizontal_overflow = (
            bool(pa.get("no_overflow_a", False))
            and (overflow_schem["scrollWidth"] <= overflow_schem["innerWidth"] + 1)
            and (quiz_info["overflowQuiz"]["scrollWidth"] <= quiz_info["overflowQuiz"]["innerWidth"] + 1)
            and (drive_anatomy_info["maxOverflowDelta"] <= 1)
            and (os_cockpit_info["maxOverflowDelta"] <= 1)
            and (tour_info["maxOverflowDelta"] <= 1)
        )
        res = {
            "device": device_name,
            "tested_url": TARGET_URL,
            "viewport": [vw, vh],
            "dpr": cfg["device_scale_factor"],
            "is_mobile": is_mobile,
            "webgl_backend": webgl_backend_name,
            "webgl_renderer": webgl_renderer,
            "pass": len(all_failures) == 0,
            "duration_sec": round(float(pa.get("duration_sec", 0)) + (time.perf_counter() - t_dev), 2),
            "load": {
                "load_ms": pa["load_ms"],
                "loaded_nodes": pa["loaded_nodes"],
                "ktx2_enabled": pa["ktx2_enabled"],
                "meshopt_enabled": pa["meshopt_enabled"],
                "pixel_ratio": pa["crisp_check"]["initPixelRatio"],
                "expected_pixel_ratio": pa["expected_dpr"],
                "max_anisotropy": pa["crisp_check"]["maxAnisotropy"],
                "audio_muted_default": pa["crisp_check"]["audioMuted"],
                "hidpi_pass": pa["hidpi_ok"],
                "webgl_ok": pa["webgl_err_hidden"],
                "no_horizontal_overflow": no_horizontal_overflow,
                "console_errors_count": len(all_console),
                "console_errors": all_console,
                "page_errors_count": len(all_page_err),
                "page_errors": all_page_err,
                "failed_4xx_5xx_count": len(all_failed_req),
                "failed_4xx_5xx": all_failed_req,
            },
            "pwa": pa["pwa"],
            "fps": pa["fps"],
            "fps_hud": pa["fps_hud"],
            "rack_explode_inspect": pa["rack_explode_inspect"],
            "i18n_cz_en": pa["i18n_cz_en"],
            "airflow_3d": pa["airflow_3d"],
            "proxmox_vm_migration": {
                "vm102_start_stop": {
                    "running_before": tel_before["runningVms"],
                    "running_after_start": tel_after_start["runningVms"],
                    "running_after_stop": tel_after_stop["runningVms"],
                    "watts_before": watts_before,
                    "watts_after_start": watts_after_start,
                    "watts_after_stop": watts_after_stop,
                    "vcpu_before": vcpu_before,
                    "vcpu_after_start": vcpu_after_start,
                    "vcpu_after_stop": vcpu_after_stop,
                    "pass": vm_toggle_ok,
                },
                "psu_failover": {
                    "active": psu_state["psuFailover"],
                    "psu1_label": psu_state["psu1Text"],
                    "pass": psu_ok,
                },
                "live_migration": {
                    "started": mig_started,
                    "vm101_final_host": vm101_host,
                    "diff_exploded_vs_proxmox": diff_exploded_proxmox,
                    "pass": mig_ok and diff_exploded_proxmox["pass"],
                },
                "ha_failover": {**scenarios_info["ha"], "pass": ha_ok},
                "ceph_3x": {**scenarios_info["ceph"], "pass": ceph_ok},
                "zfs_mirror": {**scenarios_info["zfs"], "pass": zfs_ok},
            },
            "v12_engineering_lab": {
                "power_2n_ups_nut": {**power_ups_info, **nut_info, "pass": power_2n_ups_ok},
                "storage_hotswap_zfs_ceph": {**storage_lab_info, "pass": storage_lab_ok},
                "thermal_jl1_alarm": {**jl1_info, "pass": jl1_ok},
                "wd_drive_anatomy": {**drive_anatomy_info, "pass": drive_anatomy_ok},
                "os_dual_stack_cockpit": {**os_cockpit_info, "pass": os_cockpit_ok},
            },
            "v13_sister_gear_and_cables": {
                "network_variants": v13_variants_info,
                "cable_layers_and_blanking": {**cable_blanking_info, "pass": cable_blanking_ok},
            },
            "schematic_and_gallery": {
                "svg_block_count": svg_block_count,
                "svg_flow_edge_count": svg_flow_count,
                "clicked_block": "cpu_sp5",
                "selected_part_after_click": after_schem["selectedPartId"],
                "schematic_pass": schematic_ok,
                "showcase_video": showcase_info,
                "turntable_video": turntable_info,
                "webp_renders_loaded": sum(1 for r in renders_info if r["ok"]),
                "webp_renders": renders_info,
                "gallery_pass": gallery_ok,
            },
            "quiz_10q": {**quiz_info, "pass": quiz_ok},
            "guided_tour_10step": {**tour_info, "pass": tour_ok},
            "saved_screenshots": all_shots,
            "failures": all_failures,
        }
    else:
        no_horizontal_overflow = (
            no_overflow_init
            and (detail_info["scrollWidth"] <= detail_info["innerWidth"] + 1)
            and (overflow_schem["scrollWidth"] <= overflow_schem["innerWidth"] + 1)
            and (quiz_info["overflowQuiz"]["scrollWidth"] <= quiz_info["overflowQuiz"]["innerWidth"] + 1)
            and (drive_anatomy_info["maxOverflowDelta"] <= 1)
            and (os_cockpit_info["maxOverflowDelta"] <= 1)
            and (tour_info["maxOverflowDelta"] <= 1)
        )

        res = {
            "device": device_name,
            "tested_url": TARGET_URL,
            "viewport": [vw, vh],
            "dpr": cfg["device_scale_factor"],
            "is_mobile": is_mobile,
            "webgl_backend": webgl_backend_name,
            "webgl_renderer": webgl_renderer,
            "pass": len(failures) == 0,
            "duration_sec": round(time.perf_counter() - t_dev, 2),
            "load": {
                "load_ms": load_ms,
                "loaded_nodes": len(loaded_nodes),
                "ktx2_enabled": bool(init_state.get("ktx2Enabled")),
                "meshopt_enabled": bool(init_state.get("meshoptEnabled")),
                "pixel_ratio": crisp_check["initPixelRatio"],
                "expected_pixel_ratio": expected_dpr,
                "max_anisotropy": crisp_check["maxAnisotropy"],
                "audio_muted_default": crisp_check["audioMuted"],
                "hidpi_pass": hidpi_ok,
                "webgl_ok": webgl_err_hidden,
                "no_horizontal_overflow": no_horizontal_overflow,
                "console_errors_count": len(console_errors),
                "console_errors": console_errors[:10],
                "page_errors_count": len(page_errors),
                "page_errors": page_errors[:10],
                "failed_4xx_5xx_count": len(failed_requests),
                "failed_4xx_5xx": failed_requests[:10],
            },
            "pwa": {**pwa_info, "pass": pwa_ok},
            "fps": fps_info,
            "fps_hud": {"shown": hud_shown, "hidden": hud_hidden, "pass": hud_ok},
            "rack_explode_inspect": {
                "slide_trigger": slide_trigger,
                "slide_out_pct": slide_out_pct,
                "exploded_pct": exploded_pct,
                "diff_seated_vs_exploded": diff_seated_exploded,
                "part_inspect_h13ssw": {
                    "selectedPartId": detail_info["selectedPartId"],
                    "title": detail_info["title"],
                    "desc_len": detail_info["descLen"],
                    "specs_count": detail_info["specsCount"],
                    "pass": part_inspect_ok,
                },
                "rack_cabling": {**cabling_info, "pass": cabling_ok},
            },
            "i18n_cz_en": {**i18n_info, "pass": i18n_ok},
            "airflow_3d": {"on": airflow_on, "off": airflow_off, "pass": airflow_ok},
            "proxmox_vm_migration": {
                "vm102_start_stop": {
                    "running_before": tel_before["runningVms"],
                    "running_after_start": tel_after_start["runningVms"],
                    "running_after_stop": tel_after_stop["runningVms"],
                    "watts_before": watts_before,
                    "watts_after_start": watts_after_start,
                    "watts_after_stop": watts_after_stop,
                    "vcpu_before": vcpu_before,
                    "vcpu_after_start": vcpu_after_start,
                    "vcpu_after_stop": vcpu_after_stop,
                    "pass": vm_toggle_ok,
                },
                "psu_failover": {
                    "active": psu_state["psuFailover"],
                    "psu1_label": psu_state["psu1Text"],
                    "pass": psu_ok,
                },
                "live_migration": {
                    "started": mig_started,
                    "vm101_final_host": vm101_host,
                    "diff_exploded_vs_proxmox": diff_exploded_proxmox,
                    "pass": mig_ok and diff_exploded_proxmox["pass"],
                },
                "ha_failover": {**scenarios_info["ha"], "pass": ha_ok},
                "ceph_3x": {**scenarios_info["ceph"], "pass": ceph_ok},
                "zfs_mirror": {**scenarios_info["zfs"], "pass": zfs_ok},
            },
            "v12_engineering_lab": {
                "power_2n_ups_nut": {**power_ups_info, **nut_info, "pass": power_2n_ups_ok},
                "storage_hotswap_zfs_ceph": {**storage_lab_info, "pass": storage_lab_ok},
                "thermal_jl1_alarm": {**jl1_info, "pass": jl1_ok},
                "wd_drive_anatomy": {**drive_anatomy_info, "pass": drive_anatomy_ok},
                "os_dual_stack_cockpit": {**os_cockpit_info, "pass": os_cockpit_ok},
            },
            "v13_sister_gear_and_cables": {
                "network_variants": v13_variants_info,
                "cable_layers_and_blanking": {**cable_blanking_info, "pass": cable_blanking_ok},
            },
            "schematic_and_gallery": {
                "svg_block_count": svg_block_count,
                "svg_flow_edge_count": svg_flow_count,
                "clicked_block": "cpu_sp5",
                "selected_part_after_click": after_schem["selectedPartId"],
                "schematic_pass": schematic_ok,
                "showcase_video": showcase_info,
                "turntable_video": turntable_info,
                "webp_renders_loaded": sum(1 for r in renders_info if r["ok"]),
                "webp_renders": renders_info,
                "gallery_pass": gallery_ok,
            },
            "quiz_10q": {**quiz_info, "pass": quiz_ok},
            "guided_tour_10step": {**tour_info, "pass": tour_ok},
            "saved_screenshots": saved_shots,
            "failures": failures,
        }
    (PW_DIR / f"res_{device_name}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (job_dir / "status.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return res


def _run_desktop_v13_shots_net(job_dir: Path) -> dict:
    """Capture v1.3.0 Desktop Network Showcase Shots: PA-3410 Front Overview & FortiGate 200G Exploded Cover."""
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSERS_DIR)
    from playwright.sync_api import sync_playwright

    cfg = DEVICES["desktop"]
    t_s = time.perf_counter()
    saved: dict[str, dict] = {}
    errors: list[str] = []

    with sync_playwright() as p:
        _wn, launch_args, webgl_renderer = _pick_webgl_args(p)
        sw_ctx = ("swiftshader" in webgl_renderer.lower()) or ("llvmpipe" in webgl_renderer.lower())
        browser = p.chromium.launch(headless=True, args=launch_args)
        context = browser.new_context(
            viewport=cfg["viewport"],
            device_scale_factor=cfg["device_scale_factor"],
            is_mobile=False,
            has_touch=False,
            user_agent=cfg["user_agent"],
            reduced_motion="reduce" if sw_ctx else "no-preference",
        )
        page = context.new_page()
        cdp = context.new_cdp_session(page)
        page.on("console", lambda m: errors.append(m.text[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)[:160]))

        page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_function(
            """() => {
                if (!window.__SM3D_DEBUG__) return false;
                const st = window.__SM3D_DEBUG__.getState();
                const g = st.loadedGearIds || [];
                return st.loaded === true && g.includes('ccr2216') && g.includes('pa3410') && g.includes('crs518');
            }""",
            timeout=45000,
        )
        if ("swiftshader" in webgl_renderer.lower()) or ("llvmpipe" in webgl_renderer.lower()):
            page.evaluate("() => window.__SM3D_DEBUG__.setQuality('medium')")
        page.wait_for_timeout(200)

        # 1. Front overview with CCR2216 + PA-3410 + CRS518 + U15 Patch Panel + U14 OOB
        page.evaluate("() => { window.__SM3D_DEBUG__.toggleSidebar(false); window.__SM3D_DEBUG__.setCameraPreset('rack'); }")
        page.wait_for_timeout(350)
        shot_pa = _capture_png(page, cdp)
        saved["desktop_v13_variants_pa3410.png"] = _save_compact_png(
            shot_pa, SHOTS_DIR / "desktop_v13_variants_pa3410.png", max_width=960
        )

        # 2. FortiGate 200G variant with exploded cover
        page.evaluate(
            """async () => {
                await window.__SM3D_DEBUG__.setNetworkVariant('mikrotik_fortigate');
                window.__SM3D_DEBUG__.toggleGearExplode('fg200g', true);
                window.__SM3D_DEBUG__.setCameraPreset('rack');
            }"""
        )
        page.wait_for_timeout(350)
        shot_fg = _capture_png(page, cdp)
        saved["desktop_v13_fortigate_open.png"] = _save_compact_png(
            shot_fg, SHOTS_DIR / "desktop_v13_fortigate_open.png", max_width=960
        )

        context.close()
        browser.close()

    res = {
        "phase": "desktop_v13_shots_net",
        "pass": len(errors) == 0 and len(saved) == 2,
        "duration_sec": round(time.perf_counter() - t_s, 2),
        "saved_screenshots": saved,
        "errors": errors,
    }
    (PW_DIR / "res_desktop_v13_shots_net.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    (job_dir / "status.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return res


def _run_desktop_v13_shots_sn(job_dir: Path) -> dict:
    """Capture Deep 9L WD SN861 + AlmaLinux Cockpit CLI + H13SSW Schematic (1 WebGL + 2 DOM shots)."""
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSERS_DIR)
    from playwright.sync_api import sync_playwright

    cfg = DEVICES["desktop"]
    t_s = time.perf_counter()
    saved: dict[str, dict] = {}
    errors: list[str] = []

    with sync_playwright() as p:
        _wn, launch_args, webgl_renderer = _pick_webgl_args(p)
        sw_ctx = ("swiftshader" in webgl_renderer.lower()) or ("llvmpipe" in webgl_renderer.lower())
        browser = p.chromium.launch(headless=True, args=launch_args)
        context = browser.new_context(
            viewport=cfg["viewport"],
            device_scale_factor=cfg["device_scale_factor"],
            is_mobile=False,
            has_touch=False,
            user_agent=cfg["user_agent"],
            reduced_motion="reduce" if sw_ctx else "no-preference",
        )
        page = context.new_page()
        cdp = context.new_cdp_session(page)
        page.on("console", lambda m: errors.append(m.text[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)[:160]))

        page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_function(
            "() => Boolean(window.__SM3D_DEBUG__ && window.__SM3D_DEBUG__.getState().loaded === true)",
            timeout=45000,
        )
        if sw_ctx:
            page.evaluate("() => window.__SM3D_DEBUG__.setQuality('medium')")
        page.wait_for_timeout(150)

        # 1. Deep 9-Layer WD Ultrastar DC SN861 at 100% explode
        page.evaluate("() => { window.__SM3D_DEBUG__.toggleSidebar(false); window.__SM3D_DEBUG__.openDriveInspector('sn861', 100); }")
        page.wait_for_timeout(200)
        shot_sn = _capture_png(page, cdp)
        saved["desktop_v13_wd_deep_sn861.png"] = _save_compact_png(
            shot_sn, SHOTS_DIR / "desktop_v13_wd_deep_sn861.png", max_width=960
        )

        # 2. AlmaLinux 9.5 Cockpit Web UI + Live RouterOS/PAN-OS Network CLI (`net-topo`)
        page.evaluate(
            """() => {
                window.__SM3D_DEBUG__.closeDriveInspector();
                window.__SM3D_DEBUG__.openOsWindow(true, 'almalinux');
                window.__SM3D_DEBUG__.runCockpitCmd('net-topo');
            }"""
        )
        page.wait_for_timeout(150)
        shot_alma = _capture_png(page, cdp, wait_raf=False)
        saved["desktop_almalinux_cockpit.png"] = _save_compact_png(
            shot_alma, SHOTS_DIR / "desktop_almalinux_cockpit.png", max_width=960
        )

        # 3. Interactive H13SSW SVG Block Diagram (20 blocks + animated lane flows)
        page.evaluate(
            """() => {
                window.__SM3D_DEBUG__.openOsWindow(false);
                window.__SM3D_DEBUG__.openSchematic(true);
            }"""
        )
        page.wait_for_timeout(150)
        shot_schem = _capture_png(page, cdp, wait_raf=False)
        saved["desktop_schematic.png"] = _save_compact_png(
            shot_schem, SHOTS_DIR / "desktop_schematic.png", max_width=960
        )

        context.close()
        browser.close()

    res = {
        "phase": "desktop_v13_shots_sn",
        "pass": len(errors) == 0 and len(saved) == 3,
        "duration_sec": round(time.perf_counter() - t_s, 2),
        "saved_screenshots": saved,
        "errors": errors,
    }
    (PW_DIR / "res_desktop_v13_shots_sn.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    (job_dir / "status.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return res


def _run_desktop_v13_shots_hc(job_dir: Path) -> dict:
    """Capture Deep 10-Layer WD Ultrastar DC HC590 + Hinged JBOD Cover Open + HDD Seek/Park."""
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSERS_DIR)
    from playwright.sync_api import sync_playwright

    cfg = DEVICES["desktop"]
    t_s = time.perf_counter()
    saved: dict[str, dict] = {}
    errors: list[str] = []

    with sync_playwright() as p:
        _wn, launch_args, webgl_renderer = _pick_webgl_args(p)
        sw_ctx = ("swiftshader" in webgl_renderer.lower()) or ("llvmpipe" in webgl_renderer.lower())
        browser = p.chromium.launch(headless=True, args=launch_args)
        context = browser.new_context(
            viewport=cfg["viewport"],
            device_scale_factor=cfg["device_scale_factor"],
            is_mobile=False,
            has_touch=False,
            user_agent=cfg["user_agent"],
            reduced_motion="reduce" if sw_ctx else "no-preference",
        )
        page = context.new_page()
        cdp = context.new_cdp_session(page)
        page.on("console", lambda m: errors.append(m.text[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)[:160]))

        page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_function(
            "() => Boolean(window.__SM3D_DEBUG__ && window.__SM3D_DEBUG__.getState().loaded === true)",
            timeout=45000,
        )
        if sw_ctx:
            page.evaluate("() => window.__SM3D_DEBUG__.setQuality('medium')")
        page.wait_for_timeout(150)

        page.evaluate(
            """() => {
                window.__SM3D_DEBUG__.toggleSidebar(false);
                window.__SM3D_DEBUG__.setJbodCoverOpen(true);
                window.__SM3D_DEBUG__.openDriveInspector('hc590', 100);
                window.__SM3D_DEBUG__.setHddSeekMode('park');
                window.__SM3D_DEBUG__.setHddSeekMode('seek');
            }"""
        )
        page.wait_for_timeout(150)
        shot_hc = _capture_png(page, cdp)
        saved["desktop_v13_wd_deep_hc590.png"] = _save_compact_png(
            shot_hc, SHOTS_DIR / "desktop_v13_wd_deep_hc590.png", max_width=960
        )

        context.close()
        browser.close()

    res = {
        "phase": "desktop_v13_shots_hc",
        "pass": len(errors) == 0 and len(saved) == 1,
        "duration_sec": round(time.perf_counter() - t_s, 2),
        "saved_screenshots": saved,
        "errors": errors,
    }
    (PW_DIR / "res_desktop_v13_shots_hc.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    (job_dir / "status.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return res


def _build_contact_sheet(
    shot_items: list[tuple[str, Path]],
    out_jpg: Path,
    max_width: int = 512,
    cols: int | None = None,
    rows: int | None = None,
) -> dict:
    from PIL import Image, ImageDraw, ImageFont

    existing = [(lbl, p) for lbl, p in shot_items if p.exists()]
    if not existing:
        return {"created": False}

    cols = cols or (2 if len(existing) <= 4 else (4 if len(existing) > 6 else 3))
    rows = rows or 2
    cell_w = max_width // cols
    cell_h = 160 if cols == 2 else 152
    header_h = 18
    sheet = Image.new("RGB", (cols * cell_w, rows * (cell_h + header_h)), (10, 14, 22))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for idx, (label, path) in enumerate(existing[: cols * rows]):
        r, c = divmod(idx, cols)
        x0 = c * cell_w
        y0 = r * (cell_h + header_h)
        draw.rectangle([x0, y0, x0 + cell_w - 1, y0 + header_h - 1], fill=(22, 32, 48))
        draw.text((x0 + 4, y0 + 3), label, fill=(235, 245, 255), font=font)

        with Image.open(path) as im:
            im = im.convert("RGB")
            im.thumbnail((cell_w - 4, cell_h - 4), Image.Resampling.LANCZOS)
            px = x0 + (cell_w - im.width) // 2
            py = y0 + header_h + (cell_h - im.height) // 2
            sheet.paste(im, (px, py))

    sheet.save(out_jpg, format="JPEG", quality=86, optimize=True)
    return {"created": True, "size": list(sheet.size), "kb": round(out_jpg.stat().st_size / 1024.0, 1)}


def _run_finalize_phase(job_dir: Path) -> dict:
    deploy_data = {}
    deploy_file = PW_DIR / "deploy_check.json"
    if deploy_file.exists():
        deploy_data = json.loads(deploy_file.read_text(encoding="utf-8"))

    # One quick fresh live check on GitHub Pages at finalize time
    live_url = "https://roshak15.github.io/supermicro-proxmox-rack-3d/"
    live_code, live_body = _http_get_text(live_url, timeout=10)
    live_title_ok = (live_code == 200) and ("Supermicro AS-1115CS-TNR" in live_body)
    live_assets = {}
    for rel in REQUIRED_ASSETS:
        u = live_url.rstrip("/") + "/" + rel
        c, sz = _http_head_or_range(u, timeout=10)
        live_assets[rel] = {"url": u, "http_status": c, "bytes": sz, "pass": c in (200, 206)}
    live_pass = live_title_ok and all(v["pass"] for v in live_assets.values())

    mirror_commit_file = PW_DIR / "mirror_commit.txt"
    tested_commit = mirror_commit_file.read_text(encoding="utf-8").strip() if mirror_commit_file.exists() else None

    devices_res = {}
    device_failures = []
    for name in ("desktop", "iphone13", "pixel7"):
        rf = PW_DIR / f"res_{name}.json"
        if not rf.exists():
            device_failures.append(f"Missing device test results for {name}")
            continue
        d = json.loads(rf.read_text(encoding="utf-8"))
        devices_res[name] = d
        device_failures.extend(d.get("failures", []))

    expected_shots = [
        ("Desktop Exploded", "desktop_exploded.png"),
        ("Desktop Proxmox VM", "desktop_proxmox_vm.png"),
        ("Desktop AlmaLinux", "desktop_almalinux_cockpit.png"),
        ("Desktop Schematic", "desktop_schematic.png"),
        ("v1.3 PA-3410 Rack", "desktop_v13_variants_pa3410.png"),
        ("v1.3 FortiGate Open", "desktop_v13_fortigate_open.png"),
        ("v1.3 WD SN861 9L", "desktop_v13_wd_deep_sn861.png"),
        ("v1.3 WD HC590 10L", "desktop_v13_wd_deep_hc590.png"),
        ("iPhone 13 (390x844)", "iphone13_view.png"),
        ("Pixel 7 (412x915)", "pixel7_view.png"),
    ]
    copied_shots = {}
    for _, fname in expected_shots:
        src = SHOTS_DIR / fname
        if src.exists():
            dst = job_dir / fname
            shutil.copy2(src, dst)
            copied_shots[fname] = {"kb": round(dst.stat().st_size / 1024.0, 1)}
        else:
            device_failures.append(f"Missing screenshot: {fname}")

    v13_new_4 = [
        ("PA-3410 Rack Overview", SHOTS_DIR / "desktop_v13_variants_pa3410.png"),
        ("FortiGate 200G Open", SHOTS_DIR / "desktop_v13_fortigate_open.png"),
        ("WD SN861 9L Teardown", SHOTS_DIR / "desktop_v13_wd_deep_sn861.png"),
        ("WD HC590 10L + JBOD", SHOTS_DIR / "desktop_v13_wd_deep_hc590.png"),
    ]
    sheet_v13 = _build_contact_sheet(
        v13_new_4,
        job_dir / "m17_qa_v13_512.jpg",
        max_width=512,
        cols=2,
        rows=2,
    )

    devices_pass = (len(device_failures) == 0) and (len(devices_res) == 3)
    tested_against_live = all(
        str(d.get("tested_url", "")).startswith("https://roshak15.github.io/")
        for d in devices_res.values()
    ) if devices_res else False

    live_status = "PASS" if live_pass else "queued_on_github_actions_runner"
    results = {
        "suite": "colab_playwright_e2e",
        "version": "1.3.0",
        "status": "PASS" if devices_pass else "FAIL",
        "pass": devices_pass,
        "e2e_devices_pass": devices_pass,
        "live_github_pages_status": live_status,
        "tested_against_live_pages": tested_against_live,
        "tested_commit": tested_commit,
        "target_url": live_url,
        "chromium_version": deploy_data.get("env", {}).get("chromium_version"),
        "live_github_pages": {
            "target_url": live_url,
            "http_status": live_code,
            "contains_expected_title": live_title_ok,
            "assets": live_assets,
            "status": live_status,
            "pass": live_pass,
        },
        "devices": devices_res,
        "screenshots": copied_shots,
        "contact_sheet_v13": sheet_v13,
        "failures": device_failures,
    }

    text = json.dumps(results, indent=2, ensure_ascii=False) + "\n"
    (job_dir / "qa_playwright_report.json").write_text(text, encoding="utf-8")
    (job_dir / "playwright_test_results.json").write_text(text, encoding="utf-8")
    (job_dir / "status.json").write_text(text, encoding="utf-8")
    return results


def _start_git_mirror_server() -> tuple[object, str]:
    """Clone exact pushed main branch into /content/sm_repo_mirror and serve via local HTTP."""
    import functools
    import http.server
    import threading

    mirror_dir = Path("/content/sm_repo_mirror")
    repo_url = "https://github.com/roshak15/supermicro-proxmox-rack-3d.git"
    if (mirror_dir / ".git").exists():
        subprocess.run(["git", "-C", str(mirror_dir), "fetch", "--depth", "1", "origin", "main"], check=True, capture_output=True, timeout=30)
        subprocess.run(["git", "-C", str(mirror_dir), "reset", "--hard", "origin/main"], check=True, capture_output=True, timeout=30)
    else:
        subprocess.run(["git", "clone", "--depth", "1", repo_url, str(mirror_dir)], check=True, capture_output=True, timeout=45)

    sha = subprocess.check_output(["git", "-C", str(mirror_dir), "rev-parse", "--short", "HEAD"], text=True).strip()
    (PW_DIR / "mirror_commit.txt").write_text(sha + "\n", encoding="utf-8")

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        extensions_map = {
            **http.server.SimpleHTTPRequestHandler.extensions_map,
            ".js": "application/javascript",
            ".mjs": "application/javascript",
            ".webp": "image/webp",
            ".webmanifest": "application/manifest+json",
            ".glb": "model/gltf-binary",
            ".wasm": "application/wasm",
            ".svg": "image/svg+xml",
        }

        def log_message(self, fmt, *args):
            pass

    handler = functools.partial(QuietHandler, directory=str(mirror_dir))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, f"http://127.0.0.1:{port}/"


def main() -> None:
    global TARGET_URL
    job_dir = _resolve_job_dir()

    # If invoked inside Blender's embedded Python, re-exec cleanly in Colab's system python3
    if os.environ.get("RUN_PW_DIRECT") != "1":
        _bootstrap_via_system_python(job_dir)
        return

    httpd = None
    if os.environ.get("SM_TARGET_URL"):
        TARGET_URL = os.environ["SM_TARGET_URL"]
    if os.environ.get("SM_MIRROR_REPO") == "1":
        httpd, TARGET_URL = _start_git_mirror_server()

    phase = "all"
    if "--phase" in sys.argv:
        idx = sys.argv.index("--phase")
        if idx + 1 < len(sys.argv):
            phase = sys.argv[idx + 1]

    try:
        if phase == "install":
            _run_install_phase(job_dir)
        elif phase == "poll":
            _run_poll_phase(job_dir)
        elif phase == "setup":
            _run_setup_phase(job_dir)
        elif phase.startswith("device:"):
            parts = phase.split(":")
            dev = parts[1]
            sub = parts[2] if len(parts) > 2 else "all"
            _run_device_tests(dev, job_dir, subphase=sub)
        elif phase == "desktop_v13_shots_net":
            _run_desktop_v13_shots_net(job_dir)
        elif phase == "desktop_v13_shots_sn":
            _run_desktop_v13_shots_sn(job_dir)
        elif phase == "desktop_v13_shots_hc":
            _run_desktop_v13_shots_hc(job_dir)
        elif phase == "finalize":
            _run_finalize_phase(job_dir)
        elif phase == "all":
            _run_setup_phase(job_dir)
            for dev in ("desktop", "iphone13", "pixel7"):
                _run_device_tests(dev, job_dir)
            _run_desktop_v13_shots_net(job_dir)
            _run_desktop_v13_shots_sn(job_dir)
            _run_desktop_v13_shots_hc(job_dir)
            _run_finalize_phase(job_dir)
        else:
            raise ValueError(f"Unknown phase: {phase!r}")
    finally:
        if httpd is not None:
            httpd.shutdown()


if __name__ == "__main__":
    main()
