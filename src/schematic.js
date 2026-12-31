// Interactive SVG H13SSW Block Diagram (20 Blocks, Bidirectional 3D Highlight)
// Enhanced with animated data-flow dashes for 128 PCIe 5.0 lanes & 12x DDR5 channels (MNL-2564 Fig 1-3)

import { BLOCK_DIAGRAM, ALL_INSPECTABLE_PARTS } from "../hardware_data.js";
import { getLang, t } from "./i18n.js";

const SVG_NS = "http://www.w3.org/2000/svg";
const PARTS_BY_ID = new Map(ALL_INSPECTABLE_PARTS.map((p) => [p.id, p]));

const GROUP_COLORS = {
  compute:    { fill: "rgba(14, 165, 233, 0.16)", stroke: "#38bdf8" },
  memory:     { fill: "rgba(139, 92, 246, 0.16)", stroke: "#a78bfa" },
  storage:    { fill: "rgba(6, 182, 212, 0.15)",  stroke: "#22d3ee" },
  networking: { fill: "rgba(56, 189, 248, 0.13)", stroke: "#60a5fa" },
  management: { fill: "rgba(245, 158, 11, 0.14)", stroke: "#f59e0b" },
  cooling:    { fill: "rgba(16, 185, 129, 0.14)", stroke: "#34d399" },
  power:      { fill: "rgba(249, 115, 22, 0.16)", stroke: "#f97316" },
  rack:       { fill: "rgba(234, 88, 12, 0.14)",  stroke: "#fb923c" },
};

export function createSchematicController({
  modalEl,
  legendEl,
  svgWrapEl,
  refWrapEl,
  refToggleBtn,
  closeBtn,
  triggerBtn,
  onSelectGlbNode,
  getSelectedPartId,
  onOpenChange,
}) {
  const svgBlockEls = new Map();
  let showingRef = false;

  function build() {
    const lang = getLang();

    // Legend
    if (legendEl) {
      legendEl.innerHTML = "";
      Object.entries(BLOCK_DIAGRAM.busStyles).forEach(([key, cfg]) => {
        const item = document.createElement("span");
        item.className = `legend-item${cfg.animated ? " legend-animated" : ""}`;
        const label = lang === "en" && cfg.label_en ? cfg.label_en : cfg.label;
        item.innerHTML = `<span class="legend-swatch" style="background:${cfg.color}"></span>${label}`;
        item.dataset.bus = key;
        legendEl.appendChild(item);
      });
    }

    const { width, height } = BLOCK_DIAGRAM.viewBox;
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", t("schematicTitle"));

    // Architectural zone frames
    const zones = [
      { x: 10, y: 8, w: 1140, h: 86, title: t("zoneRack"), stroke: "rgba(249,115,22,0.28)" },
      { x: 10, y: 104, w: 1140, h: 444, title: t("zoneBoard"), stroke: "rgba(56,189,248,0.28)" },
      { x: 260, y: 554, w: 640, h: 156, title: t("zoneStorage"), stroke: "rgba(34,211,238,0.3)" },
    ];

    zones.forEach((z) => {
      const rect = document.createElementNS(SVG_NS, "rect");
      rect.setAttribute("x", String(z.x));
      rect.setAttribute("y", String(z.y));
      rect.setAttribute("width", String(z.w));
      rect.setAttribute("height", String(z.h));
      rect.setAttribute("rx", "12");
      rect.setAttribute("fill", "rgba(15, 23, 42, 0.42)");
      rect.setAttribute("stroke", z.stroke);
      rect.setAttribute("stroke-dasharray", "5 4");
      svg.appendChild(rect);

      const lbl = document.createElementNS(SVG_NS, "text");
      lbl.setAttribute("x", String(z.x + 12));
      lbl.setAttribute("y", String(z.y + 15));
      lbl.setAttribute("fill", "rgba(148,163,184,0.72)");
      lbl.setAttribute("font-size", "9.5");
      lbl.setAttribute("font-weight", "700");
      lbl.setAttribute("letter-spacing", "0.06em");
      lbl.textContent = z.title;
      svg.appendChild(lbl);
    });

    // Bandwidth summary callout badges (128x PCIe 5.0 Lanes & 12x DDR5 Channels)
    const callouts = [
      { x: 38, y: 288, text: "12× DDR5 ECC Channels (1DPC)", fill: "#a78bfa" },
      { x: 896, y: 288, text: "128× PCIe 5.0 Lanes (P0–P3 + G0–G3)", fill: "#38bdf8" },
    ];
    callouts.forEach((co) => {
      const txt = document.createElementNS(SVG_NS, "text");
      txt.setAttribute("x", String(co.x));
      txt.setAttribute("y", String(co.y));
      txt.setAttribute("fill", co.fill);
      txt.setAttribute("font-size", "10.5");
      txt.setAttribute("font-weight", "700");
      txt.setAttribute("letter-spacing", "0.03em");
      txt.textContent = `● ${co.text}`;
      svg.appendChild(txt);
    });

    const nodesById = new Map(BLOCK_DIAGRAM.nodes.map((n) => [n.id, n]));

    // Draw Edges (base line + animated high-speed flow overlay for PCIe 5.0, DDR5, NVMe, 25GbE)
    const edgesGroup = document.createElementNS(SVG_NS, "g");
    BLOCK_DIAGRAM.edges.forEach((edge) => {
      const a = nodesById.get(edge.from);
      const b = nodesById.get(edge.to);
      if (!a || !b) return;

      const ax = a.x + a.w / 2;
      const ay = a.y + a.h / 2;
      const bx = b.x + b.w / 2;
      const by = b.y + b.h / 2;
      const style = BLOCK_DIAGRAM.busStyles[edge.bus] || { color: "#64748b", dash: "", animated: false };

      const mx = (ax + bx) / 2;
      const my = (ay + by) / 2;
      const dx = Math.abs(bx - ax);
      const dy = Math.abs(by - ay);
      const d =
        dx > 40 && dy > 40
          ? `M ${ax} ${ay} Q ${ax} ${by} ${bx} ${by}`
          : `M ${ax} ${ay} L ${bx} ${by}`;

      // Base trace
      const path = document.createElementNS(SVG_NS, "path");
      path.setAttribute("d", d);
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", style.color);
      path.setAttribute("stroke-width", edge.bus === "pcie5" || edge.bus === "memory" ? "2.6" : "1.8");
      path.setAttribute("stroke-opacity", style.animated ? "0.35" : "0.72");
      if (style.dash) path.setAttribute("stroke-dasharray", style.dash);
      edgesGroup.appendChild(path);

      // Animated data-flow dashes for PCIe 5.0 / DDR5 / NVMe Gen5 / 25GbE fabric
      if (style.animated) {
        const flow = document.createElementNS(SVG_NS, "path");
        flow.setAttribute("d", d);
        flow.setAttribute("fill", "none");
        flow.setAttribute("stroke", style.color);
        flow.setAttribute("stroke-width", edge.bus === "pcie5" || edge.bus === "memory" ? "2.8" : "2.1");
        flow.setAttribute("stroke-linecap", "round");
        flow.setAttribute("stroke-opacity", "0.95");
        flow.setAttribute("class", `svg-flow-edge svg-flow-${edge.bus}`);
        edgesGroup.appendChild(flow);
      }

      if (edge.label) {
        const labelX = dx > 40 && dy > 40 ? ax * 0.25 + bx * 0.75 : mx;
        const labelY = dx > 40 && dy > 40 ? ay * 0.25 + by * 0.75 : my;
        const txt = document.createElementNS(SVG_NS, "text");
        txt.setAttribute("x", String(Math.round(labelX)));
        txt.setAttribute("y", String(Math.round(labelY - 3)));
        txt.setAttribute("text-anchor", "middle");
        txt.setAttribute("fill", style.color);
        txt.setAttribute("font-size", "9.5");
        txt.setAttribute("font-weight", "600");
        txt.setAttribute("paint-order", "stroke");
        txt.setAttribute("stroke", "#060a11");
        txt.setAttribute("stroke-width", "3.5");
        txt.textContent = edge.label;
        edgesGroup.appendChild(txt);
      }
    });
    svg.appendChild(edgesGroup);

    // Draw Clickable Nodes (all 20 blocks)
    svgBlockEls.clear();
    const nodesGroup = document.createElementNS(SVG_NS, "g");
    BLOCK_DIAGRAM.nodes.forEach((node) => {
      const gc = GROUP_COLORS[node.group] || GROUP_COLORS.compute;
      const g = document.createElementNS(SVG_NS, "g");
      g.setAttribute("class", "svg-block");
      g.setAttribute("tabindex", "0");
      g.setAttribute("role", "button");
      g.setAttribute("aria-label", `${node.label} — 3D`);
      g.dataset.blockId = node.id;
      g.dataset.glbNode = node.glbNode;

      const rect = document.createElementNS(SVG_NS, "rect");
      rect.setAttribute("class", "block-box");
      rect.setAttribute("x", String(node.x));
      rect.setAttribute("y", String(node.y));
      rect.setAttribute("width", String(node.w));
      rect.setAttribute("height", String(node.h));
      rect.setAttribute("rx", node.hero ? "12" : "9");
      rect.setAttribute("fill", gc.fill);
      rect.setAttribute("stroke", gc.stroke);
      rect.setAttribute("stroke-width", node.hero ? "2.6" : "1.6");
      g.appendChild(rect);

      const bgRect = document.createElementNS(SVG_NS, "rect");
      bgRect.setAttribute("x", String(node.x + 2));
      bgRect.setAttribute("y", String(node.y + 2));
      bgRect.setAttribute("width", String(node.w - 4));
      bgRect.setAttribute("height", String(node.h - 4));
      bgRect.setAttribute("rx", node.hero ? "10" : "7");
      bgRect.setAttribute("fill", "rgba(7, 11, 18, 0.78)");
      bgRect.setAttribute("pointer-events", "none");
      g.appendChild(bgRect);

      const bar = document.createElementNS(SVG_NS, "rect");
      bar.setAttribute("x", String(node.x + 2));
      bar.setAttribute("y", String(node.y + 2));
      bar.setAttribute("width", String(node.w - 4));
      bar.setAttribute("height", "4");
      bar.setAttribute("rx", "2");
      bar.setAttribute("fill", gc.stroke);
      bar.setAttribute("pointer-events", "none");
      g.appendChild(bar);

      const titleEl = document.createElementNS(SVG_NS, "text");
      titleEl.setAttribute("x", String(node.x + node.w / 2));
      titleEl.setAttribute("y", String(node.y + (node.hero ? 42 : 28)));
      titleEl.setAttribute("text-anchor", "middle");
      titleEl.setAttribute("fill", "#f8fafc");
      titleEl.setAttribute("font-size", node.hero ? "15" : "12");
      titleEl.setAttribute("font-weight", "700");
      titleEl.setAttribute("pointer-events", "none");
      titleEl.textContent = node.label;
      g.appendChild(titleEl);

      const subEl = document.createElementNS(SVG_NS, "text");
      subEl.setAttribute("x", String(node.x + node.w / 2));
      subEl.setAttribute("y", String(node.y + (node.hero ? 66 : 46)));
      subEl.setAttribute("text-anchor", "middle");
      subEl.setAttribute("fill", "#94a3b8");
      subEl.setAttribute("font-size", node.hero ? "11" : "9.6");
      subEl.setAttribute("pointer-events", "none");
      subEl.textContent = node.sublabel;
      g.appendChild(subEl);

      if (node.hero) {
        const heroHint = document.createElementNS(SVG_NS, "text");
        heroHint.setAttribute("x", String(node.x + node.w / 2));
        heroHint.setAttribute("y", String(node.y + 88));
        heroHint.setAttribute("text-anchor", "middle");
        heroHint.setAttribute("fill", "#38bdf8");
        heroHint.setAttribute("font-size", "10");
        heroHint.setAttribute("font-weight", "600");
        heroHint.setAttribute("pointer-events", "none");
        heroHint.textContent = t("cpuHeroHint");
        g.appendChild(heroHint);
      }

      const handleActivate = () => {
        close();
        if (onSelectGlbNode) onSelectGlbNode(node.glbNode);
      };

      g.addEventListener("click", handleActivate);
      g.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          handleActivate();
        }
      });

      nodesGroup.appendChild(g);
      svgBlockEls.set(node.id, g);
    });
    svg.appendChild(nodesGroup);

    if (svgWrapEl) {
      svgWrapEl.innerHTML = "";
      svgWrapEl.appendChild(svg);
    }
    syncHighlight();
  }

  function syncHighlight() {
    const selectedId = getSelectedPartId ? getSelectedPartId() : null;
    const activePart = PARTS_BY_ID.get(selectedId);
    svgBlockEls.forEach((g, blockId) => {
      const matches =
        Boolean(activePart) &&
        (g.dataset.glbNode === activePart.id || blockId === activePart.schematicBlockId);
      g.classList.toggle("active", matches);
    });
  }

  function syncRefToggleText() {
    if (!refToggleBtn) return;
    refToggleBtn.classList.toggle("active", showingRef);
    refToggleBtn.textContent = showingRef ? t("btnSchematicSvg") : t("btnSchematicPng");
  }

  function open() {
    if (!modalEl) return;
    syncHighlight();
    modalEl.classList.remove("hidden");
    if (triggerBtn) triggerBtn.classList.add("active");
    if (onOpenChange) onOpenChange(true);
  }

  function close() {
    if (!modalEl) return;
    modalEl.classList.add("hidden");
    if (triggerBtn) triggerBtn.classList.remove("active");
    if (onOpenChange) onOpenChange(false);
  }

  function isOpen() {
    return Boolean(modalEl && !modalEl.classList.contains("hidden"));
  }

  if (closeBtn) closeBtn.addEventListener("click", close);
  if (refToggleBtn) {
    refToggleBtn.addEventListener("click", () => {
      showingRef = !showingRef;
      if (refWrapEl) refWrapEl.classList.toggle("hidden", !showingRef);
      if (svgWrapEl) svgWrapEl.classList.toggle("hidden", showingRef);
      syncRefToggleText();
    });
  }

  return {
    build,
    syncHighlight,
    syncRefToggleText,
    open,
    close,
    isOpen,
  };
}
