/**
 * progress_manager.js - Real-time Dual Download & Kokoro TTS Progress Manager
 * Tracks page images download and on-device Kokoro-82M TTS neural synthesis.
 */

class DownloadProgressManager {
  constructor() {
    this.pollInterval = null;
    this.isMinimized = false;
    this.isPolling = false;
    this.lastPhase = null;
    this.autoCloseTimeout = null;

    // DOM Elements
    this.widget = null;
    this.pill = null;
    this.titleEl = null;
    this.statusEl = null;
    this.pagesCountEl = null;
    this.pagesPctEl = null;
    this.pagesFillEl = null;
    this.ttsCountEl = null;
    this.ttsPctEl = null;
    this.ttsFillEl = null;
    this.ttsSpeakerEl = null;
    this.ttsTextEl = null;
    this.pillStatsEl = null;
    this.iconBadgeEl = null;
  }

  init() {
    this.widget = document.getElementById("download-progress-widget");
    this.pill = document.getElementById("download-progress-pill");
    this.titleEl = document.getElementById("progress-series-title");
    this.statusEl = document.getElementById("progress-status-msg");
    this.pagesCountEl = document.getElementById("progress-pages-count");
    this.pagesPctEl = document.getElementById("progress-pages-pct");
    this.pagesFillEl = document.getElementById("progress-pages-fill");
    this.ttsCountEl = document.getElementById("progress-tts-count");
    this.ttsPctEl = document.getElementById("progress-tts-pct");
    this.ttsFillEl = document.getElementById("progress-tts-fill");
    this.ttsSpeakerEl = document.getElementById("progress-tts-speaker");
    this.ttsTextEl = document.getElementById("progress-tts-text");
    this.pillStatsEl = document.getElementById("pill-progress-stats");
    this.iconBadgeEl = document.querySelector(".progress-icon-badge");

    const btnMinimize = document.getElementById("btn-progress-minimize");
    const btnClose = document.getElementById("btn-progress-close");

    if (btnMinimize) {
      btnMinimize.addEventListener("click", () => this.minimize());
    }
    if (btnClose) {
      btnClose.addEventListener("click", () => this.hide());
    }
    if (this.pill) {
      this.pill.addEventListener("click", () => this.expand());
    }

    // Check if a background task was already running when page loaded
    this.checkInitialStatus();
  }

  async checkInitialStatus() {
    try {
      const res = await fetch("/api/download/progress");
      if (!res.ok) return;
      const data = await res.json();
      if (data.is_active || (data.phase && data.phase !== "completed" && data.phase !== "error" && data.phase !== "idle")) {
        this.showAndPoll();
      }
    } catch (e) {
      // Server may not be ready yet
    }
  }

  show(initialTitle = "Downloading Chapter", initialMsg = "Starting background process...") {
    if (!this.widget) return;
    if (this.autoCloseTimeout) {
      clearTimeout(this.autoCloseTimeout);
      this.autoCloseTimeout = null;
    }
    if (this.titleEl) this.titleEl.textContent = initialTitle;
    if (this.statusEl) this.statusEl.textContent = initialMsg;

    if (this.isMinimized && this.pill) {
      this.pill.classList.remove("hidden");
    } else {
      this.widget.classList.remove("hidden");
      this.widget.classList.remove("minimized");
      if (this.pill) this.pill.classList.add("hidden");
    }
  }

  hide() {
    if (this.widget) this.widget.classList.add("hidden");
    if (this.pill) this.pill.classList.add("hidden");
    if (this.autoCloseTimeout) {
      clearTimeout(this.autoCloseTimeout);
      this.autoCloseTimeout = null;
    }
  }

  minimize() {
    this.isMinimized = true;
    if (this.widget) this.widget.classList.add("minimized");
    setTimeout(() => {
      if (this.widget) this.widget.classList.add("hidden");
      if (this.pill) this.pill.classList.remove("hidden");
    }, 200);
  }

  expand() {
    this.isMinimized = false;
    if (this.pill) this.pill.classList.add("hidden");
    if (this.widget) {
      this.widget.classList.remove("hidden");
      setTimeout(() => this.widget.classList.remove("minimized"), 10);
    }
  }

  showAndPoll(initialTitle, initialMsg) {
    this.show(initialTitle, initialMsg);
    this.startPolling();
  }

  startPolling() {
    if (this.isPolling) return;
    this.isPolling = true;

    // Immediately trigger one poll tick
    this.pollTick();

    this.pollInterval = setInterval(() => {
      this.pollTick();
    }, 600);
  }

  stopPolling() {
    if (this.pollInterval) {
      clearInterval(this.pollInterval);
      this.pollInterval = null;
    }
    this.isPolling = false;
  }

  async pollTick() {
    try {
      const res = await fetch("/api/download/progress");
      if (!res.ok) return;
      const data = await res.json();
      this.renderProgress(data);
    } catch (err) {
      // network hiccup
    }
  }

  renderProgress(data) {
    if (!this.widget) return;

    const isActive = data.is_active || (data.phase && ["downloading_pages", "running_ocr", "synthesizing_tts"].includes(data.phase));

    // Update Icon spinning animation
    if (this.iconBadgeEl) {
      this.iconBadgeEl.classList.toggle("active", isActive);
    }

    // Title & Series
    if (this.titleEl) {
      const displayTitle = data.series_title
        ? `${data.series_title} - ${data.chapter_title || data.slug || "Download"}`
        : (data.chapter_title || data.slug || "Downloading Manga");
      this.titleEl.textContent = displayTitle;
      this.titleEl.title = displayTitle;
    }

    // Message
    if (this.statusEl) {
      this.statusEl.textContent = data.message || "Processing...";
      this.statusEl.title = data.message || "";
    }

    // Pages Progress
    const pagesCur = data.pages_current || 0;
    const pagesTot = data.pages_total || 0;
    const pagesPct = Math.min(100, Math.max(0, data.pages_percent || 0));

    if (this.pagesCountEl) this.pagesCountEl.textContent = `${pagesCur} / ${pagesTot} pages`;
    if (this.pagesPctEl) this.pagesPctEl.textContent = `${pagesPct}%`;
    if (this.pagesFillEl) this.pagesFillEl.style.width = `${pagesPct}%`;

    // Kokoro TTS Progress
    const ttsCur = data.tts_current || 0;
    const ttsTot = data.tts_total || 0;
    const ttsPct = Math.min(100, Math.max(0, data.tts_percent || 0));

    if (this.ttsCountEl) this.ttsCountEl.textContent = `${ttsCur} / ${ttsTot} lines`;
    if (this.ttsPctEl) this.ttsPctEl.textContent = `${ttsPct}%`;
    if (this.ttsFillEl) this.ttsFillEl.style.width = `${ttsPct}%`;

    // Active Speaker & Dialogue Preview
    if (this.ttsSpeakerEl) {
      this.ttsSpeakerEl.textContent = data.tts_speaker ? `Kokoro: ${data.tts_speaker}` : "Kokoro ONNX";
    }
    if (this.ttsTextEl) {
      this.ttsTextEl.textContent = data.tts_text ? `"${data.tts_text}"` : "Synthesizing neural voices...";
    }

    // Pill Overall Average Percent
    if (this.pillStatsEl) {
      const avgPct = Math.round((pagesPct + ttsPct) / 2);
      this.pillStatsEl.textContent = `${avgPct}%`;
    }

    // Completion or Error handling
    if (data.phase === "completed" && this.lastPhase !== "completed") {
      this.lastPhase = "completed";
      if (this.statusEl) this.statusEl.textContent = "✓ Pages downloaded & Kokoro TTS complete!";
      if (this.pagesPctEl) this.pagesPctEl.textContent = "100%";
      if (this.ttsPctEl) this.ttsPctEl.textContent = "100%";
      if (this.pagesFillEl) this.pagesFillEl.style.width = "100%";
      if (this.ttsFillEl) this.ttsFillEl.style.width = "100%";

      // Refresh reader chapter list & dashboard tiles
      if (window.motionApp && typeof window.motionApp.fetchChapters === "function") {
        window.motionApp.fetchChapters();
      }
      if (typeof window.loadDashboard === "function") {
        window.loadDashboard();
      }

      if (typeof window.showToast === "function") {
        window.showToast("Download & Kokoro TTS completed successfully!", "success", 4000);
      }

      this.stopPolling();

      // Automatically hide after 4.5 seconds
      this.autoCloseTimeout = setTimeout(() => {
        this.hide();
      }, 4500);
    } else if (data.phase === "error" && this.lastPhase !== "error") {
      this.lastPhase = "error";
      if (this.statusEl) {
        this.statusEl.textContent = `Error: ${data.error || "Download failed"}`;
        this.statusEl.style.color = "#ef4444";
      }
      this.stopPolling();
    } else if (isActive) {
      this.lastPhase = data.phase;
    }
  }
}

// Global singleton instance
window.downloadProgressManager = new DownloadProgressManager();

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => window.downloadProgressManager.init());
} else {
  window.downloadProgressManager.init();
}
