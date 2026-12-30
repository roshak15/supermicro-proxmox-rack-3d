// Procedural WebAudio API Synthesizer for Supermicro 1U FAN-0163L4 Counter-Rotating Fans
// and 2U Online UPS Relay / Battery Alarm
// STRICT DEFAULT: Muted (muted = true). Zero external audio files required.

export function createAudioFxController() {
  let muted = true;
  let ctx = null;
  let masterGain = null;
  let rotor1Osc = null;
  let rotor2Osc = null;
  let toneGain = null;
  let noiseSource = null;
  let noiseFilter = null;
  let noiseGain = null;
  let lastUpsMode = "ONLINE";

  function ensureAudioGraph() {
    if (ctx || typeof window === "undefined") return Boolean(ctx);
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return false;

    ctx = new AudioCtx();
    masterGain = ctx.createGain();
    masterGain.gain.value = 0.0;
    masterGain.connect(ctx.destination);

    // Dual counter-rotating 7-blade 40mm rotors (front & rear slightly detuned -> realistic 1U server whine)
    toneGain = ctx.createGain();
    toneGain.gain.value = 0.035;
    toneGain.connect(masterGain);

    rotor1Osc = ctx.createOscillator();
    rotor1Osc.type = "sawtooth";
    rotor1Osc.frequency.value = 630;

    rotor2Osc = ctx.createOscillator();
    rotor2Osc.type = "triangle";
    rotor2Osc.frequency.value = 592;

    const toneFilter = ctx.createBiquadFilter();
    toneFilter.type = "lowpass";
    toneFilter.frequency.value = 1800;

    rotor1Osc.connect(toneFilter);
    rotor2Osc.connect(toneFilter);
    toneFilter.connect(toneGain);
    rotor1Osc.start();
    rotor2Osc.start();

    // Turbulent chassis airflow white-noise buffer
    const bufSize = ctx.sampleRate * 2;
    const buffer = ctx.createBuffer(1, bufSize, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufSize; i++) {
      data[i] = Math.random() * 2 - 1;
    }

    noiseSource = ctx.createBufferSource();
    noiseSource.buffer = buffer;
    noiseSource.loop = true;

    noiseFilter = ctx.createBiquadFilter();
    noiseFilter.type = "bandpass";
    noiseFilter.frequency.value = 950;
    noiseFilter.Q.value = 0.85;

    noiseGain = ctx.createGain();
    noiseGain.gain.value = 0.06;

    noiseSource.connect(noiseFilter);
    noiseFilter.connect(noiseGain);
    noiseGain.connect(masterGain);
    noiseSource.start();

    return true;
  }

  function playUpsRelayAndBeep(isAlarm = false) {
    if (muted || !ctx) return;
    const now = ctx.currentTime;

    // Tactile relay click burst
    const clickOsc = ctx.createOscillator();
    const clickGain = ctx.createGain();
    clickOsc.type = "square";
    clickOsc.frequency.setValueAtTime(190, now);
    clickOsc.frequency.exponentialRampToValueAtTime(48, now + 0.035);
    clickGain.gain.setValueAtTime(0.16, now);
    clickGain.gain.exponentialRampToValueAtTime(0.0001, now + 0.04);
    clickOsc.connect(clickGain);
    clickGain.connect(ctx.destination);
    clickOsc.start(now);
    clickOsc.stop(now + 0.045);

    if (isAlarm) {
      const beepOsc = ctx.createOscillator();
      const beepGain = ctx.createGain();
      beepOsc.type = "sine";
      beepOsc.frequency.setValueAtTime(1480, now + 0.06);
      beepGain.gain.setValueAtTime(0.08, now + 0.06);
      beepGain.gain.exponentialRampToValueAtTime(0.0001, now + 0.28);
      beepOsc.connect(beepGain);
      beepGain.connect(ctx.destination);
      beepOsc.start(now + 0.06);
      beepOsc.stop(now + 0.30);
    }
  }

  function setMuted(nextMuted) {
    muted = Boolean(nextMuted);
    if (!muted) {
      if (ensureAudioGraph() && ctx.state === "suspended") {
        ctx.resume().catch(() => {});
      }
    }
    if (ctx && masterGain) {
      masterGain.gain.setTargetAtTime(muted ? 0.0 : 0.22, ctx.currentTime, 0.06);
    }
    return muted;
  }

  function toggleMute() {
    return setMuted(!muted);
  }

  function update({ fanRpm = 0, coverRemoved = false, upsMode = "ONLINE" } = {}) {
    if (upsMode !== lastUpsMode) {
      const enteredBattery = upsMode === "ON_BATTERY" || upsMode === "LOW_BATTERY_FSD";
      playUpsRelayAndBeep(enteredBattery);
      lastUpsMode = upsMode;
    }

    if (muted || !ctx || !masterGain) return;
    const now = ctx.currentTime;

    if (fanRpm <= 50) {
      masterGain.gain.setTargetAtTime(0.0, now, 0.08);
      return;
    }

    const rpmNorm = Math.max(0, Math.min(1, fanRpm / 23500));
    // 7-blade pass frequency f_BPF = (RPM / 60) * 7 (scaled gently into pleasant audible range 280..1550 Hz)
    const bpfHz = Math.max(180, Math.min(1650, (fanRpm / 60) * 7 * 0.58));
    rotor1Osc.frequency.setTargetAtTime(bpfHz, now, 0.08);
    rotor2Osc.frequency.setTargetAtTime(bpfHz * 0.935, now, 0.08);

    // Open chassis cover exposes raw high-frequency blade whine & open-air turbulence!
    const openBoost = coverRemoved ? 1.45 : 1.0;
    toneGain.gain.setTargetAtTime((0.012 + Math.pow(rpmNorm, 1.7) * 0.065) * openBoost, now, 0.08);
    noiseGain.gain.setTargetAtTime((0.025 + Math.pow(rpmNorm, 1.35) * 0.09) * openBoost, now, 0.08);
    noiseFilter.frequency.setTargetAtTime(
      (680 + rpmNorm * 1650) * (coverRemoved ? 1.55 : 1.0),
      now,
      0.08
    );
    masterGain.gain.setTargetAtTime(0.22, now, 0.08);
  }

  return {
    isMuted: () => muted,
    setMuted,
    toggleMute,
    playUpsRelayAndBeep,
    update,
  };
}
