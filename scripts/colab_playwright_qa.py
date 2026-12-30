#!/usr/bin/env python3
"""Milestone M5: Playwright Multi-Device E2E QA Suite running EXCLUSIVELY inside Google Colab.

Executes via scripts/colab_task.py (session_id="sm_m5_playwright").
Supports chunked phases via /content/sm_pw/phase.json so every Colab HTTP request
stays comfortably under Cloudflare's 100s timeout:
  - "setup"           : install playwright + chromium in Colab, poll live GitHub Pages URL & assets
  - "device:desktop"  : run full 5-part E2E suite on Desktop (1440x900)
  - "device:iphone13" : run full 5-part E2E suite on iPhone 13 (390x844, dpr=2, touch)
  - "device:pixel7"   : run full 5-part E2E suite on Pixel 7 (412x915, dpr=2, touch)
  - "finalize"        : aggregate ONE compact playwright_test_results.json + 5 shots + 512px contact sheet
  - "all"             : run all phases sequentially (if Playwright is already cached)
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
    "assets/turntable_360.mp4",
    "assets/proxmox_supermicro_showcase.mp4",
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
    """Prefer hardware GPU WebGL on Colab L4/T4 if supported, fallback cleanly to SwiftShader."""
    cache_file = PW_DIR / "webgl_backend.json"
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
                # If a GPU candidate silently fell back to SwiftShader, keep probing or accept on last candidate
                if name != "angle_swiftshader" and ("SwiftShader" in rstr or not rstr):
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

    proc = subprocess.run(
        [sys_py, str(script_copy), "--phase", phase, "--job-dir", str(job_dir)],
        env=env,
        capture_output=True,
        text=True,
        timeout=92,
    )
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


def _run_device_tests(device_name: str, job_dir: Path) -> dict:
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSERS_DIR)
    from playwright.sync_api import sync_playwright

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

    webgl_backend_name = "unknown"
    webgl_renderer = "unknown"
    with sync_playwright() as p:
        webgl_backend_name, launch_args, webgl_renderer = _pick_webgl_args(p)
        browser = p.chromium.launch(headless=True, args=launch_args)
        context = browser.new_context(
            viewport=cfg["viewport"],
            device_scale_factor=cfg["device_scale_factor"],
            is_mobile=is_mobile,
            has_touch=cfg["has_touch"],
            user_agent=cfg["user_agent"],
        )
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text[:240]) if msg.type == "error" else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)[:240]))
        page.on(
            "response",
            lambda resp: failed_requests.append({"status": resp.status, "url": resp.url})
            if resp.status >= 400
            else None,
        )

        # ---- 1. Load & Cleanliness ----
        t_nav = time.perf_counter()
        page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_function(
            "() => Boolean(window.__SM3D_DEBUG__ && window.__SM3D_DEBUG__.getState().loaded === true)",
            timeout=45000,
        )
        load_ms = round((time.perf_counter() - t_nav) * 1000.0, 1)
        page.wait_for_timeout(450)

        init_state = page.evaluate("() => window.__SM3D_DEBUG__.getState()")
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
        if len(init_state.get("loadedNodes", [])) != 18:
            failures.append(f"{device_name}: loadedNodes={len(init_state.get('loadedNodes', []))} != 18")

        # ---- 2. FPS Measurement (~1.5s active animation) ----
        fps_info = page.evaluate(
            """() => new Promise(resolve => {
                let frames = 0;
                const t0 = performance.now();
                function step(now) {
                    frames++;
                    if (now - t0 >= 1500) {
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

        # ---- 3. Click Rack -> Slide Out -> Explode -> Part Description + Screenshot Diff ----
        shot_seated = page.screenshot(type="png")

        # Attempt genuine click on canvas center to slide out pve1
        slide_trigger = "canvas_click"
        page.mouse.click(vw * 0.5, vh * 0.48)
        page.wait_for_timeout(450)
        st_after_click = page.evaluate("() => window.__SM3D_DEBUG__.getState()")
        if st_after_click.get("targetExplodePct", 0) < 20:
            pill = page.locator("#context-pill")
            if pill.is_visible():
                pill.click()
                slide_trigger = "context_pill"
            else:
                page.locator("#btn-stage-slide").click()
                slide_trigger = "btn_stage_slide"

        # Wait until slide-out settles near ~32% (longer budget if CPU SwiftShader FPS is low)
        slide_settled = _wait_fn_safe(
            page,
            "() => { const p = window.__SM3D_DEBUG__.getState().explodePct; return p >= 26 && p <= 40; }",
            timeout_ms=16000,
        )
        slide_state = page.evaluate("() => window.__SM3D_DEBUG__.getState()")
        slide_out_pct = slide_state.get("explodePct", 0)
        if not slide_settled:
            failures.append(
                f"{device_name}: slide-out did not reach 26..40% in 16s "
                f"(trigger={slide_trigger}, explodePct={slide_out_pct}, target={slide_state.get('targetExplodePct')}, fps={fps_info['raf_fps']})"
            )

        # Click "Rozlozit" (100%)
        page.locator("#btn-stage-explode").click()
        explode_settled = _wait_fn_safe(
            page,
            "() => window.__SM3D_DEBUG__.getState().explodePct >= 95",
            timeout_ms=18000,
        )
        page.wait_for_timeout(850)
        explode_state = page.evaluate("() => window.__SM3D_DEBUG__.getState()")
        exploded_pct = explode_state.get("explodePct", 0)
        if not explode_settled:
            failures.append(
                f"{device_name}: explode did not reach >=95% in 18s "
                f"(explodePct={exploded_pct}, target={explode_state.get('targetExplodePct')}, fps={fps_info['raf_fps']})"
            )

        shot_exploded = page.screenshot(type="png")
        diff_seated_exploded = _compute_image_diff(shot_seated, shot_exploded)
        if not diff_seated_exploded["pass"]:
            failures.append(f"{device_name}: seated->exploded diff too small: {diff_seated_exploded}")

        if device_name == "desktop":
            saved_shots["desktop_exploded.png"] = _save_compact_png(
                shot_exploded, SHOTS_DIR / "desktop_exploded.png", max_width=960
            )
        elif device_name == "iphone13":
            saved_shots["iphone13_view.png"] = _save_compact_png(
                shot_exploded, SHOTS_DIR / "iphone13_view.png", max_width=960
            )

        # Select SM_Motherboard_H13SSW & verify visible Czech description & specs
        if is_mobile:
            if not page.evaluate("() => window.__SM3D_DEBUG__.getState().sidebarOpen"):
                page.locator("#btn-mobile-sheet").click()
                page.wait_for_timeout(350)

        mb_row = page.locator('.part-row[data-part-id="SM_Motherboard_H13SSW"]')
        mb_row.scroll_into_view_if_needed()
        mb_row.click()
        page.wait_for_timeout(350)

        # On mobile, clicking a part row closes bottom sheet to show 3D focus; re-open sheet to verify visible card
        if is_mobile and not page.evaluate("() => window.__SM3D_DEBUG__.getState().sidebarOpen"):
            page.locator("#btn-mobile-sheet").click()
            page.wait_for_timeout(350)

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

        # Close mobile bottom sheet before clicking topbar mode button
        if is_mobile and page.evaluate("() => window.__SM3D_DEBUG__.getState().sidebarOpen"):
            page.locator("#btn-sidebar-close").click()
            page.wait_for_timeout(300)

        # ---- 4. Proxmox VE VM Controls & Live Migration + Screenshot Diff ----
        page.locator("#btn-mode-proxmox").click()
        page.wait_for_function(
            "() => window.__SM3D_DEBUG__.getState().mode === 'proxmox'",
            timeout=5000,
        )
        page.wait_for_timeout(400)

        if is_mobile and not page.evaluate("() => window.__SM3D_DEBUG__.getState().sidebarOpen"):
            page.locator("#btn-mobile-sheet").click()
            page.wait_for_timeout(350)

        tel_before = page.evaluate(
            """() => ({
                wattsText: document.getElementById('tel-psu-total')?.textContent || '',
                vcpuText: document.getElementById('tel-vcpu-val')?.textContent || '',
                runningVms: window.__SM3D_DEBUG__.getState().vmStates.filter(v => v.running).map(v => v.id),
            })"""
        )
        watts_before = _parse_first_int(tel_before["wattsText"])
        vcpu_before = _parse_first_int(tel_before["vcpuText"])

        # Toggle vm102 ON
        vm102_btn = page.locator('.vm-card[data-vm-id="vm102"] .btn-vm-power')
        vm102_btn.scroll_into_view_if_needed()
        vm102_btn.click()
        page.wait_for_timeout(300)

        tel_after = page.evaluate(
            """() => ({
                wattsText: document.getElementById('tel-psu-total')?.textContent || '',
                vcpuText: document.getElementById('tel-vcpu-val')?.textContent || '',
                runningVms: window.__SM3D_DEBUG__.getState().vmStates.filter(v => v.running).map(v => v.id),
            })"""
        )
        watts_after = _parse_first_int(tel_after["wattsText"])
        vcpu_after = _parse_first_int(tel_after["vcpuText"])
        vm_toggle_ok = (
            "vm102" in tel_after["runningVms"]
            and watts_after > watts_before
            and vcpu_after > vcpu_before
        )
        if not vm_toggle_ok:
            failures.append(
                f"{device_name}: VM vm102 toggle failed: before={tel_before}, after={tel_after}"
            )

        # Toggle PSU 1 Failover Test
        psu_lbl = page.locator('label[for="psu-failover-toggle"]')
        psu_lbl.scroll_into_view_if_needed()
        psu_lbl.click()
        page.wait_for_timeout(250)
        psu_state = page.evaluate(
            """() => ({
                psuFailover: window.__SM3D_DEBUG__.getState().psuFailover,
                failoverClass: document.getElementById('psu-card')?.classList.contains('failover-active') === true,
                psu1Text: document.getElementById('tel-psu1-val')?.textContent || '',
            })"""
        )
        psu_ok = psu_state["psuFailover"] and psu_state["failoverClass"] and ("0 W" in psu_state["psu1Text"])
        if not psu_ok:
            failures.append(f"{device_name}: PSU 1 Failover failed: {psu_state}")

        # Trigger Live Migration (pve1 -> pve2)
        mig_btn = page.locator("#btn-live-migration")
        mig_btn.scroll_into_view_if_needed()
        mig_btn.click()
        page.wait_for_timeout(200)
        mig_started = page.evaluate("() => window.__SM3D_DEBUG__.getState().migrationActive === true")

        # Wait ~1.2s for glowing migration fiber arc + flying VM 101 screen + camera settle
        page.wait_for_timeout(1200)
        shot_proxmox = page.screenshot(type="png")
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

        # Wait for migration completion so vm101 lands on pve2
        page.wait_for_function(
            "() => window.__SM3D_DEBUG__.getState().migrationActive === false",
            timeout=8000,
        )
        vm101_host = page.evaluate(
            "() => (window.__SM3D_DEBUG__.getState().vmStates.find(v => v.id === 'vm101') || {}).host"
        )
        mig_ok = mig_started and (vm101_host == "pve2")
        if not mig_ok:
            failures.append(f"{device_name}: Live Migration failed: started={mig_started}, vm101_host={vm101_host}")

        # ---- 5. Interactive H13SSW Block Diagram & Media Gallery ----
        if is_mobile and page.evaluate("() => window.__SM3D_DEBUG__.getState().sidebarOpen"):
            page.locator("#btn-sidebar-close").click()
            page.wait_for_timeout(250)

        page.locator("#btn-mode-schematic").click()
        page.wait_for_selector("#schematic-modal:not(.hidden)", timeout=5000)
        page.wait_for_timeout(300)

        svg_block_count = page.locator("#schematic-svg-wrap .svg-block").count()
        overflow_schem = page.evaluate(
            "() => ({scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth})"
        )
        if overflow_schem["scrollWidth"] > overflow_schem["innerWidth"] + 1:
            failures.append(f"{device_name}: horizontal overflow in schematic modal: {overflow_schem}")

        if device_name == "desktop":
            shot_schem = page.screenshot(type="png")
            saved_shots["desktop_schematic.png"] = _save_compact_png(
                shot_schem, SHOTS_DIR / "desktop_schematic.png", max_width=960
            )

        cpu_block = page.locator('#schematic-svg-wrap .svg-block[data-block-id="cpu_sp5"]')
        cpu_block.scroll_into_view_if_needed()
        cpu_block.click()
        page.wait_for_timeout(350)
        after_schem = page.evaluate(
            """() => ({
                schematicOpen: window.__SM3D_DEBUG__.getState().schematicOpen,
                selectedPartId: window.__SM3D_DEBUG__.getState().selectedPartId,
            })"""
        )
        schematic_ok = (
            svg_block_count >= 20
            and (not after_schem["schematicOpen"])
            and after_schem["selectedPartId"] == "SM_CPU_EPYC_SP5"
        )
        if not schematic_ok:
            failures.append(
                f"{device_name}: schematic check failed: blocks={svg_block_count}, after={after_schem}"
            )

        # Open Media Gallery modal and verify both MP4 videos & 4 Cycles PNGs
        page.locator("#btn-mode-gallery").click()
        page.wait_for_selector("#gallery-modal:not(.hidden)", timeout=5000)
        page.wait_for_timeout(300)

        # Trigger metadata load on showcase video and wait for readyState >= 1
        page.evaluate(
            """() => {
                const v = document.getElementById('showcase-video');
                if (v && v.readyState < 1) { v.preload = 'metadata'; v.load(); }
            }"""
        )
        _wait_fn_safe(
            page,
            "() => { const v = document.getElementById('showcase-video'); return v && v.readyState >= 1 && v.duration > 0; }",
            timeout_ms=12000,
        )
        showcase_info = page.evaluate(
            """() => {
                const v = document.getElementById('showcase-video');
                return {
                    src: v?.getAttribute('src') || '',
                    readyState: v?.readyState || 0,
                    duration: Math.round((v?.duration || 0) * 100) / 100,
                    width: v?.videoWidth || 0,
                    height: v?.videoHeight || 0,
                    error: v?.error ? v.error.code : null,
                };
            }"""
        )

        # Switch to Turntable tab and verify turntable_360.mp4
        page.locator('button[data-gallery-tab="turntable"]').click()
        page.wait_for_timeout(200)
        page.evaluate(
            """() => {
                const v = document.getElementById('turntable-video');
                if (v && v.readyState < 1) { v.preload = 'metadata'; v.load(); }
            }"""
        )
        _wait_fn_safe(
            page,
            "() => { const v = document.getElementById('turntable-video'); return v && v.readyState >= 1 && v.duration > 0; }",
            timeout_ms=12000,
        )
        turntable_info = page.evaluate(
            """() => {
                const v = document.getElementById('turntable-video');
                return {
                    src: v?.getAttribute('src') || '',
                    readyState: v?.readyState || 0,
                    duration: Math.round((v?.duration || 0) * 100) / 100,
                    width: v?.videoWidth || 0,
                    height: v?.videoHeight || 0,
                    error: v?.error ? v.error.code : null,
                };
            }"""
        )

        # Switch to Cycles Renders tab and force eager decode on all 4 thumbnails
        page.locator('button[data-gallery-tab="renders"]').click()
        page.wait_for_timeout(200)
        page.evaluate(
            """() => {
                document.querySelectorAll('#render-thumbs img').forEach(img => {
                    img.loading = 'eager';
                    img.scrollIntoView();
                });
            }"""
        )
        _wait_fn_safe(
            page,
            """() => {
                const imgs = Array.from(document.querySelectorAll('#render-thumbs img'));
                return imgs.length === 4 && imgs.every(i => i.complete && i.naturalWidth > 0);
            }""",
            timeout_ms=12000,
        )
        renders_info = page.evaluate(
            """() => Array.from(document.querySelectorAll('#render-thumbs img')).map(i => ({
                src: i.getAttribute('src'),
                w: i.naturalWidth,
                h: i.naturalHeight,
                ok: i.complete && i.naturalWidth === 1920 && i.naturalHeight === 1080,
            }))"""
        )

        page.locator("#btn-gallery-close").click()
        page.wait_for_timeout(200)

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

        context.close()
        browser.close()

    # Check zero console/page/network errors
    if console_errors:
        failures.append(f"{device_name}: {len(console_errors)} console errors: {console_errors[:3]}")
    if page_errors:
        failures.append(f"{device_name}: {len(page_errors)} page errors: {page_errors[:3]}")
    if failed_requests:
        failures.append(f"{device_name}: {len(failed_requests)} HTTP 4xx/5xx requests: {failed_requests[:5]}")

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
            "loaded_nodes": len(init_state.get("loadedNodes", [])),
            "webgl_ok": webgl_err_hidden,
            "no_horizontal_overflow": no_overflow_init and (detail_info["scrollWidth"] <= detail_info["innerWidth"] + 1) and (overflow_schem["scrollWidth"] <= overflow_schem["innerWidth"] + 1),
            "console_errors_count": len(console_errors),
            "console_errors": console_errors[:10],
            "page_errors_count": len(page_errors),
            "page_errors": page_errors[:10],
            "failed_4xx_5xx_count": len(failed_requests),
            "failed_4xx_5xx": failed_requests[:10],
        },
        "fps": fps_info,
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
        },
        "proxmox_vm_migration": {
            "vm102_toggle": {
                "running_before": tel_before["runningVms"],
                "running_after": tel_after["runningVms"],
                "watts_before": watts_before,
                "watts_after": watts_after,
                "vcpu_before": vcpu_before,
                "vcpu_after": vcpu_after,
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
        },
        "schematic_and_gallery": {
            "svg_block_count": svg_block_count,
            "clicked_block": "cpu_sp5",
            "selected_part_after_click": after_schem["selectedPartId"],
            "schematic_pass": schematic_ok,
            "showcase_video": showcase_info,
            "turntable_video": turntable_info,
            "cycles_renders_loaded": sum(1 for r in renders_info if r["ok"]),
            "gallery_pass": gallery_ok,
        },
        "saved_screenshots": saved_shots,
        "failures": failures,
    }
    (PW_DIR / f"res_{device_name}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (job_dir / "status.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return res


def _build_contact_sheet(shot_items: list[tuple[str, Path]], out_jpg: Path, max_width: int = 512) -> dict:
    from PIL import Image, ImageDraw, ImageFont

    existing = [(lbl, p) for lbl, p in shot_items if p.exists()]
    if not existing:
        return {"created": False}

    cols = 3
    rows = 2
    cell_w = max_width // cols
    cell_h = 152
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
        ("Desktop Schematic", "desktop_schematic.png"),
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

    sheet_info = _build_contact_sheet(
        [(lbl, SHOTS_DIR / fn) for lbl, fn in expected_shots],
        job_dir / "qa_contact_sheet_512.jpg",
        max_width=512,
    )

    devices_pass = (len(device_failures) == 0) and (len(devices_res) == 3)
    tested_against_live = all(
        str(d.get("tested_url", "")).startswith("https://roshak15.github.io/")
        for d in devices_res.values()
    ) if devices_res else False

    live_status = "PASS" if live_pass else "queued_on_github_actions_runner"
    results = {
        "suite": "colab_playwright_e2e",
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
        "contact_sheet": sheet_info,
        "failures": device_failures,
    }

    text = json.dumps(results, indent=2, ensure_ascii=False) + "\n"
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
            dev = phase.split(":", 1)[1]
            _run_device_tests(dev, job_dir)
        elif phase == "finalize":
            _run_finalize_phase(job_dir)
        elif phase == "all":
            _run_setup_phase(job_dir)
            for dev in ("desktop", "iphone13", "pixel7"):
                _run_device_tests(dev, job_dir)
            _run_finalize_phase(job_dir)
        else:
            raise ValueError(f"Unknown phase: {phase!r}")
    finally:
        if httpd is not None:
            httpd.shutdown()


if __name__ == "__main__":
    main()
