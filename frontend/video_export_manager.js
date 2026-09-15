class VideoExportManager {
  constructor() {
    this.mediaRecorder = null;
    this.recordedChunks = [];
    this.isRecording = false;
    this.videoStream = null;
    this.audioStream = null;
  }

  startRecording(canvasElement, audioDestinationNode) {
    if (this.isRecording) return;
    
    this.recordedChunks = [];
    
    try {
      // 1. Capture 60fps video stream from the main reader canvas
      // Note: This requires the canvas to actually be drawing. 
      // If we are using standard DOM elements (like <img>) for pages, canvas.captureStream won't capture them.
      // Wait, in Motion Manga, the ParallaxVFX uses Pixi.js (which renders to a canvas).
      // We must capture the Pixi canvas!
      let targetCanvas = canvasElement;
      if (window.parallaxVFX && window.parallaxVFX.canvas) {
        targetCanvas = window.parallaxVFX.canvas;
      }
      
      if (!targetCanvas) {
        console.error("No canvas available to record!");
        window.showToast("Export failed: No visual canvas found.", "error");
        return false;
      }

      this.videoStream = targetCanvas.captureStream(60);

      // 2. Combine with Audio Stream
      const tracks = [...this.videoStream.getVideoTracks()];
      if (audioDestinationNode && audioDestinationNode.stream) {
        this.audioStream = audioDestinationNode.stream;
        tracks.push(...this.audioStream.getAudioTracks());
      }

      const combinedStream = new MediaStream(tracks);

      // 3. Initialize MediaRecorder (prefer vp9 for high quality webm)
      const options = { mimeType: "video/webm; codecs=vp9,opus" };
      if (!MediaRecorder.isTypeSupported(options.mimeType)) {
        options.mimeType = "video/webm; codecs=vp8,opus";
        if (!MediaRecorder.isTypeSupported(options.mimeType)) {
            options.mimeType = "video/webm";
        }
      }

      this.mediaRecorder = new MediaRecorder(combinedStream, options);

      this.mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          this.recordedChunks.push(event.data);
        }
      };

      this.mediaRecorder.onstop = () => {
        this.exportFile();
      };

      this.mediaRecorder.start(100); // collect 100ms chunks
      this.isRecording = true;
      console.log("Video export recording started.");
      return true;

    } catch (e) {
      console.error("Failed to start video recording:", e);
      window.showToast("Export failed: " + e.message, "error");
      return false;
    }
  }

  stopRecording() {
    if (!this.isRecording || !this.mediaRecorder) return;
    this.mediaRecorder.stop();
    this.isRecording = false;
    console.log("Video export recording stopped.");
  }

  exportFile() {
    if (this.recordedChunks.length === 0) {
      console.warn("No video data recorded.");
      return;
    }
    const blob = new Blob(this.recordedChunks, { type: this.mediaRecorder.mimeType });
    const url = URL.createObjectURL(blob);
    
    const a = document.createElement("a");
    a.style.display = "none";
    a.href = url;
    
    // Generate filename based on current manga
    let seriesName = "motion_manga";
    if (window.app && window.app.currentChapterData) {
       seriesName = window.app.currentChapterData.series_slug || seriesName;
    }
    const timestamp = new Date().toISOString().replace(/[:.]/g, "-");
    a.download = `${seriesName}_export_${timestamp}.webm`;
    
    document.body.appendChild(a);
    a.click();
    
    setTimeout(() => {
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }, 100);
    
    window.showToast("Video exported successfully!", "success");
  }
}

window.videoExportManager = new VideoExportManager();
