/**
 * Opt-in 1980s "Pages from Ceefax" lounge chord synthesizer & 8080/85 tone cues.
 */

const CHORD_PROGRESSION: readonly (readonly number[])[] = [
  [174.61, 220.0, 261.63, 329.63], // Fmaj7
  [196.0, 246.94, 293.66, 329.63], // G6
  [164.81, 196.0, 246.94, 293.66], // Em7
  [220.0, 261.63, 329.63, 392.0],  // Am7
  [146.83, 220.0, 261.63, 349.23], // Dm7
  [196.0, 246.94, 293.66, 349.23], // G7
  [130.81, 196.0, 246.94, 329.63], // Cmaj7
  [130.81, 207.65, 261.63, 311.13], // C7sus/Ab passing
];

export class AudioSynth {
  private ctx: AudioContext | null = null;
  private musicTimer: number | null = null;
  private stepIdx = 0;
  public musicEnabled = false;
  public sfxEnabled = true;

  private ensureContext(): AudioContext | null {
    if (typeof window === "undefined") {
      return null;
    }
    const Ctor = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctor) {
      return null;
    }
    if (!this.ctx) {
      this.ctx = new Ctor();
    }
    if (this.ctx.state === "suspended") {
      void this.ctx.resume();
    }
    return this.ctx;
  }

  /** Crisp 8080/85 square-wave pip on remote keypress or page lock. */
  playBeep(freqHz = 1046.5, durationSec = 0.035): void {
    if (!this.sfxEnabled) {
      return;
    }
    const ctx = this.ensureContext();
    if (!ctx) {
      return;
    }
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "square";
    osc.frequency.setValueAtTime(freqHz, now);

    gain.gain.setValueAtTime(0.025, now);
    gain.gain.exponentialRampToValueAtTime(0.0008, now + durationSec);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + durationSec);
  }

  toggleMusic(): boolean {
    this.musicEnabled = !this.musicEnabled;
    if (this.musicEnabled) {
      this.startLoop();
    } else {
      this.stopLoop();
    }
    return this.musicEnabled;
  }

  toggleSfx(): boolean {
    this.sfxEnabled = !this.sfxEnabled;
    if (this.sfxEnabled) {
      this.playBeep(1318.5, 0.04);
    }
    return this.sfxEnabled;
  }

  private startLoop(): void {
    const ctx = this.ensureContext();
    if (!ctx) {
      this.musicEnabled = false;
      return;
    }
    this.stopLoop();
    this.playStepChord();
    this.musicTimer = window.setInterval(() => {
      if (this.musicEnabled) {
        this.playStepChord();
      }
    }, 2400);
  }

  private stopLoop(): void {
    if (this.musicTimer !== null) {
      clearInterval(this.musicTimer);
      this.musicTimer = null;
    }
  }

  private playStepChord(): void {
    const ctx = this.ctx;
    if (!ctx) {
      return;
    }
    const chord = CHORD_PROGRESSION[this.stepIdx % CHORD_PROGRESSION.length];
    this.stepIdx++;

    const now = ctx.currentTime;
    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(1350, now);
    filter.connect(ctx.destination);

    chord.forEach((freq, voiceIdx) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = voiceIdx === 0 ? "triangle" : "sine";
      osc.frequency.setValueAtTime(freq, now);
      osc.detune.setValueAtTime((voiceIdx - 1.5) * 4, now);

      const start = now + voiceIdx * 0.045;
      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.linearRampToValueAtTime(voiceIdx === 0 ? 0.032 : 0.022, start + 0.08);
      gain.gain.exponentialRampToValueAtTime(0.0008, start + 2.25);

      osc.connect(gain);
      gain.connect(filter);
      osc.start(start);
      osc.stop(start + 2.3);
    });
  }
}
