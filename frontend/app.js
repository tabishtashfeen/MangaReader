/**
 * Motion Manga AI - Interactive Voiced Reader & Cinema Motion Engine
 * Supported with Kokoro TTS, Multi-Theme System, Vertical OCR, LTR/RTL Reading Flow, and Toast Notifications
 */

class ToastManager {
  constructor() {
    this.container = document.getElementById("toast-container");
  }

  show(message, type = "info", duration = 3500) {
    if (!this.container) {
      this.container = document.getElementById("toast-container");
      if (!this.container) return;
    }

    const toast = document.createElement("div");
    toast.className = `toast-card toast-${type}`;

    let iconSvg = "";
    let title = "Notice";

    if (type === "success") {
      title = "Success";
      iconSvg = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>`;
    } else if (type === "error") {
      title = "Error";
      iconSvg = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>`;
    } else if (type === "warning") {
      title = "Warning";
      iconSvg = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;
    } else {
      title = "Information";
      iconSvg = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>`;
    }

    toast.innerHTML = `
      <div class="toast-icon-wrap">${iconSvg}</div>
      <div class="toast-content">
        <div class="toast-title">${title}</div>
        <div class="toast-message">${message}</div>
      </div>
      <button class="toast-close-btn" aria-label="Close">&times;</button>
      <div class="toast-progress-bar" style="animation-duration: ${duration}ms;"></div>
    `;

    const closeBtn = toast.querySelector(".toast-close-btn");
    const removeToast = () => {
      toast.classList.add("toast-leaving");
      setTimeout(() => {
        if (toast.parentElement) toast.parentElement.removeChild(toast);
      }, 250);
    };

    closeBtn.addEventListener("click", removeToast);
    const timeout = setTimeout(removeToast, duration);
    toast.addEventListener("mouseenter", () => clearTimeout(timeout));

    this.container.appendChild(toast);
  }
}

window.toastManager = new ToastManager();
window.showToast = (msg, type = "info", duration = 3500) => {
  if (!window.toastManager) window.toastManager = new ToastManager();
  window.toastManager.show(msg, type, duration);
};

class MotionMangaApp {
  constructor() {
    this.chapters = [];
    this.currentChapterSlug = null;
    this.currentChapterData = null;
    this.timeline = [];
    this.currentDialogueIndex = 0;
    this.isPlaying = false;
    this.isMuted = false;
    this.motionFXEnabled = true;
    this.currentMode = "cinema"; // "cinema" or "scroll"
    this.voices = [];
    this.characters = {};
    this.currentSeriesUrl = null;
    this.currentSeriesTitle = null;
    this.currentSeriesSlug = null;
    this.seriesList = [];

    // Direction & Theme States
    this.readingDirection = localStorage.getItem("manga_reading_direction") || "rtl";
    this.currentTheme = localStorage.getItem("manga_theme") || "theme-midnight";
    this.ttsEngine = "kokoro";
    localStorage.setItem("manga_tts_engine", "kokoro");

    this.audioPlayer = document.getElementById("tts-audio-player");
    if (!this.audioPlayer) {
      this.audioPlayer = document.createElement("audio");
      this.audioPlayer.id = "tts-audio-player";
      this.audioPlayer.className = "hidden";
      this.audioPlayer.preload = "auto";
      document.body.appendChild(this.audioPlayer);
    }
    this.initDOM();
    this.applySavedTheme();
    this.bindEvents();
    this.initKokoroStatus();
    this.initPhase6Features();
  }

  escapeHtml(str) {
    if (!str) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  initDOM() {
    // Nav elements
    this.btnBackToLibrary = document.getElementById("btn-back-to-library");
    this.seriesSelect = document.getElementById("series-select");
    this.brandTitle = document.getElementById("brand-title");
    this.brandSubtitle = document.getElementById("brand-subtitle");
    this.chapterSelect = document.getElementById("chapter-select");
    this.btnModeCinema = document.getElementById("btn-mode-cinema");
    this.btnModeScroll = document.getElementById("btn-mode-scroll");
    this.btnModeAudiobook = document.getElementById("btn-mode-audiobook");
    this.cinemaView = document.getElementById("cinema-view");
    this.scrollView = document.getElementById("scroll-view");

    // Cinema Motion elements
    this.stage = document.getElementById("motion-stage-container");
    this.cameraRig = document.getElementById("camera-rig");
    this.mangaPageLayer = document.getElementById("manga-page-layer");
    this.cinemaImg = document.getElementById("cinema-manga-img");
    this.bubblesOverlay = document.getElementById("bubbles-overlay");
    this.rackFocusOverlay = document.getElementById("rack-focus-overlay");
    this.heatmapOverlay = document.getElementById("heatmap-overlay");
    this.speakerAvatar = document.getElementById("speaker-avatar");
    this.speakerName = document.getElementById("speaker-name");
    this.speakerRole = document.getElementById("speaker-role");
    this.speakerConfidenceBadge = document.getElementById("speaker-confidence-badge");
    this.speakerEmotionBadge = document.getElementById("speaker-emotion-badge");
    this.sceneMoodBadge = document.getElementById("scene-mood-badge");
    this.subtitleText = document.getElementById("dialogue-subtitle-text");
    this.equalizer = document.getElementById("equalizer");
    this.timeCounter = document.getElementById("time-counter");
    this.timelineTrack = document.getElementById("timeline-track");
    this.timelineFill = document.getElementById("timeline-fill");
    this.timelineMarkers = document.getElementById("timeline-markers-container");

    // HUD controls
    this.btnPlayPause = document.getElementById("btn-play-pause");
    this.btnExportVideo = document.getElementById("btn-export-video");
    this.iconPlay = document.getElementById("icon-play");
    this.iconPause = document.getElementById("icon-pause");
    this.btnPrev = document.getElementById("btn-prev-panel");
    this.btnNext = document.getElementById("btn-next-panel");
    this.btnToggleMotion = document.getElementById("btn-toggle-motion");
    this.btnToggleFocus = document.getElementById("btn-toggle-focus");
    this.btnToggleHeatmap = document.getElementById("btn-toggle-heatmap");
    this.btnMute = document.getElementById("btn-mute");
    this.speedSelect = document.getElementById("playback-speed-select");

    // Scroll view
    this.scrollPagesContainer = document.getElementById("scroll-pages-container");

    // Cast Studio Modal
    this.modalCast = document.getElementById("modal-cast");
    this.btnOpenCast = document.getElementById("btn-open-cast");
    this.btnCloseCast = document.getElementById("btn-close-cast");
    this.castCardsList = document.getElementById("cast-cards-list");
    this.btnSaveCast = document.getElementById("btn-save-cast");
    this.btnSyncAnilist = document.getElementById("btn-sync-anilist");

    // Crawler Drawer
    this.drawerCrawler = document.getElementById("drawer-crawler");
    this.btnOpenCrawler = document.getElementById("btn-open-crawler");
    this.btnCloseCrawler = document.getElementById("btn-close-crawler");
    this.btnStartSequential = document.getElementById("btn-start-sequential");
    this.btnStopSequential = document.getElementById("btn-stop-sequential");
    this.crawlerStatusPill = document.getElementById("crawler-status-pill");
    this.crawlerProgressFill = document.getElementById("crawler-progress-fill");
    this.crawlerChaptersList = document.getElementById("crawler-chapters-list");

    // Atmospheric BGM Controls
    this.btnToggleBgm = document.getElementById("btn-toggle-bgm");
    this.bgmBtnLabel = document.getElementById("bgm-btn-label");

    // Audio Mixer Modal
    this.btnOpenMixer = document.getElementById("btn-open-mixer");
    this.modalMixer = document.getElementById("modal-mixer");
    this.btnCloseMixer = document.getElementById("btn-close-mixer");
    this.btnDoneMixer = document.getElementById("btn-done-mixer");
    this.btnTestSfx = document.getElementById("btn-test-sfx");
    this.sliderVolMaster = document.getElementById("slider-vol-master");
    this.sliderVolDialogue = document.getElementById("slider-vol-dialogue");
    this.sliderVolBgm = document.getElementById("slider-vol-bgm");
    this.sliderVolAmbience = document.getElementById("slider-vol-ambience");
    this.sliderVolSfx = document.getElementById("slider-vol-sfx");
    this.valVolMaster = document.getElementById("val-vol-master");
    this.valVolDialogue = document.getElementById("val-vol-dialogue");
    this.valVolBgm = document.getElementById("val-vol-bgm");
    this.valVolAmbience = document.getElementById("val-vol-ambience");
    this.valVolSfx = document.getElementById("val-vol-sfx");

    // Fullscreen Controls
    this.btnFullscreen = document.getElementById("btn-fullscreen");
    this.iconFullscreenEnter = document.getElementById("icon-fullscreen-enter");
    this.iconFullscreenExit = document.getElementById("icon-fullscreen-exit");

    // Scroll Audio Mini-HUD
    this.scrollAudioHud = document.getElementById("scroll-audio-hud");
    this.scrollHudAvatar = document.getElementById("scroll-hud-avatar");
    this.scrollHudName = document.getElementById("scroll-hud-name");
    this.scrollHudText = document.getElementById("scroll-hud-text");
    this.btnScrollReplay = document.getElementById("btn-scroll-replay");
    this.btnCloseScrollHud = document.getElementById("btn-close-scroll-hud");
    this.lastScrollDialogueItem = null;

    // Interactive Cinema Zoom level & Roadmap Enhancements
    this.manualZoomLevel = 1.0;
    this.rackFocusEnabled = localStorage.getItem("manga_rack_focus") === "true";
    this.showHeatmap = false;
    this.voiceSettleTimeout = null;

    // Reading Direction Quick Switcher
    this.btnToggleDirection = document.getElementById("btn-toggle-direction");
    this.directionBtnLabel = document.getElementById("direction-btn-label");

    // Sound FX Toggle Button
    this.btnToggleSfx = document.getElementById("btn-toggle-sfx");
    this.sfxBtnLabel = document.getElementById("sfx-btn-label");

    // Profile & Settings Popover elements
    this.btnProfileSettings = document.getElementById("btn-profile-settings");
    this.profilePopover = document.getElementById("profile-popover");
    this.themeChoiceBtns = document.querySelectorAll(".theme-choice-btn");
    this.selectPopoverDirection = document.getElementById("select-popover-direction");
    this.selectPopoverTts = document.getElementById("select-popover-tts");
    this.checkboxPopoverSfx = document.getElementById("checkbox-popover-sfx");
    this.checkboxPopoverColorize = document.getElementById("checkbox-popover-colorize");
    this.autoColorizeEnabled = localStorage.getItem("mm_auto_colorize") === "true";
    this.checkboxPopoverSam = document.getElementById("checkbox-popover-sam");
    this.samCutoutEnabled = localStorage.getItem("mm_sam_cutout") === "true";
    this.checkboxPopoverBgm = document.getElementById("checkbox-popover-bgm");
    this.checkboxPopoverHeatmap = document.getElementById("checkbox-popover-heatmap");
    this.btnReprocessActive = document.getElementById("btn-reprocess-active");

    // Chapter Actions Popover & Delete Modal
    this.btnChapterActions = document.getElementById("btn-chapter-actions");
    this.chapterActionsPopover = document.getElementById("chapter-actions-popover");
    this.btnActionResyncAll = document.getElementById("btn-action-resync-all");
    this.btnActionResyncImages = document.getElementById("btn-action-resync-images");
    this.btnActionResyncAudio = document.getElementById("btn-action-resync-audio");
    this.btnActionDeleteChapter = document.getElementById("btn-action-delete-chapter");
    this.chapterActionsCurrentTitle = document.getElementById("chapter-actions-current-title");
    this.chapterActionsStatus = document.getElementById("chapter-actions-status");

    this.modalChapterDelete = document.getElementById("modal-chapter-delete");
    this.btnCloseChapterDelete = document.getElementById("btn-close-chapter-delete");
    this.btnCancelChapterDelete = document.getElementById("btn-cancel-chapter-delete");
    this.btnConfirmChapterDelete = document.getElementById("btn-confirm-chapter-delete");
    this.deleteChapterModalDesc = document.getElementById("delete-chapter-modal-desc");
    this.pendingDeleteSlug = null;

    // Kokoro Engine Status Elements
    this.kokoroEngineBadge = document.getElementById("kokoro-engine-badge");
    this.kokoroPulseDot = document.getElementById("kokoro-pulse-dot");
    this.kokoroStatusTag = document.getElementById("kokoro-engine-status-tag");
    this.btnTriggerKokoroDownload = document.getElementById("btn-trigger-kokoro-download");
    this.kokoroPollInterval = null;
  }

  applySavedTheme() {
    const validThemes = [
      "theme-midnight",
      "theme-cyberpunk",
      "theme-solar",
      "theme-amethyst",
      "theme-emerald",
      "theme-crimson"
    ];
    if (!validThemes.includes(this.currentTheme)) {
      this.currentTheme = "theme-midnight";
    }
    validThemes.forEach(t => document.body.classList.remove(t));
    document.body.classList.add(this.currentTheme);

    if (this.themeChoiceBtns) {
      this.themeChoiceBtns.forEach(btn => {
        btn.classList.toggle("active", btn.getAttribute("data-theme") === this.currentTheme);
      });
    }
  }

  setTheme(themeName) {
    this.currentTheme = themeName;
    localStorage.setItem("manga_theme", themeName);
    this.applySavedTheme();
    const cleanName = themeName.replace("theme-", "").toUpperCase();
    window.showToast(`Theme switched to ${cleanName}`, "info", 2000);
  }

  setReadingDirection(direction, notify = true) {
    this.readingDirection = direction === "ltr" ? "ltr" : "rtl";
    localStorage.setItem("manga_reading_direction", this.readingDirection);

    if (this.directionBtnLabel) {
      this.directionBtnLabel.textContent = this.readingDirection === "rtl" ? "RTL (Manga)" : "LTR (Manhua)";
    }
    if (this.btnToggleDirection) {
      this.btnToggleDirection.classList.toggle("ltr-active", this.readingDirection === "ltr");
    }
    if (this.selectPopoverDirection) {
      this.selectPopoverDirection.value = this.readingDirection;
    }

    if (notify) {
      const modeDesc = this.readingDirection === "rtl" ? "Manga (Right-to-Left RTL)" : "Manhua / Manhwa (Left-to-Right LTR)";
      window.showToast(`Reading Flow: ${modeDesc}`, "info", 2500);
    }
  }

  toggleReadingDirection() {
    const nextDir = this.readingDirection === "rtl" ? "ltr" : "rtl";
    this.setReadingDirection(nextDir, true);
  }

  setTtsEngine(engine, notify = true) {
    this.ttsEngine = engine;
    localStorage.setItem("manga_tts_engine", engine);
    if (this.selectPopoverTts) {
      this.selectPopoverTts.value = engine;
    }
    if (notify) {
      const engineName = engine === "kokoro" ? "Kokoro-82M (On-Device ONNX)" : "Microsoft Edge-TTS (Cloud Neural)";
      window.showToast(`TTS Engine: ${engineName}`, "success", 2500);
    }
  }

  async initKokoroStatus() {
    await this.checkKokoroStatus();
    if (this.btnTriggerKokoroDownload) {
      this.btnTriggerKokoroDownload.addEventListener("click", (e) => {
        e.stopPropagation();
        this.triggerKokoroDownload();
      });
    }
  }

  async checkKokoroStatus() {
    try {
      const res = await fetch("/api/kokoro/status");
      if (!res.ok) return;
      const data = await res.json();
      this.updateKokoroUI(data);

      const isDownloading = data.download_progress && data.download_progress.is_downloading;
      if (isDownloading) {
        if (!this.kokoroPollInterval) {
          this.kokoroPollInterval = setInterval(() => this.checkKokoroStatus(), 2000);
        }
      } else if (this.kokoroPollInterval) {
        clearInterval(this.kokoroPollInterval);
        this.kokoroPollInterval = null;
        if (data.ready) {
          window.showToast("Kokoro-82M ONNX model weights ready! On-device speech active.", "success", 4500);
        }
      }
    } catch (e) {
      console.warn("[Kokoro] Status check failed:", e);
    }
  }

  updateKokoroUI(data) {
    if (!this.kokoroStatusTag) return;
    const isDownloading = data.download_progress && data.download_progress.is_downloading;
    if (data.ready) {
      this.kokoroStatusTag.textContent = "Local ONNX Neural (Ready & Active)";
      this.kokoroStatusTag.style.color = "#10b981";
      if (this.kokoroPulseDot) {
        this.kokoroPulseDot.className = "engine-pulse-dot";
      }
      if (this.btnTriggerKokoroDownload) this.btnTriggerKokoroDownload.classList.add("hidden");
    } else if (isDownloading) {
      const file = data.download_progress.file || "weights";
      const pct = data.download_progress.percent || 0;
      this.kokoroStatusTag.textContent = `Downloading ${file} (${pct}%)... Edge-TTS active`;
      this.kokoroStatusTag.style.color = "#f59e0b";
      if (this.kokoroPulseDot) {
        this.kokoroPulseDot.className = "engine-pulse-dot downloading";
      }
      if (this.btnTriggerKokoroDownload) this.btnTriggerKokoroDownload.classList.add("hidden");
    } else {
      this.kokoroStatusTag.textContent = "Weights missing (Edge-TTS active)";
      this.kokoroStatusTag.style.color = "#fb923c";
      if (this.kokoroPulseDot) {
        this.kokoroPulseDot.className = "engine-pulse-dot fallback";
      }
      if (this.btnTriggerKokoroDownload) this.btnTriggerKokoroDownload.classList.remove("hidden");
    }
  }

  async triggerKokoroDownload() {
    try {
      window.showToast("Initiating Kokoro-82M model download in background...", "info", 4000);
      const res = await fetch("/api/kokoro/download", { method: "POST" });
      const data = await res.json();
      this.checkKokoroStatus();
    } catch (e) {
      window.showToast(`Error initiating download: ${e.message}`, "error", 4000);
    }
  }

  updateBgmUI(isPlaying) {
    if (this.btnToggleBgm) {
      this.btnToggleBgm.classList.toggle("bgm-active", isPlaying);
    }
    if (this.bgmBtnLabel) {
      this.bgmBtnLabel.textContent = isPlaying ? "BGM: ON" : "BGM: OFF";
    }
    if (this.checkboxPopoverBgm) {
      this.checkboxPopoverBgm.checked = isPlaying;
    }
  }

  updateSfxUI(isEnabled) {
    if (this.btnToggleSfx) {
      this.btnToggleSfx.classList.toggle("sfx-active", isEnabled);
    }
    if (this.sfxBtnLabel) {
      this.sfxBtnLabel.textContent = isEnabled ? "SFX: ON" : "SFX: OFF";
    }
    if (this.checkboxPopoverSfx) {
      this.checkboxPopoverSfx.checked = isEnabled;
    }
  }

  async start() {
    this.setReadingDirection(this.readingDirection, false);
    if (this.selectPopoverTts) {
      this.selectPopoverTts.value = this.ttsEngine;
    }
    if (window.audioManager) {
      this.updateSfxUI(window.audioManager.sfxEnabled);
      this.updateBgmUI(window.audioManager.isBgmPlaying);
    }
    await this.fetchVoices();
    await this.fetchSeriesList();
    await this.fetchCharacters();
    await this.fetchChapters();
    this.pollSequentialStatus();
  }

  bindEvents() {
    // Back to Library Button
    if (this.btnBackToLibrary) {
      this.btnBackToLibrary.addEventListener("click", () => {
        if (typeof window.navigateToDashboard === "function") {
          window.navigateToDashboard();
        }
      });
    }

    // Series Select
    if (this.seriesSelect) {
      this.seriesSelect.addEventListener("change", (e) => {
        this.switchSeries(e.target.value);
      });
    }

    // Mode Switcher
    this.btnModeCinema.addEventListener("click", () => this.switchMode("cinema"));
    this.btnModeScroll.addEventListener("click", () => this.switchMode("scroll"));
    if (this.btnModeAudiobook) {
      this.btnModeAudiobook.addEventListener("click", () => this.switchMode("audiobook"));
    }

    // Chapter Select
    this.chapterSelect.addEventListener("change", (e) => {
      this.loadChapter(e.target.value);
    });

    // Playback Controls
    this.btnPlayPause.addEventListener("click", () => this.togglePlayPause());
    this.btnPrev.addEventListener("click", () => this.prevDialogue());
    this.btnNext.addEventListener("click", () => this.nextDialogue());

    if (this.btnExportVideo) {
      this.btnExportVideo.addEventListener("click", () => this.startVideoExport());
    }
    this.btnToggleMotion.addEventListener("click", () => {
      this.motionFXEnabled = !this.motionFXEnabled;
      this.btnToggleMotion.classList.toggle("toggle-active", this.motionFXEnabled);
    });
    if (this.btnToggleFocus) {
      this.btnToggleFocus.classList.toggle("toggle-active", this.rackFocusEnabled);
      this.btnToggleFocus.addEventListener("click", () => this.toggleRackFocus());
    }
    if (this.btnToggleHeatmap) {
      this.btnToggleHeatmap.addEventListener("click", () => this.toggleConfidenceHeatmap());
    }
    this.btnMute.addEventListener("click", () => this.toggleMute());
    this.speedSelect.addEventListener("change", (e) => {
      this.audioPlayer.playbackRate = parseFloat(e.target.value);
    });

    // Reading Direction Toggle Button
    if (this.btnToggleDirection) {
      this.btnToggleDirection.addEventListener("click", () => {
        this.toggleReadingDirection();
      });
    }

    // SFX Toggle Button
    if (this.btnToggleSfx) {
      this.btnToggleSfx.addEventListener("click", () => {
        if (window.audioManager) {
          const enabled = window.audioManager.toggleSFX();
          this.updateSfxUI(enabled);
          window.showToast(enabled ? "Sound FX (SFX): Enabled" : "Sound FX (SFX): Disabled", enabled ? "success" : "info", 2000);
        }
      });
    }

    // BGM Toggle
    if (this.btnToggleBgm) {
      this.btnToggleBgm.addEventListener("click", async () => {
        if (window.audioManager) {
          const isPlaying = await window.audioManager.toggleBGM();
          this.updateBgmUI(isPlaying);
          window.showToast(isPlaying ? "Atmospheric BGM: Started" : "Atmospheric BGM: Stopped", isPlaying ? "success" : "info", 2000);
        }
      });
    }

    // Profile & Settings Popover
    if (this.btnProfileSettings && this.profilePopover) {
      this.btnProfileSettings.addEventListener("click", (e) => {
        e.stopPropagation();
        this.profilePopover.classList.toggle("hidden");
      });

      document.addEventListener("click", (e) => {
        if (!this.profilePopover.classList.contains("hidden")) {
          if (!this.profilePopover.contains(e.target) && !this.btnProfileSettings.contains(e.target)) {
            this.profilePopover.classList.add("hidden");
          }
        }
      });
    }

    // Theme Swatch Click
    if (this.themeChoiceBtns) {
      this.themeChoiceBtns.forEach((btn) => {
        btn.addEventListener("click", () => {
          const t = btn.getAttribute("data-theme");
          if (t) this.setTheme(t);
        });
      });
    }

    // Popover Direction Select
    if (this.selectPopoverDirection) {
      this.selectPopoverDirection.value = this.readingDirection;
      this.selectPopoverDirection.addEventListener("change", (e) => {
        this.setReadingDirection(e.target.value, true);
      });
    }

    // Popover TTS Select
    if (this.selectPopoverTts) {
      this.selectPopoverTts.value = this.ttsEngine;
      this.selectPopoverTts.addEventListener("change", (e) => {
        this.setTtsEngine(e.target.value, true);
      });
    }

    // Popover Auto-Colorize Checkbox
    if (this.checkboxPopoverColorize) {
      this.checkboxPopoverColorize.checked = this.autoColorizeEnabled;
      this.checkboxPopoverColorize.addEventListener("change", (e) => {
        this.autoColorizeEnabled = e.target.checked;
        localStorage.setItem("mm_auto_colorize", this.autoColorizeEnabled);
        window.showToast(`Auto-Colorize: ${this.autoColorizeEnabled ? 'ON' : 'OFF'}`, 'info');
      });
    }

    // Popover SAM Cutout Checkbox
    if (this.checkboxPopoverSam) {
      this.checkboxPopoverSam.checked = this.samCutoutEnabled;
      this.checkboxPopoverSam.addEventListener("change", (e) => {
        this.samCutoutEnabled = e.target.checked;
        localStorage.setItem("mm_sam_cutout", this.samCutoutEnabled);
        window.showToast(`Cinematic Bokeh (SAM): ${this.samCutoutEnabled ? 'ON' : 'OFF'}`, 'info');
      });
    }

    // Popover SFX Checkbox
    if (this.checkboxPopoverSfx) {
      this.checkboxPopoverSfx.addEventListener("change", (e) => {
        if (window.audioManager) {
          window.audioManager.setSfxEnabled(e.target.checked);
          this.updateSfxUI(e.target.checked);
          window.showToast(e.target.checked ? "Sound FX: Enabled" : "Sound FX: Disabled", e.target.checked ? "success" : "info", 2000);
        }
      });
    }

    // Popover BGM Checkbox
    if (this.checkboxPopoverBgm) {
      this.checkboxPopoverBgm.addEventListener("change", async (e) => {
        if (window.audioManager) {
          if (e.target.checked && !window.audioManager.isBgmPlaying) {
            await window.audioManager.startBGM();
          } else if (!e.target.checked && window.audioManager.isBgmPlaying) {
            window.audioManager.stopBGM();
          }
          this.updateBgmUI(window.audioManager.isBgmPlaying);
          window.showToast(window.audioManager.isBgmPlaying ? "Atmospheric BGM: Started" : "Atmospheric BGM: Stopped", window.audioManager.isBgmPlaying ? "success" : "info", 2000);
        }
      });
    }

    // Popover Confidence Heatmap Checkbox
    if (this.checkboxPopoverHeatmap) {
      this.checkboxPopoverHeatmap.checked = this.showHeatmap;
      this.checkboxPopoverHeatmap.addEventListener("change", (e) => {
        this.showHeatmap = e.target.checked;
        if (this.heatmapOverlay) {
          this.heatmapOverlay.classList.toggle("hidden", !this.showHeatmap);
        }
        if (this.btnToggleHeatmap) {
          this.btnToggleHeatmap.classList.toggle("toggle-active", this.showHeatmap);
        }
        window.showToast(this.showHeatmap ? "OCR Heatmap: Visible" : "OCR Heatmap: Hidden", "info", 1500);
      });
    }

    // Popover Rebuild Timeline Button
    if (this.btnReprocessActive) {
      this.btnReprocessActive.addEventListener("click", async () => {
        if (!this.currentChapterSlug) {
          window.showToast("No active chapter selected to rebuild.", "warning");
          return;
        }
        window.showToast(`Rebuilding Kokoro TTS & OCR timeline for ${this.currentChapterSlug}...`, "info", 4000);
        if (window.downloadProgressManager) {
          window.downloadProgressManager.showAndPoll(this.currentChapterSlug, "Rebuilding Kokoro TTS & OCR timeline...");
        }
        try {
          const res = await fetch(`/api/chapters/${this.currentChapterSlug}/process?force=true`, {
            method: "POST"
          });
          const data = await res.json();
          if (res.ok) {
            window.showToast("Kokoro TTS timeline successfully rebuilt!", "success", 4000);
            await this.loadChapter(this.currentChapterSlug);
          } else {
            window.showToast(`Failed to rebuild: ${data.detail || "Server error"}`, "error", 5000);
          }
        } catch (err) {
          window.showToast(`Error rebuilding timeline: ${err.message}`, "error", 5000);
        }
      });
    }

    // Chapter Actions Popover Toggle & Click-outside
    if (this.btnChapterActions && this.chapterActionsPopover) {
      this.btnChapterActions.addEventListener("click", (e) => {
        e.stopPropagation();
        if (this.profilePopover && !this.profilePopover.classList.contains("hidden")) {
          this.profilePopover.classList.add("hidden");
        }
        this.chapterActionsPopover.classList.toggle("hidden");
      });

      document.addEventListener("click", (e) => {
        if (!this.chapterActionsPopover.classList.contains("hidden")) {
          if (!this.chapterActionsPopover.contains(e.target) && !this.btnChapterActions.contains(e.target)) {
            this.chapterActionsPopover.classList.add("hidden");
          }
        }
      });
    }

    // Chapter Actions Items
    if (this.btnActionResyncAll) {
      this.btnActionResyncAll.addEventListener("click", () => {
        if (this.chapterActionsPopover) this.chapterActionsPopover.classList.add("hidden");
        if (this.currentChapterSlug) {
          this.resyncChapter(this.currentChapterSlug, { images: true, timeline: true, audio: true });
        } else {
          window.showToast("No active chapter loaded to resync.", "warning");
        }
      });
    }

    if (this.btnActionResyncImages) {
      this.btnActionResyncImages.addEventListener("click", () => {
        if (this.chapterActionsPopover) this.chapterActionsPopover.classList.add("hidden");
        if (this.currentChapterSlug) {
          this.resyncChapter(this.currentChapterSlug, { images: true, timeline: false, audio: false });
        } else {
          window.showToast("No active chapter loaded to resync.", "warning");
        }
      });
    }

    if (this.btnActionResyncAudio) {
      this.btnActionResyncAudio.addEventListener("click", () => {
        if (this.chapterActionsPopover) this.chapterActionsPopover.classList.add("hidden");
        if (this.currentChapterSlug) {
          this.resyncChapter(this.currentChapterSlug, { images: false, timeline: true, audio: true });
        } else {
          window.showToast("No active chapter loaded to resync.", "warning");
        }
      });
    }

    if (this.btnActionDeleteChapter) {
      this.btnActionDeleteChapter.addEventListener("click", () => {
        if (this.chapterActionsPopover) this.chapterActionsPopover.classList.add("hidden");
        if (this.currentChapterSlug) {
          this.promptDeleteChapter(this.currentChapterSlug);
        } else {
          window.showToast("No active chapter loaded to remove.", "warning");
        }
      });
    }

    // Chapter Delete Modal Events
    if (this.btnCloseChapterDelete) {
      this.btnCloseChapterDelete.addEventListener("click", () => this.closeDeleteModal());
    }
    if (this.btnCancelChapterDelete) {
      this.btnCancelChapterDelete.addEventListener("click", () => this.closeDeleteModal());
    }
    if (this.btnConfirmChapterDelete) {
      this.btnConfirmChapterDelete.addEventListener("click", () => {
        if (this.pendingDeleteSlug) {
          this.deleteChapter(this.pendingDeleteSlug);
        }
      });
    }

    // Audio Mixer Modal Events (Phase 5)
    this.initAudioMixer();


    // Fullscreen Controls
    if (this.btnFullscreen) {
      this.btnFullscreen.addEventListener("click", () => this.toggleFullscreen());
      document.addEventListener("fullscreenchange", () => {
        const isFS = !!document.fullscreenElement;
        this.iconFullscreenEnter.classList.toggle("hidden", isFS);
        this.iconFullscreenExit.classList.toggle("hidden", !isFS);
        setTimeout(() => {
          const item = this.timeline[this.currentDialogueIndex];
          if (item) {
            this.applyCameraMotion(item);
            if (this.rackFocusEnabled) this.applyRackFocus(item);
          }
        }, 150);
      });

      // Window resize responsive camera recalculation
      let resizeTimer = null;
      window.addEventListener("resize", () => {
        if (this.currentMode !== "cinema" && this.currentMode !== "audiobook") return;
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(() => {
          const item = this.timeline[this.currentDialogueIndex];
          if (item) {
            this.applyCameraMotion(item);
            if (this.rackFocusEnabled) this.applyRackFocus(item);
          }
        }, 100);
      });
    }

    // Mouse Wheel Zoom in Cinema Mode
    if (this.cameraRig) {
      this.cameraRig.addEventListener("wheel", (e) => {
        if (this.currentMode !== "cinema") return;
        e.preventDefault();
        const delta = e.deltaY < 0 ? 0.08 : -0.08;
        this.manualZoomLevel = Math.max(0.75, Math.min(2.8, this.manualZoomLevel + delta));
        
        const item = this.timeline[this.currentDialogueIndex];
        if (item) this.applyCameraMotion(item);
      }, { passive: false });

      this.cameraRig.addEventListener("dblclick", () => {
        this.manualZoomLevel = 1.0;
        const item = this.timeline[this.currentDialogueIndex];
        if (item) this.applyCameraMotion(item);
      });
    }

    // Scroll Audio HUD Replay & Close
    if (this.btnScrollReplay) {
      this.btnScrollReplay.addEventListener("click", () => {
        if (this.lastScrollDialogueItem) {
          this.playScrollBubbleAudio(this.lastScrollDialogueItem);
        }
      });
    }
    if (this.btnCloseScrollHud) {
      this.btnCloseScrollHud.addEventListener("click", () => {
        this.scrollAudioHud.classList.add("hidden");
      });
    }

    // Audio Player Events with Audio Ducking & Voice Bus Routing (Phase 5)
    this.audioPlayer.addEventListener("ended", () => {
      if (window.audioManager) window.audioManager.duckAudio(false);
      this.onAudioEnded();
    });
    this.audioPlayer.addEventListener("play", () => {
      this.equalizer.classList.add("playing");
      if (window.audioManager) {
        window.audioManager.connectVoiceElement(this.audioPlayer);
        window.audioManager.duckAudio(true);
      }
    });
    this.audioPlayer.addEventListener("pause", () => {
      this.equalizer.classList.remove("playing");
      if (window.audioManager) window.audioManager.duckAudio(false);
    });


    // Timeline Track Click
    this.timelineTrack.addEventListener("click", (e) => {
      const rect = this.timelineTrack.getBoundingClientRect();
      const clickRatio = (e.clientX - rect.left) / rect.width;
      const targetIndex = Math.min(this.timeline.length - 1, Math.floor(clickRatio * this.timeline.length));
      this.jumpToDialogue(targetIndex);
    });

    // Keyboard Shortcuts
    window.addEventListener("keydown", (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
      const isRtl = this.readingDirection === "rtl";

      if (e.code === "Space") {
        e.preventDefault();
        this.togglePlayPause();
      } else if (e.code === "ArrowRight" || e.code === "KeyD" || e.code === "KeyJ") {
        e.preventDefault();
        if (isRtl) {
          this.prevDialogue();
        } else {
          this.nextDialogue();
        }
      } else if (e.code === "ArrowLeft" || e.code === "KeyA" || e.code === "KeyK") {
        e.preventDefault();
        if (isRtl) {
          this.nextDialogue();
        } else {
          this.prevDialogue();
        }
      } else if (e.code === "ArrowDown" || e.code === "PageDown") {
        e.preventDefault();
        this.nextDialogue();
      } else if (e.code === "ArrowUp" || e.code === "PageUp") {
        e.preventDefault();
        this.prevDialogue();
      } else if (e.code === "KeyM") {
        this.toggleMute();
      } else if (e.code === "KeyB") {
        if (window.audioManager) {
          window.audioManager.toggleBGM().then((playing) => {
            this.updateBgmUI(playing);
            window.showToast(playing ? "Atmospheric BGM: Started" : "Atmospheric BGM: Stopped", "info", 1500);
          });
        }
      } else if (e.code === "KeyS") {
        if (window.audioManager) {
          const sfx = window.audioManager.toggleSFX();
          this.updateSfxUI(sfx);
          window.showToast(sfx ? "Sound FX: Enabled" : "Sound FX: Disabled", "info", 1500);
        }
      } else if (e.code === "KeyE") {
        e.preventDefault();
        this.openBubbleEditor();
      } else if (e.code === "KeyF") {
        e.preventDefault();
        this.toggleFullscreen();
      }
    });

    // Modal Events
    this.btnOpenCast.addEventListener("click", () => this.openCastStudio());
    this.btnCloseCast.addEventListener("click", () => this.modalCast.classList.remove("open"));
    this.btnSaveCast.addEventListener("click", () => this.saveCastSettings());
    if (this.btnSyncAnilist) {
      this.btnSyncAnilist.addEventListener("click", async () => {
        try {
          const res = await fetch("/api/series/sync_anilist", { method: "POST" });
          if (!res.ok) throw new Error("Failed to sync characters from Anilist");
          const data = await res.json();
          this.show(`Synced ${data.count} characters from Anilist successfully.`, "success");
          this.openCastStudio();
        } catch (err) {
          console.error(err);
          this.show(err.message, "error");
        }
      });
    }

    this.btnOpenCrawler.addEventListener("click", () => this.openCrawlerDrawer());
    this.btnCloseCrawler.addEventListener("click", () => this.drawerCrawler.classList.remove("open"));
    this.btnStartSequential.addEventListener("click", () => this.startSequentialCrawl());
    this.btnStopSequential.addEventListener("click", () => this.stopSequentialCrawl());

    // Bubble Editor Modal Events
    document.getElementById("btn-edit-active-dialogue")?.addEventListener("click", () => this.openBubbleEditor());
    document.getElementById("btn-close-bubble-editor")?.addEventListener("click", () => this.closeBubbleEditor());
    document.getElementById("btn-cancel-bubble-edit")?.addEventListener("click", () => this.closeBubbleEditor());
    document.getElementById("btn-save-bubble-edit")?.addEventListener("click", () => this.saveBubbleEdit());
    document.getElementById("btn-delete-bubble")?.addEventListener("click", () => this.deleteCurrentBubble());
  }

  // =========================================================================
  // API Calls
  // =========================================================================

  async fetchVoices() {
    try {
      const res = await fetch("/api/voices");
      this.voices = await res.json();
    } catch (e) {
      console.error("Failed to fetch voices:", e);
    }
  }

  async fetchSeriesList() {
    try {
      const res = await fetch("/api/series");
      this.seriesList = await res.json();
      if (!this.seriesSelect) return;

      this.seriesSelect.innerHTML = "";
      let activeFound = false;
      const seenSeriesKeys = new Set();

      this.seriesList.forEach((s) => {
        const key = s.slug || s.url;
        if (!key || seenSeriesKeys.has(key)) return;
        seenSeriesKeys.add(key);

        const opt = document.createElement("option");
        opt.value = s.url || s.slug;
        opt.textContent = s.title || (s.slug ? s.slug.replace(/_/g, " ") : "Manga");
        if (s.is_active) {
          opt.selected = true;
          this.currentSeriesUrl = s.url;
          this.currentSeriesTitle = s.title;
          this.currentSeriesSlug = s.slug;
          activeFound = true;
        }
        this.seriesSelect.appendChild(opt);
      });

      if (!activeFound && this.seriesList.length > 0) {
        this.currentSeriesUrl = this.seriesList[0].url;
        this.currentSeriesTitle = this.seriesList[0].title;
        this.currentSeriesSlug = this.seriesList[0].slug;
      }

      if (this.currentSeriesTitle && this.brandTitle) {
        this.brandTitle.textContent = this.currentSeriesTitle.toUpperCase();
        this.brandTitle.title = this.currentSeriesTitle;
        document.title = `${this.currentSeriesTitle} - Motion Manga AI`;
      }
    } catch (e) {
      console.error("Failed to fetch series list:", e);
    }
  }

  async switchSeries(urlOrSlug) {
    if (!urlOrSlug) return;
    this.pause();
    try {
      const res = await fetch("/api/series/select", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: urlOrSlug })
      });
      const data = await res.json();
      const series = data.series || {};
      this.currentSeriesUrl = series.url || urlOrSlug;
      this.currentSeriesTitle = series.title || "";
      this.currentSeriesSlug = series.slug || "";

      if (this.seriesSelect) {
        this.seriesSelect.value = series.url || series.slug;
      }

      if (this.brandTitle && series.title) {
        this.brandTitle.textContent = series.title.toUpperCase();
        this.brandTitle.title = series.title;
        document.title = `${series.title} - Motion Manga AI`;
      }

      await this.fetchCharacters();
      await this.fetchChapters();
    } catch (e) {
      console.error("Failed to switch series:", e);
    }
  }

  async fetchCharacters() {
    try {
      const query = this.currentSeriesSlug ? `?series_slug=${encodeURIComponent(this.currentSeriesSlug)}` : "";
      const res = await fetch(`/api/characters${query}`);
      this.characters = await res.json();
    } catch (e) {
      console.error("Failed to fetch characters:", e);
    }
  }

  async fetchChapters() {
    try {
      const query = this.currentSeriesUrl ? `?url=${encodeURIComponent(this.currentSeriesUrl)}` : "";
      const res = await fetch(`/api/chapters${query}`);
      const data = await res.json();
      this.chapters = data.chapters || [];

      if (data.manga_title) {
        this.currentSeriesTitle = data.manga_title;
        if (this.brandTitle) {
          this.brandTitle.textContent = data.manga_title.toUpperCase();
          document.title = `${data.manga_title} - Motion Manga AI`;
        }
      }

      this.chapterSelect.innerHTML = "";
      const seenChapterSlugs = new Set();
      const uniqueChapters = [];

      (data.chapters || []).forEach((ch) => {
        if (!ch.slug || seenChapterSlugs.has(ch.slug)) return;
        seenChapterSlugs.add(ch.slug);
        uniqueChapters.push(ch);

        const opt = document.createElement("option");
        opt.value = ch.slug;
        opt.textContent = `${ch.title} ${ch.is_downloaded ? "✓" : "(Cloud)"}`;
        this.chapterSelect.appendChild(opt);
      });
      this.chapters = uniqueChapters;

      // Update crawler drawer chapters if method exists
      if (typeof this.renderCrawlerChaptersList === "function") {
        this.renderCrawlerChaptersList();
      }

      // Default to first downloaded chapter or first chapter
      const firstDownloaded = this.chapters.find((c) => c.is_downloaded) || this.chapters[0];
      if (firstDownloaded) {
        this.chapterSelect.value = firstDownloaded.slug;
        await this.loadChapter(firstDownloaded.slug);
      }
    } catch (e) {
      console.error("Failed to fetch chapters:", e);
    }
  }

  async loadChapter(slug) {
    this.currentChapterSlug = slug;
    this.pause();

    try {
      // Check if chapter is downloaded locally, otherwise download
      const targetCh = this.chapters.find((c) => c.slug === slug);
      if (targetCh && !targetCh.is_downloaded) {
        this.subtitleText.textContent = `Downloading ${targetCh.title} pages & synthesizing Kokoro speech...`;
        if (window.downloadProgressManager) {
          window.downloadProgressManager.showAndPoll(targetCh.title, "Downloading pages & generating Kokoro TTS voices...");
        }
        await fetch(`/api/chapters/${slug}/download`, { method: "POST" });
        targetCh.is_downloaded = true;
      }

      const res = await fetch(`/api/chapters/${slug}`);
      this.currentChapterData = await res.json();
      this.timeline = this.currentChapterData.timeline || [];

      // Auto-detect reading direction from series/chapter metadata
      if (this.currentChapterData.reading_direction) {
        this.setReadingDirection(this.currentChapterData.reading_direction, false);
      }

      // Ensure first page image is immediately loaded into cinema viewer
      if (this.currentChapterData.pages && this.currentChapterData.pages.length > 0 && this.cinemaImg) {
        this.cinemaImg.src = this.currentChapterData.pages[0].rel_path;
      }

      // Render Scroll View
      this.renderScrollView();

      // Setup Cinema Motion timeline
      this.setupTimelineMarkers();
      this.jumpToDialogue(0);

      // Silently prefetch upcoming chapter in background
      this.prefetchNextChapter(slug);

      const chTitle = targetCh ? targetCh.title : slug;
      if (this.chapterActionsCurrentTitle) {
        this.chapterActionsCurrentTitle.textContent = chTitle;
      }
      if (this.chapterActionsStatus) {
        this.chapterActionsStatus.textContent = targetCh && targetCh.is_downloaded ? "Downloaded ✓" : "Cloud (Stream)";
      }
      window.showToast(`Loaded ${chTitle} (${this.timeline.length} panels)`, "success", 2500);

    } catch (e) {
      console.error("Failed to load chapter:", e);
      this.subtitleText.textContent = `Error loading chapter. Click Crawler Queue to download.`;
      window.showToast(`Failed to load chapter: ${e.message}`, "error", 4000);
    }
  }

  promptDeleteChapter(slug) {
    this.pendingDeleteSlug = slug;
    const targetCh = this.chapters.find((c) => c.slug === slug);
    const title = targetCh ? targetCh.title : slug;
    if (this.deleteChapterModalDesc) {
      this.deleteChapterModalDesc.textContent = `Are you sure you want to remove "${title}" from disk?`;
    }
    if (this.modalChapterDelete) {
      this.modalChapterDelete.classList.add("open");
    }
  }

  closeDeleteModal() {
    if (this.modalChapterDelete) {
      this.modalChapterDelete.classList.remove("open");
    }
    this.pendingDeleteSlug = null;
  }

  async deleteChapter(slug) {
    this.closeDeleteModal();
    const targetCh = this.chapters.find((c) => c.slug === slug);
    const title = targetCh ? targetCh.title : slug;

    try {
      window.showToast(`Removing "${title}" from disk...`, "info", 2000);
      const res = await fetch(`/api/chapters/${slug}/delete`, { method: "POST" });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Server error (${res.status})`);
      }

      // Update local state
      if (targetCh) {
        targetCh.is_downloaded = false;
        targetCh.has_timeline = false;
      }

      // Refresh chapter select dropdown
      if (this.chapterSelect) {
        const opt = Array.from(this.chapterSelect.options).find((o) => o.value === slug);
        if (opt) {
          opt.textContent = `${targetCh ? targetCh.title : slug} (Cloud)`;
        }
      }

      // Re-render crawler drawer if open
      if (typeof this.renderCrawlerChaptersList === "function") {
        this.renderCrawlerChaptersList();
      }

      window.showToast(`Removed "${title}" successfully`, "success", 3000);

      // If deleted chapter was currently active, switch to next downloaded or first
      if (this.currentChapterSlug === slug) {
        const nextDownloaded = this.chapters.find((c) => c.is_downloaded && c.slug !== slug);
        if (nextDownloaded) {
          this.chapterSelect.value = nextDownloaded.slug;
          await this.loadChapter(nextDownloaded.slug);
        } else {
          // No other downloaded chapter
          this.currentChapterData = null;
          this.timeline = [];
          if (this.cinemaImg) this.cinemaImg.src = "";
          if (this.bubblesOverlay) this.bubblesOverlay.innerHTML = "";
          if (this.subtitleText) this.subtitleText.textContent = `Chapter removed. Select another chapter or click Crawler Queue to download.`;
          if (this.chapterActionsStatus) this.chapterActionsStatus.textContent = "Removed";
        }
      }

      // Refresh dashboard in background
      if (typeof window.loadDashboard === "function") {
        window.loadDashboard();
      }
    } catch (err) {
      console.error("Delete chapter error:", err);
      window.showToast(`Failed to remove chapter: ${err.message}`, "error", 4000);
    }
  }

  async resyncChapter(slug, { images = true, timeline = true, audio = true } = {}) {
    const targetCh = this.chapters.find((c) => c.slug === slug);
    const title = targetCh ? targetCh.title : slug;

    const parts = [];
    if (images) parts.push("images");
    if (timeline) parts.push("OCR");
    if (audio) parts.push("Kokoro TTS");
    const label = parts.join(" + ");

    try {
      window.showToast(`Resyncing ${label} for "${title}"...`, "info", 3000);
      if (window.downloadProgressManager) {
        window.downloadProgressManager.showAndPoll(title, `Resyncing ${label} for "${title}"...`);
      }

      const res = await fetch(`/api/chapters/${slug}/resync`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          resync_images: images,
          resync_timeline: timeline,
          resync_audio: audio
        })
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Server error (${res.status})`);
      }

      if (targetCh) {
        targetCh.is_downloaded = true;
        targetCh.has_timeline = true;
      }

      if (this.chapterSelect) {
        const opt = Array.from(this.chapterSelect.options).find((o) => o.value === slug);
        if (opt) {
          opt.textContent = `${targetCh ? targetCh.title : slug} ✓`;
        }
      }

      if (typeof this.renderCrawlerChaptersList === "function") {
        this.renderCrawlerChaptersList();
      }

      window.showToast(`Resynced "${title}" successfully!`, "success", 3000);

      // Reload if this is the active chapter
      if (this.currentChapterSlug === slug) {
        await this.loadChapter(slug);
      }

      // Refresh dashboard in background
      if (typeof window.loadDashboard === "function") {
        window.loadDashboard();
      }
    } catch (err) {
      console.error("Resync chapter error:", err);
      window.showToast(`Failed to resync chapter: ${err.message}`, "error", 4500);
    }
  }

  // =========================================================================
  // Cinema Motion Mode Engine
  // =========================================================================

  setupTimelineMarkers() {
    this.timelineMarkers.innerHTML = "";
    if (!this.timeline || this.timeline.length === 0) return;

    this.timeline.forEach((item, index) => {
      const marker = document.createElement("div");
      marker.className = "timeline-marker";
      marker.style.left = `${(index / (this.timeline.length - 1)) * 100}%`;
      marker.title = `${item.speaker}: ${item.text.slice(0, 30)}...`;
      marker.addEventListener("click", (e) => {
        e.stopPropagation();
        this.jumpToDialogue(index);
      });
      this.timelineMarkers.appendChild(marker);
    });
  }

  isCreditsItem(item) {
    if (!item) return false;
    if (item.text_type === "credits" || item.text_type === "meta") return true;
    const txt = (item.text || "").toUpperCase();
    if (txt.includes("ORIGINAL:") || txt.includes("MANGA:") || txt.includes("CHARACTERDRAFT:") || txt.includes("CHARACTER DRAFT:")) return true;
    if (txt.includes("DISCORD.GG") || txt.includes("PATREON.COM") || txt.includes("TRANSLATED BY") || txt.includes("SCANLATION")) return true;
    return false;
  }

  jumpToDialogue(index) {
    if (!this.timeline || index < 0 || index >= this.timeline.length) return;

    // Automatically skip scanlation credits and splash metadata panels
    if (this.isCreditsItem(this.timeline[index])) {
      if (index < this.timeline.length - 1) {
        this.jumpToDialogue(index + 1);
        return;
      }
    }

    this.currentDialogueIndex = index;
    const item = this.timeline[index];

    // Update Progress Slider
    const pct = ((index + 1) / this.timeline.length) * 100;
    this.timelineFill.style.width = `${pct}%`;
    this.timeCounter.textContent = `Panel ${index + 1} / ${this.timeline.length}`;

    // Update Page Image
    let targetPage = null;
    if (this.currentChapterData && this.currentChapterData.pages) {
      targetPage = this.currentChapterData.pages.find((p) => p.index === item.page_index) || this.currentChapterData.pages[0];
    }
    if (targetPage && targetPage.rel_path && this.cinemaImg) {
      const fullUrl = targetPage.rel_path.startsWith("http") ? targetPage.rel_path : window.location.origin + targetPage.rel_path;
      if (this.cinemaImg.src !== fullUrl) {
        this.cinemaImg.onload = () => {
          const curItem = this.timeline[this.currentDialogueIndex];
          if (curItem) {
            this.applyCameraMotion(curItem);
            if (this.rackFocusEnabled) this.applyRackFocus(curItem);
          }
        };
        this.cinemaImg.src = targetPage.rel_path;
        if (window.audioManager) {
          window.audioManager.playPageTurn();
        }
        
        // Enhance with AI Colorization & Depth
        this.processPageVisuals(targetPage.rel_path);
      }
    }

    // Update Speaker Profile & Emotion Badge
    const speakerData = this.characters[item.speaker] || {};
    const emo = item.emotion ? `<span class="emotion-badge emotion-${item.emotion}">${item.emotion}</span>` : "";
    this.speakerName.innerHTML = `${item.speaker}${emo}`;
    const desc = speakerData.description || "Character";
    this.speakerRole.textContent = desc.split(/[.,;]/)[0] || desc;
    this.speakerRole.title = desc;
    this.speakerAvatar.textContent = item.speaker.slice(0, 2).toUpperCase();
    this.speakerAvatar.style.background = speakerData.color || "linear-gradient(135deg, #2563eb, #3b82f6)";

    // Update Speaker Attribution Confidence
    if (this.speakerConfidenceBadge) {
      if (item.speaker_confidence !== undefined && item.speaker !== "Narrator") {
        const pct = Math.round((item.speaker_confidence || 0.9) * 100);
        this.speakerConfidenceBadge.textContent = `${pct}% Conf`;
        this.speakerConfidenceBadge.title = `AI Attribution: ${item.speaker_method || 'context'}`;
        this.speakerConfidenceBadge.style.display = "inline-flex";
      } else {
        this.speakerConfidenceBadge.style.display = "none";
      }
    }

    // Update Phase 3 Emotion & Intensity Badge
    if (this.speakerEmotionBadge) {
      const activeEmo = (item.emotion || "").toLowerCase();
      if (activeEmo && activeEmo !== "neutral") {
        const emoIcons = {
          "anger": "🔥",
          "shock": "⚡",
          "fear": "😨",
          "joy": "✨",
          "sadness": "💧",
          "determination": "🛡️",
          "whispering": "🤫",
          "shouting": "📢",
          "narration": "📖"
        };
        const icon = emoIcons[activeEmo] || "🎭";
        const intenText = item.intensity !== undefined ? ` (${Math.round(item.intensity * 100)}%)` : "";
        this.speakerEmotionBadge.textContent = `${icon} ${activeEmo.charAt(0).toUpperCase() + activeEmo.slice(1)}${intenText}`;
        this.speakerEmotionBadge.className = `speaker-emotion-badge emotion-${activeEmo}`;
        this.speakerEmotionBadge.style.display = "inline-flex";
      } else {
        this.speakerEmotionBadge.style.display = "none";
      }
    }

    // Update Phase 4 Scene Mood Badge
    if (this.sceneMoodBadge) {
      const activeScene = (item.scene || (item.director_cut && item.director_cut.scene) || "royal_hall").toLowerCase();
      const sceneIcons = {
        "battle": "⚔️",
        "church": "⛪",
        "forest": "🌲",
        "dungeon": "🕯️",
        "royal_hall": "🏛️",
        "slice_of_life": "☕"
      };
      const icon = sceneIcons[activeScene] || "🎬";
      const sceneName = activeScene.replace(/_/g, " ").replace(/\b\w/g, l => l.toUpperCase());
      this.sceneMoodBadge.textContent = `${icon} ${sceneName}`;
      this.sceneMoodBadge.className = `scene-mood-badge scene-${activeScene}`;
      this.sceneMoodBadge.style.display = "inline-flex";
    }

    // Update Phase 6 Favorite Star on Speaker Card
    const btnFavSpeaker = document.getElementById("btn-favorite-active-speaker");
    if (btnFavSpeaker) {
      const activeChar = item.speaker || "Narrator";
      const isFav = this.preferences && Array.isArray(this.preferences.favorite_characters) && this.preferences.favorite_characters.includes(activeChar);
      btnFavSpeaker.classList.toggle("is-favorite", isFav);
      const starSpan = btnFavSpeaker.querySelector(".star-icon");
      if (starSpan) starSpan.textContent = isFav ? "★" : "☆";
      btnFavSpeaker.title = isFav ? `Remove ${activeChar} from favorites` : `Add ${activeChar} to favorites (Personalized Reading)`;
    }

    // Update Subtitles (with safe HTML escaping & quote de-duplication)
    let rawText = (item.text || "").trim();
    // Normalize doubled quotes at boundaries (e.g. ""word"" -> "word")
    rawText = rawText.replace(/^""(.*)""$/, '"$1"');
    if (rawText.startsWith('"') && rawText.endsWith('"') && rawText.length >= 2) {
      rawText = rawText.slice(1, -1).trim();
    }
    const escText = this.escapeHtml(rawText);

    // Phase 6 AI Narrator Mode Subtitles
    const narratorFramingEl = document.getElementById("narrator-framing-text");
    const narratorMode = (this.preferences && this.preferences.narrator_mode) || "subtitles_only";

    if (narratorMode === "off" || (item.speaker && item.speaker.toLowerCase() === "narrator")) {
      if (narratorFramingEl) narratorFramingEl.classList.add("hidden");
      this.subtitleText.innerHTML = `"${escText}"`;
    } else {
      // Subtitles only or full audio: render cinematic narrative framing
      let framing = "";
      if (item.narrator_framing) {
        framing = item.narrator_framing;
      } else {
        const activeScene = (item.scene || (item.director_cut && item.director_cut.scene) || "royal_hall").toLowerCase();
        const activeSpeaker = this.escapeHtml(item.speaker || "The character");
        const activeEmo = (item.emotion || "neutral").toLowerCase();
        if (activeScene === "royal_hall" && activeEmo === "anger") {
          framing = `${activeSpeaker}'s voice echoed coldly through the gilded hall.`;
        } else if (activeScene === "battle") {
          framing = `Amidst the clash of steel, ${activeSpeaker} shouted with fierce resolve:`;
        } else if (activeScene === "church") {
          framing = `Before the sacred altar, ${activeSpeaker} whispered with solemn reverence:`;
        } else if (activeScene === "dungeon") {
          framing = `In the damp subterranean gloom, ${activeSpeaker}'s voice resonated:`;
        } else if (activeScene === "forest") {
          framing = `Beneath the quiet forest canopy, ${activeSpeaker} noted:`;
        } else if (activeEmo === "anger") {
          framing = `${activeSpeaker} grit their teeth and demanded:`;
        } else if (activeEmo === "fear") {
          framing = `${activeSpeaker}'s voice trembled with dread:`;
        } else if (activeEmo === "joy") {
          framing = `With a bright and cheerful smile, ${activeSpeaker} exclaimed:`;
        } else {
          framing = `${activeSpeaker} paused, speaking with calm composure:`;
        }
      }
      if (narratorFramingEl) {
        narratorFramingEl.textContent = framing;
        narratorFramingEl.classList.remove("hidden");
      }
      this.subtitleText.innerHTML = `"${escText}"`;
    }

    // Render Speech Bubble Highlight Box
    this.renderBubbleOverlay(item);

    // Apply Dynamic Focus Blur (Rack Focus)
    this.applyRackFocus(item);

    // Update OCR Confidence Heatmap if visible
    if (this.showHeatmap) {
      this.renderConfidenceHeatmap();
    }

    // Apply Camera Trajectory & Ken Burns
    this.applyCameraMotion(item);

    // Scene Classification & Ambience Update
    if (window.audioManager) {
      const mood = item.music_mood || (item.director_cut && item.director_cut.music_mood);
      if (mood) {
        window.audioManager.setMusicMood(mood);
      } else {
        window.audioManager.classifySceneFromText(item.text);
      }
    }

    // Roadmap Section 17 Voice-Synchronized Camera Motion:
    // Move Camera -> Dynamic Settle (settle_time_ms) -> Start Dialogue
    const settleMs = (item.camera && item.camera.settle_time_ms) || (item.director_cut && item.director_cut.settle_time_ms) || 250;
    if (this.voiceSettleTimeout) clearTimeout(this.voiceSettleTimeout);
    if (this.isPlaying) {
      this.voiceSettleTimeout = setTimeout(() => {
        if (this.isPlaying && this.currentDialogueIndex === index) {
          this.playDialogueAudio(item);
        }
      }, settleMs);
    }
  }

  applyRackFocus(item) {
    if (!this.rackFocusOverlay || !this.stage) return;
    if (!this.rackFocusEnabled || (this.currentMode !== "cinema" && this.currentMode !== "audiobook") || !item) {
      this.stage.classList.remove("rack-focus-active");
      this.rackFocusOverlay.innerHTML = "";
      return;
    }

    const bbox = item.bbox || item.panel_bbox;
    const pbox = item.panel_bbox || bbox;
    if (!bbox && !pbox) {
      this.stage.classList.remove("rack-focus-active");
      this.rackFocusOverlay.innerHTML = "";
      return;
    }

    // Combine both panel and dialogue bubble to ensure text and artwork are never clipped
    const minX = Math.min(bbox[0], pbox[0]);
    const minY = Math.min(bbox[1], pbox[1]);
    const maxX = Math.max(bbox[0] + bbox[2], pbox[0] + pbox[2]);
    const maxY = Math.max(bbox[1] + bbox[3], pbox[1] + pbox[3]);

    // Generous breathing padding (5% width, 4% height) around the panel
    const padX = 0.05;
    const padY = 0.04;
    const x1 = Math.max(0, (minX - padX) * 100).toFixed(2);
    const y1 = Math.max(0, (minY - padY) * 100).toFixed(2);
    const x2 = Math.min(100, (maxX + padX) * 100).toFixed(2);
    const y2 = Math.min(100, (maxY + padY) * 100).toFixed(2);

    this.stage.classList.add("rack-focus-active");
    // Use evenodd fill-rule polygon to guarantee a clean hole cutout without blackouts
    this.rackFocusOverlay.innerHTML = `
      <div class="rack-focus-cutout" style="clip-path: polygon(evenodd, 0% 0%, 100% 0%, 100% 100%, 0% 100%, 0% 0%, ${x1}% ${y1}%, ${x2}% ${y1}%, ${x2}% ${y2}%, ${x1}% ${y2}%);"></div>
    `;
  }

  toggleRackFocus() {
    this.rackFocusEnabled = !this.rackFocusEnabled;
    localStorage.setItem("manga_rack_focus", this.rackFocusEnabled ? "true" : "false");
    if (this.btnToggleFocus) {
      this.btnToggleFocus.classList.toggle("toggle-active", this.rackFocusEnabled);
    }
    const item = this.timeline[this.currentDialogueIndex];
    if (item) this.applyRackFocus(item);
    window.showToast(this.rackFocusEnabled ? "Rack Focus enabled" : "Rack Focus disabled", "info", 2000);
  }

  toggleConfidenceHeatmap() {
    this.showHeatmap = !this.showHeatmap;
    if (this.btnToggleHeatmap) {
      this.btnToggleHeatmap.classList.toggle("toggle-active", this.showHeatmap);
    }
    if (this.heatmapOverlay) {
      this.heatmapOverlay.classList.toggle("hidden", !this.showHeatmap);
    }
    if (this.showHeatmap) {
      this.renderConfidenceHeatmap();
    }
  }

  renderConfidenceHeatmap() {
    if (!this.heatmapOverlay || !this.showHeatmap) return;
    this.heatmapOverlay.innerHTML = "";
    const currentItem = this.timeline[this.currentDialogueIndex];
    if (!currentItem) return;

    const pageItems = this.timeline.filter((d) => d.page_index === currentItem.page_index);
    pageItems.forEach((it) => {
      if (!it.bbox) return;
      const [bx, by, bw, bh] = it.bbox;
      const box = document.createElement("div");
      box.className = "heatmap-box";
      box.style.left = `${bx * 100}%`;
      box.style.top = `${by * 100}%`;
      box.style.width = `${bw * 100}%`;
      box.style.height = `${bh * 100}%`;
      const color = it.confidence_color || "#10b981";
      box.style.borderColor = color;

      const badge = document.createElement("span");
      badge.className = "heatmap-badge";
      badge.style.background = color;
      const scorePct = Math.round((it.confidence || 0.95) * 100);
      badge.textContent = `${scorePct}% (${it.text_type || "dialogue"})`;

      box.appendChild(badge);
      this.heatmapOverlay.appendChild(box);
    });
  }

  renderBubbleOverlay(item) {
    this.bubblesOverlay.innerHTML = "";
    // User preference: Do not show bounding boxes on Cinema mode
    if (this.currentMode === "cinema") return;
    if (!item.bbox) return;

    const [bx, by, bw, bh] = item.bbox;
    const box = document.createElement("div");
    box.className = "bubble-highlight active-bubble";
    box.style.left = `${bx * 100}%`;
    box.style.top = `${by * 100}%`;
    box.style.width = `${bw * 100}%`;
    box.style.height = `${bh * 100}%`;

    const charColor = (this.characters[item.speaker] || {}).color || "#3b82f6";
    box.style.borderColor = charColor;
    box.style.boxShadow = `0 0 24px ${charColor}88, inset 0 0 12px ${charColor}44`;

    this.bubblesOverlay.appendChild(box);
  }

  applyCameraMotion(item) {
    if (!this.mangaPageLayer) return;

    if (!this.motionFXEnabled || !item || !item.camera) {
      const zoom = this.manualZoomLevel || 1.0;
      this.mangaPageLayer.style.transform = `translate3d(0, 0, 0) scale(${zoom})`;
      return;
    }

    const cam = item.camera.start;
    const manualZoom = this.manualZoomLevel || 1.0;

    // Scale calculation: capped comfortably between 1.05 and 1.85 to avoid edge overflow
    const scale = Math.max(1.0, Math.min(1.85, (cam.scale || 1.35) * manualZoom));

    // Get true rendered dimensions of the manga page image
    const imgEl = this.cinemaImg;
    const imgW = imgEl && imgEl.offsetWidth > 50 ? imgEl.offsetWidth : (imgEl && imgEl.naturalWidth ? Math.min(800, imgEl.naturalWidth) : 760);
    const imgH = imgEl && imgEl.offsetHeight > 50 ? imgEl.offsetHeight : (imgEl && imgEl.naturalHeight ? Math.min(1150, imgEl.naturalHeight) : 1100);

    // Get active viewport dimensions
    const vpW = this.cameraRig ? this.cameraRig.clientWidth : window.innerWidth;
    const vpH = this.cameraRig ? this.cameraRig.clientHeight : (window.innerHeight - 64);

    // Extract dialogue bubble and panel bounding coordinates
    const bbox = item.bbox || [0.2, 0.2, 0.6, 0.2];
    const pbox = item.panel_bbox || bbox;
    const [bx, by, bw, bh] = bbox;
    const [px, py, pw, ph] = pbox;

    // Calculate focal center: blend dialogue bubble position with panel center
    // When reading in the lower portion of the page (by > 0.60), weight the dialogue bubble heavily
    const bubbleWeight = by > 0.60 ? 0.75 : 0.60;
    const focusX = (bx + bw / 2.0) * bubbleWeight + (cam.center_x || (px + pw / 2.0)) * (1.0 - bubbleWeight);
    const focusY = (by + bh / 2.0) * bubbleWeight + (cam.center_y || (py + ph / 2.0)) * (1.0 - bubbleWeight);

    // Dynamic measurement of bottom HUD elements (subtitles bar + playback controls)
    let hudHeight = 190;
    const spkHud = document.querySelector(".speaker-overlay-hud");
    const playHud = document.querySelector(".playback-hud");
    if (this.cameraRig && spkHud && playHud) {
      const rigRect = this.cameraRig.getBoundingClientRect();
      const spkRect = spkHud.getBoundingClientRect();
      if (rigRect.bottom > spkRect.top) {
        hudHeight = Math.max(160, Math.min(260, rigRect.bottom - spkRect.top + 16));
      }
    }

    // Target vertical center: middle of the clear viewing zone above the bottom HUD
    const topMargin = 28;
    const bottomClearance = hudHeight + 14;
    const safeCenterY = (-vpH / 2 + topMargin + (vpH / 2 - bottomClearance)) / 2;

    // Base translations using exact element dimensions
    // Formula: X_screen = tx + (focusX - 0.5) * imgW * scale = 0 => tx = (0.5 - focusX) * imgW * scale
    let tx = (0.5 - focusX) * imgW * scale;
    let ty = safeCenterY + (0.5 - focusY) * imgH * scale;

    // -------------------------------------------------------------
    // CLAMPING 1: Prevent bottom items/page from hiding behind HUD
    // -------------------------------------------------------------
    const bottomEdgeNorm = Math.min(1.0, Math.max(by + bh, py + ph));
    const bottomEdgeScreenY = ty + (bottomEdgeNorm - 0.5) * imgH * scale;
    const maxAllowedBottomY = (vpH / 2) - bottomClearance;

    if (bottomEdgeScreenY > maxAllowedBottomY) {
      // Lift the page upwards so the bottom panel and dialogue bubble are completely above the HUD
      ty -= (bottomEdgeScreenY - maxAllowedBottomY);
    }

    // If reading near the bottom of the page (by > 0.75), ensure the entire bottom of the manga page is visible
    if (by > 0.75) {
      const pageBottomScreenY = ty + (1.0 - 0.5) * imgH * scale;
      if (pageBottomScreenY > maxAllowedBottomY) {
        ty -= (pageBottomScreenY - maxAllowedBottomY);
      }
    }

    // -------------------------------------------------------------
    // CLAMPING 2: Prevent top edge from unnecessarily clipping off-screen
    // -------------------------------------------------------------
    const topEdgeNorm = Math.max(0.0, Math.min(by, py));
    const topEdgeScreenY = ty + (topEdgeNorm - 0.5) * imgH * scale;
    const minAllowedTopY = -vpH / 2 + topMargin;

    if (topEdgeScreenY < minAllowedTopY && (by + bh) <= 0.65) {
      ty += (minAllowedTopY - topEdgeScreenY);
    }

    // -------------------------------------------------------------
    // CLAMPING 3: Prevent left and right items from clipping off-screen
    // -------------------------------------------------------------
    const leftEdgeNorm = Math.max(0.0, Math.min(bx, px));
    const rightEdgeNorm = Math.min(1.0, Math.max(bx + bw, px + pw));
    const leftMargin = 28;
    const rightMargin = 28;

    const leftEdgeScreenX = tx + (leftEdgeNorm - 0.5) * imgW * scale;
    const minAllowedLeftX = -vpW / 2 + leftMargin;
    if (leftEdgeScreenX < minAllowedLeftX) {
      // Shift right to bring left panel/bubble into full view
      tx += (minAllowedLeftX - leftEdgeScreenX);
    }

    const rightEdgeScreenX = tx + (rightEdgeNorm - 0.5) * imgW * scale;
    const maxAllowedRightX = vpW / 2 - rightMargin;
    if (rightEdgeScreenX > maxAllowedRightX) {
      // Shift left to bring right panel/bubble into full view
      tx -= (rightEdgeScreenX - maxAllowedRightX);
    }

    // Round values to eliminate blur from subpixel rasterization
    tx = Math.round(tx);
    ty = Math.round(ty);

    // Apply Director AI Camera Movement Class
    const cameraStyle = (item.camera && item.camera.camera_style) || (item.director_cut && item.director_cut.camera_style) || "slow_pan";
    const camClasses = ["cam-style-fast-zoom", "cam-style-slow-pan", "cam-style-dramatic-dolly", "cam-style-whip-pan", "cam-style-establishing"];
    camClasses.forEach((c) => this.mangaPageLayer.classList.remove(c));
    this.mangaPageLayer.classList.add(`cam-style-${cameraStyle}`);

    // Apply smooth cinematic transformation
    this.mangaPageLayer.style.transform = `translate3d(${tx}px, ${ty}px, 0) scale(${scale.toFixed(3)})`;

    // Action Screen Shake if triggered
    const shakeIntensity = (item.camera && item.camera.shake) || (item.director_cut && item.director_cut.shake_intensity) || 0;
    const shakeDuration = (item.camera && item.camera.shake_duration_ms) || (item.director_cut && item.director_cut.shake_duration_ms) || 400;
    if (shakeIntensity > 0) {
      this.cameraRig.classList.add("shaking");
      setTimeout(() => this.cameraRig.classList.remove("shaking"), shakeDuration);
    }
  }

  playDialogueAudio(item) {
    // Dynamic Sound Effects and Visual Comic Effects Dispatch
    if (window.audioManager && !this.isMuted) {
      const text = (item.text || "").toLowerCase();
      const speaker = item.speaker || "";
      const [cx, cy] = item.panel_bbox
        ? [item.panel_bbox[0] + item.panel_bbox[2] / 2, item.panel_bbox[1] + item.panel_bbox[3] / 2]
        : [0.5, 0.5];

      // Generic SFX detection
      if (text.includes("sword") || text.includes("blade") || text.includes("slash") || text.includes("cut") || text.includes("strike") || text.includes("slice")) {
        window.audioManager.playSwordClash();
        if (window.parallaxVFX) {
          window.parallaxVFX.setVFXMode("speedlines", cx, cy);
          window.parallaxVFX.triggerComicSFX("*SLASH!*", cx, cy - 0.08, "#60a5fa");
        }
      } else if (text.includes("explosion") || text.includes("boom") || text.includes("blast") || text.includes("burst") || text.includes("roar")) {
        window.audioManager.playExplosion();
        if (window.parallaxVFX) {
          window.parallaxVFX.setVFXMode("speedlines", cx, cy);
          window.parallaxVFX.triggerComicSFX("*BOOM!*", cx, cy - 0.08, "#ef4444");
        }
      } else if (text.includes("whoosh") || text.includes("dash") || text.includes("dodge") || text.includes("jump") || text.includes("leap") || text.includes("swift")) {
        window.audioManager.playWhoosh();
        if (window.parallaxVFX) {
          window.parallaxVFX.setVFXMode("speedlines", cx, cy);
          window.parallaxVFX.triggerComicSFX("*WHOOSH!*", cx, cy - 0.08, "#38bdf8");
        }
      } else if (text.includes("magic") || text.includes("sparkle") || text.includes("aura") || text.includes("mana") || text.includes("enchant")) {
        window.audioManager.playMagicSparkle();
        if (window.parallaxVFX) {
          window.parallaxVFX.setVFXMode("divine", cx, cy);
          window.parallaxVFX.triggerComicSFX("*SHIMMER!*", cx, cy - 0.08, "#a855f7");
        }
      } else if (text.includes("heart") || text.includes("pulse") || text.includes("fear") || text.includes("terror") || text.includes("dread")) {
        window.audioManager.playHeartbeat();
        if (window.parallaxVFX) {
          window.parallaxVFX.triggerComicSFX("*DOKI DOKI*", cx, cy - 0.08, "#ec4899");
        }
      } else if (text.includes("heavy knight") || text.includes("shield") || text.includes("defense") || text.includes("block") || text.includes("guard") || text.includes("barrier") || text.includes("armor")) {
        window.audioManager.playShieldSlam();
        if (window.parallaxVFX) {
          window.parallaxVFX.setVFXMode("shield", cx, cy);
          window.parallaxVFX.triggerComicSFX("*BLOCK!*", cx, cy - 0.08, "#38bdf8");
        }
      } else if (speaker === "Priest" || text.includes("divine") || text.includes("altar") || text.includes("blessing") || text.includes("light") || text.includes("spell") || text.includes("heal")) {
        window.audioManager.playDivineChime();
        if (window.parallaxVFX) {
          window.parallaxVFX.setVFXMode("divine", cx, cy);
          window.parallaxVFX.triggerComicSFX("*DIVINE LIGHT!*", cx, cy - 0.08, "#fbbf24");
        }
      } else if (speaker === "Lord Edvan" || text.includes("!") || text.includes("impossible") || text.includes("exile") || text.includes("what?!") || text.includes("bastard") || text.includes("die!")) {
        window.audioManager.playActionHit();
        if (window.parallaxVFX) {
          window.parallaxVFX.setVFXMode("speedlines", cx, cy);
          const sfxWord = text.includes("impossible") ? "*IMPOSSIBLE!*" : (text.includes("disgrace") ? "*DISGRACE!*" : "*IMPACT!*");
          window.parallaxVFX.triggerComicSFX(sfxWord, cx, cy - 0.08, "#f87171");
        }
      } else if (text.includes("sad") || text.includes("cold") || text.includes("alone") || text.includes("sorrow") || text.includes("grief") || text.includes("tear") || text.includes("cry") || text.includes("lonely")) {
        if (window.parallaxVFX) window.parallaxVFX.setVFXMode("snow");
      } else if (text.includes("fire") || text.includes("burn") || text.includes("ash") || text.includes("rage") || text.includes("destroy") || text.includes("ruin") || text.includes("hell")) {
        if (window.parallaxVFX) window.parallaxVFX.setVFXMode("ash");
      } else if (text.includes("peace") || text.includes("quiet") || text.includes("calm") || text.includes("gentle") || text.includes("warm") || text.includes("soft") || text.includes("breeze")) {
        if (window.parallaxVFX) window.parallaxVFX.setVFXMode("dust");
      } else {
        if (window.parallaxVFX) window.parallaxVFX.setVFXMode("ambient");
      }

      // Phase 7: Dynamic Voice Reverb Activation
      if (window.audioManager.voiceReverbSend) {
        if (text.includes("church") || text.includes("dungeon") || text.includes("hall") || text.includes("cave") || text.includes("echo")) {
          window.audioManager.voiceReverbSend.gain.setValueAtTime(0.5, window.audioManager.ctx.currentTime);
        } else {
          window.audioManager.voiceReverbSend.gain.setValueAtTime(0.001, window.audioManager.ctx.currentTime);
        }
      }
    }

    if (!item.audio_url || this.isMuted) {
      // If muted or no audio, advance based on calculated duration
      setTimeout(() => {
        if (this.isPlaying) this.onAudioEnded();
      }, (item.audio_duration || 2.5) * 1000);
      return;
    }

    // Phase 7: Precision Camera Synchronization
    const duration = item.audio_duration || 2.5;
    if (this.cinemaImg) {
      // Apply the precise timing to the scale transform
      this.cinemaImg.style.transitionDuration = `${duration}s`;
      this.cinemaImg.style.transform = `scale(1.15) translate(0%, 0%)`;
    }

    this.audioPlayer.src = item.audio_url;
    this.audioPlayer.playbackRate = parseFloat(this.speedSelect.value);
    this.audioPlayer.play().catch((err) => {
      console.warn("Audio autoplay blocked, click anywhere to enable sound:", err);
    });
  }

  onAudioEnded() {
    if (!this.isPlaying) return;
    if (this.currentDialogueIndex < this.timeline.length - 1) {
      this.currentDialogueIndex++;
      this.jumpToDialogue(this.currentDialogueIndex);
    } else {
      this.togglePlayPause(); // Stop playback when chapter ends
      if (window.videoExportManager && window.videoExportManager.isRecording) {
        window.videoExportManager.stopRecording();
        document.getElementById("recording-indicator")?.classList.add("hidden");
      }
      // Chapter finished! Transition to next chapter
      this.advanceToNextChapter();
    }
  }

  startVideoExport() {
    if (!window.videoExportManager || !window.audioManager) {
      window.showToast("Export components not loaded.", "error");
      return;
    }
    
    // Reset to start of chapter
    this.jumpToDialogue(0);
    
    // Small delay to let images load before starting record & play
    setTimeout(() => {
      const destNode = window.audioManager.getMediaStreamDestination();
      // Pass null for canvas as videoExportManager automatically selects Pixi.js canvas if available
      const started = window.videoExportManager.startRecording(null, destNode);
      
      if (started) {
        const indicator = document.getElementById("recording-indicator");
        if (indicator) indicator.classList.remove("hidden");
        if (!this.isPlaying) {
          this.togglePlayPause();
        }
      }
    }, 1000);
  }

  togglePlayPause() {
    this.isPlaying = !this.isPlaying;
    this.iconPlay.classList.toggle("hidden", this.isPlaying);
    this.iconPause.classList.toggle("hidden", !this.isPlaying);

    if (this.isPlaying) {
      const item = this.timeline[this.currentDialogueIndex];
      if (item) this.playDialogueAudio(item);
    } else {
      this.audioPlayer.pause();
    }
  }

  pause() {
    this.isPlaying = false;
    this.iconPlay.classList.remove("hidden");
    this.iconPause.classList.add("hidden");
    this.audioPlayer.pause();
  }

  nextDialogue() {
    if (this.currentDialogueIndex < this.timeline.length - 1) {
      this.jumpToDialogue(this.currentDialogueIndex + 1);
    }
  }

  prevDialogue() {
    if (this.currentDialogueIndex > 0) {
      this.jumpToDialogue(this.currentDialogueIndex - 1);
    }
  }

  toggleMute() {
    this.isMuted = !this.isMuted;
    this.audioPlayer.muted = this.isMuted;
    this.btnMute.style.color = this.isMuted ? "var(--accent-red)" : "var(--text-muted)";
  }

  toggleFullscreen() {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen().catch((e) => console.warn("Fullscreen request error:", e));
    } else {
      if (document.exitFullscreen) document.exitFullscreen();
    }
  }

  advanceToNextChapter() {
    const currentIdx = this.chapters.findIndex((c) => c.slug === this.currentChapterSlug);
    if (currentIdx !== -1 && currentIdx < this.chapters.length - 1) {
      const nextCh = this.chapters[currentIdx + 1];
      this.chapterSelect.value = nextCh.slug;
      this.loadChapter(nextCh.slug);
    } else {
      this.pause();
      this.subtitleText.textContent = "Reached end of available chapters!";
    }
  }

  async prefetchNextChapter(currentSlug) {
    const idx = this.chapters.findIndex((c) => c.slug === currentSlug);
    if (idx !== -1 && idx < this.chapters.length - 1) {
      const nextCh = this.chapters[idx + 1];
      if (!nextCh.is_downloaded) {
        console.log(`[Prefetch] Silently caching next chapter: ${nextCh.title}`);
        fetch(`/api/chapters/${nextCh.slug}/download`, { method: "POST" })
          .then(() => { nextCh.is_downloaded = true; })
          .catch((e) => console.log("[Prefetch] Background download deferred:", e));
      }
    }
  }

  // =========================================================================
  // Seamless Scroll View (Continuous Webtoon)
  // =========================================================================

  renderScrollView() {
    this.scrollPagesContainer.innerHTML = "";
    if (!this.currentChapterData || !this.currentChapterData.pages) return;

    this.currentChapterData.pages.forEach((p) => {
      const card = document.createElement("div");
      card.className = "scroll-page-card";
      card.id = `scroll-page-${p.index}`;

      const img = document.createElement("img");
      img.className = "scroll-page-img";
      img.loading = "lazy";
      img.src = p.rel_path;
      img.alt = `Page ${p.index}`;

      const badge = document.createElement("div");
      badge.className = "scroll-page-badge";
      badge.textContent = `PAGE ${p.index} OF ${this.currentChapterData.pages.length}`;

      card.appendChild(img);
      card.appendChild(badge);

      // Overlay Clickable Dialogue Bubble Hotspots with Reading Order (①, ②...)
      const pageDialogues = (this.timeline || []).filter((d) => d.page_index === p.index);
      pageDialogues.forEach((dialogue, dIdx) => {
        if (!dialogue.bbox) return;
        const [bx, by, bw, bh] = dialogue.bbox;
        const hotspot = document.createElement("div");
        hotspot.className = "scroll-bubble-hotspot";
        hotspot.style.left = `${bx * 100}%`;
        hotspot.style.top = `${by * 100}%`;
        hotspot.style.width = `${Math.max(0.12, bw) * 100}%`;
        hotspot.style.height = `${Math.max(0.06, bh) * 100}%`;

        const charData = this.characters[dialogue.speaker] || {};
        const charColor = charData.color || "#3b82f6";
        hotspot.style.borderColor = charColor;

        // Reading Order Badge
        const orderBadge = document.createElement("span");
        orderBadge.className = "scroll-bubble-order";
        orderBadge.textContent = dIdx + 1;
        orderBadge.style.background = charColor;
        hotspot.appendChild(orderBadge);

        const tag = document.createElement("span");
        tag.className = "scroll-bubble-speaker-tag";
        tag.textContent = `🔊 ${dialogue.speaker}`;
        tag.style.background = charColor;
        hotspot.appendChild(tag);

        hotspot.addEventListener("click", (e) => {
          e.stopPropagation();
          this.playScrollBubbleAudio(dialogue, hotspot);
        });

        card.appendChild(hotspot);
      });

      this.scrollPagesContainer.appendChild(card);
    });

    // Add Chapter Completion & Navigation Footer
    const footer = document.createElement("div");
    footer.className = "scroll-footer-nav";

    const currentIdx = this.chapters.findIndex((c) => c.slug === this.currentChapterSlug);
    if (currentIdx < this.chapters.length - 1) {
      const nextCh = this.chapters[currentIdx + 1];
      const nextBtn = document.createElement("button");
      nextBtn.className = "scroll-footer-btn";
      nextBtn.textContent = `Continue to ${nextCh.title} →`;
      nextBtn.addEventListener("click", () => {
        this.chapterSelect.value = nextCh.slug;
        this.loadChapter(nextCh.slug);
        this.scrollView.scrollTo({ top: 0, behavior: "smooth" });
      });
      footer.appendChild(nextBtn);
    }

    const cinemaBtn = document.createElement("button");
    cinemaBtn.className = "action-btn";
    cinemaBtn.textContent = "Switch to Cinema Motion (Voiced)";
    cinemaBtn.addEventListener("click", () => this.switchMode("cinema"));
    footer.appendChild(cinemaBtn);

    this.scrollPagesContainer.appendChild(footer);
  }

  playScrollBubbleAudio(dialogue, hotspotEl = null) {
    this.lastScrollDialogueItem = dialogue;

    // Reset previous playing hotspots
    document.querySelectorAll(".scroll-bubble-hotspot.playing").forEach((el) => el.classList.remove("playing"));
    if (hotspotEl) hotspotEl.classList.add("playing");

    // Update Floating Mini-HUD
    if (this.scrollAudioHud) {
      this.scrollAudioHud.classList.remove("hidden");
      this.scrollHudName.textContent = dialogue.speaker;
      this.scrollHudText.textContent = `"${dialogue.text}"`;

      const charData = this.characters[dialogue.speaker] || {};
      this.scrollHudAvatar.textContent = (dialogue.speaker || "").slice(0, 2).toUpperCase();
      this.scrollHudAvatar.style.background = charData.color || "linear-gradient(135deg, #2563eb, #3b82f6)";
    }

    // Play dialogue audio with SFX
    this.playDialogueAudio(dialogue);

    // Remove hotspot highlight when audio ends
    const removeHighlight = () => {
      if (hotspotEl) hotspotEl.classList.remove("playing");
      this.audioPlayer.removeEventListener("ended", removeHighlight);
    };
    this.audioPlayer.addEventListener("ended", removeHighlight);
  }

  switchMode(mode) {
    this.currentMode = mode;
    this.btnModeCinema.classList.toggle("active", mode === "cinema");
    this.btnModeScroll.classList.toggle("active", mode === "scroll");
    if (this.btnModeAudiobook) {
      this.btnModeAudiobook.classList.toggle("active", mode === "audiobook");
    }

    const isCinemaStage = mode === "cinema" || mode === "audiobook";
    this.cinemaView.classList.toggle("active-view", isCinemaStage);
    this.scrollView.classList.toggle("active-view", mode === "scroll");

    if (this.cinemaView) {
      this.cinemaView.classList.toggle("mode-audiobook", mode === "audiobook");
    }

    if (mode === "scroll") {
      this.pause();
      if (this.rackFocusOverlay) this.rackFocusOverlay.innerHTML = "";
    } else {
      const item = this.timeline[this.currentDialogueIndex];
      if (item) this.applyRackFocus(item);
    }
  }

  // =========================================================================
  // In-Reader Bubble & Dialogue Editor
  // =========================================================================

  openBubbleEditor() {
    if (!this.timeline || this.timeline.length === 0 || this.currentIndex < 0) {
      if (window.showToast) window.showToast("No dialogue panel currently selected", "warning");
      return;
    }

    if (this.isPlaying) {
      this.togglePlayPause();
    }

    const item = this.timeline[this.currentIndex];
    if (!item) return;

    const modal = document.getElementById("modal-bubble-editor");
    const tagId = document.getElementById("bubble-edit-id-tag");
    const tagPage = document.getElementById("bubble-edit-page-tag");
    const tagOrder = document.getElementById("bubble-edit-order-tag");
    const textArea = document.getElementById("bubble-edit-text");
    const speakerSelect = document.getElementById("bubble-edit-speaker");
    const emotionSelect = document.getElementById("bubble-edit-emotion");

    if (tagId) tagId.textContent = `Bubble #${item.reading_order || this.currentIndex + 1}`;
    if (tagPage) tagPage.textContent = `Page ${item.page_index || 1}`;
    if (tagOrder) tagOrder.textContent = `ID: ${item.id || 'N/A'}`;

    const tagConf = document.getElementById("bubble-edit-conf-tag");
    const tagFlow = document.getElementById("bubble-edit-flow-tag");
    if (tagConf) {
      if (item.speaker_confidence !== undefined && item.speaker !== "Narrator") {
        const pct = Math.round((item.speaker_confidence || 0.9) * 100);
        tagConf.textContent = `${pct}% AI Conf (${item.speaker_method || 'context'})`;
        tagConf.style.display = "inline-block";
      } else {
        tagConf.style.display = "none";
      }
    }
    if (tagFlow) {
      if (item.fused_bubble_ids && item.fused_bubble_ids.length > 1) {
        tagFlow.textContent = `Chained (${item.fused_bubble_ids.length} Bubbles)`;
        tagFlow.style.display = "inline-block";
      } else {
        tagFlow.style.display = "none";
      }
    }

    const tagIntensity = document.getElementById("bubble-edit-intensity-tag");
    if (tagIntensity) {
      if (item.intensity !== undefined) {
        const pct = Math.round(item.intensity * 100);
        tagIntensity.textContent = `${pct}% Intensity`;
        tagIntensity.style.display = "inline-block";
      } else {
        tagIntensity.style.display = "none";
      }
    }

    const tagDirector = document.getElementById("bubble-edit-director-tag");
    if (tagDirector) {
      const styleName = item.director_style || item.style || "neutral";
      tagDirector.textContent = `Director: ${styleName.charAt(0).toUpperCase() + styleName.slice(1)}`;
      tagDirector.style.display = "inline-block";
    }

    if (textArea) textArea.value = item.text || "";

    if (speakerSelect) {
      speakerSelect.innerHTML = "";
      const currentSpeaker = item.speaker || "Narrator";
      const charNames = new Set(["Narrator"]);
      if (this.characters) {
        Object.keys(this.characters).forEach((name) => charNames.add(name));
      }
      charNames.add(currentSpeaker);

      Array.from(charNames).forEach((name) => {
        const opt = document.createElement("option");
        opt.value = name;
        opt.textContent = name;
        if (name === currentSpeaker) opt.selected = true;
        speakerSelect.appendChild(opt);
      });
    }

    if (emotionSelect) {
      emotionSelect.value = item.emotion || "neutral";
    }

    if (modal) modal.classList.add("open");
    if (textArea) {
      setTimeout(() => {
        textArea.focus();
        textArea.select();
      }, 100);
    }
  }

  closeBubbleEditor() {
    const modal = document.getElementById("modal-bubble-editor");
    if (modal) modal.classList.remove("open");
  }

  async saveBubbleEdit() {
    const item = this.timeline[this.currentIndex];
    if (!item || !this.currentChapterSlug) return;

    const textArea = document.getElementById("bubble-edit-text");
    const speakerSelect = document.getElementById("bubble-edit-speaker");
    const emotionSelect = document.getElementById("bubble-edit-emotion");
    const resynthCb = document.getElementById("bubble-edit-resynth");
    const saveBtn = document.getElementById("btn-save-bubble-edit");
    const saveLabel = document.getElementById("btn-save-bubble-label");

    const newText = textArea ? textArea.value.trim() : "";
    if (!newText) {
      if (window.showToast) window.showToast("Dialogue text cannot be empty", "error");
      return;
    }

    const newSpeaker = speakerSelect ? speakerSelect.value : item.speaker;
    const newEmotion = emotionSelect ? emotionSelect.value : item.emotion;
    const resynth = resynthCb ? resynthCb.checked : true;

    if (saveBtn) saveBtn.disabled = true;
    if (saveLabel) saveLabel.textContent = resynth ? "Voicing with Kokoro..." : "Saving...";

    try {
      const res = await fetch(`/api/chapters/${this.currentChapterSlug}/bubble/update`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          bubble_id: item.id,
          text: newText,
          speaker: newSpeaker,
          emotion: newEmotion,
          director_style: newEmotion,
          intensity: item.intensity !== undefined ? item.intensity : 0.85,
          resynthesize_audio: resynth
        })
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Failed to update bubble");
      }

      const data = await res.json();
      const updated = data.bubble;

      this.timeline[this.currentIndex] = {
        ...item,
        ...updated
      };

      const subtitleText = document.getElementById("dialogue-subtitle-text");
      if (subtitleText) {
        subtitleText.innerHTML = `<strong>${this.escapeHtml(updated.speaker)}:</strong> "${this.escapeHtml(updated.text)}"`;
      }
      const speakerBadge = document.getElementById("active-speaker-name");
      if (speakerBadge) {
        speakerBadge.textContent = updated.speaker;
      }

      if (updated.audio_url) {
        const cacheBuster = `?t=${Date.now()}`;
        this.audioElement.src = updated.audio_url + cacheBuster;
        if (resynth) {
          try {
            await this.audioElement.play();
          } catch (e) {
            // Autoplay policy
          }
        }
      }

      if (window.showToast) {
        window.showToast("Dialogue updated & re-voiced successfully!", "success");
      }

      this.closeBubbleEditor();
    } catch (err) {
      console.error("[BubbleEditor] Save error:", err);
      if (window.showToast) {
        window.showToast(`Error: ${err.message}`, "error");
      }
    } finally {
      if (saveBtn) saveBtn.disabled = false;
      if (saveLabel) saveLabel.textContent = "Save & Voice";
    }
  }

  async deleteCurrentBubble() {
    const item = this.timeline[this.currentIndex];
    if (!item || !this.currentChapterSlug) return;

    if (!confirm(`Delete dialogue "${item.text.substring(0, 30)}..."?`)) {
      return;
    }

    try {
      const res = await fetch(`/api/chapters/${this.currentChapterSlug}/bubble/delete`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bubble_id: item.id })
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Failed to delete bubble");
      }

      this.timeline.splice(this.currentIndex, 1);
      if (this.currentIndex >= this.timeline.length) {
        this.currentIndex = Math.max(0, this.timeline.length - 1);
      }

      this.closeBubbleEditor();
      if (window.showToast) window.showToast("Dialogue bubble deleted", "info");

      if (this.timeline.length > 0) {
        this.jumpToDialogue(this.currentIndex);
      } else {
        const subtitleText = document.getElementById("dialogue-subtitle-text");
        if (subtitleText) subtitleText.textContent = "No dialogue detected in this chapter.";
      }
    } catch (err) {
      console.error("[BubbleEditor] Delete error:", err);
      if (window.showToast) window.showToast(`Delete error: ${err.message}`, "error");
    }
  }

  // =========================================================================
  // Character Cast Studio
  // =========================================================================

  openCastStudio() {
    this.castCardsList.innerHTML = "";

    Object.entries(this.characters).forEach(([name, data]) => {
      const card = document.createElement("div");
      card.className = "cast-card";

      // Left: Info & Avatar
      const info = document.createElement("div");
      info.className = "cast-info";

      const avatar = document.createElement("div");
      avatar.className = "cast-avatar";
      avatar.style.background = data.color || "#2563eb";
      avatar.textContent = name.slice(0, 2).toUpperCase();

      const details = document.createElement("div");
      details.className = "cast-details";
      const confPct = Math.round((data.confidence || 0.90) * 100);
      details.innerHTML = `
        <div class="cast-name-row">
          <h3>${this.escapeHtml(name)}</h3>
          <span class="cast-conf-pill">${confPct}% AI Conf</span>
        </div>
        <p>${this.escapeHtml(data.description || "")}</p>
      `;

      info.appendChild(avatar);
      info.appendChild(details);

      // Right: Voice selector & Audition button
      const controls = document.createElement("div");
      controls.className = "cast-controls";

      const select = document.createElement("select");
      select.className = "custom-select cast-voice-select";
      select.dataset.charName = name;

      const currentVoice = data.voice_model || data.voice || "am_adam";
      const seenVoiceIds = new Set();
      this.voices.forEach((v) => {
        if (!v.id || seenVoiceIds.has(v.id)) return;
        seenVoiceIds.add(v.id);

        const opt = document.createElement("option");
        opt.value = v.id;
        opt.textContent = `${v.name} (${v.lang || "US"})`;
        if (v.id === currentVoice) opt.selected = true;
        select.appendChild(opt);
      });

      const btnAudition = document.createElement("button");
      btnAudition.className = "btn-audition";
      btnAudition.textContent = "Audition";
      btnAudition.addEventListener("click", () => this.auditionVoice(select.value));

      // Sliders for dynamic Speed and Pitch Shift (Phase 3 Voice Profiles)
      const slidersWrap = document.createElement("div");
      slidersWrap.className = "cast-sliders-row";

      const speedVal = data.speed !== undefined ? Number(data.speed) : 1.0;
      const pitchVal = data.pitch_shift !== undefined ? Number(data.pitch_shift) : 1.0;

      slidersWrap.innerHTML = `
        <div class="cast-slider-item">
          <label>Speed: <span class="val-speed">${speedVal.toFixed(2)}x</span></label>
          <input type="range" class="cast-speed-slider custom-range" data-char="${this.escapeHtml(name)}" min="0.70" max="1.40" step="0.05" value="${speedVal}" />
        </div>
        <div class="cast-slider-item">
          <label>Pitch: <span class="val-pitch">${pitchVal.toFixed(2)}x</span></label>
          <input type="range" class="cast-pitch-slider custom-range" data-char="${this.escapeHtml(name)}" min="0.80" max="1.25" step="0.05" value="${pitchVal}" />
        </div>
      `;

      const speedInput = slidersWrap.querySelector(".cast-speed-slider");
      const speedDisplay = slidersWrap.querySelector(".val-speed");
      speedInput.addEventListener("input", (e) => {
        speedDisplay.textContent = `${parseFloat(e.target.value).toFixed(2)}x`;
      });

      const pitchInput = slidersWrap.querySelector(".cast-pitch-slider");
      const pitchDisplay = slidersWrap.querySelector(".val-pitch");
      pitchInput.addEventListener("input", (e) => {
        pitchDisplay.textContent = `${parseFloat(e.target.value).toFixed(2)}x`;
      });

      controls.appendChild(select);
      controls.appendChild(btnAudition);
      controls.appendChild(slidersWrap);

      card.appendChild(info);
      card.appendChild(controls);
      this.castCardsList.appendChild(card);
    });

    this.modalCast.classList.add("open");
  }

  async auditionVoice(voiceId) {
    try {
      window.showToast("Generating voice audition sample with Kokoro...", "info", 1500);
      const res = await fetch("/api/characters/audition", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ voice_id: voiceId })
      });
      const data = await res.json();
      if (data.audio_url) {
        const auditionAudio = new Audio(data.audio_url);
        auditionAudio.play();
        window.showToast("Playing Kokoro voice audition sample", "success", 2000);
      } else {
        window.showToast("Failed to preview voice sample", "error", 3000);
      }
    } catch (e) {
      console.error("Audition failed:", e);
      window.showToast(`Audition error: ${e.message}`, "error", 3500);
    }
  }

  async saveCastSettings() {
    try {
      window.showToast("Saving voice cast assignments & profiles...", "info", 2000);
      const cards = this.castCardsList.querySelectorAll(".cast-card");
      for (const card of cards) {
        const sel = card.querySelector("select");
        if (!sel) continue;
        const charName = sel.dataset.charName;
        const voiceId = sel.value;
        const speedInput = card.querySelector(".cast-speed-slider");
        const pitchInput = card.querySelector(".cast-pitch-slider");
        const speed = speedInput ? parseFloat(speedInput.value) : 1.0;
        const pitchShift = pitchInput ? parseFloat(pitchInput.value) : 1.0;

        if (this.characters[charName]) {
          this.characters[charName].voice = voiceId;
          this.characters[charName].voice_model = voiceId;
          this.characters[charName].speed = speed;
          this.characters[charName].pitch_shift = pitchShift;
        }

        await fetch(`/api/characters/${charName}/voice`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            voice: voiceId,
            voice_model: voiceId,
            speed: speed,
            pitch_shift: pitchShift,
            confidence: this.characters[charName]?.confidence || 0.90
          })
        });
      }

      this.modalCast.classList.remove("open");
      window.showToast("Voice casting saved successfully!", "success", 3000);

      // Trigger chapter re-synthesis with new persistent voices
      if (this.currentChapterSlug) {
        window.showToast("Re-synthesizing chapter audio with new Kokoro voices...", "info", 4000);
        if (window.downloadProgressManager) {
          window.downloadProgressManager.showAndPoll(this.currentChapterSlug, "Re-synthesizing chapter audio with new Kokoro voices...");
        }
        await fetch(`/api/chapters/${this.currentChapterSlug}/process?force=true`, { method: "POST" });
        await this.loadChapter(this.currentChapterSlug);
      }
    } catch (err) {
      console.error("Save cast error:", err);
      window.showToast(`Failed to save cast: ${err.message}`, "error", 4000);
    }
  }

  // =========================================================================
  // Sequential Chapter Crawler
  // =========================================================================

  openCrawlerDrawer() {
    this.renderCrawlerChaptersList();
    this.drawerCrawler.classList.add("open");
  }

  renderCrawlerChaptersList() {
    this.crawlerChaptersList.innerHTML = "";
    const seenCrawlerSlugs = new Set();

    this.chapters.forEach((ch) => {
      if (!ch.slug || seenCrawlerSlugs.has(ch.slug)) return;
      seenCrawlerSlugs.add(ch.slug);

      const item = document.createElement("div");
      item.className = `crawler-chapter-item ${ch.slug === this.currentChapterSlug ? "active" : ""}`;

      const titleSpan = document.createElement("span");
      titleSpan.textContent = ch.title;

      const badge = document.createElement("span");
      badge.className = `ch-badge ${ch.is_downloaded ? "downloaded" : "remote"}`;
      badge.textContent = ch.is_downloaded ? "DOWNLOADED" : "QUEUED";

      item.appendChild(titleSpan);
      item.appendChild(badge);

      if (ch.is_downloaded) {
        const actionsWrap = document.createElement("div");
        actionsWrap.className = "crawler-item-actions";

        const btnResync = document.createElement("button");
        btnResync.className = "crawler-btn-action crawler-btn-resync";
        btnResync.title = `Resync all assets for ${ch.title}`;
        btnResync.innerHTML = `<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><path d="M23 4v6h-6M1 20v-6h6"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>`;
        btnResync.addEventListener("click", (e) => {
          e.stopPropagation();
          this.resyncChapter(ch.slug, { images: true, timeline: true, audio: true });
        });

        const btnDelete = document.createElement("button");
        btnDelete.className = "crawler-btn-action crawler-btn-delete";
        btnDelete.title = `Remove ${ch.title} from disk`;
        btnDelete.innerHTML = `<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>`;
        btnDelete.addEventListener("click", (e) => {
          e.stopPropagation();
          this.promptDeleteChapter(ch.slug);
        });

        actionsWrap.appendChild(btnResync);
        actionsWrap.appendChild(btnDelete);
        item.appendChild(actionsWrap);
      }

      item.addEventListener("click", () => {
        this.chapterSelect.value = ch.slug;
        this.loadChapter(ch.slug);
        this.drawerCrawler.classList.remove("open");
      });

      this.crawlerChaptersList.appendChild(item);
    });
  }

  async startSequentialCrawl() {
    try {
      if (window.downloadProgressManager) {
        window.downloadProgressManager.showAndPoll(this.currentSeriesTitle || "Sequential Crawler", "Starting sequential crawl & Kokoro speech synthesis...");
      }
      await fetch("/api/sequential/start", { method: "POST" });
      this.btnStartSequential.disabled = true;
      this.btnStopSequential.disabled = false;
      this.crawlerStatusPill.className = "status-pill running";
      this.crawlerStatusPill.textContent = "CRAWLING";
      window.showToast("Sequential crawler started in background!", "success", 2500);
    } catch (e) {
      window.showToast(`Failed to start crawler: ${e.message}`, "error", 3500);
    }
  }

  async stopSequentialCrawl() {
    try {
      await fetch("/api/sequential/stop", { method: "POST" });
      this.btnStartSequential.disabled = false;
      this.btnStopSequential.disabled = true;
      this.crawlerStatusPill.className = "status-pill idle";
      this.crawlerStatusPill.textContent = "IDLE";
      window.showToast("Sequential crawler paused", "warning", 2500);
    } catch (e) {
      window.showToast(`Failed to stop crawler: ${e.message}`, "error", 3500);
    }
  }

  async pollSequentialStatus() {
    setInterval(async () => {
      try {
        const res = await fetch("/api/sequential/status");
        const data = await res.json();
        if (data.is_running) {
          this.crawlerStatusPill.className = "status-pill running";
          this.crawlerStatusPill.textContent = data.current_slug ? `CRAWLING ${data.current_slug.slice(-4)}` : "RUNNING";
          this.btnStartSequential.disabled = true;
          this.btnStopSequential.disabled = false;
        } else {
          this.btnStartSequential.disabled = false;
          this.btnStopSequential.disabled = true;
        }
      } catch (e) {}
    }, 4000);
  }

  // =========================================================================
  // Phase 5: Studio 5-Channel Audio Mixer & Ambience Console
  // =========================================================================

  initAudioMixer() {
    this.modalAudioMixer = document.getElementById("modal-audio-mixer") || document.getElementById("modal-mixer");
    this.btnOpenAudioMixer = document.getElementById("btn-open-audio-mixer") || document.getElementById("btn-open-mixer");
    this.btnCloseAudioMixer = document.getElementById("btn-close-audio-mixer") || document.getElementById("btn-close-mixer");
    this.btnCloseAudioMixerFooter = document.getElementById("btn-close-audio-mixer-footer") || document.getElementById("btn-done-mixer");

    if (this.btnOpenAudioMixer && this.modalAudioMixer) {
      this.btnOpenAudioMixer.addEventListener("click", () => this.openAudioMixer());
    }
    if (this.btnCloseAudioMixer && this.modalAudioMixer) {
      this.btnCloseAudioMixer.addEventListener("click", () => this.closeAudioMixer());
    }
    if (this.btnCloseAudioMixerFooter && this.modalAudioMixer) {
      this.btnCloseAudioMixerFooter.addEventListener("click", () => this.closeAudioMixer());
    }

    // Modal backdrop click
    if (this.modalAudioMixer) {
      this.modalAudioMixer.addEventListener("click", (e) => {
        if (e.target === this.modalAudioMixer) this.closeAudioMixer();
      });
    }

    // Channel Strips: Master, Voice, BGM, Ambience, SFX
    const channels = ["master", "voice", "bgm", "ambience", "sfx"];
    channels.forEach((ch) => {
      const fader = document.getElementById(`fader-${ch}`) || document.getElementById(`slider-vol-${ch === "voice" ? "dialogue" : ch}`);
      const valLabel = document.getElementById(`val-${ch}`) || document.getElementById(`val-vol-${ch === "voice" ? "dialogue" : ch}`);
      const muteBtn = document.getElementById(`btn-mute-${ch}`);

      if (fader) {
        fader.addEventListener("input", (e) => {
          const val = parseFloat(e.target.value);
          if (valLabel) valLabel.textContent = `${Math.round(val)}%`;
          if (window.audioManager) {
            window.audioManager.setChannelVolume(ch, val / 100);
          }
          this.updateMixerVuMeters();
        });
      }

      if (muteBtn) {
        muteBtn.addEventListener("click", () => {
          if (window.audioManager) {
            const isMuted = window.audioManager.toggleChannelMute(ch);
            muteBtn.classList.toggle("is-muted", isMuted);
          }
        });
      }
    });

    // Dynamic Ducking Controls
    const checkDucking = document.getElementById("check-mixer-ducking");
    const sliderDucking = document.getElementById("slider-ducking-ratio");
    const labelDucking = document.getElementById("label-ducking-ratio");

    if (checkDucking) {
      checkDucking.addEventListener("change", (e) => {
        if (window.audioManager) {
          window.audioManager.ducking.enabled = e.target.checked;
          localStorage.setItem("manga_ducking_enabled", e.target.checked.toString());
        }
      });
    }

    if (sliderDucking) {
      sliderDucking.addEventListener("input", (e) => {
        const pct = parseInt(e.target.value, 10);
        const ratio = pct / 100;
        const dbApprox = Math.round(20 * Math.log10(Math.max(0.05, ratio)));
        if (labelDucking) labelDucking.textContent = `${dbApprox} dB (${pct}%)`;
        if (window.audioManager) {
          window.audioManager.ducking.ratio = ratio;
          localStorage.setItem("manga_ducking_ratio", ratio.toString());
        }
      });
    }

    // Scene Ambience Soundscape Override
    const sceneSelect = document.getElementById("mixer-scene-override-select");
    if (sceneSelect) {
      sceneSelect.addEventListener("change", (e) => {
        const val = e.target.value;
        if (window.audioManager) {
          window.audioManager.sceneOverride = val;
          if (val !== "auto") {
            window.audioManager.setSceneAmbience(val);
          } else {
            const item = this.timeline[this.currentDialogueIndex];
            const activeScene = item?.scene || "royal_hall";
            window.audioManager.setSceneAmbience(activeScene);
          }
        }
      });
    }

    // Sound Test Buttons
    const btnTestSfx = document.getElementById("btn-test-sfx");
    if (btnTestSfx) {
      btnTestSfx.addEventListener("click", () => {
        if (window.audioManager) window.audioManager.playSwordClash();
        if (window.parallaxVFX) window.parallaxVFX.triggerComicSFX("*SLASH!*", 0.5, 0.45, "#60a5fa");
      });
    }

    const btnTestChime = document.getElementById("btn-test-chime");
    if (btnTestChime) {
      btnTestChime.addEventListener("click", () => {
        if (window.audioManager) window.audioManager.playDivineChime();
        if (window.parallaxVFX) window.parallaxVFX.triggerComicSFX("*DIVINE CHIME!*", 0.5, 0.45, "#fbbf24");
      });
    }

    // Reset Defaults
    const btnReset = document.getElementById("btn-mixer-reset-defaults");
    if (btnReset) {
      btnReset.addEventListener("click", () => {
        if (window.audioManager) {
          window.audioManager.setChannelVolume("master", 1.0);
          window.audioManager.setChannelVolume("voice", 1.0);
          window.audioManager.setChannelVolume("bgm", 0.35);
          window.audioManager.setChannelVolume("ambience", 0.45);
          window.audioManager.setChannelVolume("sfx", 0.75);

          channels.forEach((ch) => window.audioManager.setChannelMute(ch, false));
          window.audioManager.ducking.enabled = true;
          window.audioManager.ducking.ratio = 0.25;
          window.audioManager.sceneOverride = "auto";
        }
        this.updateMixerUIFromState();
      });
    }

    // Synchronize mixer settings from backend on start
    if (window.audioManager) {
      window.audioManager.syncWithBackend().then(() => this.updateMixerUIFromState());
    }
  }

  openAudioMixer() {
    if (!this.modalAudioMixer) return;
    this.updateMixerUIFromState();
    this.modalAudioMixer.classList.add("open");
  }

  closeAudioMixer() {
    if (!this.modalAudioMixer) return;
    this.modalAudioMixer.classList.remove("open");
    // Synchronize preferences to backend in background
    if (window.audioManager) {
      const state = window.audioManager.getMixerState();
      fetch("/api/audio/mixer", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          master_volume: state.channels.master.volume,
          voice_volume: state.channels.voice.volume,
          bgm_volume: state.channels.bgm.volume,
          ambience_volume: state.channels.ambience.volume,
          sfx_volume: state.channels.sfx.volume,
          master_muted: state.channels.master.muted,
          voice_muted: state.channels.voice.muted,
          bgm_muted: state.channels.bgm.muted,
          ambience_muted: state.channels.ambience.muted,
          sfx_muted: state.channels.sfx.muted,
          ducking_enabled: state.ducking.enabled,
          ducking_ratio: state.ducking.ratio,
          scene_override: state.sceneOverride
        })
      }).catch((err) => console.warn("Mixer save note:", err));
    }
  }

  updateMixerUIFromState() {
    if (!window.audioManager) return;
    const state = window.audioManager.getMixerState();
    const channels = ["master", "voice", "bgm", "ambience", "sfx"];

    channels.forEach((ch) => {
      const fader = document.getElementById(`fader-${ch}`) || document.getElementById(`slider-vol-${ch === "voice" ? "dialogue" : ch}`);
      const valLabel = document.getElementById(`val-${ch}`) || document.getElementById(`val-vol-${ch === "voice" ? "dialogue" : ch}`);
      const muteBtn = document.getElementById(`btn-mute-${ch}`);

      const chData = state.channels[ch];
      if (chData) {
        const pct = Math.round(chData.volume * 100);
        if (fader) fader.value = pct;
        if (valLabel) valLabel.textContent = `${pct}%`;
        if (muteBtn) muteBtn.classList.toggle("is-muted", Boolean(chData.muted));
      }
    });

    const checkDucking = document.getElementById("check-mixer-ducking");
    if (checkDucking) checkDucking.checked = state.ducking.enabled;

    const sliderDucking = document.getElementById("slider-ducking-ratio");
    const labelDucking = document.getElementById("label-ducking-ratio");
    if (sliderDucking) {
      const pct = Math.round(state.ducking.ratio * 100);
      sliderDucking.value = pct;
      const dbApprox = Math.round(20 * Math.log10(Math.max(0.05, state.ducking.ratio)));
      if (labelDucking) labelDucking.textContent = `${dbApprox} dB (${pct}%)`;
    }

    const sceneSelect = document.getElementById("mixer-scene-override-select");
    if (sceneSelect && state.sceneOverride) {
      sceneSelect.value = state.sceneOverride;
    }

    this.updateMixerVuMeters();
  }

  updateMixerVuMeters() {
    if (!window.audioManager) return;
    const state = window.audioManager.getMixerState();
    const channels = ["master", "voice", "bgm", "ambience", "sfx"];

    channels.forEach((ch) => {
      const vu = document.getElementById(`vu-${ch}`);
      if (vu) {
        const bar = vu.querySelector(".meter-bar");
        if (bar) {
          const chData = state.channels[ch];
          const heightPct = chData && !chData.muted ? Math.round(chData.volume * 88) : 0;
          bar.style.height = `${heightPct}%`;
        }
      }
    });
  }

  // =========================================================================
  // Phase 6: Premium Features Integration
  // F5-TTS Voice Cloning, AI Narrator Mode, and Personalized Experience
  // =========================================================================

  initPhase6Features() {
    this.preferences = {
      preferred_speed: 1.05,
      favorite_characters: [],
      preferred_zoom: 1.35,
      narrator_mode: "subtitles_only"
    };

    // 1. Voice Clone Studio Modal Elements
    this.modalVoiceClone = document.getElementById("modal-voice-clone");
    this.btnOpenVoiceClone = document.getElementById("btn-open-voice-clone");
    this.btnCloseVoiceClone = document.getElementById("btn-close-voice-clone");
    this.btnCloseVoiceCloneFooter = document.getElementById("btn-close-voice-clone-footer");
    this.cloneDropzone = document.getElementById("clone-sample-dropzone");
    this.cloneFileInput = document.getElementById("clone-audio-file-input");
    this.cloneSelectedFileBadge = document.getElementById("clone-selected-file-badge");
    this.btnSubmitCreateClone = document.getElementById("btn-submit-create-clone");
    this.cloneProfilesList = document.getElementById("clone-profiles-list");
    this.cloneRosterCount = document.getElementById("clone-roster-count");
    this.cloneEngineModeTag = document.getElementById("clone-engine-mode-tag");
    this.cloneModeText = document.getElementById("clone-mode-text");

    // Sliders
    this.clonePitchSlider = document.getElementById("clone-pitch-slider");
    this.clonePitchVal = document.getElementById("clone-pitch-val");
    this.cloneSpeedSlider = document.getElementById("clone-speed-slider");
    this.cloneSpeedVal = document.getElementById("clone-speed-val");

    if (this.clonePitchSlider && this.clonePitchVal) {
      this.clonePitchSlider.addEventListener("input", (e) => {
        this.clonePitchVal.textContent = `${parseFloat(e.target.value).toFixed(2)}x`;
      });
    }
    if (this.cloneSpeedSlider && this.cloneSpeedVal) {
      this.cloneSpeedSlider.addEventListener("input", (e) => {
        this.cloneSpeedVal.textContent = `${parseFloat(e.target.value).toFixed(2)}x`;
      });
    }

    // Modal open/close listeners
    if (this.btnOpenVoiceClone) {
      this.btnOpenVoiceClone.addEventListener("click", () => this.openVoiceCloneStudio());
    }
    if (this.btnCloseVoiceClone) {
      this.btnCloseVoiceClone.addEventListener("click", () => this.closeVoiceCloneStudio());
    }
    if (this.btnCloseVoiceCloneFooter) {
      this.btnCloseVoiceCloneFooter.addEventListener("click", () => this.closeVoiceCloneStudio());
    }
    if (this.modalVoiceClone) {
      this.modalVoiceClone.addEventListener("click", (e) => {
        if (e.target === this.modalVoiceClone) this.closeVoiceCloneStudio();
      });
    }

    // Dropzone handlers
    if (this.cloneDropzone && this.cloneFileInput) {
      this.cloneDropzone.addEventListener("click", () => this.cloneFileInput.click());
      this.cloneFileInput.addEventListener("change", (e) => {
        const file = e.target.files && e.target.files[0];
        if (file && this.cloneSelectedFileBadge) {
          this.cloneSelectedFileBadge.textContent = `${file.name} (${(file.size / 1024).toFixed(0)} KB)`;
          this.cloneSelectedFileBadge.classList.remove("hidden");
        }
      });

      ["dragenter", "dragover"].forEach(evt => {
        this.cloneDropzone.addEventListener(evt, (e) => {
          e.preventDefault();
          this.cloneDropzone.classList.add("dragover");
        });
      });
      ["dragleave", "drop"].forEach(evt => {
        this.cloneDropzone.addEventListener(evt, (e) => {
          e.preventDefault();
          this.cloneDropzone.classList.remove("dragover");
        });
      });
      this.cloneDropzone.addEventListener("drop", (e) => {
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
          this.cloneFileInput.files = e.dataTransfer.files;
          const file = e.dataTransfer.files[0];
          if (this.cloneSelectedFileBadge) {
            this.cloneSelectedFileBadge.textContent = `${file.name} (${(file.size / 1024).toFixed(0)} KB)`;
            this.cloneSelectedFileBadge.classList.remove("hidden");
          }
        }
      });
    }

    if (this.btnSubmitCreateClone) {
      this.btnSubmitCreateClone.addEventListener("click", () => this.createVoiceCloneFromForm());
    }

    // 2. AI Narrator Mode Controls
    this.btnToggleNarratorMode = document.getElementById("btn-toggle-narrator-mode");
    this.narratorBadgeLabel = document.getElementById("narrator-badge-label");
    if (this.btnToggleNarratorMode) {
      this.btnToggleNarratorMode.addEventListener("click", () => this.cycleNarratorMode());
    }

    // 3. Favorite Star on Speaker Card
    this.btnFavoriteSpeaker = document.getElementById("btn-favorite-active-speaker");
    if (this.btnFavoriteSpeaker) {
      this.btnFavoriteSpeaker.addEventListener("click", () => {
        const item = this.timeline[this.currentDialogueIndex];
        const speaker = (item && item.speaker) || "Narrator";
        this.toggleFavoriteCharacter(speaker);
      });
    }

    // 4. Personalized Reading Controls in Popover
    this.prefReadingSpeed = document.getElementById("pref-reading-speed");
    this.prefSpeedVal = document.getElementById("pref-speed-val");
    this.prefCameraZoom = document.getElementById("pref-camera-zoom");
    this.prefZoomVal = document.getElementById("pref-zoom-val");
    this.prefNarratorMode = document.getElementById("pref-narrator-mode");
    this.popoverFavoritesChips = document.getElementById("popover-favorites-chips");

    if (this.prefReadingSpeed && this.prefSpeedVal) {
      this.prefReadingSpeed.addEventListener("input", (e) => {
        const val = parseFloat(e.target.value);
        this.prefSpeedVal.textContent = `${val.toFixed(2)}x`;
        if (this.audioPlayer) this.audioPlayer.playbackRate = val;
        this.preferences.preferred_speed = val;
        this.debounceSavePreferences({ preferred_speed: val });
      });
    }

    if (this.prefCameraZoom && this.prefZoomVal) {
      this.prefCameraZoom.addEventListener("input", (e) => {
        const val = parseFloat(e.target.value);
        this.prefZoomVal.textContent = `${val.toFixed(2)}x`;
        this.manualZoomLevel = val;
        this.preferences.preferred_zoom = val;
        const item = this.timeline[this.currentDialogueIndex];
        if (item) this.applyCameraMotion(item);
        this.debounceSavePreferences({ preferred_zoom: val });
      });
    }

    if (this.prefNarratorMode) {
      this.prefNarratorMode.addEventListener("change", (e) => {
        this.setNarratorMode(e.target.value);
      });
    }

    // Load initial preferences from backend
    this.loadUserPreferences();
  }

  debounceSavePreferences(updates) {
    if (this._savePrefTimer) clearTimeout(this._savePrefTimer);
    this._savePrefTimer = setTimeout(() => {
      fetch("/api/user/preferences", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updates)
      }).catch(err => console.warn("Preferences save note:", err));
    }, 400);
  }

  async loadUserPreferences() {
    try {
      const res = await fetch("/api/user/preferences");
      if (!res.ok) return;
      const data = await res.json();
      if (data.preferences) {
        this.preferences = Object.assign(this.preferences, data.preferences);

        // Apply speed
        if (this.prefReadingSpeed && this.prefSpeedVal) {
          this.prefReadingSpeed.value = this.preferences.preferred_speed;
          this.prefSpeedVal.textContent = `${this.preferences.preferred_speed.toFixed(2)}x`;
          if (this.audioPlayer) this.audioPlayer.playbackRate = this.preferences.preferred_speed;
        }

        // Apply zoom
        if (this.prefCameraZoom && this.prefZoomVal) {
          this.prefCameraZoom.value = this.preferences.preferred_zoom;
          this.prefZoomVal.textContent = `${this.preferences.preferred_zoom.toFixed(2)}x`;
          this.manualZoomLevel = this.preferences.preferred_zoom;
        }

        // Apply narrator mode
        if (this.prefNarratorMode) {
          this.prefNarratorMode.value = this.preferences.narrator_mode || "subtitles_only";
        }
        this.updateNarratorUI(this.preferences.narrator_mode || "subtitles_only");

        // Render favorites
        this.renderFavoriteChips();
      }
    } catch (err) {
      console.warn("Could not load user preferences:", err);
    }
  }

  renderFavoriteChips() {
    if (!this.popoverFavoritesChips) return;
    const favs = (this.preferences && this.preferences.favorite_characters) || [];
    if (favs.length === 0) {
      this.popoverFavoritesChips.innerHTML = `<span class="chip-empty">Click ⭐ on character cards</span>`;
      return;
    }
    this.popoverFavoritesChips.innerHTML = favs.map(name => `
      <span class="fav-char-chip">
        <span>⭐ ${this.escapeHtml(name)}</span>
        <button type="button" class="btn-remove-fav" data-char="${this.escapeHtml(name)}" title="Remove favorite">&times;</button>
      </span>
    `).join("");

    this.popoverFavoritesChips.querySelectorAll(".btn-remove-fav").forEach(btn => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const charName = btn.getAttribute("data-char");
        if (charName) this.toggleFavoriteCharacter(charName);
      });
    });
  }

  async toggleFavoriteCharacter(characterName) {
    if (!characterName) return;
    try {
      const res = await fetch(`/api/user/favorites/${encodeURIComponent(characterName)}`, { method: "POST" });
      if (!res.ok) return;
      const data = await res.json();
      if (this.preferences) {
        this.preferences.favorite_characters = data.favorites || [];
      }

      // Update HUD active speaker star if matching
      const item = this.timeline[this.currentDialogueIndex];
      if (item && item.speaker === characterName && this.btnFavoriteSpeaker) {
        this.btnFavoriteSpeaker.classList.toggle("is-favorite", data.is_favorite);
        
        // Play pulse animation
        this.btnFavoriteSpeaker.classList.remove("pulse-anim");
        // Force reflow to restart animation
        void this.btnFavoriteSpeaker.offsetWidth;
        this.btnFavoriteSpeaker.classList.add("pulse-anim");
        setTimeout(() => this.btnFavoriteSpeaker.classList.remove("pulse-anim"), 300);

        const star = this.btnFavoriteSpeaker.querySelector(".star-icon");
        if (star) star.textContent = data.is_favorite ? "★" : "☆";
      }

      this.renderFavoriteChips();
      const actionDesc = data.is_favorite ? `Added ${characterName} to Favorites ⭐` : `Removed ${characterName} from Favorites`;
      window.showToast(actionDesc, "info", 2200);
    } catch (err) {
      console.error("Error toggling favorite character:", err);
    }
  }

  cycleNarratorMode() {
    const modes = ["off", "subtitles_only", "full_audio"];
    const current = (this.preferences && this.preferences.narrator_mode) || "subtitles_only";
    let nextIdx = (modes.indexOf(current) + 1) % modes.length;
    const nextMode = modes[nextIdx];
    this.setNarratorMode(nextMode);
  }

  setNarratorMode(mode) {
    if (!this.preferences) this.preferences = {};
    this.preferences.narrator_mode = mode;
    this.updateNarratorUI(mode);

    if (this.prefNarratorMode) {
      this.prefNarratorMode.value = mode;
    }

    // Persist to backend
    fetch("/api/narrator/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode })
    }).catch(err => console.warn("Narrator settings save note:", err));

    // Refresh current subtitle
    const item = this.timeline[this.currentDialogueIndex];
    if (item) this.jumpToDialogue(this.currentDialogueIndex);

    const modeLabels = {
      "off": "AI Narrator: Off",
      "subtitles_only": "AI Narrator: Subtitles",
      "full_audio": "AI Narrator: Full Audio"
    };
    window.showToast(modeLabels[mode] || `Narrator: ${mode}`, "info", 2000);
  }

  updateNarratorUI(mode) {
    if (!this.btnToggleNarratorMode || !this.narratorBadgeLabel) return;
    const labels = {
      "off": "Narrator: Off",
      "subtitles_only": "Narrator: Subtitles",
      "full_audio": "Narrator: Full Audio"
    };
    this.narratorBadgeLabel.textContent = labels[mode] || `Narrator: ${mode}`;
    this.btnToggleNarratorMode.className = `btn-subtitle-narrator-toggle mode-${mode}`;
  }

  openVoiceCloneStudio() {
    if (!this.modalVoiceClone) return;
    this.modalVoiceClone.classList.add("open");
    this.loadVoiceCloneProfiles();
  }

  closeVoiceCloneStudio() {
    if (!this.modalVoiceClone) return;
    this.modalVoiceClone.classList.remove("open");
  }

  async loadVoiceCloneProfiles() {
    try {
      const res = await fetch("/api/voice/clones");
      if (!res.ok) return;
      const data = await res.json();

      if (this.cloneRosterCount) {
        const count = (data.profiles || []).length;
        this.cloneRosterCount.textContent = `${count} Clone${count === 1 ? "" : "s"}`;
      }

      if (this.cloneModeText && data.engine_status) {
        const isNative = data.engine_status.f5_native_available;
        this.cloneModeText.textContent = isNative ? "F5-TTS Native Zero-Shot (Ready)" : "Hybrid Neural Fallback (Ready)";
      }

      if (!this.cloneProfilesList) return;
      if (!data.profiles || data.profiles.length === 0) {
        this.cloneProfilesList.innerHTML = `
          <div class="clone-empty-state">
            <p>No custom voice clones created yet.</p>
            <span>Upload a reference audio clip on the left to clone a character voice.</span>
          </div>
        `;
        return;
      }

      this.cloneProfilesList.innerHTML = data.profiles.map(p => `
        <div class="clone-card" data-clone-id="${this.escapeHtml(p.id)}">
          <div class="clone-card-header">
            <span class="clone-card-name">
              🎙️ ${this.escapeHtml(p.character_name)}
            </span>
            <span class="clone-card-duration">${p.duration_seconds || 0}s sample</span>
          </div>
          <div class="clone-card-meta">
            <span>Base: ${this.escapeHtml(p.base_voice_model)}</span>
            <span>Pitch: ${p.pitch_offset}x</span>
            <span>Speed: ${p.speed}x</span>
          </div>
          <div class="clone-card-actions">
            <button type="button" class="btn-clone-audition" data-id="${this.escapeHtml(p.id)}" title="Preview voice clone">
              ▶ Audition
            </button>
            <button type="button" class="btn-clone-assign" data-id="${this.escapeHtml(p.id)}" data-char="${this.escapeHtml(p.character_name)}" title="Assign to series cast">
              ✓ Assign
            </button>
            <button type="button" class="btn-clone-delete" data-id="${this.escapeHtml(p.id)}" title="Delete voice clone">
              🗑
            </button>
          </div>
        </div>
      `).join("");

      // Bind card actions
      this.cloneProfilesList.querySelectorAll(".btn-clone-audition").forEach(btn => {
        btn.addEventListener("click", () => {
          const cid = btn.getAttribute("data-id");
          this.auditionVoiceClone(cid, btn);
        });
      });

      this.cloneProfilesList.querySelectorAll(".btn-clone-assign").forEach(btn => {
        btn.addEventListener("click", () => {
          const cid = btn.getAttribute("data-id");
          const cname = btn.getAttribute("data-char");
          this.assignVoiceCloneToCharacter(cid, cname);
        });
      });

      this.cloneProfilesList.querySelectorAll(".btn-clone-delete").forEach(btn => {
        btn.addEventListener("click", () => {
          const cid = btn.getAttribute("data-id");
          this.deleteVoiceClone(cid);
        });
      });

    } catch (err) {
      console.error("Error loading voice clone profiles:", err);
    }
  }

  async auditionVoiceClone(profileId, btnEl) {
    if (!profileId) return;
    try {
      if (btnEl) btnEl.textContent = "⏳ Generating...";
      const sampleText = "I will protect this realm with everything I have. Stand back!";
      const res = await fetch(`/api/voice/clones/${encodeURIComponent(profileId)}/synthesize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: sampleText })
      });
      if (!res.ok) {
        const err = await res.json();
        window.showToast(`Synthesis failed: ${err.detail || "Error"}`, "error");
        if (btnEl) btnEl.textContent = "▶ Audition";
        return;
      }
      const data = await res.json();
      if (data.audio_url) {
        const previewAudio = new Audio(data.audio_url);
        previewAudio.play().catch(e => console.warn("Audition play error:", e));
        previewAudio.onended = () => {
          if (btnEl) btnEl.textContent = "▶ Audition";
        };
      }
      if (btnEl) btnEl.textContent = "🔊 Playing...";
    } catch (err) {
      console.error("Error auditioning clone:", err);
      if (btnEl) btnEl.textContent = "▶ Audition";
    }
  }

  async assignVoiceCloneToCharacter(profileId, characterName) {
    try {
      const res = await fetch(`/api/voice/clones/${encodeURIComponent(profileId)}/assign`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ character_name: characterName })
      });
      if (res.ok) {
        window.showToast(`Clone assigned to ${characterName} in series cast!`, "success");
        if (this.loadCharacters) this.loadCharacters();
      } else {
        window.showToast("Failed to assign clone to character", "error");
      }
    } catch (err) {
      console.error("Error assigning clone:", err);
    }
  }

  async deleteVoiceClone(profileId) {
    if (!confirm("Are you sure you want to delete this voice clone profile?")) return;
    try {
      const res = await fetch(`/api/voice/clones/${encodeURIComponent(profileId)}`, { method: "DELETE" });
      if (res.ok) {
        window.showToast("Voice clone deleted", "info");
        this.loadVoiceCloneProfiles();
      } else {
        window.showToast("Failed to delete voice clone", "error");
      }
    } catch (err) {
      console.error("Error deleting clone:", err);
    }
  }

  async createVoiceCloneFromForm() {
    const file = this.cloneFileInput && this.cloneFileInput.files && this.cloneFileInput.files[0];
    const charNameInput = document.getElementById("clone-char-name-input");
    const refTranscriptInput = document.getElementById("clone-ref-transcript-input");
    const baseVoiceSelect = document.getElementById("clone-base-voice-select");

    const characterName = (charNameInput && charNameInput.value || "").trim();
    if (!characterName) {
      window.showToast("Please enter a character name for the clone", "warning");
      return;
    }
    if (!file) {
      window.showToast("Please select or drop a reference audio sample (.wav, .mp3)", "warning");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("character_name", characterName);
    if (refTranscriptInput && refTranscriptInput.value.trim()) {
      formData.append("reference_text", refTranscriptInput.value.trim());
    }
    if (baseVoiceSelect) {
      formData.append("base_voice_model", baseVoiceSelect.value);
    }

    if (this.btnSubmitCreateClone) {
      this.btnSubmitCreateClone.disabled = true;
      this.btnSubmitCreateClone.innerHTML = `<span>Registering Clone...</span>`;
    }

    try {
      const res = await fetch("/api/voice/clones/upload_sample", {
        method: "POST",
        body: formData
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Upload failed");
      }
      const data = await res.json();
      window.showToast(`Voice clone created for ${characterName}!`, "success");

      // Reset form
      if (charNameInput) charNameInput.value = "";
      if (refTranscriptInput) refTranscriptInput.value = "";
      if (this.cloneFileInput) this.cloneFileInput.value = "";
      if (this.cloneSelectedFileBadge) {
        this.cloneSelectedFileBadge.textContent = "No file chosen";
        this.cloneSelectedFileBadge.classList.add("hidden");
      }

      this.loadVoiceCloneProfiles();
    } catch (err) {
      console.error("Clone creation error:", err);
      window.showToast(`Error creating clone: ${err.message}`, "error");
    } finally {
      if (this.btnSubmitCreateClone) {
        this.btnSubmitCreateClone.disabled = false;
        this.btnSubmitCreateClone.innerHTML = `
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="16"/><line x1="8" y1="12" x2="16" y2="12"/></svg>
          <span>Save & Register Clone</span>
        `;
      }
    }
  }

  // =========================================================================
  // Canvas Ambient Particle FX
  // =========================================================================

  initParticles() {

    // Canvas background particles and procedural VFX are managed by ParallaxVFXEngine
  }

  async processPageVisuals(imagePath) {
    let finalImagePath = imagePath;
    let depthImagePath = null;

    try {
      // 1. Colorization
      if (this.autoColorizeEnabled) {
        window.showToast("Colorizing page...", "info", 2000);
        const colRes = await fetch("/api/colorization/generate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ image_path: finalImagePath })
        });
        if (colRes.ok) {
          const colData = await colRes.json();
          finalImagePath = colData.color_image_path;
          this.cinemaImg.src = finalImagePath; // Hot swap to color!
        }
      }

      // 2. SAM Cutouts
      if (this.samCutoutEnabled && window.parallaxVFX) {
        window.showToast("Segmenting character...", "info", 2000);
        const samRes = await fetch("/api/segmentation/generate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ image_path: finalImagePath })
        });
        if (samRes.ok) {
          const samData = await samRes.json();
          // Wire up Pixi.js with cutouts and optionally depth map (if we had it, but we haven't fetched it yet here, so let's fetch depth first or pass null)
          // To be safe, we'll fetch depth below anyway if needed. 
          // For now, let's just use the cutout parallax.
          window.parallaxVFX.loadCutoutParallax(samData.bg_path, samData.fg_path, null);
          return; // Skip normal depth map loading
        }
      }

      // 3. Depth Map
      if (window.parallaxVFX && this.motionFXEnabled) {
        const depthRes = await fetch("/api/depth/generate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ image_path: finalImagePath })
        });
        if (depthRes.ok) {
          const depthData = await depthRes.json();
          depthImagePath = depthData.depth_map_path;
          // Wire up Pixi.js
          window.parallaxVFX.loadDepthMap(finalImagePath, depthImagePath);
        }
      }
    } catch (e) {
      console.warn("Failed to process page visuals:", e);
    }
  }
}

// Robust bootloader to ensure app initializes regardless of readyState
function bootMotionManga() {
  if (!window.app) {
    window.app = new MotionMangaApp();
    window.motionApp = window.app;
    window.app.start().catch((err) => console.error("Error starting MotionMangaApp:", err));
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", bootMotionManga);
} else {
  bootMotionManga();
}
