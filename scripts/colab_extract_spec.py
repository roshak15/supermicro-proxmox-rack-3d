#!/usr/bin/env python3
"""Colab-side Supermicro PDF downloader, spec/fact extractor, and diagram renderer.

Runs EXCLUSIVELY inside Google Colab via scripts/colab_task.py.
Downloads official Supermicro manuals:
  1. MNL-2579.pdf (A+ Server AS-1115CS-TNR User's Manual)
  2. MNL-2564.pdf (H13SSW Motherboard User's Manual)

Extracts structured facts, part numbers, figure index, section texts, and renders
5 crisp diagram PNGs (width <= 1200px) into the Colab job output directory:
  - ref_front_view.png
  - ref_rear_view.png
  - ref_top_view.png
  - ref_h13ssw_layout.png
  - ref_block_diagram.png
  - extracted_facts.json
  - status.json
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

T0 = time.time()

# Determine Colab job output directory served at /files/<job_id>/
_LAST_ARG = sys.argv[-1] if len(sys.argv) > 1 else ""
if _LAST_ARG and os.path.isdir(_LAST_ARG):
    _JOB_DIR = Path(_LAST_ARG)
elif _LAST_ARG and os.path.dirname(_LAST_ARG):
    _JOB_DIR = Path(os.path.dirname(_LAST_ARG))
else:
    _JOB_DIR = Path("/content/sm_docs_out")
_JOB_DIR.mkdir(parents=True, exist_ok=True)

DOCS_DIR = Path("/content/sm_docs")
DOCS_DIR.mkdir(parents=True, exist_ok=True)

MANUALS = {
    "MNL-2579": "https://www.supermicro.com/manuals/superserver/1U/MNL-2579.pdf",
    "MNL-2564": "https://www.supermicro.com/manuals/motherboard/H13/MNL-2564.pdf",
}

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def _is_valid_pdf(path: Path) -> bool:
    if not path.exists() or path.stat().st_size < 50_000:
        return False
    with path.open("rb") as f:
        head = f.read(16)
    return b"%PDF-" in head


def download_pdf(name: str, url: str, dest: Path) -> dict[str, Any]:
    if _is_valid_pdf(dest):
        return {
            "name": name,
            "url": url,
            "path": str(dest),
            "http_status": 200,
            "bytes": dest.stat().st_size,
            "cached": True,
        }

    tmp = dest.with_suffix(".pdf.tmp")
    http_code = 0
    method = "curl"

    curl_bin = shutil.which("curl")
    curl_diag = ""
    if curl_bin:
        hdr_file = dest.with_suffix(".hdr")
        cmd = [
            curl_bin,
            "-sSL",
            "--compressed",
            "-D",
            str(hdr_file),
            "-A",
            USER_AGENT,
            "-H",
            "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
            "-H",
            "Accept-Language: en-US,en;q=0.9",
            "-H",
            "Referer: https://www.supermicro.com/en/products/system/clouddc/1u/as-1115cs-tnr",
            "-H",
            "Sec-Fetch-Dest: document",
            "-H",
            "Sec-Fetch-Mode: navigate",
            "-H",
            "Sec-Fetch-Site: same-origin",
            "-H",
            "Upgrade-Insecure-Requests: 1",
            "-w",
            "%{http_code}",
            "-o",
            str(tmp),
            url,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        try:
            http_code = int((proc.stdout or "0").strip()[-3:])
        except ValueError:
            http_code = 0
        if proc.returncode == 0 and http_code == 200 and _is_valid_pdf(tmp):
            tmp.replace(dest)
            return {
                "name": name,
                "url": url,
                "path": str(dest),
                "http_status": http_code,
                "bytes": dest.stat().st_size,
                "cached": False,
                "method": method,
            }
        hdr_txt = hdr_file.read_text(encoding="utf-8", errors="replace")[:600] if hdr_file.exists() else ""
        body_snip = tmp.read_bytes()[:300].decode("utf-8", errors="replace") if tmp.exists() else ""
        curl_diag = f"curl rc={proc.returncode} http={http_code}\nheaders:\n{hdr_txt}\nbody:\n{body_snip}"

    # Fallback to urllib
    method = "urllib"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/pdf,text/html,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.supermicro.com/",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            http_code = getattr(resp, "status", 200)
            data = resp.read()
    except Exception as exc:
        raise RuntimeError(f"Download failed for {name} ({url}): {exc}\n{curl_diag}") from None
    tmp.write_bytes(data)
    if http_code != 200 or not _is_valid_pdf(tmp):
        raise RuntimeError(
            f"Failed to download valid PDF for {name} from {url}: "
            f"http={http_code}, size={tmp.stat().st_size if tmp.exists() else 0}\n{curl_diag}"
        )
    tmp.replace(dest)
    return {
        "name": name,
        "url": url,
        "path": str(dest),
        "http_status": http_code,
        "bytes": dest.stat().st_size,
        "cached": False,
        "method": method,
    }


def _ensure_fitz() -> Any:
    """Import PyMuPDF (fitz), installing into current Python or site-packages if needed."""
    try:
        import fitz  # type: ignore
        return fitz
    except ImportError:
        pass

    # Check if system site-packages already have fitz or install into /content/py_deps
    deps_dir = Path("/content/py_deps")
    if str(deps_dir) not in sys.path:
        sys.path.insert(0, str(deps_dir))
    try:
        import fitz  # type: ignore
        return fitz
    except ImportError:
        pass

    # Try installing with current Python's pip first
    pip_attempts = [
        [sys.executable, "-m", "pip", "install", "-q", "pymupdf"],
        [sys.executable, "-m", "pip", "install", "-q", "--target", str(deps_dir), "pymupdf"],
    ]
    for cmd in pip_attempts:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        if proc.returncode == 0:
            try:
                import fitz  # type: ignore
                return fitz
            except ImportError:
                pass
    return None


def _ensure_system_python_fitz() -> str | None:
    """Find a system python3 that has (or can pip-install) pymupdf."""
    candidates = [p for p in ("/usr/bin/python3", "/usr/local/bin/python3", shutil.which("python3")) if p]
    seen: set[str] = set()
    for py in candidates:
        if py in seen or not os.path.exists(py):
            continue
        seen.add(py)
        chk = subprocess.run([py, "-c", "import fitz; print(fitz.__doc__[:20])"], capture_output=True, text=True)
        if chk.returncode == 0:
            return py
        inst = subprocess.run([py, "-m", "pip", "install", "-q", "pymupdf"], capture_output=True, text=True, timeout=240)
        if inst.returncode == 0:
            chk2 = subprocess.run([py, "-c", "import fitz"], capture_output=True, text=True)
            if chk2.returncode == 0:
                return py
    return None


# Standalone extraction logic (runs either in-process with fitz OR via system python3)
EXTRACTOR_CORE = r'''
import json
import os
import re
import sys
from pathlib import Path
import fitz

PN_PATTERNS = [
    r"\bAS-[A-Z0-9][A-Z0-9-]{3,}\b",
    r"\bH13[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bCSE-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bBPN-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bSNK-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bFAN-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bMCP-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bPWS-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bRSC-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bCBL-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bAOC-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bAOM-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bBKT-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bBTR-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bPDB-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bFPB-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bSBM-[A-Z0-9][A-Z0-9-]{2,}\b",
    r"\bAST2600\b",
]
PN_REGEX = re.compile("|".join(PN_PATTERNS))


def is_toc_page(text: str) -> bool:
    low = text.lower()
    if "table of contents" in low or "list of figures" in low or "list of tables" in low:
        return True
    dot_leaders = len(re.findall(r"\.{5,}", text))
    return dot_leaders >= 5


def detect_printed_page(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return ""
    for candidate in (lines[-1], lines[0], lines[-2] if len(lines) > 1 else ""):
        m = re.match(r"^([A-Za-z]-)?(\d{1,3})$", candidate)
        if m:
            return candidate
    return ""


def analyze_pdf(manual_name: str, pdf_path: str) -> dict:
    doc = fitz.open(pdf_path)
    pages_meta = []
    figures = []
    part_numbers = {}
    key_pages = {}

    for idx in range(len(doc)):
        page = doc[idx]
        pdf_page = idx + 1
        text = page.get_text("text") or ""
        toc = is_toc_page(text)
        img_cnt = len(page.get_images(full=False))
        drw_cnt = len(page.get_drawings())
        printed = detect_printed_page(text)
        w_pt, h_pt = round(page.rect.width, 1), round(page.rect.height, 1)

        # Find Figure captions
        for m in re.finditer(r"(Figure\s+\d+-\d+[.:]?\s*[^\n]{0,120})", text, re.IGNORECASE):
            cap = re.sub(r"\s+", " ", m.group(1)).strip()
            figures.append({
                "manual": manual_name,
                "pdf_page": pdf_page,
                "printed_page": printed,
                "caption": cap,
                "is_toc": toc,
                "images": img_cnt,
                "drawings": drw_cnt,
            })

        # Find Part Numbers
        for line in text.splitlines():
            clean_line = re.sub(r"\s+", " ", line).strip()
            if not clean_line:
                continue
            for m in PN_REGEX.finditer(clean_line):
                pn = m.group(0).rstrip(".,;:)")
                entry = part_numbers.setdefault(pn, {"count": 0, "occurrences": []})
                entry["count"] += 1
                if len(entry["occurrences"]) < 6:
                    entry["occurrences"].append({
                        "manual": manual_name,
                        "pdf_page": pdf_page,
                        "context": clean_line[:180],
                    })

        pages_meta.append({
            "pdf_page": pdf_page,
            "printed_page": printed,
            "is_toc": toc,
            "images": img_cnt,
            "drawings": drw_cnt,
            "width_pt": w_pt,
            "height_pt": h_pt,
            "text": text,
        })

    # Extract revision info from first 4 pages
    cover_text = "\n---\n".join(p["text"] for p in pages_meta[:4])
    rev_match = re.search(r"Revision\s+[\d.]+[A-Za-z0-9.\- ]*", cover_text, re.IGNORECASE)
    revision = rev_match.group(0).strip() if rev_match else ""

    doc.close()
    return {
        "manual": manual_name,
        "pdf_path": pdf_path,
        "page_count": len(pages_meta),
        "revision": revision,
        "cover_text": cover_text[:3000],
        "figures": figures,
        "part_numbers": part_numbers,
        "pages": pages_meta,
    }


def score_diagram_page(page: dict, positive_patterns: list, negative_patterns: list) -> float:
    if page["is_toc"]:
        return -1000.0
    text = page["text"]
    low = text.lower()
    score = 0.0
    for pat, weight in positive_patterns:
        if re.search(pat, text, re.IGNORECASE):
            score += weight
    for pat, weight in negative_patterns:
        if re.search(pat, text, re.IGNORECASE):
            score -= weight
    # Diagrams have images or rich vector drawings
    if page["images"] > 0:
        score += 18.0 + min(page["images"], 6) * 2.0
    if page["drawings"] > 30:
        score += 15.0 + min(page["drawings"] / 50.0, 15.0)
    if page["images"] == 0 and page["drawings"] < 15:
        score -= 25.0
    # Slight penalty if purely long text page
    if len(low) > 2800:
        score -= 8.0
    return score


def pick_best_page(analyses: dict, manual_order: list, pos_pats: list, neg_pats: list) -> dict:
    best = None
    candidates = []
    for m_idx, m_name in enumerate(manual_order):
        manual_bonus = 6.0 if m_idx == 0 else 0.0
        for p in analyses[m_name]["pages"]:
            sc = score_diagram_page(p, pos_pats, neg_pats) + manual_bonus
            if sc > 10.0:
                cand = {
                    "manual": m_name,
                    "pdf_page": p["pdf_page"],
                    "printed_page": p["printed_page"],
                    "score": round(sc, 2),
                    "images": p["images"],
                    "drawings": p["drawings"],
                    "snippet": re.sub(r"\s+", " ", p["text"])[:220],
                }
                candidates.append(cand)
                if best is None or sc > best["score"]:
                    best = cand
    candidates.sort(key=lambda x: x["score"], reverse=True)
    return {"selected": best, "top_candidates": candidates[:6]}


def render_page_png(pdf_path: str, pdf_page: int, out_png: str, max_width: int = 1200) -> dict:
    doc = fitz.open(pdf_path)
    page = doc[pdf_page - 1]
    scale = min(2.2, float(max_width) / max(page.rect.width, 1.0))
    mat = fitz.Matrix(scale, scale)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    pix.save(out_png)
    info = {
        "path": out_png,
        "width_px": pix.width,
        "height_px": pix.height,
        "bytes": os.path.getsize(out_png),
        "pdf_page": pdf_page,
    }
    doc.close()
    return info


def collect_section_pages(analysis: dict, keywords: list, max_pages: int = 18) -> list:
    hits = []
    for p in analysis["pages"]:
        if p["is_toc"]:
            continue
        low = p["text"].lower()
        matched = [kw for kw in keywords if kw.lower() in low]
        if matched:
            hits.append({
                "manual": analysis["manual"],
                "pdf_page": p["pdf_page"],
                "printed_page": p["printed_page"],
                "matched": matched,
                "text": p["text"][:4500],
            })
    return hits[:max_pages]


def run_extraction(mnl_2579: str, mnl_2564: str, job_dir: str) -> None:
    a2579 = analyze_pdf("MNL-2579", mnl_2579)
    a2564 = analyze_pdf("MNL-2564", mnl_2564)
    analyses = {"MNL-2579": a2579, "MNL-2564": a2564}
    pdf_paths = {"MNL-2579": mnl_2579, "MNL-2564": mnl_2564}

    targets = {
        "ref_front_view.png": {
            "manuals": ["MNL-2579"],
            "pos": [
                (r"Figure\s+\d+-\d+[.:]?\s*Chassis\s+Front\s+View", 60.0),
                (r"Chassis\s+Front\s+View", 45.0),
                (r"Front\s+View", 25.0),
                (r"Control\s+Panel", 15.0),
                (r"Drive\s+Bay|NVMe|2\.5", 10.0),
            ],
            "neg": [
                (r"Rear\s+View", 25.0),
                (r"Top\s+View", 25.0),
                (r"Drive\s+Carrier\s+Indicators", 5.0),
            ],
        },
        "ref_rear_view.png": {
            "manuals": ["MNL-2579"],
            "pos": [
                (r"Figure\s+\d+-\d+[.:]?\s*Chassis\s+Rear\s+View", 60.0),
                (r"Chassis\s+Rear\s+View", 45.0),
                (r"Rear\s+View", 25.0),
                (r"Power\s+Supply|Redundant", 15.0),
                (r"Rear\s+I/O|BMC\s+LAN|VGA", 12.0),
            ],
            "neg": [
                (r"Front\s+View", 25.0),
                (r"Top\s+View", 25.0),
            ],
        },
        "ref_top_view.png": {
            "manuals": ["MNL-2579"],
            "pos": [
                (r"Figure\s+\d+-\d+[.:]?\s*(Chassis\s+)?Top\s+View", 60.0),
                (r"Chassis\s+Top\s+View", 45.0),
                (r"Internal\s+Layout|Chassis\s+Layout|Top\s+Chassis\s+View", 40.0),
                (r"Top\s+View", 28.0),
                (r"Air\s+Shroud|Cooling\s+Fan|Backplane", 12.0),
            ],
            "neg": [
                (r"Front\s+View", 20.0),
                (r"Rear\s+View", 20.0),
                (r"Removing\s+the\s+Top\s+Cover", 12.0),
                (r"Motherboard\s+Layout", 18.0),
            ],
        },
        "ref_h13ssw_layout.png": {
            "manuals": ["MNL-2564", "MNL-2579"],
            "pos": [
                (r"Figure\s+\d+-\d+[.:]?\s*H13SSW\s+Motherboard\s+Layout", 70.0),
                (r"H13SSW\s+Motherboard\s+Layout", 55.0),
                (r"Motherboard\s+Layout", 45.0),
                (r"DIMMA1|DIMML1|JAIOM|M\.2-C1|SP5", 15.0),
            ],
            "neg": [
                (r"Block\s+Diagram", 35.0),
                (r"Quick\s+Reference\s+Table", 10.0),
                (r"Rear\s+I/O\s+Ports", 15.0),
            ],
        },
        "ref_block_diagram.png": {
            "manuals": ["MNL-2564", "MNL-2579"],
            "pos": [
                (r"Figure\s+\d+-\d+[.:]?\s*(System\s+)?Block\s+Diagram", 70.0),
                (r"System\s+Block\s+Diagram", 55.0),
                (r"Block\s+Diagram", 40.0),
                (r"AST2600|EPYC|SP5|DDR5|PCIe", 14.0),
            ],
            "neg": [
                (r"Motherboard\s+Layout", 30.0),
            ],
        },
    }

    selected_diagrams = {}
    rendered_pngs = {}
    for fname, cfg in targets.items():
        pick = pick_best_page(analyses, cfg["manuals"], cfg["pos"], cfg["neg"])
        selected_diagrams[fname] = pick
        sel = pick["selected"]
        if sel:
            out_png = os.path.join(job_dir, fname)
            rendered_pngs[fname] = render_page_png(
                pdf_paths[sel["manual"]], sel["pdf_page"], out_png, max_width=1200
            )
            rendered_pngs[fname]["manual"] = sel["manual"]
            rendered_pngs[fname]["printed_page"] = sel["printed_page"]

    # Merge Part Numbers across both manuals
    merged_pns = {}
    for a in (a2579, a2564):
        for pn, info in a["part_numbers"].items():
            m = merged_pns.setdefault(pn, {"count": 0, "occurrences": []})
            m["count"] += info["count"]
            m["occurrences"].extend(info["occurrences"])
    # Deduplicate and keep top 8 occurrences per P/N
    for pn, info in merged_pns.items():
        info["occurrences"] = info["occurrences"][:8]

    def dump_page_range(analysis: dict, page_nums: list) -> list:
        by_num = {p["pdf_page"]: p for p in analysis["pages"]}
        out = []
        for num in page_nums:
            if num in by_num:
                p = by_num[num]
                out.append({
                    "manual": analysis["manual"],
                    "pdf_page": p["pdf_page"],
                    "printed_page": p["printed_page"],
                    "text": p["text"][:6000],
                })
        return out

    # Collect high-value text pages for accurate spec.json authoring
    sections_2579 = {
        "ch1_overview_views_layout": dump_page_range(a2579, list(range(7, 22))),
        "ch2_rails": dump_page_range(a2579, list(range(24, 29))),
        "ch3_components_part2": dump_page_range(a2579, list(range(44, 59))),
        "ch4_io_panel": dump_page_range(a2579, list(range(60, 66))),
        "appendix_b_specs": dump_page_range(a2579, list(range(max(1, a2579["page_count"] - 8), a2579["page_count"] + 1))),
    }

    sections_2564 = {
        "ch1_mb_overview_layout_block": dump_page_range(a2564, list(range(7, 17))),
        "ch2_mounting_memory_io": dump_page_range(a2564, [19, 20, 21, 31, 32, 33, 34, 35, 36]),
        "mb_specs_search": collect_section_pages(
            a2564,
            ["Physical Stats", "Form Factor", "Dimensions", "Expansion Slots", "M.2", "MCIO", "AST2600"],
            max_pages=12,
        ),
    }

    facts = {
        "manuals": {
            "MNL-2579": {
                "page_count": a2579["page_count"],
                "revision": a2579["revision"],
                "cover_text": a2579["cover_text"],
                "figures_count": len(a2579["figures"]),
                "figures": a2579["figures"],
            },
            "MNL-2564": {
                "page_count": a2564["page_count"],
                "revision": a2564["revision"],
                "cover_text": a2564["cover_text"],
                "figures_count": len(a2564["figures"]),
                "figures": a2564["figures"],
            },
        },
        "selected_diagrams": selected_diagrams,
        "rendered_pngs": rendered_pngs,
        "part_numbers": dict(sorted(merged_pns.items())),
        "sections_2579": sections_2579,
        "sections_2564": sections_2564,
    }

    out_facts = os.path.join(job_dir, "extracted_facts.json")
    with open(out_facts, "w", encoding="utf-8") as f:
        json.dump(facts, f, indent=2, ensure_ascii=False)

    print(json.dumps({
        "ok": True,
        "rendered_pngs": rendered_pngs,
        "part_numbers_count": len(merged_pns),
        "facts_bytes": os.path.getsize(out_facts),
    }))


if __name__ == "__main__":
    run_extraction(sys.argv[1], sys.argv[2], sys.argv[3])
'''


def main() -> None:
    downloads: dict[str, Any] = {}
    for name, url in MANUALS.items():
        dest = DOCS_DIR / f"{name}.pdf"
        downloads[name] = download_pdf(name, url, dest)

    mnl_2579 = str(DOCS_DIR / "MNL-2579.pdf")
    mnl_2564 = str(DOCS_DIR / "MNL-2564.pdf")

    helper_path = DOCS_DIR / "_extract_core.py"
    helper_path.write_text(EXTRACTOR_CORE, encoding="utf-8")

    backend = "unknown"
    fitz_mod = _ensure_fitz()
    if fitz_mod is not None:
        backend = "inprocess_pymupdf"
        ns: dict[str, Any] = {}
        exec(compile(EXTRACTOR_CORE, str(helper_path), "exec"), ns)
        ns["run_extraction"](mnl_2579, mnl_2564, str(_JOB_DIR))
    else:
        sys_py = _ensure_system_python_fitz()
        if not sys_py:
            raise RuntimeError("Could not obtain PyMuPDF (fitz) in Blender Python or system python3")
        backend = f"subprocess_pymupdf:{sys_py}"
        proc = subprocess.run(
            [sys_py, str(helper_path), mnl_2579, mnl_2564, str(_JOB_DIR)],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Extractor subprocess failed:\n{proc.stderr[-2000:]}\n{proc.stdout[-1000:]}")

    facts_path = _JOB_DIR / "extracted_facts.json"
    facts = json.loads(facts_path.read_text(encoding="utf-8"))

    expected_pngs = [
        "ref_front_view.png",
        "ref_rear_view.png",
        "ref_top_view.png",
        "ref_h13ssw_layout.png",
        "ref_block_diagram.png",
    ]
    missing_pngs = [p for p in expected_pngs if not (_JOB_DIR / p).exists()]
    png_summary = {}
    for p in expected_pngs:
        fp = _JOB_DIR / p
        if fp.exists():
            info = facts.get("rendered_pngs", {}).get(p, {})
            png_summary[p] = {
                "bytes": fp.stat().st_size,
                "width_px": info.get("width_px"),
                "height_px": info.get("height_px"),
                "manual": info.get("manual"),
                "pdf_page": info.get("pdf_page"),
                "printed_page": info.get("printed_page"),
            }

    status = {
        "status": "ok" if not missing_pngs else "err",
        "duration_sec": round(time.time() - T0, 2),
        "backend": backend,
        "job_dir": str(_JOB_DIR),
        "downloads": downloads,
        "manuals": {
            k: {
                "page_count": v["page_count"],
                "revision": v["revision"],
                "figures_count": v["figures_count"],
            }
            for k, v in facts.get("manuals", {}).items()
        },
        "rendered_pngs": png_summary,
        "missing_pngs": missing_pngs,
        "part_numbers_discovered": sorted(facts.get("part_numbers", {}).keys()),
        "extracted_facts_bytes": facts_path.stat().st_size,
        "deviations_from_spec": [],
    }
    (_JOB_DIR / "status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


main()
