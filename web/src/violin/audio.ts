import type { AudioControl, TonePreset } from "../types";

interface Voice {
  oscillators: OscillatorNode[];
  partialGains: GainNode[];
  output: GainNode;
  vibrato: OscillatorNode;
  vibratoDepth: GainNode;
  pan: StereoPannerNode | null;
}

const SILENT_CONTROL: AudioControl = {
  frequency: 440,
  secondaryFrequency: 0,
  active: false,
  bowSpeed: 0,
  pressureProxy: 0.45,
  vibratoCents: 0,
  vibratoRate: 5,
  volume: 0.68,
  reverb: 0.2,
};

/**
 * A small browser-native bowed-string synth. Sixteen quiet partials per voice,
 * a smoothed bow envelope, gesture-controlled vibrato and a restrained stereo
 * delay reproduce the desktop model's core sound without samples or a server.
 */
export class BowedStringAudio {
  private context: AudioContext | null = null;
  private voices: Voice[] = [];
  private dryBus: GainNode | null = null;
  private master: GainNode | null = null;
  private delay: DelayNode | null = null;
  private feedback: GainNode | null = null;
  private reverbFilter: BiquadFilterNode | null = null;
  private reverbMix: GainNode | null = null;
  private noiseGain: GainNode | null = null;
  private noiseFilter: BiquadFilterNode | null = null;
  private noiseSource: AudioBufferSourceNode | null = null;
  private secondaryMix = 0;
  private controlRevision = 0;
  private currentControl: AudioControl = { ...SILENT_CONTROL };
  private tonePreset: TonePreset = "concert";
  private disposed = false;

  get available(): boolean {
    return Boolean(this.context);
  }

  get state(): AudioContextState | "unsupported" {
    return this.context?.state ?? (typeof window !== "undefined" && (window.AudioContext || "webkitAudioContext" in window) ? "suspended" : "unsupported");
  }

  setTonePreset(tone: TonePreset): void {
    this.tonePreset = tone;
  }

  async unlock(): Promise<void> {
    if (this.disposed) this.disposed = false;
    if (!this.context) {
      const Context = window.AudioContext ?? (window as typeof window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Context) throw new Error("Web Audio is not supported in this browser.");
      this.context = new Context({ latencyHint: "interactive" });
      this.buildGraph();
    }
    if (this.context.state !== "running") await this.context.resume();
  }

  private buildVoice(panValue: number): Voice {
    const context = this.context!;
    const output = context.createGain();
    const pan = typeof context.createStereoPanner === "function" ? context.createStereoPanner() : null;
    const destination = pan ?? this.dryBus!;
    if (pan) {
      pan.pan.value = panValue;
      pan.connect(this.dryBus!);
    }
    output.connect(destination);
    const oscillators: OscillatorNode[] = [];
    const partialGains: GainNode[] = [];
    const vibrato = context.createOscillator();
    const vibratoDepth = context.createGain();
    vibrato.type = "sine";
    vibrato.frequency.value = 5;
    vibratoDepth.gain.value = 0;
    vibrato.connect(vibratoDepth);
    for (let harmonic = 1; harmonic <= 16; harmonic += 1) {
      const oscillator = context.createOscillator();
      const partial = context.createGain();
      oscillator.type = "sine";
      oscillator.frequency.value = 440 * harmonic;
      partial.gain.value = 0;
      oscillator.connect(partial);
      partial.connect(output);
      vibratoDepth.connect(oscillator.detune);
      oscillator.start();
      oscillators.push(oscillator);
      partialGains.push(partial);
    }
    vibrato.start();
    return { oscillators, partialGains, output, vibrato, vibratoDepth, pan };
  }

  private buildGraph(): void {
    const context = this.context!;
    this.dryBus = context.createGain();
    this.master = context.createGain();
    this.master.gain.value = 0.82;
    this.dryBus.connect(this.master);
    this.master.connect(context.destination);

    this.delay = context.createDelay(0.5);
    this.delay.delayTime.value = 0.041;
    this.feedback = context.createGain();
    this.feedback.gain.value = 0.43;
    this.reverbFilter = context.createBiquadFilter();
    this.reverbFilter.type = "lowpass";
    this.reverbFilter.frequency.value = 4200;
    this.reverbMix = context.createGain();
    this.reverbMix.gain.value = 0;
    this.dryBus.connect(this.delay);
    this.delay.connect(this.feedback);
    this.feedback.connect(this.delay);
    this.delay.connect(this.reverbFilter);
    this.reverbFilter.connect(this.reverbMix);
    this.reverbMix.connect(this.master);

    this.voices = [this.buildVoice(-0.08), this.buildVoice(0.08)];

    const noiseBuffer = context.createBuffer(1, context.sampleRate * 2, context.sampleRate);
    const samples = noiseBuffer.getChannelData(0);
    let seed = 0xA17A;
    for (let index = 0; index < samples.length; index += 1) {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      samples[index] = (seed / 0xffffffff) * 2 - 1;
    }
    this.noiseSource = context.createBufferSource();
    this.noiseSource.buffer = noiseBuffer;
    this.noiseSource.loop = true;
    this.noiseFilter = context.createBiquadFilter();
    this.noiseFilter.type = "lowpass";
    this.noiseFilter.frequency.value = 2800;
    this.noiseGain = context.createGain();
    this.noiseGain.gain.value = 0;
    this.noiseSource.connect(this.noiseFilter);
    this.noiseFilter.connect(this.noiseGain);
    this.noiseGain.connect(this.dryBus);
    this.noiseSource.start();
  }

  setControl(control: AudioControl): void {
    this.controlRevision += 1;
    this.currentControl = { ...control };
    const context = this.context;
    if (!context || context.state === "closed") return;
    const now = context.currentTime;
    const primary = clamp(control.frequency, 25, 5000);
    const secondary = clamp(control.secondaryFrequency, 0, 5000);
    const pressure = clamp(control.pressureProxy, 0, 1);
    const speed = clamp(control.bowSpeed, 0, 1);
    const volume = clamp(control.volume, 0, 1);
    const reverb = clamp(control.reverb, 0, 0.8);
    const vibratoCents = control.active ? clamp(control.vibratoCents, 0, 45) : 0;
    const vibratoRate = clamp(control.vibratoRate, 3, 8);
    const active = control.active && speed > 0;
    const tiltScale: Record<TonePreset, number> = { concert: 1, warm: 0.76, bright: 1.24, folk: 1.08 };
    const spectralTilt = (5.5 + pressure * 13 + speed * 4) * tiltScale[this.tonePreset];
    const weights = Array.from({ length: 16 }, (_, index) => {
      const folkBite = this.tonePreset === "folk" && index % 2 === 0 ? 1.09 : 1;
      return folkBite * Math.exp(-index / spectralTilt) / ((index + 1) ** 0.72);
    });
    const normalizer = weights.reduce((sum, weight) => sum + weight, 0) || 1;
    const secondaryTarget = secondary > 0 ? 1 : 0;
    const secondaryTau = 0.012;
    const elapsed = Math.max(0, now - (this.lastControlTime ?? now));
    const blend = 1 - Math.exp(-elapsed / secondaryTau);
    this.secondaryMix += (secondaryTarget - this.secondaryMix) * blend;
    this.lastControlTime = now;

    const directionPan = clamp(control.bowDirection ?? 0, -1, 1) * 0.14;
    this.voices.forEach((voice, index) => {
      const isSecondary = index === 1;
      const basePan = index === 0 ? -0.08 : 0.08;
      voice.pan?.pan.setTargetAtTime(clamp(basePan + directionPan, -1, 1), now, 0.08);
      const targetFrequency = isSecondary && secondary > 0 ? secondary : primary;
      const voiceMix = isSecondary ? 0.34 * this.secondaryMix : 1 - 0.34 * this.secondaryMix;
      const targetGain = active
        ? volume * (0.1 + 0.9 * speed ** 0.72) * (0.68 + 0.32 * pressure) * 0.29 * voiceMix
        : 0;
      voice.output.gain.setTargetAtTime(targetGain, now, active ? 0.02 : 0.115);
      voice.vibrato.frequency.setTargetAtTime(vibratoRate, now, 0.025);
      voice.vibratoDepth.gain.setTargetAtTime(vibratoCents, now, 0.025);
      voice.oscillators.forEach((oscillator, harmonicIndex) => {
        oscillator.frequency.setTargetAtTime(targetFrequency * (harmonicIndex + 1), now, 0.035);
        voice.partialGains[harmonicIndex].gain.setTargetAtTime((weights[harmonicIndex] / normalizer) * 0.76, now, 0.025);
      });
    });
    this.reverbMix?.gain.setTargetAtTime(reverb * 0.19, now, 0.08);
    this.noiseGain?.gain.setTargetAtTime(active ? (0.0025 + 0.004 * pressure) * speed * volume : 0, now, active ? 0.03 : 0.09);
    this.noiseFilter?.frequency.setTargetAtTime(1500 + 1600 * speed, now, 0.08);
  }

  private lastControlTime: number | null = null;

  triggerClick(accented = false): void {
    const context = this.context;
    if (!context || context.state !== "running") return;
    const now = context.currentTime;
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    oscillator.type = "sine";
    oscillator.frequency.value = accented ? 1760 : 1320;
    gain.gain.setValueAtTime(0.16, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.028);
    oscillator.connect(gain);
    gain.connect(this.master!);
    oscillator.start(now);
    oscillator.stop(now + 0.03);
    oscillator.onended = () => {
      oscillator.disconnect();
      gain.disconnect();
    };
  }

  async testNote(volume: number, reverb: number): Promise<void> {
    await this.unlock();
    this.setControl({ ...SILENT_CONTROL, frequency: 440, active: true, bowSpeed: 0.58, pressureProxy: 0.45, volume, reverb });
    const testRevision = this.controlRevision;
    window.setTimeout(() => {
      if (this.controlRevision === testRevision) this.setControl({ ...SILENT_CONTROL, volume, reverb });
    }, 800);
  }

  current(): AudioControl {
    return { ...this.currentControl };
  }

  async dispose(): Promise<void> {
    if (!this.context || this.context.state === "closed") return;
    const context = this.context;
    this.setControl({ ...SILENT_CONTROL, volume: 0 });
    this.disposed = true;
    try {
      await context.close();
    } catch {
      // Browsers may close an AudioContext as the page is backgrounded.
    }
    this.context = null;
    this.voices = [];
    this.noiseSource = null;
    this.noiseFilter = null;
    this.noiseGain = null;
  }
}

function clamp(value: number, lower: number, upper: number): number {
  return Math.max(lower, Math.min(upper, Number.isFinite(value) ? value : lower));
}
