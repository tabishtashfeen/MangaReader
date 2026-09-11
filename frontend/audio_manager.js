/**
 * Motion Manga AI - Audio Manager & Procedural Sound FX Engine
 * Features:
 * 1. Procedural Ambient Fantasy Soundtrack with Web Audio API (zero bandwidth, audible calibration)
 * 2. Dedicated BGM Bus with Intelligent Audio Ducking (gently ducks BGM during speech)
 * 3. Master SFX Toggle (Enable / Disable with localStorage persistence)
 * 4. Rich Sound Effects Suite (Page Turn, Whoosh, Shield Bash, Sword Clash, Explosion, Magic Sparkle, Heartbeat, Divine Chime)
 */

class MotionAudioManager {
  constructor() {
    this.ctx = null;
    this.masterGain = null;
    this.bgmGain = null;
    this.sfxGain = null;

    this.isBgmPlaying = false;
    this.isMuted = false;
    this.sfxEnabled = localStorage.getItem("manga_sfx_enabled") !== "false";

    // Calibrated volumes
    const savedMaster = localStorage.getItem("manga_vol_master");
    const savedBgm = localStorage.getItem("manga_vol_bgm");
    const savedSfx = localStorage.getItem("manga_vol_sfx");
    const savedDialogue = localStorage.getItem("manga_vol_dialogue");

    this.masterVolume = savedMaster !== null ? parseFloat(savedMaster) : 1.0;
    this.bgmVolume = savedBgm !== null ? parseFloat(savedBgm) : 0.35;
    this.sfxVolume = savedSfx !== null ? parseFloat(savedSfx) : 0.75;
    this.dialogueVolume = savedDialogue !== null ? parseFloat(savedDialogue) : 1.0;

    this.isDucking = false;
    this.currentScene = "royal_hall"; // "church", "battle", "forest", "dungeon", "royal_hall"
    this.sceneTimeouts = [];
    this.royalChordIdx = 0;
  }

  async ensureContext() {
    if (!this.ctx) {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AudioContext();

      // Master bus
      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.setValueAtTime(this.masterVolume, this.ctx.currentTime);
      this.masterGain.connect(this.ctx.destination);

      // BGM bus (Music bus with proper volume scaling)
      this.bgmGain = this.ctx.createGain();
      this.bgmGain.gain.setValueAtTime(this.bgmVolume, this.ctx.currentTime);
      this.bgmGain.connect(this.masterGain);

      // SFX bus
      this.sfxGain = this.ctx.createGain();
      this.sfxGain.gain.setValueAtTime(this.sfxEnabled ? this.sfxVolume : 0.0, this.ctx.currentTime);
      this.sfxGain.connect(this.masterGain);
    }

    if (this.ctx.state === "suspended") {
      try {
        await this.ctx.resume();
      } catch (e) {
        console.warn("[AudioManager] AudioContext resume note:", e);
      }
    }
  }

  // =========================================================================
  // Scene Classification & Procedural Soundtracks
  // =========================================================================

  classifySceneFromText(text) {
    if (!text) return;
    const lower = text.toLowerCase();

    let targetScene = null;
    if (lower.match(/\b(church|altar|divine|priest|ceremony|sacred|god|blessing|holy)\b/)) {
      targetScene = "church";
    } else if (lower.match(/\b(battle|fight|sword|blade|kill|die|warrior|shield|attack|slash|blood)\b/)) {
      targetScene = "battle";
    } else if (lower.match(/\b(forest|trees|leaves|wind|woods|path|mountain|bird|nature|wilderness)\b/)) {
      targetScene = "forest";
    } else if (lower.match(/\b(dungeon|cave|cavern|dark|shadow|monster|underground|ruins|slime)\b/)) {
      targetScene = "dungeon";
    } else if (lower.match(/\b(royal|palace|castle|hall|lord|estate|father|family|exile|banished|throne)\b/)) {
      targetScene = "royal_hall";
    }

    if (targetScene && targetScene !== this.currentScene) {
      console.log(`[AudioManager] Scene transition: ${this.currentScene} -> ${targetScene}`);
      this.setSceneAmbience(targetScene);
    }
  }

  setSceneAmbience(sceneType) {
    this.currentScene = sceneType;
    this.clearSceneTimeouts();

    if (!this.isBgmPlaying) return;

    switch (sceneType) {
      case "church":
        this.startChurchAmbience();
        break;
      case "battle":
        this.startBattleAmbience();
        break;
      case "forest":
        this.startForestAmbience();
        break;
      case "dungeon":
        this.startDungeonAmbience();
        break;
      case "royal_hall":
      default:
        this.startRoyalHallAmbience();
        break;
    }
  }

  clearSceneTimeouts() {
    this.sceneTimeouts.forEach(t => clearTimeout(t));
    this.sceneTimeouts = [];
  }

  // 1. Church: Pure choir harmonics + luminous cathedral reverb
  async startChurchAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;
    const chord = [261.63, 329.63, 392.00, 523.25, 659.25]; // C4, E4, G4, C5, E5
    const now = this.ctx.currentTime;

    chord.forEach((freq, i) => {
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      const filter = this.ctx.createBiquadFilter();

      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now);

      filter.type = "bandpass";
      filter.frequency.setValueAtTime(freq * 1.15, now);
      filter.Q.setValueAtTime(2.5, now);

      gain.gain.setValueAtTime(0.001, now);
      gain.gain.linearRampToValueAtTime(0.22 / (i + 1), now + 2.5);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 7.5);

      osc.connect(filter);
      filter.connect(gain);
      gain.connect(this.bgmGain);

      osc.start(now);
      osc.stop(now + 8.0);
    });

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "church") this.startChurchAmbience();
    }, 6800);
    this.sceneTimeouts.push(nextTimeout);
  }

  // 2. Battle: Rhythmic low war drums + sub-bass taiko pulse
  async startBattleAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;
    const now = this.ctx.currentTime;

    // Sub war drum thump
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(90, now);
    osc.frequency.exponentialRampToValueAtTime(34, now + 0.45);

    gain.gain.setValueAtTime(0.55, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.55);

    osc.connect(gain);
    gain.connect(this.bgmGain);
    osc.start(now);
    osc.stop(now + 0.60);

    // Syncopated secondary drum beat
    const osc2 = this.ctx.createOscillator();
    const gain2 = this.ctx.createGain();
    osc2.type = "triangle";
    osc2.frequency.setValueAtTime(110, now + 0.36);
    osc2.frequency.exponentialRampToValueAtTime(40, now + 0.80);

    gain2.gain.setValueAtTime(0.001, now);
    gain2.gain.setValueAtTime(0.42, now + 0.36);
    gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.85);

    osc2.connect(gain2);
    gain2.connect(this.bgmGain);
    osc2.start(now + 0.36);
    osc2.stop(now + 0.90);

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "battle") this.startBattleAmbience();
    }, 2200);
    this.sceneTimeouts.push(nextTimeout);
  }

  // 3. Forest: Soft wind noise sweeps + atmospheric rustle
  async startForestAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;
    const bufferSize = this.ctx.sampleRate * 2.5;
    const buffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      data[i] = Math.random() * 2 - 1;
    }

    const noise = this.ctx.createBufferSource();
    noise.buffer = buffer;

    const filter = this.ctx.createBiquadFilter();
    filter.type = "bandpass";
    const now = this.ctx.currentTime;
    filter.frequency.setValueAtTime(650, now);
    filter.frequency.linearRampToValueAtTime(1400, now + 1.2);
    filter.frequency.linearRampToValueAtTime(700, now + 2.5);
    filter.Q.setValueAtTime(2.2, now);

    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(0.24, now + 0.8);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 2.5);

    noise.connect(filter);
    filter.connect(gain);
    gain.connect(this.bgmGain);

    noise.start(now);

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "forest") this.startForestAmbience();
    }, 3100);
    this.sceneTimeouts.push(nextTimeout);
  }

  // 4. Dungeon: Dark resonant sub drone + echoing drops
  async startDungeonAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;
    const now = this.ctx.currentTime;

    // Sub drone (55Hz A1)
    const osc = this.ctx.createOscillator();
    const filter = this.ctx.createBiquadFilter();
    const gain = this.ctx.createGain();

    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(55, now);

    filter.type = "lowpass";
    filter.frequency.setValueAtTime(200, now);

    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(0.25, now + 1.5);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 5.5);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(this.bgmGain);

    osc.start(now);
    osc.stop(now + 6.0);

    // Echoing water drop ping
    const dropOsc = this.ctx.createOscillator();
    const dropGain = this.ctx.createGain();
    dropOsc.type = "sine";
    dropOsc.frequency.setValueAtTime(1320, now + 1.8);
    dropOsc.frequency.exponentialRampToValueAtTime(680, now + 2.1);

    dropGain.gain.setValueAtTime(0.001, now);
    dropGain.gain.setValueAtTime(0.20, now + 1.8);
    dropGain.gain.exponentialRampToValueAtTime(0.0001, now + 3.2);

    dropOsc.connect(dropGain);
    dropGain.connect(this.bgmGain);
    dropOsc.start(now + 1.8);
    dropOsc.stop(now + 3.3);

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "dungeon") this.startDungeonAmbience();
    }, 5200);
    this.sceneTimeouts.push(nextTimeout);
  }

  // 5. Royal Hall: Lush modal fantasy pad progression
  async startRoyalHallAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;
    const chords = [
      [146.83, 220.00, 261.63, 329.63], // Dm9
      [123.47, 196.00, 246.94, 293.66], // G/B
      [116.54, 174.61, 233.08, 277.18], // Bbmaj7
      [110.00, 164.81, 220.00, 293.66]  // Asus4
    ];

    const freqs = chords[this.royalChordIdx % chords.length];
    this.royalChordIdx++;

    const now = this.ctx.currentTime;
    const duration = 7.0;

    freqs.forEach((freq, i) => {
      const osc = this.ctx.createOscillator();
      const filter = this.ctx.createBiquadFilter();
      const gain = this.ctx.createGain();

      osc.type = i === 0 ? "triangle" : "sine";
      osc.frequency.setValueAtTime(freq, now);

      filter.type = "lowpass";
      filter.frequency.setValueAtTime(500 + (i * 140), now);

      gain.gain.setValueAtTime(0.001, now);
      gain.gain.linearRampToValueAtTime(0.28 / (i + 1), now + 2.2);
      gain.gain.exponentialRampToValueAtTime(0.001, now + duration);

      osc.connect(filter);
      filter.connect(gain);
      gain.connect(this.bgmGain);

      osc.start(now);
      osc.stop(now + duration + 0.5);
    });

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "royal_hall") this.startRoyalHallAmbience();
    }, 6200);
    this.sceneTimeouts.push(nextTimeout);
  }

  async startBGM() {
    await this.ensureContext();
    if (this.isBgmPlaying) return;
    this.isBgmPlaying = true;
    localStorage.setItem("manga_bgm_enabled", "true");
    this.setSceneAmbience(this.currentScene || "royal_hall");
  }

  stopBGM() {
    this.isBgmPlaying = false;
    localStorage.setItem("manga_bgm_enabled", "false");
    this.clearSceneTimeouts();
  }

  async toggleBGM() {
    if (this.isBgmPlaying) {
      this.stopBGM();
      return false;
    } else {
      await this.startBGM();
      return true;
    }
  }

  // =========================================================================
  // Volume Mixer Controls
  // =========================================================================

  setMasterVolume(val) {
    this.ensureContext();
    this.masterVolume = Math.max(0, Math.min(1, parseFloat(val)));
    if (this.masterGain) {
      this.masterGain.gain.setValueAtTime(this.masterVolume, this.ctx.currentTime);
    }
    localStorage.setItem("manga_vol_master", this.masterVolume);
  }

  setBgmVolume(val) {
    this.ensureContext();
    this.bgmVolume = Math.max(0, Math.min(1, parseFloat(val)));
    if (this.bgmGain && !this.isDucking) {
      this.bgmGain.gain.setValueAtTime(this.bgmVolume, this.ctx.currentTime);
    }
    localStorage.setItem("manga_vol_bgm", this.bgmVolume);
  }

  setSfxVolume(val) {
    this.ensureContext();
    this.sfxVolume = Math.max(0, Math.min(1, parseFloat(val)));
    if (this.sfxGain && this.sfxEnabled) {
      this.sfxGain.gain.setValueAtTime(this.sfxVolume, this.ctx.currentTime);
    }
    localStorage.setItem("manga_vol_sfx", this.sfxVolume);
  }

  setDialogueVolume(val) {
    this.dialogueVolume = Math.max(0, Math.min(1, parseFloat(val)));
    const player = document.getElementById("tts-audio-player");
    if (player) player.volume = this.dialogueVolume;
    localStorage.setItem("manga_vol_dialogue", this.dialogueVolume);
  }

  setSfxEnabled(enabled) {
    this.sfxEnabled = Boolean(enabled);
    localStorage.setItem("manga_sfx_enabled", this.sfxEnabled);
    if (this.sfxGain && this.ctx) {
      const target = this.sfxEnabled ? this.sfxVolume : 0.0;
      this.sfxGain.gain.setValueAtTime(target, this.ctx.currentTime);
    }
    return this.sfxEnabled;
  }

  toggleSFX() {
    return this.setSfxEnabled(!this.sfxEnabled);
  }

  // =========================================================================
  // Intelligent Audio Ducking (Gently lowers BGM during speech)
  // =========================================================================

  duckBGM(isSpeaking) {
    if (!this.ctx || !this.bgmGain) return;
    this.isDucking = isSpeaking;
    const now = this.ctx.currentTime;
    const targetBgm = isSpeaking ? this.bgmVolume * 0.40 : this.bgmVolume;

    this.bgmGain.gain.cancelScheduledValues(now);
    this.bgmGain.gain.linearRampToValueAtTime(targetBgm, now + 0.30);
  }

  // =========================================================================
  // Procedural Sound Effects (SFX)
  // =========================================================================

  async playPageTurn() {
    if (!this.sfxEnabled) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

    const bufferSize = Math.floor(this.ctx.sampleRate * 0.18);
    const buffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (bufferSize * 0.4));
    }

    const noise = this.ctx.createBufferSource();
    noise.buffer = buffer;

    const filter = this.ctx.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.setValueAtTime(1400, now);
    filter.frequency.exponentialRampToValueAtTime(450, now + 0.16);
    filter.Q.setValueAtTime(1.8, now);

    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.40, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.17);

    noise.connect(filter);
    filter.connect(gain);
    gain.connect(this.sfxGain);

    noise.start(now);
  }

  async playWhoosh() {
    if (!this.sfxEnabled) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

    const osc = this.ctx.createOscillator();
    const filter = this.ctx.createBiquadFilter();
    const gain = this.ctx.createGain();

    osc.type = "sine";
    osc.frequency.setValueAtTime(180, now);
    osc.frequency.exponentialRampToValueAtTime(620, now + 0.12);
    osc.frequency.exponentialRampToValueAtTime(120, now + 0.28);

    filter.type = "lowpass";
    filter.frequency.setValueAtTime(800, now);

    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(0.35, now + 0.08);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.30);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(this.sfxGain);

    osc.start(now);
    osc.stop(now + 0.32);
  }

  async playShieldSlam() {
    if (!this.sfxEnabled) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

    // Sub thump
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(180, now);
    osc.frequency.exponentialRampToValueAtTime(36, now + 0.35);

    gain.gain.setValueAtTime(0.9, now);
    gain.gain.exponentialRampToValueAtTime(0.01, now + 0.35);

    osc.connect(gain);
    gain.connect(this.sfxGain);
    osc.start(now);
    osc.stop(now + 0.40);

    // Metallic ring
    const ringOsc = this.ctx.createOscillator();
    const ringGain = this.ctx.createGain();
    ringOsc.type = "triangle";
    ringOsc.frequency.setValueAtTime(620, now);
    ringGain.gain.setValueAtTime(0.5, now);
    ringGain.gain.exponentialRampToValueAtTime(0.001, now + 0.70);

    ringOsc.connect(ringGain);
    ringGain.connect(this.sfxGain);
    ringOsc.start(now);
    ringOsc.stop(now + 0.75);
  }

  async playSwordClash() {
    if (!this.sfxEnabled) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(1550, now);
    osc.frequency.exponentialRampToValueAtTime(780, now + 0.22);

    gain.gain.setValueAtTime(0.60, now);
    gain.gain.exponentialRampToValueAtTime(0.01, now + 0.30);

    osc.connect(gain);
    gain.connect(this.sfxGain);
    osc.start(now);
    osc.stop(now + 0.32);
  }

  async playDivineChime() {
    if (!this.sfxEnabled) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;
    const chimePitches = [523.25, 659.25, 783.99, 1046.50]; // C5, E5, G5, C6

    chimePitches.forEach((pitch, i) => {
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(pitch, now + (i * 0.08));

      gain.gain.setValueAtTime(0.001, now + (i * 0.08));
      gain.gain.linearRampToValueAtTime(0.30, now + (i * 0.08) + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.001, now + (i * 0.08) + 1.2);

      osc.connect(gain);
      gain.connect(this.sfxGain);
      osc.start(now + (i * 0.08));
      osc.stop(now + (i * 0.08) + 1.3);
    });
  }

  async playActionHit() {
    if (!this.sfxEnabled) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(120, now);
    osc.frequency.exponentialRampToValueAtTime(38, now + 0.50);

    gain.gain.setValueAtTime(0.75, now);
    gain.gain.exponentialRampToValueAtTime(0.01, now + 0.55);

    osc.connect(gain);
    gain.connect(this.sfxGain);
    osc.start(now);
    osc.stop(now + 0.60);
  }

  async playExplosion() {
    if (!this.sfxEnabled) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

    // Sub rumble
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(110, now);
    osc.frequency.exponentialRampToValueAtTime(28, now + 0.7);

    gain.gain.setValueAtTime(0.85, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.85);

    osc.connect(gain);
    gain.connect(this.sfxGain);
    osc.start(now);
    osc.stop(now + 0.90);
  }

  async playMagicSparkle() {
    if (!this.sfxEnabled) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;
    const notes = [880, 1108.73, 1318.51, 1760]; // A5, C#6, E6, A6

    notes.forEach((freq, idx) => {
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(freq, now + idx * 0.06);

      gain.gain.setValueAtTime(0.001, now + idx * 0.06);
      gain.gain.linearRampToValueAtTime(0.25, now + idx * 0.06 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.06 + 0.5);

      osc.connect(gain);
      gain.connect(this.sfxGain);
      osc.start(now + idx * 0.06);
      osc.stop(now + idx * 0.06 + 0.6);
    });
  }

  async playHeartbeat() {
    if (!this.sfxEnabled) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

    [0, 0.22].forEach((offset) => {
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(75, now + offset);
      osc.frequency.exponentialRampToValueAtTime(45, now + offset + 0.16);

      gain.gain.setValueAtTime(0.60, now + offset);
      gain.gain.exponentialRampToValueAtTime(0.001, now + offset + 0.20);

      osc.connect(gain);
      gain.connect(this.sfxGain);
      osc.start(now + offset);
      osc.stop(now + offset + 0.22);
    });
  }
}

window.audioManager = new MotionAudioManager();
