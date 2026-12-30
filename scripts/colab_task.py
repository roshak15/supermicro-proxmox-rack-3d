#!/usr/bin/env python3
"""Token-efficient Google Colab task runner for Blender 4.5 LTS, PDF extraction, and Colab QA.

Enforces strict output minimalism:
- Fetches status.json + optional single <=512px preview image + requested deliverables.
- On error, returns only the last 40 lines of the error trace.
- Never prints or logs tokens.
"""

from __future__ import annotations

import argparse
import base64
import json
import shutil
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, "/home/antigravity/blender-studio")
import blender_client as bc

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRATCH_DIR = Path("/tmp/blender-renders/supermicro_tasks")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)


def _tail_lines(text: str, n: int = 40) -> str:
    lines = text.splitlines()
    return "\n".join(lines[-n:]) if len(lines) > n else text


def sync_files_to_colab(session_id: str, files: list[tuple[Path, str]]) -> dict[str, Any]:
    """Upload one or more local files into Colab (/content/...) in a single lightweight call."""
    lines = ["import base64, pathlib"]
    for local_path, remote_path in files:
        b64 = base64.b64encode(local_path.read_bytes()).decode("ascii")
        lines.append(f"p = pathlib.Path({remote_path!r})")
        lines.append("p.parent.mkdir(parents=True, exist_ok=True)")
        lines.append(f'p.write_bytes(base64.b64decode("{b64}"))')
    tmp = SCRATCH_DIR / f"{session_id}_sync.py"
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    client = bc.BlenderWorkerClient(timeout=300)
    res = client.render(
        session_id=session_id,
        script_file=tmp,
        mode="final",
        reset_scene=False,
        width=32,
        height=32,
        samples=1,
        download_artifacts=False,
    )
    return {"status": res.get("status"), "duration_sec": res.get("duration_sec"), "synced": [r for _, r in files]}


def run_colab_script(
    *,
    session_id: str,
    script_file: Path,
    reset_scene: bool = False,
    width: int = 64,
    height: int = 64,
    samples: int = 1,
    export_glb: bool = False,
    fetch_files: list[tuple[str, Path]] | None = None,
    sync_files: list[tuple[Path, str]] | None = None,
    timeout: int = 900,
) -> dict[str, Any]:
    """Execute a Blender/Python task in Colab and download only compact status.json + requested files."""
    prefix_lines = ["import base64, pathlib"]
    if sync_files:
        for local_path, remote_path in sync_files:
            b64 = base64.b64encode(local_path.read_bytes()).decode("ascii")
            prefix_lines.append(f"_p = pathlib.Path({remote_path!r}); _p.parent.mkdir(parents=True, exist_ok=True); _p.write_bytes(base64.b64decode('{b64}'))")

    code = "\n".join(prefix_lines) + "\n" + script_file.read_text(encoding="utf-8")
    tmp = SCRATCH_DIR / f"{session_id}_{script_file.stem}.py"
    tmp.write_text(code, encoding="utf-8")

    client = bc.BlenderWorkerClient(timeout=timeout)
    res = client.render(
        session_id=session_id,
        script_file=tmp,
        mode="final",
        reset_scene=reset_scene,
        width=width,
        height=height,
        samples=samples,
        export_glb=export_glb,
        download_artifacts=False,
    )

    if res.get("status") != "ok" or res.get("script_error"):
        err = res.get("script_error") or res.get("error") or json.dumps(res, ensure_ascii=False)
        return {
            "status": "error",
            "duration_sec": res.get("duration_sec"),
            "error_tail": _tail_lines(str(err), 40),
        }

    job_id = res.get("job_id")
    fetched: dict[str, str] = {}
    status_payload: dict[str, Any] | None = None

    if job_id and fetch_files:
        for remote_name, local_dest in fetch_files:
            dl = client.download_file(session_id, f"/files/{job_id}/{remote_name}", dest=local_dest)
            fetched[remote_name] = str(dl)
            if remote_name.endswith("status.json") or remote_name.endswith("test_results.json"):
                try:
                    status_payload = json.loads(dl.read_text(encoding="utf-8"))
                except Exception:
                    pass

    if export_glb and res.get("glb_url"):
        glb_dest = REPO_ROOT / "assets" / "supermicro_rack_as1115cs.glb"
        dl = client.download_file(session_id, res["glb_url"], dest=glb_dest)
        fetched["glb"] = str(dl)

    out: dict[str, Any] = {
        "status": "ok",
        "job_id": job_id,
        "duration_sec": res.get("duration_sec"),
        "gpu": res.get("gpu") or res.get("backend"),
        "fetched": fetched,
    }
    if status_payload is not None:
        out["worker_status"] = status_payload
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Token-efficient Colab Task Runner")
    ap.add_argument("--session-id", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--width", type=int, default=64)
    ap.add_argument("--height", type=int, default=64)
    ap.add_argument("--samples", type=int, default=1)
    ap.add_argument("--export-glb", action="store_true")
    ap.add_argument("--sync", action="append", default=[], help="local_path:remote_path")
    ap.add_argument("--fetch", action="append", default=[], help="remote_filename:local_path")
    args = ap.parse_args()

    sync_list = []
    for s in args.sync:
        lp, rp = s.split(":", 1)
        sync_list.append((Path(lp), rp))

    fetch_list = []
    for f in args.fetch:
        rn, lp = f.split(":", 1)
        fetch_list.append((rn, Path(lp)))

    res = run_colab_script(
        session_id=args.session_id,
        script_file=Path(args.script),
        reset_scene=args.reset,
        width=args.width,
        height=args.height,
        samples=args.samples,
        export_glb=args.export_glb,
        sync_files=sync_list,
        fetch_files=fetch_list,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
