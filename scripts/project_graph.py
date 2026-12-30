#!/usr/bin/env python3
"""Spanner-Graph-compatible Project Knowledge & Code Graph manager.

Maintains docs/project_graph.json (fallback with identical Spanner Graph schema)
and renders a compact docs/PROJECT_MAP.md (strictly <= 150 lines).

Node labels: File, Module, Function, Asset, Component, SpecItem, Test, Commit
Edge labels: DEFINES, IMPORTS, RENDERS, VALIDATES, MAPS_TO, CHANGED_IN
"""

from __future__ import annotations

import argparse
import ast
import datetime as dt
import json
import re
import subprocess
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
GRAPH_PATH = REPO_ROOT / "docs" / "project_graph.json"
MAP_PATH = REPO_ROOT / "docs" / "PROJECT_MAP.md"
SPEC_PATH = REPO_ROOT / "docs" / "spec.json"

NODE_LABELS = ("File", "Module", "Function", "Asset", "Component", "SpecItem", "Test", "Commit")
EDGE_LABELS = ("DEFINES", "IMPORTS", "RENDERS", "VALIDATES", "MAPS_TO", "CHANGED_IN")


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def load_graph() -> dict[str, Any]:
    if GRAPH_PATH.exists():
        return json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
    return {
        "schema": "spanner-graph-v1",
        "backend": "local_json_fallback",
        "updated_at": _now_iso(),
        "node_labels": list(NODE_LABELS),
        "edge_labels": list(EDGE_LABELS),
        "nodes": {},
        "edges": [],
    }


def upsert_node(g: dict[str, Any], node_id: str, label: str, props: dict[str, Any] | None = None) -> None:
    if label not in NODE_LABELS:
        raise ValueError(f"Invalid node label: {label}")
    existing = g["nodes"].get(node_id, {})
    merged_props = {**existing.get("props", {}), **(props or {})}
    g["nodes"][node_id] = {"id": node_id, "label": label, "props": merged_props}


def upsert_edge(g: dict[str, Any], src: str, label: str, dst: str, props: dict[str, Any] | None = None) -> None:
    if label not in EDGE_LABELS:
        raise ValueError(f"Invalid edge label: {label}")
    for e in g["edges"]:
        if e["src"] == src and e["label"] == label and e["dst"] == dst:
            if props:
                e["props"] = {**e.get("props", {}), **props}
            return
    g["edges"].append({"src": src, "label": label, "dst": dst, "props": props or {}})


def scan_codebase(g: dict[str, Any]) -> None:
    """Index Python, JS, HTML, CSS, JSON, and Asset files in the repository."""
    skip_dirs = {".git", "__pycache__", "node_modules", ".pytest_cache"}
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        if any(part in skip_dirs for part in path.parts):
            continue
        if rel in ("docs/project_graph.json", "docs/PROJECT_MAP.md", ".nojekyll"):
            continue

        suffix = path.suffix.lower()
        size_kb = round(path.stat().st_size / 1024, 1)

        if suffix in (".glb", ".mp4", ".png", ".webp", ".svg", ".jpg", ".jpeg", ".blend", ".pdf"):
            aid = f"asset:{rel}"
            upsert_node(g, aid, "Asset", {"path": rel, "ext": suffix.lstrip("."), "size_kb": size_kb})
            continue

        fid = f"file:{rel}"
        upsert_node(g, fid, "File", {"path": rel, "size_kb": size_kb})

        if suffix == ".py":
            mod_id = f"module:{rel[:-3].replace('/', '.')}"
            upsert_node(g, mod_id, "Module", {"path": rel, "lang": "python"})
            upsert_edge(g, fid, "DEFINES", mod_id)
            try:
                tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
                for node in tree.body:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        fn_id = f"fn:{rel}:{node.name}"
                        upsert_node(g, fn_id, "Function", {"name": node.name, "line": node.lineno, "file": rel})
                        upsert_edge(g, mod_id, "DEFINES", fn_id)
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            upsert_edge(g, mod_id, "IMPORTS", f"ext:{alias.name}")
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        upsert_edge(g, mod_id, "IMPORTS", f"ext:{node.module}")
            except SyntaxError:
                pass
        elif suffix == ".js":
            mod_id = f"module:{rel}"
            upsert_node(g, mod_id, "Module", {"path": rel, "lang": "javascript"})
            upsert_edge(g, fid, "DEFINES", mod_id)
            text = path.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r"(?:export\s+)?(?:async\s+)?function\s+([A-Za-z0-9_]+)\s*\(", text):
                fn_name = m.group(1)
                fn_id = f"fn:{rel}:{fn_name}"
                upsert_node(g, fn_id, "Function", {"name": fn_name, "file": rel})
                upsert_edge(g, mod_id, "DEFINES", fn_id)
            for m in re.finditer(r'import\s+.*?\s+from\s+["\']([^"\']+)["\']', text):
                upsert_edge(g, mod_id, "IMPORTS", f"ext:{m.group(1)}")


def sync_from_spec(g: dict[str, Any]) -> None:
    """Ingest docs/spec.json into SpecItem and Component nodes with MAPS_TO edges."""
    if not SPEC_PATH.exists():
        return
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    for item in spec.get("components", []):
        glb_node = item["glb_node"]
        spec_id = f"spec:{item['id']}"
        comp_id = f"comp:{glb_node}"
        upsert_node(g, spec_id, "SpecItem", {
            "id": item["id"],
            "part_number": item.get("part_number", ""),
            "count": item.get("count", 1),
            "dimensions_mm": item.get("dimensions_mm"),
            "source_ref": item.get("source_ref", ""),
        })
        upsert_node(g, comp_id, "Component", {
            "glb_node": glb_node,
            "name": item.get("name", glb_node),
            "category": item.get("category", ""),
            "status": item.get("build_status", "planned"),
        })
        upsert_edge(g, comp_id, "MAPS_TO", spec_id, {"glb_node": glb_node})


def sync_git_commits(g: dict[str, Any], limit: int = 12) -> None:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), "log", f"-n{limit}", "--pretty=format:%h|%cs|%s"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return
    # Prune stale/amended Commit nodes and CHANGED_IN edges before re-ingesting current HEAD history
    for nid in [k for k, v in g["nodes"].items() if v.get("label") == "Commit"]:
        del g["nodes"][nid]
    g["edges"] = [e for e in g["edges"] if e.get("label") != "CHANGED_IN"]

    for line in out.splitlines():
        if not line:
            continue
        sha, date_s, msg = line.split("|", 2)
        cid = f"commit:{sha}"
        upsert_node(g, cid, "Commit", {"sha": sha, "date": date_s, "message": msg})
        try:
            files = subprocess.check_output(
                ["git", "-C", str(REPO_ROOT), "diff-tree", "--no-commit-id", "--name-only", "-r", sha],
                text=True,
                stderr=subprocess.DEVNULL,
            ).splitlines()
            for f in files:
                if f in ("docs/project_graph.json", "docs/PROJECT_MAP.md"):
                    continue
                target = f"asset:{f}" if Path(f).suffix.lower() in (".glb", ".mp4", ".png", ".webp", ".svg", ".jpg", ".blend", ".pdf") else f"file:{f}"
                if target in g["nodes"]:
                    upsert_edge(g, target, "CHANGED_IN", cid)
        except Exception:
            pass


def render_project_map(g: dict[str, Any]) -> str:
    """Generate concise docs/PROJECT_MAP.md strictly <= 150 lines."""
    nodes = g["nodes"]
    by_label: dict[str, list[dict[str, Any]]] = {k: [] for k in NODE_LABELS}
    for n in nodes.values():
        by_label.setdefault(n["label"], []).append(n)

    lines: list[str] = [
        "# PROJECT_MAP — Supermicro AS-1115CS-TNR 19\" Rack & Proxmox VE 3D",
        f"_Updated: {g['updated_at']} | Backend: `{g['backend']}` (`docs/project_graph.json`) | Nodes: {len(nodes)} | Edges: {len(g['edges'])}_",
        "",
        "## 1. Repository Files & Modules",
    ]
    for n in sorted(by_label["File"], key=lambda x: x["props"].get("path", ""))[:28]:
        p = n["props"]
        lines.append(f"- `{p['path']}` ({p.get('size_kb', 0)} KB)")

    lines.extend(["", "## 2. 3D Assets, Renders & Videos"])
    if by_label["Asset"]:
        for n in sorted(by_label["Asset"], key=lambda x: x["props"].get("path", ""))[:22]:
            p = n["props"]
            lines.append(f"- `{p['path']}` [{p.get('ext')}] ({p.get('size_kb', 0)} KB)")
    else:
        lines.append("- _(none generated yet — pending Phase 1 Colab build)_")

    lines.extend(["", "## 3. Server & Rack Components ↔ SpecItem ↔ GLB Nodes"])
    if by_label["Component"]:
        spec_map = {e["src"]: e["dst"] for e in g["edges"] if e["label"] == "MAPS_TO"}
        for n in sorted(by_label["Component"], key=lambda x: x["id"])[:24]:
            p = n["props"]
            sp = nodes.get(spec_map.get(n["id"], ""), {}).get("props", {})
            pn = sp.get("part_number", "")
            dim = sp.get("dimensions_mm", "")
            lines.append(f"- `{p['glb_node']}` ({p['name']}) → `{pn}` {dim} [{p.get('status', 'planned')}]")
    else:
        lines.append("- _(pending docs/spec.json extraction from MNL-2579 & MNL-2564)_")

    lines.extend(["", "## 4. Automated Tests (Colab)"])
    if by_label["Test"]:
        for n in sorted(by_label["Test"], key=lambda x: x["id"])[:12]:
            p = n["props"]
            lines.append(f"- `{n['id']}`: **{p.get('status', 'PENDING')}** — {p.get('summary', '')}")
    else:
        lines.append("- _(not executed yet)_")

    lines.extend(["", "## 5. Recent Milestones / Commits"])
    if by_label["Commit"]:
        for n in by_label["Commit"][:10]:
            p = n["props"]
            lines.append(f"- `{p['sha']}` ({p['date']}): {p['message']}")
    else:
        lines.append("- _(initial milestone M0 in progress)_")

    # Enforce <= 150 lines hard limit
    if len(lines) > 148:
        lines = lines[:147] + ["", "_(truncated to <=150 lines — query docs/project_graph.json for full graph)_"]
    return "\n".join(lines) + "\n"


def save_graph(g: dict[str, Any]) -> None:
    g["updated_at"] = _now_iso()
    GRAPH_PATH.parent.mkdir(parents=True, exist_ok=True)
    GRAPH_PATH.write_text(json.dumps(g, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = render_project_map(g)
    MAP_PATH.write_text(md, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="Project Knowledge Graph CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("sync", help="Scan repo, spec.json, git log and regenerate graph + PROJECT_MAP.md")

    p_q = sub.add_parser("query", help="Query graph nodes/edges")
    p_q.add_argument("--label", default="")
    p_q.add_argument("--id", default="")

    p_t = sub.add_parser("record-test", help="Record a Test node and VALIDATES edges")
    p_t.add_argument("--id", required=True)
    p_t.add_argument("--status", required=True, choices=("PASS", "FAIL", "WARN"))
    p_t.add_argument("--summary", required=True)
    p_t.add_argument("--validates", nargs="*", default=[])

    p_e = sub.add_parser("add-edge", help="Add custom edge")
    p_e.add_argument("--src", required=True)
    p_e.add_argument("--label", required=True, choices=EDGE_LABELS)
    p_e.add_argument("--dst", required=True)

    args = ap.parse_args()
    g = load_graph()

    if args.cmd == "sync":
        scan_codebase(g)
        sync_from_spec(g)
        sync_git_commits(g)
        save_graph(g)
        map_lines = len(MAP_PATH.read_text(encoding="utf-8").splitlines())
        print(json.dumps({
            "status": "ok",
            "nodes": len(g["nodes"]),
            "edges": len(g["edges"]),
            "project_map_lines": map_lines,
        }, ensure_ascii=False))
        return 0

    if args.cmd == "query":
        if args.id:
            node = g["nodes"].get(args.id)
            out_e = [e for e in g["edges"] if e["src"] == args.id or e["dst"] == args.id]
            print(json.dumps({"node": node, "edges": out_e}, indent=2, ensure_ascii=False))
            return 0
        matched = [n for n in g["nodes"].values() if not args.label or n["label"] == args.label]
        print(json.dumps({"count": len(matched), "nodes": matched}, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "record-test":
        tid = args.id if args.id.startswith("test:") else f"test:{args.id}"
        upsert_node(g, tid, "Test", {"status": args.status, "summary": args.summary, "ran_at": _now_iso()})
        for target in args.validates:
            upsert_edge(g, tid, "VALIDATES", target)
        save_graph(g)
        print(json.dumps({"status": "ok", "test_id": tid}, ensure_ascii=False))
        return 0

    if args.cmd == "add-edge":
        upsert_edge(g, args.src, args.label, args.dst)
        save_graph(g)
        print(json.dumps({"status": "ok"}, ensure_ascii=False))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
