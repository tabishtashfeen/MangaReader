/**
 * Motion Manga AI - 2.5D Interactive Parallax & Procedural VFX Engine
 * Features:
 * 1. Cursor & Motion 2.5D Depth Parallax (tilts active panel with multi-plane depth)
 * 2. Manga Anime Speed Lines Canvas Generator
 * 3. Divine Altar Light Beams & Heavy Knight Energy Ring VFX
 */

class ParallaxVFXEngine {
  constructor() {
    this.stage = document.getElementById("motion-stage-container");
    this.cameraRig = document.getElementById("camera-rig");
    this.pageLayer = document.getElementById("manga-page-layer");
    this.bubblesOverlay = document.getElementById("bubbles-overlay");
    this.canvas = document.getElementById("particles-canvas");
    this.ctx = this.canvas ? this.canvas.getContext("2d") : null;

    this.mouseX = 0.5;
    this.mouseY = 0.5;
    this.currentRotX = 0;
    this.currentRotY = 0;
    this.targetRotX = 0;
    this.targetRotY = 0;

    this.vfxMode = "ambient"; // "ambient", "speedlines", "divine", "shield"
    this.particles = [];
    this.speedLines = [];
    this.comicTexts = [];
    this.activeFocusPoint = { x: 0.5, y: 0.5 };

    this.pixiApp = null;
    this.displacementFilter = null;

    this.init();
  }

  init() {
    if (!this.stage || !this.canvas) return;

    // Resize canvas
    const resize = () => {
      this.canvas.width = window.innerWidth;
      this.canvas.height = window.innerHeight;
      this.initParticles();
      this.initSpeedLines();
    };
    resize();
    window.addEventListener("resize", resize);

    // Mouse Pointer Tracker for 2.5D Parallax
    this.stage.addEventListener("pointermove", (e) => {
      const rect = this.stage.getBoundingClientRect();
      const nx = (e.clientX - rect.left) / rect.width;
      const ny = (e.clientY - rect.top) / rect.height;

      // Max rotation: +/- 7 degrees
      this.targetRotY = (nx - 0.5) * 12;
      this.targetRotX = (0.5 - ny) * 12;
    });

    this.stage.addEventListener("pointerleave", () => {
      this.targetRotX = 0;
      this.targetRotY = 0;
    });

    // Start Render Loop
    this.render();
  }

  initPixi() {
    if (!window.PIXI || this.pixiApp) return;
    this.pixiApp = new PIXI.Application({
      width: window.innerWidth,
      height: window.innerHeight,
      transparent: true,
      backgroundAlpha: 0,
      resizeTo: window
    });
    
    if (this.cameraRig) {
      this.cameraRig.appendChild(this.pixiApp.view);
      this.pixiApp.view.style.position = 'absolute';
      this.pixiApp.view.style.top = '0';
      this.pixiApp.view.style.left = '0';
      this.pixiApp.view.style.zIndex = '5';
      this.pixiApp.view.style.pointerEvents = 'none';
      this.pixiApp.view.style.width = '100%';
      this.pixiApp.view.style.height = '100%';
    }
  }

  loadDepthMap(imageSrc, depthSrc) {
    if (!window.PIXI) return;
    if (!this.pixiApp) this.initPixi();
    
    this.pixiApp.stage.removeChildren();

    const imgSprite = PIXI.Sprite.from(imageSrc);
    const depthSprite = PIXI.Sprite.from(depthSrc);
    
    // Fit to screen roughly
    imgSprite.width = this.pixiApp.screen.width;
    imgSprite.height = this.pixiApp.screen.height;
    
    depthSprite.width = this.pixiApp.screen.width;
    depthSprite.height = this.pixiApp.screen.height;

    this.displacementFilter = new PIXI.DisplacementFilter(depthSprite);
    this.pixiApp.stage.addChild(imgSprite);
    this.pixiApp.stage.addChild(depthSprite);
    
    imgSprite.filters = [this.displacementFilter];
    
    // Hide original DOM page layer if we are rendering via WebGL
    if (this.pageLayer) {
        this.pageLayer.style.opacity = '0.01'; 
    }
  }

  loadCutoutParallax(bgSrc, fgSrc, depthSrc) {
    if (!window.PIXI) return;
    if (!this.pixiApp) this.initPixi();
    
    this.pixiApp.stage.removeChildren();
    this.displacementFilter = null;

    const bgSprite = PIXI.Sprite.from(bgSrc);
    const fgSprite = PIXI.Sprite.from(fgSrc);
    
    bgSprite.width = this.pixiApp.screen.width;
    bgSprite.height = this.pixiApp.screen.height;
    fgSprite.width = this.pixiApp.screen.width;
    fgSprite.height = this.pixiApp.screen.height;

    // Optional Cinematic Bokeh blur on background
    const blurFilter = new PIXI.filters.BlurFilter();
    blurFilter.blur = 2; // subtle bokeh
    bgSprite.filters = [blurFilter];

    this.pixiApp.stage.addChild(bgSprite);
    this.pixiApp.stage.addChild(fgSprite);
    
    this.bgSprite = bgSprite;
    this.fgSprite = fgSprite;
    
    if (this.pageLayer) {
        this.pageLayer.style.opacity = '0.01'; 
    }
  }

  initParticles() {
    this.particles = Array.from({ length: 50 }, () => ({
      x: Math.random() * this.canvas.width,
      y: Math.random() * this.canvas.height,
      radius: Math.random() * 1.8 + 0.5,
      speedY: -(Math.random() * 0.4 + 0.15),
      speedX: (Math.random() - 0.5) * 0.2,
      alpha: Math.random() * 0.6 + 0.2,
      hue: 215 // blue/azure default
    }));
  }

  initSpeedLines() {
    this.speedLines = Array.from({ length: 40 }, () => ({
      angle: Math.random() * Math.PI * 2,
      length: Math.random() * 260 + 120,
      speed: Math.random() * 8 + 6,
      width: Math.random() * 2.5 + 0.8,
      alpha: Math.random() * 0.7 + 0.3
    }));
  }

  setVFXMode(mode, focusX = 0.5, focusY = 0.5) {
    this.vfxMode = mode;
    this.activeFocusPoint = { x: focusX, y: focusY };
  }

  triggerComicSFX(text, normX = 0.5, normY = 0.45, color = "#ef4444") {
    if (!this.canvas) return;
    this.comicTexts.push({
      text: text,
      x: this.canvas.width * normX,
      y: this.canvas.height * normY,
      color: color,
      scale: 0.4,
      targetScale: 1.15,
      alpha: 1.0,
      rotation: (Math.random() - 0.5) * 0.35,
      life: 1.0
    });
  }

  render() {
    // 1. Smooth 2.5D Parallax Interpolation (Lerp)
    this.currentRotX += (this.targetRotX - this.currentRotX) * 0.08;
    this.currentRotY += (this.targetRotY - this.currentRotY) * 0.08;

    if (this.displacementFilter) {
      // Amplify mouse movement into displacement map strength
      this.displacementFilter.scale.x = this.currentRotY * 3.5;
      this.displacementFilter.scale.y = this.currentRotX * 3.5;
    }
    
    if (this.bgSprite && this.fgSprite) {
      // Manual independent parallax layers for Cutout
      // Background shifts slightly opposite to mouse
      this.bgSprite.x = -this.currentRotY * 1.5;
      this.bgSprite.y = -this.currentRotX * 1.5;
      
      // Foreground pops out aggressively
      this.fgSprite.x = this.currentRotY * 3.5;
      this.fgSprite.y = this.currentRotX * 3.5;
    }

    if (this.cameraRig && (!window.app || window.app.motionFXEnabled)) {
      // Smoothly tilt the 3D camera rig without overriding manga panel zoom/pan
      this.cameraRig.style.transform = `perspective(1000px) rotateX(${this.currentRotX.toFixed(2)}deg) rotateY(${this.currentRotY.toFixed(2)}deg)`;
      
      // Multi-plane separation: dialogues float 16px forward
      if (this.bubblesOverlay) {
        this.bubblesOverlay.style.transform = `translateZ(18px)`;
      }
    }

    // 2. Procedural Canvas Animation
    if (this.ctx) {
      this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);

      if (this.vfxMode === "speedlines") {
        this.renderSpeedLines();
      } else if (this.vfxMode === "divine") {
        this.renderDivineBeams();
      } else if (this.vfxMode === "shield") {
        this.renderShieldAura();
      } else if (this.vfxMode === "snow") {
        this.renderSnow();
      } else if (this.vfxMode === "ash") {
        this.renderAsh();
      } else if (this.vfxMode === "dust") {
        this.renderDustMotes();
      } else {
        this.renderAmbientParticles();
      }

      // Render Comic SFX Bursts
      this.renderComicSFX();
    }

    requestAnimationFrame(() => this.render());
  }

  renderComicSFX() {
    if (!this.comicTexts.length) return;

    this.ctx.save();
    for (let i = this.comicTexts.length - 1; i >= 0; i--) {
      const item = this.comicTexts[i];
      item.scale += (item.targetScale - item.scale) * 0.18;
      item.life -= 0.018;
      item.alpha = Math.max(0, item.life);
      item.y -= 0.8; // subtle floating rise

      if (item.life <= 0) {
        this.comicTexts.splice(i, 1);
        continue;
      }

      this.ctx.save();
      this.ctx.translate(item.x, item.y);
      this.ctx.rotate(item.rotation);
      this.ctx.scale(item.scale, item.scale);

      this.ctx.font = "900 38px 'Cinzel', Impact, sans-serif";
      this.ctx.textAlign = "center";
      this.ctx.textBaseline = "middle";

      // Shadow / Outline
      this.ctx.lineWidth = 8;
      this.ctx.strokeStyle = `rgba(0, 0, 0, ${item.alpha * 0.95})`;
      this.ctx.strokeText(item.text, 0, 0);

      // Glow fill
      this.ctx.shadowColor = item.color;
      this.ctx.shadowBlur = 18;
      this.ctx.fillStyle = item.color;
      this.ctx.fillText(item.text, 0, 0);

      // Highlight inner text
      this.ctx.lineWidth = 2;
      this.ctx.strokeStyle = `rgba(255, 255, 255, ${item.alpha * 0.8})`;
      this.ctx.strokeText(item.text, 0, 0);

      this.ctx.restore();
    }
    this.ctx.restore();
  }

  renderAmbientParticles() {
    this.ctx.save();
    this.particles.forEach((p) => {
      p.y += p.speedY;
      p.x += p.speedX;

      if (p.y < 0) {
        p.y = this.canvas.height;
        p.x = Math.random() * this.canvas.width;
      }

      this.ctx.beginPath();
      this.ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
      this.ctx.fillStyle = `hsla(${p.hue}, 90%, 75%, ${p.alpha})`;
      this.ctx.shadowBlur = 8;
      this.ctx.shadowColor = `hsl(${p.hue}, 90%, 65%)`;
      this.ctx.fill();
    });
    this.ctx.restore();
  }

  renderSpeedLines() {
    this.ctx.save();
    const cx = this.canvas.width * this.activeFocusPoint.x;
    const cy = this.canvas.height * this.activeFocusPoint.y;

    this.ctx.strokeStyle = "rgba(255, 255, 255, 0.55)";
    this.ctx.lineWidth = 1.5;

    this.speedLines.forEach((line) => {
      const cos = Math.cos(line.angle);
      const sin = Math.sin(line.angle);
      const dist = Math.random() * 200 + 250;

      this.ctx.beginPath();
      this.ctx.moveTo(cx + cos * dist, cy + sin * dist);
      this.ctx.lineTo(cx + cos * (dist + line.length), cy + sin * (dist + line.length));
      this.ctx.stroke();

      line.angle += 0.005;
    });
    this.ctx.restore();
  }

  renderDivineBeams() {
    this.ctx.save();
    const gradient = this.ctx.createLinearGradient(0, 0, 0, this.canvas.height);
    gradient.addColorStop(0, "rgba(245, 158, 11, 0.22)");
    gradient.addColorStop(0.5, "rgba(251, 191, 36, 0.08)");
    gradient.addColorStop(1, "transparent");

    this.ctx.fillStyle = gradient;
    this.ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);

    // Golden sparkles
    this.particles.forEach((p) => {
      p.hue = 45; // gold
      p.y -= 0.6;
      if (p.y < 0) p.y = this.canvas.height;

      this.ctx.beginPath();
      this.ctx.arc(p.x, p.y, p.radius * 1.3, 0, Math.PI * 2);
      this.ctx.fillStyle = `rgba(251, 191, 36, ${p.alpha})`;
      this.ctx.shadowBlur = 10;
      this.ctx.shadowColor = "#f59e0b";
      this.ctx.fill();
    });
    this.ctx.restore();
  }

  renderShieldAura() {
    this.ctx.save();
    const cx = this.canvas.width * this.activeFocusPoint.x;
    const cy = this.canvas.height * this.activeFocusPoint.y;

    // Glowing energy pulse
    const time = performance.now() * 0.002;
    const pulseRadius = 140 + Math.sin(time * 3) * 15;

    const grad = this.ctx.createRadialGradient(cx, cy, 30, cx, cy, pulseRadius);
    grad.addColorStop(0, "rgba(59, 130, 246, 0.28)");
    grad.addColorStop(0.8, "rgba(6, 182, 212, 0.12)");
    grad.addColorStop(1, "transparent");

    this.ctx.fillStyle = grad;
    this.ctx.beginPath();
    this.ctx.arc(cx, cy, pulseRadius, 0, Math.PI * 2);
    this.ctx.fill();

    this.renderAmbientParticles();
    this.ctx.restore();
  }

  renderDustMotes() {
    this.ctx.save();
    this.particles.forEach((p) => {
      p.y -= p.speedY * 0.3; // Slow float up
      p.x += Math.sin(Date.now() / 1000 + p.hue) * 0.2; // Gentle sway

      if (p.y < 0) p.y = this.canvas.height;
      
      this.ctx.beginPath();
      this.ctx.arc(p.x, p.y, p.radius * 0.8, 0, Math.PI * 2);
      this.ctx.fillStyle = `rgba(255, 230, 150, ${p.alpha * 0.8})`; // Golden dust
      this.ctx.shadowBlur = 10;
      this.ctx.shadowColor = `rgba(255, 200, 100, 0.4)`;
      this.ctx.fill();
    });
    this.ctx.restore();
  }

  renderSnow() {
    this.ctx.save();
    this.particles.forEach((p) => {
      p.y += p.speedY * 1.5; // Fall down
      p.x += Math.sin(Date.now() / 800 + p.hue) * 0.8; // Sway left/right

      if (p.y > this.canvas.height) {
        p.y = 0;
        p.x = Math.random() * this.canvas.width;
      }
      
      this.ctx.beginPath();
      this.ctx.arc(p.x, p.y, p.radius * 1.5, 0, Math.PI * 2);
      this.ctx.fillStyle = `rgba(255, 255, 255, ${p.alpha * 1.2})`;
      this.ctx.shadowBlur = 6;
      this.ctx.shadowColor = `rgba(255, 255, 255, 0.8)`;
      this.ctx.fill();
    });
    this.ctx.restore();
  }

  renderAsh() {
    this.ctx.save();
    this.particles.forEach((p) => {
      p.y -= p.speedY * 2.5; // Fast rise
      p.x += (Math.random() - 0.5) * 2; // Erratic jitter

      if (p.y < 0) {
        p.y = this.canvas.height;
        p.x = Math.random() * this.canvas.width;
      }
      
      this.ctx.beginPath();
      this.ctx.arc(p.x, p.y, p.radius * 1.2, 0, Math.PI * 2);
      this.ctx.fillStyle = `rgba(150, 150, 150, ${p.alpha})`; // Grey ash
      if (Math.random() > 0.95) {
        this.ctx.fillStyle = `rgba(255, 100, 50, ${p.alpha})`; // Occasional embers
      }
      this.ctx.shadowBlur = 4;
      this.ctx.shadowColor = `rgba(255, 50, 0, 0.5)`;
      this.ctx.fill();
    });
    this.ctx.restore();
  }
}

window.parallaxVFX = new ParallaxVFXEngine();
