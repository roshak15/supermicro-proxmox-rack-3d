// Dual-Stack Enterprise OS Vector Web UI Controller (100% crisp HTML/CSS/SVG, zero blurry WebGL text)
// Mode 1: Proxmox VE 8.3 (Debian 12, QEMU/KVM + LXC + ZFS/Ceph + RRD SVG graphs + noVNC/xterm.js + Task Log)
// Mode 2: AlmaLinux 9.5 / 10 (RHEL-compatible Cockpit :9090 + libvirt/KVM + rootless Podman Quadlet + Live CLI)
// Bidirectionally bound to the 3D Supermicro AS-1115CS-TNR hardware, 2N Power/UPS, Storage & Thermal engines!

const PODMAN_PODS = [
  {
    id: "pod-ingress",
    name: "pod-edge-ingress",
    quadlet: "/etc/containers/systemd/edge-ingress.container",
    containers: "traefik:v3.2 + crowdsec-bouncer",
    ports: "0.0.0.0:80,443->8080,8443/tcp",
    user: "svc-edge (uid 1001 rootless)",
    vcpu: 6,
    ramGb: 16,
    watts: 34,
    iopsK: 28,
    netGbps: 3.4,
    running: true,
    health: "healthy",
  },
  {
    id: "pod-pgha",
    name: "pod-postgres17-plp",
    quadlet: "/etc/containers/systemd/postgres17-plp.container",
    containers: "postgres:17-alpine + patroni + pgbouncer",
    ports: "10.10.20.11:5432->5432/tcp",
    user: "postgres (uid 1002 rootless)",
    vcpu: 16,
    ramGb: 96,
    watts: 78,
    iopsK: 145,
    netGbps: 4.8,
    running: true,
    health: "healthy (O_DSYNC on SN861 PLP)",
  },
  {
    id: "pod-obs",
    name: "pod-observability",
    quadlet: "/etc/containers/systemd/observability.container",
    containers: "prometheus:v3.0 + victoria-metrics + grafana",
    ports: "10.10.10.15:3000,9090/tcp",
    user: "mon (uid 1003 rootless)",
    vcpu: 8,
    ramGb: 32,
    watts: 42,
    iopsK: 52,
    netGbps: 2.1,
    running: false,
    health: "stopped",
  },
];

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function makeSparklineSvg(values, strokeHex, fillRgba) {
  const w = 220;
  const h = 52;
  const pts = values.length > 1 ? values : [0.2, 0.25];
  const stepX = w / (pts.length - 1);
  const coords = pts.map((v, idx) => {
    const clamped = Math.max(0.02, Math.min(0.98, v));
    const x = (idx * stepX).toFixed(1);
    const y = (h - clamped * (h - 8) - 4).toFixed(1);
    return `${x},${y}`;
  });
  const poly = coords.join(" ");
  const area = `0,${h} ${poly} ${w},${h}`;
  return `<svg viewBox="0 0 ${w} ${h}" class="rrd-spark-svg" preserveAspectRatio="none" aria-hidden="true">
    <polygon points="${area}" fill="${fillRgba}" />
    <polyline points="${poly}" fill="none" stroke="${strokeHex}" stroke-width="2" stroke-linejoin="round" />
  </svg>`;
}

export function createDualStackOsController({
  containerEl,
  getLang,
  proxmoxCtrl,
  storageEngine,
  powerEngine,
  physicsEngine,
  networkCtrl,
  onStackWorkloadChanged,
}) {
  const state = {
    open: false,
    stack: "proxmox", // "proxmox" | "almalinux"
    pveSelectedId: "vm101",
    cockpitTab: "overview", // overview | storage | networking | vms | podman | terminal
    selectedQuadletId: "pod-pgha",
    terminalCmd: "zpool status -v",
    terminalHistory: [],
    pods: PODMAN_PODS.map((p) => ({ ...p })),
    rrdHistory: {
      cpu: [0.24, 0.28, 0.27, 0.31, 0.29, 0.33, 0.30, 0.32, 0.35, 0.31, 0.33, 0.34],
      ram: [0.35, 0.35, 0.36, 0.36, 0.38, 0.38, 0.38, 0.38, 0.39, 0.39, 0.39, 0.39],
      io: [0.18, 0.24, 0.21, 0.30, 0.26, 0.29, 0.25, 0.31, 0.28, 0.34, 0.30, 0.32],
      net: [0.15, 0.19, 0.17, 0.22, 0.20, 0.21, 0.18, 0.24, 0.22, 0.25, 0.23, 0.24],
    },
    taskLog: [
      { ts: "19:40:12", node: "pve1", msg: "systemd[1]: Supermicro H13SSW EPYC 9554P (64C) + 10x WD SN861 Gen5 initialized" },
      { ts: "19:41:05", node: "pve1", msg: "zpool import nvme-gen5-pool & jbod-hc590-tank (CSE-826 SAS4 multipath ONLINE)" },
    ],
  };

  let lastPhysicsSnap = null;
  let lastPowerSnap = null;
  let lastStorageSnap = null;

  function logTask(node, msg) {
    const d = new Date();
    const ts = d.toTimeString().slice(0, 8);
    state.taskLog.unshift({ ts, node, msg });
    if (state.taskLog.length > 18) state.taskLog.length = 18;
  }

  function getPodmanExtraLoad() {
    if (state.stack !== "almalinux") {
      return { vcpu: 0, ramGb: 0, watts: 0, iopsK: 0, netGbps: 0, activePods: 0 };
    }
    const active = state.pods.filter((p) => p.running);
    return {
      vcpu: active.reduce((s, p) => s + p.vcpu, 0),
      ramGb: active.reduce((s, p) => s + p.ramGb, 0),
      watts: active.reduce((s, p) => s + p.watts, 0),
      iopsK: active.reduce((s, p) => s + p.iopsK, 0),
      netGbps: active.reduce((s, p) => s + p.netGbps, 0),
      activePods: active.length,
    };
  }

  function stopAllPodsForNut() {
    let changed = false;
    state.pods.forEach((p) => {
      if (p.running) {
        p.running = false;
        p.health = "stopped (NUT FSD)";
        changed = true;
      }
    });
    if (changed) {
      logTask("alma-sm1115", "NUT upsmon FSD: systemctl stop pod-*.service & virsh shutdown --mode acpi");
      if (state.open) render();
    }
  }

  function recordTelemetrySample({ physicsSnap, powerSnap, storageSnap }) {
    lastPhysicsSnap = physicsSnap;
    lastPowerSnap = powerSnap;
    lastStorageSnap = storageSnap;

    if (!physicsSnap || !proxmoxCtrl) return;
    const t = proxmoxCtrl.state.telemetry;
    const podLoad = getPodmanExtraLoad();
    const cpuFrac = Math.min(0.98, t.loadRatio + podLoad.vcpu / 64);
    const ramFrac = Math.min(0.98, (t.usedRamGb || 192 + podLoad.ramGb) / 512);
    const ioFrac = Math.min(0.98, (t.iopsK + podLoad.iopsK) / 700);
    const netFrac = Math.min(0.98, (t.netGbps + podLoad.netGbps) / (storageSnap?.fabricId === "2x100g" ? 120 : 40));

    const pushSample = (arr, v) => {
      arr.push(Number(v.toFixed(3)));
      if (arr.length > 16) arr.shift();
    };
    pushSample(state.rrdHistory.cpu, cpuFrac);
    pushSample(state.rrdHistory.ram, ramFrac);
    pushSample(state.rrdHistory.io, ioFrac);
    pushSample(state.rrdHistory.net, netFrac);
  }

  function evaluateTerminalCommand(rawCmd) {
    const cmd = rawCmd.trim();
    const vms = proxmoxCtrl ? proxmoxCtrl.state.vms : [];
    const st = lastStorageSnap || storageEngine.evaluateAll();
    const pw = lastPowerSnap || powerEngine.step(0.01, {});
    const ph = lastPhysicsSnap || physicsEngine.step(0.01, {});

    if (cmd.startsWith("virsh list")) {
      const rows = [
        " Id   Name                  State      vCPU   RAM      Backing Pool",
        "--------------------------------------------------------------------------",
      ];
      vms.forEach((v, idx) => {
        const idStr = v.running ? String(idx + 1).padEnd(4) : "-   ";
        const domName = v.name.replace(/^\d+\s+/, "alma-").padEnd(21);
        const stStr = (v.running ? "running" : "shut off").padEnd(10);
        rows.push(` ${idStr} ${domName} ${stStr} ${String(v.vcpu).padEnd(6)} ${String(v.ramGb + " GiB").padEnd(8)} nvme-gen5-pool`);
      });
      return rows.join("\n");
    }

    if (cmd.startsWith("podman pod ps") || cmd === "podman ps") {
      const rows = [
        "POD ID        NAME                  STATUS    CONTAINERS                    PORTS",
      ];
      state.pods.forEach((p, idx) => {
        const pid = `9f4c2a1${idx}b8e0`;
        const stStr = (p.running ? "Running" : "Exited").padEnd(9);
        rows.push(`${pid}  ${p.name.padEnd(20)}  ${stStr} ${p.containers.padEnd(29)} ${p.ports}`);
      });
      return rows.join("\n");
    }

    if (cmd.startsWith("zpool status")) {
      return storageEngine.formatCliStatus("nvme") + "\n\n" + storageEngine.formatCliStatus("jbod");
    }

    if (cmd.startsWith("nvme list")) {
      const lines = [
        "Node             SN                   Model                          Namespace Usage                      FW Rev",
        "---------------- -------------------- ------------------------------ --------- -------------------------- --------",
      ];
      storageEngine.state.nvmeBays.forEach((b, i) => {
        if (b.state === "removed") return;
        lines.push(
          `${b.device.padEnd(16)} WUS5EA1A1ESP${String(700 + i)}      WD Ultrastar DC SN861          1          16.00  TB /  16.00  TB    R4120010`
        );
      });
      lines.push(`/dev/nvme10n1    SMM2BOOT0001         Supermicro M.2-C1 2280         1         960.20  GB / 960.20  GB    ECFM15.1`);
      lines.push(`/dev/nvme11n1    SMM2BOOT0002         Supermicro M.2-C2 2280         1         960.20  GB / 960.20  GB    ECFM15.1`);
      return lines.join("\n");
    }

    if (cmd.startsWith("ip -br")) {
      const speed = st.fabricId === "2x100g" ? "200Gbps(2x100G-QSFP28)" : "50Gbps(2x25G-SFP28)";
      return [
        "lo               UNKNOWN        127.0.0.1/8 ::1/128",
        "eno1-ipmi        UP             10.10.99.11/24  (AST2600 Dedicated BMC • CAT6A Yellow)",
        `enp1s0f0np0      UP             master bond0    (AIOM1 SFP28 DAC Cyan)`,
        `enp1s0f1np1      UP             master bond0    (AIOM2 SFP28 DAC Amber)`,
        `bond0            UP             LACP 802.3ad ${speed}`,
        "br-vlan10@bond0  UP             10.10.10.11/24  (VM & Podman Production Bridge)",
        "br-ceph20@bond0  UP             10.10.20.11/24  (Storage Replication / MTU 9000)",
      ].join("\n");
    }

    if (cmd.startsWith("upsc ")) {
      const u = pw.ups;
      const statusFlag =
        u.mode === "ONLINE"
          ? "OL"
          : u.mode === "CHARGING"
          ? "OL CHRG"
          : u.mode === "LOW_BATTERY_FSD"
          ? "OB DISCHRG LB FSD"
          : u.mode === "ON_BATTERY"
          ? "OB DISCHRG"
          : u.mode;
      return [
        `battery.charge: ${u.socPct}`,
        `battery.charge.low: 20`,
        `battery.runtime: ${Math.round(u.runtimeSec)}`,
        `battery.type: ${u.profileLabel}`,
        `device.model: Supermicro-Rack-2U-Online-3000VA`,
        `input.voltage: ${u.inputVoltageV.toFixed(1)}`,
        `output.voltage: ${u.outputVoltageV.toFixed(1)}`,
        `ups.load: ${u.loadPct}`,
        `ups.realpower.nominal: 2700`,
        `ups.power.nominal: 3000`,
        `ups.realpower: ${Math.round(u.outW)}`,
        `ups.status: ${statusFlag}`,
      ].join("\n");
    }

    if (cmd.startsWith("ipmitool")) {
      const intr = ph.chassisIntrusionAlarm ? "CRITICAL (LID OPEN!)" : "ok (Closed)";
      return [
        `CPU1 Temp        | ${ph.cpuTempC.toFixed(1)} degrees C    | ${ph.thermalThrottling ? "cr (PROCHOT#)" : "ok"}`,
        `Inlet Temp       | ${ph.ambientTempC.toFixed(1)} degrees C    | ok`,
        `Exhaust Temp     | ${ph.exhaustTempC.toFixed(1)} degrees C    | ok`,
        `FAN1..FAN6       | ${ph.fanRpm} RPM          | ${ph.chassisIntrusionAlarm ? "nr (100% EMERG)" : "ok"}`,
        `Chassis Intru JL1| ${intr}`,
        `PWS1 (PDU-A)     | ${Math.round(pw.devices.pve1.psu1.acW)} Watts (${Math.round(pw.devices.pve1.psu1.eff * 100)}%) | ${pw.devices.pve1.psu1.alive ? "ok" : "FAULT"}`,
        `PWS2 (PDU-B)     | ${Math.round(pw.devices.pve1.psu2.acW)} Watts (${Math.round(pw.devices.pve1.psu2.eff * 100)}%) | ${pw.devices.pve1.psu2.alive ? "ok" : "FAULT"}`,
      ].join("\n");
    }

    if (cmd.startsWith("cat /etc/containers/systemd")) {
      const pod = state.pods.find((p) => p.id === state.selectedQuadletId) || state.pods[1];
      return [
        `# ${pod.quadlet} (AlmaLinux 9.5 systemd Quadlet rootless unit)`,
        `[Unit]`,
        `Description=${pod.name} (${pod.containers})`,
        `After=network-online.target zfs-mount.service`,
        ``,
        `[Container]`,
        `Image=docker.io/library/${pod.containers.split(" ")[0]}`,
        `PublishPort=${pod.ports.split("->")[0]}`,
        `Volume=/nvme-gen5-pool/${pod.id}:/var/lib/data:Z`,
        `HealthCmd=/usr/bin/pg_isready -q || exit 1`,
        ``,
        `[Service]`,
        `Restart=always`,
      ].join("\n");
    }

    if (cmd.startsWith("net-topo") || cmd.startsWith("routeros") || cmd.startsWith("ngfw-cli")) {
      if (networkCtrl) {
        const netGbps = (proxmoxCtrl?.state.telemetry.netGbps || 12.0) + getPodmanExtraLoad().netGbps;
        return networkCtrl.formatCliOutput(netGbps, st.nvme.health);
      }
      return "Network variant controller unavailable.";
    }

    return [
      `AlmaLinux release 9.5 (Teal Serval) • Kernel 5.14.0-503.el9.x86_64 • Supermicro H13SSW (AMD EPYC 9554P)`,
      `Available live commands: net-topo | virsh list --all | podman pod ps | zpool status -v | nvme list | ip -br a | upsc ups@localhost | ipmitool sdr`,
    ].join("\n");
  }

  function renderProxmoxWindow(cs, st, pw, ph) {
    const vms = proxmoxCtrl.state.vms;
    const selVm = vms.find((v) => v.id === state.pveSelectedId) || vms[0];
    const nvmeHealthClass = st.nvme.health === "ONLINE" ? "ok" : st.nvme.health === "FAULTED" ? "err" : "warn";
    const jbodHealthClass = st.jbod.health === "ONLINE" ? "ok" : st.jbod.health === "FAULTED" ? "err" : "warn";

    const treeVms = vms
      .map(
        (v) => `<button type="button" class="os-tree-item ${v.id === selVm.id ? "active" : ""}" data-pve-vm="${v.id}">
          <span class="os-status-dot ${v.running ? "on" : "off"}"></span>
          <span>${v.type === "LXC" ? "📦" : "🖥"} ${escapeHtml(v.name)}</span>
          <small>${escapeHtml(v.host)}</small>
        </button>`
      )
      .join("");

    const logsHtml = state.taskLog
      .slice(0, 6)
      .map((l) => `<div class="os-log-row"><span>${l.ts}</span> <b>${l.node}</b> ${escapeHtml(l.msg)}</div>`)
      .join("");

    return `
      <div class="os-window-shell os-theme-pve">
        <div class="os-topbar">
          <div class="os-brand">
            <span class="os-badge pve">PROXMOX VE 8.3</span>
            <strong>Datacenter • pve1 (Supermicro AS-1115CS-TNR)</strong>
          </div>
          <div class="os-stack-switch" role="tablist" aria-label="OS Stack Switcher">
            <button type="button" class="active" data-set-stack="proxmox">🟠 Proxmox VE 8.3</button>
            <button type="button" data-set-stack="almalinux">🔵 AlmaLinux 9/10 Cockpit</button>
          </div>
          <button type="button" class="os-close-btn" data-os-close="1" aria-label="Close">✕</button>
        </div>

        <div class="os-action-toolbar">
          <span class="os-sel-title">${escapeHtml(selVm.name)} (${selVm.host.toUpperCase()} • ${selVm.vcpu} vCPU • ${selVm.ramGb} GB ECC)</span>
          <div class="os-action-btns">
            <button type="button" data-pve-act="start" ${selVm.running ? "disabled" : ""}>▶ Start</button>
            <button type="button" data-pve-act="stop" ${!selVm.running ? "disabled" : ""}>⏹ Shutdown</button>
            <button type="button" data-pve-act="reboot" ${!selVm.running ? "disabled" : ""}>↻ Reboot</button>
            <button type="button" data-pve-act="migrate">⇄ ${cs ? "Živá migrace" : "Live Migrate"}</button>
            <button type="button" data-pve-act="ha">⚡ HA Failover</button>
          </div>
        </div>

        <div class="os-body-grid">
          <aside class="os-sidebar">
            <div class="os-tree-group">${cs ? "UZLY CLUSTERU (QUORUM)" : "CLUSTER NODES"}</div>
            <div class="os-tree-static">🖧 pve1 (U11 • ${Math.round(pw.devices.pve1.acTotalW)}W AC • ${ph.cpuTempC}°C)</div>
            <div class="os-tree-static">🖧 pve2 (U9 • Peer) &amp; pve3 (U7 • Peer)</div>
            <div class="os-tree-group">QEMU/KVM &amp; LXC</div>
            ${treeVms}
            <div class="os-tree-group">${cs ? "ÚLOŽIŠTĚ (ZFS / CEPH / JBOD)" : "STORAGE POOLS"}</div>
            <div class="os-tree-storage ${nvmeHealthClass}">💾 nvme-gen5-pool (${st.nvme.usableTb}/${st.nvme.rawTb} TB • ${st.nvme.health})</div>
            <div class="os-tree-storage ${jbodHealthClass}">🗄 jbod-hc590-tank (${st.jbod.usableTb}/${st.jbod.rawTb} TB • ${st.jbod.health})</div>
            <div class="os-tree-storage ok">🔐 local-zfs (2× M.2 Mirror rpool)</div>
          </aside>

          <section class="os-main-pane">
            <div class="os-rrd-grid">
              <div class="os-rrd-card">
                <div class="os-rrd-head"><span>EPYC 9554P CPU</span><b>${Math.round(state.rrdHistory.cpu.at(-1) * 100)}% (${ph.cpuTempC} °C)</b></div>
                ${makeSparklineSvg(state.rrdHistory.cpu, "#f97316", "rgba(249,115,22,0.18)")}
              </div>
              <div class="os-rrd-card">
                <div class="os-rrd-head"><span>12-Ch DDR5 ECC</span><b>${Math.round(state.rrdHistory.ram.at(-1) * 512)} / 512 GB</b></div>
                ${makeSparklineSvg(state.rrdHistory.ram, "#a78bfa", "rgba(167,139,250,0.18)")}
              </div>
              <div class="os-rrd-card">
                <div class="os-rrd-head"><span>NVMe + JBOD I/O</span><b>R ${st.nvme.maxReadGBs} / W ${st.nvme.maxWriteGBs} GB/s</b></div>
                ${makeSparklineSvg(state.rrdHistory.io, "#38bdf8", "rgba(56,189,248,0.18)")}
              </div>
              <div class="os-rrd-card">
                <div class="os-rrd-head"><span>${escapeHtml(st.nvme.fabricLabel)}</span><b>PDU-A ${Math.round(pw.pduA.acW)}W | B ${Math.round(pw.pduB.acW)}W</b></div>
                ${makeSparklineSvg(state.rrdHistory.net, "#34d399", "rgba(52,211,153,0.18)")}
              </div>
            </div>

            <div class="os-console-and-summary">
              <div class="os-novnc-box">
                <div class="os-novnc-bar">
                  <span>🖥 ${selVm.type === "LXC" ? "xterm.js" : "noVNC"} — ${escapeHtml(selVm.name)} @ ${selVm.host}</span>
                  <span class="os-pill ${selVm.running ? "ok" : "off"}">${selVm.running ? "RUNNING" : "STOPPED"}</span>
                </div>
                <pre class="os-novnc-screen">${
                  selVm.running
                    ? selVm.screenLines.map((l) => escapeHtml(l.text)).join("\n") +
                      `\nroot@guest:~# lsblk -d -> virtio-scsi (${st.nvme.topologyName} • ${st.nvme.health})`
                    : cs
                    ? "[VM je vypnutá — klikni na ▶ Start v horní liště]"
                    : "[Guest is powered off — click ▶ Start above]"
                }</pre>
              </div>

              <div class="os-health-card">
                <h4>${cs ? "Stav Hardwaru, 2N Napájení & Úložiště" : "Hardware, 2N Power & Storage Health"}</h4>
                <ul>
                  <li><b>2N Power:</b> PSU1 (PDU-A): <code>${Math.round(pw.devices.pve1.psu1.acW)} W</code> • PSU2 (PDU-B): <code>${Math.round(pw.devices.pve1.psu2.acW)} W</code></li>
                  <li><b>2U UPS (U1–U2):</b> <code>${pw.ups.mode}</code> • SoC <code>${pw.ups.socPct}%</code> • Runtime <code>${pw.ups.runtimeMin} min</code></li>
                  <li><b>U16–U18 Stack:</b> <code>${networkCtrl ? escapeHtml(networkCtrl.getVariant().badge) : "CCR2216 + PA-3410 + CRS518"}</code></li>
                  <li><b>10× WD SN861:</b> <code>${st.nvme.health}</code> — ${escapeHtml(cs ? st.nvme.bottleneckCs : st.nvme.bottleneckEn)}</li>
                  <li><b>6× FAN-0163L4:</b> <code>${ph.fanRpm} RPM (${ph.noiseDba} dBA)</code> ${ph.chassisIntrusionAlarm ? "⚠️ <b>JL1 KRYT OTEVŘEN!</b>" : ""}</li>
                </ul>
              </div>
            </div>

            <div class="os-tasklog-box">
              <div class="os-tasklog-title">Cluster &amp; NUT Task Log</div>
              ${logsHtml}
            </div>
          </section>
        </div>
      </div>
    `;
  }

  function renderAlmaCockpitWindow(cs, st, pw, ph) {
    const vms = proxmoxCtrl.state.vms;
    const tab = state.cockpitTab;
    const podLoad = getPodmanExtraLoad();

    const navItems = [
      ["overview", cs ? "📊 Přehled (Overview)" : "📊 Overview"],
      ["storage", cs ? "💾 Úložiště (NVMe & JBOD)" : "💾 Storage"],
      ["networking", cs ? "🌐 Síť (LACP & VLAN)" : "🌐 Networking"],
      ["vms", "🖥 Virtual machines (libvirt)"],
      ["podman", "🦭 Podman containers (Quadlet)"],
      ["terminal", "⌨️ Cockpit Terminal"],
    ]
      .map(
        ([id, label]) =>
          `<button type="button" class="os-nav-btn ${tab === id ? "active" : ""}" data-cockpit-tab="${id}">${label}</button>`
      )
      .join("");

    let paneHtml = "";
    if (tab === "overview") {
      paneHtml = `
        <div class="ck-grid-2">
          <div class="ck-card">
            <h4>AlmaLinux 9.5 (Teal Serval) • Supermicro AS-1115CS-TNR</h4>
            <p class="ck-kv"><span>CPU:</span> <b>AMD EPYC 9554P (64C/128T • ${ph.cpuTempC} °C)</b></p>
            <p class="ck-kv"><span>Memory:</span> <b>512 GiB 12-Ch DDR5-4800 ECC • SELinux: Enforcing</b></p>
            <p class="ck-kv"><span>Profile:</span> <b>tuned: throughput-performance • libvirtd + podman.socket</b></p>
            <p class="ck-kv"><span>Fans / Lid:</span> <b>${ph.fanRpm} RPM (${ph.noiseDba} dBA) • JL1: ${ph.chassisIntrusionAlarm ? "OPEN ALARM!" : "Sealed OK"}</b></p>
          </div>
          <div class="ck-card">
            <h4>${cs ? "2N Elektrika & 2U Online UPS (NUT upsd)" : "2N Power & 2U Online UPS (NUT upsd)"}</h4>
            <p class="ck-kv"><span>PDU-A (UPS):</span> <b>${Math.round(pw.pduA.acW)} W / ${pw.pduA.amps.toFixed(2)} A (PF ${pw.pduA.pf.toFixed(2)})</b></p>
            <p class="ck-kv"><span>PDU-B (Grid):</span> <b>${Math.round(pw.pduB.acW)} W / ${pw.pduB.amps.toFixed(2)} A (PF ${pw.pduB.pf.toFixed(2)})</b></p>
            <p class="ck-kv"><span>UPS 3000VA:</span> <b>${pw.ups.mode} • ${pw.ups.socPct}% (${pw.ups.runtimeMin} min)</b></p>
            <p class="ck-kv"><span>Podman Load:</span> <b>${podLoad.activePods}/3 pods (+${podLoad.watts} W DC, +${podLoad.iopsK}k IOPS)</b></p>
          </div>
        </div>
        <div class="os-rrd-grid" style="margin-top:10px;">
          <div class="os-rrd-card"><div class="os-rrd-head"><span>CPU + Podman</span><b>${Math.round(state.rrdHistory.cpu.at(-1) * 100)}%</b></div>${makeSparklineSvg(state.rrdHistory.cpu, "#38bdf8", "rgba(56,189,248,0.18)")}</div>
          <div class="os-rrd-card"><div class="os-rrd-head"><span>NVMe/JBOD Throughput</span><b>W ${st.nvme.maxWriteGBs} GB/s</b></div>${makeSparklineSvg(state.rrdHistory.io, "#34d399", "rgba(52,211,153,0.18)")}</div>
        </div>
      `;
    } else if (tab === "storage") {
      const bayBtns = storageEngine.state.nvmeBays
        .map(
          (b) =>
            `<button type="button" class="ck-drive-pill ${b.state}" data-ck-eject="nvme:${b.index}" title="Click to Hot-Swap Eject/Insert">${b.label} (${b.state.toUpperCase()})</button>`
        )
        .join("");
      paneHtml = `
        <div class="ck-card">
          <h4>10× WD Ultrastar DC SN861 (16 TB U.3 Gen5 PLP) — <code>${st.nvme.topologyName}</code> [${st.nvme.health}]</h4>
          <p class="ck-sub">${escapeHtml(cs ? st.nvme.faultDetailCs : st.nvme.faultDetailEn)} • ${escapeHtml(cs ? st.nvme.bottleneckCs : st.nvme.bottleneckEn)}</p>
          <div class="ck-drive-row">${bayBtns}</div>
        </div>
        <div class="ck-card" style="margin-top:10px;">
          <h4>U4–U5 2U JBOD CSE-826: 12× WD Ultrastar DC HC590 (26 TB HelioSeal) — <code>${st.jbod.topologyName}</code> [${st.jbod.health}]</h4>
          <p class="ck-sub">Usable: <b>${st.jbod.usableTb} TB</b> / Raw: <b>${st.jbod.rawTb} TB</b> • Read ${st.jbod.maxReadGBs} GB/s • Write IOPS ${st.jbod.writeIopsK}k (Hybrid SN861 Special VDEV: ${st.hybridSpecialVdev ? "ON" : "OFF"})</p>
        </div>
      `;
    } else if (tab === "networking") {
      paneHtml = `
        <div class="ck-card">
          <h4>NetworkManager • LACP Bond &amp; Linux/OVS VLAN Bridges</h4>
          <table class="ck-table">
            <thead><tr><th>Interface</th><th>Type / Hardware</th><th>State / Speed</th><th>IPv4 / Role</th></tr></thead>
            <tbody>
              <tr><td><code>bond0</code></td><td>802.3ad LACP (AIOM1 + AIOM2)</td><td>UP • ${st.fabricId === "2x100g" ? "200 Gbps" : "50 Gbps"}</td><td>Trunk Carrier</td></tr>
              <tr><td><code>br-vlan10</code></td><td>Bridge on bond0.10</td><td>UP • MTU 1500</td><td>10.10.10.11/24 (libvirt KVM &amp; Podman)</td></tr>
              <tr><td><code>br-ceph20</code></td><td>Bridge on bond0.20</td><td>UP • MTU 9000</td><td>10.10.20.11/24 (Replication / NVMe-oF)</td></tr>
              <tr><td><code>eno1-ipmi</code></td><td>AST2600 Dedicated RJ45</td><td>UP • 1 Gbps</td><td>10.10.99.11/24 (Out-of-Band Redfish/IPMI)</td></tr>
            </tbody>
          </table>
          <div style="margin-top:10px;display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
            <span>${cs ? "Rychlost Fabric Uplinku:" : "Fabric Uplink Tier:"}</span>
            <button type="button" class="ck-mini-btn ${st.fabricId === "2x25g" ? "active" : ""}" data-ck-fabric="2x25g">2× 25GbE SFP28</button>
            <button type="button" class="ck-mini-btn ${st.fabricId === "2x100g" ? "active" : ""}" data-ck-fabric="2x100g">2× 100GbE QSFP28</button>
          </div>
          ${
            networkCtrl
              ? `<pre class="os-novnc-screen" style="margin-top:10px;">${escapeHtml(
                  networkCtrl.formatCliOutput((proxmoxCtrl?.state.telemetry.netGbps || 12.0) + podLoad.netGbps, st.nvme.health)
                )}</pre>`
              : ""
          }
        </div>
      `;
    } else if (tab === "vms") {
      const rows = vms
        .map(
          (v) => `<tr>
            <td><b>${escapeHtml(v.name.replace(/^\d+\s+/, "alma-"))}</b></td>
            <td>${v.vcpu} vCPU / ${v.ramGb} GiB</td>
            <td><code>virtio-blk (nvme-gen5-pool)</code></td>
            <td><span class="os-pill ${v.running ? "ok" : "off"}">${v.running ? "running" : "shut off"}</span></td>
            <td><button type="button" class="ck-mini-btn" data-ck-vm="${v.id}">${v.running ? "Shutdown" : "Run"}</button></td>
          </tr>`
        )
        .join("");
      paneHtml = `
        <div class="ck-card">
          <h4>libvirt / QEMU-KVM Domains (<code>qemu:///system</code>)</h4>
          <table class="ck-table">
            <thead><tr><th>Domain</th><th>Compute</th><th>Disk Bus</th><th>State</th><th>Action</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      `;
    } else if (tab === "podman") {
      const podRows = state.pods
        .map(
          (p) => `<tr>
            <td><b>${escapeHtml(p.name)}</b><br><small>${escapeHtml(p.user)}</small></td>
            <td><code>${escapeHtml(p.containers)}</code></td>
            <td><code>${escapeHtml(p.ports)}</code></td>
            <td><span class="os-pill ${p.running ? "ok" : "off"}">${p.running ? "Running" : "Stopped"}</span></td>
            <td>
              <button type="button" class="ck-mini-btn" data-ck-pod="${p.id}">${p.running ? "Stop" : "Start"}</button>
              <button type="button" class="ck-mini-btn" data-ck-quadlet="${p.id}">Quadlet</button>
            </td>
          </tr>`
        )
        .join("");
      const quadletText = evaluateTerminalCommand("cat /etc/containers/systemd");
      paneHtml = `
        <div class="ck-card">
          <h4>Rootless Podman 5.x Pods &amp; <code>systemd</code> Quadlet Units</h4>
          <table class="ck-table">
            <thead><tr><th>Pod / Namespace</th><th>Images</th><th>Ports</th><th>Status</th><th>Control</th></tr></thead>
            <tbody>${podRows}</tbody>
          </table>
          <pre class="os-novnc-screen" style="margin-top:8px;max-height:130px;">${escapeHtml(quadletText)}</pre>
        </div>
      `;
    } else {
      const cmdOut = evaluateTerminalCommand(state.terminalCmd);
      const presets = [
        "net-topo",
        "zpool status -v",
        "virsh list --all",
        "podman pod ps",
        "nvme list",
        "ip -br a",
        "upsc ups@localhost",
        "ipmitool sdr",
      ]
        .map(
          (c) =>
            `<button type="button" class="ck-mini-btn ${state.terminalCmd === c ? "active" : ""}" data-ck-cmd="${escapeHtml(c)}"><code>${escapeHtml(c)}</code></button>`
        )
        .join("");
      paneHtml = `
        <div class="ck-card">
          <div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px;">${presets}</div>
          <form class="ck-term-form" data-ck-term-form="1">
            <span class="ck-prompt">root@alma-sm1115:~#</span>
            <input type="text" name="cmd" value="${escapeHtml(state.terminalCmd)}" aria-label="Cockpit Terminal Command" />
            <button type="submit" class="ck-mini-btn active">Run</button>
          </form>
          <pre class="os-novnc-screen ck-term-out">${escapeHtml(`root@alma-sm1115:~# ${state.terminalCmd}\n${cmdOut}`)}</pre>
        </div>
      `;
    }

    return `
      <div class="os-window-shell os-theme-alma">
        <div class="os-topbar">
          <div class="os-brand">
            <span class="os-badge alma">ALMALINUX 9.5 • COCKPIT :9090</span>
            <strong>alma-sm1115.dc.local (KVM + Podman + ZFS)</strong>
          </div>
          <div class="os-stack-switch" role="tablist">
            <button type="button" data-set-stack="proxmox">🟠 Proxmox VE 8.3</button>
            <button type="button" class="active" data-set-stack="almalinux">🔵 AlmaLinux 9/10 Cockpit</button>
          </div>
          <button type="button" class="os-close-btn" data-os-close="1" aria-label="Close">✕</button>
        </div>
        <div class="os-body-grid">
          <aside class="os-sidebar">${navItems}</aside>
          <section class="os-main-pane">${paneHtml}</section>
        </div>
      </div>
    `;
  }

  function render() {
    if (!containerEl) return;
    containerEl.classList.toggle("hidden", !state.open);
    if (!state.open) return;

    const cs = (getLang ? getLang() : "cs") === "cs";
    const st = lastStorageSnap || storageEngine.evaluateAll();
    const pw = lastPowerSnap || powerEngine.step(0.01, {});
    const ph = lastPhysicsSnap || physicsEngine.step(0.01, {});

    containerEl.innerHTML =
      state.stack === "almalinux"
        ? renderAlmaCockpitWindow(cs, st, pw, ph)
        : renderProxmoxWindow(cs, st, pw, ph);
  }

  function wireEvents() {
    if (!containerEl) return;
    containerEl.addEventListener("click", (e) => {
      const btn = e.target.closest("button");
      if (!btn) {
        if (e.target === containerEl) setOpen(false);
        return;
      }

      if (btn.dataset.osClose) {
        setOpen(false);
        return;
      }
      if (btn.dataset.setStack) {
        setStack(btn.dataset.setStack);
        return;
      }
      if (btn.dataset.pveVm) {
        state.pveSelectedId = btn.dataset.pveVm;
        render();
        return;
      }
      if (btn.dataset.pveAct && proxmoxCtrl) {
        const act = btn.dataset.pveAct;
        const vmId = state.pveSelectedId;
        if (act === "start") {
          proxmoxCtrl.toggleVm(vmId, true);
          logTask("pve1", `qm start ${vmId} — OK`);
        } else if (act === "stop") {
          proxmoxCtrl.toggleVm(vmId, false);
          logTask("pve1", `qm shutdown ${vmId} — graceful ACPI poweroff`);
        } else if (act === "reboot") {
          logTask("pve1", `qm reboot ${vmId} — guest reset complete`);
        } else if (act === "migrate") {
          proxmoxCtrl.triggerLiveMigration();
          logTask("pve1", `qm migrate 101 pve2 --online — memory pre-copy over 25GbE`);
        } else if (act === "ha") {
          proxmoxCtrl.triggerHA();
          logTask("pve-ha-crm", `HA Manager failover state toggled`);
        }
        if (onStackWorkloadChanged) onStackWorkloadChanged();
        render();
        return;
      }
      if (btn.dataset.cockpitTab) {
        state.cockpitTab = btn.dataset.cockpitTab;
        render();
        return;
      }
      if (btn.dataset.ckVm && proxmoxCtrl) {
        const vm = proxmoxCtrl.toggleVm(btn.dataset.ckVm);
        if (vm) logTask("alma-sm1115", `virsh ${vm.running ? "start" : "shutdown"} ${vm.id}`);
        if (onStackWorkloadChanged) onStackWorkloadChanged();
        render();
        return;
      }
      if (btn.dataset.ckPod) {
        const pod = state.pods.find((p) => p.id === btn.dataset.ckPod);
        if (pod) {
          pod.running = !pod.running;
          pod.health = pod.running ? "healthy" : "stopped";
          logTask("alma-sm1115", `systemctl --user ${pod.running ? "start" : "stop"} ${pod.name}.service`);
          if (onStackWorkloadChanged) onStackWorkloadChanged();
          render();
        }
        return;
      }
      if (btn.dataset.ckQuadlet) {
        state.selectedQuadletId = btn.dataset.ckQuadlet;
        render();
        return;
      }
      if (btn.dataset.ckCmd) {
        state.terminalCmd = btn.dataset.ckCmd;
        render();
        return;
      }
      if (btn.dataset.ckFabric) {
        storageEngine.setFabric(btn.dataset.ckFabric);
        if (onStackWorkloadChanged) onStackWorkloadChanged();
        render();
        return;
      }
      if (btn.dataset.ckEject) {
        const [pool, idxStr] = btn.dataset.ckEject.split(":");
        storageEngine.toggleDriveHotSwap(pool, Number(idxStr));
        if (onStackWorkloadChanged) onStackWorkloadChanged();
        render();
      }
    });

    containerEl.addEventListener("submit", (e) => {
      const form = e.target.closest("[data-ck-term-form]");
      if (!form) return;
      e.preventDefault();
      const input = form.querySelector('input[name="cmd"]');
      if (input && input.value.trim()) {
        state.terminalCmd = input.value.trim();
        render();
      }
    });
  }

  wireEvents();

  function setOpen(openVal, optionalStack = null) {
    if (optionalStack && (optionalStack === "proxmox" || optionalStack === "almalinux")) {
      state.stack = optionalStack;
    }
    state.open = Boolean(openVal);
    render();
    return state.open;
  }

  function setStack(stackName) {
    if (stackName === "proxmox" || stackName === "almalinux") {
      state.stack = stackName;
      if (onStackWorkloadChanged) onStackWorkloadChanged();
      render();
    }
    return state.stack;
  }

  function runTerminalCommand(cmd) {
    state.cockpitTab = "terminal";
    state.terminalCmd = String(cmd || "zpool status -v");
    if (state.open) render();
    return evaluateTerminalCommand(state.terminalCmd);
  }

  function togglePod(podId, forceState = null) {
    const pod = state.pods.find((p) => p.id === podId);
    if (!pod) return null;
    pod.running = forceState !== null ? Boolean(forceState) : !pod.running;
    pod.health = pod.running ? "healthy" : "stopped";
    if (onStackWorkloadChanged) onStackWorkloadChanged();
    if (state.open) render();
    return pod;
  }

  return {
    state,
    setOpen,
    isOpen: () => state.open,
    setStack,
    getStack: () => state.stack,
    setCockpitTab: (tab) => {
      state.cockpitTab = tab;
      if (state.open) render();
    },
    runTerminalCommand,
    togglePod,
    getPodmanExtraLoad,
    stopAllPodsForNut,
    recordTelemetrySample,
    logTask,
    render,
  };
}
