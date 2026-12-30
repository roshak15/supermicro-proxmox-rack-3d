// Enterprise Storage Array & Hot-Swap Fault Engine
// Models:
// 1. Internal All-Flash NVMe Pool: 10x 16 TB WD Ultrastar DC SN861 (2.5" U.3 PCIe Gen5 x4, PLP, Bays 0-9)
// 2. External 2U 12-Bay JBOD Pool (U4-U5 CSE-826): 12x 26 TB WD Ultrastar DC HC590 (3.5" HelioSeal 7200 RPM SAS4, Slots 0-11)
// 3. Boot Pool (rpool): 2x 960 GB M.2 NVMe ZFS Mirror (M.2-C1, M.2-C2)
// Pure ES module (browser & Node.js unit-test compatible)

export const DRIVE_SPECS = {
  wd_sn861: {
    model: "WD Ultrastar DC SN861",
    partNumber: "WUS5EA1A1ESP7E3",
    formFactor: "2.5\" U.3 (SFF-8201 / SFF-TA-1001, 69.85 × 100.45 × 15.00 mm)",
    interface: "PCIe Gen5 ×4 NVMe 2.0 (MCIO ×8 backplane)",
    capacityTb: 16.0,
    seqReadGBs: 13.7,
    seqWriteGBs: 7.2,
    randReadIopsK: 3300,
    randWriteIopsK: 450,
    idleWatts: 8.5,
    activeWatts: 20.5,
    hasPlp: true,
    plpHoldUpMs: 18.0,
  },
  wd_hc590: {
    model: "WD Ultrastar DC HC590",
    partNumber: "WUH722626AL5204",
    formFactor: "3.5\" LFF HelioSeal (SFF-8301, 101.6 × 147.0 × 26.1 mm)",
    interface: "SAS 12Gb/s / Dual-Port via SAS4 SFF-8644 Expander (7 200 RPM)",
    capacityTb: 26.0,
    seqReadGBs: 0.285,
    seqWriteGBs: 0.272,
    randReadIopsK: 0.22,
    randWriteIopsK: 0.21,
    idleWatts: 5.6,
    activeWatts: 9.4,
    hasHelioSeal: true,
    platters: 11,
    rpm: 7200,
  },
};

export const TOPOLOGIES = {
  zfs_raid10: {
    id: "zfs_raid10",
    name: "ZFS Striped Mirrors (RAID 10)",
    engine: "zfs",
    distributed: false,
    writeAmp: 2.0,
  },
  zfs_raidz1: {
    id: "zfs_raidz1",
    name: "ZFS RAIDZ1 (1× Parity)",
    engine: "zfs",
    distributed: false,
    writeAmp: 1.25,
  },
  zfs_raidz2: {
    id: "zfs_raidz2",
    name: "ZFS RAIDZ2 (2× Parity)",
    engine: "zfs",
    distributed: false,
    writeAmp: 1.45,
  },
  zfs_raidz3: {
    id: "zfs_raidz3",
    name: "ZFS RAIDZ3 (3× Parity)",
    engine: "zfs",
    distributed: false,
    writeAmp: 1.68,
  },
  ceph_3x: {
    id: "ceph_3x",
    name: "Ceph BlueStore 3× Replicated (3 Nodes)",
    engine: "ceph",
    distributed: true,
    writeAmp: 3.0,
  },
  ceph_ec42: {
    id: "ceph_ec42",
    name: "Ceph BlueStore Erasure Coding 4+2",
    engine: "ceph",
    distributed: true,
    writeAmp: 1.5,
  },
};

export const FABRIC_PROFILES = {
  "2x25g": {
    id: "2x25g",
    label: "2× 25GbE SFP28 AIOM (LACP 50G)",
    wireGbps: 50.0,
    effectiveGBs: 5.6, // TCP/RDMA payload ceiling
  },
  "2x100g": {
    id: "2x100g",
    label: "2× 100GbE QSFP28 Gen5 Riser (LACP 200G)",
    wireGbps: 200.0,
    effectiveGBs: 22.4,
  },
};

const PCIE5_MCIO_CAP_GBS = 62.0; // 5x MCIO x8 = 40x PCIe 5.0 lanes internal ceiling
const SAS4_MULTIPATH_CAP_GBS = 9.2; // 2x Mini-SAS HD x4 24G SAS4 expander ceiling

/**
 * Evaluate pool health, usable capacity, IOPS, throughput, and bottleneck for a given bay array & topology.
 */
export function evaluatePoolArray({
  bays,
  driveSpec,
  topologyId,
  fabricId = "2x25g",
  busCapGBs = PCIE5_MCIO_CAP_GBS,
  clusterHealthyPeers = 2, // pve2 & pve3 healthy count (0..2)
  hybridNvmeSpecialVdev = false,
}) {
  const topo = TOPOLOGIES[topologyId] || TOPOLOGIES.zfs_raidz2;
  const fabric = FABRIC_PROFILES[fabricId] || FABRIC_PROFILES["2x25g"];
  const nTotal = bays.length;
  const faultedIndices = [];
  const rebuildingIndices = [];

  bays.forEach((b, idx) => {
    if (b.state === "removed" || b.state === "faulted") faultedIndices.push(idx);
    else if (b.state === "resilvering") rebuildingIndices.push(idx);
  });

  const nMissing = faultedIndices.length;
  const nRebuilding = rebuildingIndices.length;
  const nOnline = nTotal - nMissing - nRebuilding;
  const anyUnhealthy = nMissing + nRebuilding;

  let health = "ONLINE";
  let maxFaultTolerance = 2;
  let remainingFaultTolerance = 2;
  let usableFactor = 0.8;
  let faultDetailCs = "Všechny disky ONLINE, kontrolní součty čisté (0 chyb).";
  let faultDetailEn = "All drives ONLINE, zero checksum errors.";

  if (topologyId === "zfs_raid10") {
    // Pairwise mirrors: [0,1], [2,3], [4,5], ...
    const numPairs = Math.floor(nTotal / 2);
    usableFactor = 0.5 * 0.96; // ZFS slop space
    maxFaultTolerance = numPairs; // up to 1 per mirror vdev
    let deadVdevs = 0;
    let degradedVdevs = 0;
    for (let p = 0; p < numPairs; p++) {
      const d0 = bays[p * 2];
      const d1 = bays[p * 2 + 1];
      const bad0 = d0.state !== "online";
      const bad1 = d1.state !== "online";
      if (bad0 && bad1 && d0.state !== "resilvering" && d1.state !== "resilvering") {
        deadVdevs++;
      } else if (bad0 && bad1) {
        // One removed + partner still resilvering = dead mirror!
        deadVdevs++;
      } else if (bad0 || bad1) {
        degradedVdevs++;
      }
    }
    if (deadVdevs > 0) {
      health = "FAULTED";
      remainingFaultTolerance = 0;
      faultDetailCs = `KRITICKÉ SELHÁNÍ: Oba disky v téže mirror dvojici vypadly (${deadVdevs}× mirror vdev mrtvý) — I/O zastaveno, ztráta dat!`;
      faultDetailEn = `CRITICAL FAULT: Both drives in the same mirror pair failed (${deadVdevs}× mirror vdev lost) — pool I/O suspended!`;
    } else if (nRebuilding > 0 && nMissing === 0) {
      health = "RESILVERING";
      remainingFaultTolerance = 1;
      faultDetailCs = `ZFS Resilver probíhá na ${nRebuilding} disku (${degradedVdevs}× mirror vdev obnovuje zrcadlo).`;
      faultDetailEn = `ZFS Resilver active on ${nRebuilding} drive(s) (${degradedVdevs}× mirror vdev syncing).`;
    } else if (degradedVdevs > 0) {
      health = "DEGRADED";
      remainingFaultTolerance = 1; // losing the partner of a degraded pair kills pool!
      faultDetailCs = `DEGRADED: ${degradedVdevs}× mirror vdev běží bez redundance! Výpadek partnerského disku zničí pool.`;
      faultDetailEn = `DEGRADED: ${degradedVdevs}× mirror vdev running single-legged! Losing its partner faults the pool.`;
    }
  } else if (topologyId === "zfs_raidz1" || topologyId === "zfs_raidz2" || topologyId === "zfs_raidz3") {
    const parity = topologyId === "zfs_raidz1" ? 1 : topologyId === "zfs_raidz2" ? 2 : 3;
    maxFaultTolerance = parity;
    usableFactor = ((nTotal - parity) / nTotal) * 0.96;
    const effectiveMissing = nMissing + nRebuilding;
    remainingFaultTolerance = Math.max(0, parity - effectiveMissing);

    if (nMissing > parity || effectiveMissing > parity) {
      health = "FAULTED";
      remainingFaultTolerance = 0;
      faultDetailCs = `FAULTED: Vypadlo ${effectiveMissing} disků, ale ${topo.name} přežije max. ${parity}! Ztráta kvóra vdev.`;
      faultDetailEn = `FAULTED: ${effectiveMissing} drives unavailable, exceeding ${topo.name} parity (${parity})!`;
    } else if (nRebuilding > 0 && nMissing === 0) {
      health = "RESILVERING";
      faultDetailCs = `RESILVERING: Rekonstrukce parity na ${nRebuilding} novém disku (zbývající rezerva: ${remainingFaultTolerance} disk).`;
      faultDetailEn = `RESILVERING: Reconstructing parity onto ${nRebuilding} replacement drive(s) (margin: ${remainingFaultTolerance}).`;
    } else if (effectiveMissing > 0) {
      health = "DEGRADED";
      faultDetailCs = `DEGRADED: Chybí ${nMissing} disk(ů) — čtení počítáno přes XOR/Reed-Solomon paritu (rezerva: ${remainingFaultTolerance} disk).`;
      faultDetailEn = `DEGRADED: ${nMissing} drive(s) removed — reconstructing reads via parity (margin: ${remainingFaultTolerance}).`;
    }
  } else if (topologyId === "ceph_3x") {
    // 3-node cluster (pve1 + pve2 + pve3 = 3x capacity raw, size=3, min_size=2, 85% nearfull cap)
    maxFaultTolerance = nTotal; // can lose entire pve1 host as long as pve2 + pve3 are healthy!
    usableFactor = (3.0 / 3.0) * 0.85; // relative to 1-node raw = 3 nodes raw / 3 replicas * 0.85
    const activeHosts = (nOnline > 0 ? 1 : 0) + clusterHealthyPeers;
    remainingFaultTolerance = Math.max(0, activeHosts - 2);
    if (activeHosts < 2) {
      health = "FAULTED";
      faultDetailCs = "HEALTH_ERR: Ceph min_size=2 porušeno (méně než 2 aktivní uzly) — PG zablokovány proti zápisu!";
      faultDetailEn = "HEALTH_ERR: Ceph min_size=2 violated (<2 active hosts) — PGs blocked to prevent split-brain!";
    } else if (nRebuilding > 0 && nMissing === 0) {
      health = "RESILVERING";
      faultDetailCs = `HEALTH_WARN: Ceph Backfill/Recovery obnovuje PG na ${nRebuilding} OSD přes ${fabric.label}.`;
      faultDetailEn = `HEALTH_WARN: Ceph Backfill/Recovery rebalancing PGs onto ${nRebuilding} OSD(s) over ${fabric.label}.`;
    } else if (anyUnhealthy > 0 || clusterHealthyPeers < 2) {
      health = "DEGRADED";
      faultDetailCs = `HEALTH_WARN: ${anyUnhealthy}× OSD mimo provoz — 2 kopie dat stále drží pve2 + pve3 (size=3 → 2).`;
      faultDetailEn = `HEALTH_WARN: ${anyUnhealthy}× OSD down — 2 replicas safely served by pve2 + pve3 (size=3 → 2).`;
    }
  } else if (topologyId === "ceph_ec42") {
    maxFaultTolerance = 2;
    usableFactor = (3.0 * (4.0 / 6.0)) * 0.85; // 3-node cluster raw * 4/6 EC * 85% safe cap
    const totalBadDomains = (nMissing > 0 ? Math.min(2, nMissing) : 0) + (2 - clusterHealthyPeers);
    remainingFaultTolerance = Math.max(0, 2 - totalBadDomains);
    if (totalBadDomains > 2) {
      health = "FAULTED";
      faultDetailCs = "HEALTH_ERR: Ceph EC 4+2 překročil limit m=2 selhání — některé PG nedostupné!";
      faultDetailEn = "HEALTH_ERR: Ceph EC 4+2 exceeded m=2 fault budget — PGs incomplete!";
    } else if (nRebuilding > 0 && nMissing === 0) {
      health = "RESILVERING";
      faultDetailCs = `HEALTH_WARN: Ceph EC 4+2 rekonstruuje kódované chunky přes ${fabric.label}.`;
      faultDetailEn = `HEALTH_WARN: Ceph EC 4+2 reconstructing erasure chunks over ${fabric.label}.`;
    } else if (anyUnhealthy > 0 || clusterHealthyPeers < 2) {
      health = "DEGRADED";
      faultDetailCs = `HEALTH_WARN: EC 4+2 běží v degradovaném režimu (zbývá ${remainingFaultTolerance} paritní doména).`;
      faultDetailEn = `HEALTH_WARN: EC 4+2 running degraded (${remainingFaultTolerance} parity chunk margin left).`;
    }
  }

  const singleNodeRawTb = nTotal * driveSpec.capacityTb;
  const clusterMultiplier = topo.distributed ? 3.0 : 1.0;
  const rawTb = Math.round(singleNodeRawTb * clusterMultiplier * 10) / 10;
  const usableTb = Math.round(singleNodeRawTb * usableFactor * 10) / 10;
  const parityOverheadPct = Math.round((1 - usableTb / rawTb) * 1000) / 10;

  // Compute raw aggregate media performance vs bus & network bottleneck
  const onlineDrives = Math.max(0, nOnline);
  const degradedPenalty = health === "FAULTED" ? 0 : health === "DEGRADED" ? 0.74 : health === "RESILVERING" ? 0.62 : 1.0;

  const mediaReadGBs = Math.min(busCapGBs, onlineDrives * driveSpec.seqReadGBs) * degradedPenalty;
  const mediaWriteGBs = Math.min(busCapGBs, (onlineDrives * driveSpec.seqWriteGBs) / topo.writeAmp) * degradedPenalty;

  let maxReadGBs = mediaReadGBs;
  let maxWriteGBs = mediaWriteGBs;
  let bottleneckCode = "MEDIA_PCIE";
  let bottleneckCs = busCapGBs < 15 ? "SAS4 24G Multipath / Otáčky HDD" : "Lokální 40-lane PCIe 5.0 MCIO / NAND";
  let bottleneckEn = busCapGBs < 15 ? "SAS4 24G Multipath / HDD Mechanics" : "Local 40-lane PCIe 5.0 MCIO / NAND";
  let networkStrandedPct = 0;

  if (topo.distributed) {
    // Distributed Ceph replication sends writes across ToR network fabric (writeAmp network multiplier)
    const netReadCap = fabric.effectiveGBs;
    const netWriteCap = fabric.effectiveGBs / (topo.writeAmp * 0.68); // primary -> replica replication overhead
    if (netWriteCap < mediaWriteGBs || netReadCap < mediaReadGBs) {
      networkStrandedPct = mediaWriteGBs > 0 ? Math.max(0, Math.round((1 - netWriteCap / mediaWriteGBs) * 100)) : 0;
      maxReadGBs = Math.min(mediaReadGBs, netReadCap);
      maxWriteGBs = Math.min(mediaWriteGBs, netWriteCap);
      bottleneckCode = fabric.id === "2x25g" ? "NET_25G_BOTTLENECK" : "NET_100G_CAP";
      bottleneckCs =
        fabric.id === "2x25g"
          ? `ÚZKÉ HRDLO SÍTĚ 25GbE (${maxWriteGBs.toFixed(1)} GB/s limit vs. ${mediaWriteGBs.toFixed(1)} GB/s NVMe — ${networkStrandedPct} % výkonu brzděno!)`
          : `Síť 2× 100GbE RDMA (${maxWriteGBs.toFixed(1)} GB/s — 4× rychlejší Ceph replikace & backfill)`;
      bottleneckEn =
        fabric.id === "2x25g"
          ? `25GbE NETWORK BOTTLENECK (${maxWriteGBs.toFixed(1)} GB/s cap vs. ${mediaWriteGBs.toFixed(1)} GB/s NVMe — ${networkStrandedPct}% stranded!)`
          : `2× 100GbE RDMA Fabric (${maxWriteGBs.toFixed(1)} GB/s — 4× faster Ceph replication & backfill)`;
    }
  }

  let readIopsK = onlineDrives * driveSpec.randReadIopsK * degradedPenalty;
  let writeIopsK = (onlineDrives * driveSpec.randWriteIopsK) / topo.writeAmp * degradedPenalty;
  if (topo.id === "zfs_raidz1" || topo.id === "zfs_raidz2" || topo.id === "zfs_raidz3") {
    // Single RAIDZ vdev random write IOPS trends toward ~2.2x single-device IOPS (classic ZFS RAIDZ IOPS rule)
    writeIopsK = Math.min(writeIopsK, driveSpec.randWriteIopsK * 2.4 * degradedPenalty);
  }
  if (hybridNvmeSpecialVdev && driveSpec.hasHelioSeal) {
    // Hybrid ZFS Special VDEV (metadata) + WD SN861 PLP SLOG boosts small sync write & metadata IOPS dramatically
    readIopsK = Math.round((readIopsK + 85.0) * 10) / 10;
    writeIopsK = Math.round((writeIopsK * 14.0 + 42.0) * 10) / 10;
  }

  if (topo.distributed) {
    const netIopsCapK = fabric.id === "2x25g" ? 280 : 960;
    readIopsK = Math.min(readIopsK, netIopsCapK * 1.4);
    writeIopsK = Math.min(writeIopsK, netIopsCapK / 1.8);
  }

  if (health === "FAULTED") {
    maxReadGBs = 0;
    maxWriteGBs = 0;
    readIopsK = 0;
    writeIopsK = 0;
  }

  // Estimate rebuild/resilver time for 60% filled drive at available sequential bandwidth
  const rebuildSpeedGBs = Math.max(0.18, maxWriteGBs * 0.45);
  const dataToRebuildGB = driveSpec.capacityTb * 1000 * 0.55;
  const estRebuildMinutes = Math.round((dataToRebuildGB / rebuildSpeedGBs / 60) * 10) / 10;

  return {
    topologyId: topo.id,
    topologyName: topo.name,
    engine: topo.engine,
    distributed: topo.distributed,
    fabricId: fabric.id,
    fabricLabel: fabric.label,
    health,
    nTotal,
    nOnline,
    nMissing,
    nRebuilding,
    faultedIndices,
    rebuildingIndices,
    maxFaultTolerance,
    remainingFaultTolerance,
    rawTb,
    usableTb,
    parityOverheadPct,
    writeAmp: topo.writeAmp,
    maxReadGBs: Math.round(maxReadGBs * 100) / 100,
    maxWriteGBs: Math.round(maxWriteGBs * 100) / 100,
    readIopsK: Math.round(readIopsK * 10) / 10,
    writeIopsK: Math.round(writeIopsK * 10) / 10,
    bottleneckCode,
    bottleneckCs,
    bottleneckEn,
    networkStrandedPct,
    estRebuildMinutes,
    faultDetailCs,
    faultDetailEn,
  };
}

export function createStorageEngine() {
  const nvmeBays = Array.from({ length: 10 }, (_, i) => ({
    index: i,
    label: `Bay ${i}`,
    device: `/dev/nvme${i}n1`,
    model: DRIVE_SPECS.wd_sn861.model,
    capacityTb: DRIVE_SPECS.wd_sn861.capacityTb,
    state: "online", // online | removed | faulted | resilvering
    resilverProgress: 1.0,
    tempC: 38 + (i % 3),
  }));

  const jbodSlots = Array.from({ length: 12 }, (_, i) => ({
    index: i,
    label: `Slot ${i}`,
    device: `/dev/sd${String.fromCharCode(97 + i)}`,
    model: DRIVE_SPECS.wd_hc590.model,
    capacityTb: DRIVE_SPECS.wd_hc590.capacityTb,
    state: "online",
    resilverProgress: 1.0,
    tempC: 34 + (i % 2),
  }));

  const state = {
    nvmeTopology: "zfs_raidz2",
    jbodTopology: "zfs_raidz2",
    fabricId: "2x25g",
    hybridSpecialVdev: true, // Uses WD SN861 PLP partition as ZFS Special VDEV + SLOG for 2U HC590 JBOD
    resilverDurationSec: 8.0, // Visual interactive resilver duration
    clusterHealthyPeers: 2,
    nvmeBays,
    jbodSlots,
  };

  function getPoolList(poolKey) {
    return poolKey === "jbod" ? state.jbodSlots : state.nvmeBays;
  }

  function ejectDrive(poolKey, index) {
    const list = getPoolList(poolKey);
    const bay = list[index];
    if (!bay) return null;
    bay.state = "removed";
    bay.resilverProgress = 0;
    return evaluateAll();
  }

  function insertDrive(poolKey, index) {
    const list = getPoolList(poolKey);
    const bay = list[index];
    if (!bay) return null;
    if (bay.state === "online") return evaluateAll();

    // Check if pool was already catastrophically FAULTED even with this bay missing
    // Re-inserting starts resilvering if remaining healthy drives satisfy parity, or recovers online if fresh
    bay.state = "resilvering";
    bay.resilverProgress = 0.02;
    const check = evaluateAll();
    const poolEval = poolKey === "jbod" ? check.jbod : check.nvme;
    if (poolEval.health === "FAULTED") {
      // If still faulted (e.g. 3 drives were out in RAIDZ2 and user reinserted 1 -> still 2 missing + 1 new = 3 bad),
      // keep it inserted; once enough drives are reinserted / pool imported, bring online
    }
    return check;
  }

  function toggleDriveHotSwap(poolKey, index) {
    const list = getPoolList(poolKey);
    const bay = list[index];
    if (!bay) return null;
    if (bay.state === "removed" || bay.state === "faulted") {
      return insertDrive(poolKey, index);
    }
    return ejectDrive(poolKey, index);
  }

  function repairAllDrives() {
    state.nvmeBays.forEach((b) => {
      b.state = "online";
      b.resilverProgress = 1.0;
    });
    state.jbodSlots.forEach((b) => {
      b.state = "online";
      b.resilverProgress = 1.0;
    });
    return evaluateAll();
  }

  function step(dtSec, ioActivity01 = 0.25, ambientTempC = 22) {
    let anyResilvering = false;
    const advance = (list, baseTemp, activeRise) => {
      list.forEach((b, idx) => {
        if (b.state === "resilvering") {
          anyResilvering = true;
          b.resilverProgress = Math.min(1.0, b.resilverProgress + dtSec / state.resilverDurationSec);
          b.tempC = Math.round(ambientTempC + baseTemp + activeRise * 1.25);
          if (b.resilverProgress >= 1.0) {
            b.state = "online";
          }
        } else if (b.state === "online") {
          b.tempC = Math.round(ambientTempC + baseTemp + ioActivity01 * activeRise + (idx % 3) * 0.8);
        } else {
          b.tempC = Math.round(ambientTempC + 2);
        }
      });
    };

    advance(state.nvmeBays, 15, 13);
    advance(state.jbodSlots, 11, 7);

    const summary = evaluateAll(ioActivity01);
    summary.anyResilvering = anyResilvering;
    return summary;
  }

  function evaluateAll(ioActivity01 = 0.25) {
    const nvme = evaluatePoolArray({
      bays: state.nvmeBays,
      driveSpec: DRIVE_SPECS.wd_sn861,
      topologyId: state.nvmeTopology,
      fabricId: state.fabricId,
      busCapGBs: PCIE5_MCIO_CAP_GBS,
      clusterHealthyPeers: state.clusterHealthyPeers,
      hybridNvmeSpecialVdev: false,
    });

    const jbod = evaluatePoolArray({
      bays: state.jbodSlots,
      driveSpec: DRIVE_SPECS.wd_hc590,
      topologyId: state.jbodTopology,
      fabricId: state.fabricId,
      busCapGBs: SAS4_MULTIPATH_CAP_GBS,
      clusterHealthyPeers: state.clusterHealthyPeers,
      hybridNvmeSpecialVdev: state.hybridSpecialVdev && nvme.health !== "FAULTED",
    });

    // Compute exact DC power draw of internal 10x WD SN861 + external 12x WD HC590 + JBOD chassis/fans/expander
    const nvmeDcW = state.nvmeBays.reduce((sum, b) => {
      if (b.state === "removed") return sum;
      const load = b.state === "resilvering" ? 0.95 : ioActivity01;
      return sum + DRIVE_SPECS.wd_sn861.idleWatts + load * (DRIVE_SPECS.wd_sn861.activeWatts - DRIVE_SPECS.wd_sn861.idleWatts);
    }, 0);

    const jbodDrivesDcW = state.jbodSlots.reduce((sum, b) => {
      if (b.state === "removed") return sum;
      const load = b.state === "resilvering" ? 0.95 : ioActivity01;
      return sum + DRIVE_SPECS.wd_hc590.idleWatts + load * (DRIVE_SPECS.wd_hc590.activeWatts - DRIVE_SPECS.wd_hc590.idleWatts);
    }, 0);
    // CSE-826 SAS4 expander backplane (22W) + 3x 80mm PWM mid-fans (18-34W)
    const jbodTotalDcW = jbodDrivesDcW + 22.0 + 18.0 + ioActivity01 * 14.0;

    return {
      nvme,
      jbod,
      nvmeDcW: Math.round(nvmeDcW * 10) / 10,
      jbodTotalDcW: Math.round(jbodTotalDcW * 10) / 10,
      fabricId: state.fabricId,
      hybridSpecialVdev: state.hybridSpecialVdev,
    };
  }

  function formatCliStatus(poolKey = "nvme") {
    const snap = evaluateAll();
    const p = poolKey === "jbod" ? snap.jbod : snap.nvme;
    const bays = poolKey === "jbod" ? state.jbodSlots : state.nvmeBays;
    const poolName = poolKey === "jbod" ? "jbod-hc590-tank" : "nvme-gen5-pool";

    if (p.engine === "ceph") {
      const healthTag = p.health === "ONLINE" ? "HEALTH_OK" : p.health === "FAULTED" ? "HEALTH_ERR" : "HEALTH_WARN";
      return [
        `  cluster:`,
        `    health: ${healthTag}`,
        `    note:   ${p.faultDetailEn}`,
        `  services:`,
        `    mon: 3 daemons (quorum pve1,pve2,pve3)`,
        `    osd: ${p.nTotal * 3} osds: ${p.nOnline + p.nTotal * state.clusterHealthyPeers} up, ${p.nOnline + p.nTotal * state.clusterHealthyPeers} in`,
        `  data:`,
        `    usage:  ${p.usableTb} TB usable / ${p.rawTb} TB raw (${p.topologyName})`,
        `    io:     R ${p.maxReadGBs} GB/s | W ${p.maxWriteGBs} GB/s (${p.readIopsK}k / ${p.writeIopsK}k IOPS)`,
        `    fabric: ${p.bottleneckEn}`,
      ].join("\n");
    }

    const lines = [
      `  pool: ${poolName}`,
      ` state: ${p.health === "RESILVERING" ? "DEGRADED (RESILVERING)" : p.health}`,
      `status: ${p.faultDetailEn}`,
      `config:`,
      `        NAME                        STATE     READ WRITE CKSUM`,
      `        ${poolName.padEnd(27)} ${(p.health === "RESILVERING" ? "DEGRADED" : p.health).padEnd(9)}    0     0     0`,
    ];
    bays.forEach((b) => {
      const st =
        b.state === "online"
          ? "ONLINE"
          : b.state === "resilvering"
          ? `ONLINE  (resilvering ${Math.round(b.resilverProgress * 100)}%)`
          : "REMOVED";
      lines.push(`          ${b.device.padEnd(25)} ${st}`);
    });
    if (poolKey === "jbod" && state.hybridSpecialVdev) {
      lines.push(`        special (metadata) + logs (ZIL/SLOG):`);
      lines.push(`          nvme0n1p2-sn861-plp       ONLINE  (WD SN861 Gen5 PLP)`);
    }
    return lines.join("\n");
  }

  return {
    state,
    ejectDrive,
    insertDrive,
    toggleDriveHotSwap,
    repairAllDrives,
    setNvmeTopology: (id) => {
      if (TOPOLOGIES[id]) state.nvmeTopology = id;
      return evaluateAll();
    },
    setJbodTopology: (id) => {
      if (TOPOLOGIES[id]) state.jbodTopology = id;
      return evaluateAll();
    },
    setFabric: (id) => {
      if (FABRIC_PROFILES[id]) state.fabricId = id;
      return evaluateAll();
    },
    setHybridSpecialVdev: (on) => {
      state.hybridSpecialVdev = Boolean(on);
      return evaluateAll();
    },
    setClusterHealthyPeers: (count) => {
      state.clusterHealthyPeers = Math.max(0, Math.min(2, count));
      return evaluateAll();
    },
    step,
    evaluateAll,
    formatCliStatus,
  };
}
