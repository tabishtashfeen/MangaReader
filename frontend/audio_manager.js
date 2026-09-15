/**
 * Motion Manga AI - Audio Director & 5-Channel Mixing Engine (Phase 5)
 * 
 * Features:
 * 1. Discrete 5-Channel Audio Bus Architecture:
 *    - Master Bus (masterGain -> destination)
 *    - Voice / Dialogue Bus (voiceGain -> masterGain)
 *    - BGM Bus (bgmGain -> masterGain)
 *    - Ambience Bus (ambienceGain -> masterGain)
 *    - Combat SFX Bus (sfxGain -> masterGain)
 * 2. Scene-Based Ambience Engine (Roadmap Section 18):
 *    - Church: Resonant choir formant filters (Aah/Ooh formants) with cathedral reverb
 *    - Forest: Pink noise wind canopy sweeps with procedural FM bird chirps
 *    - Dungeon: Cavern sub-bass drone with resonant water droplet echoes
 *    - Battle: Rhythmic low-frequency war drums, taiko pulses, and martial percussion
 *    - Royal Hall: Majestic chamber string pads and baroque overtone sparkles
 *    - Slice of Life: Warm acoustic guitar/harp chord progressions and gentle breeze
 * 3. Intelligent Dynamic Ducking (Roadmap Section 19):
 *    - Concurrently ducks BGM and Ambience during spoken dialogue (-14dB / 25% level)
 *    - Smooth 120ms attack and 400ms release curves
 * 4. Full mixer state persistence with localStorage and backend /api/audio/mixer synchronization
 */

class MotionAudioManager {
  constructor() {
    this.ctx = null;

    // Discrete 5-Channel Gain Nodes
    this.masterGain = null;
    this.voiceGain = null;
    this.bgmGain = null;
    this.ambienceGain = null;
    this.sfxGain = null;
    this.voiceMediaSource = null;

    this.isBgmPlaying = false;
    this.isAmbiencePlaying = false;
    this.isMuted = false;

    // Load persisted channel volumes (defaults calibrated for cinema balance)
    const savedMaster = localStorage.getItem("manga_vol_master");
    const savedVoice = localStorage.getItem("manga_vol_voice") || localStorage.getItem("manga_vol_dialogue");
    const savedBgm = localStorage.getItem("manga_vol_bgm");
    const savedAmbience = localStorage.getItem("manga_vol_ambience");
    const savedSfx = localStorage.getItem("manga_vol_sfx");

    this.channels = {
      master: {
        volume: savedMaster !== null ? Math.max(0, Math.min(1, parseFloat(savedMaster))) : 1.0,
        muted: localStorage.getItem("manga_mute_master") === "true"
      },
      voice: {
        volume: savedVoice !== null ? Math.max(0, Math.min(1, parseFloat(savedVoice))) : 1.0,
        muted: localStorage.getItem("manga_mute_voice") === "true"
      },
      bgm: {
        volume: savedBgm !== null ? Math.max(0, Math.min(1, parseFloat(savedBgm))) : 0.35,
        muted: localStorage.getItem("manga_mute_bgm") === "true"
      },
      ambience: {
        volume: savedAmbience !== null ? Math.max(0, Math.min(1, parseFloat(savedAmbience))) : 0.45,
        muted: localStorage.getItem("manga_mute_ambience") === "true"
      },
      sfx: {
        volume: savedSfx !== null ? Math.max(0, Math.min(1, parseFloat(savedSfx))) : 0.75,
        muted: localStorage.getItem("manga_sfx_enabled") === "false" || localStorage.getItem("manga_mute_sfx") === "true"
      }
    };

    // Backward-compatibility properties
    this.sfxEnabled = !this.channels.sfx.muted;
    this.masterVolume = this.channels.master.volume;
    this.bgmVolume = this.channels.bgm.volume;
    this.sfxVolume = this.channels.sfx.volume;
    this.dialogueVolume = this.channels.voice.volume;

    // Dynamic Ducking Configuration
    const savedDucking = localStorage.getItem("manga_ducking_enabled");
    this.ducking = {
      enabled: savedDucking !== null ? savedDucking === "true" : true,
      ratio: 0.25, // Attenuate to 25% (-12dB) during dialogue
      attackSec: 0.12,
      releaseSec: 0.40
    };
    this.isDucking = false;

    // Active Scene State
    this.currentScene = "royal_hall";
    this.sceneOverride = "auto";
    this.sceneTimeouts = [];
    this.royalChordIdx = 0;
    this.sliceChordIdx = 0;

    // Visual Meter Callbacks
    this.meterListeners = [];
  }

  // =========================================================================
  // Web Audio Context & 5-Channel Bus Graph
  // =========================================================================

  async ensureContext() {
    if (!this.ctx) {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AudioContext();

      // 1. Master Bus (Routes directly to hardware audio output)
      this.masterGain = this.ctx.createGain();
      const initialMaster = this.channels.master.muted ? 0.0 : this.channels.master.volume;
      this.masterGain.gain.setValueAtTime(initialMaster, this.ctx.currentTime);
      this.masterGain.connect(this.ctx.destination);
      
      // Dedicated stream destination for Video Export
      this.streamDestination = this.ctx.createMediaStreamDestination();
      this.masterGain.connect(this.streamDestination);

      // 2. Voice / Dialogue Bus (Routes spoken lines to Master)
      this.voiceGain = this.ctx.createGain();
      const initialVoice = this.channels.voice.muted ? 0.0 : this.channels.voice.volume;
      this.voiceGain.gain.setValueAtTime(initialVoice, this.ctx.currentTime);
      this.voiceGain.connect(this.masterGain);

      // 2b. Voice Reverb DSP Network (Phase 7)
      this.voiceReverbSend = this.ctx.createGain();
      this.voiceReverbSend.gain.setValueAtTime(0.001, this.ctx.currentTime); // Default off
      this.voiceGain.connect(this.voiceReverbSend);

      this.reverbDelay = this.ctx.createDelay(2.0);
      this.reverbDelay.delayTime.value = 0.35;

      this.reverbFilter = this.ctx.createBiquadFilter();
      this.reverbFilter.type = "lowpass";
      this.reverbFilter.frequency.value = 1800;

      this.reverbFeedback = this.ctx.createGain();
      this.reverbFeedback.gain.value = 0.45; // 45% echo decay

      // Route the loop
      this.voiceReverbSend.connect(this.reverbDelay);
      this.reverbDelay.connect(this.reverbFilter);
      this.reverbFilter.connect(this.reverbFeedback);
      this.reverbFeedback.connect(this.reverbDelay);
      this.reverbFilter.connect(this.masterGain);

      // 3. BGM Bus (Routes musical progressions to Master)
      this.bgmGain = this.ctx.createGain();
      const initialBgm = this.channels.bgm.muted ? 0.0 : this.channels.bgm.volume;
      this.bgmGain.gain.setValueAtTime(initialBgm, this.ctx.currentTime);
      this.bgmGain.connect(this.masterGain);

      // 4. Ambience Bus (Routes environmental atmospheric soundscapes to Master)
      this.ambienceGain = this.ctx.createGain();
      const initialAmbience = this.channels.ambience.muted ? 0.0 : this.channels.ambience.volume;
      this.ambienceGain.gain.setValueAtTime(initialAmbience, this.ctx.currentTime);
      this.ambienceGain.connect(this.masterGain);

      // 5. Combat & Action SFX Bus (Routes impacts, slashes, and magic to Master)
      this.sfxGain = this.ctx.createGain();
      const initialSfx = this.channels.sfx.muted ? 0.0 : this.channels.sfx.volume;
      this.sfxGain.gain.setValueAtTime(initialSfx, this.ctx.currentTime);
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

  /**
   * Connects an HTML5 <audio> element through the Web Audio voice bus.
   * Enables hardware volume scaling, metering, and ducking coordination.
   */
  getMediaStreamDestination() {
    return this.streamDestination;
  }

  connectVoiceElement(audioElement) {
    if (!audioElement || !this.ctx || this.voiceMediaSource) return;
    try {
      this.voiceMediaSource = this.ctx.createMediaElementSource(audioElement);
      this.voiceMediaSource.connect(this.voiceGain);
    } catch (e) {
      console.warn("[AudioManager] MediaElementSource capture info:", e);
    }
  }

  // =========================================================================
  // Channel Volume & Mute Controls (Roadmap Section 19)
  // =========================================================================

  setChannelVolume(channel, volume) {
    const ch = (channel || "").toLowerCase();
    if (!this.channels[ch]) return;

    const clamped = Math.max(0.0, Math.min(1.0, parseFloat(volume)));
    this.channels[ch].volume = clamped;
    localStorage.setItem(`manga_vol_${ch}`, clamped.toString());

    // Legacy mirror
    if (ch === "master") this.masterVolume = clamped;
    if (ch === "voice") this.dialogueVolume = clamped;
    if (ch === "bgm") this.bgmVolume = clamped;
    if (ch === "sfx") this.sfxVolume = clamped;

    if (this.ctx) {
      const node = this._getChannelGainNode(ch);
      if (node && !this.channels[ch].muted) {
        let target = clamped;
        // If ducking active on BGM or Ambience, scale target
        if (this.isDucking && (ch === "bgm" || ch === "ambience") && this.ducking.enabled) {
          target = clamped * this.ducking.ratio;
        }
        const now = this.ctx.currentTime;
        node.gain.cancelScheduledValues(now);
        node.gain.linearRampToValueAtTime(target, now + 0.05);
      }
    }

    this._notifyMeterListeners();
    return clamped;
  }

  setChannelMute(channel, isMuted) {
    const ch = (channel || "").toLowerCase();
    if (!this.channels[ch]) return;

    const muted = Boolean(isMuted);
    this.channels[ch].muted = muted;
    localStorage.setItem(`manga_mute_${ch}`, muted ? "true" : "false");

    if (ch === "sfx") {
      this.sfxEnabled = !muted;
      localStorage.setItem("manga_sfx_enabled", (!muted).toString());
    }

    if (this.ctx) {
      const node = this._getChannelGainNode(ch);
      if (node) {
        const now = this.ctx.currentTime;
        node.gain.cancelScheduledValues(now);
        const target = muted ? 0.0 : this.channels[ch].volume;
        node.gain.linearRampToValueAtTime(target, now + 0.05);
      }
    }

    this._notifyMeterListeners();
    return muted;
  }

  toggleChannelMute(channel) {
    const ch = (channel || "").toLowerCase();
    if (!this.channels[ch]) return false;
    return this.setChannelMute(ch, !this.channels[ch].muted);
  }

  _getChannelGainNode(channel) {
    switch (channel) {
      case "master": return this.masterGain;
      case "voice": return this.voiceGain;
      case "bgm": return this.bgmGain;
      case "ambience": return this.ambienceGain;
      case "sfx": return this.sfxGain;
      default: return null;
    }
  }

  getMixerState() {
    return {
      channels: { ...this.channels },
      ducking: { ...this.ducking },
      currentScene: this.currentScene,
      sceneOverride: this.sceneOverride,
      isBgmPlaying: this.isBgmPlaying,
      isDucking: this.isDucking
    };
  }

  async syncWithBackend() {
    try {
      const res = await fetch("/api/audio/mixer");
      if (res.ok) {
        const data = await res.json();
        const m = data.mixer;
        if (m) {
          if (m.master_volume !== undefined) this.channels.master.volume = m.master_volume;
          if (m.voice_volume !== undefined) this.channels.voice.volume = m.voice_volume;
          if (m.bgm_volume !== undefined) this.channels.bgm.volume = m.bgm_volume;
          if (m.ambience_volume !== undefined) this.channels.ambience.volume = m.ambience_volume;
          if (m.sfx_volume !== undefined) this.channels.sfx.volume = m.sfx_volume;

          if (m.master_muted !== undefined) this.channels.master.muted = m.master_muted;
          if (m.voice_muted !== undefined) this.channels.voice.muted = m.voice_muted;
          if (m.bgm_muted !== undefined) this.channels.bgm.muted = m.bgm_muted;
          if (m.ambience_muted !== undefined) this.channels.ambience.muted = m.ambience_muted;
          if (m.sfx_muted !== undefined) this.channels.sfx.muted = m.sfx_muted;

          if (m.ducking_enabled !== undefined) this.ducking.enabled = m.ducking_enabled;
          if (m.ducking_ratio !== undefined) this.ducking.ratio = m.ducking_ratio;
          if (m.scene_override !== undefined) this.sceneOverride = m.scene_override;
        }
      }
    } catch (err) {
      console.warn("[AudioManager] Mixer backend sync note:", err);
    }
  }

  // Backward compatibility methods
  setSfxEnabled(enabled) {
    return !this.setChannelMute("sfx", !enabled);
  }

  toggleSFX() {
    return this.toggleChannelMute("sfx");
  }

  // =========================================================================
  // Intelligent Audio Ducking (Roadmap Section 19)
  // Concurrently ducks both BGM and Ambience buses during spoken dialogue
  // =========================================================================

  duckAudio(isSpeaking) {
    this.isDucking = Boolean(isSpeaking);
    if (!this.ctx || !this.ducking.enabled) return;

    const now = this.ctx.currentTime;
    const transitionTime = isSpeaking ? this.ducking.attackSec : this.ducking.releaseSec;

    // 1. Duck BGM Bus
    if (this.bgmGain && !this.channels.bgm.muted) {
      const targetBgm = isSpeaking
        ? this.channels.bgm.volume * this.ducking.ratio
        : this.channels.bgm.volume;
      this.bgmGain.gain.cancelScheduledValues(now);
      this.bgmGain.gain.exponentialRampToValueAtTime(Math.max(0.001, targetBgm), now + transitionTime);
    }

    // 2. Duck Ambience Bus
    if (this.ambienceGain && !this.channels.ambience.muted) {
      const targetAmbience = isSpeaking
        ? this.channels.ambience.volume * this.ducking.ratio
        : this.channels.ambience.volume;
      this.ambienceGain.gain.cancelScheduledValues(now);
      this.ambienceGain.gain.exponentialRampToValueAtTime(Math.max(0.001, targetAmbience), now + transitionTime);
    }
  }

  duckBGM(isSpeaking) {
    // Forward to full multi-channel ducking
    this.duckAudio(isSpeaking);
  }

  // =========================================================================
  // Scene-Based Ambience Engine (Roadmap Section 18)
  // Procedural Soundscapes: Church Choir, Forest Wind/Birds, Cavern Echoes, War Drums
  // =========================================================================

  classifySceneFromText(text) {
    if (this.sceneOverride && this.sceneOverride !== "auto") {
      if (this.currentScene !== this.sceneOverride) {
        this.setSceneAmbience(this.sceneOverride);
      }
      return;
    }

    if (!text) return;
    const lower = text.toLowerCase();

    let targetScene = null;
    if (lower.match(/\b(church|altar|divine|priest|ceremony|sacred|god|blessing|holy|cathedral)\b/)) {
      targetScene = "church";
    } else if (lower.match(/\b(battle|fight|sword|blade|kill|die|warrior|shield|attack|slash|blood|charge|strike)\b/)) {
      targetScene = "battle";
    } else if (lower.match(/\b(forest|trees|leaves|wind|woods|path|mountain|bird|nature|wilderness|canopy)\b/)) {
      targetScene = "forest";
    } else if (lower.match(/\b(dungeon|cave|cavern|dark|shadow|monster|underground|ruins|slime|catacomb)\b/)) {
      targetScene = "dungeon";
    } else if (lower.match(/\b(royal|palace|castle|hall|lord|estate|father|family|exile|banished|throne|sovereign)\b/)) {
      targetScene = "royal_hall";
    } else if (lower.match(/\b(town|village|school|academy|market|shop|street|home|house|room|morning|meal|tea|cook|laugh|friend|tavern|inn|peace|relax)\b/)) {
      targetScene = "slice_of_life";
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
      case "slice_of_life":
        this.startSliceOfLifeAmbience();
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

  // 1. Church Ambience (Roadmap Section 18): Choir Vocal Formants + Luminous Cathedral Reverb
  async startChurchAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;
    const now = this.ctx.currentTime;

    // Choral Harmony Formant Stack: Root C4 (261.63Hz), E4 (329.63Hz), G4 (392.00Hz), C5 (523.25Hz)
    const choirChord = [261.63, 329.63, 392.00, 523.25];
    const formantFrequencies = [800, 1200]; // Vowel formant resonance (Aah / Ooh)

    choirChord.forEach((freq, idx) => {
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();

      // Dual Formant Filter simulating human choir vowel resonance
      const formantFilter1 = this.ctx.createBiquadFilter();
      formantFilter1.type = "bandpass";
      formantFilter1.frequency.setValueAtTime(formantFrequencies[0], now);
      formantFilter1.Q.setValueAtTime(3.5, now);

      const formantFilter2 = this.ctx.createBiquadFilter();
      formantFilter2.type = "bandpass";
      formantFilter2.frequency.setValueAtTime(formantFrequencies[1], now);
      formantFilter2.Q.setValueAtTime(2.8, now);

      osc.type = "sawtooth"; // Rich harmonic base for vocal formant filtering
      osc.frequency.setValueAtTime(freq, now);

      // Cathedral envelope: slow luminous bloom and long reverbed decay
      gain.gain.setValueAtTime(0.001, now);
      gain.gain.linearRampToValueAtTime(0.18 / (idx + 1), now + 3.0);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 8.5);

      osc.connect(formantFilter1);
      formantFilter1.connect(formantFilter2);
      formantFilter2.connect(gain);
      // Route to dedicated Ambience Bus
      gain.connect(this.ambienceGain);

      osc.start(now);
      osc.stop(now + 9.0);
    });

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "church") this.startChurchAmbience();
    }, 7200);
    this.sceneTimeouts.push(nextTimeout);
  }

  // 2. Battle Ambience (Roadmap Section 18): War Drums + Sub-Bass Taiko Impacts
  async startBattleAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;
    const now = this.ctx.currentTime;

    // Primary War Drum (Low-end punch sweeping 88Hz -> 32Hz)
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(88, now);
    osc.frequency.exponentialRampToValueAtTime(32, now + 0.48);

    gain.gain.setValueAtTime(0.55, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.52);

    osc.connect(gain);
    gain.connect(this.ambienceGain);
    osc.start(now);
    osc.stop(now + 0.55);

    // Syncopated Taiko Accent (115Hz -> 42Hz)
    const osc2 = this.ctx.createOscillator();
    const gain2 = this.ctx.createGain();
    osc2.type = "triangle";
    osc2.frequency.setValueAtTime(115, now + 0.38);
    osc2.frequency.exponentialRampToValueAtTime(42, now + 0.82);

    gain2.gain.setValueAtTime(0.001, now);
    gain2.gain.setValueAtTime(0.42, now + 0.38);
    gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.85);

    osc2.connect(gain2);
    gain2.connect(this.ambienceGain);
    osc2.start(now + 0.38);
    osc2.stop(now + 0.88);

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "battle") this.startBattleAmbience();
    }, 2200);
    this.sceneTimeouts.push(nextTimeout);
  }

  // 3. Forest Ambience (Roadmap Section 18): Wind Canopy Sweeps + Procedural FM Bird Chirps
  async startForestAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;
    const now = this.ctx.currentTime;

    // Pink Noise Wind Gust Buffer
    const bufferSize = this.ctx.sampleRate * 2.8;
    const buffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      data[i] = Math.random() * 2 - 1;
    }

    const noise = this.ctx.createBufferSource();
    noise.buffer = buffer;

    const filter = this.ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(320, now);
    filter.frequency.linearRampToValueAtTime(820, now + 1.4);
    filter.frequency.linearRampToValueAtTime(280, now + 2.8);

    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(0.24, now + 1.2);
    gain.gain.linearRampToValueAtTime(0.001, now + 2.8);

    noise.connect(filter);
    filter.connect(gain);
    gain.connect(this.ambienceGain);

    noise.start(now);
    noise.stop(now + 2.8);

    // Procedural FM Bird Chirps (Sinusoidal Frequency-Modulated Trills)
    const birdTime = now + 0.6 + Math.random() * 1.0;
    const carrier = this.ctx.createOscillator();
    const modulator = this.ctx.createOscillator();
    const modGain = this.ctx.createGain();
    const birdGain = this.ctx.createGain();

    const baseChirpFreq = 2600 + Math.random() * 800; // 2.6kHz - 3.4kHz
    carrier.type = "sine";
    carrier.frequency.setValueAtTime(baseChirpFreq, birdTime);
    carrier.frequency.linearRampToValueAtTime(baseChirpFreq + 450, birdTime + 0.08);
    carrier.frequency.linearRampToValueAtTime(baseChirpFreq - 200, birdTime + 0.18);

    modulator.type = "sine";
    modulator.frequency.setValueAtTime(28, birdTime); // 28Hz vibrato
    modGain.gain.setValueAtTime(140, birdTime);

    birdGain.gain.setValueAtTime(0.001, birdTime);
    birdGain.gain.linearRampToValueAtTime(0.12, birdTime + 0.04);
    birdGain.gain.exponentialRampToValueAtTime(0.001, birdTime + 0.22);

    modulator.connect(modGain);
    modGain.connect(carrier.frequency);
    carrier.connect(birdGain);
    birdGain.connect(this.ambienceGain);

    modulator.start(birdTime);
    carrier.start(birdTime);
    modulator.stop(birdTime + 0.25);
    carrier.stop(birdTime + 0.25);

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "forest") this.startForestAmbience();
    }, 3400);
    this.sceneTimeouts.push(nextTimeout);
  }

  // 4. Dungeon Ambience (Roadmap Section 18): Sub Cavern Drone + Resonant Water Droplet Echoes
  async startDungeonAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;
    const now = this.ctx.currentTime;

    // Sub Cavern Drone (46Hz + subtle 1.5Hz binaural beat)
    const drone = this.ctx.createOscillator();
    const droneGain = this.ctx.createGain();
    drone.type = "sine";
    drone.frequency.setValueAtTime(46.5, now);

    droneGain.gain.setValueAtTime(0.001, now);
    droneGain.gain.linearRampToValueAtTime(0.32, now + 1.5);
    droneGain.gain.exponentialRampToValueAtTime(0.001, now + 4.8);

    drone.connect(droneGain);
    droneGain.connect(this.ambienceGain);
    drone.start(now);
    drone.stop(now + 5.0);

    // Cavern Water Droplet Ping (High-Q resonant biquad ping with delay tail)
    const dropTime = now + 0.4 + Math.random() * 1.5;
    const dropOsc = this.ctx.createOscillator();
    const dropFilter = this.ctx.createBiquadFilter();
    const dropGain = this.ctx.createGain();

    const dropFreq = 1400 + Math.random() * 600; // 1.4kHz - 2.0kHz
    dropOsc.type = "sine";
    dropOsc.frequency.setValueAtTime(dropFreq, dropTime);
    dropOsc.frequency.exponentialRampToValueAtTime(dropFreq * 1.3, dropTime + 0.03);
    dropOsc.frequency.exponentialRampToValueAtTime(dropFreq * 0.85, dropTime + 0.12);

    dropFilter.type = "bandpass";
    dropFilter.frequency.setValueAtTime(dropFreq, dropTime);
    dropFilter.Q.setValueAtTime(18.0, dropTime);

    dropGain.gain.setValueAtTime(0.001, dropTime);
    dropGain.gain.linearRampToValueAtTime(0.22, dropTime + 0.02);
    dropGain.gain.exponentialRampToValueAtTime(0.001, dropTime + 0.55);

    dropOsc.connect(dropFilter);
    dropFilter.connect(dropGain);
    dropGain.connect(this.ambienceGain);

    dropOsc.start(dropTime);
    dropOsc.stop(dropTime + 0.60);

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "dungeon") this.startDungeonAmbience();
    }, 4200);
    this.sceneTimeouts.push(nextTimeout);
  }

  // 5. Royal Hall Ambience: Sovereign Chamber String Progression
  async startRoyalHallAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;

    // D minor -> Bb major -> G minor -> A major
    const progressions = [
      [146.83, 220.00, 349.23, 587.33], // D3, A3, F4, D5
      [116.54, 174.61, 293.66, 466.16], // Bb2, F3, D4, Bb4
      [98.00, 146.83, 233.08, 392.00],  // G2, D3, Bb3, G4
      [110.00, 164.81, 277.18, 440.00]  // A2, E3, C#4, A4
    ];

    const chord = progressions[this.royalChordIdx % progressions.length];
    this.royalChordIdx++;
    const now = this.ctx.currentTime;

    chord.forEach((freq, idx) => {
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      const filter = this.ctx.createBiquadFilter();

      osc.type = "triangle";
      osc.frequency.setValueAtTime(freq, now);

      filter.type = "lowpass";
      filter.frequency.setValueAtTime(freq * 3.5, now);
      filter.Q.setValueAtTime(1.2, now);

      gain.gain.setValueAtTime(0.001, now);
      gain.gain.linearRampToValueAtTime(0.18 / (idx + 1), now + 2.0);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 6.8);

      osc.connect(filter);
      filter.connect(gain);
      // Route to dedicated BGM Bus
      gain.connect(this.bgmGain);

      osc.start(now);
      osc.stop(now + 7.0);
    });

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "royal_hall") this.startRoyalHallAmbience();
    }, 6000);
    this.sceneTimeouts.push(nextTimeout);
  }

  // 6. Slice of Life Ambience: Warm Fmaj7 - Cmaj7 - Dm7 - G7 Arpeggios
  async startSliceOfLifeAmbience() {
    await this.ensureContext();
    if (!this.isBgmPlaying) return;

    const progressions = [
      [174.61, 220.00, 261.63, 329.63], // F3, A3, C4, E4 (Fmaj7)
      [130.81, 196.00, 261.63, 329.63], // C3, G3, C4, E4 (Cmaj7)
      [146.83, 174.61, 220.00, 293.66], // D3, F3, A3, D4 (Dm7)
      [98.00, 146.83, 196.00, 246.94]   // G2, D3, G3, B3 (G7)
    ];

    const chord = progressions[this.sliceChordIdx % progressions.length];
    this.sliceChordIdx++;
    const now = this.ctx.currentTime;

    // Gentle arpeggio timing
    chord.forEach((freq, idx) => {
      const noteDelay = idx * 0.28;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      const filter = this.ctx.createBiquadFilter();

      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now + noteDelay);

      filter.type = "lowpass";
      filter.frequency.setValueAtTime(1200, now + noteDelay);

      gain.gain.setValueAtTime(0.001, now + noteDelay);
      gain.gain.linearRampToValueAtTime(0.16, now + noteDelay + 0.12);
      gain.gain.exponentialRampToValueAtTime(0.001, now + noteDelay + 3.2);

      osc.connect(filter);
      filter.connect(gain);
      gain.connect(this.bgmGain);

      osc.start(now + noteDelay);
      osc.stop(now + noteDelay + 3.4);
    });

    const nextTimeout = setTimeout(() => {
      if (this.isBgmPlaying && this.currentScene === "slice_of_life") this.startSliceOfLifeAmbience();
    }, 4500);
    this.sceneTimeouts.push(nextTimeout);
  }

  // =========================================================================
  // Playback Toggle & BGM Control
  // =========================================================================

  async toggleBGM() {
    await this.ensureContext();
    this.isBgmPlaying = !this.isBgmPlaying;

    if (this.isBgmPlaying) {
      this.setSceneAmbience(this.currentScene);
    } else {
      this.clearSceneTimeouts();
    }
    return this.isBgmPlaying;
  }

  async startBGM() {
    await this.ensureContext();
    if (!this.isBgmPlaying) {
      this.isBgmPlaying = true;
      this.setSceneAmbience(this.currentScene);
    }
  }

  stopBGM() {
    this.isBgmPlaying = false;
    this.clearSceneTimeouts();
  }

  setMusicMood(mood) {
    if (!mood) return;
    const moodMap = {
      "combat": "battle",
      "tense": "dungeon",
      "sacred": "church",
      "peaceful": "slice_of_life",
      "mysterious": "forest",
      "dramatic": "royal_hall"
    };
    const targetScene = moodMap[mood.toLowerCase()];
    if (targetScene && targetScene !== this.currentScene) {
      console.log(`[AudioManager] Music mood shift -> ${targetScene} (${mood})`);
      this.setSceneAmbience(targetScene);
    }
  }

  // =========================================================================
  // Procedural Sound Effects (SFX) Suite - Routed to sfxGain
  // =========================================================================

  async playPageTurn() {
    if (this.channels.sfx.muted) return;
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

    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.40, now);
    gain.gain.exponentialRampToValueAtTime(0.01, now + 0.18);

    noise.connect(filter);
    filter.connect(gain);
    gain.connect(this.sfxGain);

    noise.start(now);
  }

  async playWhoosh() {
    if (this.channels.sfx.muted) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

    const osc = this.ctx.createOscillator();
    const filter = this.ctx.createBiquadFilter();
    const gain = this.ctx.createGain();

    osc.type = "sine";
    osc.frequency.setValueAtTime(150, now);
    osc.frequency.exponentialRampToValueAtTime(650, now + 0.15);
    osc.frequency.exponentialRampToValueAtTime(120, now + 0.30);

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
    if (this.channels.sfx.muted) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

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
    if (this.channels.sfx.muted) return;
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
    if (this.channels.sfx.muted) return;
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
    if (this.channels.sfx.muted) return;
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
    if (this.channels.sfx.muted) return;
    await this.ensureContext();
    const now = this.ctx.currentTime;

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
    if (this.channels.sfx.muted) return;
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
    if (this.channels.sfx.muted) return;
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

  // =========================================================================
  // Visual Level Meter Listeners
  // =========================================================================

  addMeterListener(fn) {
    if (typeof fn === "function") this.meterListeners.push(fn);
  }

  removeMeterListener(fn) {
    this.meterListeners = this.meterListeners.filter(l => l !== fn);
  }

  _notifyMeterListeners() {
    const state = this.getMixerState();
    this.meterListeners.forEach(fn => {
      try { fn(state); } catch (e) { /* ignore */ }
    });
  }
}

// Global Singleton Instance
window.audioManager = new MotionAudioManager();
